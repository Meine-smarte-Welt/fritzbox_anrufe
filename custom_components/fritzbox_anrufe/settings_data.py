# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): 6f23b9c8d97210cc197cf5675871f2a987abd21789c1dc54256b7c88a1c2109a
"""Telefonie-/Gerätedaten für die Einstellungen-Kategorie.

EXPERIMENTELL (seit v1.3.0b0) - siehe README. Diese Daten füttern den optionalen
„Einstellungen"-Tab (Zahnrad) der Dashboard-Karte.

Ziel: die **Telefoniegeräte** der FRITZ!Box auflisten (FRITZ!App Fon,
DECT-Telefone/-Repeater, FON-Telefone) mit Name und Anschluss. Es werden NUR
echte Telefoniegeräte übernommen (:func:`_is_telephony_entry`) - Heimnetz-/
Netzwerkgeräte (LAN/WLAN-Hosts wie PCs, Sonos, Hue …) werden herausgefiltert;
von mehreren Kandidatenlisten wird die mit den MEISTEN Telefonen gewählt.

Seit v1.3.0 werden **keine per-Gerät-Rufnummern** (ausgehend/ankommend/intern)
mehr ausgegeben: Diese Zuordnung liefert die FRITZ!Box nicht zuverlässig über
TR-064/data.lua (auch die Referenz FRITZ-Portal bildet sie nicht ab). Die
Anrufbeantworter-Zeilen samt Ein/Aus-Schalter erzeugt die KARTE aus ihrer
eigenen Konfiguration; das Telefonbuch wird bewusst nicht angezeigt.

Datenquellen (in dieser Reihenfolge zusammengeführt):

1. **Weboberflächen-Seite ``data.lua?page=fondevices``** (EXPERIMENTELL, seit
   v1.3.0b2). Genau diese Seite baut die FRITZ!Box-Oberfläche selbst für die
   Telefoniegeräte-Tabelle zusammen; sie liefert die pro Gerät zugeordneten
   ausgehenden/ankommenden Rufnummern und die internen **6xx-Nummern, die über
   die dokumentierten TR-064-Aktionen NICHT abrufbar sind. Der Zugriff nutzt
   dieselbe klassische Web-UI-Anmeldung (sid) wie der Anrufbeantworter-
   Download (:class:`~fritzconnection.core.fritzhttp.FritzHttp`, siehe
   ``voicemail.py``/``tam.py``). Das JSON-Format dieser Seite ist NICHT
   unabhängig bestätigt und variiert je FRITZ!OS-Version - :func:`parse_fon_devices`
   ist daher bewusst tolerant (mehrere Kandidaten-Schlüssel) und liefert bei
   unbekanntem Aufbau lieber weniger Felder als eine Ausnahme. Bei HTTP 200
   ohne verwertbaren Inhalt werden die obersten JSON-Schlüssel protokolliert
   (wie bei ``tam.py``), damit sich der Abrufweg gezielt an echte Hardware
   anpassen lässt.

2. **TR-064** als robuster Zusatz/Fallback (dieselbe Berechtigung wie die
   bereits funktionierende Anrufliste):
     - ``GetNumbers``          → Liste der Rufnummern (MSN) mit Namen/Typ
     - ``GetDECTHandsetList``  → IDs der angemeldeten DECT-Mobilteile
     - ``GetDECTHandsetInfo``  → Name je Mobilteil
   Liefert ``fondevices`` keine Gerätezeilen (Seite unbekannt, Rechte fehlen,
   HTTPS-only-Web-UI …), werden aus DECT-Mobilteilen + Rufnummern trotzdem
   minimale Gerätezeilen erzeugt, damit der Tab nicht leer bleibt.

Alle Netzabrufe sind defensiv gekapselt: Schlägt eine Teil-Abfrage fehl, bleibt
der betroffene Teil leer, statt den Sensor/das Setup scheitern zu lassen. Nur
wenn ausnahmslos ALLES fehlschlägt, meldet der Coordinator ``UpdateFailed``.
"""

from __future__ import annotations

from datetime import timedelta
import json
import logging
from xml.etree import ElementTree

from fritzconnection.core.exceptions import FritzConnectionException
from fritzconnection.core.fritzhttp import FritzHttp
from requests.exceptions import RequestException

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .alarm import AlarmError, read_alarm_clocks, set_alarm_clock, set_alarm_enabled
from .base import FritzBoxPhonebook
from .call_forwarding import (
    ForwardingError,
    create_rule,
    delete_rule,
    read_options as read_forward_options,
    read_rules,
    set_rule_enabled,
)
from .deflection import DeflectionError, read_deflections, set_deflection_enabled
from .const import VERSION
from .telephony import diagnostics as telephony_diagnostics, read_clients, read_numbers
from .update_check import UpdateChecker

_LOGGER = logging.getLogger(__name__)

SETTINGS_UPDATE_INTERVAL = timedelta(minutes=30)
# Weckrufe werden zwischendurch allein nachgelesen, damit eine Änderung am
# FRITZ!Fon (an/aus) in Home Assistant ankommt, ohne die schweren Einstellungsdaten
# alle paar Minuten zu holen (nur Aktionen GetNumberOfAlarmClocks/GetAlarmClock).
ALARM_REFRESH_INTERVAL = timedelta(minutes=2)

