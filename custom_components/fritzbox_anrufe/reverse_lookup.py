# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): 76df6b5a1d955ab379325d6d026099810d88c1f6b8973f598a18cf8f16e36942
"""Optionale Rückwärtssuche für Rufnummern ohne Telefonbucheintrag.

Neu in v1.7.0. **Standardmäßig AUS** („Local first“): ohne ausdrückliche
Aktivierung in den Optionen wird nie eine Verbindung ins Internet aufgebaut und
am bisherigen Verhalten ändert sich nichts.

Ablauf
------
1. Das FRITZ!Box-Telefonbuch bleibt die primäre Quelle (und der Name, den die
   Anrufliste selbst mitliefert).
2. Nur wenn dort kein Name steht, fragt :class:`ReverseLookup` – falls aktiviert –
   den gewählten Anbieter. Ohne Treffer bleibt es bei „Unbekannt“.
3. Treffer werden im Arbeitsspeicher gemerkt, optional zusätzlich dauerhaft
   (``cache``), damit dieselbe Nummer nicht bei jeder Aktualisierung erneut
   abgefragt wird. Auch „kein Treffer“ wird kurz gemerkt.

Anbieter sind über :data:`PROVIDERS` erweiterbar. Mitgeliefert sind
``search_ch`` (Schweiz, Atom-Schnittstelle von tel.search.ch) und ``custom``
(eigener Dienst per URL-Vorlage mit ``{number}`` und JSON-Pfad zum Namen).

Datenschutz: Die abgefragte Rufnummer verlässt das lokale Netz. Rufnummern und
Namen werden deshalb NICHT protokolliert.

Dieses Modul importiert Home Assistant nicht (testbar ohne). Getestet wurde mit
simulierten Antworten, nicht gegen die echten Dienste.
"""

from __future__ import annotations

from collections.abc import Callable
import json
import logging
import re
import threading
import time
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree

_LOGGER = logging.getLogger(__name__)

# Internationale Vorwahlen der unterstützten Heimatländer.
COUNTRY_CODES: dict[str, str] = {
    "CH": "41",
    "DE": "49",
    "AT": "43",
    "LI": "423",
    "NL": "31",
}
DEFAULT_HOME_COUNTRY = "CH"

PROVIDER_SEARCH_CH = "search_ch"
PROVIDER_CUSTOM = "custom"

MAX_LOOKUPS_PER_CYCLE = 5  # Obergrenze neuer Abfragen je Aktualisierung
REQUEST_TIMEOUT = 5  # Sekunden
NEGATIVE_TTL = 6 * 3600  # „kein Treffer“ so lange merken
POSITIVE_TTL = 90 * 24 * 3600  # Treffer so lange gültig
MAX_NAME_LENGTH = 80
MAX_CACHE_ENTRIES = 500

_ATOM = "{http://www.w3.org/2005/Atom}"
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def normalize_number(number: object, home_country: str = DEFAULT_HOME_COUNTRY) -> str:
    """Rufnummer → ``+<Landesvorwahl><Nummer>`` (nur Ziffern und führendes ``+``).

    ``071 123 45 67`` und ``+41 71 123 45 67`` und ``0041 71 123 45 67`` ergeben
    bei Heimatland CH alle ``+41711234567``. Zu kurze/ungültige Nummern
    (Notruf, interne Nummern, ``**…``) ergeben einen leeren Text.
    """
    text = re.sub(r"[^\d+]", "", str(number or ""))
    if not text or text.startswith("*") or text.startswith("#"):
        return ""
    if text.startswith("+"):
        digits = text[1:].replace("+", "")
        result = "+" + digits
    elif text.startswith("00"):
        result = "+" + text[2:].replace("+", "")
    elif text.startswith("0"):
        code = COUNTRY_CODES.get(str(home_country).upper(), COUNTRY_CODES[DEFAULT_HOME_COUNTRY])
        result = "+" + code + text[1:].replace("+", "")
    else:
        return ""  # ohne Vorwahl nicht eindeutig (z. B. interne Kurzwahl)
    return result if 8 <= len(result) <= 16 else ""


