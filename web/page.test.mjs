// The real page in a headless browser (browser.mjs).
// Run with: node --test web/page.test.mjs (BROWSER_PATH picks the browser).
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { after, before, beforeEach, describe, test } from "node:test";
import { browser, click, close, errors, go, open, press, requests, run, send, sleep, until, view } from "./browser.mjs";

const L = createRequire(import.meta.url)("./unroll.js");
const missing = "no Chrome, Chromium or Edge found; set BROWSER_PATH";
if (!browser && process.env.CI) test("a browser is installed", () => assert.fail(missing));

/* ---------- what unroll.js says it should be ---------- */

function expected({ seed = 2, k = 8, shape = "roll", noise = 0.05 } = {}, added = []) {
  const made = L.makeShape(shape, L.POINTS, noise, seed);
  const D = L.distances(made.points, L.POINTS);
  const judged = L.judge(made, D, L.usualGraph(D, L.POINTS, k, added));
  return { shape: made, D, ...judged };
}

const lampText = (graph) => {
  assert.ok(L.trusted(graph) || graph.misfit > L.FITS, "this case has its own test");
  return `${L.trusted(graph) ? "\u2713The map fits." : "!Do not trust this map."} Misfit ${graph.misfit.toFixed(4)}`;
};

/* ---------- what a visitor sees ---------- */

const text = (id) => run(`document.getElementById("${id}").textContent`);
const picture = (id) => run(`document.getElementById("${id}").toDataURL()`);
const filled = () => run(`[...document.querySelectorAll("#tried td")].filter((c) => c.textContent).length`);
const ended = () => until(`document.getElementById("repair").getAttribute("aria-disabled") === "false"`, "the end of the repair");
const winners = () => run(`[...document.querySelectorAll("#tried td.winner")].map((cell) => cell.textContent)`);
const slide = (id, values) => run(`{ const s = document.getElementById("${id}");
  for (const v of ${JSON.stringify(values)}) { s.value = v; s.dispatchEvent(new Event("input")); } }`);
const calm = () => view(900, { motion: "reduce" });
const hideTab = (hidden) => run(`Object.defineProperty(document, "hidden", { value: ${hidden}, configurable: true });
  document.dispatchEvent(new Event("visibilitychange"))`);

