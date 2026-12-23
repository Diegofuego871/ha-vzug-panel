# V-ZUG Panel

[Deutsch](README.de.md)

A sidebar panel for V-ZUG appliances in Home Assistant. It builds on the integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), which talks to the appliances.

> **Early development.** Version 0.1.0 only shows the list of appliances. There is no release yet.

## Planned

- Appliances as tiles, with program, remaining time and an animation while they run
- Everything configurable in the panel
- Routines when an appliance is finished: tone on a media player, push message, any action
- Optional Live Activity on iPhone and Android

## Requirements

- Home Assistant 2026.12.1 or newer
- The integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), set up with at least one appliance

## Installation

1. In HACS, add `https://github.com/Diegofuego871/ha-vzug-panel` as a custom repository of type "Integration".
2. Install "V-ZUG Panel" and restart Home Assistant.
3. Under Settings > Devices & services, add "V-ZUG Panel".

## Security

- The panel and all its commands are for administrators only.
- User name and password of an appliance stay in the V-ZUG integration. V-ZUG Panel does not read them.
- Only the source code of the panel is reachable without login, because browsers load modules without a token. It contains no user data.
- The V-ZUG integration addresses discovered appliances over unencrypted HTTP. Do not expose them to the internet and set a password on the appliance if it offers one.

## Not affiliated

This is a private project, not affiliated with or endorsed by V-ZUG AG. The name only describes which appliances it is for.

## License

[MIT](LICENSE)
