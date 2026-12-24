// The calculations of the page, against numpy, scipy and scikit-learn (fixtures.json).
// Run with: node --test web/unroll.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { describe, test } from "node:test";

const require = createRequire(import.meta.url);
const L = require("./unroll.js");
const FIXTURES = JSON.parse(readFileSync(new URL("./fixtures.json", import.meta.url), "utf8"));
const N = 80;

const close = (got, want, tolerance, what) =>
  assert.ok(Math.abs(got - want) <= tolerance, `${what}: ${got} instead of ${want}`);

function edgesOf(list, n = N) {
  const edges = new Uint8Array(n * n);
  for (const [i, j] of list) L.setEdge(edges, n, i, j);
  return edges;
}

/* Each map column may be turned round as a whole. */
function sameMap(map, want, tolerance, what) {
  for (let c = 0; c < 2; c++) {
    const sign = Math.sign(want.reduce((sum, row, i) => sum + row[c] * map[i * 2 + c], 0));
    want.forEach((row, i) => close(sign * map[i * 2 + c], row[c], tolerance, `${what}, point ${i}, column ${c}`));
  }
}

test("fixtures: four shapes, two seeds, 80 points, k = 6 and 10", () => {
  assert.equal(FIXTURES.cases.length, 8);
  assert.deepEqual([...new Set(FIXTURES.cases.map((c) => c.shape))], Object.keys(L.SHAPES));
  for (const c of FIXTURES.cases) assert.deepEqual([c.points.length, c.graphs.map((g) => g.k)], [N, [6, 10]]);
});

test("shapes: points, flat sheet and true ways", () => {
  for (const c of FIXTURES.cases) {
    const placed = c.u.map((u, i) => L.SHAPES[c.shape](u, c.v[i]));
    placed.forEach((p, i) => {
      p.point.forEach((x, k) => close(x, c.clean[i][k], 1e-9, `${c.shape} point ${i}`));
      if (c.flat) p.flat.forEach((x, k) => close(x, c.flat[i][k], 1e-9, `${c.shape} flat ${i}`));
      else assert.equal(p.flat, null);
    });
    FIXTURES.rows.forEach((i, row) =>
      placed.forEach((p, j) => {
        // The arc cosine loses half of the digits near 0.
        if (i !== j) close(L.trueWay(c.shape, placed[i], p), c.truth[row][j], 1e-6, `${c.shape} way ${i} ${j}`);
      }));
  }
});

describe("graphs, ways, maps and planes agree with scikit-learn and numpy", () => {
  for (const c of FIXTURES.cases) {
    test(`${c.shape}, seed ${c.seed}`, () => {
      const points = Float64Array.from(c.points.flat());
      const D = L.distances(points, N);
      for (const g of c.graphs) {
        const what = `${c.shape} ${c.seed}, k ${g.k}`;
        const plain = L.plain(D, N, g.k);
        assert.deepEqual(L.pairs(plain, N), g.plain, `${what}: plain`);
        assert.deepEqual(L.pairs(L.mutual(D, N, g.k), N), g.mutual, `${what}: mutual`);
        const { W } = L.ways(D, plain, N);
        FIXTURES.rows.forEach((i, row) => g.ways[row].forEach((w, j) => close(W[i * N + j], w, 1e-9, `${what}: way ${i} ${j}`)));
        const map = L.flatMap(W, N);
        sameMap(map, g.map, 1e-6, what);
        close(L.misfit(W, map, N), g.misfit, 1e-8, `${what}: misfit`);
        const normal = L.normals(points, D, plain, N);
        g.normals.forEach((want, i) => {
          const along = want.reduce((sum, x, k) => sum + x * normal[i][k], 0);
          close(Math.abs(along), 1, 1e-8, `${what}: normal ${i}`);
        });
        for (const [limit, want] of Object.entries(g.planes)) {
          assert.deepEqual(L.pairs(L.planeCheck(points, D, plain, N, Number(limit)).edges, N), want, `${what}: plane ${limit}`);
        }
      }
    });
  }
});

