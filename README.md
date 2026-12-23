[Deutsch](README.de.md)

<div align="center">

<img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/icon@2x.png" alt="V-ZUG Panel" width="112" height="112">

</div>

# V-ZUG Panel

A sidebar panel for V-ZUG appliances in Home Assistant. It talks directly to the appliances in your home network, without a cloud and without another integration.

> **Early development.** Reading a real washing machine and a real dryer works. Messages, Live Activity, tones and changing settings have so far only been checked with simulated appliances.

![Tiles of a washing machine, a dryer and a dishwasher](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/panel.png)

## Features

- **Tiles:** grouped by the areas of Home Assistant, in the order you drag them into; programme, remaining time, progress as a ring and a drum that turns while the appliance is running
- **Settings:** messages, display and routines per appliance through the gear icon, with a preview. Name, colour and symbol can be chosen, the name in Home Assistant stays unchanged
- **Appliance:** everything the appliance offers through the slider icon, such as child lock, brightness, consumption and updates of its software
- **Log:** every programme of the last year with duration, energy and water through the clock icon, to search, filter and sort
- **Push message:** when the appliance is finished, with reminder, quiet time and the buttons "Unloaded" and "Remind me later", in the colour and with the symbol of the appliance. If you like, with the remaining time of other appliances
- **Live Activity:** remaining time on the lock screen of iPhone and Android, independent of the push message, off by default, with a test of 30 seconds
- **Routines:** when an appliance is finished, is almost finished, starts or crease protection ends: push message, tone on media players, action, wait, remind. Several steps can be repeated as a group, for example every 30 minutes while nobody has been in the laundry room. If you like, only when conditions are met, and each step only at certain times
- **Tones:** bell, chime, marimba and pip are included and can be listened to in the browser or the app. A tone plays at the volume chosen in the routine; afterwards the media player returns to its previous volume by itself
- **Remind only if nobody was there:** door contacts and motion sensors end the reminder
- **Everything as entities:** each setting, value and action is an entity of Home Assistant. Automations, dashboards and other integrations can use them

![Routine as a flow from top to bottom](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine.png)

## Requirements

- Home Assistant 2026.12.1 or newer
- A V-ZUG appliance with V-ZUG-Home in the same home network

## Installation

1. In HACS, add `https://github.com/Diegofuego871/ha-vzug-panel` as a custom repository of type "Integration".
2. Install "V-ZUG Panel" and restart Home Assistant.
3. Under Settings > Devices & services, add "V-ZUG Panel", see below.

## Connecting appliances

1. Bring the appliance onto your home network and switch on V-ZUG-Home in its user settings.
2. Under Settings > Devices & services, add "V-ZUG Panel", or tap "+" in the panel. Discovered appliances appear in a list.
3. If none appears, enter the IP address by hand. The search does not find an appliance in a different network (VLAN).
4. If the appliance is protected by a password, Home Assistant asks for it.

Repeat this for each appliance. A new address can be set with "Reconfigure" in the menu of the entry.

### Moving from version 0.2

1. First add each appliance in V-ZUG Panel while the other V-ZUG integration that version 0.2 needed is still set up. This takes over settings, routines, name and area.
2. Then remove the other integration. Both at once disturb each other, because the appliances do not tolerate parallel requests.

Its entities disappear with it. Automations and cards that use them have to be changed to the new entities.

## Entities of an appliance

Which ones exist is decided by the appliance. They appear by themselves, their names come from the appliance in its language.

- **Settings:** switches, numbers and selections, for instance child lock, button tone or drying level
- **Programme:** select, start delay, send to the appliance, stop. Only on appliances that offer it
- **Consumption:** energy and water in total, for the last programme and on average, reset counters
- **Appliance:** status, end of programme, message, error, V-ZUG-Home, cloud connection, software with update

The button "Start programme" is disabled by default, because it starts the appliance without anyone standing in front of it. You can enable it in the entity settings.

## Limits

- **Changing settings:** V-ZUG-Home on the appliance must be set to "Operate and display". Otherwise it refuses changes.
- **Ovens, hobs and fridges:** Temperatures and functions of individual zones are not available.
- **Setting up Wi-Fi:** The appliance must already be on your home network. Adding it over Bluetooth is not available here.
- **Delay:** The appliances are polled. "Finished" arrives about 30 to 60 seconds late, a run started by hand is noticed up to 5 minutes later.
- **Language of the appliance:** Its message that a programme is finished is only recognised in German. In other languages a run counts as finished once the appliance has been in standby for two minutes.
- **Restart:** A running routine is not continued after a restart of Home Assistant, nor is a group "Repeat".
- **Repeat:** The first round always runs; the conditions of the group only apply before each repetition. 12 hours after the end an appliance counts as unloaded, after that nothing is repeated. A sensor without connection counts as quiet.
- **Remaining time in messages:** It applies to the moment of the message and does not count down there. The time of day is therefore next to it.
- **Log:** It starts with version 0.4.0. From earlier runs only those the appliance still reports are taken over. The duration is missing if the start was not observed.
- **Groups:** Notify groups from the configuration file can be chosen. Groups created in the user interface of Home Assistant only accept text and are therefore not offered. The buttons in a push message only work on phones that are chosen individually as recipients.
- **Live Activity swiped away:** On Android it does not come back for this run; with a group, the whole group then rests. Home Assistant does not report this for the iPhone yet. It may therefore reappear with the next update.

## Security

- The panel and all its commands are for administrators only.
- You enter user name and password of an appliance in the dialog of Home Assistant. They are only in its configuration, never in the panel or the log.
- Only the source code of the panel is reachable without login, because browsers load modules without a token. It contains no user data.
- The media player fetches tones through a signed address that expires shortly after the tone ends.
- A button in a push message only works if it comes from the phone of a recipient.
- V-ZUG Panel addresses discovered appliances over unencrypted HTTP. Do not expose them to the internet and set a password on the appliance if it offers one.

## Not affiliated

This is a private project, not affiliated with or endorsed by V-ZUG AG. The name only describes which appliances it is for. V-ZUG and the V-ZUG logo are trademarks of V-ZUG AG.

## License

[MIT](LICENSE). Icons: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). The tones are self-made.
