# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): 2708f04ec5f48e2e3734f5b731bc1cf0fe201b7dcd9dc99d7b67018b5709ebb9
"""Constants for the AVM Fritz!Box call monitor integration."""

from collections.abc import Mapping
from enum import StrEnum
from typing import Any, Final

from homeassistant.const import Platform


class FritzState(StrEnum):
    """Fritz!Box call states."""

    RING = "RING"
    CALL = "CALL"
    CONNECT = "CONNECT"
    DISCONNECT = "DISCONNECT"


ATTR_PREFIXES = "prefixes"

FRITZ_ATTR_NAME = "name"
FRITZ_ATTR_SERIAL_NUMBER = "Serial"

# Anzeigename für Anrufer/Angerufene ohne Telefonbuch-Eintrag - erscheint
# so direkt in Sensor-Attributen (calls[].name, Live-Attribute from_name/
# to_name/with_name) und damit auch in der Dashboard-Karte.
UNKNOWN_NAME = "Unbekannt"
SERIAL_NUMBER = "serial_number"
REGEX_NUMBER = r"[^\d\+]"

CONF_PHONEBOOK = "phonebook"
CONF_PHONEBOOK_NAME = "phonebook_name"
CONF_PREFIXES = "prefixes"

DEFAULT_HOST = "169.254.1.1"  # IP valid for all Fritz!Box routers
DEFAULT_PORT = 1012
DEFAULT_USERNAME = "admin"
DEFAULT_PHONEBOOK = 0
DEFAULT_NAME = "Phone"

DOMAIN: Final = "fritzbox_anrufe"

# Version dieser Integration (seit v1.6.0 hier zentral; manifest.json und
# CARD_VERSION in der Karte werden beim Release identisch gesetzt) und
# GitHub-Repository für die Versionsprüfung (update_check.py).
VERSION: Final = "1.7.0"
GITHUB_REPO: Final = "Meine-smarte-Welt/fritzbox_anrufe"
GITHUB_RELEASES_URL: Final = f"https://github.com/{GITHUB_REPO}/releases"
MANUFACTURER: Final = "FRITZ!"

# Meine smarte Welt: Abo, Unterstützen, Rückmeldung (Hinweis im Einrichtungs- und Optionsdialog).
YOUTUBE_SUB_URL: Final = "https://www.youtube.com/@meinesmartewelt?sub_confirmation=1"
SUPPORT_URL: Final = "https://meinesmartewelt.de/linktree"
FEEDBACK_URL: Final = "https://feedback.meinesmartewelt.de/"

# Noch nicht bestätigte Funktionen - schlüsselgleich mit EXPERIMENTAL in der Karte
# und mit EXPERIMENTELL.md.
EXPERIMENTAL_FEATURES: Final = (
    "reverse_lookup",
    "delete_call_list",
    "tel_links",
    "search_grouping",
    "own_multiselect",
    "statistics",
    "tam_delete",
    "tam_switch",
    "tam_event",
    "multi_tam",
    "settings_devices",
    "numbers",
    "alarm_toggle",
    "alarm_edit",
    "forwarding",
    "update_check",
    "notification_center",
)

PLATFORMS = [Platform.SENSOR, Platform.SWITCH]

# --- Anruflisten-Verlaufssensoren (fritzbox_anrufe_eingehend/ausgehend/verpasst) ---
# sowie der Live-Callmonitor-Sensor (fritzbox_anrufe_live). Diese Suffixe
# werden nur für den *translation_key* (übersetzter Anzeigename + Icon)
# verwendet, nicht für die technische entity_id - siehe Kommentar in
# sensor.py für Details, warum Home Assistant das nicht anders unterstützt.

CALL_TYPE_INCOMING = "eingehend"
CALL_TYPE_OUTGOING = "ausgehend"
CALL_TYPE_MISSED = "verpasst"
CALL_TYPE_LIVE = "live"

CALL_TYPES = (CALL_TYPE_INCOMING, CALL_TYPE_OUTGOING, CALL_TYPE_MISSED)