test("a flat sheet comes back exactly, and the map error ignores scale", () => {
  const shape = L.makeShape("roll", 100, 0, 5);
  const map = L.flatMap(shape.truth, 100);
  assert.ok(L.mapError(map, shape.truth, 100) < 1e-6);
  assert.ok(L.mapError(map.map((x) => 3 * x), shape.truth, 100) < 1e-6);
  assert.ok(L.misfit(shape.truth, map, 100) < 1e-10);
  const squeezed = map.map((x, i) => (i % 2 ? x / 2 : x));
  assert.ok(L.mapError(squeezed, shape.truth, 100) > 0.05);
});

test("distances that are all equal have the largest misfit, as in Python", () => {
  const corners = Float64Array.from([0, 0, 1, 0, 0.5, Math.sqrt(3) / 2]);
  const W = Float64Array.from([0, 1, 1, 1, 0, 1, 1, 1, 0]);
  assert.equal(L.misfit(W, corners, 3), 1);
});

test("traffic is the share of pairs whose way uses the edge (slow count)", () => {
  const n = 60;
  const { points } = L.makeShape("roll", n, 0.3, 2);
  const D = L.distances(points, n);
  const { edges } = L.usualGraph(D, n, 5);
  const { W, traffic } = L.ways(D, edges, n);
  for (const [i, j] of L.pairs(edges, n)) {
    let used = 0;
    for (let a = 0; a < n; a++) {
      for (let b = a + 1; b < n; b++) {
        const over = Math.min(W[a * n + i] + W[j * n + b], W[a * n + j] + W[i * n + b]) + D[i * n + j];
        if (over <= W[a * n + b] + 1e-9) used++;
      }
    }
    close(traffic(i, j), used / ((n * (n - 1)) / 2), 1e-12, `traffic ${i} ${j}`);
  }
});

test("equal points stay joined by their edge of length 0", () => {
  const points = Float64Array.from([0, 0, 0, 0, 0, 0, 1, 0, 0, 2, 0, 0]);
  const D = L.distances(points, 4);
  const marks = L.nearest(D, 4, 1);
  assert.deepEqual([marks[1], marks[4]], [1, 1], "the twin is the nearest, not the point itself");
  const { W } = L.ways(D, L.usualGraph(D, 4, 1).edges, 4);
  assert.equal(W[0 * 4 + 1], 0);
  assert.equal(W[0 * 4 + 3], 2);
});

test("pieces are joined by the first pairs that link two of them, and by no more", () => {
  const points = Float64Array.from([0, 1, 10, 11, 30, 31].flatMap((x) => [x, 0, 0]));
  const D = L.distances(points, 6);
  const edges = L.mutual(D, 6, 1);
  assert.equal(L.pieces(edges, 6).found, 3);
  const { edges: joined, links } = L.joinShortest(D, edges, 6);
  assert.equal(links, 2);
  assert.deepEqual(L.pairs(joined, 6), [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5]]);
});

test("no graph of the repair falls into pieces", () => {
  const shape = L.makeShape("roll", 150, 0.8, 3);
  const D = L.distances(shape.points, 150);
  for (const repair of L.REPAIRS) {
    for (const k of L.NEIGHBOURS) assert.equal(L.pieces(L.repaired(shape, D, k, repair).edges, 150).found, 1, `${k} ${repair}`);
  }
});

test("every link that holds a graph together is counted", () => {
  const n = 60;
  const { points } = L.makeShape("s", n, 0, 1);
  for (let i = n / 2; i < n; i++) points[i * 3 + 1] += 100; // two groups
  const D = L.distances(points, n);
  const shape = { n, points };
  for (const repair of ["plain", "plane 45"]) assert.equal(L.repaired(shape, D, 6, repair).links, 1, repair);
  // A torn sheet: the usual graph is whole, the plane check leaves several pieces.
  const noisy = L.makeShape("roll", 150, 0.8, 3);
  const far = L.distances(noisy.points, 150);
  assert.equal(L.usualGraph(far, 150, 8).links, 0);
  const torn = L.planeCheck(noisy.points, far, L.plain(far, 150, 8), 150, 20);
  assert.ok(torn.links > 0);
  assert.equal(L.repaired(noisy, far, 8, "plane 20").links, torn.links);
});

