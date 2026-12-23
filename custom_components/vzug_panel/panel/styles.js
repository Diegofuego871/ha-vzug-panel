// Stile des Panels. Präfix der Klassen und Variablen: vz.
export const STYLES = `
:host {
  --vz-accent: var(--primary-color, #03a9f4);
  --vz-card: var(--card-background-color, #fff);
  --vz-text: var(--primary-text-color, #1f2328);
  --vz-muted: var(--secondary-text-color, #6b7280);
  --vz-line: var(--divider-color, rgba(15, 23, 42, .09));
  display: flex; flex-direction: column; box-sizing: border-box; color: var(--vz-text);
  font-family: var(--ha-font-family-body, var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif));
  /* handle_safe_area: Home Assistant schreibt die Abstände in dieses Dokument, das Panel hält sie selbst frei */
  padding: var(--safe-area-inset-top, 0px) var(--safe-area-inset-right, 0px) 0 var(--safe-area-inset-left, 0px);
}
.vz-head { flex: none; display: flex; align-items: center; gap: 8px; min-height: 56px; padding: 0 16px; }
.vz-head h1 { margin: 0; font-size: 22px; font-weight: 600; }
.vz-menu { width: 44px; height: 44px; margin-left: -10px; border: 0; border-radius: 50%; background: none; color: inherit; cursor: pointer; }
.vz-menu[hidden] { display: none; }
.vz-content { flex: 1; min-height: 0; overflow: auto; padding: 8px 16px calc(24px + var(--safe-area-inset-bottom, 0px)); }
.vz-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr)); gap: 16px; }
.vz-card { min-width: 0; padding: 18px; border: 1px solid var(--vz-line); border-radius: 18px; background: var(--vz-card); overflow-wrap: anywhere; }
.vz-card h2 { margin: 0 0 6px; font-size: 17px; font-weight: 600; }
.vz-card p { margin: 2px 0 0; color: var(--vz-muted); font-size: 14px; }
.vz-empty { max-width: 460px; margin: 12vh auto 0; text-align: center; }
.vz-empty h2 { margin: 0 0 8px; font-size: 20px; }
.vz-empty p { margin: 0; color: var(--vz-muted); line-height: 1.5; }
.vz-btn { min-height: 44px; margin-top: 18px; padding: 0 20px; border: 0; border-radius: 12px; background: var(--vz-accent); color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
button:focus-visible { outline: 2px solid var(--vz-accent); outline-offset: 2px; }
`;
