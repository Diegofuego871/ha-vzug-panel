// Schreibt panel/icons.js aus Material Design Icons (@mdi/js, Apache 2.0): node docs/brand/make_icons.mjs <Pfad zu @mdi/js/commonjs/mdi.js>
import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";
const mdi = createRequire(import.meta.url)(process.argv[2]);
const names = { cog: "Cog", flow: "Sitemap", sync: "Sync", clock: "ClockOutline", leaf: "Leaf", bell: "Bell", hanger: "Hanger", power: "Power", phone: "Cellphone", repeat: "Repeat", moon: "WeatherNight", cell: "CellphoneText", palette: "Palette", check: "Check", close: "Close", pause: "Pause", drag: "DragVertical", play: "Play", stop: "Stop", pen: "Pencil", trash: "TrashCanOutline", speaker: "Speaker", bulb: "LightbulbOutline", timer: "TimerOutline", wash: "WashingMachine", dry: "TumbleDryer", dish: "Dishwasher", other: "Stove", home: "Home", door: "Door", motion: "MotionSensor", plus: "Plus", minus: "Minus", state: "StateMachine", alert: "AlertCircleOutline", back: "ArrowLeft", search: "Magnify", menu: "Menu", tune: "Tune", order: "CursorMove", history: "History", eye: "Eye", bolt: "LightningBolt",
  // Zur Wahl je Gerät, unter ihrem Namen in Material Design Icons (SYMBOLS in settings.py)
  "washing-machine": "WashingMachine", "dishwasher": "Dishwasher", "stove": "Stove", "microwave": "Microwave", "toaster-oven": "ToasterOven", "pot-steam": "PotSteam", "fridge": "Fridge", "coffee-maker": "CoffeeMaker", "fan": "Fan", "tshirt-crew": "TshirtCrew", "basket": "Basket", "iron": "Iron", "shoe-sneaker": "ShoeSneaker", "water": "Water", "spray-bottle": "SprayBottle", "silverware-fork-knife": "SilverwareForkKnife", "glass-wine": "GlassWine", "snowflake": "Snowflake",
  // Symbole der Entitäten, unter ihrem Namen in Home Assistant (ICONS in entity.py)
  "lock-outline": "LockOutline", "leaf-circle-outline": "LeafCircleOutline", "volume-high": "VolumeHigh", "brightness-6": "Brightness6", "lightbulb-outline": "LightbulbOutline", "image-outline": "ImageOutline",
  "eye-outline": "EyeOutline", "tumble-dryer": "TumbleDryer", "clock-outline": "ClockOutline", "water-outline": "WaterOutline", translate: "Translate", "air-filter": "AirFilter" };
const lines = Object.entries(names).map(([key, name]) => {
  if (!mdi[`mdi${name}`]) throw new Error(name);
  return `  ${/^\w+$/.test(key) ? key : `"${key}"`}: "${mdi[`mdi${name}`]}",`;
});
writeFileSync(new URL("../../custom_components/vzug_panel/panel/icons.js", import.meta.url), `// Erzeugt mit docs/brand/make_icons.mjs aus Material Design Icons (pictogrammers.com, Apache 2.0). Nicht von Hand ändern.\nexport const ICONS = {\n${lines.join("\n")}\n};\n`);
