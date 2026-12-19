| [🇩🇪<br>**Deutsch**](README.md) | [🇬🇧<br>**English**](README.en.md) | 🇳🇱<br>**Nederlands** |
|:-:|:-:|:-:|

[![Abonneer op YouTube](https://img.shields.io/badge/YouTube-Abonneren-FF0000?logo=youtube&logoColor=white)](https://www.youtube.com/@meinesmartewelt?sub_confirmation=1)
[![Facebook](https://img.shields.io/badge/Facebook-Volgen-1877F2?logo=facebook&logoColor=white)](https://www.facebook.com/meinesmartewelt)
[![Instagram](https://img.shields.io/badge/Instagram-Volgen-E4405F?logo=instagram&logoColor=white)](https://www.instagram.com/meinesmartewelt)
[![TikTok](https://img.shields.io/badge/TikTok-Volgen-000000?logo=tiktok&logoColor=white)](https://www.tiktok.com/@meinesmartewelt)
[![Blog](https://img.shields.io/badge/Blog-Lezen-3b6642)](https://meinesmartewelt.de)
[![Steunen](https://img.shields.io/badge/Steunen-Linktree-ed8c2a)](https://meinesmartewelt.de/linktree)

# FRITZ!Box Gesprekken

Home Assistant-integratie voor de gesprekkenmonitor en gesprekslijsten
(inkomend, uitgaand, gemist) van een AVM FRITZ!Box, met berichten van het
antwoordapparaat, een dashboardkaart en – nieuw in 1.6.0 – telefoonnummers,
wekker, doorschakeling en gespreksstatistiek.

> **Let op:** De Duitse [README.md](README.md) is de volledige referentie
> (alle opties, kaartsleutels, spamherkenning, meerdere antwoordapparaten,
> versiegeschiedenis). Deze pagina behandelt installatie, instelling en alles
> wat nieuw is in 1.6.1 en 1.6.0.

## Functies

- Live gesprekkenmonitor (overgaan / kiezen / bellen / inactief) via de FRITZ!Box-callmonitor (TCP-poort 1012).
- Sensoren voor inkomende, uitgaande en gemiste gesprekken en antwoordapparaat-berichten (tot 5 apparaten, optionele aan/uit-schakelaar).
- Meegeleverde dashboardkaart `fritzbox-anrufe-card` met grafische editor; elke categorie kan afzonderlijk aan of uit.
- Spammarkering, afspelen van berichten, events voor nieuwe berichten en gemiste gesprekken.
- **Nieuw in 1.7.0:** optioneel omgekeerd zoeken (standaard uit), service om de gesprekkenlijst te wissen, zoeken, groeperen, meervoudige selectie en `tel:`-links in de kaart.
- **Nieuw in 1.6.1:** optionele Notification Center-koppeling (gemiste oproep, nieuw bericht op het antwoordapparaat, verbinding verloren, update beschikbaar), schakelbaar in de kaart en de opties.
- **Nieuw in 1.6.0:** externe en interne telefoonnummers, wekker, doorschakeling (tonen / schakelen / verwijderen / aanmaken, experimenteel), gespreksstatistiek, versieweergave met updatemelding, kaartteksten in Duits, Engels en Nederlands.

## Vereisten

- Home Assistant 2025.6 of nieuwer, een AVM FRITZ!Box.
- Callmonitor ingeschakeld op de box (`#96*5*` op een aangesloten telefoon).
- Een FRITZ!Box-gebruiker met rechten voor telefonie, TR-064 en smarthome / FRITZ!Box-instellingen. Schrijfacties (wekker, doorschakeling) werken alleen voor Home Assistant-beheerders.

## Installatie

**HACS:** HACS → Aangepaste repositories → `https://github.com/Meine-smarte-Welt/fritzbox_anrufe` → categorie *Integratie* → downloaden → Home Assistant herstarten → browser geforceerd verversen (Ctrl+F5).

**Handmatig:** kopieer `custom_components/fritzbox_anrufe` naar je configuratiemap en herstart Home Assistant.

## Instellen

*Instellingen → Apparaten & diensten → Integratie toevoegen → "FRITZ!Box Anrufe"*; vul host, gebruiker, wachtwoord en telefoonboek in. Opties (geschiedenisdiepte, spam, antwoordapparaten) vind je onder *Configureren*. De kaart wordt automatisch geregistreerd; in YAML-modus voeg je de resource handmatig toe.

## Wat is nieuw in 1.8.2

- **Gecontroleerd (niet meer experimenteel):** gesprekkenlijst wissen (`delete_call_list`) en bericht wissen (`tam_delete`). „Werkt”-feedback bij 1.8.1 (gesprekkenlijst wissen 1×, bericht wissen 3×); de fout die voor 1.7.0 is gemeld, is in 1.8.1 opgelost en niet opnieuw gemeld.
- Wekoproep aan/uit en wekoproep bewerken blijven experimenteel: de correcties uit 1.7.1 heeft nog niemand bevestigd.
- Geen andere functionele wijziging. Issues en pull requests zijn voor deze versie niet beoordeeld.
- Alleen met testgegevens getest, niet op echte FRITZ!Box-hardware (de feedback komt van gebruikers).

## Wat is nieuw in 1.8.1

- **Gecontroleerd (niet meer experimenteel):** omgekeerd zoeken tijdens het bellen en omgekeerd zoeken bij berichten van het antwoordapparaat („werkt”-feedback bij 1.8.0, geen open fout).
- **Opgelost (#10, telefoonboek tijdens het bellen):** de callmonitor meldt nummers vaak nationaal (`071…`), terwijl het telefoonboek ze internationaal bevat (`+41 71…`) of andersom; zonder ingesteld voorvoegsel vond `sensor.fritzbox_anrufe_live` dan geen naam. Een andere schrijfwijze van hetzelfde nummer geldt nu ook als treffer (`+`, `00`, voorloop-`0`, landcode van 1 tot 3 cijfers; minstens 6 cijfers). Experimenteel (`phonebook_match`). Of dit in jouw geval de oorzaak is, is open: staat het contact in een ander telefoonboek dan het ingestelde, dan helpt dit niet.
- **Opgelost (bericht wissen):** mislukt het wissen, dan toont de kaart nu de reden en schrijft de integratie een regel in het logboek („bericht … kon niet worden gewist”). Eerder kwam het bericht zonder uitleg terug. Voor 1.7.0 is een fout gemeld; de oorzaak was zonder logboek niet na te bootsen. `tam_delete` is daarom weer experimenteel. Mogelijke oorzaak: de FRITZ!Box-gebruiker mist het recht „Spraakberichten, faxberichten, FRITZ!App Fon en oproeplijst” met schrijftoegang.
- Alleen met testgegevens getest, niet op echte FRITZ!Box-hardware.

## Wat is nieuw in 1.8.0

- **Opgelost (#11, Home Assistant startte ca. 4 minuten later op):** de eerste gegevensopvragingen (antwoordapparaat, oproeplijst, instellingen met versiecontrole) liepen bij het opstarten na elkaar en hielden Home Assistant op tot alles klaar was. Ze lopen nu op de achtergrond; na het eerste antwoordapparaat lopen de overige opvragingen tegelijk. De setup eindigt na het verbinden en het lezen van het telefoonboek.
- Tot de eerste gegevens binnen zijn, staan de sensoren op „niet beschikbaar”. Meldingen naar het Notification Center starten na de eerste opvraging.
- Duurt een eerste opvraging langer dan 30 seconden, dan staat de naam en duur als waarschuwing in het logboek, zodat je ziet welke opvraging op jouw FRITZ!Box trager is.
- **Nieuw (experimenteel):** omgekeerd zoeken tijdens het bellen: staat een nummer niet in de FRITZ!Box en niet in het telefoonboek, dan vult de integratie `from_name` van `sensor.fritzbox_anrufe_live` met de naam uit omgekeerd zoeken (attribuut `from_name_source: reverse_lookup`) zodra de dienst antwoordt. Het bellen wordt niet vertraagd. Alleen als omgekeerd zoeken aan staat (#10).
- **Nieuw (experimenteel):** berichten van het antwoordapparaat: omgekeerd zoeken voor berichten zonder naam (vergrootglas in de kaart, attribuut `reverse_lookup` per bericht), zoekveld en groeperen op naam/nummer op het tabblad antwoordapparaat (`show_search`, `show_grouping`). De meervoudige keuze eigen nummer is daar niet beschikbaar: de berichtenlijst van de FRITZ!Box levert het eigen nummer niet.
- **Opgelost:** `default_own_number` filtert nu ook met `show_filter_bar: false` (#5). Sorteren blijft aan de balk gekoppeld.
- Alleen met gesimuleerde opvragingen en testgegevens getest, niet op echte FRITZ!Box-hardware. De tijdwinst bij het opstarten is niet gemeten.
- **Niet geïmplementeerd:** oproeplijst wissen per type (de FRITZ!Box wist altijd de hele lijst) en een aanbieder voor omgekeerd zoeken in Duitsland/Oostenrijk (geen gedocumenteerde interface).

## Wat is nieuw in 1.7.1

- **Gecontroleerd (niet meer experimenteel):** omgekeerd zoeken, `tel:`-links, zoeken en groeperen, meervoudige keuze eigen nummer, oproepstatistieken, bericht wissen, antwoordapparaat aan/uit en 2 t/m 5, telefoons en telefoonboek, versiecontrole („werkt”-feedback bij 1.7.0, geen open fout).
- **Opgelost (wekoproep, nog experimenteel):** een wijziging op de FRITZ!Fon komt binnen twee minuten in Home Assistant aan; de kaart toont de telefoon bij elke wekoproep.
- Alleen met testgegevens getest, niet op echte FRITZ!Box-hardware.

## Wat is nieuw in 1.7.0

**Teststatus, eerlijk:** het omgekeerd zoeken is getest met *gesimuleerde* antwoorden (Atom-formaat van search.ch, JSON van een eigen dienst) en de kaart met testdata in een gesimuleerde browser. **Niet getest tegen de echte search.ch-dienst en niet op echte FRITZ!Box-hardware.** Feedback is welkom.

### Omgekeerd zoeken (optioneel, standaard UIT)

Voor nummers die **niet** in het FRITZ!Box-telefoonboek staan kan de integratie via een webdienst een naam zoeken. Vanwege privacy ("local first") staat dit **uit**: zonder inschakelen wordt nooit een internetverbinding gemaakt en verandert er niets.

- **Inschakelen:** *Instellingen → Apparaten & diensten → FRITZ!Box Anrufe → Configureren → Omgekeerd zoeken (online)*.
- **Volgorde:** de naam uit de FRITZ!Box (gesprekkenlijst / telefoonboek) gaat voor. Alleen als die ontbreekt wordt de dienst gevraagd. Geen resultaat of een fout laat "Unbekannt" staan.
- **Aanbieders:** `search.ch` (Zwitserland; volgens de documentatie zonder sleutel te bevragen, een API-sleutel kan optioneel worden ingevuld) en **Eigen dienst**: een `https`-URL met `{number}` (nummer met landcode zonder `+`) of `{number_plus}` (met `+`) en een JSON-pad naar de naam, bijv. `results.0.name`. Meer aanbieders kunnen in de code worden toegevoegd (`reverse_lookup.py`, `PROVIDERS`).
- **Zwitserse nummers:** `071 123 45 67`, `+41 71 123 45 67` en `0041 71 123 45 67` worden gelijk behandeld (thuisland instelbaar: CH, DE, AT, LI, NL). search.ch wordt in nationaal formaat bevraagd.
- **Cache:** resultaten worden onthouden (in het geheugen en, met "Resultaten cachen" aan, over herstarts heen gedurende 90 dagen); "geen resultaat" 6 uur. Bij uitschakelen wordt de opgeslagen lijst gewist.
- **Spaarzaam:** maximaal 5 nieuwe zoekopdrachten per verversing van de gesprekkenlijst, 5 s time-out per opdracht. Interne/te korte nummers worden nooit verstuurd.
- **Weergave:** de naam staat in het attribuut `name` van de sensor, plus `reverse_lookup: true`; de kaart toont een klein vergrootglas. Alleen gesprekkenlijst, niet voor berichten op het antwoordapparaat.
- **Privacy:** indien ingeschakeld verlaat het opgezochte nummer je netwerk en gaat naar de gekozen dienst. Nummers en namen komen niet in het log.

### Gesprekkenlijst van de FRITZ!Box wissen (service)

`fritzbox_anrufe.delete_call_list` (alleen beheerders, optioneel `entry_id`) wist de **volledige** gesprekkenlijst van de box.

- **Waarom niet `DeleteCallList`?** De officiële TR-064-beschrijving van `X_AVM-DE_OnTel` kent deze actie niet. De service stuurt daarom hetzelfde formulier als de knop *Telefonie → Gesprekkenlijst → Lijst wissen* in de webinterface. **Sinds 1.8.2 als gecontroleerd beschouwd** („werkt”-feedback bij 1.8.1).
- **Controle:** daarna wordt de lijst opnieuw gelezen; staan er nog items in, dan meldt de service een fout in plaats van succes.
- **Geen typefilter:** de box wist altijd de hele lijst, daarom bewust geen `type`-parameter.
- Ook de lokaal onthouden mislukte uitgaande gesprekken worden gewist. **Niet ongedaan te maken.**

### Dashboardkaart

- **Eigen nummer (opgelost):** de keuze toont nu ook alle eigen nummers uit de instellingensensor. Eerder verschenen alleen nummers met een gesprek in het geladen venster, waardoor een vierde nummer zonder recente gesprekken ontbrak.
- **Meervoudige selectie** (`own_number_multiselect`, standaard `false`); `default_own_number` mag dan door komma's gescheiden zijn.
- **Selecteerbare en klikbare nummers** (`link_numbers`, standaard `false`): nummers worden `tel:`-links. De tekst blijft altijd selecteerbaar en kopieerbaar.
- **Zoeken** (`show_search`, standaard `false`) op naam en nummer, voor cijfers onafhankelijk van het formaat. Tijdens zoeken worden alle resultaten getoond, niet alleen `max_rows`. De toets **e** in het veld activeert **niet** de snelbalk "Entiteiten" van Home Assistant; `Esc` wist het veld.
- **Groeperen** (`show_grouping`, standaard `false`; voorinstelling `default_group`: `none`/`name`/`number`): groepeert gesprekken op naam of nummer; groepen met meerdere gesprekken zijn ingeklapt en tonen aantal en laatste gesprek.
- **Lege titel (opgelost):** een bewust gewiste titel in de editor blijft leeg (opgeslagen als `""`) in plaats van terug te keren naar de standaardtitel; de kop vervalt dan.

### Nieuwe kaartsleutels

`own_number_multiselect`, `show_search`, `show_grouping`, `default_group`, `link_numbers` (allemaal standaard uit; bestaande kaarten blijven ongewijzigd). Zoeken, groeperen en meervoudige selectie gelden voor de gesprekkenlijst, niet voor berichten op het antwoordapparaat.

## Nieuw in 1.6.1

**Teststatus, eerlijk:** de koppeling is getest tegen een *gesimuleerde* event-bus (23 automatische tests) en de kaart is met testdata in een gesimuleerde browser gecontroleerd. **Niet getest tegen een echt Notification Center en niet op echte FRITZ!Box-hardware.** Feedback is welkom.

### Notification Center (optioneel)

De integratie kan haar meldingen naar het **Notification Center** sturen, een aparte optionele integratie die meldingen van meerdere integraties verzamelt, op urgentie sorteert en aflevert. Deze integratie *meldt* alleen en werkt volledig zonder het Notification Center door (geen fout, geen logspam). Het transport is de Home Assistant-event-bus (geen MQTT, interface "schema 1"). De bestaande events (`fritzbox_anrufe_missed_call`, `fritzbox_anrufe_new_voicemail_message`) blijven ongewijzigd.

| Meldingstype | Urgentie | Wanneer |
| --- | --- | --- |
| `connection_lost` | Waarschuwing | Oproeplijst **en** instellingen niet op te halen; sluit zich bij herstel |
| `missed_call` | Info | Gemiste oproep (live-oproepmonitor), eenmalig |
| `new_voicemail` | Info | Nieuw bericht op het antwoordapparaat, eenmalig |
| `update_available` | Info | Nieuwere versie van deze integratie op GitHub; sluit zich na de update |

Telefoonnummers en namen staan alleen als plaatshouders in de meldingen en worden nooit gelogd. Bij het starten worden bestaande toestanden alleen als beginstand gemeld (geen push). De teksten bestaan in Duits, Engels, Nederlands, Frans en Spaans; het Notification Center kiest de taal.

**Schakelaars:** kaart → tandwiel → "Notification Center" (hoofdschakelaar en een schakelaar per meldingstype, op urgentie gesorteerd) of *Instellingen → Apparaten & diensten → FRITZ!Box Anrufe → Configureren → Notification Center*. Uitgeschakelde meldingstypen worden niet verstuurd. Met `read_only: true` in de kaartconfiguratie verbergt de kaart de schakelaars van dit onderdeel en toont alleen de stand.

| Service | Doel |
| --- | --- |
| `fritzbox_anrufe.set_notification_center` | Hoofdschakelaar (`enabled`) |
| `fritzbox_anrufe.set_notification_type` | Meldingstype schakelen (`nc_type`, `enabled`) |

Beide alleen voor beheerders; geef bij meerdere FRITZ!Boxen `entry_id` mee.

## Nieuw in 1.6.0

**Teststatus, eerlijk:** alles hieronder is getest tegen een *gesimuleerde* FRITZ!Box (23 automatische tests) en de kaart is in een browser met testdata gecontroleerd. **Het is niet getest op echte FRITZ!Box-hardware.**

| Functie | Wat het doet |
| --- | --- |
| Telefoonnummers | Tik op een telefoonapparaat op het tabblad Instellingen voor een pop-up met aansluiting, uitgaand, inkomend en intern nummer ("alle" = gaat over op alle nummers). Tabblad Instellingen → "Nummers": externe nummers (TR-064 `GetNumbers`) en interne nummers per apparaat. IP-telefoons/apps komen via TR-064; analoge/DECT-nummers komen nog uit de webinterface van de box en zijn gemarkeerd als "niet geverifieerd". Ontbrekende waarden tonen "–". Of FHEM interne nummers toont kon ik niet bevestigen; de implementatie volgt de AVM-documentatie. |
| Wekker | Toont tijd, weekdagen, naam en status. **Aan/uit zetten** gebruikt de gedocumenteerde TR-064-aanroep. AVM heeft **geen** TR-064-aanroep voor tijd/weekdagen, dus een wekker *wijzigen* (de box heeft vaste plaatsen, meestal 3) is **experimenteel** via de webinterface; het resultaat wordt teruggelezen en een afwijking wordt als fout gemeld. |
| Doorschakeling | Toont bestaande regels, schakelt ze aan/uit, **verwijdert** en **maakt** ze **aan** (knop "Nieuwe doorschakeling"; bevestiging met twee klikken, alleen beheerder). **Experimenteel:** AVM heeft hiervoor geen TR-064-aanroep; de integratie gebruikt dezelfde formuliervelden als de webinterface van de box (`callRedi` / `rul_edit`, opgeslagen via `data.lua`). Veldnamen en waarden zijn uit de paginascripts van een FRITZ!Box 5690 Pro gelezen; **opslaan is niet op echte hardware getest.** Beveiligingen: waarden worden met de lijsten van de box vergeleken, na het opslaan wordt teruggelezen (geen treffer = fout), een tweefactorvraag wordt niet omzeild. Bestaande regels kunnen niet worden bewerkt (verwijderen en opnieuw aanmaken). |
| Gespreksstatistiek | `sensor.fritzbox_anrufe_anrufstatistik` (totaal, nieuw, vandaag, laatste 7/30 dagen, laatste gesprek, laatste 14 dagen, per uur, lijst) en `sensor.fritzbox_anrufe_letzter_ab_anruf` (tijdstempel). Telt wat de box nu op het antwoordapparaat bewaart – niet alle gesprekken. Kaarttabblad "Statistiek" (`show_statistik`, standaard uit). |
| Versie en updatemelding | Op drie plekken: kaart → tandwiel → "App-versie", bovenaan de kaarteditor, optiesdialoog. De integratie controleert de GitHub-releases bij het starten en elke 12 uur; een nieuwere versie is oranje gemarkeerd. Is GitHub niet bereikbaar, dan werkt alles gewoon door. |

### Services (alleen beheerders)

| Service | Doel |
| --- | --- |
| `fritzbox_anrufe.set_alarm_clock_enabled` | Wekker aan/uit (`index`, `enabled`) |
| `fritzbox_anrufe.set_alarm_clock` | Tijd / weekdagen / naam / status instellen (experimenteel) |
| `fritzbox_anrufe.set_deflection_enabled` | Doorschakelregel aan/uit via TR-064 (`deflection_id`, `enabled`) |
| `fritzbox_anrufe.create_call_forwarding` | Doorschakeling aanmaken (experimenteel): `mode` (`to`/`from`/`all`), `target`, `from_number`, `dest_type` (`number`/`answering_machine`/`phone`), `dest`, `own_number`, `kind` |
| `fritzbox_anrufe.set_call_forwarding_enabled` | Doorschakeling van de webinterface aan/uit (`uid`, `enabled`; ID's in attribuut `forwardings`) |
| `fritzbox_anrufe.delete_call_forwarding` | Doorschakeling verwijderen (`uid`) |
| `fritzbox_anrufe.check_for_update` | GitHub-versiecontrole direct uitvoeren |
| `fritzbox_anrufe.collect_diagnostics` | Ruwe antwoorden van de box (alleen lezen) voor foutmeldingen; geeft een antwoord terug |

Bij meerdere FRITZ!Boxen geef je ook `entry_id` mee.

### Diagnose bij verkeerde nummers of doorschakeling

Als interne nummers of doorschakelregels ontbreken of niet kloppen, voer je *Ontwikkelaarstools → Acties → `fritzbox_anrufe.collect_diagnostics`* uit. Het antwoord bevat de ruwe antwoorden van de box (TR-064 en de webpagina's `telDevices` en `callHan`, ingekort, zonder sessie-id). Voeg het toe aan een GitHub-issue; het bevat je telefoonnummers, controleer en anonimiseer het dus eerst. Leesfouten staan ook als waarschuwing in het logboek.

### Kaartsleutels

`show_statistik` (standaard `false`), `show_settings_numbers`, `show_settings_alarms`, `show_settings_deflections` (standaard `true`), `entity_stats`, `entry_id`, `color_icon_statistik`. Voorbeeld:

```yaml
type: custom:fritzbox-anrufe-card
entity_eingehend: sensor.fritzbox_anrufe_eingehend
entity_ausgehend: sensor.fritzbox_anrufe_ausgehend
entity_verpasst: sensor.fritzbox_anrufe_verpasst
show_einstellungen: true
show_statistik: true
```

**Correctie:** op FRITZ!OS 8 geeft de pagina `telDev` (niet `telDevices`) HTML met een ingebedde apparatenlijst in plaats van JSON; dit wordt nu gelezen. De structuur is bekeken op een echte FRITZ!Box 5690 Pro (FRITZ!OS 8.40) en de parser ertegen getest; een volledige run in Home Assistant volgt nog. Interne nummers worden getoond zoals ze op de box gekozen worden (`**610`). Is er geen doorschakelregel op de box (pagina `callRedi`, lege regellijst), dan blijft de lijst leeg; de integratie kan geen regels aanmaken.

## Feedback, experimentele functies en privacy

Nog niet bevestigde functies hebben in de kaart het label “Experimenteel”. Ga er met de muis over (tik op je telefoon) voor ✓ (werkt) en ✕ (probleem). De volledige lijst staat in [EXPERIMENTELL.md](EXPERIMENTELL.md) (Duits) en in de kaart bij de instellingen (zet die categorie aan in de kaarteditor).

Feedback en wensen: https://feedback.meinesmartewelt.de/ · Persoonlijke hulp: https://meinesmartewelt.de/meine-tickets

**Privacy:** zonder klik wordt niets verstuurd. Na je bevestiging stuurt ✓ project, versie, functie en Home Assistant-versie naar feedback.meinesmartewelt.de. ✕, “Feedback geven” en “Wens voorstellen” laden die pagina pas na de klik in een venster. Welke labels je al hebt beoordeeld, wordt in je Home Assistant-gebruikersgegevens bewaard.

## Bekende beperkingen

- **Nieuw in 1.7.0, niet op echte hardware/dienst getest:** het omgekeerd zoeken is alleen tegen gesimuleerde antwoorden getest (search.ch was vanuit de bouwomgeving niet bereikbaar); de kwaliteit van search.ch-resultaten is niet getest. `delete_call_list` gebruikt de webinterface van de box (geen TR-064), is sinds 1.8.2 gecontroleerd en wist altijd de hele lijst. Zoeken/groeperen/meervoudige selectie gelden niet voor berichten op het antwoordapparaat.
- **Nieuw in 1.6.1:** de Notification Center-koppeling is alleen getest tegen een gesimuleerde event-bus, niet tegen een echt Notification Center. `read_only` werkt voorlopig alleen op dit onderdeel van de kaart.
- Nummers, wekker, doorschakeling, statistiek en updatecontrole zijn **niet op echte hardware getest**.
- Wektijd/weekdagen worden via de webinterface van de box geschreven (ongedocumenteerde formuliervelden); terugleezen voorkomt stille mislukkingen.
- Aanmaken/verwijderen van doorschakelingen loopt via de webinterface van de box (geen AVM-interface) en is **niet op echte hardware getest**; bestaande regels kunnen niet worden bewerkt.
- Interne nummers van analoge/DECT-telefoons kunnen ontbreken, afhankelijk van FRITZ!OS.
- De statistiek telt alleen berichten van het antwoordapparaat.
- Oudere kaartteksten (gesprekslijst, antwoordapparaat, telefoonapparaten) zijn nog alleen Duits; de nieuwe teksten zijn vertaald.

## Probleemoplossing

- Kaart niet bijgewerkt: browser geforceerd verversen (Ctrl+F5), service worker / companion-appcache wissen.
- Zet debug-logging aan voor `custom_components.fritzbox_anrufe` en kijk in *Instellingen → Systeem → Logboeken*.
- Meldingen: https://github.com/Meine-smarte-Welt/fritzbox_anrufe/issues

## Bestandsintegriteit

Elk `.py`-, `.js`- en `.yaml`-bestand begint met een SHA256-commentaar over de inhoud vanaf regel 2 (`tail -n +2 bestand | sha256sum`). JSON-bestanden staan hier (`sha256sum bestand`):

| Bestand | SHA256 (versie 1.8.2) |
| --- | --- |
| `__init__.py` | `ffa1d955a2ed6c6ed973d5781fc2964ed92e434501fcc549741a6026322d783d` |
| `alarm.py` | `2c6fe984763d42720ae006cbcf8f6be1816aaca95dfa47474c3bcb7d92c509af` |
| `base.py` | `0257bfe728f771fc20e36d22f17ff3165e1cf3a99526a19ffac453302461dec1` |
| `call_forwarding.py` | `7037441eef3dac7af983a0ff119bb7e02ad47c0d3da7ec85d358349d17dcebe2` |
| `call_log.py` | `d5fbe78ae47289473b22bdca704ac859748e26c5dd224408adc2172c5917d98b` |
| `call_stats.py` | `7aca0bbfcb5891bb24268d62d130353394a829f389f342931b7300b768a5e166` |
| `config_flow.py` | `c34b9848950dfd94d2aca27addaa454603af2cdf44eac45db1fcdc9336eaa8a4` |
| `const.py` | `abd6c8be89f352cbb2bbf4c5eff1e26346941e52125928df88ff2f1ff2be4756` |
| `deflection.py` | `1e3c4fe6663cae9faa4fc2118e9a64facdf07a10a9eae9d3769791b63a042401` |
| `http.py` | `203a814eef7cd7d7f7fb286b93fc78efb241c5d0e79eeb0d455a539b3059238f` |
| `notification_bridge.py` | `b3c3892d34ff1b9f9abf84e29fb65baea069f31f15e69ea7afd7c95585908cb0` |
| `notifications.py` | `3b4a66a57a7aa21229e80419ae9f549c2d9d336e13ae98353aa8e32530c33257` |
| `reverse_lookup.py` | `e7f1c87debc6354656965c38f227fa94557217d2695554d631698f6f093a9a13` |
| `sensor.py` | `6793e4fccbcce8fa49c07d81c28083d6f7d7deb98196a90d9cbeebc09f04bafd` |
| `settings_data.py` | `98ff029877ac792288741906fc07a41dd6614a1dcbc1d6750fa5f79b27393cb5` |
| `spam.py` | `d1c3291af1dc13d46ce99bb3661b42fb191a6d86aa41a7b5ceb39f36392372c2` |
| `switch.py` | `fb1c51c2abd916ecd0becc4e237c9f4f28bd9efba3c884ba0d21a87fe61dfafc` |
| `tam.py` | `40e99bb075a287d4698c2cea9e3e991db588dbce3fa4a3e1d19ef9c0b9ed1572` |
| `telephony.py` | `de1f7f4bf55c9baa597b80fb1c8dd201f3b2729d364d1f7c137e81f06479ee4f` |
| `update_check.py` | `012fb39991a8d6075e742182ca1fba15e35f2d5db688a880871cd65a74114261` |
| `voicemail.py` | `503d7f948b7b8323b94111de58b64baa4c400e79a0db02f2952c41fced503438` |
| `services.yaml` | `6afd1ef10c2429001fa0d6fc939c140bfe4ca111f13579a62c6d1f2f7e4008e3` |
| `www/fritzbox-anrufe-card.js` | `8a6a2f167a11073768b90949b60621c6be29aeafa9ccd70829ff5bf89e6711a1` |
| `manifest.json` | `6b90a4acd1776d801a398cd0a2dbedca3b5a4191ab4b279946b04acd87b04a9b` |
| `strings.json` | `aaf9e088bfe6bca9732c89011147202ec29ad07fd27efb8ec29b47398ab67c2d` |
| `translations/de.json` | `4028d2b07117d35a00c07b1c2d3c98448d786c5fd18ef37c54bc9a7d2bb54595` |
| `translations/en.json` | `aaf9e088bfe6bca9732c89011147202ec29ad07fd27efb8ec29b47398ab67c2d` |
| `translations/nl.json` | `642e0ae5356e0fe55a352fab19550650fd5888f5a912d82599ef4d1f17b69823` |
| `icons.json` | `a3a29c74750dffbd0bfc5f5a365c30a3c38777ba4a1291ebe55dfdfc27dd48ea` |
