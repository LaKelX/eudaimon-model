#!/usr/bin/env python3
"""Eudaimon Hyper Model builder → data/hyper.json (+ hyper_ledger.json, hyper_lang.json).

Eight engines (consumer demand, labor, inflation, liquidity, production, housing, markets, economic language)
are scored from live public data, fused into one Hyper Index with adaptive weights, mapped to a growth × inflation
regime, and checked by a recession model, key economic levels and a self-grading prediction ledger.

Sources (no keys): FRED public CSV, Yahoo Finance chart API, RSS headlines (Google News, Fed) + data/news.json.
Run hourly by .github/workflows/hyper.yml. Standard library only.

Honesty notes, surfaced on the page:
- Historical engine scores use today's revised FRED data, not real-time vintages.
- Backtests lag macro scores one month to respect publication delays.
- Language indices are keyword counts on headlines, not a language model.
"""
import json, math, os, re, sys, time, urllib.request
import concurrent.futures as cf
from datetime import datetime, timezone, timedelta, date
from bisect import bisect_right

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetch_news import get as curl_get, parse as rss_parse  # noqa: E402

OUT = os.path.join(HERE, "hyper.json")
LEDGER = os.path.join(HERE, "hyper_ledger.json")
LANG = os.path.join(HERE, "hyper_lang.json")
START = "1990-01-01"

# id: (label, engine, transform, sign, unit)
# sign +1: higher is better for growth (or, for the inflation engine, higher = hotter)
FRED = {
    # Consumer demand
    "RRSFS": ("Real retail sales", "consumer", "yoy", +1, "% y/y"),
    "PCEC96": ("Real consumer spending", "consumer", "yoy", +1, "% y/y"),
    "RSAFS": ("Retail sales momentum", "consumer", "ann3", +1, "% 3m ann."),
    "UMCSENT": ("Consumer sentiment (UMich)", "consumer", "level", +1, "index"),
    "PSAVERT": ("Personal saving rate", "consumer", "level", +1, "%"),
    "DRCCLACBS": ("Credit card delinquency", "consumer", "level", -1, "%"),
    # Labor
    "PAYEMS": ("Payrolls, 3m avg gain", "labor", "d3k", +1, "K/mo"),
    "UNRATE": ("Unemployment rate, 12m change", "labor", "chg12", -1, "pts"),
    "SAHMREALTIME": ("Sahm rule", "labor", "level", -1, "pts"),
    "ICSA": ("Initial claims, 4wk avg", "labor", "avg4", -1, "K"),
    "JTSJOL": ("Job openings (JOLTS)", "labor", "level", +1, "K"),
    "CES0500000003": ("Wage growth", "labor", "yoy", +1, "% y/y"),
    # Inflation (pressure: + = hotter)
    "CPIAUCSL": ("CPI inflation", "inflation", "yoy", +1, "% y/y"),
    "CPILFESL": ("Core CPI, 3m annualized", "inflation", "ann3", +1, "% 3m ann."),
    "PCEPILFE": ("Core PCE inflation", "inflation", "yoy", +1, "% y/y"),
    "T5YIE": ("5y breakeven inflation", "inflation", "level", +1, "%"),
    "DCOILWTICO": ("WTI crude", "inflation", "yoy", +1, "% y/y"),
    # Liquidity (+ = easier)
    "T10Y3M": ("Yield curve 10y–3m", "liquidity", "level", +1, "pts"),
    "BAA10Y": ("Corporate credit spread (Baa–10y)", "liquidity", "level", -1, "pts"),
    "BAMLH0A0HYM2": ("High-yield credit spread", None, "level", 0, "%"),  # FRED public feed has only ~3y: key level only
    "NFCI": ("Chicago Fed financial conditions", "liquidity", "level", -1, "index"),
    "M2SL": ("M2 money supply", "liquidity", "yoy", +1, "% y/y"),
    "WALCL": ("Fed balance sheet", "liquidity", "yoy", +1, "% y/y"),
    "DFF": ("Fed funds, 12m change", "liquidity", "chg12", -1, "pts"),
    # Production
    "INDPRO": ("Industrial production", "production", "yoy", +1, "% y/y"),
    "TCU": ("Capacity utilization", "production", "level", +1, "%"),
    "NEWORDER": ("Core capital goods orders", "production", "yoy", +1, "% y/y"),
    "TSIFRGHT": ("Freight transportation index", "production", "yoy", +1, "% y/y"),
    # Housing
    "HOUST": ("Housing starts", "housing", "yoy", +1, "% y/y"),
    "PERMIT": ("Building permits", "housing", "yoy", +1, "% y/y"),
    "MORTGAGE30US": ("30y mortgage rate, 12m change", "housing", "chg12", -1, "pts"),
    "CSUSHPINSA": ("Home prices (Case-Shiller)", "housing", "yoy", +1, "% y/y"),
    # Recession model / nowcast only
    "USREC": ("NBER recession", None, "level", 0, ""),
    "GDPNOW": ("Atlanta Fed GDPNow", None, "level", 0, "% ann."),
    "DGS10": ("10y Treasury", None, "level", 0, "%"),
    "DGS2": ("2y Treasury", None, "level", 0, "%"),
}

