# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): 7a86ce110d3cfbdbdc8f87a5bceeb7ec5101ab651f2162f6e5ce7f0c48506ea1
"""Sensor to monitor incoming/outgoing phone calls on a Fritz!Box router."""

from collections.abc import Mapping
from datetime import datetime, timedelta
from enum import StrEnum
import logging
import queue
from threading import Event as ThreadingEvent, Thread
from time import sleep
from typing import Any, cast, override

import voluptuous as vol

from fritzconnection.core.fritzmonitor import FritzMonitor
from fritzconnection.lib.fritzcall import OUT_CALL_TYPE, Call

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import CONF_HOST, CONF_PORT, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import FritzBoxCallMonitorConfigEntry, FritzBoxRuntimeData
from .base import Contact, FritzBoxPhonebook, build_device_info
from .call_log import FritzCallLogCoordinator
from .call_stats import build_stats
from .const import (
    UNKNOWN_NAME,
    ATTR_PREFIXES,
    CALL_MEDIA_URL_BASE,
    CALL_OUTCOME_NOT_CONNECTED,
    CALL_TYPE_LAST_VOICEMAIL,
    CALL_TYPE_LIVE,
    CALL_TYPE_OUTGOING,
    CALL_TYPE_STATS,
    CALL_TYPES,
    CALL_TYPES_VOICEMAIL,
    CONF_PHONEBOOK,
    CONF_PREFIXES,
    DOMAIN,
    EVENT_MISSED_CALL,
    POST_CALL_REFRESH_DELAY_SECONDS,
    SERIAL_NUMBER,
    SETTINGS_SENSOR_KEY,
    TAM_MEDIA_URL_BASE,
    TAM_MEDIA_URL_BASES,
    FritzState,
)
from .settings_data import FritzSettingsCoordinator
from .tam import TamMessage
from .voicemail import FritzTamCoordinator

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(hours=3)

# Entity service (EXPERIMENTAL, see tam.py) letting the dashboard card - or a
# user's own automation - permanently delete one answering-machine message.
# ATTR_MESSAGE_ID matches the new "id" field exposed in
# FritzBoxVoicemailSensor._message_to_dict() below (the raw FRITZ!Box
# TamMessage.Index, previously only used internally).
SERVICE_DELETE_VOICEMAIL_MESSAGE = "delete_voicemail_message"
ATTR_MESSAGE_ID = "message_id"


class CallState(StrEnum):
    """Fritz sensor call states."""

    RINGING = "ringing"
    DIALING = "dialing"
    TALKING = "talking"
    IDLE = "idle"


def _message_name_is_reverse(message: TamMessage, contact: Contact | None) -> bool:
    """True, wenn der angezeigte Name einer Nachricht aus der Rückwärtssuche stammt."""
    return bool(
        not message.Name
        and getattr(message, "rev_name", None)
        and (contact is None or contact.name == UNKNOWN_NAME)
    )


