[Deutsch](README.de.md)

<div align="center">

<img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/icon@2x.png" alt="V-ZUG Panel" width="112" height="112">

</div>

# V-ZUG Panel

A sidebar panel for V-ZUG appliances in Home Assistant. It builds on the integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), which talks to the appliances.

> **Early development.** This version has only been checked in a simulator and with simulated appliances, not yet on real ones.

![Tiles of a washing machine, a dryer and a dishwasher](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/panel.png)

## Features

- **Tiles:** programme, remaining time, progress as a ring and a drum that turns while the appliance is running
- **Settings:** per appliance through the gear icon, with a preview
- **Push message:** when the appliance is finished, with reminder, quiet time and the buttons "Unloaded" and "Remind me later"
- **Live Activity:** remaining time on the lock screen of iPhone and Android, independent of the push message, off by default
- **Routines:** when an appliance is finished, is almost finished, starts or crease protection ends: push message, tone on media players, action, wait, remind

![Routine as a flow from top to bottom](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine.png)

## Requirements

- Home Assistant 2026.12.1 or newer
- The integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), set up with at least one appliance

## Installation

1. In HACS, add `https://github.com/Diegofuego871/ha-vzug-panel` as a custom repository of type "Integration".
2. Install "V-ZUG Panel" and restart Home Assistant.
3. Under Settings > Devices & services, add "V-ZUG Panel".

## Connecting appliances

V-ZUG Panel does not connect appliances itself. The integration "V-ZUG" (siku2/hass-vzug) does; whatever is set up there appears in the panel on its own.

1. Bring the appliance onto your home network: switch on V-ZUG-Home in its user settings.
2. Install siku2/hass-vzug through HACS and restart Home Assistant.
3. Under Settings > Devices & services, confirm the discovered appliance. If none appears: add "V-ZUG" and choose the automatic search or enter the IP address manually.
4. If the appliance is protected by a password, the integration "V-ZUG" asks for it.

A new appliance without Wi-Fi can also be added over Bluetooth. This needs a Bluetooth adapter on the Home Assistant machine and a 2.4 GHz Wi-Fi.

## Limits

- **Delay:** The appliances are polled. "Finished" arrives about 30 to 60 seconds late, a run started by hand is noticed up to 5 minutes later.
- **Language of the appliance:** Its message that a programme is finished is only recognised in German. In other languages a run counts as finished once the appliance has been in standby for two minutes.
- **Restart:** A running routine is not continued after a restart of Home Assistant.
- **Live Activity swiped away:** Home Assistant does not report this for the iPhone yet. It may therefore reappear with the next update.

## Security

- The panel and all its commands are for administrators only.
- User name and password of an appliance stay in the V-ZUG integration. V-ZUG Panel does not read them.
- Only the source code of the panel is reachable without login, because browsers load modules without a token. It contains no user data.
- The media player fetches tones through a signed address that expires shortly after the tone ends.
- A button in a push message only works if it comes from the phone of a recipient.
- The V-ZUG integration addresses discovered appliances over unencrypted HTTP. Do not expose them to the internet and set a password on the appliance if it offers one.

## Not affiliated

This is a private project, not affiliated with or endorsed by V-ZUG AG. The name only describes which appliances it is for. V-ZUG and the V-ZUG logo are trademarks of V-ZUG AG.

## License

[MIT](LICENSE). Icons: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). The tones are self-made.
