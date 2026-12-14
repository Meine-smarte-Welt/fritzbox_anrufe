# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): cb112714569cbc63df3baa549d94afb17dc7593e790bc4c393eab10d51967fc7
"""The fritzbox_anrufe integration."""

import asyncio
from dataclasses import dataclass, field
import logging
from pathlib import Path
import time

import voluptuous as vol

from fritzconnection.core.exceptions import FritzConnectionException, FritzSecurityError
from fritzconnection.lib.fritzcall import FritzCall
from requests.exceptions import ConnectionError as RequestsConnectionError

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.loader import async_get_integration

from .alarm import AlarmError
from .base import FritzBoxPhonebook
from .call_forwarding import ForwardingError
from .deflection import DeflectionError
from .call_log import CallListDeleteError, FritzCallLogCoordinator
from .notifications import NC_TYPE_IDS, FritzNotifications
from .settings_data import FritzSettingsCoordinator
from .update_check import UpdateChecker
from .const import (
    CALL_TYPE_INCOMING,
    CALL_TYPE_LAST_VOICEMAIL,
    CALL_TYPE_LIVE,
    CALL_TYPE_MISSED,
    CALL_TYPE_OUTGOING,
    CALL_TYPE_STATS,
    CALL_TYPES_VOICEMAIL,
    CONF_PHONEBOOK,
    CONF_PREFIXES,
    CONF_TAM_COUNT,
    DOMAIN,
    PLATFORMS,
    SERIAL_NUMBER,
    SERVICE_CHECK_FOR_UPDATE,
    SERVICE_DELETE_CALL_LIST,
    SERVICE_COLLECT_DIAGNOSTICS,
    SERVICE_CREATE_CALL_FORWARDING,
    SERVICE_DELETE_CALL_FORWARDING,
    SERVICE_SET_CALL_FORWARDING_ENABLED,
    SERVICE_SET_ALARM_CLOCK,
    SERVICE_SET_ALARM_CLOCK_ENABLED,
    SERVICE_SET_DEFLECTION_ENABLED,
    SERVICE_SET_NC_ENABLED,
    SERVICE_SET_NC_TYPE,
    SETTINGS_SENSOR_KEY,
    SWITCH_TRANSLATION_KEYS_VOICEMAIL,
    TAM_MEDIA_URL_BASES,
    migrated_tam_count,
)
from .http import FritzBoxCallMediaView, FritzBoxTamMediaView, register_additional_tam_views
from .tam import TAM_INDICES, FritzTam
from .voicemail import FritzTamCoordinator

_LOGGER = logging.getLogger(__name__)

# --- Bundled Lovelace card (fritzbox-anrufe-card.js) -----------------------
#
# Served directly from this integration's "www" folder and registered with
# the frontend through exactly ONE path: a persisted Lovelace resource entry
# (see _async_ensure_lovelace_resource). Users do not have to add a Lovelace
# resource by hand. See www/fritzbox-anrufe-card.js.
#
# History: an earlier version (<=1.0.2b0) additionally called
# frontend.add_extra_js_url() to embed a <script type="module"> tag directly
# into index.html, on top of the Lovelace resource entry, as a belt-and-
# braces measure. That second path turned out to be actively harmful rather
# than just redundant: a browser executes a given *module URL* at most once
# and remembers it as "handled" regardless of whether the load actually
# succeeded. When the document-embedded load failed (observed with a
# client-side cached app shell / Companion App WebView, surviving even a
# full HA restart and a browser hard-reload), the URL was permanently marked
# as handled - so the Lovelace resource loader could never load it either,
# even though the resource entry itself was created correctly server-side.
# Diagnosed and confirmed by a user (marcedale) testing 1.0.2b0: the network
# tab's Initiator column showed the failed load attributed to the
# add_extra_js_url() path, while every other, reliably-loading card's
# Initiator was load_resource.ts - the Lovelace resource loader. Removing
# add_extra_js_url() so the resource entry is the only load path fixed it;
# confirmed stable across four Companion App restarts and repeated desktop
# hard-reloads afterwards.
_CARD_URL_BASE = "/fritzbox_anrufe_files"
_CARD_FILENAME = "fritzbox-anrufe-card.js"
_CARD_DIR = Path(__file__).parent / "www"
_CARD_STATIC_URL = f"{_CARD_URL_BASE}/{_CARD_FILENAME}"
_FRONTEND_REGISTERED_KEY = f"{DOMAIN}_frontend_registered"