def _message_name(message: TamMessage, contact: Contact | None) -> str | None:
    """Name einer Nachricht: Box, Telefonbuch, dann Rückwärtssuche (seit v1.8.0)."""
    if message.Name:
        return message.Name
    if _message_name_is_reverse(message, contact):
        return str(message.rev_name)
    return contact.name if contact else None


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: FritzBoxCallMonitorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fritzbox_anrufe sensors from config_entry."""
    runtime_data: FritzBoxRuntimeData = config_entry.runtime_data
    fritzbox_phonebook = runtime_data.phonebook
    call_log_coordinator = runtime_data.call_log_coordinator
    tam_coordinators = runtime_data.tam_coordinators
    # Slot 1 (immer vorhanden, siehe __init__.py:MIN_TAM_COUNT) - einzige
    # Instanz, die FritzBoxCallSensor für den post-call-Refresh kennt (siehe
    # dessen Docstring weiter unten); zusätzliche Slots (2-5) werden separat
    # über die Schleife unten in eigene FritzBoxVoicemailSensor-Entities
    # übersetzt.
    tam_coordinator = tam_coordinators[0] if tam_coordinators else None

    phonebook_id: int = config_entry.data[CONF_PHONEBOOK]
    prefixes: list[str] | None = config_entry.options.get(CONF_PREFIXES)
    serial_number: str = config_entry.data[SERIAL_NUMBER]
    host: str = config_entry.data[CONF_HOST]
    port: int = config_entry.data[CONF_PORT]

    unique_id = f"{serial_number}-{phonebook_id}"
    device_info = build_device_info(fritzbox_phonebook, unique_id)

    live_sensor = FritzBoxCallSensor(
        phonebook_name=config_entry.title,
        unique_id=unique_id,
        fritzbox_phonebook=fritzbox_phonebook,
        prefixes=prefixes,
        host=host,
        port=port,
        device_info=device_info,
        call_log_coordinator=call_log_coordinator,
        tam_coordinator=tam_coordinator,
        config_entry_id=config_entry.entry_id,
    )

    call_list_sensors = [
        FritzBoxCallListSensor(
            coordinator=call_log_coordinator,
            call_type=call_type,
            unique_id=f"{unique_id}-{call_type}",
            phonebook_name=config_entry.title,
            fritzbox_phonebook=fritzbox_phonebook,
            device_info=device_info,
            config_entry_id=config_entry.entry_id,
        )
        for call_type in CALL_TYPES
    ]

    entities: list[SensorEntity] = [live_sensor, *call_list_sensors]

    # Anrufbeantworter-Sensoren (EXPERIMENTELL, siehe tam.py) - ein Sensor
    # pro konfiguriertem Slot (seit v1.1.1 bis zu 5, vorher fest 1 oder 2 -
    # siehe const.py:MAX_TAM_COUNT/CALL_TYPES_VOICEMAIL). Slot 1 (Index 0)
    # ist immer vorhanden (__init__.py:MIN_TAM_COUNT); bewusst weiterhin
    # OHNE eigene Tabs in der Dashboard-Karte für Slot 2-5 - deren
    # entity_voicemail-Konfigurationsfeld ist bereits generisch genug, um
    # per weiterer Karteninstanz auf jeden dieser Sensoren zu zeigen (siehe
    # README, gleiches Muster wie bereits seit v1.0.6b1 für Slot 2).
    for slot, coordinator in enumerate(tam_coordinators):
        call_type = CALL_TYPES_VOICEMAIL[slot]
        entities.append(
            FritzBoxVoicemailSensor(
                coordinator=coordinator,
                unique_id=f"{unique_id}-{call_type}",
                phonebook_name=config_entry.title,
                fritzbox_phonebook=fritzbox_phonebook,
                device_info=device_info,
                config_entry_id=config_entry.entry_id,
                translation_key=f"{DOMAIN}_{call_type}",
                media_url_base=TAM_MEDIA_URL_BASES[slot],
            )
        )

    # Anrufstatistik (seit v1.6.0): Zähler + Zeitstempel des letzten Anrufs, aus
    # den bereits geladenen Nachrichten ALLER konfigurierten Anrufbeantworter.
    entities.append(
        FritzBoxVoicemailStatsSensor(
            coordinators=list(tam_coordinators),
            unique_id=f"{unique_id}-{CALL_TYPE_STATS}",
            phonebook_name=config_entry.title,
            fritzbox_phonebook=fritzbox_phonebook,
            device_info=device_info,
        )
    )
    entities.append(
        FritzBoxLastVoicemailSensor(
            coordinators=list(tam_coordinators),
            unique_id=f"{unique_id}-{CALL_TYPE_LAST_VOICEMAIL}",
            phonebook_name=config_entry.title,
            fritzbox_phonebook=fritzbox_phonebook,
            device_info=device_info,
        )
    )

    # Einstellungen-Sensor (EXPERIMENTELL, seit v1.3.0b0) - Telefonie-/DECT-
    # Geräte + Telefonbuch (lesend). Nur, wenn der Coordinator erstellt werden
    # konnte (siehe __init__.py). Ist er nicht verfügbar, gibt es diesen Sensor
    # schlicht nicht - die Karte blendet ihren Zahnrad-Tab dann ohnehin aus.
    if runtime_data.settings_coordinator is not None:
        entities.append(
            FritzBoxSettingsSensor(
                coordinator=runtime_data.settings_coordinator,
                unique_id=f"{unique_id}-{SETTINGS_SENSOR_KEY}",
                phonebook_name=config_entry.title,
                device_info=device_info,
                translation_key=f"{DOMAIN}_{SETTINGS_SENSOR_KEY}",
            )
        )

    async_add_entities(entities)

    if tam_coordinators:
        # async_register_entity_service() registers the service once per
        # platform, not once per entity - it is dispatched at call time to
        # whichever entity_id the service call actually targets (each
        # FritzBoxVoicemailSensor instance holds its own self.coordinator),
        # so this single registration already covers every configured
        # Anrufbeantworter-Sensor (Slot 1-5).
        platform = entity_platform.async_get_current_platform()
        platform.async_register_entity_service(
            SERVICE_DELETE_VOICEMAIL_MESSAGE,
            {vol.Required(ATTR_MESSAGE_ID): cv.string},
            "async_delete_voicemail_message",
        )


class FritzBoxCallSensor(SensorEntity):
    """Implementation of a Fritz!Box call monitor."""

    _attr_has_entity_name = True
    _attr_translation_key = f"{DOMAIN}_{CALL_TYPE_LIVE}"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(CallState)

    def __init__(
        self,
        phonebook_name: str,
        unique_id: str,
        fritzbox_phonebook: FritzBoxPhonebook,
        prefixes: list[str] | None,
        host: str,
        port: int,
        device_info: DeviceInfo,
        call_log_coordinator: FritzCallLogCoordinator,
        tam_coordinator: FritzTamCoordinator | None,
        config_entry_id: str | None = None,
    ) -> None:
        """Initialize the sensor."""
        self._fritzbox_phonebook = fritzbox_phonebook
        self._prefixes = prefixes
        self._host = host
        self._port = port
        # Nur für das EVENT_MISSED_CALL-Event (seit v1.5.0) - identifiziert die
        # FRITZ!Box/den Config-Entry im Event-Payload (analog zum Voicemail-Event).
        self._config_entry_id = config_entry_id
        self._monitor: FritzBoxCallMonitor | None = None
        self._attributes: dict[str, str | list[str] | bool] = {}
        # Used by _schedule_post_call_refresh() (since v1.0.3, see its
        # docstring) to trigger an extra call-list/AB refresh shortly after
        # a call ends, on top of both coordinators' regular 5-minute polling.
        self._call_log_coordinator = call_log_coordinator
        self._tam_coordinator = tam_coordinator

        self._attr_translation_placeholders = {"phonebook_name": phonebook_name}
        self._attr_unique_id = unique_id
        self._attr_native_value = CallState.IDLE
        self._attr_device_info = device_info

    @override
    async def async_added_to_hass(self) -> None:
        """Connect to FRITZ!Box to monitor its call state."""
        await super().async_added_to_hass()
        await self.hass.async_add_executor_job(self._start_call_monitor)
        self.async_on_remove(
            self.hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STOP, self._stop_call_monitor
            )
        )

    @override
    async def async_will_remove_from_hass(self) -> None:
        """Disconnect from FRITZ!Box by stopping monitor."""
        await super().async_will_remove_from_hass()
        await self.hass.async_add_executor_job(self._stop_call_monitor)

    def _start_call_monitor(self) -> None:
        """Check connection and start callmonitor thread."""
        _LOGGER.debug("Starting monitor for: %s", self.entity_id)
        self._monitor = FritzBoxCallMonitor(
            host=self._host,
            port=self._port,
            sensor=self,
        )
        self._monitor.connect()

    def _stop_call_monitor(self, event: Event | None = None) -> None:
        """Stop callmonitor thread."""
        if (
            self._monitor
            and self._monitor.stopped
            and not self._monitor.stopped.is_set()
            and self._monitor.connection
            and self._monitor.connection.is_alive
        ):
            self._monitor.stopped.set()
            self._monitor.connection.stop()
            _LOGGER.debug("Stopped monitor for: %s", self.entity_id)

    def set_state(self, state: CallState) -> None:
        """Set the state; also triggers a post-call refresh (see below)."""
        previous_state = self._attr_native_value
        self._attr_native_value = state
        # Any transition back to idle after a non-idle state means a call
        # just ended - whether it was actually answered (RINGING/DIALING ->
        # TALKING -> IDLE) or missed (RINGING -> IDLE with no TALKING in
        # between). Either way, the call-list/AB coordinators' data is now
        # stale until their next regular 5-minute poll - refresh them early
        # instead of waiting.
        if state == CallState.IDLE and previous_state != CallState.IDLE:
            self._schedule_post_call_refresh()

    def _schedule_post_call_refresh(self) -> None:
        """Schedule an extra coordinator refresh shortly after a call ends.

        This runs on FritzBoxCallMonitor's background thread (see
        _process_events/_parse below), NOT the Home Assistant event loop -
        same constraint as schedule_update_ha_state(), which uses the same
        call_soon_threadsafe hand-off. A short delay
        (POST_CALL_REFRESH_DELAY_SECONDS, see const.py) gives the FRITZ!Box
        a moment to finalize the new call-list entry and, if applicable,
        process a freshly recorded answering-machine message before this
        integration asks for it - polling immediately on disconnect risked
        a race where the entry (or the TAM message used to match it, see
        call_log.py:_find_matching_tam_message) wasn't there yet.
        """
        if self.hass is None:
            return
        self.hass.loop.call_soon_threadsafe(self._async_schedule_post_call_refresh)

    @callback
    def _async_schedule_post_call_refresh(self) -> None:
        """Event-loop-side half of _schedule_post_call_refresh()."""
        async_call_later(
            self.hass, POST_CALL_REFRESH_DELAY_SECONDS, self._async_refresh_after_call
        )

    async def _async_refresh_after_call(self, _now: Any = None) -> None:
        """Refresh the call-list coordinator, and the AB one if present."""
        await self._call_log_coordinator.async_request_refresh()
        if self._tam_coordinator is not None:
            await self._tam_coordinator.async_request_refresh()

    def record_failed_outgoing_call(self, pending: Mapping[str, str]) -> None:
        """Build and hand off a synthetic Call for a failed outgoing dial.

        Called by FritzBoxCallMonitor._parse() (same background thread as
        set_state()/_schedule_post_call_refresh() above) when a DISCONNECT
        arrives for a ConnectionID that reached CALL (dialing) but never
        CONNECT (talking) - i.e. an outgoing call that was busy, unanswered,
        or cancelled before pickup. Per Thorsten (confirmed on his own
        FRITZ!Box): such attempts never appear in the FRITZ!Box's own
        TR-064 call list at all, even with a zero duration - an outgoing
        call is only logged there once a connection was actually
        established. add_synthetic_outgoing_call() itself is a plain,
        lock-protected append, safe to call directly from this thread - see
        call_log.py for how it's merged into the "ausgehend" bucket on the
        next _fetch_calls() (including the already-scheduled post-call
        refresh triggered by set_state() for this very same DISCONNECT).
        """
        call = Call()
        call.Id = f"live-{pending['raw_date']}-{pending['number']}"
        call.Type = str(OUT_CALL_TYPE)
        call.Date = pending["call_date"]
        call.Duration = "0:00"
        call.Caller = pending["own_number"]
        call.Called = pending["number"]
        call.Device = pending["device"]
        call.Path = None
        call.outcome = CALL_OUTCOME_NOT_CONNECTED
        call.tam_message = None
        # Ein selbst getätigter, fehlgeschlagener Anruf kann per Definition
        # kein Spam sein - seit v1.0.6b1 wird call.spam auch für "echte"
        # (TR-064) Anrufe gesetzt (siehe call_log.py:_fetch_calls), daher
        # muss es hier für diese synthetischen Einträge ebenfalls existieren.
        call.spam = False
        self._call_log_coordinator.add_synthetic_outgoing_call(call)

    def record_missed_call(self, info: Mapping[str, str | bool]) -> None:
        """Fire EVENT_MISSED_CALL for an incoming call that was never answered.

        Called by FritzBoxCallMonitor._parse() (same background thread as
        set_state()/record_failed_outgoing_call()) when a DISCONNECT arrives
        for a ConnectionID that reached RINGING but never CONNECT/TALKING -
        i.e. a missed incoming call (nobody picked up, rejected, or it ended
        before pickup). Analog zum Anrufbeantworter-Event
        (EVENT_NEW_VOICEMAIL_MESSAGE) direkt als Automations-Auslöser nutzbar.

        Wird über ``loop.call_soon_threadsafe`` an den Event-Loop übergeben -
        exakt derselbe Thread-Übergabe-Mechanismus wie
        :meth:`_schedule_post_call_refresh` (der Callmonitor läuft in einem
        eigenen Hintergrund-Thread, ``bus.async_fire`` muss aber im Loop
        laufen).
        """
        if self.hass is None:
            return
        data = {
            "entry_id": self._config_entry_id,
            "number": info.get("number") or None,
            "name": info.get("name") or None,
            "own_number": info.get("own_number") or None,
            "device": info.get("device") or None,
            "date": info.get("date") or None,
            "vip": bool(info.get("vip", False)),
        }
        self.hass.loop.call_soon_threadsafe(
            self.hass.bus.async_fire, EVENT_MISSED_CALL, data
        )
        # Optional: Notification Center (seit v1.6.1), im Event-Loop.
        self.hass.loop.call_soon_threadsafe(self._notify_missed_call, data)

    @callback
    def _notify_missed_call(self, data: dict[str, Any]) -> None:
        """Verpassten Anruf ans Notification Center melden (Fehler stören nie)."""
        entry = self.hass.config_entries.async_get_entry(self._config_entry_id)
        notifications = getattr(getattr(entry, "runtime_data", None), "notifications", None)
        if notifications is None:
            return
        try:
            notifications.async_missed_call(data)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Meldung ans Notification Center fehlgeschlagen")

    def set_attributes(self, attributes: Mapping[str, str | bool]) -> None:
        """Set the state attributes."""
        self._attributes = {**attributes}

    def reverse_lookup_name(self, number: str) -> str:
        """Name per Rückwärtssuche (EXPERIMENTELL, seit v1.8.0) - blockierend, nur im Thread aufrufen.

        Leer, wenn die Rückwärtssuche aus ist oder nichts gefunden wurde.
        """
        reverse = getattr(self._call_log_coordinator, "reverse_lookup", None)
        if reverse is None or not reverse.enabled:
            return ""
        return reverse.lookup(number, use_budget=False)

    def update_caller_name(self, number: str, name: str) -> bool:
        """Namen des klingelnden Anrufers nachtragen, falls derselbe Anruf noch klingelt."""
        attributes = self._attributes
        if (
            self._attr_native_value != CallState.RINGING
            or attributes.get("type") != "incoming"
            or attributes.get("from") != number
        ):
            return False
        self._attributes = {**attributes, "from_name": name, "from_name_source": "reverse_lookup"}
        return True

    @property
    @override
    def extra_state_attributes(self) -> dict[str, str | list[str] | bool]:
        """Return the state attributes."""
        if self._prefixes:
            self._attributes[ATTR_PREFIXES] = self._prefixes
        return self._attributes

    def number_to_contact(self, number: str) -> Contact:
        """Return a contact for a given phone number."""
        return self._fritzbox_phonebook.get_contact(number)

    def update(self) -> None:
        """Update the phonebook if it is defined."""
        self._fritzbox_phonebook.update_phonebook()


class FritzBoxCallListSensor(CoordinatorEntity[FritzCallLogCoordinator], SensorEntity):
    """Historical call-list sensor: fritzbox_anrufe_eingehend/ausgehend/verpasst.

    Unlike :class:`FritzBoxCallSensor` (live status via the call monitor),
    this sensor is fed by :class:`FritzCallLogCoordinator`, which polls the
    FRITZ!Box call list via TR-064. Its state is the number of calls
    currently held, the full list is exposed as the ``calls`` attribute so
    it can be rendered as a table on a dashboard.
    """

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "Anrufe"

    def __init__(
        self,
        coordinator: FritzCallLogCoordinator,
        call_type: str,
        unique_id: str,
        phonebook_name: str,
        fritzbox_phonebook: FritzBoxPhonebook,
        device_info: DeviceInfo,
        config_entry_id: str,
    ) -> None:
        """Initialize the call-list sensor."""
        super().__init__(coordinator)
        self._call_type = call_type
        self._fritzbox_phonebook = fritzbox_phonebook
        self._config_entry_id = config_entry_id

        # translation_key selects the matching icon (icons.json) and the
        # localized name (strings.json, entity.sensor.fritzbox_anrufe_<type>).
        # NOTE: the resulting entity_id is auto-derived from the device name
        # plus this translated entity name (e.g.
        # "sensor.fritz_box_7590_eingehende_anrufe"), it is *not* forced to
        # literally read "fritzbox_anrufe_eingehend" - Home Assistant has no
        # supported hook for a config-entry/unique_id-based entity to dictate
        # its own object_id. If you want that exact entity_id, rename the
        # entity once in Settings -> Devices & Services -> Entities (gear
        # icon -> "Entity ID"); the rename persists in the entity registry.
        self._attr_translation_key = f"{DOMAIN}_{call_type}"
        self._attr_translation_placeholders = {"phonebook_name": phonebook_name}
        self._attr_unique_id = unique_id
        self._attr_device_info = device_info

    @property
    def _calls(self) -> list[Call]:
        """Return the raw Call objects for this sensor's call type."""
        if self.coordinator.data is None:
            return []
        return self.coordinator.data.calls(self._call_type)

    @property
    @override
    def native_value(self) -> int:
        """Return the number of calls currently held by this sensor."""
        return len(self._calls)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, list[dict[str, Any]]]:
        """Return the calls as a list of dicts, e.g. for a dashboard table."""
        return {"calls": [self._call_to_dict(call) for call in self._calls]}

    def _call_to_dict(self, call: Call) -> dict[str, Any]:
        """Convert one Call instance into a flat, table-friendly dict."""
        is_outgoing = self._call_type == CALL_TYPE_OUTGOING
        external_number = call.Called if is_outgoing else call.Caller
        own_number = call.Caller if is_outgoing else call.Called

        contact = None
        if external_number:
            contact = self._fritzbox_phonebook.get_contact(external_number)

        rev_name = getattr(call, "rev_name", None)
        duration = call.duration
        # "outcome" and "tam_message" are set by
        # FritzCallLogCoordinator._fetch_calls() (see
        # call_log.py:_classify_call/_find_matching_tam_message) as dynamic
        # attributes directly on the Call instance. "outcome" is used by the
        # dashboard card's optional "Weiterverarbeitung" row (since v1.0.3)
        # to pick an icon/action. For media_url, a confidently matched
        # tam_message is preferred - it points at the TAM sensor's own,
        # already real-hardware-confirmed media proxy (see http.py:
        # FritzBoxTamMediaView) instead of the newer, unconfirmed call-list
        # one; call.Path alone is only used as a fallback when no match was
        # found (e.g. the TAM coordinator hasn't polled yet).
        outcome = getattr(call, "outcome", None)
        tam_message = getattr(call, "tam_message", None)
        media_url = None
        if tam_message is not None and tam_message.Path:
            media_url = f"{TAM_MEDIA_URL_BASE}/{self._config_entry_id}/{tam_message.Index}"
        elif call.Path:
            media_url = f"{CALL_MEDIA_URL_BASE}/{self._config_entry_id}/{self._call_type}/{call.id}"
        return {
            "type": self._call_type,
            "date": call.date.isoformat() if isinstance(call.date, datetime) else None,
            "name": call.Name
            or (contact.name if contact and contact.name != UNKNOWN_NAME else None)
            or rev_name
            or (contact.name if contact else None),
            "number": external_number or None,
            "own_number": own_number or None,
            "device": call.Device or None,
            "duration": str(duration) if isinstance(duration, timedelta) else None,
            "vip": contact.vip if contact else False,
            "outcome": outcome,
            "media_url": media_url,
            # Seit v1.0.6b1 - siehe call_log.py:_fetch_calls/spam.py.
            "spam": bool(getattr(call, "spam", False)),
            # Seit v1.7.0: Name stammt aus der optionalen Rückwärtssuche.
            "reverse_lookup": bool(
                rev_name
                and not call.Name
                and not (contact and contact.name != UNKNOWN_NAME)
            ),
        }


