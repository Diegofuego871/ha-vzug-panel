// Bereiche als Rahmen, Ordnen innerhalb eines Bereichs: Maus, Finger, Pfeiltasten, Fehler, Abbruch.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const frames = p.frame.locator(".vz-frame");
  const names = (n = 0) => frames.nth(n).locator("h3").allTextContents().then((all) => all.map((x) => x.slice(0, 4)).join());
  check(`${where}: je Bereich ein Rahmen`, (await frames.locator("h2").allTextContents()).join() === "Waschküche,Küche" && (await names()) === "Wasc,Tumb");
  check(`${where}: Griffe erst beim Ordnen`, !(await p.frame.locator(".vz-move:visible").count()));
  await p.page.evaluate(() => { window.__server.devices.push({ ...window.__server.devices[2], id: "d4", name: "Backofen", kind: "other", area: "Waschküche", area_id: "waschkueche" }); window.__server.devices.splice(2, 0, window.__server.devices.pop()); window.__publish(); });
  await p.frame.locator(".vz-order").click();
  check(`${where}: Modus Ordnen`, (await p.frame.locator(".vz-ready").isVisible()) && !(await p.frame.locator(".vz-add").isVisible()) && (await p.frame.locator(".vz-move:visible").count()) === 6 && !(await p.frame.locator('[title="Einstellungen"]:visible').count()));
  check(`${where}: Griffe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));

  const cdp = mobile && (await p.ctx.newCDPSession(p.page));
  const point = async (type, x, y) => {
    if (!mobile) return type === "Move" ? p.page.mouse.move(x, y) : p.page.mouse[type === "Start" ? "down" : "up"]();
    return cdp.send("Input.dispatchTouchEvent", { type: `touch${type}`, touchPoints: type === "End" ? [] : [{ x, y }] });
  };
  const at = async (locator) => { const b = await locator.boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2, ...{ box: b } }; };
  const grip = (n) => frames.first().locator(".vz-tile").nth(n).locator(".vz-move");
  const drag = async (from, to, { shot, cancel } = {}) => {
    const a = await at(grip(from));
    const [own, goal] = [await at(frames.first().locator(".vz-tile").nth(from)), await at(typeof to === "number" ? frames.first().locator(".vz-tile").nth(to) : to)];
    const over = typeof to !== "number" ? 0 : to > from ? 12 : -12;
    const [dx, dy] = [goal.x - own.x + (Math.abs(goal.x - own.x) > 5 ? over : 0), goal.y - own.y + (Math.abs(goal.x - own.x) > 5 ? 0 : over)];
    if (!mobile) await p.page.mouse.move(a.x, a.y);
    await point("Start", a.x, a.y);
    for (let i = 1; i <= 12; i += 1) await point("Move", a.x + (dx * i) / 12, a.y + (dy * i) / 12);
    await p.page.waitForTimeout(120);
    if (shot) await p.page.screenshot({ path: `${outDir}order-${mobile ? "mobile" : "desktop"}.png` });
    if (cancel) await p.page.keyboard.press("Escape");
    await point("End", a.x + dx, a.y + dy);
    await p.page.waitForTimeout(350);
  };
  await p.frame.locator(".vz-tile").first().evaluate((el) => { el.dataset.same = "1"; });
  await drag(0, 1, { shot: true });
  check(`${where}: gezogen und gespeichert`, (await names()) === "Tumb,Wasc,Back" && (await calls(p.page, "save_order")).at(-1)?.device_ids.join() === "d2,d1,d4", `${await names()} ${JSON.stringify(await calls(p.page, "save_order"))}`);
  check(`${where}: sauber abgelegt`, (await p.frame.locator(".vz-lift, .vz-sorting").count()) === 0 && (await frames.first().locator(".vz-tile").nth(1).evaluate((el) => !el.style.transform && el.dataset.same === "1")));
  const count = (await calls(p.page, "save_order")).length;
  await drag(0, 1, { cancel: true });
  check(`${where}: Escape bricht ab`, (await names()) === "Tumb,Wasc,Back" && (await calls(p.page, "save_order")).length === count, await names());
  await drag(0, frames.nth(1).locator(".vz-tile").first());
  check(`${where}: nie in einen anderen Bereich`, (await names(1)) === "Gesc" && (await frames.first().locator(".vz-tile").count()) === 3, `${await names()} / ${await names(1)}`);

  await p.page.evaluate(() => { window.__server.devices.sort((a, b) => a.id.localeCompare(b.id)); window.__server.devices.splice(2, 0, window.__server.devices.pop()); window.__publish(); });
  const tap = await at(frames.first().locator(".vz-tile").first().locator(".vz-ring"));
  await (mobile ? p.page.touchscreen.tap(tap.x, tap.y) : p.page.mouse.click(tap.x, tap.y));
  await p.page.waitForTimeout(150);
  check(`${where}: beim Ordnen öffnet ein Tipp nichts`, (await p.frame.locator(".vz-dlg").count()) === 0);
  await grip(0).focus();
  await p.page.keyboard.press("ArrowRight");
  await p.page.keyboard.press("ArrowDown");
  await p.page.waitForTimeout(120);
  check(`${where}: Pfeiltasten, Fokus bleibt am Griff`, (await names()) === "Tumb,Back,Wasc" && (await grip(2).evaluate((el) => el === el.getRootNode().activeElement)), await names());
  await p.page.evaluate(() => { window.__server.fail.save_order = "unknown_device"; });
  await p.page.keyboard.press("ArrowUp");
  await p.frame.locator(".vz-toast").getByText("Dieses Gerät gibt es nicht mehr.").waitFor();
  check(`${where}: Fehler stellt die Reihenfolge zurück`, (await names()) === "Tumb,Back,Wasc", await names());
  await p.page.evaluate(() => { window.__server.fail = {}; });

  // Ganze Bereiche, wie im OpenPlantbook Panel: mit der Tastatur und gezogen
  const rooms = async () => (await frames.locator("h2").allTextContents()).join();
  const room = (n) => frames.nth(n).locator('[data-key="movearea"]');
  await room(1).focus();
  await p.page.keyboard.press("ArrowUp");
  await p.page.waitForTimeout(400);
  check(`${where}: Bereich mit der Pfeiltaste, Fokus bleibt`, (await rooms()) === "Küche,Waschküche" && (await calls(p.page, "save_areas")).at(-1)?.area_ids.join() === "kueche,waschkueche" && (await room(0).evaluate((el) => el === el.getRootNode().activeElement)), await rooms());
  await room(1).scrollIntoViewIfNeeded();
  const spot = await at(room(1));
  if (!mobile) await p.page.mouse.move(spot.x, spot.y);
  await point("Start", spot.x, spot.y);
  await point("Move", spot.x, spot.y - 6);
  await point("Move", spot.x, spot.y - 10);
  await p.page.waitForTimeout(60);
  const held = await p.frame.locator(".vz-frame.vz-lift").boundingBox();
  check(`${where}: beim Ziehen bleiben nur die Namen, unter dem Finger`, (await p.frame.locator(".vz-tile:visible").count()) === 0 && held.height < 80 && Math.abs(held.y + held.height / 2 - spot.y + 10) < 40, JSON.stringify([held, spot]));
  // Ein Stand des Servers dazwischen reisst den Bereich nicht aus der Hand
  await p.page.evaluate(() => window.__publish());
  await p.page.screenshot({ path: `${outDir}areas-${mobile ? "mobile" : "desktop"}.png` });
  for (let y = spot.y - 10; y > 90; y -= 30) await point("Move", spot.x, y);
  await p.page.waitForTimeout(500);
  await point("Move", spot.x, 80);
  await p.page.waitForTimeout(100);
  await point("End", spot.x, 80);
  await p.page.waitForTimeout(350);
  check(`${where}: Bereich nach oben gezogen, danach ist alles wieder da`, (await rooms()) === "Waschküche,Küche" && (await p.frame.locator(".vz-tile:visible").count()) === 4 && !(await p.frame.locator(".vz-folded, .vz-sorting, .vz-lift").count()), await rooms());
  await p.page.evaluate(() => { window.__server.fail.save_areas = "unknown_area"; });
  await room(0).focus();
  await p.page.keyboard.press("ArrowDown");
  await p.frame.locator(".vz-toast").getByText("Diesen Bereich gibt es nicht mehr.").waitFor();
  check(`${where}: Bereich abgelehnt, die alte Reihenfolge kommt zurück`, (await rooms()) === "Waschküche,Küche", await rooms());
  await p.page.evaluate(() => { window.__server.fail = {}; });
  await p.frame.locator(".vz-ready").click();
  check(`${where}: Modus beendet`, !(await p.frame.locator(".vz-move:visible").count()) && (await p.frame.locator(".vz-order").isVisible()));
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));

  // Neue Namen und Bereiche aus Home Assistant
  await p.page.evaluate(() => { const [a, b, c, d] = window.__server.devices; Object.assign(a, { area: "Keller <b>1</b>" }); Object.assign(b, { area: "Keller <b>1</b>" }); Object.assign(c, { area: "Keller <b>1</b>" }); Object.assign(d, { area: null, area_id: null }); window.__publish(); });
  check(`${where}: Name des Bereichs nie als HTML, Rest ohne Bereich`, (await frames.locator("h2").allTextContents()).join() === "Keller <b>1</b>,Ohne Bereich" && (await frames.nth(1).locator("a").getAttribute("href")) === "/config/devices/device/d3");
  await p.page.evaluate(() => { window.__server.devices = window.__server.devices.slice(0, 1).map((d) => ({ ...d, area: null, area_id: null })); window.__publish(); });
  check(`${where}: ohne Bereiche kein Rahmen, nichts zu ordnen`, (await frames.count()) === 0 && (await p.frame.locator(".vz-tile").count()) === 1 && !(await p.frame.locator(".vz-order").isVisible()) && !(await p.frame.locator(".vz-fh").isVisible()));
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