# Einstellungen-Sensor (fritzbox_anrufe_einstellungen) - EXPERIMENTELL, seit
# v1.3.0b0. Füttert den optionalen „Einstellungen"-Tab (Zahnrad) der Karte mit
# Telefonie-/DECT-Geräten und (nur lesend) dem Telefonbuch, siehe
# settings_data.py. Standardmäßig auf der Karte ausgeblendet (show_settings).
SETTINGS_SENSOR_KEY = "einstellungen"

# --- Anrufbeantworter-Sensor (fritzbox_anrufe_anrufbeantworter) - EXPERIMENTELL ---
# Deckt nur Anrufbeantworter/Sprachnachrichten ab, bewusst kein Fax (siehe
# tam.py/voicemail.py). Kein Bestandteil von CALL_TYPES, da dieser Sensor
# keine eigene Anzahl/Tage-Verlaufskonfiguration hat (siehe config_flow.py).
CALL_TYPE_VOICEMAIL = "anrufbeantworter"

# Basis-URL des authentifizierten HTTP-Proxys, über den Anrufbeantworter-
# Aufnahmen im Dashboard abgespielt werden (siehe http.py). Vollständiger
# Pfad: f"{TAM_MEDIA_URL_BASE}/{config_entry_id}/{message_index}".
TAM_MEDIA_URL_BASE = "/api/fritzbox_anrufe/tam_media"

# Analoge Proxy-Route für Sprachnachrichten, die über einen Eintrag der
# Anruflisten-Sensoren (nicht über den Anrufbeantworter-Sensor) erreicht
# werden - siehe http.py:FritzBoxCallMediaView und die "Weiterverarbeitung"
# in der Dashboard-Karte (CALL_OUTCOME_VOICEMAIL). Vollständiger Pfad:
# f"{CALL_MEDIA_URL_BASE}/{config_entry_id}/{call_type}/{call_id}".
CALL_MEDIA_URL_BASE = "/api/fritzbox_anrufe/call_media"

# --- "Weiterverarbeitung" (optionale Zusatzzeile pro Anruf in der Karte) --
# Klassifiziert, wie ein einzelner Anruf ausgegangen ist - zusätzlich zur
# (weiterhin bestehenden) Zuordnung zu genau einem der drei
# Anruflisten-Sensoren (eingehend/ausgehend/verpasst). Siehe call_log.py
# für die Klassifizierungslogik und ihre Grenzen (Fehlerbehebung in der
# README).
#
# Der von der FRITZ!Box selbst gemeldete "Gerät"-Wert (Call.Device) für
# einen an den eingebauten Anrufbeantworter weitergeleiteten Anruf - von
# Thorsten an echter Hardware bestätigt. Zuverlässigeres Signal für "ging
# zum Anrufbeantworter" als das bloße Vorhandensein von Call.Path (das bei
# solchen Anrufen nicht immer gesetzt ist), siehe call_log.py:_classify_call.
DEVICE_ANSWERING_MACHINE = "Anrufbeantworter"