ENGINES = [
    ("consumer", "Consumer Demand", "Are households spending, and can they keep spending?"),
    ("labor", "Labor", "Jobs, claims and wages: the income behind demand."),
    ("inflation", "Inflation Pressure", "How hot prices are running (+ = hotter)."),
    ("liquidity", "Liquidity", "Curve, credit, money and the Fed (+ = easier)."),
    ("production", "Production", "Factories, orders and freight."),
    ("housing", "Housing", "The most rate-sensitive part of the economy."),
    ("markets", "Market Pricing", "What cross-asset prices are already saying."),
    ("language", "Economic Language", "What the news is saying about the economy."),
]
GROWTH = ["consumer", "labor", "production", "housing", "liquidity", "markets", "language"]
PROXY = {  # what each engine's live prediction is graded against
    "consumer": ("XLY/XLP", "UP", "Discretionary vs. staples (consumer appetite)"),
    "labor": ("IWM", "UP", "Small caps (domestic employers)"),
    "inflation": ("TLT", "DOWN", "Long Treasuries (hotter inflation = lower)"),
    "liquidity": ("HYG", "UP", "High-yield bonds (credit appetite)"),
    "production": ("HG=F", "UP", "Copper"),
    "housing": ("ITB", "UP", "Homebuilders"),
    "markets": ("SPY", "UP", "S&P 500"),
    "language": ("SPY", "UP", "S&P 500"),
    "hyper": ("SPY", "UP", "S&P 500"),
}
YAHOO = [("SPY", "S&P 500"), ("QQQ", "Nasdaq 100"), ("IWM", "Russell 2000"), ("XLY", "Discretionary"), ("XLP", "Staples"),
         ("XRT", "Retail"), ("ITB", "Homebuilders"), ("HYG", "High yield"), ("TLT", "20y Treasuries"), ("DX-Y.NYB", "Dollar"),
         ("GC=F", "Gold"), ("HG=F", "Copper"), ("CL=F", "WTI"), ("NG=F", "Nat gas"), ("^VIX", "VIX"), ("^TNX", "10y yield"), ("BTC-USD", "Bitcoin")]

GN = "https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="
LANG_FEEDS = [  # deliberately neutral queries so no category is guaranteed hits
    ("Google News", "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB?hl=en-US&gl=US&ceid=US:en"),
    ("Google News", GN + "%22US+economy%22+when:2d"),
    ("Google News", GN + "%22American+consumers%22+OR+%22US+consumers%22+when:3d"),
    ("Google News", GN + "%22Wall+Street%22+when:1d"),
    ("Google News", GN + "%22US+retail%22+OR+%22US+businesses%22+when:3d"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/speeches.xml"),
]
LEX = {
    "recession": ("Recession talk", -1, r"\b(recession\w*|downturn|slowdown|contraction|layoffs?|job cuts|bankrupt\w*|defaults?|defaulted|unemployment (rises|rose|jumps|climbs))\b"),
    "uncertainty": ("Uncertainty", -1, r"\b(uncertain\w*|turmoil|jitters|fears?|volatil\w*|chaos)\b"),
    "consumer_strong": ("Consumer strength", +1, r"\b((record|strong|robust|solid|resilient|brisk|upbeat) (sales|spending|demand|holiday|shopping|consumer|shoppers|retail)|(spending|sales) (rises?|rose|jumps?|climbs?|grows?|surges?|beats?|tops?)|shoppers (flock|spend|splurge|turn out)|record (black friday|cyber monday|holiday|online)|beats? (estimates|expectations)|consumers? (keep|kept) spending)\b"),
    "consumer_weak": ("Consumer strain", -1, r"\b(cut(ting)? back|pull(ing)? ?back|trad(e|ing) down|strapped|delinquen\w*|buy now,? pay later|bnpl|(weak|soft|slowing) (demand|sales|spending)|spending (falls|fell|slows|slowed|drops))\b"),
    "inflation": ("Inflation talk", 0, r"\b(inflation\w*|price (hikes?|increases?)|prices (rise|rising|rose|jump|surge)|costlier|cost of living|tariffs?|sticky)\b"),
    "hawkish": ("Hawkish Fed", -1, r"\b(rate hikes?|hikes? rates|raise rates|tighten\w*|hawkish|higher for longer|restrictive)\b"),
    "dovish": ("Dovish Fed", +1, r"\b(rate cuts?|cuts? rates|easing|dovish|pivot|stimulus)\b"),
    "bottleneck": ("Bottleneck / shortage", 0, r"\b(shortages?|bottlenecks?|supply chains?|chokepoints?|export (bans?|curbs|controls)|rationing|blockade)\b"),
    "ai": ("AI / capex", 0, r"\b(AI|artificial intelligence|data cent(er|re)s?|capex|GPUs?)\b"),
}
STOP = set("""a an the and or of to in on for with at by from as is are was were be been it its this that these those after before over under into
about amid says said say new more most than up down out how why what who will would could can may might not no its their his her our your
us u.s. year years week weeks day days month months first last next one two three report reports amid via vs just still also make makes
get gets go goes see sees set sets top big now here there they them we you he she i 's s become becomes due amid ahead amid like back
turning steady could still while after since among among things thing way part take takes taking look looks looking""".split())

now = datetime.now(timezone.utc)
TODAY = now.date().isoformat()


def http(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=25).read()
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1))  # back off on 429s


