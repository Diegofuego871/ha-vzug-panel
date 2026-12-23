// Grundgerüst: Geräteliste, Leerzustände, Fehler mit "Erneut versuchen", Sprache, Design, Menüknopf; Desktop und Handy.
import { check, done, launch, open, outDir } from "../lib.mjs";

const browser = await launch();
for (const mobile of [false, true]) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  check(`${where}: zwei Geräte`, (await p.frame.locator(".vz-card").count()) === 2);
  check(`${where}: Name nie als HTML`, (await p.frame.locator(".vz-card h2").nth(1).textContent()) === "Waschmaschine <b>EG</b>");
  check(`${where}: Modell und Bereich`, (await p.frame.locator(".vz-card p").first().textContent()) === "AdoraDry V6000 · Waschküche");
  const wide = await p.frame.locator(".vz-content").evaluate((el) => el.scrollWidth - el.clientWidth);
  check(`${where}: nichts ragt hinaus`, wide <= 0, String(wide));
  const bg = await p.frame.locator(".vz-card").first().evaluate((el) => getComputedStyle(el).backgroundColor);
  check(`${where}: Farben von Home Assistant`, bg === (mobile ? "rgb(28, 28, 28)" : "rgb(255, 255, 255)"), bg);
  check(`${where}: Menüknopf nur schmal`, (await p.frame.locator(".vz-menu").isVisible()) === mobile);
  if (mobile) {
    await p.frame.locator(".vz-menu").tap();
    check("Handy: Menüknopf öffnet die Seitenleiste", (await p.page.evaluate("window.__menu")) === 1);
  }
  await p.page.screenshot({ path: `${outDir}base-${mobile ? "mobile" : "desktop"}.png` });
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}

for (const [data, lang, title] of [
  ["nosource", "de", "Integration V-ZUG nicht eingerichtet"],
  ["nosource", "de-CH", "Integration V-ZUG nicht eingerichtet"],
  ["nodevices", "en", "No appliances found"],
  ["nodevices", "fr", "No appliances found"],
]) {
  const p = await open(browser, { data, lang });
  check(`${data} (${lang})`, (await p.frame.locator(".vz-empty h2").textContent()) === title);
  await p.ctx.close();
}

const p = await open(browser, { data: "error" });
check("Fehler wird genannt", (await p.frame.locator(".vz-empty p").textContent()) === "Fehler im Test");
await p.page.evaluate('window.__case = "devices"');
await p.frame.locator(".vz-btn").click();
await p.frame.locator(".vz-card").first().waitFor();
check("Erneut versuchen lädt die Geräte", (await p.frame.locator(".vz-card").count()) === 2);
await p.page.evaluate('window.__case = "nodevices"');
await p.page.evaluate('window.__panel.hass = window.__hass("en")');
check("Sprachwechsel ohne neues Laden", (await p.frame.locator(".vz-card").count()) === 2 && (await p.frame.locator(".vz-card p").nth(2).textContent()) === "Firmware 1052633-R20");
await browser.close();
done();