# Eingehend: nur "beantwortet" möglich (per Person angenommen) - Anrufe,
# die zum Anrufbeantworter gingen (Device == DEVICE_ANSWERING_MACHINE) oder
# abgewiesen wurden, zählen seit Version 1.0.3 komplett als "verpasst",
# nicht mehr als "eingehend".
CALL_OUTCOME_ANSWERED = "beantwortet"
# Verpasst, mit aufgenommener Nachricht vs. ohne: seit 1.0.3 nicht mehr nur
# anhand von Call.Path entschieden, sondern zusätzlich anhand eines
# Datum/Uhrzeit- (und, falls vorhanden, Rufnummer-)Abgleichs mit den
# tatsächlichen Anrufbeantworter-Nachrichten (siehe
# call_log.py:_find_matching_tam_message) - ein deutlich verlässlicheres
# Signal als das call-list-eigene Path-Feld allein.
CALL_OUTCOME_VOICEMAIL = "anrufbeantworter"
# Ging zum Anrufbeantworter (Device == DEVICE_ANSWERING_MACHINE), aber es
# wurde keine Nachricht gefunden - z. B. weil der Anrufer aufgelegt hat,
# bevor die Ansage zu Ende war. Getrennt von CALL_OUTCOME_UNREACHED (siehe
# unten), seit Thorsten darauf hinwies, dass der bisherige gemeinsame Text
# "Nicht erreicht" für diesen Fall irreführend war - der Anruf KAM ja beim
# Anrufbeantworter an, nur eben ohne Sprachnachricht.
CALL_OUTCOME_NO_VOICEMAIL = "keine_nachricht"
# Ging NICHT zum Anrufbeantworter (z. B. von der FRITZ!Box abgewiesen, oder
# schlicht nie angenommen und kein Anrufbeantworter aktiv/erreichbar) - hier
# bleibt "nicht erreicht" zutreffend. Die FRITZ!Box-Anrufliste unterscheidet
# innerhalb von CALL_OUTCOME_NO_VOICEMAIL weiterhin nicht zuverlässig
# zwischen "vor dem Anrufbeantworter aufgelegt" und "Anrufbeantworter
# erreicht, aber keine Nachricht hinterlassen" - siehe README.
CALL_OUTCOME_UNREACHED = "nicht_erreicht"
# Ausgehend: nur Verbindungsdauer > 0 ist zuverlässig auswertbar - eine
# Unterscheidung zwischen "besetzt" und "niemand nimmt ab" liefert die
# FRITZ!Box-Anrufliste nicht (siehe README, Fehlerbehebung).
CALL_OUTCOME_CONNECTED = "verbunden"
CALL_OUTCOME_NOT_CONNECTED = "nicht_verbunden"

# --- Zusätzliche Aktualisierung nach einem Gespräch --------------------
# Neben der regulären 5-Minuten-Pollingintervalle beider Coordinator
# (CALL_LOG_UPDATE_INTERVAL/TAM_UPDATE_INTERVAL) löst der Live-Callmonitor-
# Sensor (FritzBoxCallSensor, siehe sensor.py) zusätzlich eine gezielte
# Aktualisierung aus, sobald sein Zustand nach einem Klingeln/Wählen/
# Gespräch wieder auf "idle" wechselt - deckt damit auch verpasste Anrufe
# ab, nicht nur tatsächlich geführte Gespräche. Die kurze Verzögerung gibt
# der FRITZ!Box Zeit, den Anrufliste-Eintrag zu finalisieren bzw. eine ggf.
# aufgezeichnete Nachricht zu verarbeiten, bevor abgefragt wird.
POST_CALL_REFRESH_DELAY_SECONDS: Final = 5

# Konfigurierbare Verlaufstiefe der drei Anruflisten-Sensoren - jeder Typ
# (eingehend/ausgehend/verpasst) hat seine EIGENEN, unabhängig einstellbaren
# Optionen (Options-Flow UND bereits bei der Erst-Einrichtung).
CALL_LOG_LIMIT_COUNT: Final = "count"
CALL_LOG_LIMIT_DAYS: Final = "days"

DEFAULT_CALL_LOG_LIMIT_TYPE = CALL_LOG_LIMIT_COUNT
DEFAULT_CALL_LOG_COUNT = 10
DEFAULT_CALL_LOG_DAYS = 7

MIN_CALL_LOG_DAYS = 1
MAX_CALL_LOG_DAYS = 90

# Feste Auswahlwerte für das "Anzahl"-Dropdown (pro Sensor).
CALL_LOG_COUNT_PRESETS: Final[tuple[int, ...]] = (5, 10, 20, 50, 100, 200)

# Wie viele Tage Rohdaten (alle Anruftypen gemischt) pro Aktualisierung von
# der FRITZ!Box geladen werden, bevor sie clientseitig je Sensor nach dessen
# eigener Einstellung (Anzahl oder Tage) gefiltert werden. Die FRITZ!Box/
# fritzconnection-API kennt keinen "letzte N Anrufe von Typ X"-Parameter,
# sondern begrenzt immer den gemischten Gesamtabruf - siehe call_log.py.
SHARED_CALL_LOG_FETCH_DAYS: Final = MAX_CALL_LOG_DAYS


def conf_call_log_limit_type(call_type: str) -> str:
    """Options-Key: Anzahl- oder Tage-Modus für einen Anruflisten-Sensor."""
    return f"call_log_limit_type_{call_type}"