class FritzBoxVoicemailSensor(CoordinatorEntity[FritzTamCoordinator], SensorEntity):
    """Answering-machine sensor: fritzbox_anrufe_anrufbeantworter.

    EXPERIMENTAL - see the module docstring in ``tam.py``. Fed by
    :class:`FritzTamCoordinator`, which polls the FRITZ!Box answering
    machine (TAM) message list via TR-064. Its state is the number of
    messages currently held, the full list (incl. a playable
    ``media_url`` per message, served by the authenticated proxy in
    ``http.py``) is exposed as the ``messages`` attribute.
    """

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "Nachrichten"
    _attr_icon = "mdi:voicemail"

    def __init__(
        self,
        coordinator: FritzTamCoordinator,
        unique_id: str,
        phonebook_name: str,
        fritzbox_phonebook: FritzBoxPhonebook,
        device_info: DeviceInfo,
        config_entry_id: str,
        translation_key: str = f"{DOMAIN}_{CALL_TYPES_VOICEMAIL[0]}",
        media_url_base: str = TAM_MEDIA_URL_BASE,
    ) -> None:
        """Initialize the answering-machine sensor.

        ``translation_key``/``media_url_base`` (seit v1.0.6b1) lassen diese
        Klasse ein zweites Mal für den zweiten Anrufbeantworter instanzi-
        ieren (siehe async_setup_entry oben) - Default-Werte entsprechen
        exakt dem bisherigen Verhalten für den ersten Anrufbeantworter.
        """
        super().__init__(coordinator)
        self._fritzbox_phonebook = fritzbox_phonebook
        self._config_entry_id = config_entry_id
        self._media_url_base = media_url_base

        self._attr_translation_key = translation_key
        self._attr_translation_placeholders = {"phonebook_name": phonebook_name}
        self._attr_unique_id = unique_id
        self._attr_device_info = device_info

    @property
    def _messages(self) -> list[TamMessage]:
        """Return the raw TamMessage objects currently held."""
        return self.coordinator.data or []

    @property
    @override
    def native_value(self) -> int:
        """Return the number of answering-machine messages currently held."""
        return len(self._messages)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, list[dict[str, Any]]]:
        """Return the messages as a list of dicts, e.g. for a dashboard."""
        return {"messages": [self._message_to_dict(message) for message in self._messages]}

    def _message_to_dict(self, message: TamMessage) -> dict[str, Any]:
        """Convert one TamMessage instance into a flat, table-friendly dict."""
        contact = None
        if message.Number:
            contact = self._fritzbox_phonebook.get_contact(message.Number)

        duration = message.duration
        media_url = (
            f"{self._media_url_base}/{self._config_entry_id}/{message.Index}"
            if message.Path
            else None
        )
        return {
            # Stable, externally-addressable id per message (the FRITZ!Box's
            # own TamMessage.Index) - new since the delete feature; previously
            # this value was only used internally to build media_url above,
            # with no way for a dashboard/automation to reference a specific
            # message at all.
            "id": message.Index,
            "name": _message_name(message, contact),
            # Name stammt aus der Rückwärtssuche (EXPERIMENTELL, seit v1.8.0).
            "reverse_lookup": _message_name_is_reverse(message, contact),
            "number": message.Number or None,
            "date": message.date.isoformat() if isinstance(message.date, datetime) else None,
            "duration": str(duration) if isinstance(duration, timedelta) else None,
            "new": bool(message.new),
            "vip": contact.vip if contact else False,
            "media_url": media_url,
            # Seit v1.0.6b1 - siehe voicemail.py:_async_update_data/spam.py.
            "spam": bool(getattr(message, "spam", False)),
        }

    async def async_delete_voicemail_message(self, message_id: str) -> None:
        """Handle the ``delete_voicemail_message`` entity service call."""
        await self.coordinator.delete_message(message_id)