_ONTEL_SERVICE = "X_AVM-DE_OnTel:1"

# Weboberflächen-Seite, die die Telefoniegeräte-Tabelle liefert. Reihenfolge =
# Versuchsreihenfolge (verschiedene FRITZ!OS-Stände benennen sie leicht anders).
_FON_DEVICE_PAGES = ("telDev", "telDevices", "fondevices", "fonDevices", "dectRegDev")

# Kandidaten-Schlüssel, unter denen die Geräteliste im data.lua-JSON stehen kann.
_DEVICE_LIST_KEYS = ("fonDevices", "fondevices", "devices", "handsets", "mobiles", "rows")

# Kandidaten-Feldnamen je Gerät (defensiv, FRITZ!OS-abhängig).
_NAME_KEYS = ("name", "device_name", "devicename", "displayname", "title")
_TYPE_KEYS = ("type", "devtype", "kind", "class")
_OUTGOING_KEYS = ("outgoing", "out", "outgoingNumber", "msnOutgoing", "ausgehend")
_INCOMING_KEYS = (
    "incoming",
    "inComming",
    "incomming",
    "in",
    "incomingNumbers",
    "msnIncoming",
    "ankommend",
)
_INTERN_KEYS = ("intern", "internal", "internalNumbers", "internnumber", "internalnumber")

# Rohe Gerätetypen, die einen Anrufbeantworter kennzeichnen (Schalter anzeigen).
_TAM_TYPE_TOKENS = ("tam", "answer", "anrufbeantworter")

# Telefonie-Klassifizierung (seit v1.3.0b3): NUR echte Telefoniegeräte
# (Anrufbeantworter, FRITZ!App Fon, DECT-Telefone/-Repeater, FON-Telefone)
# sollen erscheinen - NICHT die Netzwerk-/Heimnetzgeräte (LAN/WLAN-Hosts wie
# PCs, Sonos, Hue …), die manche data.lua-Seiten in derselben Antwort mitliefern.
# Rückmeldung/Screenshots eines Nutzers zeigten, dass die vorherige, zu weite
# Heuristik die (längere) Hostliste erwischte.
_TELEPHONY_TYPE_TOKENS = (
    "dect",
    "fon",
    "tam",
    "isdn",
    "pots",
    "sip",
    "voip",
    "app",
    "handset",
    "mobilteil",
)
# Name-Marker, die ein Gerät eindeutig als Telefon ausweisen (falls der Typ
# nichts hergibt).
_TELEPHONY_NAME_TOKENS = (
    "fritz!fon",
    "fritzfon",
    "mobilteil",
    "handset",
    "anrufbeantworter",
    "app fon",
    "fritz!app",
    "dect",
    "telefon",
)
# Typen, die ein reines Netzwerk-/Heimnetzgerät markieren (werden verworfen,
# sofern das Gerät nicht zugleich klar als Telefon erkennbar ist).
_NETWORK_TYPE_TOKENS = (
    "lan",
    "wlan",
    "wifi",
    "wan",
    "ethernet",
    "powerline",
    "dlan",
    "plc",
    "usb",
    "guest",
    "any",
    "host",
    "smarthome",
    "ip",
)


def parse_numbers_xml(raw: str | None) -> list[dict[str, str]]:
    """Parse the ``NewNumberList`` XML from ``GetNumbers`` into plain dicts.

    Erwartetes Format (FRITZ!OS):
        <List><Item><Number>...</Number><Type>...</Type><Name>...</Name></Item>…</List>
    Unbekannte/fehlende Felder werden übersprungen bzw. leer gelassen; ein
    nicht parsebarer String ergibt eine leere Liste (defensiv).
    """
    if not raw or not raw.strip():
        return []
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError:
        return []
    numbers: list[dict[str, str]] = []
    for item in root.iter("Item"):
        number = (item.findtext("Number") or "").strip()
        if not number:
            continue
        numbers.append(
            {
                "number": number,
                "type": (item.findtext("Type") or "").strip(),
                "name": (item.findtext("Name") or "").strip(),
            }
        )
    return numbers


def parse_dect_id_list(raw: str | None) -> list[str]:
    """Zerlege ``NewDectIDList`` ("1,2,3") in eine bereinigte ID-Liste."""
    if not raw:
        return []
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def build_dect_handsets(
    ids: list[str], info_by_id: dict[str, dict[str, str]]
) -> list[dict[str, str]]:
    """Kombiniere DECT-IDs mit ihren (bereits abgerufenen) Info-Feldern."""
    handsets: list[dict[str, str]] = []
    for dect_id in ids:
        info = info_by_id.get(dect_id, {})
        handsets.append(
            {
                "id": dect_id,
                "name": (info.get("name") or f"DECT {dect_id}").strip(),
            }
        )
    return handsets