def conf_call_log_count(call_type: str) -> str:
    """Options-Key: max. Anzahl Einträge für einen Anruflisten-Sensor."""
    return f"call_log_count_{call_type}"


def conf_call_log_days(call_type: str) -> str:
    """Options-Key: Tage-Fenster für einen Anruflisten-Sensor."""
    return f"call_log_days_{call_type}"


# Options-Flow-Schalter (seit v1.0.5b4): Nachricht nach Wiedergabe ÜBER
# DIESE INTEGRATION automatisch auf der FRITZ!Box selbst als gelesen
# markieren (MarkMessage, siehe tam.py), genau wie beim Abhören an einem
# FRITZ!Box-eigenen Gerät. Standardmäßig AUS - anders als rein optische
# Darstellungs-Schalter (show_*) verändert dies tatsächlich gemeinsam
# genutzten Zustand auf der Box selbst (z. B. auch die Anzahl ungelesener
# Nachrichten in FRITZ!App Fon), nicht nur diese eine Dashboard-Karte.
# Bewusst auf Integrations- statt Karten-Ebene angesiedelt - siehe README.
CONF_AUTO_MARK_READ = "auto_mark_read"
DEFAULT_AUTO_MARK_READ = False

# Event (seit v1.0.6b0): gefeuert von FritzTamCoordinator, sobald beim
# Abruf der Anrufbeantworter-Nachrichtenliste eine gegenüber dem
# vorherigen Abruf neue Nachrichten-ID entdeckt wird - siehe voicemail.py.
# Bewusst NICHT beim allerersten Abruf nach einem (Neu-)Start gefeuert,
# sonst gäbe es bei jedem Home-Assistant-Neustart Events für längst
# bekannte, nur noch nicht abgehörte Nachrichten. Direkt als
# Automations-Auslöser nutzbar, ohne die messages-Attributliste selbst per
# Vorlage auf neu hinzugekommene Einträge vergleichen zu müssen - siehe
# README.
EVENT_NEW_VOICEMAIL_MESSAGE = f"{DOMAIN}_new_voicemail_message"

# Event (seit v1.5.0): gefeuert vom Live-Callmonitor (FritzBoxCallSensor, siehe
# sensor.py), sobald ein EINGEHENDER Anruf klingelte (RINGING), aber NIE
# angenommen wurde (kein TALKING/CONNECT), bevor er endete - also ein
# verpasster Anruf. Analog zu EVENT_NEW_VOICEMAIL_MESSAGE direkt als
# Automations-Auslöser nutzbar (z. B. für eine Notification), ohne die
# Zustandswechsel des Live-Sensors ("ringing" -> "idle") selbst per
# Automation auswerten zu müssen. Wird in Echtzeit ausgelöst (nicht erst beim
# nächsten Anruflisten-Poll). Anrufe, die tatsächlich am Anrufbeantworter
# angenommen wurden und dabei ein CONNECT auslösen, feuern dieses Event
# bewusst NICHT (dort greift ggf. EVENT_NEW_VOICEMAIL_MESSAGE) - siehe README.
EVENT_MISSED_CALL = f"{DOMAIN}_missed_call"

# --- Spam-Erkennung (seit v1.0.6b1) -------------------------------------
# Die FRITZ!Box liefert über TR-064 KEIN natives Spam-/KI-Erkennungsfeld -
# siehe spam.py für die ausführliche Begründung. CONF_SPAM_NUMBERS ist eine
# vom Nutzer im Options-Flow gepflegte Liste von Nummern/Vorwahlen
# (Präfix-Abgleich), analog zu CONF_PREFIXES oben - bewusst keine eigene
# DEFAULT_SPAM_NUMBERS-Konstante, options.get() liefert dann None/leer.
CONF_SPAM_NUMBERS = "spam_numbers"

