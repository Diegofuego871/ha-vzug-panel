// Schreibt panel/icons.js aus Material Design Icons (@mdi/js, Apache 2.0): node docs/brand/make_icons.mjs <Pfad zu @mdi/js/commonjs/mdi.js>
import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";
const mdi = createRequire(import.meta.url)(process.argv[2]);
const names = { cog: "Cog", flow: "Sitemap", sync: "Sync", clock: "ClockOutline", leaf: "Leaf", bell: "Bell", hanger: "Hanger", power: "Power", phone: "Cellphone", repeat: "Repeat", moon: "WeatherNight", cell: "CellphoneText", palette: "Palette", check: "Check", close: "Close", pause: "Pause", drag: "DragVertical", play: "Play", stop: "Stop", pen: "Pencil", trash: "TrashCanOutline", speaker: "Speaker", bulb: "LightbulbOutline", timer: "TimerOutline", wash: "WashingMachine", dry: "TumbleDryer", dish: "Dishwasher", other: "Stove", home: "Home", door: "Door", motion: "MotionSensor", plus: "Plus", minus: "Minus", state: "StateMachine", alert: "AlertCircleOutline", back: "ArrowLeft", search: "Magnify", menu: "Menu", tune: "Tune", order: "CursorMove", history: "History", eye: "Eye", copy: "ContentCopy", bolt: "LightningBolt",
  // Zur Wahl je Gerät, unter ihrem Namen in Material Design Icons (SYMBOLS in settings.py)
  "washing-machine": "WashingMachine", "dishwasher": "Dishwasher", "stove": "Stove", "microwave": "Microwave", "toaster-oven": "ToasterOven", "pot-steam": "PotSteam", "fridge": "Fridge", "coffee-maker": "CoffeeMaker", "fan": "Fan", "tshirt-crew": "TshirtCrew", "basket": "Basket", "iron": "Iron", "shoe-sneaker": "ShoeSneaker", "water": "Water", "spray-bottle": "SprayBottle", "silverware-fork-knife": "SilverwareForkKnife", "glass-wine": "GlassWine", "snowflake": "Snowflake",
  // Symbole der Entitäten, unter ihrem Namen in Home Assistant (ICONS in entity.py)
  "lock-outline": "LockOutline", "leaf-circle-outline": "LeafCircleOutline", "volume-high": "VolumeHigh", "brightness-6": "Brightness6", "lightbulb-outline": "LightbulbOutline", "image-outline": "ImageOutline",
  "eye-outline": "EyeOutline", "tumble-dryer": "TumbleDryer", "clock-outline": "ClockOutline", "water-outline": "WaterOutline", translate: "Translate", "air-filter": "AirFilter" };
// Eigenes Zeichen: das Auge mit einem zweiten Lid, für den Ablauf aller Routinen und Meldungen zusammen
const eyes = "M12,5.6A3,3 0 0,0 9,8.6A3,3 0 0,0 12,11.6A3,3 0 0,0 15,8.6A3,3 0 0,0 12,5.6M12,13.6A5,5 0 0,1 7,8.6A5,5 0 0,1 12,3.6A5,5 0 0,1 17,8.6A5,5 0 0,1 12,13.6M12,1.1C7,1.1 2.73,4.21 1,8.6C2.73,12.99 7,16.1 12,16.1C17,16.1 21.27,12.99 23,8.6C21.27,4.21 17,1.1 12,1.1Z"
  + "M3.47,13.9C5.6,17.6 8.6,19.2 12,19.2C15.4,19.2 18.4,17.6 20.53,13.9A1,1 0 0,1 22.27,14.9C19.8,19.2 16,21.2 12,21.2C8,21.2 4.2,19.2 1.73,14.9A1,1 0 0,1 3.47,13.9Z";
const lines = Object.entries(names).map(([key, name]) => {
  if (!mdi[`mdi${name}`]) throw new Error(name);
  return `  ${/^\w+$/.test(key) ? key : `"${key}"`}: "${mdi[`mdi${name}`]}",`;
});
lines.push(`  eyes: "${eyes}",`);
writeFileSync(new URL("../../custom_components/vzug_panel/panel/icons.js", import.meta.url), `// Erzeugt mit docs/brand/make_icons.mjs aus Material Design Icons (pictogrammers.com, Apache 2.0). Nicht von Hand ändern.\nexport const ICONS = {\n${lines.join("\n")}\n};\n`);