async def _async_register_frontend_card(hass: HomeAssistant) -> None:
    """Serve and register the bundled fritzbox-anrufe-card Lovelace card.

    Idempotent / runs at most once per Home Assistant instance, even if
    multiple FRITZ!Box accounts (config entries) are set up.
    """
    if hass.data.get(_FRONTEND_REGISTERED_KEY):
        return

    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_CARD_URL_BASE, str(_CARD_DIR), False)]
        )
    except RuntimeError:
        # Already registered (e.g. integration reloaded without a full HA
        # restart) - safe to ignore, the static path is still serving.
        _LOGGER.debug("Static path for %s already registered", _CARD_URL_BASE)
    except Exception as ex:  # noqa: BLE001 - must not silently wedge setup
        _LOGGER.warning(
            "Konnte den statischen Pfad für die Dashboard-Karte (%s) nicht"
            " registrieren (%s) - die Karte ist ggf. nicht erreichbar. Wird"
            " beim nächsten Setup erneut versucht.",
            _CARD_URL_BASE,
            ex,
        )
        return  # don't mark as registered - retry on the next config entry/restart

    # Register (or update) the single, persisted Lovelace resource entry -
    # see the module comment above for why this is now the only load path.
    await _async_ensure_lovelace_resource(hass)

    # Only mark as done once every step above has at least been attempted -
    # if something above fails hard before this point, the whole block is
    # retried on the next config-entry setup / restart instead of being
    # silently skipped forever for the lifetime of this running instance.
    hass.data[_FRONTEND_REGISTERED_KEY] = True


async def _async_ensure_lovelace_resource(hass: HomeAssistant) -> None:
    """Register (or update) the card as the persisted Lovelace resource entry.

    The resource URL carries a `?v=<integration version>` query parameter,
    matching how HACS itself cache-busts its own managed resources (with a
    `?hacstag=...` parameter) - without it, browsers/companion apps can keep
    serving a stale cached copy of the module after an update. An existing
    entry is looked up by the URL *without* the query string and updated in
    place if the version changed, so an update never leaves a stale
    duplicate resource entry behind.

    Quietly does nothing if Lovelace isn't set up (yet), or is running in
    YAML mode (resources are then read-only and must be added manually to
    configuration.yaml - see README). Never raises - a failure here must not
    break the rest of the integration; the card can always be added as a
    manual resource as a fallback (see README).
    """
    lovelace_data = hass.data.get(LOVELACE_DATA)
    if lovelace_data is None:
        _LOGGER.debug(
            "Lovelace-Daten nicht gefunden - automatischer Ressourcen-"
            "Eintrag für %s übersprungen. Bitte bei Bedarf manuell unter"
            " Einstellungen -> Dashboards -> Ressourcen eintragen.",
            _CARD_STATIC_URL,
        )
        return

    resources = lovelace_data.resources
    if not hasattr(resources, "async_create_item"):
        # YAML-mode dashboards (ResourceYAMLCollection) manage resources
        # exclusively via configuration.yaml - nothing to create here.
        _LOGGER.debug(
            "Lovelace läuft im YAML-Modus - bitte %s bei Bedarf manuell als"
            " Ressource (Typ 'module') eintragen, siehe README.",
            _CARD_STATIC_URL,
        )
        return

    try:
        if not getattr(resources, "loaded", True):
            await resources.async_load()

        integration = await async_get_integration(hass, DOMAIN)
        target_url = f"{_CARD_STATIC_URL}?v={integration.version}"

        existing = next(
            (
                item
                for item in resources.async_items()
                if item.get("url", "").split("?", 1)[0] == _CARD_STATIC_URL
            ),
            None,
        )

        if existing is None:
            await resources.async_create_item(
                {"res_type": "module", "url": target_url}
            )
            _LOGGER.debug("Lovelace-Ressource für %s automatisch angelegt.", target_url)
        elif existing.get("url") != target_url:
            await resources.async_update_item(
                existing["id"], {"res_type": "module", "url": target_url}
            )
            _LOGGER.debug(
                "Lovelace-Ressource für %s auf %s aktualisiert.",
                _CARD_STATIC_URL,
                target_url,
            )
        else:
            _LOGGER.debug("Lovelace-Ressource für %s bereits aktuell.", target_url)
    except Exception as ex:  # noqa: BLE001 - best-effort, must not break setup
        _LOGGER.warning(
            "Konnte %s nicht automatisch als Lovelace-Ressource eintragen"
            " (%s) - bitte bei Bedarf manuell unter Einstellungen ->"
            " Dashboards -> Ressourcen hinzufügen (Typ 'module').",
            _CARD_STATIC_URL,
            ex,
        )


