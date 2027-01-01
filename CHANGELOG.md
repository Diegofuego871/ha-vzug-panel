# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/). [Deutsch](CHANGELOG.de.md)

## [1.0.16] - 2027-01-01

### Fixed

- Live Activity sent to a group: if someone in the group swiped it away, it stayed on the other phones after the end, with an old bar and "0:00". Now it is removed there when the programme ends.

## [1.0.15] - 2027-01-01

### Changed

- Android: push messages and Live Activities now have their own notification channels, "V-ZUG Panel" and "V-ZUG Panel Live", instead of "General". Sound, display and Do Not Disturb can be set separately from other Home Assistant notifications ([#1](https://github.com/Diegofuego871/ha-vzug-panel/issues/1)). Settings made for "General" do not carry over. Nothing changes on the iPhone.

## [1.0.14] - 2027-01-01

### Changed

- Live Activity after the end: "Finished" was shown twice, and at the top right it looked like a button. Now it says "Ready to unload" below the name and nothing at the top right.

### Fixed

- "Unloaded" and "Remind me later" in a push message had no effect if the message went to a group: the reminders kept coming. Now the buttons work there too.

## [1.0.13] - 2026-12-31

### Added

- Live Activity: two more displays below the name, "Programme and time left" and "Programme". The iPhone shows either the countdown or text there, so this time left is text: it is updated about every four minutes and does not count down in between.

## [1.0.12] - 2026-12-29

### Changed

- V-ZUG Panel is in the default Marketplace (HACS). README and manual describe the installation from there. The integration itself is unchanged.

## [1.0.11] - 2026-12-29

### Removed

- Button "Start programme": disabled by default and never confirmed on an appliance. It started an appliance without anyone standing in front of it. "Send to appliance" and "Stop programme" stay. The update removes a button you had enabled, please adjust automations that use it.

### Changed

- On the iPhone the panel no longer notices when a Live Activity is swiped away: it comes back with the next update. Home Assistant does not report the swipe there, and the integration no longer reads the internal data of the Mobile App for it. On Android it still stays away until the next programme.

## [1.0.10] - 2026-12-28

### Fixed

- Hints and messages of an appliance sometimes contained an empty box, for example "EcoManagement ▯ 0,8 kWh". These are symbols that only the display of the appliance knows. They are now left out, also in programme names.

## [1.0.9] - 2026-12-27

### Added

- Live Activity: the background can be chosen separately for "Running" and "Finished", for example coloured only once the machine is finished. Switch at the top of the preview, then choose.
- "Detect unloading" in the "Messages" tab: in addition to the automatic detection you can choose door contacts and motion sensors, up to 20. If one of them responds after the end, it counts like a tap on "Unloaded": message, reminders, repetitions and the Live Activity end. If you do not want any detection, switch it off there.
- Sensors are chosen in a window of their own with search and filters by type and area, also for reminders and in routines. The settings only show what is chosen.

## [1.0.8] - 2026-12-27

### Added

- Design the Live Activity yourself: the preview shows it as on iPhone or Android. Tap a place and choose what it shows: end time, percent or both, countdown or programme and end time, plus bar and background.
- Whole areas can be arranged, with a finger, the mouse or the arrow keys. The order in Home Assistant stays as it is.
- "Unloaded after" is detected even if nobody taps "Unloaded": crease protection ends early, the appliance is switched off or woken, a chosen sensor reports someone, the tumble dryer in the same area or the next programme starts. Such values carry "~" or "max.". Older runs are filled in where possible.

### Changed

- Log on the phone: "Unloaded after" now also appears in portrait, with the reason.
- The Live Activity display "Remaining time only" is now "No bar". On the iPhone the countdown still comes with a bar, as before.

### Fixed

- After turning the iPhone and back, the number tiles in the log were far too high.

## [1.0.7] - 2026-12-27

### Changed

- Log per appliance: at most 5000 entries, after that the oldest ones go. That is enough for 13 runs a day for a year.
- An appliance that is switched off at the wall now only shows up as information in the log of Home Assistant, no longer as an error.

### Fixed

- If "Finished" was still on the phone after a restart of Home Assistant, no Live Activity appeared for the next run.
- Whoever switched the reminders off still got one more. One requested with "Later" still arrives.
- "Nobody there" forgot after a restart who had been there shortly before.
- If an appliance reported only one of its counters as 0, the energy dashboard then counted the whole reading as new consumption.
- In Switzerland the panel shows numbers in German with a point, as the messages already did: 0.4 kWh.
- If an appliance was reloaded while it was reading data, "Unexpected error" appeared in the log of Home Assistant.
- The text for the display name also mentions the dashboard card. The manual correctly says that only administrators may update the software.

### Security

- A new address from the home network only counts if the appliance no longer answers at the old one. Another computer can no longer replace it while it is switched on.

## 1.0.6 - 2026-12-27

### Fixed

- If an appliance reported something else shortly after the end of a program, such as "Refill rinse aid!", the finished message came later and without the consumption, and the run was listed twice in the log and the statistics. Entries that are already doubled stay.
- With a delayed start, a single failed answer of the appliance was enough for "Started" to arrive hours too early.
- If reading the program failed three times in a row, the program state and the selected program stayed empty until a reload. They now come back on their own.
- "Appliance" window: a slider jumped back while being dragged as soon as anything in the house changed, and the value was not sent.
- Log: on a computer the search field jumped away while typing.
- Statistics: at certain window sizes the chart flickered endlessly on a computer.

### Security

- Crafted answers from the home network could freeze Home Assistant for many seconds. The character set, the length and the number of messages are now limited.

## [1.0.5] - 2026-12-26

### Changed

- Live Activity on the iPhone: shows the expected end, such as "~16:12", at the top right instead of the percentage. The bar still shows the progress. Needs the Companion App 2026.8 or later, older versions keep showing the percentage.

## [1.0.4] - 2026-12-25

### Changed

- Log: the search stays at the top while scrolling, on a computer together with the filters. Whoever searches further down sees the hits directly below it.

### Fixed

- Dropdowns were very flat on the iPhone and hard to tap. They are now 48 pixels high in the log and 44 pixels everywhere else, with an arrow that is easy to see in dark mode too.

## [1.0.3] - 2026-12-25

### Fixed

- Symbol, name, button and X are now at exactly the same place at the top of every window of an appliance. In the settings they were 9 pixels lower, on phones also 2 pixels further to the right.
- No button at the top of a window is highlighted when it opens, in browsers that ignored this until now as well.

## [1.0.2] - 2026-12-25

### Changed

- The panel shows the icon of the integration at the top left, with the name to the right of it.

## [1.0.1] - 2026-12-24

### Changed

- All round buttons have the same size and the same distance everywhere: at the top of the panel, on the tiles, at the top of the windows and in the routines. If a tile is too narrow for name and buttons, the buttons move below the name next to the drum.

### Fixed

- When a window opened on a phone, the X had a coloured frame and looked larger than the button next to it.

## [1.0.0] - 2026-12-24

### Added

- Tapping anywhere on a dashboard card or a tile opens the log with the statistics. On a dashboard it opens right there, for every user.
- The window of the log has a gear at the top that leads to the settings of the appliance in the panel, for administrators.

### Changed

- A running routine stops at once when it is switched off or deleted or the appliance is paused. Until now it ran on to the end, remaining steps included.
- The test of a routine no longer ends the real run of the same routine: both run side by side.
- If a programme ends while Home Assistant is starting, routines and the general message wait until one minute after the start. Only then persons, sensors and phones are ready, and only then the conditions are checked.
- If someone else changed the settings of an appliance while its window was open, saving says so. Saving again overwrites the other change.
- If an appliance or programme does not accept a start delay, "Send to appliance" says so; "Start programme" does the same for the start command. Until now this got lost without a word.
- "Test the flow" says that it also leaves out reminders.
- Less load: absent appliances are not asked for their settings, open panels only receive what is new, and pages without a dashboard card load two files instead of seven.

### Fixed

- If a different V-ZUG appliance answers at the stored address, for example after a new router, its values are no longer taken over and nothing is sent to it. The appliance counts as unreachable until its own address is known. After its network module has been replaced it has to be added again.
- If the clock of the appliance is more than an hour off, "finished" still arrives, and log and duration use the time of Home Assistant.
- "Remind me later" in a message sent by a routine had no effect if the general message does not go to that phone. Now it reminds the phone it was pressed on.
- An appliance switched off during crease protection stayed on "Crease protection" for days. Now it counts as unloaded after 12 hours, like any other.
- The message "finished" of a routine stayed on the phone when the next programme started.
- Switching several routines on or off in quick succession failed with "changed elsewhere".
- A setting changed while the settings were being read jumped back for a while.
- When the address of an appliance changed, "https" and an own port were lost.
- "Send to appliance" could fail with "No programme is selected", although one was.
- After an outage the list of devices kept showing the old software version.
- The start of a preselected programme no longer jumps between two minutes.
- A media player that was only switched on to read its volume stays on no longer if the tone is cancelled.
- If the last two appliances were disabled at the same time, the empty panel stayed in the sidebar.
- Statistics: the first time under "1 day" was cut off on phones at some hours.

### Security

- Unusable, huge or endless answers of a defective or foreign appliance no longer disturb the setup, the storage or the other appliances. An invalid address is reported in the dialog.
- IPv6 addresses in error texts are blacked out in the log.

## [0.13.0] - 2026-12-24

### Added

- Routines continue where they were after a restart of Home Assistant: waiting, reminding, repeating and "after X minutes". What was already done does not happen again. A step that is more than an hour overdue is dropped.
- New entity "Connection" per appliance: tells whether it is reachable and, if not, when it last answered.
- If an appliance is not reachable, the tile, the dashboard card and the window "Appliance" show when it was last seen.

### Changed

- Consumption and last message keep their value while the appliance is switched off, also across a restart. Until now they were "unavailable".

### Fixed

- An appliance that was switched off when Home Assistant started took up to 10 minutes to appear after it was switched on. Now it takes about a minute at most. For this, the appliance must have been reachable once with this version.

## [0.12.4] - 2026-12-24

### Fixed

- Start of Home Assistant: an appliance that is switched off held it up for as long as 20 seconds, now 3 at most. The appliance is tried again right after the start, then at growing intervals of up to 10 minutes.

## [0.12.3] - 2026-12-24

### Changed

- README: new and shorter, with new pictures. The details are now in the [manual](docs/MANUAL.md).

### Fixed

- Content of a message: cancelling the dragging of a block with Escape and only then releasing the mouse opened the options of the block.

## [0.12.2] - 2026-12-24

### Changed

- Tone: the tones are now small MP3 files instead of WAV.
- Tone: the tones also appear in the media browser of Home Assistant, under "V-ZUG Panel".

### Fixed

- Tone: over AirPlay almost every tone started only after 10 seconds or not at all, and was then cut off. The files were too large for the AirPlay library.
- Tone: if a media player refuses the address of a tone, it now gets the tone the same way as from the media browser.
- Tone: a media player that answers only at the end of the tone is no longer stopped after 10 seconds.

## [0.12.1] - 2026-12-24

### Changed

- A small surprise in the panel now also moves if "Reduce motion" is switched on in the operating system.

## [0.12.0] - 2026-12-24

### Added

- Routines: a routine can be duplicated, for the same appliance or for another one. The copy is switched off at first.
- Content of the message: blocks can be moved within the text by dragging, with mouse or finger. Comma and space move along.

### Changed

- Content of the message: if a block is marked, a new one is inserted before it. Tapping it again removes the mark.
- Content of the message: the button "Automatic" is now called "Reset to default". The window says whether the message follows the tab "Messages" or has its own content.
- Settings: the button "Pause this appliance" is now called "Pause messages and routines". It never stopped the programme.
- Tests: if a test does not get through, the panel now says why, for example that an action no longer exists or did not answer in time.
- Routines: the button "Done" of an open step is on the right.

### Fixed

- Tone: if one of several media players refused the tone, it was cut off on the others as well. Now they play it to the end. The log names the media player and the reason, without addresses.

## [0.11.0] - 2026-12-23

### Added

- Routines: the content of every push message and reminder can now be built from blocks, mixed with your own text and with a live preview: finished sentence, name, programme, duration, time of the end, finished for, time left, electricity, water and the time left of other appliances (all or chosen ones). The values are taken at the moment of sending, also when a message repeats. What an appliance does not report is left out.

### Changed

- Routines: a fixed text from earlier versions becomes such a content by itself. If the time left of other appliances was switched on for the appliance, it stays in the message.
- Routines: "Test" of a single message shows example values and, if switched on, the time left of other appliances.

## [0.10.1] - 2026-12-23

### Changed

- Routines: if a routine replaces the standard message of the appliance, the list says so in grey. The eye of the routine shows the skipped message and reminder in grey too.
- Tab "Messages": a hint names every active routine of the appliance, and says whether it replaces the standard message, for which phones, or does not change it. Routines that send no push message never replace it.
- Complete sequence: a skipped standard message now names the routines that replace it.

## [0.10.0] - 2026-12-23

### Added

- Complete sequence: a second eye next to the X in the settings of an appliance, on every tab. It shows all routines and messages of the appliance on one timeline. Each entry names where it comes from. Reminders, quiet time, skipped messages and what ends each of them early are included, and so are changes that are not saved yet.

### Changed

- Routines, eye: the assumed time starts on the full hour, for example 14:00.
- Tiles on tablets: if a tile is narrow, its three buttons move below the name, so that "Washing machine" no longer breaks in the middle of a word.

### Fixed

- Settings, tab "Routines": two stray lines above and below the list are gone.

## [0.9.0] - 2026-12-23

### Added

- Dashboard cards: every appliance has its own card in the card picker of Home Assistant. It shows the same as its tile in the panel, with the name, colour, symbol and display options chosen there. Every user can see it.
- The panel is now visible to every user. Without administrator rights it is read-only: the tiles and the log, no settings, no routines, no "Unloaded".
- Statistics: tap runs, electricity, water or average duration in the log. A window opens with bars for 1 day, 7 days, 30 days, 3 months, 6 months or 1 year, the comparison with the period before and the values of each bar. It follows the filters of the log and is open to every user.
- Routines: the eye next to each routine shows how it runs, as a timeline with clock times. It shows what is checked and when, each repetition, what is skipped because of the time of day and what ends it early. The assumed time can be changed.
- New entities per appliance: the sensor "Dashboard card" and the button "Unloaded".
- A little surprise in the panel. Three quick taps in the right place will find it.

### Changed

- The three buttons on each tile are larger and further apart. On narrow phones they stay a little smaller, so that the name keeps its line. The buttons at the top of the panel are further apart too.
- The list of all routines shows the appliance of each routine with its name, colour and symbol.
- Log: "30 days" and "3 months" now count whole days, as in the statistics.

## [0.8.0] - 2026-12-23

### Added

- Choosing entities: filters below the search field, for example "Motion sensors", "Doors and windows" or "Lights". Only groups that exist are shown. For actions they filter by the type of target.
- Routines: with the condition "State" you can choose "Since the end of the programme". The value must have applied without interruption since then.
- Routines: a hint if a condition "since the end of the programme" would be checked right at the end, without "After X minutes".

## [0.7.0] - 2026-12-23

### Added

- Routines: the condition "After X minutes". The routine waits that long after the end of the programme and only then checks all conditions, for example whether nobody has been there since. If the laundry has been unloaded by then, it does not run. With "starts" and "is almost finished" the minutes count from the start.

### Changed

- The windows of an appliance have the same colour gradient as its tile. The header shows its symbol and which window is open.
- The windows are larger on a computer, 1080 × 840 instead of 920 × 700 pixels.
- Routines: with several conditions it now says "Only if all of these apply" above them.

## [0.6.0] - 2026-12-23

### Added

- Push message: you can choose what the finished message contains and in which order: programme, duration, time of the end, electricity and water. This also applies to routines without their own text. By default it stays with programme, electricity and water. "Send test" shows the message with these details.
- Routines: the group "Repeat". The steps in it run once and then again after each interval, at most as often as chosen and only while its conditions are met. "Unloaded" ends it. Steps can be dragged into the group and out of it.
- Routines: the condition "Nobody there". Motion sensors and doors stayed quiet, either since the end of the programme or for a chosen time.
- Routines: with the condition "State" you can choose how long the value must have applied.

### Changed

- Every duration can be chosen freely from 1 minute to 12 hours: reminders, waiting, repeating, "Almost finished" and the time a Live Activity stays after the end. Until now some started at 5 minutes, and "Finished" stayed for a fixed 10 minutes.
- Reminders and repetitions can run up to 100 times instead of 10.
- Reminders and "Almost finished" come within 10 seconds of the chosen time, before it was up to a minute.
- Routines: while dragging a step, the place where it will go now lights up, instead of the other steps moving aside.

### Fixed

- Live Activity: swiped away on an iPhone, it came back with the next update. It now stays away until the next programme, as on Android. The message "finished" still arrives.
- A CombiSteam MSLQ was taken for a washing machine.

## [0.5.0] - 2026-12-23

### Added

- Live Activity: notify groups can be chosen as recipients. If someone in a group swipes the activity away, the whole group gets no more updates for this run, because Home Assistant does not say who belongs to a group.
- Reminder: the number of repetitions can be chosen, from 1 to 10. As before, it is three by default.
- Routines: the chosen tone can be listened to on the computer or phone you are using. It plays there at that device's own volume.
- Routines: next to the slider, the volume can be entered as a number.

### Changed

- Routines: a reminder with its own hours is no longer skipped outside of them. It waits until they begin.

### Fixed

- Log: runs that ended while the appliance was out of reach appeared twice, once as aborted and hours too long.
- Log: a run appeared twice if the message of the appliance came late or after "Unloaded". In the second case the finished message was also sent again.
- Log: the duration was wrong if the start had not been observed. It now stays empty.
- Log: short runs right after another one were missing if Home Assistant was not running at the time.
- One message of the appliance with an impossible date made the appliance unavailable.
- The finished message said "still running" about appliances that were out of reach and past their end.
- Starting the test of the Live Activity twice could remove it at once.

## [0.4.0] - 2026-12-23

### Added

- Log per appliance: new button on each tile. It lists every programme with end, duration, energy, water and how long it took until it was unloaded, with totals, search, filters and sorting. Entries are deleted automatically after one year.
- The finished message can show how long other appliances are still running. Choose all appliances or each one separately. This also applies to messages from routines.
- 20 symbols to choose from, next to the colour. The symbol appears on the tile, in the push message and in the Live Activity.
- Display name per appliance: pen next to the name in the settings. It applies in the panel, in messages and in the log. The name in Home Assistant stays as it is.
- Test for the Live Activity: it runs through an invented programme for 30 seconds and ends with "Finished".
- Each step of a routine can have its own hours. Outside of them only this step is skipped, for instance no tone at night while the push message still comes.

### Changed

- The icon in the push message and in the Live Activity has the colour of the appliance.
- Tiles have a subtle gradient in the colour of the appliance.
- Settings of an appliance: the tabs stay at the top while scrolling, their marker glides and can be dragged with the finger. The preview is only in the tab "Display", at the bottom, so all tabs have the full width.
- In long lists to choose from, what is chosen moves to the top and stays visible while searching and scrolling.
- On very wide screens the panel is at most 1680 pixels wide and centered.

### Fixed

- The condition "Time window" of a routine showed a text in place of the two time fields, so the times could not be changed.

## [0.3.0] - 2026-12-23

### Added

- V-ZUG Panel now talks to the appliances itself. No other V-ZUG integration is needed any more.
- Add appliances in Home Assistant: search in the home network, address by hand, sign-in with user name and password, later sign in again or change the address.
- Everything as entities of Home Assistant: all settings of the appliance, programme, consumption, errors, connection and updates of its software. Other automations and integrations can use them.
- Window "Appliance" on each tile that shows and operates all these entities. Resetting counters, sending and stopping a programme and installing software ask first.
- Tiles are framed by the areas of Home Assistant, in their order. Within an area they can be arranged by dragging or with the arrow keys.
- Reminders can stop as soon as someone was there: choose door contacts or motion sensors, in "Messages" and in the step "Remind" of a routine.
- Button at the top of the panel to add an appliance.

### Changed

- The routines of an appliance are now directly in its settings, in place of the former tab "Finished", which only contained explanations.
- If a routine sends the finished message or the reminder to a phone, the routine alone decides for this phone. The message then only comes if its conditions are met.
- Settings, routines, name and area are taken over from 0.2 as long as the other V-ZUG integration is still set up when the appliance is added.
- New icon and logo: the V-ZUG shield in the turquoise gradient of the panel, on a transparent background for light and dark. The README shows it at the top.

### Fixed

- Confirmations such as "Discard changes?" filled the whole height of the screen. They are now only as high as their content.
- After a tone the previous volume now returns reliably, also if the media player was switched off before, if two tones follow each other, or if a group could not be restored.
- A muted media player now plays the tone and is muted again afterwards.

## [0.2.0] - 2026-12-23

### Added

- Tiles with remaining time, progress as a ring and a turning drum; button "Unloaded" once the appliance is finished.
- Settings per appliance with a preview: display, messages, Live Activity, pause.
- Push message with reminder, quiet time and buttons; independent of it an optional Live Activity.
- Routines as a flow: When, Only if, Then. Steps: push message, tone on media players, action, wait, remind.
- Link to connect an appliance as long as none is set up.

## [0.1.0] - 2026-12-23

### Added

- Foundation: setup dialog, own sidebar panel in English and German, list of the appliances of the V-ZUG integration.

[1.0.12]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.12
[1.0.11]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.11
[1.0.10]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.10
[1.0.9]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.9
[1.0.8]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.8
[1.0.7]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.7
[1.0.5]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.5
[1.0.4]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.4
[1.0.3]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.3
[1.0.2]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.2
[1.0.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.1
[1.0.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.0
[0.13.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.13.0
[0.12.3]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.3
[0.12.2]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.2
[0.12.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.1
[0.12.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.0
[0.11.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.11.0
[0.10.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.10.1
[0.10.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.10.0
[0.9.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.9.0
[0.8.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.8.0
[0.7.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.7.0
[0.6.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.6.0
[0.4.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.4.0
[0.3.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.3.0
[0.2.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.2.0
