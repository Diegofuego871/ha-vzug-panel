// Kacheln innerhalb ihres Bereichs, die Bereiche selbst und Details der Meldung ordnen: mit Finger, Maus oder Pfeiltasten am Griff.
// Umgehängt werden nur die anderen Kacheln: die gezogene verlöre sonst den Finger und den Fokus.
const EDGE = 70;

export function sorter(scroller, onDrop) {
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let active = null;
  const index = (el) => [...el.parentElement.children].indexOf(el);

  function place(el, to) {
    const grid = el.parentElement;
    const all = [...grid.children];
    const from = all.indexOf(el);
    if (to === from || to < 0 || to >= all.length) return false;
    const old = new Map(all.map((tile) => [tile, tile.getBoundingClientRect()]));
    const after = el.nextSibling;
    for (const tile of to > from ? all.slice(from + 1, to + 1) : all.slice(to, from)) grid.insertBefore(tile, to > from ? el : after);
    if (!calm.matches) {
      for (const tile of all) {
        if (tile === el && active) continue;
        const [a, b] = [old.get(tile), tile.getBoundingClientRect()];
        if (a.x !== b.x || a.y !== b.y) tile.animate([{ transform: `translate(${a.x - b.x}px, ${a.y - b.y}px)` }, { transform: "none" }], { duration: 240, easing: "cubic-bezier(.2, .9, .3, 1)" });
      }
    }
    return true;
  }

  function draw() {
    const { el, grid, point, start } = active;
    // Lage ohne Verschiebung: offsetLeft und offsetTop ändern sich durch transform nicht
    const box = grid.getBoundingClientRect();
    const [x, y] = [point.x - box.x - start.dx, point.y - box.y - start.dy];
    const middle = { x: x + el.offsetWidth / 2, y: y + el.offsetHeight / 2 };
    // Bereiche stehen untereinander: über dem ersten heisst zuoberst, unter dem letzten zuunterst
    if (active.fold) {
      const [first, last] = [grid.firstElementChild, grid.lastElementChild];
      middle.y = Math.min(last.offsetTop + last.offsetHeight - 1, Math.max(first.offsetTop + 1, middle.y));
    }
    const from = index(el);
    const hit = [...grid.children].findIndex((tile) => tile !== el && middle.x >= tile.offsetLeft && middle.x <= tile.offsetLeft + tile.offsetWidth && middle.y >= tile.offsetTop && middle.y <= tile.offsetTop + tile.offsetHeight);
    if (hit >= 0) {
      // Erst ab der Mitte tauschen: bei ungleich hohen Kacheln spränge es sonst hin und her
      const tile = grid.children[hit];
      const past = tile.offsetTop === el.offsetTop ? middle.x - tile.offsetLeft - tile.offsetWidth / 2 : middle.y - tile.offsetTop - tile.offsetHeight / 2;
      if (hit > from ? past > 0 : past < 0) place(el, hit);
    }
    el.style.transform = `translate(${x - el.offsetLeft}px, ${y - el.offsetTop}px)${calm.matches || active.fold ? "" : " rotate(-1deg)"}`;
    for (const [name, value] of [["left", el.offsetLeft], ["top", el.offsetTop], ["width", el.offsetWidth], ["height", el.offsetHeight]]) grid.style.setProperty(`--h-${name}`, `${value}px`);
  }

  function scroll() {
    if (!active) return;
    const box = scroller.getBoundingClientRect();
    const { y } = active.point;
    const speed = y < box.top + EDGE ? y - box.top - EDGE : y > box.bottom - EDGE ? y - box.bottom + EDGE : 0;
    const top = scroller.scrollTop;
    if (speed) scroller.scrollTop += Math.max(-14, Math.min(14, speed / 5));
    if (scroller.scrollTop !== top) draw();
    active.frame = requestAnimationFrame(scroll);
  }

  function end(cancel) {
    if (!active) return;
    const { el, grid, first, frame, stop, fold } = active;
    cancelAnimationFrame(frame);
    stop();
    if (cancel) place(el, first);
    const from = el.style.transform;
    active = null;
    el.style.transform = "";
    grid.classList.remove("vz-sorting", "vz-folded");
    grid.style.paddingTop = "";
    const finish = () => el.classList.remove("vz-lift");
    if (fold) { finish(); el.scrollIntoView({ block: "nearest" }); } else if (calm.matches || cancel) finish();
    else el.animate([{ transform: from }, { transform: "none" }], { duration: 240, easing: "cubic-bezier(.2, .9, .3, 1)" }).finished.then(finish, finish);
    if (!cancel && index(el) !== first) onDrop([...grid.children]);
  }

  return {
    get dragging() { return !!active; },
    cancel: () => end(true),
    // fold: während des Ziehens zeigt jeder Bereich nur seinen Namen. Ganze Bereiche sind am Telefon höher als der Bildschirm
    grab(event, el, { fold = false } = {}) {
      if (event.button || active) return;
      event.preventDefault();
      const grip = event.currentTarget;
      const rect = el.getBoundingClientRect();
      const move = (e) => { active.point = { x: e.clientX, y: e.clientY }; draw(); };
      const drop = () => end(false);
      const cancel = () => end(true);
      const escape = (e) => {
        if (e.key !== "Escape") return;
        // In einem Fenster bricht Escape nur das Ziehen ab
        e.preventDefault();
        e.stopPropagation();
        end(true);
      };
      if (fold) {
        const grid = el.parentElement;
        grid.classList.add("vz-folded");
        // Der gezogene Bereich bleibt unter dem Finger, obwohl darüber alles zusammenrückt
        const gap = rect.y - el.getBoundingClientRect().y;
        if (gap > 0) grid.style.paddingTop = `${gap}px`;
        else scroller.scrollTop -= gap;
      }
      grip.focus({ preventScroll: true });
      grip.setPointerCapture(event.pointerId);
      const events = [["pointermove", move], ["pointerup", drop], ["pointercancel", cancel], ["keydown", escape]];
      for (const [name, fn] of events) grip.addEventListener(name, fn);
      active = {
        el, fold, grid: el.parentElement, first: index(el), point: { x: event.clientX, y: event.clientY }, start: { dx: event.clientX - rect.x, dy: event.clientY - rect.y },
        stop: () => { for (const [name, fn] of events) grip.removeEventListener(name, fn); },
      };
      el.classList.add("vz-lift");
      active.grid.classList.add("vz-sorting");
      draw();
      active.frame = requestAnimationFrame(scroll);
    },
    key(event, el) {
      const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
      if (!step || active) return;
      event.preventDefault();
      if (place(el, index(el) + step)) {
        el.scrollIntoView({ block: "nearest" });
        onDrop([...el.parentElement.children]);
      }
    },
  };
}