def local_format(e164: str, home_country: str = DEFAULT_HOME_COUNTRY) -> str:
    """``+41711234567`` → ``0711234567`` (nationales Format, falls Heimatland)."""
    code = COUNTRY_CODES.get(str(home_country).upper(), "")
    if code and e164.startswith("+" + code):
        return "0" + e164[len(code) + 1 :]
    return e164


def _clean_name(value: object) -> str:
    text = _CTRL.sub(" ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_NAME_LENGTH]


def parse_search_ch_atom(raw: bytes | str) -> str:
    """Name aus der Atom-Antwort von tel.search.ch (erster Eintrag), sonst ``""``.

    Bei Privatpersonen steht im ``title`` typischerweise ``Nachname Vorname``,
    bei Firmen der Firmenname.
    """
    try:
        root = ElementTree.fromstring(raw if isinstance(raw, bytes) else raw.encode("utf-8"))
    except (ElementTree.ParseError, ValueError):
        return ""
    entry = root.find(f"{_ATOM}entry")
    if entry is None:
        return ""
    title = entry.find(f"{_ATOM}title")
    return _clean_name(title.text if title is not None else "")


def json_path(data: Any, path: str) -> Any:
    """Wert per Punktpfad holen: ``results.0.name`` (Zahlen = Listenindex)."""
    current = data
    for part in [p for p in str(path).split(".") if p]:
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(current, dict):
            current = current.get(part)
        else:
            return None
        if current is None:
            return None
    return current


Fetcher = Callable[[str, int], bytes]


def _default_fetch(url: str, timeout: int) -> bytes:
    import requests  # noqa: PLC0415 - nur bei aktivierter Rückwärtssuche nötig

    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "fritzbox_anrufe (Home Assistant)"},
        allow_redirects=False,
    )
    response.raise_for_status()
    return response.content[:262144]


def lookup_search_ch(
    e164: str, settings: dict[str, Any], fetch: Fetcher
) -> str:
    """tel.search.ch: Name zur Nummer (Schweiz)."""
    home = settings.get("home_country", DEFAULT_HOME_COUNTRY)
    query = local_format(e164, home) if e164.startswith("+41") else e164
    url = f"https://tel.search.ch/api/?was={quote(query, safe='')}&maxnum=1"
    key = str(settings.get("search_ch_key") or "").strip()
    if key:
        url += f"&key={quote(key, safe='')}"
    return parse_search_ch_atom(fetch(url, REQUEST_TIMEOUT))


def lookup_custom(e164: str, settings: dict[str, Any], fetch: Fetcher) -> str:
    """Eigener Dienst: URL-Vorlage mit ``{number}`` (E.164 ohne ``+``) bzw. ``{number_plus}``."""
    template = str(settings.get("custom_url") or "").strip()
    path = str(settings.get("custom_path") or "").strip()
    if not template.lower().startswith("https://") or "{number" not in template or not path:
        return ""
    url = template.replace("{number_plus}", quote(e164, safe="")).replace(
        "{number}", quote(e164.lstrip("+"), safe="")
    )
    try:
        data = json.loads(fetch(url, REQUEST_TIMEOUT))
    except (ValueError, UnicodeDecodeError):
        return ""
    value = json_path(data, path)
    return _clean_name(value) if isinstance(value, (str, int)) else ""


# Erweiterbar: Anbieter-ID → Funktion(e164, Einstellungen, fetch) -> Name
PROVIDERS: dict[str, Callable[[str, dict[str, Any], Fetcher], str]] = {
    PROVIDER_SEARCH_CH: lookup_search_ch,
    PROVIDER_CUSTOM: lookup_custom,
}


