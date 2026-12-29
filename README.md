<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/logo@2x.png" alt="V-ZUG Panel" width="150"></p>

<h1 align="center">Your washing machine has something to say.</h1>

<p align="center">For an hour now, actually. It beeps in the basement, nobody hears it, and by tomorrow the laundry smells like wet dog. <b>V-ZUG Panel brings your V-ZUG appliances into Home Assistant</b>: live in the panel, on your lock screen and, if you ignore that too, out loud in the kitchen. No cloud, no YAML.</p>

<p align="center"><a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Diegofuego871&repository=ha-vzug-panel&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Marketplace."></a></p>

<p align="center"><a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.md"><img src="https://img.shields.io/badge/%F0%9F%93%96%20Manual-2E8B57?style=for-the-badge" alt="Manual" height="36"></a></p>

<p align="center">
<a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/Marketplace-Default-41BDF5.svg" alt="Marketplace Default"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/releases"><img src="https://img.shields.io/github/v/release/Diegofuego871/ha-vzug-panel?label=release" alt="Latest release"></a>
<img src="https://img.shields.io/badge/Home%20Assistant-2026.12.1%2B-41BDF5.svg" alt="Home Assistant 2026.12.1+">
<a href="https://analytics.home-assistant.io/custom_integrations.json"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FDiegofuego871%2Fha-vzug-panel%2Fmain%2Fbadges%2Finstalls.json" alt="Active installs (Home Assistant analytics)"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Diegofuego871/ha-vzug-panel?label=licence" alt="Licence: MIT"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Diegofuego871/ha-vzug-panel/tests.yml?branch=main&label=tests" alt="Tests"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/Diegofuego871/ha-vzug-panel/validate.yml?branch=main&label=Marketplace%20%2F%20hassfest" alt="Marketplace / hassfest"></a>
</p>

<p align="center"><a href="https://www.buymeacoffee.com/Diego871" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" width="217" height="60"></a></p>

<p align="center"><b>English</b> · <a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/README.de.md">Deutsch</a></p>

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/hero-en.gif" alt="The washing machine finishes in the panel, the message slides onto the lock screen, a tap on Unloaded clears the tile" width="100%"></p>
<p align="center"><sub>The drum turns, the countdown runs, the phone speaks up. One tap on "Unloaded" and there is peace. All data invented, the phone is drawn.</sub></p>

## What you get

- **👀 See what is spinning.** Programme, time left and a drum that really turns. In the sidebar and as a card on any dashboard.
- **🔔 A message instead of a beep.** With "Unloaded" and "Remind me later" right in the notification. Quiet hours included.
- **📱 Countdown on the lock screen.** As a Live Activity on iPhone and Android.
- **🕵️ Nags until somebody goes.** The door contact or motion sensor in the laundry room is proof enough. Excuses are not.
- **⏰ Routines without YAML.** Tap them together, drag them into order, test them with one button.
- **📊 A year of laundry in numbers.** Every programme with duration, electricity and water. You may not want to know.
- **🎛️ Everything the appliance offers.** Child lock, brightness, drying level, updates: all as entities.
- **🏠 Stays at home.** Talks directly to the appliances in your network. No cloud, no account, no second integration.

## The laundry alarm

First a message. After 15 minutes a bell in the kitchen. Then again, up to three times, until somebody shows up in the laundry room. And after 8 PM without the bell, you are not a monster.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine-en.png" alt="Routine as a flow: push message, wait 15 minutes, then repeat with a tone and a message while nobody was in the laundry room" width="82%" loading="lazy"></p>

## Say it your way

"Programme finished" is so last century. Write what you like and drop in blocks: electricity, water, duration or the time left of the dryer. The preview shows what will arrive.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/message-en.png" alt="Editor for the content of a message with own text, coloured blocks and a preview" width="82%" loading="lazy"></p>

## Fits in your pocket

What is running, what happens when, and what it all costs in electricity. Everyone at home may look, but in the panel only administrators may change things.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/phones-en.png" alt="Three phones: tiles of the appliances, the sequence of a routine with times and the electricity of a year" width="100%" loading="lazy"></p>

## Up and running in three steps

1. **Install from the Marketplace.** V-ZUG Panel is in the default Marketplace (HACS): search for "V-ZUG Panel" or use the button below, download it and restart Home Assistant. Fallback, if the search does not find it: HACS → three dots → "Custom repositories" → `https://github.com/Diegofuego871/ha-vzug-panel`, type "Integration".
2. **Add an appliance** with the second button. It has to be in your home network with V-ZUG-Home switched on. Most are found by themselves.
3. **Open "V-ZUG" in the sidebar.** Put in the laundry. That part is still up to you.

<p align="center"><a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Diegofuego871&repository=ha-vzug-panel&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open the repository in HACS"></a> <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=vzug_panel"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add the integration"></a></p>

## Does it work with mine?

| Appliance | Tested |
|---|---|
| Washing machine: AdoraWash | ✅ on a real appliance |
| Dryer: AdoraDry | ✅ on a real appliance |
| Older Adora: SLQ, TSLQ | 🧪 with a recording |
| Dishwasher: AdoraDish | 🧪 with a recording |
| Oven and steamer: Combair, CombairSteamer, CombiSteamer | 🧪 with a recording |
| Hob, refrigerator, wine cabinet | 🤞 not yet, status and settings only |

"With a recording" means: with stored answers of a real appliance. All models and what each type can do are in the [manual](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.md#supported-appliances). Yours works, or does not? [Tell me](https://github.com/Diegofuego871/ha-vzug-panel/issues).

## Honest limits

- **Not everything has met a real appliance yet.** Reading a real washing machine and a real dryer works. Much of the rest has so far only been tested with simulated appliances.
- **Not to the second.** The appliances are polled, "finished" arrives about 30 to 60 seconds later.
- **It does not fold.** We are as disappointed as you are.

## Learn more

- **[📖 Manual](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.md):** every function, all entities, limits and security.
- **[Changelog](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/CHANGELOG.md):** what changed in which version.
- **Issues and ideas:** [GitHub Issues](https://github.com/Diegofuego871/ha-vzug-panel/issues).
- **Deutsch:** [README auf Deutsch](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/README.de.md).
- **License:** [MIT](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/LICENSE). Icons: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). The tones are self-made.

<p align="center"><sub>A private project, not affiliated with or endorsed by V-ZUG AG. V-ZUG and the V-ZUG logo are trademarks of V-ZUG AG.</sub></p>