def _first(entry: dict, keys: tuple[str, ...]) -> str:
    """Erster nicht-leerer String unter den Kandidaten-Schlüsseln (rekursiv-tolerant)."""
    for key in keys:
        if key not in entry:
            continue
        value = entry[key]
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            joined = ", ".join(str(v).strip() for v in value if str(v).strip())
            if joined:
                return joined
            continue
        if isinstance(value, dict):
            # gelegentlich {"number": "..."} o. ä.
            nested = _first(value, ("number", "value", "msn", "name"))
            if nested:
                return nested
            continue
        text = str(value).strip()
        if text and text.lower() not in ("none", "null"):
            return text
    return ""


def _looks_like_device(entry: dict) -> bool:
    """Heuristik: sieht dieser Dict wie eine (irgendeine) Gerätezeile aus?

    Bewusst weit - dient nur dazu, im JSON überhaupt Geräte-Listen zu FINDEN.
    Die eigentliche Trennung „Telefon vs. Netzwerkgerät" macht
    :func:`_is_telephony_entry` (seit v1.3.0b3).
    """
    if not isinstance(entry, dict):
        return False
    has_name = bool(_first(entry, _NAME_KEYS))
    has_phone_field = any(
        key in entry for key in (*_OUTGOING_KEYS, *_INCOMING_KEYS, *_INTERN_KEYS, *_TYPE_KEYS)
    )
    return has_name and has_phone_field


def _is_telephony_entry(entry: dict) -> bool:
    """True nur für echte Telefoniegeräte (nicht für LAN/WLAN-Heimnetzgeräte).

    Seit v1.3.0b3. Grund: manche ``data.lua``-Seiten liefern in derselben
    Antwort eine (oft längere) Liste der Heimnetz-/Netzwerkgeräte mit (PCs,
    Sonos, Hue, NAS …, Typ ``lan``/``wlan``/``any``); die dürfen im
    Telefonie-Tab NICHT erscheinen. Ein Gerät gilt als Telefon, wenn sein Typ
    ODER Name klar telefonisch ist; ein reiner Netzwerk-Typ ohne solchen
    Telefon-Marker wird verworfen.
    """
    if not isinstance(entry, dict):
        return False
    raw_type = _first(entry, _TYPE_KEYS).lower()
    name = _first(entry, _NAME_KEYS).lower()
    blob = f"{raw_type} {name}"
    is_phone = (
        any(tok in raw_type for tok in _TELEPHONY_TYPE_TOKENS)
        or any(tok in name for tok in _TELEPHONY_NAME_TOKENS)
        or any(tok in blob for tok in _TAM_TYPE_TOKENS)
    )
    if is_phone:
        return True
    # Kein Telefon-Marker: nur behalten, wenn es auch nicht klar ein
    # Netzwerkgerät ist UND es eine per-Gerät-Rufnummer trägt (dann ist es
    # vermutlich doch ein Telefoniegerät mit unbekanntem Typ).
    is_network = any(tok in raw_type for tok in _NETWORK_TYPE_TOKENS) or any(
        key in entry for key in ("ip", "ipaddress", "ipv4", "mac", "UID", "uid")
    )
    if is_network:
        return False
    has_number = bool(
        _first(entry, _OUTGOING_KEYS)
        or _first(entry, _INCOMING_KEYS)
        or _first(entry, _INTERN_KEYS)
    )
    return has_number


def extract_embedded_devices(text: str) -> object:
    """Geräteliste aus der HTML-Antwort der Seite ``telDev`` lesen (FRITZ!OS 8).

    Die Box liefert dort kein JSON, sondern HTML mit eingebettetem Skript, in dem
    ``fonDevices: [ {...}, ... ]`` steht (an echter Hardware beobachtet, FRITZ!OS
    8.40). Die Liste wird per Klammerzählung (Zeichenketten beachtet) ausgeschnitten
    und als JSON gelesen; sonst ``{}``.
    """
    marker = "fonDevices"
    start = text.find(marker)
    while start >= 0:
        bracket = text.find("[", start)
        colon = text.find(":", start)
        if bracket > 0 and 0 < colon < bracket and not text[colon + 1 : bracket].strip():
            depth = 0
            in_string = False
            escaped = False
            for pos in range(bracket, len(text)):
                char = text[pos]
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        in_string = False
                    continue
                if char == '"':
                    in_string = True
                elif char == "[":
                    depth += 1
                elif char == "]":
                    depth -= 1
                    if depth == 0:
                        try:
                            return {"fonDevices": json.loads(text[bracket : pos + 1])}
                        except ValueError:
                            return {}
            return {}
        start = text.find(marker, start + len(marker))
    return {}


def format_intern(value: str) -> str:
    """Interne Nummer so zeigen, wie die FRITZ!Box sie wählt: ``610`` → ``**610``."""
    text = (value or "").strip()
    return f"**{text}" if text.isdigit() else text