# Namens-Marker-Spam-Erkennung (seit v1.2.3) - manche externen Blocker
# (z. B. der PhoneBlock-USB-Stick, als FRITZ!Box-Telefonbuch/„Telefon"
# eingebunden) sperren Nummern selbst und stellen dem Anrufernamen einen
# Marker wie "SPAM:" voran, OHNE dass die FRITZ!Box den Anruf per eigener
# Sperrliste ablehnt (kein REJECTED_CALL_TYPE) und OHNE dass die Nummer in
# CONF_SPAM_NUMBERS steht - beide bisherigen Spam-Signale (siehe spam.py)
# greifen dann nicht. CONF_SPAM_NAME_PREFIXES ist eine vom Nutzer gepflegte
# Freitextliste solcher Namens-Präfix-Marker (Abgleich am Namensanfang,
# Groß-/Kleinschreibung egal), analog zu CONF_SPAM_NUMBERS - bewusst keine
# eigene DEFAULT-Konstante, options.get() liefert dann None/leer, d. h. die
# Erkennung ist standardmäßig AUS und wirkt erst, wenn ein Marker gesetzt ist.
CONF_SPAM_NAME_PREFIXES = "spam_name_prefixes"

# --- Zweiter Anrufbeantworter (seit v1.0.6b1) ---------------------------
# Manche FRITZ!Box-Modelle/-Konfigurationen erlauben einen zweiten
# Anrufbeantworter ("TAM-Index" 1) zusätzlich zum ersten (Index 0, siehe
# tam.py:DEFAULT_TAM_INDEX). Standardmäßig AUS, da die meisten Nutzer nur
# einen Anrufbeantworter eingerichtet haben - siehe config_flow.py.
CONF_SECOND_TAM = "second_tam_enabled"
DEFAULT_SECOND_TAM = False

# Zweiter Anrufbeantworter-Sensor (fritzbox_anrufe_anrufbeantworter_2) -
# eigener translation_key/Icon, siehe sensor.py/strings.json/icons.json.
CALL_TYPE_VOICEMAIL_2 = "anrufbeantworter_2"

# Eigene Proxy-Route für den zweiten Anrufbeantworter (siehe http.py:
# FritzBoxTam2MediaView) - bewusst getrennt von TAM_MEDIA_URL_BASE, damit
# der bereits an echter Hardware bestätigte Wiedergabe-Pfad des ersten
# Anrufbeantworters unangetastet bleibt.
TAM2_MEDIA_URL_BASE = "/api/fritzbox_anrufe/tam2_media"

# --- Mehrere Anrufbeantworter, bis zu 5 (seit v1.1.1) -------------------
# Löst die bisherige binäre Option CONF_SECOND_TAM (siehe oben) durch eine
# Anzahl (1-5) ab, die im Options-Flow über wiederholt anklickbare
# Schaltflächen "Weiteren Anrufbeantworter hinzufügen"/"entfernen" gesteuert
# wird (siehe config_flow.py:async_step_manage_tams), statt eines einzelnen
# An/Aus-Schalters. CONF_SECOND_TAM/DEFAULT_SECOND_TAM oben bleiben
# unverändert als reine Migrationsquelle bestehen (siehe migrated_tam_count
# unten) - bestehende Installationen mit second_tam_enabled=True werden
# beim ersten Setup nach diesem Update automatisch auf tam_count=2
# übernommen, ohne dass der Nutzer etwas tun muss.
CONF_TAM_COUNT = "tam_count"
DEFAULT_TAM_COUNT = 1
MIN_TAM_COUNT: Final = 1
MAX_TAM_COUNT: Final = 5

# Slot 3-5 (Slot 1 = CALL_TYPE_VOICEMAIL, Slot 2 = CALL_TYPE_VOICEMAIL_2,
# beide oben bereits vorhanden und bewusst unverändert, damit bestehende
# Installationen mit nur einem/zwei Anrufbeantworter ihre entity_ids
# behalten).
CALL_TYPE_VOICEMAIL_3 = "anrufbeantworter_3"
CALL_TYPE_VOICEMAIL_4 = "anrufbeantworter_4"
CALL_TYPE_VOICEMAIL_5 = "anrufbeantworter_5"