class FritzBoxSettingsSensor(CoordinatorEntity[FritzSettingsCoordinator], SensorEntity):
    """Telefoniegeräte-Sensor (fritzbox_anrufe_einstellungen).

    EXPERIMENTELL (seit v1.3.0b0, erweitert v1.3.0b2) - siehe settings_data.py.
    Füttert den optionalen „Einstellungen"-Tab (Zahnrad) der Dashboard-Karte.
    Der Zustand ist die Anzahl der Telefoniegeräte; die eigentlichen Daten
    (Telefoniegeräte-Tabelle mit ausgehender/ankommender/interner Nummer,
    Rufnummern, DECT-Mobilteile) stehen in den Attributen. Das Telefonbuch wird
    seit v1.3.0b2 NICHT mehr ausgewertet (Nutzerwunsch: nicht editierbar/nicht
    vollständig darstellbar).
    """

    _attr_has_entity_name = True
    _attr_icon = "mdi:cog"

    def __init__(
        self,
        coordinator: FritzSettingsCoordinator,
        unique_id: str,
        phonebook_name: str,
        device_info: DeviceInfo,
        translation_key: str = f"{DOMAIN}_{SETTINGS_SENSOR_KEY}",
    ) -> None:
        """Initialize the settings sensor."""
        super().__init__(coordinator)
        self._attr_translation_key = translation_key
        self._attr_translation_placeholders = {"phonebook_name": phonebook_name}
        self._attr_unique_id = unique_id
        self._attr_device_info = device_info

    @property
    def _data(self) -> dict[str, Any]:
        return self.coordinator.data or {}

    @property
    @override
    def native_value(self) -> int:
        """Anzahl der Telefoniegeräte (einfacher Zustandswert).

        Fällt auf die Anzahl der DECT-Mobilteile zurück, falls die
        Telefoniegeräte-Tabelle (data.lua, experimentell) nicht abrufbar war.
        """
        data = self._data
        devices = data.get("devices")
        if devices:
            return len(devices)
        return len(data.get("dect_handsets", []))

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Telefoniegerätedaten für die Einstellungen-Kategorie."""
        data = self._data
        return {
            "devices": data.get("devices", []),
            "devices_fallback": data.get("devices_fallback", False),
            "numbers": data.get("numbers", []),
            "dect_handsets": data.get("dect_handsets", []),
            # Telefonbuch (nur lesend, seit v1.3.1 optional in der Karte anzeigbar).
            "contacts": data.get("contacts", []),
            "repeaters": data.get("repeaters", []),
            # Neu in v1.6.0.
            "clients": data.get("clients", []),
            "alarms": data.get("alarms", []),
            "deflections": data.get("deflections", []),
            "forwardings": data.get("forwardings"),
            "forward_options": data.get("forward_options"),
            "app": data.get("app", {}),
            # Neu in v1.6.1: Notification Center (Katalog + Schalterstand).
            "nc": self._nc_snapshot(),
        }

    def _nc_snapshot(self) -> dict[str, Any] | None:
        entry = getattr(self.coordinator, "config_entry", None)
        notifications = getattr(getattr(entry, "runtime_data", None), "notifications", None)
        return notifications.snapshot() if notifications is not None else None


class _VoicemailAggregateBase(SensorEntity):
    """Basis für Sensoren, die ALLE Anrufbeantworter-Coordinators zusammenfassen (v1.6.0)."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinators: list[FritzTamCoordinator],
        unique_id: str,
        phonebook_name: str,
        fritzbox_phonebook: FritzBoxPhonebook,
        device_info: DeviceInfo,
        translation_key: str,
    ) -> None:
        self._coordinators = coordinators
        self._fritzbox_phonebook = fritzbox_phonebook
        self._attr_translation_key = translation_key
        self._attr_translation_placeholders = {"phonebook_name": phonebook_name}
        self._attr_unique_id = unique_id
        self._attr_device_info = device_info

    async def async_added_to_hass(self) -> None:
        """Bei jeder Aktualisierung eines Anrufbeantworters neu berechnen."""
        await super().async_added_to_hass()
        for coordinator in self._coordinators:
            self.async_on_remove(coordinator.async_add_listener(self.async_write_ha_state))

    @property
    @override
    def available(self) -> bool:
        return any(c.last_update_success for c in self._coordinators)

    def _collected(self) -> list[dict[str, Any]]:
        """Alle Nachrichten aller Anrufbeantworter als flache Dicts (mit Slot)."""
        collected: list[dict[str, Any]] = []
        for slot, coordinator in enumerate(self._coordinators, start=1):
            for message in coordinator.data or []:
                contact = (
                    self._fritzbox_phonebook.get_contact(message.Number) if message.Number else None
                )
                duration = message.duration
                collected.append(
                    {
                        "slot": slot,
                        "date": message.date if isinstance(message.date, datetime) else None,
                        "number": message.Number or None,
                        "name": _message_name(message, contact),
                        "duration": str(duration) if isinstance(duration, timedelta) else None,
                        "new": bool(message.new),
                    }
                )
        return collected