# --- Anrufbeantworter-Audio-Proxy (EXPERIMENTELL, siehe tam.py) ------------
_TAM_VIEW_REGISTERED_KEY = f"{DOMAIN}_tam_view_registered"


def _async_register_tam_view(hass: HomeAssistant) -> None:
    """Register the authenticated audio-proxy views, at most once.

    Two views share the same underlying download mechanism (see
    FritzBoxCallMediaView's docstring in http.py): one for the
    Anrufbeantworter-Sensor's own message list, one for a recording linked
    from a call-list entry's "Weiterverarbeitung" row (since v1.0.3).
    """
    if hass.data.get(_TAM_VIEW_REGISTERED_KEY):
        return
    hass.data[_TAM_VIEW_REGISTERED_KEY] = True
    hass.http.register_view(FritzBoxTamMediaView())
    hass.http.register_view(FritzBoxCallMediaView())
    # Seit v1.0.6b1 (Slot 2), seit v1.1.1 generalisiert auf Slot 2-5 (siehe
    # http.py:register_additional_tam_views). Immer alle 4 registriert
    # (kostet nichts, liefert einfach 404, solange der jeweilige Slot nicht
    # konfiguriert ist), damit eine spätere Aktivierung per Options-Flow
    # ohne HA-Neustart funktioniert.
    register_additional_tam_views(hass)