describe("the page in a browser", { skip: browser ? false : missing, timeout: 120000 }, () => {
  before(open);
  beforeEach(calm);
  after(close);

  let first;

  test("first view: the map fits, only its own files, no errors", async () => {
    await view(900);
    await go();
    first = expected();
    assert.equal(await text("lamp"), lampText(first));
    assert.match(await text("lamp"), /The map fits/);
    assert.equal(await text("error-line"), `Error against the true sheet: ${Math.round(100 * first.error)}%. Only this page knows it.`);
    assert.match(await text("edge-line"), /^1,\d{3} edges\. No wrong edge\. The busiest edge carries \d+% of all ways\.$/);
    assert.ok(first.error < 0.05 && first.wrong.length === 0);
    const folder = new URL("./", import.meta.url).href;
    assert.ok(requests.length >= 4, "no requests were seen");
    assert.deepEqual(requests.filter((url) => !url.startsWith(folder) && !url.startsWith("data:") && url !== "about:blank"), []);
    assert.deepEqual(errors, []);
  });

  test("it unrolls and turns by itself; a touch stops the turning", async () => {
    await view(900);
    await go();
    const [space, map] = [await picture("space"), await picture("map")];
    await sleep(250);
    assert.notEqual(await picture("space"), space, "it did not turn");
    assert.notEqual(await picture("map"), map, "the map did not move");
    await sleep(1600);
    const arrived = await picture("map");
    await sleep(200);
    assert.equal(await picture("map"), arrived, "the map did not come to rest");
    await click("#space");
    const touched = await picture("space");
    await sleep(250);
    assert.equal(await picture("space"), touched, "it still turns after a touch");
  });

  test("Add a wrong edge turns the lamp, Repair brings the map back", async () => {
    await go();
    await click("#add");
    const found = L.findWrongEdge(first.shape, first.D, first, 8);
    const broken = expected({}, [found.edge]);
    assert.equal(await text("lamp"), lampText(broken));
    assert.match(await text("lamp"), /Do not trust/);
    assert.ok(broken.error > 0.25);
    assert.match(await text("edge-line"), /1 wrong edge\. It carries \d+% of all ways\.$/);
    assert.equal(await text("message"),
      `Added an edge that the graph with ${found.neighbours} neighbours would make. One edge is enough: watch the map.`);
    assert.match(await text("graph-line"), /its 8 nearest, plus 1 added edge\.$/);

    await click("#repair");
    assert.equal(await run(`document.getElementById("repair").getAttribute("aria-disabled")`), "true");
    await ended();
    const repair = L.createRepair(first.shape, first.D, [found.edge]);
    while (!repair.done) repair.step();
    const { answer, chosen, removed, tried } = repair;
    assert.ok(answer === "repaired" && chosen.error < 0.05);
    const how = `plane check, ${chosen.repair.split(" ")[1]} degrees`;
    assert.equal(await text("lamp"), lampText(chosen));
    assert.equal(await text("error-line"), `Error against the true sheet: ${Math.round(100 * chosen.error)}%. Only this page knows it.`);
    assert.equal(await text("message"), `The graph with ${chosen.k} neighbours without ${removed} of its edges (${how}). ` +
      `Misfit ${broken.misfit.toFixed(4)} before, ${chosen.misfit.toFixed(4)} now. The added edge is gone.`);
    assert.equal(await text("graph-line"), `After the repair: ${chosen.k} neighbours, ${how}.`);
    assert.equal(await filled(), 15);
    assert.deepEqual(await winners(), [`chosen \u2713 ${chosen.misfit.toFixed(4)}`]);
    const ticks = await run(`[...document.querySelectorAll("#tried td")].filter((cell) => cell.textContent.includes("\u2713")).length`);
    assert.equal(ticks, tried.filter((graph) => graph.trusted).length);
    await click("#repair");
    assert.equal(await text("message"), "Nothing to repair: this map can be trusted.");

    await click("#again");
    assert.equal(await text("lamp"), lampText(first), "the added edge is still there");
    assert.match(await text("graph-line"), /its 8 nearest\.$/);
  });

  test("Repair pressed again while it works changes nothing", async () => {
    await go("#seed=5");
    await click("#repair");
    await until(`[...document.querySelectorAll("#tried td")].filter((c) => c.textContent).length >= 3`);
    const cells = await filled();
    await click("#repair");
    assert.ok((await filled()) >= cells, "it started from the beginning");
    await ended();
  });

  test("a map that can be trusted is left alone", async () => {
    await go();
    await click("#repair");
    assert.equal(await text("message"), "Nothing to repair: this map can be trusted.");
    assert.equal(await run(`document.getElementById("table-box").hidden`), true);
    assert.equal(await text("lamp"), lampText(first));
  });

  test("a usual graph with fewer neighbours can be enough, and Add goes back to the graph of the slider", async () => {
    const settings = { seed: 2, k: 30, shape: "s" };
    await go("#seed=2&k=30&shape=s");
    const now = expected(settings);
    assert.ok(now.wrong.length > 0 && !L.trusted(now));
    await click("#repair");
    await ended();
    const repair = L.createRepair(now.shape, now.D);
    while (!repair.done) repair.step();
    const { k, misfit } = repair.chosen;
    assert.equal(await text("message"), `The usual graph with ${k} neighbours fits, nothing has to be removed. ` +
      `Misfit ${now.misfit.toFixed(4)} before, ${misfit.toFixed(4)} now.`);
    assert.equal(await text("graph-line"), `After the repair: the usual graph with ${k} neighbours.`);
    assert.deepEqual(await winners(), [`chosen \u2713 ${misfit.toFixed(4)}`]);
    // Here is every wrong edge already: nothing is added, but the picture is that of the slider again.
    await click("#add");
    assert.equal(await text("message"), "Every wrong edge that up to 30 neighbours would make is already here.");
    assert.equal(await text("graph-line"), "The usual graph: each point is joined to its 30 nearest.");
    assert.equal(await text("lamp"), lampText(now));
  });

  test("an added edge that stays after the repair is not kept secret", async () => {
    await go("#seed=3&shape=s&noise=0.6");
    await click("#add");
    assert.match(await text("lamp"), /Do not trust/);
    await click("#repair");
    await ended();
    assert.equal(await text("graph-line"), "After the repair: the usual graph with 12 neighbours, plus 1 added edge.");
    assert.doesNotMatch(await text("message"), /is gone/);
    await go("#seed=1&shape=s&noise=0.6");
    await click("#add");
    assert.match(await text("message"), /would make\. The map still fits\.$/);
  });

  test("the table names every repair, the first line names the surface", async () => {
    await go("#seed=5");
    await click("#repair");
    assert.deepEqual(await run(`[...document.querySelectorAll("#tried th")].map((cell) => cell.textContent)`), [
      "usual, nothing removed", "both ends must choose each other",
      "plane check, 45 degrees", "plane check, 30 degrees", "plane check, 20 degrees",
    ]);
    const words = { roll: "a rolled-up sheet", s: "bent like an S", bowl: "half of a ball", tube: "a tube" };
    for (const [shape, word] of Object.entries(words)) {
      await go(`#shape=${shape}`);
      assert.ok((await run(`document.querySelector("h1 + p").textContent`)).includes(word), shape);
    }
  });

  test("of several wrong edges the page names the share of the busiest wrong one", async () => {
    await go("#seed=5");
    const { all, wrong, busiest, busiestWrong } = expected({ seed: 5 });
    assert.ok(busiest - busiestWrong > 0.02, "one share: the test would say nothing");
    assert.equal(await text("edge-line"), `${all.length.toLocaleString("en-US")} edges. ${wrong.length} wrong edges. ` +
      `The busiest of them carries ${Math.round(100 * busiestWrong)}% of all ways.`);
  });

  test("the keyboard alone works, and focus can be seen", async () => {
    await go();
    const enter = async (id) => {
      await run(`document.getElementById("${id}").focus()`);
      await press("Enter", 13);
    };
    await enter("new");
    await until(`location.hash.startsWith("#seed=3&")`);
    await enter("again");
    await until(`location.hash.startsWith("#seed=2&")`);
    await enter("add");
    assert.match(await text("lamp"), /Do not trust/);
    await enter("repair");
    await ended();
    assert.match(await text("lamp"), /The map fits/);
    await run(`document.getElementById("k").focus()`);
    await press("ArrowRight", 39);
    await until(`document.getElementById("graph-line").textContent.includes("its 9 nearest")`);
    await run(`document.getElementById("noise").focus()`);
    await press("ArrowRight", 39);
    await until(`location.hash.endsWith("noise=0.1")`);
    await run(`document.getElementById("shape").focus()`);
    await press("ArrowDown", 40);
    await until(`location.hash.includes("shape=s&")`);
    const before = await picture("space");
    await run(`document.getElementById("space").focus()`);
    await press("ArrowLeft", 37);
    assert.notEqual(await picture("space"), before);
    await press("Tab", 9);
    assert.notEqual(await run(`getComputedStyle(document.activeElement).outlineStyle`), "none");
  });

  test("with reduced motion nothing moves by itself", async () => {
    await go();
    await click("#add");
    const [space, map] = [await picture("space"), await picture("map")];
    await sleep(300);
    assert.deepEqual([await picture("space"), await picture("map")], [space, map]);
  });

  test("a new graph of the same points is turned onto the old map, new points are not", async () => {
    await go();
    await run(`window.fits = []; const fit = Unroll.fit;
      Unroll.fit = (map, old, n) => { fits.push(old.length); return fit(map, old, n); }`);
    await click("#add");
    assert.deepEqual(await run("fits"), [800]);
    await click("#new");
    await until(`location.hash.startsWith("#seed=3&")`);
    await sleep(500);
    assert.deepEqual(await run("fits"), [800]);
  });

  test("a slider moved quickly leaves the page at its last value and forgets added edges", async () => {
    await go();
    await click("#add");
    await slide("k", [30, 6, 25, 11]);
    await slide("noise", [1, 0.5, 0.2]);
    await until(`document.getElementById("graph-line").textContent.includes("its 11 nearest.")`);
    await sleep(500);
    assert.equal(await run("location.hash"), "#seed=2&k=11&shape=roll&noise=0.2");
    assert.equal(await text("k-value"), "11");
    assert.equal(await text("noise-value"), "0.20");
    assert.equal(await text("lamp"), lampText(expected({ k: 11, noise: 0.2 })));
  });

  test("a change during a repair ends that repair", async () => {
    await go("#seed=5");
    await click("#repair");
    await slide("k", [12]);
    await sleep(800);
    assert.equal(await run(`document.getElementById("table-box").hidden`), true);
    assert.equal(await text("message"), "");
    assert.equal(await run(`document.getElementById("repair").getAttribute("aria-disabled")`), "false");
    assert.equal(await text("lamp"), lampText(expected({ seed: 5, k: 12 })));
    await click("#repair");
    await click("#add");
    await sleep(800);
    assert.equal(await run(`document.getElementById("table-box").hidden`), true, "the old repair went on");
    assert.match(await text("graph-line"), /12 nearest, plus 1 added edge\.$/);
  });

  test("a hidden tab does no work", async () => {
    await view(900);
    await go("#seed=5");
    await click("#repair");
    await until(`[...document.querySelectorAll("#tried td")].some((c) => c.textContent)`);
    await hideTab(true);
    const [cells, space, map] = [await filled(), await picture("space"), await picture("map")];
    assert.ok(cells < 15, "the repair had already ended");
    await sleep(700);
    assert.deepEqual([await filled(), await picture("space"), await picture("map")], [cells, space, map]);
    await slide("noise", [0.3]);
    await sleep(300);
    assert.equal(await picture("space"), space, "it calculated in a hidden tab");
    await hideTab(false);
    await until(`document.getElementById("space").toDataURL() !== ${JSON.stringify(space)}`);
  });

  test("New points, Start again and the address", async () => {
    await go("#seed=7&k=10&shape=s&noise=0.1");
    assert.deepEqual(await run(`["shape", "k", "noise"].map((id) => document.getElementById(id).value)`), ["s", "10", "0.1"]);
    assert.equal(await text("lamp"), lampText(expected({ seed: 7, k: 10, shape: "s", noise: 0.1 })));
    await click("#new");
    await until(`location.hash === "#seed=8&k=10&shape=s&noise=0.1"`);
    await click("#again");
    assert.equal(await run("location.hash"), "#seed=2&k=8&shape=roll&noise=0.05");
    assert.equal(await text("lamp"), lampText(first));
    await go("#seed=1000000");
    await click("#new"); // the address takes no larger seed, so it begins again
    await until(`location.hash.startsWith("#seed=1&")`);
    for (const [address, shape, k, noise] of [
      ["#seed=-1&k=99&shape=cube&noise=", "roll", "8", "0.05"],
      ["#seed=x&k=%20&shape=__proto__&noise=1.5", "roll", "8", "0.05"],
      ["#seed=7.2&k=9.6&shape=tube&noise=0.33", "tube", "10", "0.35"], // between two steps: the nearer one
    ]) {
      await go(address);
      assert.deepEqual(await run(`["shape", "k", "noise"].map((id) => document.getElementById(id).value)`), [shape, k, noise], address);
      const seed = address.includes("7.2") ? 7 : 2;
      assert.equal(await text("lamp"), lampText(expected({ seed, k: Number(k), shape, noise: Number(noise) })), address);
    }
  });

  test("a bowl has no flat map and no wrong edge to add", async () => {
    await go("#shape=bowl");
    assert.equal(await text("error-line"), "This shape has no flat map.");
    assert.match(await text("lamp"), /Do not trust/);
    await click("#add");
    assert.match(await text("message"), /there is none to add/);
    const map = await picture("map");
    await click("#repair");
    await ended();
    assert.equal(await text("message"),
      "No map here can be trusted, with or without repair. Nothing is changed. This shape has no flat map.");
    assert.equal(await filled(), 15);
    assert.deepEqual(await winners(), []);
    assert.equal(await picture("map"), map, "the map was changed");
  });

  test("a small misfit is not enough: one edge must not carry the map, and no pieces", async () => {
    await go();
    const lamp = async (change) => {
      await run(`{ const judge = Unroll.judge; Unroll.judge = (...a) => ({ ...judge(...a), ...${JSON.stringify(change)} }); }`);
      await click("#new");
      await sleep(400);
      return text("lamp");
    };
    assert.match(await lamp({ misfit: 0.005, links: 0, busiest: 0.24 }), /^\u2713The map fits\. Misfit 0\.0050$/);
    assert.match(await lamp({ misfit: 0.005, links: 0, busiest: 0.42 }), /^!Do not trust this map: 42% of all ways use one single edge\./);
    assert.match(await lamp({ misfit: 0.005, links: 2, busiest: 0.1 }), /^!Do not trust this map: its graph was in pieces\./);
  });

  test("the pictures follow the size of the window", async () => {
    await go();
    await view(640, { motion: "reduce" });
    await until(`["space", "map"].every((id) => { const c = document.getElementById(id);
      return c.clientWidth < 640 && Math.abs(c.width - c.clientWidth * devicePixelRatio) <= 1; })`, "canvases in the new size");
  });

  test("a finger on the 3-D picture still scrolls the page", async () => {
    assert.equal(await run(`getComputedStyle(document.getElementById("space")).touchAction`), "pan-y");
  });

  test("on a laptop both pictures and their verdicts are on the first screen, and stay in their places", async () => {
    await view(1280, { height: 640, motion: "reduce" });
    await go();
    const boxes = () => run(`["space", "map", "edge-line", "lamp"].map((id) => {
      const { top, bottom } = document.getElementById(id).getBoundingClientRect(); return [top + scrollY, bottom + scrollY]; })`);
    const before = await boxes();
    assert.ok(Math.max(...before.map(([, bottom]) => bottom)) <= 640, `${before}`);
    assert.equal(before[0][0], before[1][0], "not side by side");
    await click("#add");
    await click("#repair");
    await ended();
    assert.deepEqual((await boxes()).slice(0, 2), before.slice(0, 2), "the words moved the pictures");
  });

  test("reduced motion switched on during a move ends the move at once", async () => {
    await view(900);
    await go();
    await sleep(100);
    await calm();
    await sleep(300);
    const [space, map] = [await picture("space"), await picture("map")];
    await sleep(300);
    assert.deepEqual([await picture("space"), await picture("map")], [space, map]);
  });

  test("375 pixels wide: nothing scrolls sideways, every button is 44 pixels high", async () => {
    await view(375, { height: 700, motion: "reduce" });
    await go();
    await click("#add");
    await click("#repair");
    await ended();
    await run(`document.querySelectorAll("details").forEach((d) => (d.open = true))`);
    assert.equal(await run("innerWidth"), 375);
    assert.ok((await run("document.documentElement.scrollWidth")) <= 375);
    const low = await run(`[...document.querySelectorAll("button, select, input, summary")]
      .filter((e) => e.getBoundingClientRect().height < 44).map((e) => e.id || e.textContent)`);
    assert.deepEqual(low, []);
    const inside = await run(`[...document.querySelectorAll("canvas, table")].every((e) => e.getBoundingClientRect().right <= 375)`);
    assert.ok(inside);
  });

  test("a small phone with very large letters: the numbers in the table stay apart", async () => {
    await view(320, { height: 640, motion: "reduce" });
    await go("#seed=5");
    await run(`document.documentElement.style.fontSize = "24px"; document.body.style.fontFamily = "Verdana, sans-serif"`);
    await click("#repair");
    await ended();
    assert.equal(await filled(), 15);
    assert.ok((await run("document.documentElement.scrollWidth")) <= 320, "the page scrolls sideways");
    const tight = await run(`[...document.querySelectorAll("#tried td")]
      .filter((cell) => cell.scrollWidth > cell.clientWidth).map((cell) => cell.textContent)`);
    assert.deepEqual(tight, []);
  });

  test("dark mode has its own colours, also in the canvas", async () => {
    const colours = () => run(`[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.body).color]`);
    await go();
    assert.deepEqual(await colours(), ["rgb(249, 249, 249)", "rgb(25, 25, 25)"]);
    const light = await picture("map");
    await view(900, { motion: "reduce", scheme: "dark" });
    await until(`getComputedStyle(document.body).backgroundColor === "rgb(11, 11, 11)"`);
    assert.deepEqual(await colours(), ["rgb(11, 11, 11)", "rgb(239, 239, 239)"]);
    await until(`document.getElementById("map").toDataURL() !== ${JSON.stringify(light)}`);
  });

  test("the canvases say what they show, and nothing went wrong on the way", async () => {
    await go();
    await click("#add");
    const label = (id) => run(`document.getElementById("${id}").getAttribute("aria-label")`);
    assert.match(await label("space"), /^3-D picture of 400 points on the roll, joined by 1,\d{3} edges, 1 of them wrong\./);
    assert.match(await label("map"), /^Flat map of the same 400 points\. Do not trust this map\./);
    await send("Page.navigate", { url: "about:blank" });
    assert.deepEqual(errors, []);
  });
});