def _find_device_lists(obj: object, depth: int = 0) -> list[list[dict]]:
    """Suche im JSON rekursiv nach Listen, die wie Gerätezeilen aussehen.

    Zuerst über die bekannten Schlüssel (:data:`_DEVICE_LIST_KEYS`), dann als
    letzte Rückfalllösung rekursiv über die gesamte Struktur - immer nur Listen,
    deren Elemente die :func:`_looks_like_device`-Heuristik erfüllen.
    """
    found: list[list[dict]] = []
    if depth > 6:
        return found
    if isinstance(obj, dict):
        for key in _DEVICE_LIST_KEYS:
            value = obj.get(key)
            if isinstance(value, list) and any(_looks_like_device(v) for v in value):
                found.append([v for v in value if isinstance(v, dict)])
        for value in obj.values():
            found.extend(_find_device_lists(value, depth + 1))
    elif isinstance(obj, list):
        if any(_looks_like_device(v) for v in obj):
            found.append([v for v in obj if isinstance(v, dict)])
        else:
            for value in obj:
                found.extend(_find_device_lists(value, depth + 1))
    return found


_TYPE_ANSCHLUSS = {
    "dect": "DECT",
    "fon": "FON",
    "pots": "FON",
    "isdn": "S0",
    "app": "LAN/WLAN",
    "ipphone": "LAN/WLAN",
    "iptv": "LAN/WLAN",
    "tam": "Anrufbeantworter",
}


def _anschluss_for(raw_type: str, name: str) -> str:
    """Menschlich lesbaren Anschluss aus rohem Typ/Namen ableiten (best effort)."""
    token = (raw_type or "").lower()
    for key, label in _TYPE_ANSCHLUSS.items():
        if key in token:
            return label
    low = (name or "").lower()
    if "anrufbeantworter" in low or low.startswith("ab"):
        return "Anrufbeantworter"
    if "mobilteil" in low or "dect" in low:
        return "DECT"
    if "app" in low:
        return "LAN/WLAN"
    return raw_type.strip() if raw_type else ""


def parse_fon_devices(payload: object) -> list[dict[str, object]]:
    """Normalisiere die (rohe) ``data.lua``-Geräteliste in Kartenzeilen.

    Tolerant gegenüber unterschiedlichen FRITZ!OS-Formaten: sucht die
    Geräteliste über bekannte Schlüssel bzw. per Heuristik und liest je Gerät
    Name/Typ/ausgehende/ankommende/interne Nummer aus mehreren Kandidaten-
    Feldnamen. Unbekanntes ergibt eine leere Liste (kein Fehler).
    """
    lists = _find_device_lists(payload)
    # Jede Kandidaten-Liste auf ECHTE Telefoniegeräte filtern (seit v1.3.0b3,
    # siehe _is_telephony_entry) und die Liste mit den MEISTEN Telefonen nehmen -
    # NICHT mehr die längste Rohliste (das war die (längere) Netzwerk-Hostliste).
    telephony_lists = [
        [e for e in lst if _is_telephony_entry(e)] for lst in lists
    ]
    telephony_lists = [lst for lst in telephony_lists if lst]
    devices: list[dict] = (
        max(telephony_lists, key=len) if telephony_lists else []
    )
    rows: list[dict[str, object]] = []
    for entry in devices:
        name = _first(entry, _NAME_KEYS)
        if not name:
            continue
        raw_type = _first(entry, _TYPE_KEYS)
        low = f"{raw_type} {name}".lower()
        is_tam = any(tok in low for tok in _TAM_TYPE_TOKENS)
        rows.append(
            {
                "name": name,
                "type": raw_type,
                "anschluss": _anschluss_for(raw_type, name),
                # Seit v1.6.0 wieder mit Rufnummern, aber als UNGEPRÜFT gekennzeichnet:
                # Die Felder stammen aus dem (nicht bestätigten, FRITZ!OS-abhängigen)
                # data.lua-JSON und sind leer, wenn die Box sie nicht liefert. Die
                # zuverlässigeren TR-064-Daten (IP-Telefone/Apps) kommen aus
                # ``clients`` und werden in _fetch() zusammengeführt.
                "outgoing": _first(entry, _OUTGOING_KEYS),
                "incoming": _first(entry, _INCOMING_KEYS),
                "intern": format_intern(_first(entry, _INTERN_KEYS)),
                "numbers_source": "data.lua",
                # FRITZ!Box „klingelt bei allen Nummern“ (Feld ``allin`` der Seite telDev).
                "ring_all": entry.get("allin") is True or str(entry.get("allin")).lower() in ("1", "true"),
                # ``is_tam`` bleibt, um AB-Einträge aus dieser Web-Geräteliste
                # zu erkennen; die eigentlichen Anrufbeantworter-Zeilen (inkl.
                # Ein/Aus-Schalter) erzeugt die Karte aus ihrer eigenen
                # Konfiguration (siehe _renderSettings()).
                "is_tam": is_tam,
            }
        )
    return rows