test("wrong edges: far along the sheet, and longer by more than a usual edge", () => {
  const D = L.distances(Float64Array.from([0, 0.4, 1.4, 2.4].flatMap((x) => [x, 0, 0])), 4);
  const edges = edgesOf([[0, 1], [1, 2], [2, 3], [0, 3]], 4); // the usual length is 1
  const truth = Float64Array.from(D);
  truth[0 * 4 + 3] = truth[3 * 4 + 0] = 20;
  truth[0 * 4 + 1] = truth[1 * 4 + 0] = 1; // twice as far, but not longer by a usual edge
  truth[1 * 4 + 2] = truth[2 * 4 + 1] = 1.9; // not twice as far
  assert.deepEqual(L.wrongEdges(edges, D, truth, 4), [[0, 3]]);
  // Usual is the middle length, 1. The mean would be 1.2, more than the 1.1 of this edge.
  truth[0 * 4 + 1] = truth[1 * 4 + 0] = 1.5;
  assert.deepEqual(L.wrongEdges(edges, D, truth, 4), [[0, 1], [0, 3]]);
});

test("a map is trusted when it fits and no single edge holds it", () => {
  const good = { misfit: L.FITS, links: 0, busiest: L.THREAD }; // both limits are still inside
  assert.ok(L.trusted(good));
  assert.ok(!L.trusted({ ...good, misfit: L.FITS * 1.001 }));
  assert.ok(!L.trusted({ ...good, links: 1 }));
  assert.ok(!L.trusted({ ...good, busiest: L.THREAD * 1.001 }));
});

test("the words on the page name the same limits", () => {
  const words = readFileSync(new URL("./index.html", import.meta.url), "utf8").replace(/\s+/g, " ");
  assert.ok(words.includes(`A map fits up to ${L.FITS}, unless one single edge carries more than ${Math.round(100 * L.THREAD)}% of all ways`));
});

test("the rule: the usual graph if it is trusted, else the best trusted repair, else no change", () => {
  const graph = (misfit, busiest = 0.1) => ({ misfit, links: 0, busiest });
  const [good, best, bad, thread] = [graph(0.004), graph(0.001), graph(0.2), graph(0.0001, 0.9)];
  assert.deepEqual(L.choose(good, best), { answer: "fits", chosen: good });
  assert.deepEqual(L.choose(bad, best), { answer: "repaired", chosen: best });
  assert.deepEqual(L.choose(thread, best), { answer: "repaired", chosen: best });
  assert.deepEqual(L.choose(bad, thread), { answer: "no map", chosen: bad });
  // Trusted ones come first, then the smaller misfit.
  assert.deepEqual([bad, thread, good, best].sort((a, b) => (L.better(a, b) ? -1 : 1)), [best, good, thread, bad]);
  assert.ok(L.better(bad, null));
});

/* The page's own case: 400 points, noise 0.05, 8 neighbours. */
function scene(name, seed) {
  const shape = L.makeShape(name, L.POINTS, 0.05, seed);
  const D = L.distances(shape.points, L.POINTS);
  return { shape, D, now: L.judge(shape, D, L.usualGraph(D, L.POINTS, 8)) };
}

function repair(shape, D, added) {
  const run = L.createRepair(shape, D, added);
  let steps = 0;
  while (!run.done) {
    run.step();
    steps++;
    assert.equal(run.tried.length, steps, "one graph in each step");
  }
  assert.equal(steps, 15);
  return run;
}

