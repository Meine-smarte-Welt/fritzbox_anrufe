# SHA256 (Inhalt ab Zeile 2, d.h. dieser Datei ohne diese erste Zeile): 33e77e63bd9574e8a66c7597f31b4f5e4f1c461103e38e0a655af8b9063a62df
"""Base class for fritzbox_anrufe entities."""

from contextlib import suppress
from dataclasses import dataclass
from datetime import timedelta
import logging
import re

from fritzconnection.lib.fritzphonebook import FritzPhonebook

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import Throttle

from .const import DOMAIN, MANUFACTURER, REGEX_NUMBER, UNKNOWN_NAME

_LOGGER = logging.getLogger(__name__)

# Return cached results if phonebook was downloaded less then this time ago.
MIN_TIME_PHONEBOOK_UPDATE = timedelta(hours=6)


@dataclass
class Contact:
    """Store details for one phonebook contact."""

    name: str
    numbers: list[str]
    vip: bool

    def __init__(
        self, name: str, numbers: list[str] | None = None, category: str | None = None
    ) -> None:
        """Initialize the class."""
        self.name = name
        self.numbers = [re.sub(REGEX_NUMBER, "", nr) for nr in numbers or ()]
        self.vip = category == "1"


unknown_contact = Contact(UNKNOWN_NAME)

# Mindestlänge der Ziffern ohne Landesvorwahl, damit kurze Nummern nie zufällig passen.
_MIN_NATIONAL_DIGITS = 6


def _split_number(number: str) -> tuple[str, str]:
    """Nummer zerlegen: ("intl" | "national" | "other", Ziffern ohne Vorspann)."""
    number = re.sub(REGEX_NUMBER, "", str(number))
    if number.startswith("+"):
        return "intl", number[1:]
    if number.startswith("00"):
        return "intl", number[2:]
    if number.startswith("0"):
        return "national", number[1:]
    return "other", number


def _same_number(kind_a: str, a: str, kind_b: str, b: str) -> bool:
    """Gleiche Nummer in unterschiedlicher Schreibweise (siehe _match_format_variant)."""
    if kind_a == kind_b:
        return kind_a == "intl" and a == b
    kinds = {kind_a: a, kind_b: b}
    if set(kinds) != {"intl", "national"}:
        return False
    national, intl = kinds["national"], kinds["intl"]
    return (
        len(national) >= _MIN_NATIONAL_DIGITS
        and intl.endswith(national)
        and 1 <= len(intl) - len(national) <= 3
    )


class FritzBoxPhonebook:
    """Connects to a FritzBox router and downloads its phone book."""

    fph: FritzPhonebook
    phonebook_dict: dict[str, list[str]]
    contacts: list[Contact]
    number_dict: dict[str, Contact]

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        phonebook_id: int | None = None,
        prefixes: list[str] | None = None,
    ) -> None:
        """Initialize the class."""
        self.host = host
        self.username = username
        self.password = password
        self.phonebook_id = phonebook_id
        self.prefixes = prefixes

    def init_phonebook(self) -> None:
        """Connect to the FRITZ!Box and check if phonebook_id is valid."""
        self.fph = FritzPhonebook(
            address=self.host,
            user=self.username,
            password=self.password,
        )
        self.update_phonebook()

    @Throttle(MIN_TIME_PHONEBOOK_UPDATE)
    def update_phonebook(self) -> None:
        """Update the phone book dictionary."""
        if self.phonebook_id is None:
            return

        self.fph.get_all_name_numbers(self.phonebook_id)
        self.contacts = [
            Contact(c.name, c.numbers, getattr(c, "category", None))
            for c in self.fph.phonebook.contacts
        ]
        self.number_dict = {nr: c for c in self.contacts for nr in c.numbers}
        _LOGGER.debug("Fritz!Box phone book successfully updated")

    def get_phonebook_ids(self) -> list[int]:
        """Return list of phonebook ids."""
        return self.fph.phonebook_ids  # type: ignore[no-any-return]

    def get_contact(self, number: str) -> Contact:
        """Return a contact for a given phone number."""
        number = re.sub(REGEX_NUMBER, "", str(number))

        with suppress(KeyError):
            return self.number_dict[number]

        if not self.prefixes:
            return unknown_contact

        for prefix in self.prefixes:
            with suppress(KeyError):
                return self.number_dict[prefix + number]
            with suppress(KeyError):
                return self.number_dict[prefix + number.lstrip("0")]

        return self._match_format_variant(number)

    def _match_format_variant(self, number: str) -> Contact:
        """Telefonbuch-Treffer trotz anderer Schreibweise (EXPERIMENTELL, seit v1.8.1).

        Der Callmonitor meldet Nummern oft national („0711234567“), das
        Telefonbuch enthält sie international („+41711234567“) oder umgekehrt.
        Ohne eingestellte Vorwahl fand der exakte Vergleich dann nichts. Hier
        gilt als Treffer: gleiche Ziffern (+ / 00 gleichgesetzt) oder eine
        nationale Nummer, die genau um eine Landesvorwahl (1 bis 3 Ziffern)
        kürzer ist als die internationale.
        """
        kind, digits = _split_number(number)
        if not digits or not getattr(self, "number_dict", None):
            return unknown_contact
        for stored, contact in self.number_dict.items():
            stored_kind, stored_digits = _split_number(stored)
            if _same_number(kind, digits, stored_kind, stored_digits):
                return contact
        return unknown_contact


def build_device_info(fritzbox_phonebook: FritzBoxPhonebook, unique_id: str) -> DeviceInfo:
    """Build the shared device info for all entities of one FRITZ!Box account.

    Moved here in v1.1.0 (previously a private helper in sensor.py) so the
    new switch platform (see switch.py) can attach its entities to the
    exact same Home Assistant device as the existing sensors, without one
    platform module importing another.
    """
    return DeviceInfo(
        configuration_url=fritzbox_phonebook.fph.fc.address,
        identifiers={(DOMAIN, unique_id)},
        manufacturer=MANUFACTURER,
        model=fritzbox_phonebook.fph.modelname,
        name=fritzbox_phonebook.fph.modelname,
        sw_version=fritzbox_phonebook.fph.fc.system_version,
    )
