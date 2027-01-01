# V-ZUG Panel: manual

**English** · [Deutsch](MANUAL.de.md) · [Back to the README](../README.md)

Everything the README keeps short. As of version 1.0.5.

## Supported appliances

| Appliance | Models | Tested |
|---|---|---|
| Washing machine | AdoraWash V2000, V4000, V6000 and older Adora SLQ | V2000 on a real appliance, V6000 and SLQ with a recording |
| Dryer | AdoraDry V2000, V4000, V6000 and older Adora TSLQ | V4000 on a real appliance, TSLQ with a recording |
| Dishwasher | AdoraDish V2000, V4000, V6000 | V6000 with a recording |
| Oven and steamer | Combair V4000, V6000; CombairSteamer V6000; CombiSteamer V6000; CombiSteam HSL, MSLQ, XSL | CombairSteamer V6000 with a recording |
| Hob | CookTop V6000 | not yet |
| Refrigerator | CombiCooler V4000, Cooler V2000 | not yet |
| Wine cabinet | WineCooler V4000 | not yet |

"With a recording" means: with stored answers of a real appliance. Other models with V-ZUG-Home speak the same language and can be added. Please report how well yours works in an [issue](https://github.com/Diegofuego871/ha-vzug-panel/issues).

What an appliance can do depends on its type:

- **Washing machine, dryer, dishwasher:** everything on this page
- **Oven and steamer:** tile, notifications, routines and log as soon as the appliance reports a remaining time, plus consumption and software. Temperatures, cooking chamber and light are not available
- **Hob, refrigerator, wine cabinet:** status, messages of the appliance, settings and software. Cooking zones, temperatures and doors are not available. Without a programme there is no "finished" either

## Features

### Panel

- **Dashboard cards:** one card per appliance like its tile in the panel, for every user
- **Tiles:** programme, remaining time, progress as a ring and a drum that turns while the machine is running. Grouped by the areas of Home Assistant. Drag to arrange the tiles within them and whole areas
- **Look:** name, colour and symbol for each appliance. The name in Home Assistant stays unchanged
- **Appliance:** everything the appliance offers, such as child lock, brightness, consumption and updates of its software
- **Log:** every programme of the last year with duration, electricity and water, to search, filter and sort
- **Statistics:** runs, electricity, water and duration as bars, from 1 day to 1 year, with the comparison to the period before

### Notifications

- **Push message:** when the machine is finished, with the buttons "Unloaded" and "Remind me later", in the colour and with the symbol of the appliance. Programme, duration, time of the end, electricity and water can be chosen one by one, and so can their order. If you like, with quiet hours and the remaining time of other appliances
- **Reminder:** as often and at the interval you enter. Door contacts and motion sensors end it as soon as somebody was there
- **Live Activity:** remaining time and expected end on the lock screen of iPhone (Companion App 2026.8 or later for the end) and Android. You choose what goes where in the preview: tap a place, then set end time, percent, programme, bar or background. On Android it stays away until the next programme once swiped away. Off by default, with a test of 30 seconds

### Routines

A routine begins when a machine is finished, is almost finished, starts or crease protection ends. Then its steps run from top to bottom. The eye next to a routine shows at which clock time each step happens, what is checked before it and what is skipped. The double eye at the top of the settings shows this for all routines and messages of the appliance together.

The content of a push message or reminder is built from your own text and blocks such as programme, duration, electricity or the time left of other appliances, with a preview. Without own content it says what is set in the tab "Messages".

![Editor for the content of a message](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/message-en.png)

- **Steps:** push message, tone on media players, action, wait, remind. Each one only at certain times if you like
- **Conditions:** time of day, somebody home, X minutes after the end of the programme, nobody there or the state of an entity, also for a certain time already
- **Repeat:** several steps as a group, for example a tone every 30 minutes while nobody has been in the laundry room
- **Tones:** bell, chime, marimba and pip, to listen to in the browser or in the app. After the tone the volume of the media player returns to what it was. They are also in the media browser under "V-ZUG Panel"
- **Duplicate:** for the same appliance or another one. The copy is switched off at first
- **Times:** every duration can be chosen freely, from 1 minute to 12 hours

![Routine with a group: tone and message while nobody was there](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine-en.png)

## Requirements

- Home Assistant 2026.12.1 or newer
- A V-ZUG appliance with V-ZUG-Home in the same home network

## Installation

1. Search for "V-ZUG Panel" in HACS and download it.
2. Restart Home Assistant.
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

## Dashboard cards

Every appliance has a card for the dashboards of Home Assistant. It shows the same as its tile in the panel: remaining time, programme, consumption, hints and, once finished, the button "Unloaded". Tapping anywhere on it opens the log and the statistics; the gear there leads administrators to the settings of the appliance.

1. Edit the dashboard, choose "Add card" and search for the name of the appliance or for "V-ZUG".
2. Choose the card of the appliance. The only setting is the appliance itself.

Name, colour, symbol, animation and what is shown come from the settings in the panel. A change there applies to all cards at once. As YAML:

```yaml
type: custom:vzug-panel-card
device_id: 0123456789abcdef0123456789abcdef
```

Every user who may open the dashboard sees the card. "Unloaded" is a button of Home Assistant there and works for everyone who may use the entity. A tap on the card opens the log with the statistics; for administrators a gear there leads to the settings. If the card is missing after an update or still looks as before, reload the page; in the app, reset the frontend cache under "Companion app" > "Troubleshooting".

## Entities of an appliance

Which ones exist is decided by the appliance. They appear by themselves, their names come from the appliance in its language. Automations, dashboards and other integrations can use them.

- **Settings:** switches, numbers and selections, for instance child lock, button tone or drying level
- **Programme:** select, start delay, send to the appliance, stop. Only on appliances that offer it
- **Consumption:** energy and water in total, for the last programme and on average, reset counters
- **Display:** dashboard card (holds the data of the card), unloaded
- **Appliance:** connection, status, end of programme, message, error, V-ZUG-Home, cloud connection, software with update

While the appliance is switched off, consumption and message keep their last value. "Connection" then shows "Disconnected" and names the last contact. Everything else is unavailable until the appliance is back, which takes about a minute at most after switching it on.

## Limits

- **Changing settings:** V-ZUG-Home on the appliance must be set to "Operate and display". Otherwise it refuses changes.
- **Setting up Wi-Fi:** The appliance must already be on your home network. Adding it over Bluetooth is not available here.
- **Delay:** The appliances are polled. "Finished" arrives about 30 to 60 seconds late, a run started by hand is noticed up to 5 minutes later.
- **Language of the appliance:** Its message that a programme is finished is only recognised in German. In other languages a run counts as finished once the appliance has been in standby for two minutes.
- **Restart:** A running routine continues about a minute after Home Assistant has started. A step that was just being carried out is not repeated, even if it did not finish. What is more than an hour overdue is dropped; reminders and repetitions still apply as long as the laundry is waiting. Anyone who passed a sensor during the restart goes unnoticed. If the steps of the routine were changed in the meantime, it ends.
- **During the start:** If a programme ends while Home Assistant is starting, the message and the routines follow one minute after the start.
- **Stopping:** Switching off or deleting a routine and "Pause messages and routines" end a running routine at once. Remaining steps, such as switching the light off again, are left out.
- **Clock of the appliance:** If it is more than an hour off, the time of Home Assistant counts, provided the run was observed. The duration is then accurate to about a minute.
- **Another appliance at the address:** It is not taken over, the appliance counts as unreachable. If Home Assistant does not find the new address by itself, set it with "Reconfigure". After its network module has been replaced, remove the appliance and add it again.
- **Never reached:** If an appliance has not been reachable since it was added or since the update to 0.13.0, it takes up to 10 minutes to appear after switching it on.
- **Repeat:** The first round always runs; the conditions of the group only apply before each repetition. 12 hours after the end an appliance counts as unloaded, after that nothing is repeated. A sensor without connection counts as quiet.
- **Remaining time in messages:** It applies to the moment of the message and does not count down there. The time of day is therefore next to it.
- **Log and statistics:** They start with version 0.4.0, so long periods fill up over time. From earlier runs only those the appliance still reports are taken over. The duration is missing if the start was not observed.
- **Groups:** Notify groups from the configuration file can be chosen. Groups created in the user interface of Home Assistant only accept text and are therefore not offered. Home Assistant does not say who belongs to a group. So a button from a group counts from every user who has registered the Companion App, and "Remind me later" applies to the whole group.
- **Detect unloading:** settings of the appliance, "Messages" tab. Door contacts and motion sensors chosen there count like a tap on "Unloaded" after the end, one is enough. A contact on the door of the appliance is the most exact. A motion sensor also responds if someone merely walks past: then no further reminder comes. A contact does not suit a dishwasher that opens its door by itself at the end.
- **Unloaded after:** Only a tap on "Unloaded" is exact. Otherwise the panel infers it from signs: crease protection ended early, appliance switched off or woken, a sensor chosen for the reminders or in routines, tumble dryer in the same area started, next programme started. "~" means approximately, "max." means the appliance was empty by then at the latest. After 12 hours the value stays empty. Reminders and routines do not follow these signs, only the sensors chosen for that.
- **Designing the Live Activity:** On the iPhone the countdown always comes with a bar, and percent and bar advance in steps of about 5 %. With "Programme and time left" the time is text: it is updated about every four minutes and does not count down in between. Background and "Empties" exist on the iPhone only. The background can be chosen separately for "Running" and "Finished": switch at the top, then choose.
- **Android:** You set sound and display on the phone, in the notification settings of the Companion App. Push messages are listed there as "V-ZUG Panel", Live Activities as "V-ZUG Panel Live". Both appear only after the first message has arrived.
- **Live Activity swiped away:** On the iPhone it comes back with the next update, because Home Assistant does not report the swipe there. This happens less often without a bar, with the end instead of percent at the top right and without "Programme and time left": the panel then only updates when the end changes and when the programme finishes. It only stays away completely if you switch the Live Activity off in the settings of the appliance. On Android it stays away until the next programme; with a group of phones, the whole group then rests. The message "finished" still arrives.

## Security

- Every user sees the panel. Without administrator rights it only shows the tiles, the log and the statistics, read-only. Only administrators may change, test or trigger anything; the server checks this and does not even send recipients and routines to others.
- The dashboard card itself only reads the sensor "Dashboard card". Like any state, every signed-in user can read it. It holds what the tile shows, no recipients and no address. Only the window that opens on a tap calls commands of the panel, with the same rights as there.
- The entities of an appliance follow the rights of Home Assistant. By default every user may operate them, also child lock and stopping a programme. Only administrators may update the software.
- You enter user name and password of an appliance in the dialog of Home Assistant. They are only in its configuration, never in the panel or the log.
- Only the source code of the panel is reachable without login, because browsers load modules without a token. It contains no user data.
- The media player fetches tones through a signed address that expires shortly after the tone ends. If the player refuses it, or a tone is started from the media browser, Home Assistant signs the address itself, usually for a day.
- A button in a push message only works if it comes from the phone of a recipient. If a group is a recipient, a user with a registered Companion App is enough.
- V-ZUG Panel addresses discovered appliances over unencrypted HTTP. Do not expose them to the internet and set a password on the appliance if it offers one.
- With "https://" in the address the connection is encrypted, but the certificate is not checked, because the appliances issue it themselves. This does not protect against someone in your home network who pretends to be the appliance.