class FritzSettingsCoordinator(DataUpdateCoordinator[dict]):
    """Liest Telefonie-/Gerätedaten (EXPERIMENTELL, seit v1.3.0b0)."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        fritzbox_phonebook: FritzBoxPhonebook,
        update_checker: UpdateChecker | None = None,
    ) -> None:
        """Initialize the settings coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="fritzbox_anrufe settings",
            update_interval=SETTINGS_UPDATE_INTERVAL,
        )
        self.config_entry = config_entry
        self._phonebook = fritzbox_phonebook
        # Nur für den EXPERIMENTELLEN data.lua-Weg (Web-UI-sid + router_url),
        # exakt wie in voicemail.py für den Anrufbeantworter-Download.
        self._http = FritzHttp(fritzbox_phonebook.fph.fc)
        self.update_checker = update_checker
        self._alarm_watch_started = False

    def _ensure_alarm_watch(self) -> None:
        """Einmalig den Zwischenabruf der Weckrufe anmelden (endet mit dem Eintrag)."""
        if self._alarm_watch_started:
            return
        self._alarm_watch_started = True
        self.config_entry.async_on_unload(
            async_track_time_interval(self.hass, self._async_refresh_alarms, ALARM_REFRESH_INTERVAL)
        )

    async def _async_refresh_alarms(self, _now=None) -> None:
        """Nur die Weckrufe neu lesen und bei einer Änderung die Anzeige aktualisieren."""
        data = self.data
        if not data or not data.get("alarms"):
            return
        fresh = await self.hass.async_add_executor_job(self._fetch_alarms)
        # Ein leeres Ergebnis heißt „nicht lesbar“, nicht „alle gelöscht“: alte Werte bleiben.
        if fresh and fresh != data.get("alarms"):
            self.async_set_updated_data({**data, "alarms": fresh})

    # --- TR-064-Geräte/-Nummern (blocking, executor) ------------------------
    def _fetch_numbers(self) -> list[dict[str, str]]:
        # Seit v1.6.0 zuerst X_VoIP (laut AVM-Dokumentation Heimat von GetNumbers),
        # dann der bisherige OnTel-Weg als Rückfall.
        numbers = read_numbers(self._phonebook.fph.fc)
        if numbers:
            return numbers
        try:
            result = self._phonebook.fph.fc.call_action(_ONTEL_SERVICE, "GetNumbers")
        except (FritzConnectionException, RequestException, ValueError, KeyError) as ex:
            _LOGGER.debug("GetNumbers nicht verfügbar: %s", ex)
            return []
        return parse_numbers_xml(result.get("NewNumberList"))

    def _fetch_dect_handsets(self) -> list[dict[str, str]]:
        try:
            listing = self._phonebook.fph.fc.call_action(_ONTEL_SERVICE, "GetDECTHandsetList")
        except (FritzConnectionException, RequestException, ValueError, KeyError) as ex:
            _LOGGER.debug("GetDECTHandsetList nicht verfügbar: %s", ex)
            return []
        ids = parse_dect_id_list(listing.get("NewDectIDList"))
        info_by_id: dict[str, dict[str, str]] = {}
        for dect_id in ids:
            try:
                info = self._phonebook.fph.fc.call_action(
                    _ONTEL_SERVICE, "GetDECTHandsetInfo", NewDectID=int(dect_id)
                )
            except (FritzConnectionException, RequestException, ValueError, KeyError) as ex:
                _LOGGER.debug("GetDECTHandsetInfo(%s) nicht verfügbar: %s", dect_id, ex)
                continue
            info_by_id[dect_id] = {
                "name": str(info.get("NewHandsetName", "")).strip(),
            }
        return build_dect_handsets(ids, info_by_id)

    def _fetch_fon_devices(self) -> list[dict[str, object]]:
        """Hole die Telefoniegeräte-Tabelle über ``data.lua`` (EXPERIMENTELL).

        Broad gekapselt (wie ``voicemail.py:fetch_audio``), da dieser Web-UI-
        Weg noch nicht an echter Hardware bestätigt ist: jede Ausnahme führt zu
        einer leeren Liste (der Sensor fällt dann auf die TR-064-Daten zurück),
        niemals zu einem Setup-/Sensor-Fehler.
        """
        try:
            origin = self._http.router_url
        except Exception as ex:  # noqa: BLE001 - unbestätigter Pfad, siehe Docstring
            _LOGGER.debug("Einstellungen: FRITZ!Box-Webadresse unklar (%s)", ex)
            return []

        session = self._phonebook.fph.fc.session
        for sid in self._sid_candidates():
            if not sid:
                continue
            for page in _FON_DEVICE_PAGES:
                try:
                    response = session.post(
                        f"{origin}/data.lua",
                        data={
                            "sid": sid,
                            "page": page,
                            "lang": "de",
                            "xhr": "1",
                        },
                        timeout=15,
                    )
                except Exception as ex:  # noqa: BLE001 - siehe Docstring
                    _LOGGER.debug("data.lua?page=%s fehlgeschlagen: %s", page, ex)
                    continue
                if response.status_code != 200:
                    continue
                text = (response.text or "").strip()
                if text.startswith("{"):
                    try:
                        payload = response.json()
                    except ValueError:
                        continue
                else:
                    # FRITZ!OS 8: Seite ``telDev`` liefert HTML mit eingebetteter Liste.
                    payload = extract_embedded_devices(text)
                rows = parse_fon_devices(payload)
                if rows:
                    return rows
                # HTTP 200, aber kein verwertbarer Aufbau: oberste Schlüssel
                # protokollieren, damit sich das Format gezielt ergänzen lässt
                # (wie tam.py bei GetMessageList).
                top = sorted(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
                _LOGGER.debug(
                    "Einstellungen: data.lua?page=%s ohne erkennbare Geräteliste"
                    " (oberste Schlüssel: %s) - bitte als GitHub-Issue melden.",
                    page,
                    top,
                )
        return []

    def _sid_candidates(self):
        """Web-UI-sids zum Probieren liefern (wie voicemail.py._sid_candidates)."""
        try:
            yield from self._http._get_sid()  # noqa: SLF001 - siehe voicemail.py
        except Exception as ex:  # noqa: BLE001 - unbestätigter Login-Pfad
            _LOGGER.debug("Einstellungen: Web-UI-Anmeldung fehlgeschlagen (%s)", ex)
            return

    def _fallback_devices(
        self, handsets: list[dict[str, str]], numbers: list[dict[str, str]]
    ) -> list[dict[str, object]]:
        """Minimale Gerätezeilen aus TR-064-DECT/Rufnummern, falls data.lua leer.

        Ohne die ausgehende/ankommende/interne Zuordnung (die liefert nur
        ``fondevices``) - aber besser als eine leere Tabelle.
        """
        rows: list[dict[str, object]] = []
        for handset in handsets:
            rows.append(
                {
                    "name": handset.get("name") or f"DECT {handset.get('id', '')}",
                    "type": "dect",
                    "anschluss": "DECT",
                    "outgoing": "",
                    "incoming": "",
                    "intern": "",
                    "is_tam": False,
                    "tam_index": 0,
                }
            )
        return rows

    def _fetch_contacts(self) -> list[dict[str, object]]:
        """Telefonbuch-Kontakte (nur LESEN) - seit v1.3.1 wieder optional anzeigbar.

        Nutzt das bereits von der Integration geladene Telefonbuch
        (:attr:`FritzBoxPhonebook.contacts`, für die Namensauflösung ohnehin
        heruntergeladen) - daher KEIN zusätzlicher Netz-Abruf. Fehlt es (z. B.
        kein Telefonbuch gewählt), bleibt die Liste leer. Die Anzeige ist in der
        Karte per Option abschaltbar (show_settings_phonebook) und als
        eingeklapptes Accordion umgesetzt.
        """
        try:
            raw = getattr(self._phonebook, "contacts", None) or []
        except Exception:  # noqa: BLE001 - defensiv, nie das Setup scheitern lassen
            return []
        contacts: list[dict[str, object]] = []
        for contact in raw:
            name = str(getattr(contact, "name", "") or "").strip()
            numbers = [str(n).strip() for n in (getattr(contact, "numbers", None) or []) if str(n).strip()]
            if not name and not numbers:
                continue
            contacts.append({"name": name, "numbers": numbers})
        contacts.sort(key=lambda c: str(c["name"]).lower())
        return contacts

    def _fetch_clients(self) -> list[dict[str, str]]:
        try:
            return read_clients(self._phonebook.fph.fc)
        except Exception as ex:  # noqa: BLE001 - Zusatzdaten dürfen nie das Setup stören
            _LOGGER.warning("IP-Telefone (GetClients) nicht lesbar: %s", ex)
            return []

    def _fetch_alarms(self) -> list[dict[str, object]]:
        try:
            return read_alarm_clocks(self._phonebook.fph.fc)
        except Exception as ex:  # noqa: BLE001
            _LOGGER.debug("Weckruf nicht lesbar: %s", ex)
            return []

    def _fetch_deflections(self) -> list[dict[str, object]]:
        try:
            return read_deflections(self._phonebook.fph.fc)
        except Exception as ex:  # noqa: BLE001
            _LOGGER.warning("Rufumleitungen nicht lesbar (Service collect_diagnostics liefert Details): %s", ex)
            return []

    @staticmethod
    def _merge_internal_numbers(
        devices: list[dict[str, object]], clients: list[dict[str, str]]
    ) -> list[dict[str, object]]:
        """Interne/ausgehende/ankommende Nummern der IP-Telefone (TR-064) übernehmen.

        Zuordnung über den Gerätenamen. TR-064 kennt nur IP-Telefone/Apps; für
        andere Geräte bleiben die (ungeprüften) data.lua-Werte oder leer.
        Nicht zuordenbare IP-Telefone werden als eigene Zeile ergänzt.
        """
        by_name = {c["name"].strip().lower(): c for c in clients if c.get("name")}
        used: set[str] = set()
        for device in devices:
            client = by_name.get(str(device.get("name", "")).strip().lower())
            if not client:
                continue
            used.add(str(client["name"]).strip().lower())
            for key in ("intern", "outgoing", "incoming"):
                if client.get(key):
                    device[key] = format_intern(client[key]) if key == "intern" else client[key]
                    device["numbers_source"] = "tr064"
        for client in clients:
            name = str(client.get("name", "")).strip()
            if not name or name.lower() in used:
                continue
            devices.append(
                {
                    "name": name,
                    "type": "ip",
                    "anschluss": "IP-Telefon/App",
                    "outgoing": client.get("outgoing", ""),
                    "incoming": client.get("incoming", ""),
                    "intern": format_intern(client.get("intern", "")),
                    "numbers_source": "tr064",
                    "is_tam": False,
                    "tam_index": 0,
                }
            )
        return devices

    def _fetch(self) -> dict:
        numbers = self._fetch_numbers()
        clients = self._fetch_clients()
        dect = self._fetch_dect_handsets()
        devices = self._fetch_fon_devices()
        used_fallback = False
        if not devices:
            devices = self._fallback_devices(dect, numbers)
            used_fallback = bool(devices)
        devices = self._merge_internal_numbers(devices, clients)
        contacts = self._fetch_contacts()
        alarms = self._fetch_alarms()
        deflections = self._fetch_deflections()
        forwardings = self._fetch_forwardings()
        forward_options = self._fetch_forward_options() if forwardings is not None else None
        # Nur wenn ALLES leer ist, gilt die Aktualisierung als gescheitert.
        if not (numbers or dect or devices or contacts or clients or alarms or deflections):
            raise UpdateFailed(
                "Keine Telefonie-/Gerätedaten abrufbar"
                " (Aktion nicht unterstützt oder fehlende Berechtigung)"
            )
        return {
            "numbers": numbers,
            "clients": clients,
            "dect_handsets": dect,
            "devices": devices,
            # True, wenn die Gerätezeilen nur aus dem TR-064-Fallback stammen
            # (also OHNE data.lua-Zuordnung der Rufnummern) - die Karte zeigt
            # dann einen entsprechenden Hinweis.
            "devices_fallback": used_fallback,
            # Telefonbuch (nur lesend, seit v1.3.1 optional in der Karte anzeigbar).
            "contacts": contacts,
            "repeaters": [],
            # Neu in v1.6.0 (siehe alarm.py/deflection.py).
            "alarms": alarms,
            "deflections": deflections,
            "forwardings": forwardings,
            "forward_options": forward_options,
        }

    # --- Schreibzugriffe (Executor); nur über Services für Administratoren ----
    def _sync_diagnostics(self) -> dict:
        """Rohdaten für Fehlermeldungen: TR-064 und die Web-Oberflächen-Seiten.

        Nur lesend. Die Sitzungs-ID wird nie ausgegeben. Seiten ``telDevices``
        (Telefoniegeräte) und ``callHan`` (Rufbehandlung) werden gekürzt.
        """
        data: dict = {"version": VERSION, "tr064": telephony_diagnostics(self._phonebook.fph.fc), "webui": {}}
        try:
            origin = self._http.router_url
        except Exception as ex:  # noqa: BLE001
            data["webui"]["error"] = f"Webadresse unklar: {ex}"
            return data
        session = self._phonebook.fph.fc.session
        sids = [sid for sid in self._sid_candidates() if sid]
        if not sids:
            data["webui"]["error"] = "keine Web-Anmeldung möglich"
            return data
        for page in ("telDev", "callRedi", "telDevices", "callHan"):
            for sid in sids:
                try:
                    response = session.post(
                        f"{origin}/data.lua",
                        data={"sid": sid, "page": page, "lang": "de", "xhr": "1", "xhrId": "all"},
                        timeout=15,
                    )
                except Exception as ex:  # noqa: BLE001
                    data["webui"][page] = f"Fehler: {ex!r}"
                    continue
                text = (response.text or "").replace(sid, "<sid>")
                data["webui"][page] = {"status": response.status_code, "length": len(text), "text": text[:8000]}
                break
        return data

    async def async_collect_diagnostics(self) -> dict:
        return await self.hass.async_add_executor_job(self._sync_diagnostics)

    def _post_webui(self, form: dict[str, str]) -> bool:
        """Formular an ``/cgi-bin/webcm`` senden (EXPERIMENTELL, siehe alarm.py)."""
        try:
            origin = self._http.router_url
        except Exception as ex:  # noqa: BLE001
            _LOGGER.debug("Weckruf: FRITZ!Box-Webadresse unklar (%s)", ex)
            return False
        session = self._phonebook.fph.fc.session
        for sid in self._sid_candidates():
            if not sid:
                continue
            try:
                response = session.post(
                    f"{origin}/cgi-bin/webcm", data={**form, "sid": sid}, timeout=15
                )
            except Exception as ex:  # noqa: BLE001
                _LOGGER.debug("webcm fehlgeschlagen: %s", ex)
                continue
            if response.status_code == 200:
                return True
        return False

    def _post_data_lua(self, form: dict[str, str]) -> dict | None:
        """Formular an ``/data.lua`` senden und die JSON-Antwort liefern (oder ``None``)."""
        try:
            origin = self._http.router_url
        except Exception as ex:  # noqa: BLE001
            _LOGGER.debug("Rufumleitung: FRITZ!Box-Webadresse unklar (%s)", ex)
            return None
        session = self._phonebook.fph.fc.session
        for sid in self._sid_candidates():
            if not sid:
                continue
            try:
                response = session.post(
                    f"{origin}/data.lua", data={"lang": "de", **form, "sid": sid}, timeout=20
                )
                if response.status_code != 200:
                    continue
                return response.json()
            except Exception as ex:  # noqa: BLE001
                _LOGGER.debug("data.lua (%s) fehlgeschlagen: %s", form.get("page"), ex)
        return None

    def _post_clear_call_list(self, form: dict[str, str]) -> bool:
        """Anrufliste über ``/data.lua`` leeren (EXPERIMENTELL, seit v1.7.0).

        Die Antwort muss kein JSON sein; entscheidend ist HTTP 200. Ob wirklich
        geleert wurde, prüft der Aufrufer durch erneutes Lesen der Liste.
        """
        try:
            origin = self._http.router_url
        except Exception as ex:  # noqa: BLE001
            _LOGGER.debug("Anrufliste löschen: FRITZ!Box-Webadresse unklar (%s)", ex)
            return False
        session = self._phonebook.fph.fc.session
        for sid in self._sid_candidates():
            if not sid:
                continue
            try:
                response = session.post(
                    f"{origin}/data.lua", data={"lang": "de", **form, "sid": sid}, timeout=20
                )
            except Exception as ex:  # noqa: BLE001
                _LOGGER.debug("Anrufliste löschen fehlgeschlagen: %s", type(ex).__name__)
                continue
            if response.status_code == 200:
                return True
        return False

    def _fetch_forwardings(self) -> list[dict[str, object]] | None:
        try:
            return read_rules(self._post_data_lua)
        except Exception as ex:  # noqa: BLE001 - unbestätigter Weg, nie ein Setup-Fehler
            _LOGGER.debug("Rufumleitungen (Web-Oberfläche) nicht lesbar: %s", ex)
            return None

    def _fetch_forward_options(self) -> dict | None:
        try:
            return read_forward_options(self._post_data_lua)
        except Exception as ex:  # noqa: BLE001
            _LOGGER.debug("Auswahllisten der Rufumleitung nicht lesbar: %s", ex)
            return None

    def _sync_forward_options(self) -> dict:
        return read_forward_options(self._post_data_lua)

    def _sync_create_forwarding(self, **kwargs) -> dict:
        return create_rule(self._post_data_lua, **kwargs)

    def _sync_set_forwarding_enabled(self, uid: str, enabled: bool) -> dict:
        return set_rule_enabled(self._post_data_lua, uid, enabled)

    def _sync_delete_forwarding(self, uid: str) -> None:
        delete_rule(self._post_data_lua, uid)

    async def _async_forwarding_call(self, func, *args, **kwargs):
        try:
            return await self.hass.async_add_executor_job(lambda: func(*args, **kwargs))
        finally:
            await self.async_request_refresh()

    async def async_forward_options(self) -> dict:
        return await self.hass.async_add_executor_job(self._sync_forward_options)

    async def async_create_forwarding(self, **kwargs) -> dict:
        """Rufumleitung anlegen (EXPERIMENTELL, mit Rücklese-Prüfung)."""
        return await self._async_forwarding_call(self._sync_create_forwarding, **kwargs)

    async def async_set_forwarding_enabled(self, uid: str, enabled: bool) -> dict:
        return await self._async_forwarding_call(self._sync_set_forwarding_enabled, uid, enabled)

    async def async_delete_forwarding(self, uid: str) -> None:
        await self._async_forwarding_call(self._sync_delete_forwarding, uid)

    def _sync_set_alarm_enabled(self, index: int, enabled: bool) -> None:
        set_alarm_enabled(self._phonebook.fph.fc, index, enabled)

    def _sync_set_alarm_clock(self, **kwargs) -> dict:
        return set_alarm_clock(self._phonebook.fph.fc, self._post_webui, **kwargs)

    def _sync_set_deflection_enabled(self, deflection_id: int, enabled: bool) -> dict:
        return set_deflection_enabled(self._phonebook.fph.fc, deflection_id, enabled)

    async def async_set_alarm_enabled(self, index: int, enabled: bool) -> None:
        """Weckruf ein-/ausschalten (TR-064, dokumentiert)."""
        await self.hass.async_add_executor_job(self._sync_set_alarm_enabled, index, enabled)
        await self.async_request_refresh()

    async def async_set_alarm_clock(self, **kwargs) -> dict:
        """Weckruf konfigurieren (EXPERIMENTELL, mit Rücklese-Prüfung)."""
        try:
            return await self.hass.async_add_executor_job(
                lambda: self._sync_set_alarm_clock(**kwargs)
            )
        finally:
            await self.async_request_refresh()

    async def async_set_deflection_enabled(self, deflection_id: int, enabled: bool) -> dict:
        """Rufumleitung ein-/ausschalten (TR-064, dokumentiert)."""
        try:
            return await self.hass.async_add_executor_job(
                self._sync_set_deflection_enabled, deflection_id, enabled
            )
        finally:
            await self.async_request_refresh()

    async def _async_update_data(self) -> dict:
        """Fetch settings data (executor job) plus the (cached) version info."""
        data = await self.hass.async_add_executor_job(self._fetch)
        self._ensure_alarm_watch()
        if self.update_checker is not None:
            data["app"] = await self.update_checker.async_info()
        return data