def _async_reserve_entity_ids(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    unique_id: str,
    *,
    tam_count: int = 1,
) -> None:
    """Reserve fixed, language-neutral entity_ids for the fritzbox_anrufe sensors.

    Home Assistant computes an entity's entity_id from its (translated,
    therefore language-dependent) display name and offers no supported hook
    on the entity itself to override that - `Entity.suggested_object_id` is
    a read-only property, there is no `_attr_suggested_object_id`.

    What Home Assistant *does* support: once an entity-registry entry for a
    given (domain, platform, unique_id) exists, the entity platform never
    recomputes its entity_id - it just reuses whatever is already
    registered. So we pre-create the registry entries here, before the
    sensor platform sets up, passing our own fixed `suggested_object_id`.
    This only affects entities that don't already have a registry entry
    (fresh installs, or after an entity was deleted) - already-registered
    entities keep their current entity_id untouched, exactly like a manual
    rename would (Settings -> Devices & Services -> Entities -> gear icon
    -> "Entity ID"). With more than one FRITZ!Box account configured, the
    second/third account's sensors get "_2"/"_3" suffixes, same as any
    other Home Assistant entity_id collision.

    ``tam_count`` (seit v1.1.1, ersetzt das vormalige binäre
    ``second_tam_enabled``) reserviert die entity_ids für alle konfigurierten
    Anrufbeantworter-Sensoren UND -Schalter (Slot 1 bis ``tam_count``, siehe
    const.py:CALL_TYPES_VOICEMAIL/SWITCH_TRANSLATION_KEYS_VOICEMAIL/
    MAX_TAM_COUNT) - identisches Muster wie zuvor, jetzt generisch über eine
    Schleife statt hartkodierter Einzelfälle für Slot 1/2.
    """
    registry = er.async_get(hass)
    reservations = {
        unique_id: f"{DOMAIN}_{CALL_TYPE_LIVE}",
        f"{unique_id}-{CALL_TYPE_INCOMING}": f"{DOMAIN}_{CALL_TYPE_INCOMING}",
        f"{unique_id}-{CALL_TYPE_OUTGOING}": f"{DOMAIN}_{CALL_TYPE_OUTGOING}",
        f"{unique_id}-{CALL_TYPE_MISSED}": f"{DOMAIN}_{CALL_TYPE_MISSED}",
    }
    for call_type in CALL_TYPES_VOICEMAIL[:tam_count]:
        reservations[f"{unique_id}-{call_type}"] = f"{DOMAIN}_{call_type}"
    # Einstellungen-Sensor (EXPERIMENTELL, seit v1.3.0b0).
    reservations[f"{unique_id}-{SETTINGS_SENSOR_KEY}"] = f"{DOMAIN}_{SETTINGS_SENSOR_KEY}"
    # Anrufstatistik (seit v1.6.0).
    reservations[f"{unique_id}-{CALL_TYPE_STATS}"] = f"{DOMAIN}_{CALL_TYPE_STATS}"
    reservations[f"{unique_id}-{CALL_TYPE_LAST_VOICEMAIL}"] = f"{DOMAIN}_{CALL_TYPE_LAST_VOICEMAIL}"
    for sensor_unique_id, suggested_object_id in reservations.items():
        registry.async_get_or_create(
            "sensor",
            DOMAIN,
            sensor_unique_id,
            suggested_object_id=suggested_object_id,
            config_entry=config_entry,
        )

    # Anrufbeantworter Ein/Aus-Schalter (seit v1.1.0, EXPERIMENTELL - siehe
    # switch.py). Eigene Registry-Domäne ("switch" statt "sensor"), daher
    # eine separate Reservierungsrunde - die unique_ids ("-switch"-Suffix)
    # müssen exakt zu denen in switch.py:async_setup_entry passen.
    switch_reservations = {
        f"{unique_id}-{call_type}-switch": translation_key
        for call_type, translation_key in zip(
            CALL_TYPES_VOICEMAIL[:tam_count],
            SWITCH_TRANSLATION_KEYS_VOICEMAIL[:tam_count],
            strict=True,
        )
    }
    for switch_unique_id, suggested_object_id in switch_reservations.items():
        registry.async_get_or_create(
            "switch",
            DOMAIN,
            switch_unique_id,
            suggested_object_id=suggested_object_id,
            config_entry=config_entry,
        )


# --- Services (seit v1.6.0), nur für Administratoren ----------------------
_SERVICES_REGISTERED_KEY = f"{DOMAIN}_services_registered"
_ATTR_ENTRY_ID = "entry_id"
_ATTR_INDEX = "index"
_ATTR_ENABLED = "enabled"
_ATTR_DEFLECTION_ID = "deflection_id"
_WEEKDAY_CHOICES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _loaded_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if getattr(entry, "runtime_data", None) is not None
    ]


def _resolve_runtime(hass: HomeAssistant, call: ServiceCall) -> "FritzBoxRuntimeData":
    """Passenden FRITZ!Box-Eintrag finden (``entry_id`` ist nur bei mehreren nötig)."""
    entries = _loaded_entries(hass)
    entry_id = call.data.get(_ATTR_ENTRY_ID)
    if entry_id:
        entries = [entry for entry in entries if entry.entry_id == entry_id]
    if not entries:
        raise ServiceValidationError("Kein passender FRITZ!Box-Anrufe-Eintrag gefunden.")
    if len(entries) > 1:
        raise ServiceValidationError(
            "Mehrere FRITZ!Box-Einträge vorhanden - bitte entry_id angeben."
        )
    return entries[0].runtime_data


def _settings(runtime: "FritzBoxRuntimeData") -> FritzSettingsCoordinator:
    if runtime.settings_coordinator is None:
        raise HomeAssistantError("Der Einstellungen-Coordinator ist nicht verfügbar.")
    return runtime.settings_coordinator