# Alle 5 möglichen Slots, in Reihenfolge - genutzt von __init__.py/
# sensor.py/switch.py, um die konfigurierte Anzahl (tam_count) generisch
# per Schleife statt handgeschriebener Einzelfälle je Slot aufzubauen.
CALL_TYPES_VOICEMAIL: Final[tuple[str, str, str, str, str]] = (
    CALL_TYPE_VOICEMAIL,
    CALL_TYPE_VOICEMAIL_2,
    CALL_TYPE_VOICEMAIL_3,
    CALL_TYPE_VOICEMAIL_4,
    CALL_TYPE_VOICEMAIL_5,
)

# Eigene Proxy-Routen für den dritten bis fünften Anrufbeantworter - gleiches
# Muster wie TAM2_MEDIA_URL_BASE oben (bewusst je Slot eine eigene Route,
# damit der bereits an echter Hardware bestätigte erste Wiedergabepfad
# unangetastet bleibt, siehe http.py).
TAM3_MEDIA_URL_BASE = "/api/fritzbox_anrufe/tam3_media"
TAM4_MEDIA_URL_BASE = "/api/fritzbox_anrufe/tam4_media"
TAM5_MEDIA_URL_BASE = "/api/fritzbox_anrufe/tam5_media"

TAM_MEDIA_URL_BASES: Final[tuple[str, str, str, str, str]] = (
    TAM_MEDIA_URL_BASE,
    TAM2_MEDIA_URL_BASE,
    TAM3_MEDIA_URL_BASE,
    TAM4_MEDIA_URL_BASE,
    TAM5_MEDIA_URL_BASE,
)

# --- Anrufbeantworter Ein/Aus-Schalter (seit v1.1.0) - EXPERIMENTELL ------
# Schalter zum Ein-/Ausschalten des jeweiligen Anrufbeantworters über TR-064
# (SetEnable, siehe tam.py:ACTION_SET_ENABLE) - das NewEnable-Argument ist
# NICHT unabhängig bestätigt (siehe dortiger Kommentar). Siehe switch.py für
# die Einordnung als assumed_state-Schalter ohne Zustands-Rücklesung
# (bewusst weiterhin kein GetInfo, siehe Projekthistorie).
#
# Diese Strings dienen zugleich als translation_key (strings.json/
# translations/*.json, entity.switch-Namensraum - unabhängig vom
# gleichnamigen entity.sensor-Namensraum, daher keine Kollision trotz
# "anrufbeantworter" im Namen) UND als suggested_object_id für
# _async_reserve_entity_ids in __init__.py - exakt dasselbe Muster wie
# f"{DOMAIN}_{call_type}" bei den Sensoren oben.
SWITCH_TRANSLATION_KEY_VOICEMAIL = f"{DOMAIN}_{CALL_TYPE_VOICEMAIL}_schalter"
SWITCH_TRANSLATION_KEY_VOICEMAIL_2 = f"{DOMAIN}_{CALL_TYPE_VOICEMAIL_2}_schalter"
# Slot 3-5 (seit v1.1.1) - gleiches Muster wie oben.
SWITCH_TRANSLATION_KEY_VOICEMAIL_3 = f"{DOMAIN}_{CALL_TYPE_VOICEMAIL_3}_schalter"
SWITCH_TRANSLATION_KEY_VOICEMAIL_4 = f"{DOMAIN}_{CALL_TYPE_VOICEMAIL_4}_schalter"
SWITCH_TRANSLATION_KEY_VOICEMAIL_5 = f"{DOMAIN}_{CALL_TYPE_VOICEMAIL_5}_schalter"

SWITCH_TRANSLATION_KEYS_VOICEMAIL: Final[tuple[str, str, str, str, str]] = (
    SWITCH_TRANSLATION_KEY_VOICEMAIL,
    SWITCH_TRANSLATION_KEY_VOICEMAIL_2,
    SWITCH_TRANSLATION_KEY_VOICEMAIL_3,
    SWITCH_TRANSLATION_KEY_VOICEMAIL_4,
    SWITCH_TRANSLATION_KEY_VOICEMAIL_5,
)


