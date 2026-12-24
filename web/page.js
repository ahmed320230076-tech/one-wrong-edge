/* Drawing and controls. All calculations are in unroll.js. */
(function () {
  "use strict";

  const L = globalThis.Unroll;
  const N = L.POINTS;
  /* The first seed (from 1 on) whose roll has no wrong edge with 8 neighbours and fits, where
     the added wrong edge gives more than 25% map error and the repair brings it under 5%. */
  const START = { seed: 2, k: 8, shape: "roll", noise: 0.05 };
  const VIEW = { yaw: 0.6, pitch: 1.15 }; // looking a little down the axis shows the spiral
  const SPIN = 0.00025; // radians per millisecond
  const MOVE = 1500; // milliseconds from one map to the next
  const SHADES = 12;
  const LAST_SEED = 1e6; // the address takes seeds from 1 to this one
  const WHERE = {
    roll: "a rolled-up sheet",
    s: "a sheet bent like an S",
    bowl: "one half of a ball, which nobody can lay flat",
    tube: "a tube, which nobody can lay flat without cutting it",
  };
  const NAMES = {
    plain: "usual, nothing removed",
    mutual: "both ends must choose each other",
  };
  const name = (repair) => NAMES[repair] ?? `plane check, ${repair.split(" ")[1]} degrees`;

  const $ = (id) => document.getElementById(id);
  const space = $("space");
  const flat = $("map");
  const still = matchMedia("(prefers-reduced-motion: reduce)");

  let settings = { ...START };
  let data; // { key, shape, D }
  let usual; // the judged usual graph with the added edges
  let shown; // the graph on the screen: usual, or the winner of a repair
  let added = [];
  let repair = null; // the running or finished repair
  let target; // the map that is shown, turned to fit the one before
  let from; // pixel places at the start of the move
  let places; // pixel places now
  let startedAt = 0;
  let yaw = VIEW.yaw;
  let pitch = VIEW.pitch;
  let spinning = true;
  let frame = 0;
  let lastTime = 0;
  let pending = 0; // a recalculation that waits for its turn
  let ticking = 0; // the next step of the repair
  let colours;

  /* ---------- small helpers ---------- */

  const count = (number) => number.toLocaleString("en-US");
  const percent = (share) => `${Math.round(100 * share)}%`;
  const fixed = (number) => number.toFixed(4);
  const plural = (number, word) => `${count(number)} ${word}${number === 1 ? "" : "s"}`;

  function readColours() {
    const style = getComputedStyle(document.documentElement);
    const get = (key) => style.getPropertyValue(key).trim();
    const rgb = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
    const low = rgb(get("--low"));
    const high = rgb(get("--high"));
    const shades = Array.from({ length: SHADES }, (_, s) =>
      `rgb(${low.map((x, c) => Math.round(x + ((high[c] - x) * s) / (SHADES - 1))).join(",")})`);
    colours = { shades, line: get("--line"), wrong: get("--wrong") };
  }

  /* Which shade each point has, by its place along the sheet. */
  function shadesOf(color) {
    const min = Math.min(...color);
    const span = Math.max(...color) - min || 1;
    return color.map((c) => Math.round(((c - min) / span) * (SHADES - 1)));
  }

  /* ---------- drawing ---------- */

  function surface(canvas) {
    const scale = devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (canvas.width !== Math.round(width * scale) || canvas.height !== Math.round(height * scale)) {
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
    }
    const context = canvas.getContext("2d");
    context.setTransform(scale, 0, 0, scale, 0, 0);
    context.clearRect(0, 0, width, height);
    return { context, width, height };
  }

  function lines(context, at, list, colour, width) {
    context.strokeStyle = colour;
    context.lineWidth = width;
    context.beginPath();
    for (const [i, j] of list) {
      context.moveTo(at[i * 2], at[i * 2 + 1]);
      context.lineTo(at[j * 2], at[j * 2 + 1]);
    }
    context.stroke();
  }

  /* `order`: far points first, so that near ones lie on top. */
  function dots(context, at, order, radius) {
    for (const i of order) {
      context.fillStyle = colours.shades[data.shade[i]];
      context.beginPath();
      context.arc(at[i * 2], at[i * 2 + 1], radius, 0, 2 * Math.PI);
      context.fill();
    }
  }

  /* Turn around the upright axis, then tip towards the eye. Returns screen places and depths. */
  function project(width, height) {
    const { points } = data.shape;
    const scale = (1.05 * Math.min(width, height)) / 2 / data.radius;
    const at = new Float64Array(N * 2);
    const depth = new Float64Array(N);
    const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
    for (let i = 0; i < N; i++) {
      const [x, y, z] = [0, 1, 2].map((c) => points[i * 3 + c] - data.middle[c]);
      const across = cy * x + sy * z;
      const away = -sy * x + cy * z;
      at[i * 2] = width / 2 + scale * across;
      at[i * 2 + 1] = height / 2 - scale * (cp * y - sp * away);
      depth[i] = sp * y + cp * away;
    }
    return { at, depth };
  }

  function drawSpace() {
    const { context, width, height } = surface(space);
    const { at, depth } = project(width, height);
    lines(context, at, shown.all, colours.line, 1);
    dots(context, at, [...depth.keys()].sort((a, b) => depth[a] - depth[b]), 3);
    lines(context, at, shown.wrong, colours.wrong, 4);
  }

  function drawMap() {
    const { context } = surface(flat);
    lines(context, places, shown.all, colours.line, 1);
    dots(context, places, data.order, 2.5);
    lines(context, places, shown.wrong, colours.wrong, 3);
  }

  /* The map in pixels, as large as the canvas allows. */
  function layout(map) {
    const width = flat.clientWidth;
    const height = flat.clientHeight;
    const low = [Infinity, Infinity];
    const high = [-Infinity, -Infinity];
    for (let i = 0; i < N * 2; i++) {
      low[i % 2] = Math.min(low[i % 2], map[i]);
      high[i % 2] = Math.max(high[i % 2], map[i]);
    }
    const scale = Math.min((width - 16) / (high[0] - low[0] || 1), (height - 16) / (high[1] - low[1] || 1));
    const size = [width, height];
    return Float64Array.from(map, (x, i) => size[i % 2] / 2 + scale * (x - (low[i % 2] + high[i % 2]) / 2));
  }

  /* ---------- time ---------- */

  const moving = () => from !== null;
  /* New pictures are needed only while something moves, and never in a hidden tab. */
  const wantsFrames = () => !document.hidden && ((spinning && !still.matches) || moving());

  function animate() {
    cancelAnimationFrame(frame);
    lastTime = 0;
    frame = wantsFrames() ? requestAnimationFrame(tick) : 0;
  }

  function tick(time) {
    const elapsed = lastTime ? Math.min(time - lastTime, 100) : 0;
    lastTime = time;
    if (spinning && !still.matches) {
      yaw += SPIN * elapsed;
      drawSpace();
    }
    if (moving()) {
      startedAt ||= time;
      const part = still.matches ? 1 : Math.min(1, (time - startedAt) / MOVE);
      const eased = part * part * (3 - 2 * part); // slow at both ends
      const to = layout(target);
      places = to.map((x, i) => from[i] + eased * (x - from[i]));
      if (part === 1) from = null;
      drawMap();
    }
    frame = wantsFrames() ? requestAnimationFrame(tick) : 0;
  }

  /* ---------- words ---------- */

  function graphLine() {
    const left = added.filter(([i, j]) => shown.edges[i * N + j]).length;
    const extra = left ? `, plus ${plural(left, "added edge")}` : "";
    if (shown === usual) return `The usual graph: each point is joined to its ${settings.k} nearest${extra}.`;
    if (shown.repair === "plain") return `After the repair: the usual graph with ${shown.k} neighbours${extra}.`;
    return `After the repair: ${shown.k} neighbours, ${name(shown.repair)}${extra}.`;
  }

  function edgeLine() {
    const edges = `${plural(shown.all.length, "edge")}.`;
    if (!shown.wrong.length) return `${edges} No wrong edge. The busiest edge carries ${percent(shown.busiest)} of all ways.`;
    const carries = shown.wrong.length === 1 ? "It" : "The busiest of them";
    return `${edges} ${plural(shown.wrong.length, "wrong edge")}. ${carries} carries ${percent(shown.busiestWrong)} of all ways.`;
  }

  /* What the lamp says. A map with a small misfit can still hang by a thread. */
  function opinion() {
    if (L.trusted(shown)) return "The map fits.";
    if (shown.misfit > L.FITS) return "Do not trust this map.";
    if (shown.links) return "Do not trust this map: its graph was in pieces.";
    return `Do not trust this map: ${percent(shown.busiest)} of all ways use one single edge.`;
  }

  function words() {
    const fits = L.trusted(shown);
    const sign = document.createElement("span");
    sign.className = fits ? "sign" : "sign warn";
    sign.setAttribute("aria-hidden", "true");
    sign.textContent = fits ? "\u2713" : "!";
    const lamp = `${opinion()} Misfit ${fixed(shown.misfit)}`;
    $("lamp").replaceChildren(sign, document.createTextNode(lamp));
    $("error-line").textContent = shown.error === null ? "This shape has no flat map."
      : `Error against the true sheet: ${percent(shown.error)}. Only this page knows it.`;
    $("graph-line").textContent = graphLine();
    $("edge-line").textContent = edgeLine();
    const what = `${N} points on the ${$("shape").selectedOptions[0].text}`;
    space.setAttribute("aria-label",
      `3-D picture of ${what}, joined by ${plural(shown.all.length, "edge")}, ${shown.wrong.length} of them wrong. Arrow keys turn it.`);
    flat.setAttribute("aria-label", `Flat map of the same ${N} points. ${lamp}.`);
  }

  /* ---------- showing a graph ---------- */

  /* A map of the same points is turned and mirrored onto the one shown before. */
  function turned(map, fresh) {
    if (!fresh) return L.fit(map, target, N);
    // New points: keep the long side flat and let the colour run from left to right.
    let along = 0;
    for (let i = 0; i < N; i++) along += map[i * 2] * (data.shade[i] - SHADES / 2);
    return map.map((x, i) => (i % 2 === 0 && along < 0 ? -x : x));
  }

  function show(next, fresh = false) {
    shown = next;
    target = turned(shown.map, fresh);
    words();
    drawSpace();
    startedAt = 0;
    if (still.matches) {
      from = null;
      places = layout(target);
    } else from = places.slice();
    drawMap();
    animate();
  }

  /* ---------- calculating ---------- */

  function makeData() {
    const { shape: kind, noise, seed } = settings;
    const key = `${kind} ${noise} ${seed}`;
    if (data?.key === key) return false;
    const shape = L.makeShape(kind, N, noise, seed);
    const middle = [0, 1, 2].map((c) => shape.points.reduce((sum, x, i) => (i % 3 === c ? sum + x / N : sum), 0));
    const radius = Math.max(...Array.from({ length: N }, (_, i) =>
      Math.hypot(...middle.map((m, c) => shape.points[i * 3 + c] - m))));
    const newPoints = !data || data.kind !== kind || data.seed !== seed;
    data = { key, kind, seed, shape, middle, radius, shade: shadesOf(shape.color), order: [...Array(N).keys()],
      D: L.distances(shape.points, N) };
    return newPoints;
  }

  function recalculate() {
    clearTimeout(pending);
    pending = 0;
    const fresh = makeData();
    usual = L.judge(data.shape, data.D, L.usualGraph(data.D, N, settings.k, added));
    show(usual, fresh);
  }

  /* Something changed: forget the repair and calculate once, with the newest values.
     A hidden tab waits until it is seen again. */
  function change() {
    stopRepair();
    $("message").textContent = "";
    showControls();
    saveAddress();
    clearTimeout(pending);
    pending = setTimeout(() => !document.hidden && recalculate(), 0);
  }

  /* Buttons act on the graph of the newest settings. */
  const flush = () => pending && recalculate();

  /* ---------- the repair ---------- */

  function stopRepair() {
    clearTimeout(ticking);
    repair = null;
    $("table-box").hidden = true;
    $("repair").setAttribute("aria-disabled", "false");
  }

  function startRepair() {
    flush();
    if (repair && !repair.done) return;
    if (L.trusted(shown)) {
      $("message").textContent = "Nothing to repair: this map can be trusted.";
      return;
    }
    stopRepair();
    repair = L.createRepair(data.shape, data.D, added);
    $("tried").replaceChildren(...L.REPAIRS.map((kind) => {
      const row = document.createElement("tr");
      const head = document.createElement("th");
      head.scope = "row";
      head.textContent = name(kind);
      row.append(head, ...L.NEIGHBOURS.map(() => document.createElement("td")));
      return row;
    }));
    $("table-box").hidden = false;
    $("repair").setAttribute("aria-disabled", "true");
    $("message").textContent = "Trying 15 graphs.";
    schedule();
  }

  function schedule() {
    clearTimeout(ticking);
    if (repair && !repair.done && !document.hidden) ticking = setTimeout(step, 0); // the page draws in between
  }

  const cell = (k, kind) => $("tried").rows[L.REPAIRS.indexOf(kind)].cells[1 + L.NEIGHBOURS.indexOf(k)];

  function step() {
    repair.step();
    const last = repair.tried.at(-1);
    cell(last.k, last.repair).textContent = `${last.trusted ? "\u2713 " : ""}${fixed(last.misfit)}`;
    if (!repair.done) return schedule();
    $("repair").setAttribute("aria-disabled", "false");
    $("message").textContent = verdict(repair);
    if (repair.answer === "no map") return;
    const winner = cell(repair.chosen.k, repair.chosen.repair);
    winner.className = "winner";
    winner.textContent = `chosen ${winner.textContent}`;
    show(repair.chosen);
  }

  function verdict({ answer, chosen, removed }) {
    if (answer === "no map") {
      const why = data.shape.flat ? "" : " This shape has no flat map.";
      return `No map here can be trusted, with or without repair. Nothing is changed.${why}`;
    }
    const misfits = `Misfit ${fixed(usual.misfit)} before, ${fixed(chosen.misfit)} now.`;
    if (answer === "fits") return `The usual graph with ${chosen.k} neighbours fits, nothing has to be removed. ${misfits}`;
    const gone = added.length && added.every(([i, j]) => !chosen.edges[i * N + j]);
    return `The graph with ${chosen.k} neighbours without ${count(removed)} of its edges (${name(chosen.repair)}). ${misfits}` +
      (!gone ? "" : added.length === 1 ? " The added edge is gone." : " The added edges are gone.");
  }

  /* ---------- the controls ---------- */

  function showControls() {
    $("where").textContent = WHERE[settings.shape];
    $("shape").value = settings.shape;
    $("k").value = settings.k;
    $("noise").value = settings.noise;
    $("k-value").textContent = settings.k;
    $("noise-value").textContent = settings.noise.toFixed(2);
  }

  function saveAddress() {
    const { seed, k, shape, noise } = settings;
    history.replaceState(null, "", `#seed=${seed}&k=${k}&shape=${shape}&noise=${noise}`);
  }

  function readAddress() {
    const given = new URLSearchParams(location.hash.slice(1));
    // steps: how many steps of the slider make 1. A value between two steps goes to the nearer one.
    const number = (key, low, high, steps = 1) => {
      const text = (given.get(key) ?? "").trim();
      const value = text ? Math.round(Number(text) * steps) / steps : NaN; // Number("") would be 0
      return value >= low && value <= high ? value : START[key];
    };
    return {
      seed: number("seed", 1, LAST_SEED),
      k: number("k", 5, L.MOST_NEIGHBOURS),
      shape: Object.hasOwn(L.SHAPES, given.get("shape")) ? given.get("shape") : START.shape,
      noise: number("noise", 0, 1, 20),
    };
  }

  function set(key, value) {
    settings = { ...settings, [key]: value };
    added = [];
    change();
  }

  function addWrongEdge() {
    flush();
    stopRepair();
    const found = L.findWrongEdge(data.shape, data.D, usual, settings.k);
    if (!found) {
      if (shown !== usual) show(usual);
      $("message").textContent = usual.wrong.length
        ? `Every wrong edge that up to ${L.MOST_NEIGHBOURS} neighbours would make is already here.`
        : `No graph with up to ${L.MOST_NEIGHBOURS} neighbours has a wrong edge here, so there is none to add.`;
      return;
    }
    const fitted = L.trusted(usual);
    added = [...added, found.edge];
    recalculate();
    let effect = "";
    if (fitted) effect = L.trusted(usual) ? " The map still fits." : " One edge is enough: watch the map.";
    $("message").textContent = `Added an edge that the graph with ${found.neighbours} neighbours would make.${effect}`;
  }

  /* The start: the map begins as the picture above and unrolls. */
  function begin() {
    stopRepair();
    clearTimeout(pending);
    pending = 0;
    added = [];
    yaw = VIEW.yaw;
    pitch = VIEW.pitch;
    spinning = true;
    showControls();
    $("message").textContent = "";
    makeData();
    places = project(flat.clientWidth, flat.clientHeight).at;
    usual = L.judge(data.shape, data.D, L.usualGraph(data.D, N, settings.k, added));
    show(usual, true);
  }

  function turn(across, up) {
    spinning = false;
    yaw += across;
    pitch = Math.max(-1.5, Math.min(1.5, pitch + up));
    drawSpace();
  }

  function listen() {
    $("shape").addEventListener("change", () => set("shape", $("shape").value));
    $("k").addEventListener("input", () => set("k", Number($("k").value)));
    $("noise").addEventListener("input", () => set("noise", Number($("noise").value)));
    $("new").addEventListener("click", () => set("seed", (settings.seed % LAST_SEED) + 1));
    $("add").addEventListener("click", addWrongEdge);
    $("repair").addEventListener("click", startRepair);
    $("again").addEventListener("click", () => {
      settings = { ...START };
      saveAddress();
      begin();
    });
    let held = null;
    space.addEventListener("pointerdown", (event) => {
      held = event;
      spinning = false;
      space.setPointerCapture(event.pointerId);
    });
    space.addEventListener("pointermove", (event) => {
      if (!held) return;
      turn((event.clientX - held.clientX) * 0.01, (event.clientY - held.clientY) * 0.01);
      held = event;
    });
    for (const type of ["pointerup", "pointercancel"]) space.addEventListener(type, () => (held = null));
    space.addEventListener("keydown", (event) => {
      const by = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, -0.15], ArrowDown: [0, 0.15] }[event.key];
      if (!by) return;
      event.preventDefault();
      turn(...by);
    });
    // schedule() and animate() stop what runs in a hidden tab and start it again when it is seen.
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && pending) recalculate();
      schedule();
      animate();
    });
    addEventListener("hashchange", () => {
      settings = readAddress();
      added = [];
      change();
    });
    const redraw = () => {
      readColours();
      if (!moving()) places = layout(target);
      drawSpace();
      drawMap();
    };
    addEventListener("resize", redraw);
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redraw);
    still.addEventListener("change", animate);
  }

  settings = readAddress();
  readColours();
  listen();
  begin();
})();
