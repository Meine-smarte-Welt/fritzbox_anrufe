# Experimentelle Funktionen – FRITZ!Box Anrufe

Stand: 15.12.2026 · Version: 1.8.1

Diese Funktionen sind **noch nicht bestätigt**. Sie sind in der Karte mit „Experimentell“ gekennzeichnet.
Funktioniert eine davon bei dir (oder nicht)? Nutze ✓ / ✕ in der Karte oder öffne ein Issue: https://github.com/Meine-smarte-Welt/fritzbox_anrufe/issues

## Offen (noch zu prüfen)

| Funktion | Schlüssel | Seit | Warum experimentell | Was zu prüfen ist | Community-Rückmeldungen | Status |
|---|---|---|---|---|---|---|
| Anrufliste löschen (Aktion) | `delete_call_list` | 1.7.0 | Weg über die Web-Oberfläche, nicht an echter Hardware geprüft | Aktion `fritzbox_anrufe.delete_call_list` als Admin ausführen; Anrufliste der Box ist danach leer | – | offen |
| Ereignis bei neuer Nachricht | `tam_event` | 1.1.0 | nicht an echter Hardware bestätigt | Nachricht aufsprechen; Ereignis in den Entwicklerwerkzeugen beobachten | – | offen |
| Rufnummern und interne Nummern | `numbers` | 1.6.0 | internes Auslesen der Web-Oberfläche | Akkordeon Rufnummern öffnen; interne Nummern mit der Box vergleichen | – | offen |
| Weckruf ein/aus | `alarm_toggle` | 1.6.0 | nicht an echter Hardware bestätigt | Weckruf ein- und ausschalten; Zustand in der Box prüfen | Zu 1.7.0: 1× funktioniert, 1× Fehler („Abschalten am FritzFon wird in HA nicht zurückgemeldet“) – in 1.7.1 behoben (Weckrufe werden alle 2 Minuten nachgelesen), noch nicht bestätigt | offen |
| Weckruf bearbeiten | `alarm_edit` | 1.6.0 | Weg über die Web-Oberfläche | Uhrzeit, Tage und Name ändern; Werte in der Box prüfen | Zu 1.7.0: 1× funktioniert, 1× Fehler („bei mehreren FritzFons nicht erkennbar, welcher Weckruf an welchem Telefon hängt“) – in 1.7.1 behoben (Telefon wird je Weckruf angezeigt), noch nicht bestätigt | offen |
| Rufumleitungen | `forwarding` | 1.6.0 | Weg über die Web-Oberfläche | Testumleitung anlegen, ein/aus schalten, löschen; jeweils in der Box prüfen | – | offen |
| Notification Center | `notification_center` | 1.6.1 | nicht gegen ein echtes Notification Center bestätigt | Mit Notification Center: verpassten Anruf auslösen; Meldung erscheint; Schalter je Meldungsart wirken | – | offen |
| Suche und Gruppierung bei Nachrichten | `tam_search_grouping` | 1.8.0 | nur mit Testdaten im Browser geprüft | `show_search`/`show_grouping` einschalten; im Anrufbeantworter-Tab suchen und nach Name oder Nummer gruppieren | – | offen |
| Telefonbuch: andere Schreibweise der Nummer | `phonebook_match` | 1.8.1 | neu, nur mit Testnummern geprüft (Ursache der Meldung in #10 nicht an echter Hardware nachgestellt) | Kontakt mit internationaler Nummer (`+41 71 …`) im Telefonbuch anlegen, von der nationalen Nummer (`071 …`) anrufen; `from_name` von `sensor.fritzbox_anrufe_live` zeigt den Telefonbuchnamen | – | offen |
| Nachricht löschen | `tam_delete` | 1.7.0 (wieder experimentell seit 1.8.1) | Fehlermeldung zu 1.7.0: „Löschen klappt nicht“; Ursache ohne Protokoll nicht nachvollziehbar | Papierkorb in der Karte nutzen (`show_delete_button`); schlägt es fehl, nennt die Karte jetzt den Grund. Bitte Meldung oder Protokollzeile „Nachricht … konnte nicht gelöscht werden“ als Issue melden | Zu 1.7.0: 5× funktioniert, 1× Fehler („Nachrichten werden angezeigt und können angehört werden; das Löschen klappt nicht“) | offen |

## Geprüft (Historie)

| Funktion | Geprüft am | In Version | Bestätigt von |
|---|---|---|---|
| Rückwärtssuche beim Klingeln, `live_reverse_lookup` | 2026-12-15 | 1.8.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.8.0, kein Fehler gemeldet; Hinweis aus #10: Telefonbuchsuche beim Klingeln, siehe `phonebook_match` |
| Rückwärtssuche bei Nachrichten, `tam_reverse_lookup` | 2026-12-15 | 1.8.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.8.0, kein Fehler gemeldet |
| Rückwärtssuche (online), `reverse_lookup` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 6× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Rufnummern als tel:-Link, `tel_links` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 2× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Suche und Gruppierung, `search_grouping` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Mehrfachauswahl eigene Rufnummer, `own_multiselect` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Anrufstatistik, `statistics` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Nachricht löschen, `tam_delete` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 5× funktioniert zu 1.7.0. In 1.8.1 wegen einer Fehlermeldung wieder in die Liste „Offen“ verschoben |
| Anrufbeantworter ein/aus, `tam_switch` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 5× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Anrufbeantworter 2 bis 5, `multi_tam` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 1× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Telefoniegeräte und Telefonbuch, `settings_devices` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 4× funktioniert zu 1.7.0, kein Fehler gemeldet |
| Versionsprüfung, `update_check` | 2026-12-13 | 1.7.1 | Thorsten (Regel 0.12); Community: mindestens 5× funktioniert zu 1.7.0, kein Fehler gemeldet |
