# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [SemVer](https://semver.org/). [Deutsch](CHANGELOG.de.md)

## [0.3.0] - 2026-12-23

### Added

- V-ZUG Panel now talks to the appliances itself. The integration siku2/hass-vzug is no longer needed.
- Add appliances in Home Assistant: search in the home network, address by hand, sign-in with user name and password, later sign in again or change the address.
- Everything as entities of Home Assistant: all settings of the appliance, programme, consumption, errors, connection and updates of its software. Other automations and integrations can use them.
- Window "Appliance" on each tile that shows and operates all these entities. Resetting counters, sending and stopping a programme and installing software ask first.
- Tiles are framed by the areas of Home Assistant, in their order. Within an area they can be arranged by dragging or with the arrow keys.
- Reminders can stop as soon as someone was there: choose door contacts or motion sensors, in "Messages" and in the step "Remind" of a routine.
- Button at the top of the panel to add an appliance.

### Changed

- The routines of an appliance are now directly in its settings, in place of the former tab "Finished", which only contained explanations.
- If a routine sends the finished message or the reminder to a phone, the routine alone decides for this phone. The message then only comes if its conditions are met.
- Settings, routines, name and area are taken over from 0.2 as long as siku2/hass-vzug is still set up when the appliance is added.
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

- Foundation: setup dialog, own sidebar panel in English and German, list of the appliances of the V-ZUG integration (siku2/hass-vzug).

[0.3.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.3.0
[0.2.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.2.0
[0.1.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.1.0
