| [🇩🇪<br>**Deutsch**](README.md) | 🇬🇧<br>**English** | [🇳🇱<br>**Nederlands**](README.nl.md) |
|:-:|:-:|:-:|

[![Subscribe on YouTube](https://img.shields.io/badge/YouTube-Subscribe-FF0000?logo=youtube&logoColor=white)](https://www.youtube.com/@meinesmartewelt?sub_confirmation=1)
[![Facebook](https://img.shields.io/badge/Facebook-Follow-1877F2?logo=facebook&logoColor=white)](https://www.facebook.com/meinesmartewelt)
[![Instagram](https://img.shields.io/badge/Instagram-Follow-E4405F?logo=instagram&logoColor=white)](https://www.instagram.com/meinesmartewelt)
[![TikTok](https://img.shields.io/badge/TikTok-Follow-000000?logo=tiktok&logoColor=white)](https://www.tiktok.com/@meinesmartewelt)
[![Blog](https://img.shields.io/badge/Blog-Read-3b6642)](https://meinesmartewelt.de)
[![Support](https://img.shields.io/badge/Support-Linktree-ed8c2a)](https://meinesmartewelt.de/linktree)

# FRITZ!Box Calls

Home Assistant integration for the call monitor and call lists (incoming,
outgoing, missed) of an AVM FRITZ!Box, with answering-machine messages, a
dashboard card and – new in 1.6.0 – phone numbers, alarm clock, call
forwarding and call statistics.

> **Note:** The German [README.md](README.md) is the complete reference (all
> options, card keys, spam detection, multiple answering machines, version
> history). This page covers installation, setup and everything new in 1.6.1 and 1.6.0.

## Features

- Live call monitor (ringing / dialling / talking / idle) via the FRITZ!Box call monitor (TCP port 1012).
- Sensors for incoming, outgoing and missed calls, answering-machine messages (up to 5 machines, optional on/off switch).
- Bundled dashboard card `fritzbox-anrufe-card` with a graphical editor; every category can be switched on or off.
- Spam marking, voicemail playback, events for new messages and missed calls.
- **New in 1.7.0:** optional reverse lookup (off by default), service to delete the call list, search, grouping, multi-select and `tel:` links in the card.
- **New in 1.6.1:** optional Notification Center connection (missed call, new answering-machine message, connection lost, update available), switchable in the card and the options.
- **New in 1.6.0:** external and internal phone numbers, alarm clock, call forwarding (show / switch / delete / create, experimental), call statistics, version display with update hint, card texts in German, English and Dutch.

## Requirements

- Home Assistant 2025.6 or newer, an AVM FRITZ!Box.
- Call monitor enabled on the box (`#96*5*` on a connected phone).
- A FRITZ!Box user with the rights for phone, TR-064 and smart home / FRITZ!Box settings. Write actions (alarm clock, forwarding) only work for Home Assistant administrators.

## Installation

**HACS:** HACS → Custom repositories → `https://github.com/Meine-smarte-Welt/fritzbox_anrufe` → category *Integration* → download → restart Home Assistant → hard-reload the browser (Ctrl+F5).

**Manual:** copy `custom_components/fritzbox_anrufe` into your configuration folder, restart Home Assistant.

## Setup

*Settings → Devices & services → Add integration → "FRITZ!Box Anrufe"*, then enter host, user, password and the phone book. Options (history depth, spam, answering machines) are under *Configure*. The card is registered automatically; in YAML mode add the resource manually.

## What is new in 1.8.2

- **Verified (no longer experimental):** delete call list (`delete_call_list`) and delete message (`tam_delete`). “Works” feedback for 1.8.1 (delete call list 1×, delete message 3×); the error reported for 1.7.0 was fixed in 1.8.1 and has not been reported again.
- Wake-up call on/off and edit wake-up call stay experimental: nobody has confirmed the corrections from 1.7.1 yet.
- No other functional change. Issues and pull requests were not evaluated for this version.
- Tested against test data only, not on real FRITZ!Box hardware (the feedback comes from users).

## What is new in 1.8.1

- **Verified (no longer experimental):** reverse lookup while ringing and reverse lookup for answering machine messages (“works” feedback for 1.8.0, no open error).
- **Fixed (#10, phone book while ringing):** the call monitor often reports numbers in national form (`071…`) while the phone book holds them in international form (`+41 71…`), or the other way round; without a configured prefix `sensor.fritzbox_anrufe_live` then found no name. Another notation of the same number now counts as a match (`+`, `00`, leading `0`, country code of 1 to 3 digits; at least 6 digits). Experimental (`phonebook_match`). Whether this is the cause in your case is open: if the contact is in a phone book other than the configured one, it does not help.
- **Fixed (delete message):** if deleting fails, the card now shows the reason and the integration writes a log line (“message … could not be deleted”). Before, the message came back without explanation. An error was reported for 1.7.0; the cause could not be reproduced without a log. `tam_delete` is therefore experimental again. Possible cause: the FRITZ!Box user lacks the permission “Voice messages, fax messages, FRITZ!App Fon and call list” with write access.
- Tested against test data only, not on real FRITZ!Box hardware.

## What is new in 1.8.0

- **Fixed (#11, Home Assistant started about 4 minutes late):** the first data fetches (answering machine, call list, settings with version check) ran one after another during startup and held Home Assistant back until all were done. They now run in the background; after the first answering machine the remaining fetches run at the same time. Setup ends after connecting and reading the phone book.
- Until the first data arrives the sensors show “unavailable”. Notifications to the Notification Center start after the first fetch.
- If a first fetch takes longer than 30 seconds, its name and duration appear as a warning in the log, so you can see which fetch is slow on your FRITZ!Box.
- **New (experimental):** reverse lookup while ringing: if a number is neither in the FRITZ!Box nor in the phone book, the integration fills `from_name` of `sensor.fritzbox_anrufe_live` from the reverse lookup (attribute `from_name_source: reverse_lookup`) as soon as the service answers. Ringing is not delayed. Only with reverse lookup switched on (#10).
- **New (experimental):** answering machine messages: reverse lookup for messages without a name (magnifier in the card, attribute `reverse_lookup` per message), search box and grouping by name/number in the answering machine tab (`show_search`, `show_grouping`). The own-number multi-select is not available there: the FRITZ!Box message list does not provide the own number.
- **Fixed:** `default_own_number` now also filters with `show_filter_bar: false` (#5). Sorting stays tied to the bar.
- Tested against simulated fetches and test data only, not on real FRITZ!Box hardware. The time saved at startup has not been measured.
- **Not implemented:** deleting the call list by call type (the FRITZ!Box always deletes the whole list) and a reverse lookup provider for Germany/Austria (no documented interface).

## What is new in 1.7.1

- **Verified (no longer experimental):** reverse lookup, `tel:` links, search and grouping, own-number multi-select, call statistics, delete message, answering machine on/off and 2 to 5, phones and phone book, update check (“works” feedback for 1.7.0, no open error).
- **Fixed (wake-up call, still experimental):** a change made on the FRITZ!Fon reaches Home Assistant within two minutes; the card shows the phone for each wake-up call.
- Tested against test data only, not on real FRITZ!Box hardware.

## What is new in 1.7.0

**Test status, honestly:** the reverse lookup was tested with *simulated* answers (search.ch Atom format, JSON of a custom service) and the card with test data in a simulated browser. **Not tested against the real search.ch service nor on real FRITZ!Box hardware.** Feedback is very welcome.

### Reverse lookup (optional, OFF by default)

For numbers that are **not** in the FRITZ!Box phone book the integration can look up a name through a web service. For privacy ("local first") it is **off**: without enabling it no internet connection is ever made and nothing changes.

- **Enable:** *Settings → Devices & services → FRITZ!Box Anrufe → Configure → Reverse lookup (online)*.
- **Order:** the FRITZ!Box name (call list / phone book) always wins. Only if there is none the service is asked. No hit or an error keeps "Unbekannt".
- **Providers:** `search.ch` (Switzerland; according to its documentation queryable without a key, an API key can optionally be entered) and **Custom service**: an `https` URL with `{number}` (number with country code, without `+`) or `{number_plus}` (with `+`) and a JSON path to the name, e.g. `results.0.name`. More providers can be added in code (`reverse_lookup.py`, `PROVIDERS`).
- **Swiss numbers:** `071 123 45 67`, `+41 71 123 45 67` and `0041 71 123 45 67` are treated alike (home country selectable: CH, DE, AT, LI, NL). search.ch is queried in national format.
- **Cache:** hits are remembered (in memory and, with "Cache hits" on, across restarts for 90 days); "no hit" is remembered for 6 hours. Switching the feature off deletes the stored list.
- **Gentle:** at most 5 new lookups per call-list refresh, 5 s timeout each. Internal/too short numbers are never sent.
- **Display:** the name is in the `name` attribute of the call-list sensor, plus `reverse_lookup: true`; the card shows a small magnifier next to it. Call list only, not answering-machine messages.
- **Privacy:** when enabled, the looked-up number leaves your network and goes to the chosen service. Numbers and names are not written to the log.

### Delete the FRITZ!Box call list (service)

`fritzbox_anrufe.delete_call_list` (administrators only, optional `entry_id`) deletes the **complete** call list on the box.

- **Why not `DeleteCallList`?** The official TR-064 description of `X_AVM-DE_OnTel` has no such action. The service therefore sends the same form as the button *Telephony → Call list → Delete list* in the web interface. **Counted as verified since 1.8.2** (“works” feedback for 1.8.1).
- **Check:** afterwards the call list is read again; if entries remain the service reports an error instead of success.
- **No type filter:** the box always deletes the whole list, so there is deliberately no `type` parameter.
- The locally remembered failed outgoing calls are cleared as well. **Cannot be undone.**

### Dashboard card

- **Own number (fixed):** the selection now also lists all own numbers from the settings sensor. Before, only numbers with a call in the loaded window appeared, so a fourth number without recent calls was missing.
- **Multi-select** (`own_number_multiselect`, default `false`) for own numbers; `default_own_number` may then be comma separated.
- **Selectable and clickable numbers** (`link_numbers`, default `false`): numbers become `tel:` links. The text is always selectable and copyable.
- **Search** (`show_search`, default `false`) for name and number, format-independent for digits. While searching all hits are shown, not only `max_rows`. Typing **e** in the field does **not** trigger Home Assistant's "Entities" quick bar; `Esc` clears the field.
- **Grouping** (`show_grouping`, default `false`; preset `default_group`: `none`/`name`/`number`): groups calls by name or number; groups with several calls are collapsed and show count and last call.
- **Empty title (fixed):** a deliberately emptied title in the editor stays empty (stored as `""`) instead of the default title coming back; the header is then omitted.

### New card keys

`own_number_multiselect`, `show_search`, `show_grouping`, `default_group`, `link_numbers` (all off by default; existing cards stay unchanged). Search, grouping and multi-select apply to the call list, not to answering-machine messages.

## What is new in 1.6.1

**Test status, honestly:** the connection was tested against a *simulated* event bus (23 automated tests) and the card was checked with test data in a simulated browser. **It was not tested against a real Notification Center nor on real FRITZ!Box hardware.** Feedback is very welcome.

### Notification Center (optional)

The integration can send its messages to the **Notification Center**, a separate optional integration that collects messages from several integrations, sorts them by urgency and delivers them. This integration only *reports*; it keeps working fully without the Notification Center (no error, no log spam). Transport is the Home Assistant event bus (no MQTT, interface "schema 1"). The existing events (`fritzbox_anrufe_missed_call`, `fritzbox_anrufe_new_voicemail_message`) are unchanged.

| Message type | Urgency | When |
| --- | --- | --- |
| `connection_lost` | Warning | Call list **and** settings cannot be read; resolves when the connection returns |
| `missed_call` | Info | Missed call (live call monitor), one-off |
| `new_voicemail` | Info | New answering-machine message, one-off |
| `update_available` | Info | Newer version of this integration on GitHub; resolves after the update |

Phone numbers and names appear only as placeholders in the messages and are never written to the log. At start, existing states are only reported as initial state (no push). Texts exist in German, English, Dutch, French and Spanish; the Notification Center picks the language.

**Switches:** card → gear → "Notification Center" (master switch and one switch per message type, sorted by urgency) or *Settings → Devices & services → FRITZ!Box Anrufe → Configure → Notification Center*. Switched-off message types are not sent. With `read_only: true` in the card configuration the card hides this section's switches and only shows the state.

| Service | Purpose |
| --- | --- |
| `fritzbox_anrufe.set_notification_center` | Master switch (`enabled`) |
| `fritzbox_anrufe.set_notification_type` | Switch a message type (`nc_type`, `enabled`) |

Both for administrators only; pass `entry_id` with several FRITZ!Boxes.

## What is new in 1.6.0

**Test status, honestly:** everything below was tested against a *simulated* FRITZ!Box (23 automated tests) and the card was checked in a browser with test data. **It was not tested on real FRITZ!Box hardware.**

| Feature | What it does |
| --- | --- |
| Phone numbers | Tap a telephony device in the Settings tab for a popup with connection, outgoing, incoming and internal number ("all" = rings on all numbers). Settings tab → "Numbers": external numbers (TR-064 `GetNumbers`) and internal numbers per device. IP phones/apps come via TR-064; analogue/DECT numbers still come from the box web UI and are marked "unverified". Missing values show "–". I could not confirm that FHEM shows internal numbers; the implementation follows the AVM documentation. |
| Alarm clock | Shows time, weekdays, name, state. **Switching on/off** uses the documented TR-064 call. AVM has **no** TR-064 call for time/weekdays, so *changing* an alarm (the box has fixed slots, usually 3) is **experimental** via the web UI; the result is read back and a mismatch is reported as an error. |
| Call forwarding | Shows existing rules, switches them on/off, **deletes** and **creates** them (button "New call forwarding"; two-click confirmation, admin only). **Experimental:** AVM has no TR-064 call for this, so the integration uses the same form fields as the box web UI (`callRedi` / `rul_edit`, saved via `data.lua`). Field names and values were read from the page scripts of a FRITZ!Box 5690 Pro; **saving has not been tested on real hardware.** Safeguards: values are checked against the box lists, the list is read back after saving (no match = error), a two-factor prompt is not bypassed, time control and "important caller" rules are not touched. Existing rules cannot be edited (delete and recreate). |
| Call statistics | `sensor.fritzbox_anrufe_anrufstatistik` (total, new, today, last 7/30 days, last call, last 14 days, by hour, list) and `sensor.fritzbox_anrufe_letzter_ab_anruf` (timestamp). Counts what the box currently stores on the answering machine – not all calls. Card tab "Statistics" (`show_statistik`, off by default). |
| Version and update hint | Shown in three places: card → gear → "App version", top of the card editor, options dialog. The integration checks the GitHub releases at start and every 12 hours; a newer version is highlighted in orange. If GitHub is unreachable everything keeps working. |

### Services (administrators only)

| Service | Purpose |
| --- | --- |
| `fritzbox_anrufe.set_alarm_clock_enabled` | Switch an alarm clock on/off (`index`, `enabled`) |
| `fritzbox_anrufe.set_alarm_clock` | Set time / weekdays / name / state (experimental) |
| `fritzbox_anrufe.set_deflection_enabled` | Switch a forwarding rule on/off via TR-064 (`deflection_id`, `enabled`) |
| `fritzbox_anrufe.create_call_forwarding` | Create a forwarding rule (experimental): `mode` (`to`/`from`/`all`), `target`, `from_number`, `dest_type` (`number`/`answering_machine`/`phone`), `dest`, `own_number`, `kind` |
| `fritzbox_anrufe.set_call_forwarding_enabled` | Switch a web-UI forwarding rule on/off (`uid`, `enabled`; IDs in attribute `forwardings`) |
| `fritzbox_anrufe.delete_call_forwarding` | Delete a forwarding rule (`uid`) |
| `fritzbox_anrufe.check_for_update` | Run the GitHub version check now |
| `fritzbox_anrufe.collect_diagnostics` | Raw box answers (read-only) for bug reports; returns a response |

With several FRITZ!Boxes, pass `entry_id` as well.

### Diagnostics for wrong numbers or forwarding

If internal numbers or forwarding rules are wrong or missing, run *Developer tools → Actions → `fritzbox_anrufe.collect_diagnostics`*. The response contains the raw answers of the box (TR-064 and the web pages `telDevices` and `callHan`, truncated, without session id). Attach it to a GitHub issue; it contains your phone numbers, so check and redact first. Read errors are also logged as warnings.

### Card keys

`show_statistik` (default `false`), `show_settings_numbers`, `show_settings_alarms`, `show_settings_deflections` (default `true`), `entity_stats`, `entry_id`, `color_icon_statistik`. Example:

```yaml
type: custom:fritzbox-anrufe-card
entity_eingehend: sensor.fritzbox_anrufe_eingehend
entity_ausgehend: sensor.fritzbox_anrufe_ausgehend
entity_verpasst: sensor.fritzbox_anrufe_verpasst
show_einstellungen: true
show_statistik: true
```

**Fix:** on FRITZ!OS 8 the page `telDev` (not `telDevices`) returns HTML with an embedded device list instead of JSON; this is now parsed. The structure was inspected on a real FRITZ!Box 5690 Pro (FRITZ!OS 8.40) and the parser tested against it; a full run inside Home Assistant is still pending. Internal numbers are shown as dialled on the box (`**610`). If no forwarding rule exists on the box (page `callRedi`, empty rule list) the list stays empty; the integration cannot create rules.

## Feedback, experimental features and privacy

Features that are not confirmed yet carry an “Experimental” badge in the card. Hover (tap on a phone) to get ✓ (works) and ✕ (problem). The full list is in [EXPERIMENTELL.md](EXPERIMENTELL.md) (German) and in the card under the settings category (enable it in the card editor).

Feedback and wishes: https://feedback.meinesmartewelt.de/ · Individual help: https://meinesmartewelt.de/meine-tickets

**Privacy:** Nothing is sent without a click. After you confirm, ✓ sends project, version, feature and Home Assistant version to feedback.meinesmartewelt.de. ✕, “Give feedback” and “Request a feature” load that page in a window only after the click. Which badges you have rated is stored in your Home Assistant user data.

## Known limitations

- **New in 1.7.0, not tested on real hardware/service:** the reverse lookup was only tested against simulated answers (search.ch was unreachable from the build environment); the quality of search.ch hits is untested. `delete_call_list` uses the box web interface (no TR-064), is verified since 1.8.2 and always deletes the whole list. Search/grouping/multi-select do not apply to answering-machine messages.
- **New in 1.6.1:** the Notification Center connection was only tested against a simulated event bus, not a real Notification Center. `read_only` currently only affects this section of the card.
- Phone numbers, alarm clock, forwarding, statistics and the update check are **not tested on real hardware**.
- Alarm time/weekdays are written through the box web UI (undocumented form fields); read-back protects against silent failure.
- Creating/deleting forwarding rules goes through the box web UI (no AVM interface) and is **not tested on real hardware**; existing rules cannot be edited.
- Internal numbers of analogue/DECT phones may be missing depending on FRITZ!OS.
- Statistics only count answering-machine messages.
- Older card texts (call list, answering machine, telephony devices) are still German only; the new texts are translated.

## Troubleshooting

- Card not updated: hard-reload the browser (Ctrl+F5), clear the service worker / companion app cache.
- Enable debug logging for `custom_components.fritzbox_anrufe` and check *Settings → System → Logs*.
- Issues: https://github.com/Meine-smarte-Welt/fritzbox_anrufe/issues

## File integrity

Every `.py`, `.js` and `.yaml` file starts with a SHA256 comment of its content from line 2 on (`tail -n +2 file | sha256sum`). JSON files are listed here (`sha256sum file`):

| File | SHA256 (version 1.8.2) |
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
