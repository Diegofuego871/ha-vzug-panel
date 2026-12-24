// Routine duplizieren: für dasselbe oder ein anderes Gerät, immer zuerst ausgeschaltet.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const push = (content) => ({ type: "push", targets: ["notify.mobile_app_ben"], content, hours: null });
const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  await p.page.evaluate((steps) => {
    const s = window.__server;
    s.devices[0].name = "Waschmaschine";
    s.devices[1].name = "Tumbler $& <b>";
    s.routines = [{ id: "a".repeat(32), name: "Waschmaschine Ende", enabled: true, device_id: "d1", event: "done", minutes: 10, conditions: [{ type: "after", minutes: 15 }], steps }];
    s.rev += 1;
    window.__publish();
  }, [push(["Fertig ", { key: "others", devices: ["d2", "d3"] }]), { type: "group", minutes: 15, times: 2, conditions: [], steps: [push([{ key: "others", devices: ["d2"] }])] }]);
  await p.frame.locator('.vz-tile [title="Einstellungen"]').first().click();
  await p.frame.locator('[data-tab="routines"]').click();
  const settings = p.frame.locator(".vz-dlg").first();
  const popup = p.frame.locator(".vz-dlg").nth(1);
  const name = popup.locator("input");
  const start = () => settings.locator('[title="Duplizieren: Waschmaschine Ende"]').click();
  const confirm = async () => { await popup.getByRole("button", { name: "Duplizieren" }).click(); await popup.waitFor({ state: "detached" }); return (await calls(p.page, "save_routine")).at(-1).routine; };
  const look = async (what) => {
    check(`${where}: ${what}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${what}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}copy-${what}-${mobile ? "mobile" : "desktop"}.png` });
  };
  await look("liste");
  await start();
  check(`${where}: Vorgabe ist dasselbe Gerät`, (await popup.locator("select option:checked").textContent()) === "Dieses Gerät (Waschmaschine)" && (await name.inputValue()) === "Waschmaschine Ende (Kopie)", await name.inputValue());
  check(`${where}: alle anderen Geräte stehen zur Wahl`, (await popup.locator("option").allTextContents()).join("|") === "Dieses Gerät (Waschmaschine)|Tumbler $& <b> · Waschküche|Geschirrspüler · Küche", (await popup.locator("option").allTextContents()).join("|"));
  await look("popup");
  const same = await confirm();
  check(`${where}: Kopie hier, ausgeschaltet und ohne alte Kennung`, same.device_id === "d1" && same.enabled === false && !same.id && same.name === "Waschmaschine Ende (Kopie)" && same.steps[0].content[1].devices.join() === "d2,d3" && same.conditions.length === 1, JSON.stringify(same));
  check(`${where}: Kopie steht in der Liste, das Original bleibt an`, (await settings.locator('[role="switch"][aria-checked="true"]').count()) === 1 && (await settings.getByText("Waschmaschine Ende (Kopie)", { exact: true }).isVisible()));
  await start();
  check(`${where}: zweite Kopie heisst anders`, (await name.inputValue()) === "Waschmaschine Ende (Kopie 2)", await name.inputValue());
  await popup.locator("select").selectOption("d2");
  check(`${where}: Name des Geräts im Titel geht mit`, (await name.inputValue()) === "Tumbler $& <b> Ende", await name.inputValue());
  const other = await confirm();
  check(`${where}: Kopie auf dem anderen Gerät, ausgeschaltet`, other.device_id === "d2" && other.enabled === false && !other.id, JSON.stringify(other));
  check(`${where}: Restlaufzeit zeigt dort auf das bisherige Gerät`, other.steps[0].content[1].devices.join() === "d1,d3" && other.steps[1].steps[0].content[0].devices.join() === "d1", JSON.stringify(other.steps));
  check(`${where}: Hinweis nennt das Gerät`, (await p.frame.locator(".vz-toast").textContent()) === "Für Tumbler $& <b> dupliziert, noch ausgeschaltet", await p.frame.locator(".vz-toast").textContent());
  check(`${where}: beim bisherigen Gerät kommt nichts dazu`, (await settings.locator(".vz-step[data-id]").count()) === 2);
  // Eigener Name bleibt beim Wechsel; ohne Namen geht es nicht; Abbrechen speichert nichts
  await start();
  await name.fill("Eigener");
  await popup.locator("select").selectOption("d3");
  check(`${where}: eigener Name bleibt`, (await name.inputValue()) === "Eigener");
  await name.fill(" ");
  await popup.getByRole("button", { name: "Duplizieren" }).click();
  check(`${where}: ohne Namen geht es nicht`, await popup.isVisible());
  await popup.getByRole("button", { name: "Abbrechen" }).click();
  check(`${where}: Abbrechen speichert nichts`, (await calls(p.page, "save_routine")).length === 2);
  check(`${where}: keine Fehler in der Konsole`, !p.errors.filter(Boolean).length, p.errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
