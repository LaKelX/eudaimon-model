/* Eudaimon · The Gamma Ecology — evolutionary market engine with an endogenous dealer-gamma (GEX) channel.
 *
 * Two evolving populations (Brock–Hommes discrete-choice switching on memory-weighted fitness, with mutation):
 *   SPOT pool    : fundamentalists · trend chasers · contrarians · noise
 *   OPTION pool  : put hedgers (buy puts) · call speculators (buy short-dated calls) · overwriters (sell calls) · vol sellers (sell puts)
 * Option customers' trades accumulate into an open-interest book. Dealers take the other side and delta-hedge:
 * hedge flow = −GEX$ · r, so long dealer gamma damps moves and short dealer gamma amplifies them.
 * Effective feedback G = GEX$ / depth; |G| → 1 on the short side is the instability edge.
 * Runs in the browser (window.GammaEcology) and in Node (module.exports) for testing.
 */
(function (root) {
  "use strict";
  const SQ2PI = Math.sqrt(2 * Math.PI), DT = 1 / 8760; // one step = one hour

  function rng(seed) { let a = seed >>> 0 || 1; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const gauss = r => { let u = 0, v = 0; while (!u) u = r(); while (!v) v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
  const tanh = Math.tanh, clamp = (x, a, b) => Math.max(a, Math.min(b, x));

  const SPOT = ["Fundamentalists", "Trend chasers", "Contrarians", "Noise"];
  const OPT = ["Put hedgers", "Call speculators", "Overwriters", "Vol sellers"];
  // customer sign (+ long, − short), call/put, strike offset (fraction of spot), tenor range in hours
  const OPT_SPEC = [
    { cp: "P", sign: +1, k: [-0.06, -0.005], ten: [72, 504] },
    { cp: "C", sign: +1, k: [0.0, 0.05], ten: [24, 168] },
    { cp: "C", sign: -1, k: [0.03, 0.10], ten: [168, 720] },
    { cp: "P", sign: -1, k: [-0.09, -0.03], ten: [168, 720] },
  ];

  const DEFAULTS = {
    seed: 7, S0: 100, beta: 3.0, memory: 0.97, mutation: 0.04,
    lambda: 0.55,      // % price impact per unit of net spot demand
    noise: 0.45,       // % idiosyncratic hourly noise
    hedge: 1.0,        // dealer hedge intensity (0 = dealers don't hedge)
    depth: 1.0,        // market depth multiplier (higher = gamma matters less)
    flow: 1.0,         // option flow multiplier
    ivLR: 0.55,        // long-run implied vol (annual)
    skew: 1.2,
    fundVol: 0.25,     // % hourly drift of fundamental value
    jumpP: 0.004, jumpSize: 6,
    bias: [0, 0, 0, 0], optBias: [0, 0, 0, 0], // preset tilts on initial fitness
  };

  function gammaBS(S, K, T, iv) {
    const t = Math.max(T, 1 / 8760), sd = iv * Math.sqrt(t), d1 = (Math.log(S / K) + 0.5 * sd * sd) / sd;
    return Math.exp(-0.5 * d1 * d1) / (SQ2PI * S * sd);
  }

  function create(opts) {
    const P = Object.assign({}, DEFAULTS, opts || {});
    const R = rng(P.seed);
    const grid = niceStep(P.S0 * 0.01);
    const s = {
      P, R, t: 0, S: P.S0, F: P.S0, grid,
      rPrev: 0, mom: 0, rv2: Math.pow(P.ivLR * Math.sqrt(DT) * 100, 2),
      U: P.bias.slice(), Uo: P.optBias.slice(),
      n: [0.25, 0.25, 0.25, 0.25], m: [0.25, 0.25, 0.25, 0.25],
      d: [0, 0, 0, 0], book: new Map(), G: 0, GEX: 0, k: 0, iv: P.ivLR, demandPrem: 0,
      hist: { S: [], F: [], G: [], n: [], m: [], r: [], flip: [], iv: [] },
      depthK: null, flowBase: null,
    };
    softmaxInto(s.n, s.U, P.beta, P.mutation); softmaxInto(s.m, s.Uo, P.beta, P.mutation);
    if (P.seedBook) seedFromBook(s, P.seedBook); else warmBook(s);
    return s;
  }

  function niceStep(x) { const p = Math.pow(10, Math.floor(Math.log10(x))), f = x / p; return (f < 1.5 ? 1 : f < 3.5 ? 2.5 : f < 7.5 ? 5 : 10) * p; }
  function softmaxInto(out, U, beta, mu) {
    const mx = Math.max(...U); let z = 0; const e = U.map(u => { const v = Math.exp(beta * (u - mx)); z += v; return v; });
    for (let i = 0; i < out.length; i++) out[i] = (1 - mu) * e[i] / z + mu / out.length;
  }

  function addOpt(s, cp, K, expStep, q) {
    const key = cp + "|" + K + "|" + expStep, o = s.book.get(key);
    if (o) o.q += q; else s.book.set(key, { cp, K, exp: expStep, q });
  }

  function trade(s, i, qty) {
    const sp = OPT_SPEC[i], R = s.R;
    const K = Math.max(s.grid, Math.round(s.S * (1 + sp.k[0] + R() * (sp.k[1] - sp.k[0])) / s.grid) * s.grid);
    const ten = sp.ten[0] + R() * (sp.ten[1] - sp.ten[0]);
    const exp = Math.ceil((s.t + ten) / 24) * 24 + 8; // daily expiries at 08:00
    addOpt(s, sp.cp, K, exp, sp.sign * qty);
  }

  function warmBook(s) {
    // calibrate units: 1 contract = 1 unit of underlying; depth so a balanced book sits near |G| ≈ 0.3
    s.flowBase = 40 * s.P.flow;
    s.depthK = 320 * s.P.depth; // depth per unit of price (dollar depth scales with price)
    for (let k = 0; k < 400; k++) { s.t -= 1; for (let i = 0; i < 4; i++) trade(s, i, s.flowBase * s.m[i] * 0.4); }
    s.t = 0;
    for (const [key, o] of s.book) if (o.exp <= 0) s.book.delete(key);
  }

  function seedFromBook(s, opts) {
    // opts: [{K, cp, oi, hours}] from live Deribit; standard dealer convention: customers long puts, short calls
    let tot = 0;
    for (const o of opts) { addOpt(s, o.cp, o.K, s.t + Math.max(1, Math.round(o.hours)), (o.cp === "P" ? 1 : -1) * o.oi); tot += o.oi; }
    s.flowBase = tot * 0.004 * s.P.flow;
    const g = gexTotal(s, s.S);
    s.depthK = Math.max(Math.abs(g) / 0.45, 1) / s.S * s.P.depth;
  }

  function inject(s, opts) { // replace the book with a live snapshot at the current simulated time
    s.book.clear(); seedFromBook(s, opts); s.liveAt = s.t;
    s.GEX = gexTotal(s, s.S); s.G = s.GEX / (s.depthK * s.S);
  }

  function ivFor(s, K, S) { return Math.max(0.05, s.iv * (1 + s.P.skew * Math.max(0, Math.log(S / K)) * 3)); }

  function gexTotal(s, x) { // dealer dollar gamma per 1% move if spot were x (dealer = −customer)
    let g = 0;
    for (const o of s.book.values()) {
      const T = (o.exp - s.t) * DT; if (T <= 0) continue;
      g += -o.q * gammaBS(x, o.K, T, ivFor(s, o.K, x));
    }
    return g * x * x * 0.01;
  }

  function step(s) {
    const P = s.P, R = s.R;
    // 1) fundamental value
    s.F *= Math.exp(P.fundVol / 100 * gauss(R) + (R() < P.jumpP ? (R() < 0.5 ? -1 : 1) * P.jumpSize / 100 : 0));
    // 2) spot demands (in [-1,1])
    const d = [clamp(15 * Math.log(s.F / s.S), -5, 5), tanh(2.2 * s.mom), -tanh(2.0 * s.rPrev), 0.6 * gauss(R)];
    // 3) dealer gamma right now and hedge feedback on last move
    s.GEX = gexTotal(s, s.S); s.G = s.GEX / (s.depthK * s.S);
    // dealer balance sheets are finite: the feedback coefficient saturates just below the critical value of 1
    s.k = clamp(P.hedge * 0.92 * Math.tanh(s.G / 0.92), -0.95, 0.95); // effective feedback, always sub-critical
    const hedgeR = -s.k * s.rPrev;
    // 4) price
    let netD = 0; for (let i = 0; i < 4; i++) netD += s.n[i] * d[i];
    // limits to arbitrage (Shleifer–Vishny 1997): outside capital stays out until mispricing passes 50%, then leans against it
    const mis = Math.log(s.S / s.F), arb = Math.abs(mis) > 0.5 ? -40 * (mis - Math.sign(mis) * 0.5) : 0;
    let r = P.lambda * netD + hedgeR + arb + P.noise * gauss(R);
    r = clamp(r, -15, 15);
    s.S *= Math.exp(r / 100);
    // 5) spot fitness: profit of last period's position on this return, minus information cost for fundamentalists
    const cost = [0.004, 0, 0, 0];
    for (let i = 0; i < 4; i++) { s.U[i] = P.memory * s.U[i] + (1 - P.memory) * (s.d[i] * r - cost[i]); }
    s.d = d;
    // 6) option fitness: long options earn realized minus implied variance plus direction
    const sImp = s.iv * Math.sqrt(DT) * 100, g = clamp((r * r - sImp * sImp) / (sImp * sImp), -1, 6);
    const pi = [-0.08 * r + 0.10 * g, 0.10 * r + 0.10 * g, 0.04 * Math.min(r, 0.3) - 0.10 * g, -0.10 * g - 0.04 * Math.max(0, -r)];
    for (let i = 0; i < 4; i++) s.Uo[i] = P.memory * s.Uo[i] + (1 - P.memory) * pi[i];
    softmaxInto(s.n, s.U, P.beta * 10, P.mutation);
    softmaxInto(s.m, s.Uo, P.beta * 25, P.mutation);
    // 7) implied vol: EWMA realized + demand premium from net customer long-option flow
    s.rv2 = 0.97 * s.rv2 + 0.03 * r * r;
    const rvAnn = Math.sqrt(s.rv2) / 100 / Math.sqrt(DT);
    const demand = s.m[0] + s.m[1] - s.m[2] - s.m[3];
    s.iv = clamp(0.45 * rvAnn + 0.55 * P.ivLR + 0.25 * demand * P.ivLR, 0.08, 3);
    // 8) option flow, decay and expiry
    s.t += 1;
    const V = s.flowBase * (0.6 + 0.8 * Math.min(1.5, rvAnn / P.ivLR));
    for (let i = 0; i < 4; i++) trade(s, i, V * s.m[i]);
    for (const [key, o] of s.book) { if (o.exp <= s.t) s.book.delete(key); else o.q *= 0.99; }
    s.mom = 0.9 * s.mom + 0.1 * r; s.rPrev = r;
    // 9) history
    const H = s.hist; H.S.push(s.S); H.F.push(s.F); H.G.push(s.G); H.r.push(r); H.iv.push(s.iv);
    H.n.push(s.n.slice()); H.m.push(s.m.slice());
    if (H.S.length > 6000) for (const k in H) H[k].splice(0, 1000);
    return r;
  }

  function profile(s, n = 81, span = 0.2) { // dealer GEX as a function of hypothetical spot
    const xs = [], ys = [];
    for (let i = 0; i < n; i++) { const x = s.S * (1 - span + 2 * span * i / (n - 1)); xs.push(x); ys.push(gexTotal(s, x)); }
    let flip = null;
    for (let i = 1; i < n; i++) if ((ys[i - 1] < 0) !== (ys[i] < 0)) { const a = ys[i - 1], b = ys[i]; const f = xs[i - 1] + (xs[i] - xs[i - 1]) * (-a) / (b - a); if (flip === null || Math.abs(f - s.S) < Math.abs(flip - s.S)) flip = f; }
    return { xs, ys, flip };
  }

  function ladder(s) { // dealer GEX$ by strike at current spot
    const by = new Map();
    for (const o of s.book.values()) {
      const T = (o.exp - s.t) * DT; if (T <= 0) continue;
      const v = -o.q * gammaBS(s.S, o.K, T, ivFor(s, o.K, s.S)) * s.S * s.S * 0.01;
      by.set(o.K, (by.get(o.K) || 0) + v);
    }
    return [...by.entries()].map(([K, v]) => ({ K, v })).sort((a, b) => b.K - a.K);
  }

  // Monte-Carlo experiment: does realized vol differ by dealer gamma regime?
  function experiment(params, seeds, steps, onProgress) {
    const out = { long: [], short: [], crashes: 0, shortTime: 0, n: 0, perSeed: [] };
    for (let k = 0; k < seeds; k++) {
      const s = create(Object.assign({}, params, { seed: (params.seedBase || 1000) + k, seedBook: null }));
      for (let i = 0; i < 300; i++) step(s);
      let a = 0, b = 0, na = 0, nb = 0, win = [];
      for (let i = 0; i < steps; i++) {
        const G = gexTotal(s, s.S) / (s.depthK * s.S);
        const r = step(s), ar = Math.abs(r);
        if (G >= 0) { out.long.push(r); a += ar; na++; } else { out.short.push(r); b += ar; nb++; out.shortTime++; }
        win.push(r); if (win.length > 24) win.shift();
        if (win.length === 24 && win.reduce((x, y) => x + y, 0) < -10) { out.crashes++; win = []; }
        out.n++;
      }
      out.perSeed.push({ long: na ? a / na : null, short: nb ? b / nb : null });
      if (onProgress) onProgress(k + 1, seeds);
    }
    const st = arr => { const n = arr.length; if (!n) return null; const m = arr.reduce((x, y) => x + y, 0) / n; let v = 0, q = 0; for (const x of arr) { v += (x - m) ** 2; q += (x - m) ** 4; } v /= n; q /= n; return { n, vol: Math.sqrt(v) * Math.sqrt(8760), absMean: arr.reduce((x, y) => x + Math.abs(y), 0) / n, kurt: q / (v * v) }; };
    const paired = out.perSeed.filter(p => p.long != null && p.short != null);
    return { long: st(out.long), short: st(out.short), crashes: out.crashes, shortShare: out.shortTime / out.n, seeds,
      pairedWins: paired.filter(p => p.short > p.long).length, pairedN: paired.length };
  }

  const API = { create, step, inject, profile, ladder, gexTotal, experiment, SPOT, OPT, DEFAULTS, DT };
  if (typeof module !== "undefined" && module.exports) module.exports = API; else root.GammaEcology = API;
})(typeof window !== "undefined" ? window : globalThis);