describe("the story of the page", () => {
  test("one added wrong edge ruins the map and the repair finds it, on 5 seeds", () => {
    // Five rolls whose graph is right with 8 neighbours (most rolls of 400 points are not).
    for (const seed of [2, 32, 54, 77, 91]) {
      const { shape, D, now } = scene("roll", seed);
      assert.ok(!now.wrong.length && L.trusted(now), `seed ${seed} is not a good roll`);
      const found = L.findWrongEdge(shape, D, now, 8);
      const [i, j] = found.edge;
      const broken = L.judge(shape, D, L.usualGraph(D, L.POINTS, 8, [found.edge]));
      assert.ok(broken.error > 0.2 && broken.misfit > L.FITS, `seed ${seed}: ${broken.error}, ${broken.misfit}`);
      assert.equal(broken.wrong.length, 1);
      // The share that chose the edge is the share it really gets.
      close(L.shareOfNewEdge(now.W, D[i * L.POINTS + j], i, j, L.POINTS), broken.busiestWrong, 0.002, `seed ${seed}: share`);
      const run = repair(shape, D, [found.edge]);
      const chosen = run.chosen;
      assert.equal(run.answer, "repaired");
      assert.equal(chosen.edges[i * L.POINTS + j], 0, `seed ${seed}: the edge is still there`);
      assert.ok(chosen.error < 0.05 && L.trusted(chosen), `seed ${seed}: ${chosen.error}, ${chosen.misfit}, ${chosen.busiest}`);
      // Without links the repair only takes edges away from the usual graph with the same k.
      const { edges: before } = L.usualGraph(D, L.POINTS, chosen.k, [found.edge]);
      assert.equal(run.removed, L.pairs(before, L.POINTS).length - chosen.all.length);
      assert.ok(run.removed >= 1);
      for (const c of run.tried.filter((t) => t.repair === "plain")) assert.ok(c.misfit > L.FITS, "the edge is in every plain graph");
    }
  });

  test("of several wrong edges the busiest one is added", () => {
    const { shape, D, now } = scene("roll", 91);
    const found = L.findWrongEdge(shape, D, now, 8);
    const all = L.wrongEdges(L.plain(D, L.POINTS, found.neighbours), D, shape.truth, L.POINTS);
    const fresh = all.filter(([i, j]) => !now.edges[i * L.POINTS + j]);
    assert.ok(fresh.length > 1, "one candidate only: the test would say nothing");
    const real = fresh.map((edge) => L.judge(shape, D, L.usualGraph(D, L.POINTS, 8, [edge])).busiestWrong);
    assert.deepEqual(found.edge, fresh[real.indexOf(Math.max(...real))]);
  });

  test("the edge to add is a new one", () => {
    const { shape, D, now } = scene("roll", 3);
    assert.ok(now.wrong.length > 1, "no wrong edge yet: the test would say nothing");
    const [i, j] = L.findWrongEdge(shape, D, now, 8).edge;
    assert.equal(now.edges[i * L.POINTS + j], 0);
  });

  test("an S-curve, a bowl and a tube are left alone", () => {
    for (const name of ["s", "bowl", "tube"]) {
      const { shape, D, now } = scene(name, 1);
      const run = repair(shape, D);
      assert.equal(run.answer, name === "s" ? "fits" : "no map", name);
      assert.equal(run.chosen.repair, "plain", name);
      assert.equal(run.removed, 0, name);
      assert.equal(now.wrong.length, 0, name);
      if (name !== "s") assert.equal(L.findWrongEdge(shape, D, now, 8), null, `${name} has no wrong edge to add`);
    }
  });

  test("a good roll is left alone, although a repair would have a smaller misfit", () => {
    const { shape, D, now } = scene("roll", 2);
    const run = repair(shape, D);
    assert.equal(run.answer, "fits");
    assert.deepEqual(run.chosen.all, now.all);
    assert.ok(Math.min(...run.tried.map((t) => t.misfit)) < now.misfit / 2, "no better repair: the test would say nothing");
  });

  test("the same seed gives the same page, another seed another one", () => {
    const one = scene("roll", 3).now;
    const two = scene("roll", 3).now;
    assert.deepEqual(one.all, two.all);
    assert.deepEqual(one.map, two.map);
    assert.notDeepEqual(one.all, scene("roll", 4).now.all);
    const quiet = L.makeShape("roll", 50, 0, 3);
    const noisy = L.makeShape("roll", 50, 1, 3);
    assert.deepEqual(noisy.truth, quiet.truth, "noise moves the points, not the truth");
    assert.notDeepEqual(noisy.points, quiet.points);
  });
});

test("fit turns and mirrors a map back onto the old one", () => {
  const random = L.makeRandom(1);
  const old = Float64Array.from({ length: 40 }, () => random());
  const [cos, sin] = [Math.cos(2), Math.sin(2)];
  for (const mirror of [1, -1]) {
    const moved = Float64Array.from(old);
    for (let i = 0; i < 20; i++) {
      const x = old[2 * i];
      const y = mirror * old[2 * i + 1];
      moved[2 * i] = cos * x - sin * y + 5;
      moved[2 * i + 1] = sin * x + cos * y - 3;
    }
    const back = L.fit(moved, old, 20);
    const mean = [0, 1].map((c) => old.reduce((sum, x, i) => (i % 2 === c ? sum + x / 20 : sum), 0));
    back.forEach((x, i) => close(x, old[i] - mean[i % 2], 1e-9, `mirror ${mirror}, ${i}`));
  }
});
