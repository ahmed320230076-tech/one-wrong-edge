/* All calculations of the page, without any page access.
   A classic script in the browser (global Unroll), a CommonJS module in Node.

   The words: points, edges, ways (shortest paths along edges), map (the flat picture).
   Matrices are flat arrays of n * n numbers: entry (i, j) is at i * n + j.

   The idea: join each point to its nearest neighbours, measure the ways along these edges and
   draw a flat map with the same distances (this is Isomap; the ways are "geodesics" there).
   Misfit = 1 - r^2 between the ways and the distances on the map. It needs no truth. */
(function () {
  "use strict";

  const POINTS = 400;
  // The same limits as in the Python package.
  const FITS = 0.006; // a map fits when its misfit is at most this
  const THREAD = 0.25; // it hangs by a thread when one edge carries a larger share of all ways
  const NEIGHBOURS = [8, 12, 20]; // tried by the repair
  const LIMITS = [45, 30, 20]; // degrees, the plane checks of the repair
  const REPAIRS = ["plain", "mutual", ...LIMITS.map((limit) => `plane ${limit}`)];
  const MOST_NEIGHBOURS = 30;

  /* ---------- random numbers ---------- */

  /* mulberry32: small, fast and the same everywhere. Seed and stream are mixed first,
     because neighbouring start states would give related sequences. */
  function makeRandom(seed, stream = 0) {
    let state = Math.imul((seed >>> 0) ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul(stream + 1, 0xc2b2ae35);
    state = Math.imul(state ^ (state >>> 16), 0x2545f491);
    return function random() {
      state = (state + 0x6d2b79f5) | 0;
      let t = Math.imul(state ^ (state >>> 15), state | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* Box-Muller: two even numbers give one number with a normal distribution. */
  function normal(random) {
    return Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
  }

  /* ---------- shapes ---------- */

  /* A shape places a point from two even numbers u and v in [0, 1).
     flat = where the point lies on the unrolled sheet (null: there is no flat sheet). */
  const SHAPES = {
    roll(u, v) {
      const t = 1.5 * Math.PI * (1 + 2 * u);
      const along = (t * Math.sqrt(1 + t * t) + Math.asinh(t)) / 2; // length along the spiral
      return { point: [t * Math.cos(t), 21 * v, t * Math.sin(t)], flat: [along, 21 * v], color: along };
    },
    s(u, v) {
      const a = 3 * Math.PI * (u - 0.5);
      return { point: [5 * Math.sin(a), 10 * v, 5 * Math.sign(a) * (Math.cos(a) - 1)], flat: [5 * a, 10 * v], color: 5 * a };
    },
    bowl(u, v) {
      // An even height gives an even spread over the surface of a ball.
      const side = Math.sqrt(1 - u * u);
      const turn = 2 * Math.PI * v;
      return { point: [10 * side * Math.cos(turn), -10 * u, 10 * side * Math.sin(turn)], flat: null, color: -u };
    },
    tube(u, v) {
      const turn = 2 * Math.PI * u;
      return { point: [5 * Math.cos(turn), 20 * v, 5 * Math.sin(turn)], flat: null, color: v };
    },
  };

  /* The way between two points on the true shape, before any noise. */
  function trueWay(name, a, b) {
    if (a.flat) return Math.hypot(a.flat[0] - b.flat[0], a.flat[1] - b.flat[1]);
    const [x, y, z] = a.point;
    const [p, q, r] = b.point;
    if (name === "bowl") return 10 * Math.acos(Math.max(-1, Math.min(1, (x * p + y * q + z * r) / 100)));
    const turn = Math.abs(Math.atan2(z, x) - Math.atan2(r, p));
    return Math.hypot(5 * Math.min(turn, 2 * Math.PI - turn), y - q);
  }

  /* n points of a shape. u and v are drawn before the noise, so more noise moves
     the same points further. The truth belongs to the points without noise. */
  function makeShape(name, n, noise, seed) {
    const random = makeRandom(seed, 1);
    const placed = Array.from({ length: n }, () => SHAPES[name](random(), random()));
    const shake = makeRandom(seed, 2);
    const points = new Float64Array(n * 3);
    const flat = placed[0].flat ? new Float64Array(n * 2) : null;
    const truth = new Float64Array(n * n);
    for (let i = 0; i < n; i++) {
      for (let c = 0; c < 3; c++) points[i * 3 + c] = placed[i].point[c] + noise * normal(shake);
      if (flat) flat.set(placed[i].flat, i * 2);
      for (let j = 0; j < i; j++) truth[i * n + j] = truth[j * n + i] = trueWay(name, placed[i], placed[j]);
    }
    return { name, n, points, flat, truth, color: placed.map((p) => p.color) };
  }

  /* ---------- graphs ---------- */

  function distances(points, n) {
    const D = new Float64Array(n * n);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < i; j++) {
        let sum = 0;
        for (let c = 0; c < 3; c++) sum += (points[i * 3 + c] - points[j * 3 + c]) ** 2;
        D[i * n + j] = D[j * n + i] = Math.sqrt(sum);
      }
    }
    return D;
  }

  /* For every point the other points, nearest first; ties go to the smaller index.
     Every graph starts from this order, so it is sorted once for each distance matrix. */
  const sorted = new WeakMap();
  function neighbourOrder(D, n) {
    if (!sorted.has(D)) {
      const all = Array.from({ length: n }, (_, j) => j);
      sorted.set(D, all.map((i) => all.filter((j) => j !== i).sort((a, b) => D[i * n + a] - D[i * n + b] || a - b)));
    }
    return sorted.get(D);
  }

  /* Row i marks the k nearest of point i, never the point itself. */
  function nearest(D, n, k) {
    const marks = new Uint8Array(n * n);
    neighbourOrder(D, n).forEach((order, i) => {
      for (const j of order.slice(0, k)) marks[i * n + j] = 1;
    });
    return marks;
  }

  /* plain: one end chose the other; mutual: both did. */
  function graph(D, n, k, mutual) {
    const marks = nearest(D, n, k);
    const edges = new Uint8Array(n * n);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) {
        const a = marks[i * n + j];
        const b = marks[j * n + i];
        edges[i * n + j] = mutual ? a & b : a | b;
      }
    }
    return edges;
  }

  const plain = (D, n, k) => graph(D, n, k, false);
  const mutual = (D, n, k) => graph(D, n, k, true);

  function pairs(edges, n) {
    const list = [];
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) if (edges[i * n + j]) list.push([i, j]);
    return list;
  }

  const count = (edges, n) => pairs(edges, n).length;

  function setEdge(edges, n, i, j, value = 1) {
    edges[i * n + j] = edges[j * n + i] = value;
  }

  /* A label for each point: equal labels mean that edges lead from one to the other. */
  function pieces(edges, n) {
    const label = new Int32Array(n).fill(-1);
    let found = 0;
    for (let start = 0; start < n; start++) {
      if (label[start] >= 0) continue;
      const open = [start];
      label[start] = found;
      while (open.length) {
        const i = open.pop();
        for (let j = 0; j < n; j++) {
          if (edges[i * n + j] && label[j] < 0) {
            label[j] = found;
            open.push(j);
          }
        }
      }
      found++;
    }
    return { label, found };
  }

  /* While there is more than one piece, add the first pair of `order` that links two pieces.
     Returns the new edges and how many links were needed. */
  function join(edges, n, order) {
    const joined = edges.slice();
    const { label, found } = pieces(edges, n);
    const parent = Array.from({ length: found }, (_, i) => i);
    const root = (i) => (parent[i] === i ? i : (parent[i] = root(parent[i])));
    let links = 0;
    for (const [i, j] of order) {
      if (links === found - 1) break;
      const a = root(label[i]);
      const b = root(label[j]);
      if (a === b) continue;
      parent[a] = b;
      setEdge(joined, n, i, j);
      links++;
    }
    return { edges: joined, links };
  }

  /* A graph in pieces has no way between the pieces: link them by their shortest pairs. */
  function joinShortest(D, edges, n) {
    if (pieces(edges, n).found === 1) return { edges, links: 0 };
    const all = [];
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) all.push([i, j]);
    all.sort((a, b) => D[a[0] * n + a[1]] - D[b[0] * n + b[1]]);
    return join(edges, n, all);
  }

  /* ---------- shortest ways ---------- */

  /* A binary heap of [way so far, point]: the shortest comes out first. */
  function push(heap, item) {
    let at = heap.length;
    while (at > 0) {
      const up = (at - 1) >> 1;
      if (heap[up][0] <= item[0]) break;
      heap[at] = heap[up]; // the longer one moves down
      at = up;
    }
    heap[at] = item;
  }

  function pop(heap) {
    const first = heap[0];
    const last = heap.pop();
    if (!heap.length) return first;
    let at = 0;
    while (2 * at + 1 < heap.length) {
      let down = 2 * at + 1;
      if (down + 1 < heap.length && heap[down + 1][0] < heap[down][0]) down++; // the shorter of the two below
      if (heap[down][0] >= last[0]) break;
      heap[at] = heap[down];
      at = down;
    }
    heap[at] = last;
    return first;
  }

  /* Dijkstra from every point. traffic(i, j) = share of all pairs whose shortest way uses that edge. */
  function ways(D, edges, n) {
    const near = Array.from({ length: n }, (_, i) => {
      const list = [];
      for (let j = 0; j < n; j++) if (edges[i * n + j]) list.push(j);
      return list;
    });
    const W = new Float64Array(n * n).fill(Infinity);
    const used = new Float64Array(n * n);
    const before = new Int32Array(n);
    const behind = new Float64Array(n); // points whose way runs through this one, itself included
    for (let source = 0; source < n; source++) {
      const row = source * n;
      const done = [];
      const seen = new Uint8Array(n);
      const heap = [[0, source]];
      W[row + source] = 0;
      while (heap.length) {
        const [length, i] = pop(heap);
        if (seen[i]) continue;
        seen[i] = 1;
        done.push(i);
        for (const j of near[i]) {
          const longer = length + D[i * n + j];
          if (longer < W[row + j]) {
            W[row + j] = longer;
            before[j] = i;
            push(heap, [longer, j]);
          }
        }
      }
      // From the far end back: each edge carries all the points behind it.
      behind.fill(1);
      for (let at = done.length - 1; at > 0; at--) {
        const j = done[at];
        const i = before[j];
        behind[i] += behind[j];
        used[i * n + j] += behind[j];
      }
    }
    // Every pair was counted from both of its ends, hence n (n - 1) and not half of it.
    const traffic = (i, j) => (used[i * n + j] + used[j * n + i]) / (n * (n - 1));
    return { W, traffic };
  }

  /* ---------- small symmetric matrices ---------- */

  /* Jacobi: turn two axes at a time until only the diagonal is left. Each turn makes one entry
     beside the diagonal zero. It spoils others a little, but after a few sweeps all are zero.
     Returns values (largest first) and vectors (vectors[k] belongs to values[k]). */
  function eigen(matrix, size) {
    const a = Float64Array.from(matrix);
    const v = new Float64Array(size * size);
    for (let i = 0; i < size; i++) v[i * size + i] = 1;
    // Turns the entries p and q of m by the angle with cosine c and sine s.
    const turn = (m, p, q, c, s) => {
      const x = m[p];
      const y = m[q];
      m[p] = c * x - s * y;
      m[q] = s * x + c * y;
    };
    for (let sweep = 0; sweep < 50; sweep++) {
      let off = 0;
      for (let p = 0; p < size; p++) for (let q = p + 1; q < size; q++) off += Math.abs(a[p * size + q]);
      if (off === 0) break;
      for (let p = 0; p < size; p++) {
        for (let q = p + 1; q < size; q++) {
          if (a[p * size + q] === 0) continue;
          // t is the tangent of the angle that makes entry (p, q) zero, the smaller of the two that do.
          const theta = (a[q * size + q] - a[p * size + p]) / (2 * a[p * size + q]);
          const t = (Math.sign(theta) || 1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
          const c = 1 / Math.sqrt(t * t + 1);
          const s = t * c;
          for (let i = 0; i < size; i++) turn(a, i * size + p, i * size + q, c, s);
          for (let i = 0; i < size; i++) turn(a, p * size + i, q * size + i, c, s);
          for (let i = 0; i < size; i++) turn(v, i * size + p, i * size + q, c, s);
        }
      }
    }
    const order = Array.from({ length: size }, (_, i) => i).sort((i, j) => a[j * size + j] - a[i * size + i]);
    return {
      values: order.map((i) => a[i * size + i]),
      vectors: order.map((i) => Array.from({ length: size }, (_, r) => v[r * size + i])),
    };
  }

  /* ---------- local planes ---------- */

  /* The plane at a point holds the directions to its neighbours as well as a plane can.
     Its normal is the direction they use least: the smallest eigenvector. */
  function planeNormal(points, i, near) {
    const sum = new Float64Array(9);
    for (const j of near) {
      const d = [0, 1, 2].map((c) => points[j * 3 + c] - points[i * 3 + c]);
      const length = Math.hypot(...d);
      if (length === 0) continue;
      for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) sum[a * 3 + b] += (d[a] * d[b]) / (length * length);
    }
    return eigen(sum, 3).vectors[2];
  }

  /* The normals at all points from their neighbours in the edges. An equal point has no direction. */
  function normals(points, D, edges, n) {
    return Array.from({ length: n }, (_, i) => {
      let near = [];
      for (let j = 0; j < n; j++) if (edges[i * n + j] && D[i * n + j] > 0) near.push(j);
      // Two directions do not fix a plane well: then take the three nearest points.
      if (near.length < 3) {
        near = Array.from({ length: n }, (_, j) => j).filter((j) => D[i * n + j] > 0);
        near.sort((a, b) => D[i * n + a] - D[i * n + b] || a - b);
        near = near.slice(0, 3);
      }
      return planeNormal(points, i, near);
    });
  }

  /* Sine of the angle between the edge and the plane, the worse of its two ends. */
  function steepness(points, normal, i, j) {
    const d = [0, 1, 2].map((c) => points[j * 3 + c] - points[i * 3 + c]);
    const length = Math.hypot(...d) || 1;
    const out = (m) => Math.abs(d[0] * m[0] + d[1] * m[1] + d[2] * m[2]) / length;
    return Math.max(out(normal[i]), out(normal[j]));
  }

  /* The edges that at least one end counts among its `most` shortest. */
  function shortest(D, edges, n, most) {
    const out = new Uint8Array(n * n);
    for (let i = 0; i < n; i++) {
      const near = [];
      for (let j = 0; j < n; j++) if (edges[i * n + j]) near.push(j);
      near.sort((a, b) => D[i * n + a] - D[i * n + b] || a - b);
      for (const j of near.slice(0, most)) setEdge(out, n, i, j);
    }
    return out;
  }

  /* Keep the edges that stay near the plane at both ends. Three rounds, because wrong edges
     bend the first planes. Loose pieces are joined by the least steep removed edges. */
  function planeCheck(points, D, edges, n, limit, rounds = 3, first = 8) {
    const all = pairs(edges, n);
    const most = Math.sin((limit * Math.PI) / 180);
    // The first planes come from the nearest edges only: they are the least often wrong.
    let kept = shortest(D, edges, n, first);
    let steep;
    for (let round = 0; round < rounds; round++) {
      const normal = normals(points, D, kept, n);
      steep = all.map(([i, j]) => steepness(points, normal, i, j));
      kept = new Uint8Array(n * n);
      all.forEach(([i, j], e) => steep[e] <= most && setEdge(kept, n, i, j));
    }
    const removed = all.map(([i, j], e) => [i, j, steep[e]]).filter(([i, j]) => !kept[i * n + j]);
    removed.sort((a, b) => a[2] - b[2]);
    return join(kept, n, removed);
  }

  /* ---------- the map ---------- */

  /* Classical scaling: the two largest eigenpairs of B = -1/2 J W^2 J. A block of six vectors is
     multiplied by B again and again and made perpendicular; a small eigenproblem inside the
     block picks the best two. It stops when B v = value v holds for both. */
  function flatMap(W, n) {
    const B = centred(W, n);
    const size = Math.min(6, n);
    const random = makeRandom(1, 3);
    let Q = orthonormal(Array.from({ length: size }, () => Float64Array.from({ length: n }, () => random() - 0.5)));
    let values;
    let V;
    for (let round = 0; round < 500; round++) {
      const Z = Q.map((q) => times(B, q, n));
      const H = new Float64Array(size * size);
      for (let a = 0; a < size; a++) for (let b = 0; b < size; b++) H[a * size + b] = (dot(Q[a], Z[b]) + dot(Q[b], Z[a])) / 2;
      const small = eigen(H, size);
      values = small.values;
      V = [0, 1].map((k) => mix(Q, small.vectors[k]));
      // The rest: how far B v is from value v.
      const rest = [0, 1].map((k) => {
        const BV = mix(Z, small.vectors[k]);
        return Math.hypot(...BV.map((x, i) => x - values[k] * V[k][i]));
      });
      if (Math.max(...rest) <= 1e-9 * Math.abs(values[0])) break;
      Q = orthonormal(Z);
    }
    const map = new Float64Array(n * 2);
    for (let k = 0; k < 2; k++) {
      // The sign of an eigenvector is arbitrary: make the largest entry positive.
      const largest = V[k].reduce((a, b) => (Math.abs(b) > Math.abs(a) ? b : a));
      const scale = Math.sqrt(Math.max(values[k], 0)) * (largest < 0 ? -1 : 1);
      for (let i = 0; i < n; i++) map[i * 2 + k] = V[k][i] * scale;
    }
    return map;
  }

  /* Square the ways, take away the mean of every row and column, halve and turn the sign. */
  function centred(W, n) {
    const B = Float64Array.from(W, (w) => w * w);
    const mean = new Float64Array(n);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) mean[i] += B[i * n + j] / n;
    const total = mean.reduce((a, b) => a + b, 0) / n;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) B[i * n + j] = -0.5 * (B[i * n + j] - mean[i] - mean[j] + total);
    return B;
  }

  function dot(a, b) {
    let sum = 0;
    for (let i = 0; i < a.length; i++) sum += a[i] * b[i];
    return sum;
  }

  function times(B, q, n) {
    const out = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      let sum = 0;
      for (let j = 0; j < n; j++) sum += B[i * n + j] * q[j];
      out[i] = sum;
    }
    return out;
  }

  const mix = (vectors, weights) => vectors[0].map((_, i) => vectors.reduce((sum, v, k) => sum + weights[k] * v[i], 0));

  /* Gram-Schmidt, twice over: once is not exact enough for vectors that lie close together. */
  function orthonormal(vectors) {
    const out = [];
    for (const vector of vectors) {
      const v = Float64Array.from(vector);
      for (let pass = 0; pass < 2; pass++) {
        for (const u of out) {
          const part = dot(u, v);
          for (let i = 0; i < v.length; i++) v[i] -= part * u[i];
        }
      }
      const length = Math.sqrt(dot(v, v)) || 1;
      out.push(v.map((x) => x / length));
    }
    return out;
  }

  /* ---------- judging a map and a graph ---------- */

  const pairDistance = (map, i, j) => Math.hypot(map[i * 2] - map[j * 2], map[i * 2 + 1] - map[j * 2 + 1]);

  /* 1 - r^2 between the ways and the map distances, over all pairs. */
  function misfit(W, map, n) {
    let sx = 0;
    let sy = 0;
    let sxx = 0;
    let syy = 0;
    let sxy = 0;
    const m = (n * (n - 1)) / 2;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < i; j++) {
        const x = W[i * n + j];
        const y = pairDistance(map, i, j);
        sx += x;
        sy += y;
        sxx += x * x;
        syy += y * y;
        sxy += x * y;
      }
    }
    const r = (sxy - (sx * sy) / m) / Math.sqrt((sxx - (sx * sx) / m) * (syy - (sy * sy) / m));
    return Number.isFinite(r) ? 1 - r * r : 1; // all distances equal: there is nothing to compare
  }

  /* The notebook's unfolding error: scale the map as well as possible, then compare with the truth. */
  function mapError(map, truth, n) {
    let dt = 0;
    let mm = 0;
    let tt = 0;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < i; j++) {
        const d = pairDistance(map, i, j);
        const t = truth[i * n + j];
        dt += d * t;
        mm += d * d;
        tt += t * t;
      }
    }
    // With the best scale dt / mm the squared error is tt - dt^2 / mm.
    return Math.sqrt(Math.max(0, tt - (dt * dt) / mm) / tt);
  }

  /* Wrong: the true way is more than twice the edge AND longer than it by more than a usual edge,
     so that short edges between two noisy points of one layer do not count. */
  function wrongEdges(edges, D, truth, n) {
    const all = pairs(edges, n);
    const lengths = all.map(([i, j]) => D[i * n + j]).sort((a, b) => a - b);
    const half = lengths.length >> 1;
    const usual = lengths.length % 2 ? lengths[half] : (lengths[half - 1] + lengths[half]) / 2;
    return all.filter(([i, j]) => truth[i * n + j] > 2 * D[i * n + j] && truth[i * n + j] - D[i * n + j] > usual);
  }

  /* Everything the page shows about one graph. links: edges that only hold its pieces together. */
  function judge(shape, D, { edges, links }) {
    const n = shape.n;
    const { W, traffic } = ways(D, edges, n);
    const map = flatMap(W, n);
    const all = pairs(edges, n);
    const wrong = wrongEdges(edges, D, shape.truth, n);
    const busiest = (list) => list.reduce((most, [i, j]) => Math.max(most, traffic(i, j)), 0);
    return {
      edges, links, W, map, all, wrong,
      misfit: misfit(W, map, n),
      error: shape.flat ? mapError(map, shape.truth, n) : null,
      busiest: busiest(all),
      busiestWrong: busiest(wrong),
    };
  }

  /* The plain graph with k neighbours and the edges that were added by hand. */
  function plainAnd(D, n, k, added) {
    const edges = plain(D, n, k);
    for (const [i, j] of added) setEdge(edges, n, i, j);
    return edges;
  }

  /* The same in one piece. This and repaired() return { edges, links }. */
  const usualGraph = (D, n, k, added = []) => joinShortest(D, plainAnd(D, n, k, added), n);

  /* One of the graphs of the repair. */
  function repaired(shape, D, k, repair, added = []) {
    const n = shape.n;
    if (repair === "plain") return usualGraph(D, n, k, added);
    if (repair === "mutual") return joinShortest(D, mutual(D, n, k), n);
    const limit = Number(repair.split(" ")[1]);
    const checked = planeCheck(shape.points, D, plainAnd(D, n, k, added), n, limit);
    const whole = joinShortest(D, checked.edges, n); // pieces that were apart from the start
    return { edges: whole.edges, links: checked.links + whole.links };
  }

  /* The share of all pairs whose way would run over one new edge (i, j). */
  function shareOfNewEdge(W, length, i, j, n) {
    let used = 0;
    for (let a = 0; a < n; a++) {
      for (let b = 0; b < a; b++) {
        const over = Math.min(W[a * n + i] + W[j * n + b], W[a * n + j] + W[i * n + b]) + length;
        if (over < W[a * n + b]) used++;
      }
    }
    return used / ((n * (n - 1)) / 2);
  }

  /* A real wrong edge: one that the plain graph with more neighbours would make and that is
     not there yet. Of several, the one that most ways would use. null: there is none. */
  function findWrongEdge(shape, D, now, k) {
    const n = shape.n;
    for (let more = k + 1; more <= MOST_NEIGHBOURS; more++) {
      const fresh = wrongEdges(plain(D, n, more), D, shape.truth, n).filter(([i, j]) => !now.edges[i * n + j]);
      if (!fresh.length) continue;
      const shares = fresh.map(([i, j]) => shareOfNewEdge(now.W, D[i * n + j], i, j, n));
      const best = shares.indexOf(Math.max(...shares));
      return { edge: fresh[best], neighbours: more };
    }
    return null;
  }

  /* ---------- the repair ---------- */

  /* The map fits, and no single edge decides what it looks like. */
  function trusted(graph) {
    return graph.misfit <= FITS && graph.links === 0 && graph.busiest <= THREAD;
  }

  /* Maps that can be trusted come first, then the smaller misfit. */
  function better(a, b) {
    if (!b) return true;
    return trusted(a) === trusted(b) ? a.misfit < b.misfit : trusted(a);
  }

  /* The usual graph stays when its map can be trusted. If not, the best repaired graph whose map
     can be trusted is taken. If there is none, nothing is changed. */
  function choose(usual, mended) {
    if (trusted(usual)) return { answer: "fits", chosen: usual };
    if (trusted(mended)) return { answer: "repaired", chosen: mended };
    return { answer: "no map", chosen: usual };
  }

  /* Tries the 15 graphs one at a time: step() does the next one, so that the page can draw in between. */
  function createRepair(shape, D, added = []) {
    const n = shape.n;
    const todo = NEIGHBOURS.flatMap((k) => REPAIRS.map((repair) => ({ k, repair })));
    const run = { tried: [], done: false, answer: "", chosen: null, removed: 0 };
    let usual = null;
    let mended = null;
    run.step = () => {
      if (run.done) return;
      const { k, repair } = todo[run.tried.length];
      const candidate = { k, repair, ...judge(shape, D, repaired(shape, D, k, repair, added)) };
      run.tried.push({ k, repair, misfit: candidate.misfit, trusted: trusted(candidate) });
      if (repair === "plain" && better(candidate, usual)) usual = candidate;
      if (repair !== "plain" && better(candidate, mended)) mended = candidate;
      if (run.tried.length < todo.length) return;
      run.done = true;
      Object.assign(run, choose(usual, mended));
      const before = usualGraph(D, n, run.chosen.k, added).edges;
      run.removed = pairs(before, n).filter(([i, j]) => !run.chosen.edges[i * n + j]).length;
    };
    return run;
  }

  /* ---------- fitting one map to another ---------- */

  function centre(map, n) {
    const out = Float64Array.from(map);
    for (let c = 0; c < 2; c++) {
      let mean = 0;
      for (let i = 0; i < n; i++) mean += out[i * 2 + c] / n;
      for (let i = 0; i < n; i++) out[i * 2 + c] -= mean;
    }
    return out;
  }

  /* Turn (and mirror, if that is better) the new map so that each point lands as near as it
     can to where it was (Procrustes). Distances on the map do not change. */
  function fit(map, old, n) {
    const a = centre(map, n);
    const b = centre(old, n);
    let best;
    for (const mirror of [1, -1]) {
      let along = 0;
      let across = 0;
      for (let i = 0; i < n; i++) {
        const x = a[i * 2];
        const y = mirror * a[i * 2 + 1];
        along += x * b[i * 2] + y * b[i * 2 + 1];
        across += x * b[i * 2 + 1] - y * b[i * 2];
      }
      const score = Math.hypot(along, across);
      if (!best || score > best.score) best = { score, mirror, angle: Math.atan2(across, along) };
    }
    const cos = Math.cos(best.angle);
    const sin = Math.sin(best.angle);
    const out = new Float64Array(n * 2);
    for (let i = 0; i < n; i++) {
      const x = a[i * 2];
      const y = best.mirror * a[i * 2 + 1];
      out[i * 2] = cos * x - sin * y;
      out[i * 2 + 1] = sin * x + cos * y;
    }
    return out;
  }

  const Unroll = {
    POINTS, FITS, THREAD, NEIGHBOURS, LIMITS, REPAIRS, MOST_NEIGHBOURS,
    makeRandom, normal, SHAPES, trueWay, makeShape, distances,
    nearest, plain, mutual, pairs, count, setEdge, pieces, join, joinShortest, ways,
    eigen, planeNormal, normals, steepness, planeCheck,
    flatMap, misfit, mapError, wrongEdges, judge, usualGraph, repaired, shareOfNewEdge,
    findWrongEdge, trusted, better, choose, createRepair, fit,
  };
  if (typeof module === "object" && module.exports) module.exports = Unroll;
  else globalThis.Unroll = Unroll;
})();