# ---------------- FRED ----------------
def fred(sid):
    # FRED stalls browser-like clients; plain curl is fast
    for k in range(3):
        try:
            raw = curl_get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={START}").decode()
            break
        except Exception:
            if k == 2:
                raise
            time.sleep(2 + 3 * k)
    obs = []
    for line in raw.strip().splitlines()[1:]:
        d, _, v = line.partition(",")
        try:
            obs.append((d, float(v)))
        except ValueError:
            pass
    return obs


def d2o(d):
    return date.fromisoformat(d).toordinal()


def transform(obs, kind):
    if kind == "level":
        return obs
    dates = [d2o(d) for d, _ in obs]
    out = []

    def back(i, days, tol):
        j = bisect_right(dates, dates[i] - days) - 1
        return j if j >= 0 and dates[i] - days - dates[j] <= tol else None

    for i, (d, v) in enumerate(obs):
        if kind in ("yoy", "chg12"):
            j = back(i, 365, 20)
            if j is None:
                continue
            v0 = obs[j][1]
            out.append((d, (v / v0 - 1) * 100 if kind == "yoy" and v0 else v - v0))
        elif kind == "ann3":
            j = back(i, 91, 20)
            if j is None or obs[j][1] <= 0:
                continue
            days = dates[i] - dates[j]
            out.append((d, ((v / obs[j][1]) ** (365 / days) - 1) * 100))
        elif kind == "d3k":
            if i < 3:
                continue
            out.append((d, (v - obs[i - 3][1]) / 3))
        elif kind == "avg4":
            if i < 3:
                continue
            out.append((d, sum(o[1] for o in obs[i - 3:i + 1]) / 4 / 1000))
    return out


def monthly(series, months, ffill=3):
    """Last value per calendar month, forward-filled up to `ffill` months."""
    m = {}
    for d, v in series:
        m[d[:7]] = v
    out, last, age = [], None, 99
    for mo in months:
        if mo in m:
            last, age = m[mo], 0
        else:
            age += 1
        out.append(last if last is not None and age <= ffill else None)
    return out


def zscores(vals, window=120, minn=36):
    out = []
    for i, v in enumerate(vals):
        if v is None:
            out.append(None)
            continue
        w = [x for x in vals[max(0, i - window + 1):i + 1] if x is not None]
        if len(w) < minn:
            out.append(None)
            continue
        mu = sum(w) / len(w)
        sd = math.sqrt(sum((x - mu) ** 2 for x in w) / len(w)) or 1
        out.append((v - mu) / sd)
    return out


def zlast(v, hist, minn=24):
    w = [x for x in hist if x is not None]
    if v is None or len(w) < minn:
        return None
    mu = sum(w) / len(w)
    sd = math.sqrt(sum((x - mu) ** 2 for x in w) / len(w)) or 1
    return (v - mu) / sd


clip = lambda x, a=-3, b=3: max(a, min(b, x))