def migrated_tam_count(options: Mapping[str, Any]) -> int:
    """Anzahl konfigurierter Anrufbeantworter (1-5), inkl. Migration.

    Seit v1.1.1 ersetzt CONF_TAM_COUNT die vormals binäre Option
    CONF_SECOND_TAM. Für Installationen, die CONF_TAM_COUNT noch nicht in
    ihren Optionen haben, wird die Anzahl einmalig aus dem alten Schlüssel
    abgeleitet (True -> 2, False/fehlend -> 1). Rein lesend/pure - das
    tatsächliche einmalige Zurückschreiben passiert in
    __init__.py:async_setup_entry, damit der Options-Flow ab dem ersten
    Öffnen nach dem Update bereits den korrekten Ausgangswert zeigt, statt
    bei jedem Setup neu zu migrieren. Wird sowohl von __init__.py als auch
    von config_flow.py genutzt (siehe dortige async_step_manage_tams) -
    bewusst als reine, von ConfigEntry unabhängige Funktion hier in
    const.py, statt in __init__.py, um einen Import von dort nach
    config_flow.py (bzw. umgekehrt) zu vermeiden.
    """
    if CONF_TAM_COUNT in options:
        return max(MIN_TAM_COUNT, min(MAX_TAM_COUNT, int(options[CONF_TAM_COUNT])))
    return 2 if options.get(CONF_SECOND_TAM, DEFAULT_SECOND_TAM) else 1

# --- Neu in v1.6.0 ---------------------------------------------------------
# Anrufstatistik des Anrufbeantworters (siehe call_stats.py/sensor.py): ein
# Sensor mit Zähler + Attributen und ein Zeitstempel-Sensor für den letzten
# Anruf. Die Suffixe dienen wie bei den anderen Sensoren als translation_key
# UND als suggested_object_id.
CALL_TYPE_STATS = "anrufstatistik"
CALL_TYPE_LAST_VOICEMAIL = "letzter_ab_anruf"

# Services (alle nur für Administratoren, siehe __init__.py). Weckruf: Ein/Aus
# per TR-064 dokumentiert; Uhrzeit/Wochentage/Name über die Web-Oberfläche
# EXPERIMENTELL und per Rücklesung geprüft (alarm.py). Rufumleitung: nur
# Ein/Aus (deflection.py) - Anlegen/Zielnummer ändern ist bewusst nicht
# umgesetzt.
SERVICE_SET_ALARM_CLOCK_ENABLED = "set_alarm_clock_enabled"
SERVICE_SET_ALARM_CLOCK = "set_alarm_clock"
SERVICE_SET_DEFLECTION_ENABLED = "set_deflection_enabled"
SERVICE_CHECK_FOR_UPDATE = "check_for_update"
SERVICE_COLLECT_DIAGNOSTICS = "collect_diagnostics"
SERVICE_CREATE_CALL_FORWARDING = "create_call_forwarding"
SERVICE_SET_CALL_FORWARDING_ENABLED = "set_call_forwarding_enabled"
SERVICE_DELETE_CALL_FORWARDING = "delete_call_forwarding"
# Notification Center (seit v1.6.1)
SERVICE_SET_NC_ENABLED = "set_notification_center"
SERVICE_SET_NC_TYPE = "set_notification_type"
# Anrufliste der FRITZ!Box löschen (seit v1.7.0, EXPERIMENTELL, siehe call_log.py)
SERVICE_DELETE_CALL_LIST = "delete_call_list"

# Rückwärtssuche (seit v1.7.0, Standard AUS - "Local first", siehe reverse_lookup.py)
CONF_RL_ENABLED = "reverse_lookup_enabled"
CONF_RL_PROVIDER = "reverse_lookup_provider"
CONF_RL_CACHE = "reverse_lookup_cache"
CONF_RL_HOME_COUNTRY = "reverse_lookup_home_country"
CONF_RL_SEARCH_CH_KEY = "reverse_lookup_search_ch_key"
CONF_RL_CUSTOM_URL = "reverse_lookup_custom_url"
CONF_RL_CUSTOM_PATH = "reverse_lookup_custom_path"
DEFAULT_RL_ENABLED = False
DEFAULT_RL_PROVIDER = "search_ch"
DEFAULT_RL_CACHE = True
DEFAULT_RL_HOME_COUNTRY = "CH"