def _async_register_services(hass: HomeAssistant) -> None:
    """Weckruf-, Rufumleitungs- und Update-Services registrieren (einmalig)."""
    if hass.data.get(_SERVICES_REGISTERED_KEY):
        return
    hass.data[_SERVICES_REGISTERED_KEY] = True

    async def _alarm_enabled(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_set_alarm_enabled(call.data[_ATTR_INDEX], call.data[_ATTR_ENABLED])
        except AlarmError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _alarm_clock(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_set_alarm_clock(
                index=call.data[_ATTR_INDEX],
                time=call.data.get("time"),
                weekdays=call.data.get("weekdays"),
                name=call.data.get("name"),
                enabled=call.data.get(_ATTR_ENABLED),
            )
        except AlarmError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _deflection_enabled(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_set_deflection_enabled(
                call.data[_ATTR_DEFLECTION_ID], call.data[_ATTR_ENABLED]
            )
        except DeflectionError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _create_forwarding(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_create_forwarding(
                mode=call.data["mode"],
                target=call.data.get("target"),
                from_number=call.data.get("from_number"),
                dest_type=call.data["dest_type"],
                dest=call.data["dest"],
                own_number=call.data.get("own_number"),
                kind=call.data.get("kind"),
            )
        except ForwardingError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _forwarding_enabled(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_set_forwarding_enabled(call.data["uid"], call.data[_ATTR_ENABLED])
        except ForwardingError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _delete_forwarding(call: ServiceCall) -> None:
        settings = _settings(_resolve_runtime(hass, call))
        try:
            await settings.async_delete_forwarding(call.data["uid"])
        except ForwardingError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _check_update(call: ServiceCall) -> None:
        runtime = _resolve_runtime(hass, call)
        if runtime.update_checker is not None:
            await runtime.update_checker.async_info(force=True)
        if runtime.settings_coordinator is not None:
            await runtime.settings_coordinator.async_request_refresh()

    def _notifications(call: ServiceCall) -> FritzNotifications:
        runtime = _resolve_runtime(hass, call)
        if runtime.notifications is None:
            raise HomeAssistantError("Die Notification-Center-Anbindung ist nicht verfügbar.")
        return runtime.notifications

    async def _nc_enabled(call: ServiceCall) -> None:
        _notifications(call).async_set_master(call.data[_ATTR_ENABLED])

    async def _nc_type(call: ServiceCall) -> None:
        _notifications(call).async_set_type(call.data["nc_type"], call.data[_ATTR_ENABLED])

    async def _delete_call_list(call: ServiceCall) -> None:
        runtime = _resolve_runtime(hass, call)
        settings = _settings(runtime)
        try:
            await runtime.call_log_coordinator.async_delete_call_list(settings._post_clear_call_list)  # noqa: SLF001
        except CallListDeleteError as ex:
            raise HomeAssistantError(str(ex)) from ex

    async def _collect_diagnostics(call: ServiceCall) -> dict:
        settings = _settings(_resolve_runtime(hass, call))
        return await settings.async_collect_diagnostics()

    entry_id = {vol.Optional(_ATTR_ENTRY_ID): cv.string}
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_ALARM_CLOCK_ENABLED,
        _alarm_enabled,
        vol.Schema(
            {**entry_id, vol.Required(_ATTR_INDEX): vol.Coerce(int), vol.Required(_ATTR_ENABLED): cv.boolean}
        ),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_ALARM_CLOCK,
        _alarm_clock,
        vol.Schema(
            {
                **entry_id,
                vol.Required(_ATTR_INDEX): vol.Coerce(int),
                vol.Optional("time"): cv.string,
                vol.Optional("weekdays"): vol.All(cv.ensure_list, [vol.In(_WEEKDAY_CHOICES)]),
                vol.Optional("name"): cv.string,
                vol.Optional(_ATTR_ENABLED): cv.boolean,
            }
        ),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_CREATE_CALL_FORWARDING,
        _create_forwarding,
        vol.Schema(
            {
                **entry_id,
                vol.Required("mode"): vol.In(["to", "from", "all"]),
                vol.Optional("target"): cv.string,
                vol.Optional("from_number"): cv.string,
                vol.Required("dest_type"): vol.In(["number", "answering_machine", "phone"]),
                vol.Required("dest"): cv.string,
                vol.Optional("own_number"): cv.string,
                vol.Optional("kind"): cv.string,
            }
        ),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_CALL_FORWARDING_ENABLED,
        _forwarding_enabled,
        vol.Schema({**entry_id, vol.Required("uid"): cv.string, vol.Required(_ATTR_ENABLED): cv.boolean}),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_DELETE_CALL_FORWARDING,
        _delete_forwarding,
        vol.Schema({**entry_id, vol.Required("uid"): cv.string}),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_DEFLECTION_ENABLED,
        _deflection_enabled,
        vol.Schema(
            {
                **entry_id,
                vol.Required(_ATTR_DEFLECTION_ID): vol.Coerce(int),
                vol.Required(_ATTR_ENABLED): cv.boolean,
            }
        ),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_NC_ENABLED,
        _nc_enabled,
        vol.Schema({**entry_id, vol.Required(_ATTR_ENABLED): cv.boolean}),
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_SET_NC_TYPE,
        _nc_type,
        vol.Schema(
            {
                **entry_id,
                vol.Required("nc_type"): vol.In(NC_TYPE_IDS),
                vol.Required(_ATTR_ENABLED): cv.boolean,
            }
        ),
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_DELETE_CALL_LIST, _delete_call_list, vol.Schema({**entry_id})
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_CHECK_FOR_UPDATE, _check_update, vol.Schema({**entry_id})
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_COLLECT_DIAGNOSTICS,
        _collect_diagnostics,
        vol.Schema({**entry_id}),
        supports_response=SupportsResponse.ONLY,
    )


@dataclass
class FritzBoxRuntimeData:
    """Runtime data shared between the live call-monitor sensor, the

    call-list history sensors (fritzbox_anrufe_eingehend/ausgehend/verpasst)
    and the (experimental) answering-machine sensor (fritzbox_anrufe_anrufbeantworter).
    """

    phonebook: FritzBoxPhonebook
    call_log_coordinator: FritzCallLogCoordinator
    # Seit v1.1.1: bis zu 5 Anrufbeantworter (const.py:MAX_TAM_COUNT), Index 0
    # = primärer/erster Anrufbeantworter (TAM-Index "0" auf der FRITZ!Box).
    # Ersetzt die vormals festen Felder tam_coordinator/tam_coordinator_2 -
    # rein interne Laufzeitstruktur ohne Persistenz-/Kompatibilitäts-
    # Anforderung, daher als direkter Umbau statt zusätzlicher Alias-Felder.
    # Immer mindestens 1 Element (siehe async_setup_entry - MIN_TAM_COUNT).
    tam_coordinators: list[FritzTamCoordinator] = field(default_factory=list)
    # Einstellungen-Kategorie (Zahnrad-Tab der Karte, EXPERIMENTELL seit
    # v1.3.0b0) - Telefonie-/DECT-Geräte + Telefonbuch (lesend). Optional; kann
    # None sein, falls die Erstellung fehlschlägt.
    settings_coordinator: FritzSettingsCoordinator | None = None
    # Versionsprüfung gegen GitHub (seit v1.6.0), geteilt mit dem Settings-Coordinator.
    update_checker: UpdateChecker | None = None
    # Anbindung an das optionale Notification Center (seit v1.6.1).
    notifications: FritzNotifications | None = None


type FritzBoxCallMonitorConfigEntry = ConfigEntry[FritzBoxRuntimeData]


async def _async_timed_refresh(label: str, coordinator: DataUpdateCoordinator) -> None:
    """Einen ersten Abruf ausführen und die Dauer festhalten (Issue #11)."""
    started = time.monotonic()
    # async_refresh() statt async_config_entry_first_refresh() - eine
    # FRITZ!Box, die einen Slot, eine Berechtigung oder eine Aktion nicht hat,
    # lässt die betroffene Entität einfach "nicht verfügbar" (nie ein
    # Setup-Fehler).
    await coordinator.async_refresh()
    elapsed = time.monotonic() - started
    level = logging.WARNING if elapsed > 30 else logging.DEBUG
    _LOGGER.log(level, "Erster Abruf %s: %.1f s", label, elapsed)


async def _async_initial_refresh(runtime: "FritzBoxRuntimeData") -> None:
    """Erste Datenabrufe im Hintergrund (seit v1.8.0, vorher im Setup blockierend).

    Reihenfolge: Anrufbeantworter 1 zuerst - die Anrufliste gleicht ihre
    Einträge mit dessen Nachrichten ab (siehe call_log.py:
    ``_find_matching_tam_message``). Danach laufen alle übrigen Abrufe
    gleichzeitig; im Dauerbetrieb tun die Coordinators das ohnehin.
    """
    started = time.monotonic()
    tams = runtime.tam_coordinators
    try:
        await _async_timed_refresh("Anrufbeantworter 1", tams[0])
        jobs = [
            _async_timed_refresh(f"Anrufbeantworter {slot}", coordinator)
            for slot, coordinator in enumerate(tams[1:], start=2)
        ]
        jobs.append(_async_timed_refresh("Anrufliste", runtime.call_log_coordinator))
        if runtime.settings_coordinator is not None:
            jobs.append(_async_timed_refresh("Einstellungen", runtime.settings_coordinator))
        await asyncio.gather(*jobs)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001 - Hintergrundjob darf nie unbehandelt enden
        _LOGGER.exception("Erster Datenabruf fehlgeschlagen")
    # Erst nach dem ersten Datenabruf anmelden (Ausgangszustand der
    # Benachrichtigungen hängt an den Daten).
    if runtime.notifications is not None:
        runtime.notifications.async_start()
    _LOGGER.debug("Erster Datenabruf insgesamt: %.1f s", time.monotonic() - started)


async def async_setup_entry(
    hass: HomeAssistant, config_entry: FritzBoxCallMonitorConfigEntry
) -> bool:
    """Set up the fritzbox_anrufe platforms."""
    await _async_register_frontend_card(hass)
    _async_register_tam_view(hass)

    fritzbox_phonebook = FritzBoxPhonebook(
        host=config_entry.data[CONF_HOST],
        username=config_entry.data[CONF_USERNAME],
        password=config_entry.data[CONF_PASSWORD],
        phonebook_id=config_entry.data[CONF_PHONEBOOK],
        prefixes=config_entry.options.get(CONF_PREFIXES),
    )

    try:
        await hass.async_add_executor_job(fritzbox_phonebook.init_phonebook)
    except FritzSecurityError as ex:
        _LOGGER.error(
            (
                "User has insufficient permissions to access FRITZ!Box settings and"
                " its phonebooks: %s"
            ),
            ex,
        )
        return False
    except FritzConnectionException as ex:
        raise ConfigEntryAuthFailed from ex
    except RequestsConnectionError as ex:
        _LOGGER.error("Unable to connect to FRITZ!Box call monitor: %s", ex)
        raise ConfigEntryNotReady from ex

    # Anrufbeantworter (EXPERIMENTELL, siehe tam.py/voicemail.py). Same
    # "never block setup, just show as unavailable" treatment for every
    # Slot below - a missing permission or an unconfirmed TR-064 API shape
    # on the user's FRITZ!Box must not break the rest of the integration.
    # Seit v1.1.1: bis zu MAX_TAM_COUNT (5) Anrufbeantworter statt vormals
    # fest 1 oder 2 - siehe const.py:migrated_tam_count für die Migration
    # der alten, binären CONF_SECOND_TAM-Option. Slot 1 (Index 0) ist
    # zuerst initialisiert und zuerst aktualisiert, damit sein allererster
    # Abruf bereits TAM-Nachrichten für den Datum/Uhrzeit-Abgleich beim
    # Klassifizieren von Anrufen bereitstellt - siehe
    # call_log.py:_find_matching_tam_message (nutzt weiterhin ausschließlich
    # Slot 1, siehe unten).
    tam_count = migrated_tam_count(config_entry.options)
    if CONF_TAM_COUNT not in config_entry.options:
        # Einmaliges Zurückschreiben der migrierten Anzahl, damit der
        # Options-Flow ab dem ersten Öffnen nach diesem Update bereits den
        # korrekten Ausgangswert zeigt (siehe const.py:migrated_tam_count).
        hass.config_entries.async_update_entry(
            config_entry,
            options={**config_entry.options, CONF_TAM_COUNT: tam_count},
        )

    tam_coordinators: list[FritzTamCoordinator] = []
    for slot in range(tam_count):
        fritz_tam = FritzTam(fc=fritzbox_phonebook.fph.fc, index=TAM_INDICES[slot])
        tam_coordinators.append(
            FritzTamCoordinator(
                hass,
                config_entry,
                fritz_tam,
                media_url_base=TAM_MEDIA_URL_BASES[slot],
                tam_label=str(slot + 1),
            )
        )

    # Reuse the already-authenticated TR-064 connection opened for the
    # phonebook lookup instead of opening a second one just for the call list.
    fritz_call = FritzCall(fc=fritzbox_phonebook.fph.fc)
    call_log_coordinator = FritzCallLogCoordinator(
        hass, config_entry, fritz_call, tam_coordinator=tam_coordinators[0]
    )
    # Persistierte, erfolglose ausgehende Anrufe (seit v1.3.0b0) VOR dem ersten
    # Refresh laden, damit sie sofort in den "ausgehend"-Topf einfließen und
    # einen HA-Neustart überstehen - siehe call_log.py:async_load_synthetic().
    # (Nur lokaler Speicher, dauert Millisekunden.)
    await call_log_coordinator.async_load_synthetic()
    await call_log_coordinator.async_setup_reverse_lookup(fritzbox_phonebook)

    for tam_coordinator in tam_coordinators:
        tam_coordinator.reverse_source = call_log_coordinator
        tam_coordinator.phonebook = fritzbox_phonebook

    update_checker = UpdateChecker(hass)
    settings_coordinator = FritzSettingsCoordinator(
        hass, config_entry, fritzbox_phonebook, update_checker=update_checker
    )

    unique_id = f"{config_entry.data[SERIAL_NUMBER]}-{config_entry.data[CONF_PHONEBOOK]}"
    _async_reserve_entity_ids(hass, config_entry, unique_id, tam_count=tam_count)

    notifications = FritzNotifications(
        hass, config_entry, call_log_coordinator, settings_coordinator
    )

    config_entry.runtime_data = FritzBoxRuntimeData(
        phonebook=fritzbox_phonebook,
        call_log_coordinator=call_log_coordinator,
        tam_coordinators=tam_coordinators,
        settings_coordinator=settings_coordinator,
        update_checker=update_checker,
        notifications=notifications,
    )

    # Seit v1.8.0: Die ersten Datenabrufe (Anrufbeantworter, Anrufliste,
    # Einstellungen inkl. Versionsprüfung) blockieren den Start von Home
    # Assistant NICHT mehr (Issue #11: ca. 237 s Startzeit). Bis die Daten da
    # sind, stehen die Entitäten auf "nicht verfügbar" - wie bisher bei einem
    # fehlgeschlagenen ersten Abruf.
    for coordinator in (*tam_coordinators, call_log_coordinator, settings_coordinator):
        coordinator.last_update_success = False

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)
    _async_register_services(hass)

    # Wird beim Entladen des Eintrags automatisch abgebrochen.
    config_entry.async_create_background_task(
        hass,
        _async_initial_refresh(config_entry.runtime_data),
        name=f"{DOMAIN} erster Datenabruf",
    )

    return True


async def async_unload_entry(
    hass: HomeAssistant, config_entry: FritzBoxCallMonitorConfigEntry
) -> bool:
    """Unloading the fritzbox_anrufe platforms."""
    return await hass.config_entries.async_unload_platforms(config_entry, PLATFORMS)