# ---------------- Yahoo ----------------
def yahoo(sym, rng="2y", interval="1d"):
    j = json.loads(http(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?range={rng}&interval={interval}"))
    r = j["chart"]["result"][0]
    ts, cl = r["timestamp"], r["indicators"]["quote"][0]["close"]
    pts = [(datetime.fromtimestamp(t, timezone.utc).date().isoformat(), c) for t, c in zip(ts, cl) if c is not None]
    return pts, r["meta"].get("regularMarketPrice") or pts[-1][1]


def ratio(a, b):
    db = dict(b)
    return [(d, v / db[d]) for d, v in a if d in db and db[d]]


# ---------------- recession model (logistic regression, IRLS) ----------------
def solve(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-12:
            continue
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] if M[i][i] else 0 for i in range(n)]


def logit_fit(X, y, ridge=1e-2, iters=30):
    k = len(X[0])
    w = [0.0] * k
    for _ in range(iters):
        H = [[ridge if i == j and i > 0 else 0.0 for j in range(k)] for i in range(k)]
        g = [-(ridge * w[i] if i > 0 else 0) for i in range(k)]
        for xi, yi in zip(X, y):
            z = sum(a * b for a, b in zip(w, xi))
            p = 1 / (1 + math.exp(-max(-30, min(30, z))))
            s = p * (1 - p)
            for i in range(k):
                g[i] += (yi - p) * xi[i]
                for j in range(k):
                    H[i][j] += s * xi[i] * xi[j]
        step = solve(H, g)
        w = [a + b for a, b in zip(w, step)]
        if max(abs(s) for s in step) < 1e-6:
            break
    return w


def auc(scores, y):
    pos = [s for s, t in zip(scores, y) if t]
    neg = [s for s, t in zip(scores, y) if not t]
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


# ---------------- language ----------------
def headlines():
    items, seen, errors = [], set(), []
    try:
        for it in json.load(open(os.path.join(HERE, "news.json")))["items"]:
            if "MACRO" in it.get("tags", []):
                items.append({"t": it["t"], "title": it["title"], "source": it["source"], "link": it["link"]})
    except Exception as e:
        errors.append(f"news.json: {e}")
    cutoff = now - timedelta(hours=72)
    for src, url in LANG_FEEDS:
        try:
            for it in rss_parse(src, curl_get(url)):
                if it["t"] < cutoff or it["t"] > now + timedelta(minutes=10):
                    continue
                items.append({"t": it["t"].strftime("%Y-%m-%dT%H:%M:%SZ"), "title": it["title"], "source": it["source"], "link": it["link"]})
        except Exception as e:
            errors.append(f"{url[:60]}: {e}")
    out = []
    for it in sorted(items, key=lambda x: x["t"], reverse=True):
        key = re.sub(r"[^a-z0-9]", "", it["title"].lower())[:70]
        if key in seen or not it["title"]:
            continue
        seen.add(key)
        it["cats"] = [k for k, (_, _, rx) in LEX.items() if re.search(rx, it["title"], re.I)]
        out.append(it)
    return out, errors


def lang_day(items):
    n = len(items) or 1
    cats = {k: round(100 * sum(1 for it in items if k in it["cats"]) / n, 2) for k in LEX}
    terms = {}
    for it in items:
        words = [w for w in re.findall(r"[a-z][a-z'\-]+", it["title"].lower()) if w not in STOP and len(w) > 2]
        for w in set(words):
            terms[w] = terms.get(w, 0) + 1
        for a, b in set(zip(words, words[1:])):
            terms[a + " " + b] = terms.get(a + " " + b, 0) + 1
    top = dict(sorted(terms.items(), key=lambda x: -x[1])[:250])
    return {"n": len(items), "cats": cats, "terms": top}


# ---------------- main ----------------
def main():
    errors = []
    # FRED in parallel
    with cf.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(fred, s): s for s in FRED}
        raw = {}
        for f in cf.as_completed(futs):
            s = futs[f]
            try:
                raw[s] = f.result()
            except Exception as e:
                errors.append(f"FRED {s}: {e}")
    # Yahoo
    ydaily, ymon, ylast = {}, {}, {}
    def yjob(sym):
        d, last = yahoo(sym, "2y", "1d")
        m, _ = yahoo(sym, "10y", "1mo")
        return sym, d, m, last
    with cf.ThreadPoolExecutor(3) as ex:
        for f in cf.as_completed([ex.submit(yjob, s) for s, _ in YAHOO]):
            try:
                sym, d, m, last = f.result()
                ydaily[sym], ymon[sym], ylast[sym] = d, m, last
            except Exception as e:
                errors.append(f"Yahoo: {e}")
    for a, b in [("XLY", "XLP"), ("HG=F", "GC=F")]:
        if a in ydaily and b in ydaily:
            ydaily[a + "/" + b] = ratio(ydaily[a], ydaily[b])
            ymon[a + "/" + b] = ratio([(d[:7], v) for d, v in ymon[a]], [(d[:7], v) for d, v in ymon[b]])
            ylast[a + "/" + b] = ylast[a] / ylast[b]

    # month axis
    first, last_m = date(2000, 1, 1), now.date()
    months = []
    y, m = first.year, first.month
    while (y, m) <= (last_m.year, last_m.month):
        months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    hist_months = []
    y, m = 1990, 1
    while (y, m) <= (last_m.year, last_m.month):
        hist_months.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    off = hist_months.index(months[0])

    # indicators
    ind, eng_z = {}, {e: [] for e, _, _ in ENGINES}
    for sid, (label, eng, kind, sign, unit) in FRED.items():
        if sid not in raw or not raw[sid]:
            continue
        tr = transform(raw[sid], kind)
        if not tr:
            continue
        mv = monthly(tr, hist_months, ffill=4 if sid in ("DRCCLACBS",) else 3)
        z = zscores(mv)
        lastd, lastv = tr[-1]
        stale = (now.date() - date.fromisoformat(lastd)).days > (200 if sid == "DRCCLACBS" else 120)
        zl = zlast(lastv, mv[-120:])
        prev_i = len(mv) - 2
        ind[sid] = {"id": sid, "label": label, "engine": eng, "unit": unit, "sign": sign, "kind": kind, "value": round(lastv, 3), "date": lastd,
                    "z": None if zl is None else round(zl, 2), "stale": stale,
                    "spark": [None if v is None else round(v, 3) for v in mv[-37:]],
                    "chg1m": None if mv[prev_i] is None else round(lastv - mv[prev_i], 3)}
        if eng and not stale:
            eng_z[eng].append((sid, sign, z[off:], zl))

    # market engine from Yahoo monthly (10y) + daily latest
    def ret_series(m, k=3):
        vals = [v for _, v in m]
        return [None] * k + [(vals[i] / vals[i - k] - 1) * 100 for i in range(k, len(vals))]
    mk_defs = [("SPY", "S&P 500, 3m return", "ret", +1), ("XLY/XLP", "Discretionary vs staples, 3m", "ret", +1), ("HYG", "High yield, 3m return", "ret", +1),
               ("HG=F/GC=F", "Copper / gold, 3m", "ret", +1), ("^VIX", "VIX", "level", -1), ("DX-Y.NYB", "Dollar, 3m change", "ret", -1)]
    for sym, label, kind, sign in mk_defs:
        if sym not in ymon or sym not in ydaily:
            continue
        mm = ymon[sym]
        vals = ret_series(mm) if kind == "ret" else [v for _, v in mm]
        mdict = {d[:7]: v for (d, _), v in zip(mm, vals)}
        series = [mdict.get(mo) for mo in hist_months]
        dd = ydaily[sym]
        lastv = (dd[-1][1] / dd[-64][1] - 1) * 100 if kind == "ret" and len(dd) > 64 else dd[-1][1]
        z = zscores(series, window=60, minn=24)
        zl = zlast(lastv, [v for v in series[-60:]])
        key = "MKT:" + sym
        ind[key] = {"id": key, "label": label, "engine": "markets", "unit": "%" if kind == "ret" else "", "sign": sign, "kind": kind, "value": round(lastv, 3),
                    "date": dd[-1][0], "z": None if zl is None else round(zl, 2), "stale": False,
                    "spark": [None if v is None else round(v, 3) for v in series[-37:]], "chg1m": None}
        eng_z["markets"].append((key, sign, z[off:], zl))

    # language engine
    items, lerr = headlines()
    errors += lerr
    try:
        lang_hist = json.load(open(LANG))
    except Exception:
        lang_hist = {}
    # bootstrap per-day buckets from the 72h window
    byday = {}
    for it in items:
        byday.setdefault(it["t"][:10], []).append(it)
    for d, its in byday.items():
        if len(its) >= 15 and (d == TODAY or d not in lang_hist):
            lang_hist[d] = lang_day(its)
    lang_hist = dict(sorted(lang_hist.items())[-400:])
    json.dump(lang_hist, open(LANG, "w"), separators=(",", ":"))
    ldays = sorted(lang_hist)
    today_l = lang_day(items)  # rolling 72h snapshot for display
    lang_rows, lzs = [], []
    for k, (lab, sign, _) in LEX.items():
        seq = [lang_hist[d]["cats"].get(k, 0) for d in ldays]
        cur = today_l["cats"][k]
        base = seq[:-1] if len(seq) > 1 else seq
        z = zlast(cur, base, minn=7)
        lang_rows.append({"key": k, "label": lab, "sign": sign, "per100": cur, "z": None if z is None else round(z, 2), "hist": seq[-60:], "days": ldays[-60:]})
        if sign and z is not None:
            lzs.append(sign * clip(z))
    # trending terms: today vs trailing average share
    trend = []
    if len(ldays) >= 2:
        prev = ldays[:-1][-14:]
        tot_prev = sum(lang_hist[d]["n"] for d in prev) or 1
        for term, c in today_l["terms"].items():
            share = c / max(1, today_l["n"])
            base = sum(lang_hist[d]["terms"].get(term, 0) for d in prev) / tot_prev
            if c >= 3:
                trend.append((term, c, share, (share + 0.002) / (base + 0.002)))
        trend.sort(key=lambda x: -x[3])
    top_terms = sorted(today_l["terms"].items(), key=lambda x: -x[1])[:30]
    lang_score = sum(lzs) / len(lzs) if lzs else 0.0
    lang_calibrating = len(ldays) < 8

    # engine scores: history (monthly) + latest
    eng_hist, eng_now, eng_detail = {}, {}, {}
    for e, name, _ in ENGINES:
        rows = eng_z[e]
        if e == "language":
            eng_hist[e] = [None] * len(months)
            eng_now[e] = lang_score
            continue
        h = []
        for i in range(len(months)):
            vs = [s * clip(z[i]) for _, s, z, _ in rows if z[i] is not None]
            h.append(sum(vs) / len(vs) if len(vs) >= max(1, len(rows) // 2) else None)
        eng_hist[e] = h
        nowv = [s * clip(zl) for _, s, _, zl in rows if zl is not None]
        eng_now[e] = sum(nowv) / len(nowv) if nowv else 0.0

    # backtest each engine (score lagged 1 month → next-month proxy return)
    def proxy_monthly(sym):
        if sym not in ymon:
            return {}
        return {d[:7]: v for d, v in ymon[sym]}
    bt = {}
    for e, _, _ in ENGINES + [("hyper", "", "")]:
        if e == "language" or e == "hyper":
            continue
        sym, good, _ = PROXY[e]
        pm = proxy_monthly(sym)
        hits = n = 0
        for i in range(2, len(months) - 1):
            s = eng_hist[e][i - 1]
            a, b = pm.get(months[i]), pm.get(months[i + 1])
            if s is None or a is None or b is None or abs(s) < 0.05:
                continue
            up_call = s > 0 if good == "UP" else s < 0
            hits += (b > a) == up_call
            n += 1
        bt[e] = {"hit": round(hits / n, 3) if n else None, "n": n}

    # ledger: grade, create, weights
    try:
        L = json.load(open(LEDGER))
    except Exception:
        L = {"preds": []}
    def proxy_now(sym):
        return ylast.get(sym) if sym in ylast else (ydaily[sym][-1][1] if sym in ydaily else None)
    for p in L["preds"]:
        if p.get("result") or p["due"] > TODAY:
            continue
        px = proxy_now(p["proxy"])
        if px is None:
            continue
        ret = (px / p["entry"] - 1) * 100
        up = ret > 0
        hit = up == (p["call"] == "UP")
        p.update(result="HIT" if hit else "MISS", exit=round(px, 4), ret=round(ret, 2), graded=TODAY, brier=round((p["p"] - (1 if hit else 0)) ** 2, 4))
    graded = [p for p in L["preds"] if p.get("result")]
    live = {}
    for p in graded:
        s = live.setdefault(p["engine"], {"hits": 0, "n": 0, "brier": 0.0})
        s["hits"] += p["result"] == "HIT"
        s["n"] += 1
        s["brier"] += p["brier"]
    weights = {}
    for e in GROWTH:
        prior = 1.0 if bt.get(e, {}).get("hit") is None else max(0.15, min(1.6, 0.5 + 4 * (bt[e]["hit"] - 0.5) + 0.5))
        lv = live.get(e)
        factor = math.exp(0.15 * (2 * lv["hits"] - lv["n"])) if lv else 1.0
        weights[e] = prior * factor
        if e == "language" and lang_calibrating:
            weights[e] *= 0.25
    tw = sum(weights.values())
    weights = {e: round(w / tw, 4) for e, w in weights.items()}

    hyper_now = sum(weights[e] * eng_now[e] for e in GROWTH)
    hyper_hist = []
    for i in range(len(months)):
        num = den = 0.0
        for e in GROWTH:
            v = eng_hist[e][i]
            if v is not None:
                num += weights[e] * v
                den += weights[e]
        hyper_hist.append(num / den if den else None)
    to100 = lambda x: None if x is None else round(max(-100, min(100, 50 * x)), 1)

    # backtest hyper
    pm = proxy_monthly("SPY")
    hits = n = 0
    for i in range(2, len(months) - 1):
        s = hyper_hist[i - 1]
        a, b = pm.get(months[i]), pm.get(months[i + 1])
        if s is None or a is None or b is None:
            continue
        hits += (b > a) == (s > 0)
        n += 1
    bt["hyper"] = {"hit": round(hits / n, 3) if n else None, "n": n}

    # create today's predictions once per day
    if not any(p["made"] == TODAY for p in L["preds"]):
        due = (now.date() + timedelta(days=30)).isoformat()
        for e in [x for x, _, _ in ENGINES] + ["hyper"]:
            s = hyper_now if e == "hyper" else eng_now[e]
            if e == "language" and lang_calibrating:
                continue
            sym, good, _ = PROXY[e]
            px = proxy_now(sym)
            if px is None or abs(s) < 0.05:
                continue
            bull = s > 0
            call = ("UP" if bull else "DOWN") if good == "UP" else ("DOWN" if bull else "UP")
            prob = round(0.5 + 0.4 * math.tanh(0.6 * abs(s)), 3)
            L["preds"].append({"id": f"{TODAY}-{e}", "made": TODAY, "due": due, "engine": e, "proxy": sym, "call": call, "p": prob,
                               "score": round(s, 3), "entry": round(px, 4)})
    L["preds"] = L["preds"][-2000:]
    json.dump(L, open(LEDGER, "w"), indent=0, separators=(",", ":"))

    # growth × inflation regime
    gw = {e: weights.get(e, 0.25) for e in ["consumer", "labor", "production", "housing"]}
    def growth_at(i):
        num = den = 0.0
        for e, w in gw.items():
            v = eng_hist[e][i]
            if v is not None:
                num += w * v
                den += w
        return num / den if den else None
    g_now = sum(gw[e] * eng_now[e] for e in gw) / sum(gw.values())
    i_now = eng_now["inflation"]
    def regime(g, i):
        if g is None or i is None:
            return None
        return "Goldilocks" if g >= 0 and i < 0 else "Overheating" if g >= 0 else "Stagflation" if i >= 0 else "Slowdown"
    trail = []
    for i in range(max(0, len(months) - 25), len(months)):
        g, inf = growth_at(i), eng_hist["inflation"][i]
        if g is not None and inf is not None:
            trail.append({"m": months[i], "g": round(g, 3), "i": round(inf, 3)})
    trail.append({"m": "now", "g": round(g_now, 3), "i": round(i_now, 3)})

    # recession model
    feats = ["T10Y3M", "SAHMREALTIME", "BAA10Y", "NFCI"]
    fm = {}
    for s in feats:
        if s in raw:
            fm[s] = monthly(raw[s], hist_months, ffill=3)
    if "ICSA" in raw:
        fm["ICSA_yoy"] = monthly(transform(raw["ICSA"], "yoy"), hist_months)
    rec = monthly(raw.get("USREC", []), hist_months, ffill=0)
    keys = [k for k in feats + ["ICSA_yoy"] if k in fm]
    last_rec = max((i for i, v in enumerate(rec) if v is not None), default=-1)
    X, Y, idx = [], [], []
    for i in range(len(hist_months)):
        row = [fm[k][i] for k in keys]
        if any(v is None for v in row):
            continue
        idx.append(i)
        if i + 12 <= last_rec:
            X.append(row)
            Y.append(1 if any(rec[j] == 1 for j in range(i + 1, i + 13)) else 0)
    rec_out = {"available": False}
    if len(X) > 120 and sum(Y) > 5:
        mu = [sum(r[k] for r in X) / len(X) for k in range(len(keys))]
        sd = [math.sqrt(sum((r[k] - mu[k]) ** 2 for r in X) / len(X)) or 1 for k in range(len(keys))]
        std = lambda r: [1.0] + [(r[k] - mu[k]) / sd[k] for k in range(len(keys))]
        w = logit_fit([std(r) for r in X], Y)
        prob = lambda r: 1 / (1 + math.exp(-max(-30, min(30, sum(a * b for a, b in zip(w, std(r)))))))
        insample = [prob(r) for r in X]
        latest_row = []
        for k in keys:  # use freshest raw values for "now"
            if k == "ICSA_yoy":
                t = transform(raw["ICSA"], "yoy")
                latest_row.append(t[-1][1])
            else:
                latest_row.append(raw[k][-1][1])
        series = []
        for i in idx:
            if hist_months[i] >= "2000-01":
                series.append([hist_months[i], round(prob([fm[k][i] for k in keys]), 4), rec[i] if rec[i] is not None else None])
        rec_out = {"available": True, "now": round(prob(latest_row), 4), "features": keys, "coef": [round(x, 3) for x in w],
                   "auc": round(auc(insample, Y), 3), "n": len(X), "positives": sum(Y), "series": series[-320:],
                   "inputs": {k: round(v, 3) for k, v in zip(keys, latest_row)}}

    # key economic levels (the economy's call walls / put walls)
    def iv(sid):
        return ind.get(sid, {}).get("value")
    rv = lambda s: raw[s][-1][1] if s in raw and raw[s] else None
    lev = []
    def add(name, cur, thr, bad_above, unit, why):
        if cur is None:
            return
        breached = cur >= thr if bad_above else cur <= thr
        dist = cur - thr
        lev.append({"name": name, "value": round(cur, 3), "level": thr, "unit": unit, "breached": breached, "dist": round(dist, 3), "bad_above": bad_above, "why": why})
    add("Sahm rule trigger", rv("SAHMREALTIME"), 0.5, True, "pts", "Unemployment 3m avg 0.5 pts above its 12m low has marked every recession since 1970.")
    add("Yield curve 10y–3m inversion", rv("T10Y3M"), 0.0, False, "pts", "Below zero = inverted; has preceded every US recession since 1968.")
    add("High-yield credit stress", rv("BAMLH0A0HYM2"), 5.0, True, "%", "Spreads above ~5% signal credit markets pricing defaults.")
    add("Initial claims 300K", iv("ICSA"), 300.0, True, "K", "4-week average above 300K has historically meant layoffs are broadening.")
    add("Core PCE 2% target", iv("PCEPILFE"), 2.0, True, "% y/y", "The Fed's target. Above = the Fed has a reason not to ease.")
    add("Consumer sentiment 60", rv("UMCSENT"), 60.0, False, "index", "Readings near 60 or below have coincided with consumer retrenchment.")
    add("Saving-rate cushion 3.5%", rv("PSAVERT"), 3.5, False, "%", "A thin saving rate leaves households little buffer if income slows.")
    add("Financial conditions (NFCI) 0", rv("NFCI"), 0.0, True, "index", "Above zero = tighter than average.")
    add("WTI $100", proxy_now("CL=F"), 100.0, True, "$", "Oil above $100 has preceded or accompanied most post-war US recessions.")
    add("VIX 30", proxy_now("^VIX"), 30.0, True, "", "Above 30 = markets in stress pricing.")
    real = (rv("DFF") - iv("PCEPILFE")) if rv("DFF") is not None and iv("PCEPILFE") is not None else None
    add("Real policy rate 1.5%", real, 1.5, True, "pts", "Fed funds minus core PCE above ~1.5 = clearly restrictive policy.")

    # tape
    tape = []
    for sym, name in YAHOO:
        d = ydaily.get(sym)
        if not d or len(d) < 25:
            continue
        lastp = ylast.get(sym) or d[-1][1]
        tape.append({"sym": sym, "name": name, "last": round(lastp, 4), "chg1d": round((lastp / d[-2][1] - 1) * 100, 2),
                     "chg1m": round((lastp / d[-22][1] - 1) * 100, 2), "spark": [round(v, 4) for _, v in d[-90:]]})

    # engine change vs 1 month ago
    eng_out = []
    for e, name, desc in ENGINES:
        h = eng_hist[e]
        prev = next((v for v in reversed(h[:-1]) if v is not None), None)
        s = eng_now[e]
        eng_out.append({"key": e, "name": name, "desc": desc, "score": round(s, 3), "idx": to100(s), "q": round(max(0, min(5, 2.5 + 1.25 * s)), 1),
                        "chg": None if prev is None else round(s - prev, 3), "weight": weights.get(e), "hist": [None if v is None else round(v, 3) for v in h[-120:]],
                        "backtest": bt.get(e), "live": live.get(e), "proxy": PROXY[e][0], "proxyDesc": PROXY[e][2],
                        "calibrating": e == "language" and lang_calibrating,
                        "indicators": [ind[k] for k in ind if ind[k]["engine"] == e]})

    out = {
        "built": now.strftime("%Y-%m-%dT%H:%MZ"),
        "hyper": {"now": to100(hyper_now), "raw": round(hyper_now, 3), "hist": [[m, to100(v)] for m, v in zip(months, hyper_hist)],
                  "backtest": bt["hyper"], "live": live.get("hyper")},
        "regime": {"now": regime(g_now, i_now), "growth": round(g_now, 3), "inflation": round(i_now, 3), "trail": trail},
        "engines": eng_out,
        "recession": rec_out,
        "levels": lev,
        "tape": tape,
        "language": {"categories": lang_rows, "trending": [{"term": t, "count": c, "lift": round(l, 2)} for t, c, _, l in trend[:20]],
                     "top": [{"term": t, "count": c} for t, c in top_terms], "n": today_l["n"], "days": len(ldays), "calibrating": lang_calibrating,
                     "headlines": [{k: it[k] for k in ("t", "title", "source", "link", "cats")} for it in items[:80]]},
        "ledger": {"open": [p for p in L["preds"] if not p.get("result")][-60:], "graded": graded[-120:], "count": len(L["preds"])},
        "months": months[-120:],
        "gdpnow": {"value": rv("GDPNOW"), "date": raw["GDPNOW"][-1][0] if raw.get("GDPNOW") else None},
        "rates": {"DFF": rv("DFF"), "DGS2": rv("DGS2"), "DGS10": rv("DGS10")},
        "errors": errors[:40],
    }
    s = json.dumps(out, separators=(",", ":"), allow_nan=False)
    open(OUT, "w").write(s)
    print(f"hyper {out['hyper']['now']} regime {out['regime']['now']} rec {rec_out.get('now')} engines " +
          " ".join(f"{e['key']}={e['score']:+.2f}" for e in eng_out) + f" | {len(s)//1024} KB | errors {len(errors)}")


if __name__ == "__main__":
    main()