class FritzBoxVoicemailStatsSensor(_VoicemailAggregateBase):
    """Anrufstatistik: Anzahl der Anrufbeantworter-Anrufe mit Datum und Uhrzeit (v1.6.0).

    Zustand = Gesamtzahl der gespeicherten Nachrichten; die Statistik (heute, 7/30
    Tage, neu, letzter Anruf, Tageswerte, Liste mit Datum/Uhrzeit) steht in den
    Attributen. Gezählt wird, was die FRITZ!Box aktuell speichert.
    """

    _attr_icon = "mdi:chart-box"
    _attr_native_unit_of_measurement = "Anrufe"

    def __init__(self, coordinators, unique_id, phonebook_name, fritzbox_phonebook, device_info) -> None:
        super().__init__(
            coordinators,
            unique_id,
            phonebook_name,
            fritzbox_phonebook,
            device_info,
            f"{DOMAIN}_{CALL_TYPE_STATS}",
        )

    def _stats(self) -> dict[str, Any]:
        now = dt_util.now().replace(tzinfo=None)
        return build_stats(self._collected(), now)

    @property
    @override
    def native_value(self) -> int:
        return len(self._collected())

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._stats()


class FritzBoxLastVoicemailSensor(_VoicemailAggregateBase):
    """Zeitstempel des letzten Anrufs auf dem Anrufbeantworter (v1.6.0)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:voicemail"

    def __init__(self, coordinators, unique_id, phonebook_name, fritzbox_phonebook, device_info) -> None:
        super().__init__(
            coordinators,
            unique_id,
            phonebook_name,
            fritzbox_phonebook,
            device_info,
            f"{DOMAIN}_{CALL_TYPE_LAST_VOICEMAIL}",
        )

    def _latest(self) -> dict[str, Any] | None:
        dated = [c for c in self._collected() if c["date"] is not None]
        return max(dated, key=lambda c: c["date"]) if dated else None

    @property
    @override
    def native_value(self) -> datetime | None:
        latest = self._latest()
        if latest is None:
            return None
        # Die FRITZ!Box liefert Ortszeit ohne Zeitzone.
        return latest["date"].replace(tzinfo=dt_util.get_default_time_zone())

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        latest = self._latest()
        if latest is None:
            return {}
        return {
            "number": latest["number"],
            "name": latest["name"],
            "duration": latest["duration"],
            "new": latest["new"],
            "slot": latest["slot"],
        }


class FritzBoxCallMonitor:
    """Event listener to monitor calls on the Fritz!Box."""

    def __init__(self, host: str, port: int, sensor: FritzBoxCallSensor) -> None:
        """Initialize Fritz!Box monitor instance."""
        self.host = host
        self.port = port
        self.connection: FritzMonitor | None = None
        self.stopped = ThreadingEvent()
        self._sensor = sensor
        # Dial attempts (CALL events) currently "in flight", keyed by the
        # callmonitor's own ConnectionID (line[2], stable across CALL ->
        # CONNECT/DISCONNECT for the same call, and distinct per line so
        # overlapping calls don't get mixed up) - cleared on CONNECT (the
        # call succeeded, the FRITZ!Box's own call list will log it
        # normally) or consumed on DISCONNECT with no prior CONNECT (see
        # _parse below and FritzBoxCallSensor.record_failed_outgoing_call).
        self._pending_outgoing: dict[str, dict[str, str]] = {}
        # Eingehende Anrufe, die gerade klingeln, gekeyt nach ConnectionID -
        # gesetzt bei RING, entfernt bei CONNECT (angenommen) und bei
        # DISCONNECT ausgewertet: ist beim DISCONNECT noch ein Eintrag da, wurde
        # nie angenommen = verpasster Anruf -> EVENT_MISSED_CALL (seit v1.5.0).
        self._pending_incoming: dict[str, dict[str, str | bool]] = {}

    def connect(self) -> None:
        """Connect to the Fritz!Box."""
        _LOGGER.debug("Setting up socket connection")
        try:
            self.connection = FritzMonitor(address=self.host, port=self.port)
            kwargs: dict[str, Any] = {
                "event_queue": self.connection.start(
                    reconnect_tries=50, reconnect_delay=120
                )
            }
            Thread(target=self._process_events, kwargs=kwargs).start()
        except OSError as err:
            self.connection = None
            _LOGGER.error(
                "Cannot connect to %s on port %s: %s", self.host, self.port, err
            )

    def _process_events(self, event_queue: queue.Queue[str]) -> None:
        """Listen to incoming or outgoing calls."""
        _LOGGER.debug("Connection established, waiting for events")
        while not self.stopped.is_set():
            try:
                event = event_queue.get(timeout=10)
            except queue.Empty:
                if (
                    not cast(FritzMonitor, self.connection).is_alive
                    and not self.stopped.is_set()
                ):
                    _LOGGER.error("Connection has abruptly ended")
                _LOGGER.debug("Empty event queue")
                continue
            else:
                _LOGGER.debug("Received event: %s", event)
                self._parse(event)
                sleep(1)

    def _reverse_lookup_ringing(self, connection_id: str, number: str) -> None:
        """Name eines klingelnden, unbekannten Anrufers suchen und nachtragen."""
        try:
            name = self._sensor.reverse_lookup_name(number)
        except Exception as ex:  # noqa: BLE001 - nie den Callmonitor stören
            _LOGGER.debug("Rückwärtssuche beim Klingeln fehlgeschlagen: %s", type(ex).__name__)
            return
        if not name:
            return
        pending = self._pending_incoming.get(connection_id)
        if pending is not None:
            pending["name"] = name
        if self._sensor.update_caller_name(number, name):
            self._sensor.schedule_update_ha_state()

    def _parse(self, event: str) -> None:
        """Parse the call information and set the sensor states."""
        line = event.split(";")
        df_in = "%d.%m.%y %H:%M:%S"
        df_out = "%Y-%m-%dT%H:%M:%S"
        call_date = datetime.strptime(line[0], df_in)
        isotime = call_date.strftime(df_out)
        # Same event timestamp, but reformatted to the minute-precision
        # "%d.%m.%y %H:%M" the FRITZ!Box's own TR-064 call list uses for
        # its Date field (see call_log.py:_find_matching_tam_message for
        # the other place this exact format matters) - used only if this
        # turns out to be a failed outgoing dial, see FritzState.CALL below.
        call_date_str = call_date.strftime("%d.%m.%y %H:%M")
        connection_id = line[2]
        att: dict[str, str | bool]
        if line[1] == FritzState.RING:
            self._sensor.set_state(CallState.RINGING)
            contact = self._sensor.number_to_contact(line[3])
            att = {
                "type": "incoming",
                "from": line[3],
                "to": line[4],
                "device": line[5],
                "initiated": isotime,
                "from_name": contact.name,
                "vip": contact.vip,
            }
            self._sensor.set_attributes(att)
            # Diesen eingehenden Anruf vormerken - beim DISCONNECT ohne
            # vorheriges CONNECT wird daraus ein „verpasster Anruf" (seit v1.5.0).
            self._pending_incoming[connection_id] = {
                "number": line[3],
                "own_number": line[4],
                "device": line[5],
                "date": isotime,
                "name": contact.name,
                "vip": contact.vip,
            }
            if contact.name == UNKNOWN_NAME:
                # Rückwärtssuche beim Klingeln (EXPERIMENTELL, seit v1.8.0):
                # blockierender Netzwerkaufruf, deshalb in eigenem Thread - der
                # Callmonitor darf nicht warten.
                Thread(
                    target=self._reverse_lookup_ringing,
                    args=(connection_id, str(line[3])),
                    daemon=True,
                ).start()
        elif line[1] == FritzState.CALL:
            self._sensor.set_state(CallState.DIALING)
            # Remember this dial attempt until we know whether it succeeds
            # (CONNECT) or not (DISCONNECT with no CONNECT in between) -
            # see those branches below.
            self._pending_outgoing[connection_id] = {
                "own_number": line[4],
                "number": line[5],
                "device": line[6],
                "raw_date": line[0],
                "call_date": call_date_str,
            }
            contact = self._sensor.number_to_contact(line[5])
            att = {
                "type": "outgoing",
                "from": line[4],
                "to": line[5],
                "device": line[6],
                "initiated": isotime,
                "to_name": contact.name,
                "vip": contact.vip,
            }
            self._sensor.set_attributes(att)
        elif line[1] == FritzState.CONNECT:
            self._sensor.set_state(CallState.TALKING)
            # This ConnectionID connected - a dial attempt that reaches
            # here succeeded, the FRITZ!Box's own call list will log it
            # normally, so nothing further to track for it.
            self._pending_outgoing.pop(connection_id, None)
            # Der Anruf wurde angenommen - also kein verpasster Anruf mehr.
            self._pending_incoming.pop(connection_id, None)
            contact = self._sensor.number_to_contact(line[4])
            att = {
                "with": line[4],
                "device": line[3],
                "accepted": isotime,
                "with_name": contact.name,
                "vip": contact.vip,
            }
            self._sensor.set_attributes(att)
        elif line[1] == FritzState.DISCONNECT:
            self._sensor.set_state(CallState.IDLE)
            pending = self._pending_outgoing.pop(connection_id, None)
            if pending is not None:
                # Reached CALL but never CONNECT for this ConnectionID - a
                # failed outgoing dial attempt (busy, unanswered, or
                # cancelled before pickup). See
                # FritzBoxCallSensor.record_failed_outgoing_call for why
                # this needs to be synthesized here at all.
                self._sensor.record_failed_outgoing_call(pending)
            # Eingehender Anruf, der klingelte, aber nie angenommen wurde
            # (kein CONNECT) = verpasster Anruf -> Event (seit v1.5.0).
            missed = self._pending_incoming.pop(connection_id, None)
            if missed is not None:
                self._sensor.record_missed_call(missed)
            att = {"duration": line[3], "closed": isotime}
            self._sensor.set_attributes(att)
        self._sensor.schedule_update_ha_state()