class ReverseLookup:
    """Rückwärtssuche mit Zwischenspeicher. Aufrufe sind blockierend (Executor!)."""

    def __init__(
        self,
        settings: dict[str, Any] | None = None,
        *,
        fetch: Fetcher | None = None,
        now: Callable[[], float] = time.time,
        on_cache_changed: Callable[[], None] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._fetch = fetch or _default_fetch
        self._now = now
        self._on_cache_changed = on_cache_changed
        self.settings: dict[str, Any] = dict(settings or {})
        # e164 -> {"name": str, "ts": float}; name == "" bedeutet „kein Treffer“
        self._cache: dict[str, dict[str, Any]] = {}
        self._budget = MAX_LOOKUPS_PER_CYCLE

    @property
    def enabled(self) -> bool:
        return bool(self.settings.get("enabled")) and self.settings.get("provider") in PROVIDERS

    @property
    def persistent(self) -> bool:
        return bool(self.settings.get("cache", True))

    def start_cycle(self) -> None:
        """Vor jeder Aktualisierung der Anrufliste: Abfragebudget zurücksetzen."""
        with self._lock:
            self._budget = MAX_LOOKUPS_PER_CYCLE

    def load_cache(self, stored: dict[str, Any] | None) -> None:
        """Gespeicherte Treffer übernehmen (nur gültige, nicht abgelaufene)."""
        if not isinstance(stored, dict):
            return
        cutoff = self._now() - POSITIVE_TTL
        with self._lock:
            for number, item in (stored.get("names") or {}).items():
                if not isinstance(item, dict):
                    continue
                name = _clean_name(item.get("name"))
                ts = item.get("ts")
                if name and isinstance(ts, (int, float)) and ts >= cutoff:
                    self._cache[str(number)] = {"name": name, "ts": float(ts)}

    def export_cache(self) -> dict[str, Any]:
        """Nur Treffer (keine Fehlschläge) zum Speichern."""
        with self._lock:
            items = sorted(
                ((n, v) for n, v in self._cache.items() if v["name"]),
                key=lambda kv: kv[1]["ts"],
                reverse=True,
            )[:MAX_CACHE_ENTRIES]
        return {"names": {n: {"name": v["name"], "ts": v["ts"]} for n, v in items}}

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def lookup(self, number: object, *, use_budget: bool = True) -> str:
        """Name zur Nummer oder ``""``. Fragt nie, wenn deaktiviert.

        ``use_budget=False`` (seit v1.8.0, Live-Anruf): das Abfragebudget je
        Anruflisten-Durchlauf gilt nicht, ein klingelnder Anruf wird immer gefragt.
        """
        if not self.enabled:
            return ""
        home = self.settings.get("home_country", DEFAULT_HOME_COUNTRY)
        e164 = normalize_number(number, home)
        if not e164:
            return ""
        now = self._now()
        with self._lock:
            hit = self._cache.get(e164)
            if hit is not None:
                ttl = POSITIVE_TTL if hit["name"] else NEGATIVE_TTL
                if now - hit["ts"] < ttl:
                    return hit["name"]
            if use_budget:
                if self._budget <= 0:
                    return ""  # beim nächsten Durchlauf erneut versuchen
                self._budget -= 1
        provider = PROVIDERS[self.settings["provider"]]
        try:
            name = provider(e164, self.settings, self._fetch)
        except Exception as ex:  # noqa: BLE001 - Dienstfehler dürfen die Anrufliste nie stören
            # Keine Nummer/kein Name im Log.
            _LOGGER.debug("Rückwärtssuche fehlgeschlagen: %s", type(ex).__name__)
            return ""
        with self._lock:
            self._cache[e164] = {"name": name, "ts": now}
            if len(self._cache) > MAX_CACHE_ENTRIES * 2:
                oldest = sorted(self._cache.items(), key=lambda kv: kv[1]["ts"])
                for key, _ in oldest[: len(self._cache) - MAX_CACHE_ENTRIES]:
                    del self._cache[key]
        if name and self.persistent and self._on_cache_changed is not None:
            self._on_cache_changed()
        return name
