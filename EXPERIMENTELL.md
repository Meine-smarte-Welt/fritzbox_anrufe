# Experimentelle Funktionen – FRITZ!Box Anrufe

Stand: 08.12.2026 · Version: 1.7.0

Diese Funktionen sind **noch nicht bestätigt**. Sie sind in der Karte mit „Experimentell“ gekennzeichnet.
Funktioniert eine davon bei dir (oder nicht)? Nutze ✓ / ✕ in der Karte oder öffne ein Issue: https://github.com/Meine-smarte-Welt/fritzbox_anrufe/issues

## Offen (noch zu prüfen)

| Funktion | Schlüssel | Seit | Warum experimentell | Was zu prüfen ist | Community-Rückmeldungen | Status |
|---|---|---|---|---|---|---|
| Rückwärtssuche (online) | `reverse_lookup` | 1.7.0 | nur gegen simulierte Antworten geprüft | Optionen → Rückwärtssuche einschalten; unbekannte Nummer anrufen lassen; Name erscheint oder bleibt „Unbekannt“ | – | offen |
| Anrufliste löschen (Aktion) | `delete_call_list` | 1.7.0 | Weg über die Web-Oberfläche, nicht an echter Hardware geprüft | Aktion `fritzbox_anrufe.delete_call_list` als Admin ausführen; Anrufliste der Box ist danach leer | – | offen |
| Rufnummern als tel:-Link | `tel_links` | 1.7.0 | nur mit Testdaten geprüft | `link_numbers` einschalten; Nummer antippen; Telefonprogramm öffnet | – | offen |
| Suche und Gruppierung | `search_grouping` | 1.7.0 | nur mit Testdaten geprüft | Suche und Gruppierung einschalten; Name tippen (auch Buchstabe e); nach Name und Nummer gruppieren | – | offen |
| Mehrfachauswahl eigene Rufnummer | `own_multiselect` | 1.7.0 | nur mit Testdaten geprüft | `own_number_multiselect` einschalten; zwei Rufnummern wählen; Liste zeigt beide | – | offen |
| Anrufstatistik | `statistics` | 1.6.0 | nicht an echter Hardware bestätigt | Statistik-Tab öffnen; Zahlen mit der Nachrichtenliste vergleichen | – | offen |
| Nachricht löschen | `tam_delete` | 1.0.5 | nicht an echter Hardware bestätigt | Testnachricht löschen; sie verschwindet auch auf der FRITZ!Box | – | offen |
| Anrufbeantworter ein/aus | `tam_switch` | 1.1.0 | TR-064-Aktion `SetEnable` nicht unabhängig bestätigt | Schalter betätigen; Zustand in der FRITZ!Box-Oberfläche vergleichen | – | offen |
| Ereignis bei neuer Nachricht | `tam_event` | 1.1.0 | nicht an echter Hardware bestätigt | Nachricht aufsprechen; Ereignis in den Entwicklerwerkzeugen beobachten | – | offen |
| Anrufbeantworter 2 bis 5 | `multi_tam` | 1.1.1 | Zuordnung der Anrufbeantworter 2 bis 5 nicht bestätigt | Zweiten Anrufbeantworter einrichten; Nachrichten erscheinen beim richtigen Gerät | – | offen |
| Telefoniegeräte und Telefonbuch | `settings_devices` | 1.3.0 | Anzeige nicht bestätigt | Einstellungen-Tab öffnen; Geräte und Telefonbuch mit der Box vergleichen | – | offen |
| Rufnummern und interne Nummern | `numbers` | 1.6.0 | internes Auslesen der Web-Oberfläche | Akkordeon Rufnummern öffnen; interne Nummern mit der Box vergleichen | – | offen |
| Weckruf ein/aus | `alarm_toggle` | 1.6.0 | nicht an echter Hardware bestätigt | Weckruf ein- und ausschalten; Zustand in der Box prüfen | – | offen |
| Weckruf bearbeiten | `alarm_edit` | 1.6.0 | Weg über die Web-Oberfläche | Uhrzeit, Tage und Name ändern; Werte in der Box prüfen | – | offen |
| Rufumleitungen | `forwarding` | 1.6.0 | Weg über die Web-Oberfläche | Testumleitung anlegen, ein/aus schalten, löschen; jeweils in der Box prüfen | – | offen |
| Versionsprüfung | `update_check` | 1.6.0 | nicht ausdrücklich bestätigt | Akkordeon Version → Jetzt prüfen; neueste Version stimmt mit GitHub überein | – | offen |
| Notification Center | `notification_center` | 1.6.1 | nicht gegen ein echtes Notification Center bestätigt | Mit Notification Center: verpassten Anruf auslösen; Meldung erscheint; Schalter je Meldungsart wirken | – | offen |

## Geprüft (Historie)

Noch keine Einträge in dieser Liste. Die Datei wird seit Version 1.7.0 geführt.
