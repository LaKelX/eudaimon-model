#!/usr/bin/env python3
"""Build the Principles of the Eudaimon Economy → principles.html (site) + PRINCIPLES.md (fortress copy).
One source of truth: edit PRINCIPLES below, rerun, both outputs update.
"""
import html, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION, DATED = "v1.0", "December 13, 2026"

AXIOM = "Scarcity that cannot be engineered away is the only durable source of value."
PREAMBLE = ("These are the laws of the economy we built: not the one in the textbooks, the one in our models. "
            "Each was written into code before it was written here, run on thousands of seeded worlds, and checked against "
            "live data. Each carries its falsifier: the evidence that would prove it wrong. If that evidence arrives, the "
            "principle is revised in public. That is the last principle, and it governs the rest.")

BOOKS = [
    ("I", "How value is made", "The economics of scarcity"),
    ("II", "How the economy moves", "Ecology, not equilibrium"),
    ("III", "Who owns it", "The political economy of the Ownership Republic"),
    ("IV", "How we know", "The discipline of the desk"),
]

# (book, title, statement, meaning, evidence, falsifier, link_label, link_href)
PRINCIPLES = [
    ("I", "Value flows to the bottleneck",
     "Value accrues to whoever owns the scarce, un-substitutable input, not to whoever makes the end product.",
     "An economy is a chain, and output is capped by its weakest link. When an input cannot be substituted, a shortage of it "
     "costs far more than its share of the bill. Energy, chips, enrichment, magnets, permits, compute: the rent pools where "
     "substitution fails.",
     "In The Field, capital released at random climbs to the rent peaks every run. In the Evolutionary Economy, a handful of "
     "bottleneck owners capture rent out of all proportion to their size. The frontier agrees: Baqaee and Farhi (2019) show "
     "that low substitution makes small sectors drive large aggregate swings.",
     "A ranked index of irreplaceability (the Choke Index, research line E-1) that fails to earn excess returns or shallower "
     "supply-shock drawdowns over 2005–2025 (t < 2).",
     "The Field", "field.html"),
    ("I", "Every bottleneck has a half-life",
     "A choke point is a decaying asset. Its rent fades as new capacity arrives, and the edge is in knowing how long that takes.",
     "Price tells you how scarce something is today. Time-to-capacity tells you how long it stays scarce: fabs, enrichment "
     "cascades, mines, transmission lines, permits. Markets price the rent well and the build time badly, extrapolating from "
     "the last cycle.",
     "In The Field, the capacity-arrival slider flattens every peak and sends capital looking for the next one. In the Evolutionary "
     "Economy's power sector, a build limit (permits, interconnection, trades) sets how long the incumbent keeps its rent.",
     "If implied build times backed out of valuation multiples predict realized capacity arrival as well as engineering "
     "estimates do, the mispricing is not there (research line E-2).",
     "The Field", "field.html"),
    ("I", "The electron is the master asset",
     "The binding constraint on the intelligence age is not silicon. It is electricity, and whoever supplies the electron owns the era.",
     "AI is a power problem wearing a chip costume. New technology gets cheaper with every unit built, but it can only be built "
     "as fast as the grid, the permits and the trades allow. The material base of the next economy is generation, grid and fuel.",
     "The Evolutionary Economy models power as a socio-technical transition: an incumbent regime with lock-in, a niche that gets "
     "cheaper with every unit, landscape shocks that open windows, and a build limit that decides the pace. The Doctrine records "
     "that about 40% of announced data-center projects were delayed by power, not chips.",
     "If data-center build-outs stop being delayed by power and start being delayed by chips, the binding constraint has moved, "
     "and so must the thesis.",
     "The Evolutionary Economy", "index.html"),
    ("I", "Scarcity by law is ballast",
     "Scarcity created by law (permits never reissued, registries, mandates) holds when physical scarcity breaks.",
     "Physical bottlenecks are cyclical: they get built away or demand-shocked. A regulatory moat is a perpetual option written by "
     "the state. It pays in war and in peace, so it belongs in the ballast, not the swing book.",
     "Through the November 2026 correction, when the S&P fell over 10% and every AI-capex bottleneck was liquidated, VRSN (the "
     ".com registry) held its 52-week high and scored 91 on our conviction engine, while nuclear fuel and magnet names went red.",
     "If legal moats prove as correlated with physical bottlenecks in stress as everything else (research line E-5), the ballast "
     "rule (30–40% in names with beta under 0.20) loses its basis.",
     "The Hyper Model", "hyper.html"),
    ("II", "The economy is an ecology, not an equilibrium",
     "Firms, traders and strategies vary, compete and get selected. The economy is never at rest; it is always evolving.",
     "There is no single representative agent and no settled price. There is a population of strategies. The ones that pay "
     "multiply, the ones that don't die, and habits outlive the edge that created them. To understand an economy, study its "
     "population, not its average.",
     "Every engine we built runs on selection. In the Evolutionary Economy, firms mutate and compete (Nelson and Winter). In the "
     "Market Mind, 200 traders carry strategy genomes and habits; losers die and winners reproduce. In the Gamma Ecology, eight "
     "species compete and their positions become the market's structure.",
     "If a representative-agent equilibrium model consistently out-forecasts the evolutionary ensemble on the same data, "
     "the ecology is decoration.",
     "The Market Mind", "market.html"),
    ("II", "Stability breeds instability",
     "Calm sells protection, selling protection suppresses volatility, and suppressed volatility builds the fuel for the next break.",
     "This is Minsky, written in options. In calm markets, option sellers win and dealers end up long gamma, so every move gets "
     "damped and calm deepens. Then a shock lets realized volatility beat implied, buyers win, dealers flip short gamma, and the "
     "shock feeds on itself.",
     "In the Gamma Ecology, this cycle emerges with no one programming it. In thin markets, short-gamma hours run at 61.3% "
     "annualized volatility against 45.8% in long-gamma hours, with kurtosis (fat tails) of 10.9, and are more volatile in 25 of 30 seeds.",
     "If realized volatility on Deribit BTC and ETH is not higher below the computed gamma flip than above it (Working Paper 2026-03), "
     "the cycle is a model artifact.",
     "The Gamma Ecology", "gex-evo.html"),
    ("II", "Prices are set by flows and positioning",
     "In the short run, prices follow who must buy and who must sell, not what things are worth.",
     "Markets are inelastic: a dollar of forced flow moves aggregate value by several dollars (Gabaix and Koijen 2021). Dealer "
     "hedging, index rebalancing and margin calls move prices whether or not anything has changed in the world. But be precise "
     "about cause: some of what looks like mechanical flow is selection, with buyers simply arriving when volatility is already high.",
     "The Gamma Ecology separates the two. With dealer hedging switched off, short-gamma volatility still sits near 50%: that "
     "part is selection. The rest, up to 11 points in thin markets, is the mechanical dealer channel. Most empirical work "
     "cannot tell the two apart.",
     "If the volatility gap between gamma regimes is the same with and without dealer hedging in real data, the mechanical "
     "channel is not doing the work.",
     "Dealer Terminal", "terminal.html"),
    ("II", "Variety beats duration",
     "Capability grows from the variety of worlds you have survived, not from the length of time spent in one.",
     "Learning in a single environment plateaus. Transfer comes from range. A mind, a firm or a country that has seen many regimes "
     "adapts to the next one; one that has seen a single regime for a long time is brittle. Economic complexity says the same of "
     "nations: wealth is the diversity of capabilities.",
     "In The Chamber, a brain that toured 16 different worlds beat brains trained longer in fewer worlds in 7 of 8 trials over "
     "12 simulated years. Learning in one world plateaus at about +35% skill after roughly two decades.",
     "If longer training in a single world matches or beats the many-world tour on unseen exams across seeds, range is not "
     "the engine of capability.",
     "The Chamber", "https://lakelx.github.io/eudaimon-chamber/"),
    ("II", "Survival is a time average",
     "You live one path, not the average of all paths. Size for compounding, not for expected value.",
     "A bet with positive expected value can still ruin the person who takes it repeatedly. Wealth compounds through time, so the "
     "right objective is time-average growth (Kelly, Peters). That is why we exit early, cap size and refuse leverage that the "
     "average says is fine.",
     "Our position discipline already encodes it: the 70% probability-of-profit gate, Kelly sizing, the 20/6 exit (more than 20% "
     "out of the money with under 6 months left: exit or roll), trim at +100%, a maximum of 3 contracts per name. The UAMY "
     "call that expired worthless is the case the rules exist for.",
     "If deriving the rules from time-average log growth (research line E-3) shows they cost growth versus expected-value sizing "
     "on our own book's history, the rules are superstition.",
     "The Codex", "codex.html"),
    ("II", "A published model becomes part of the economy",
     "Forecasts change the behavior they forecast. Any model that is read is also an actor.",
     "Markets are reflexive. When a forecast is published, traders act on it, and the act changes the outcome. A model of the "
     "economy that ignores its own audience is modeling a world that no longer exists once it speaks.",
     "The Market Mind publishes its forecast back into the crowd and measures what that does to skill, regime structure and crash "
     "risk (Working Paper 2026-02). The Hyper Model's language engine reads what the news says about the economy, because narratives "
     "move spending before the data shows it (Shiller 2019).",
     "If publishing the Mind's forecast leaves skill, regime structure and crash frequency statistically unchanged across seeds, "
     "reflexivity is too weak to matter at that scale.",
     "The Market Mind", "market.html"),
    ("III", "Distribute ownership at the start, not the product at the end",
     "Do not fight over the size of the slice. Give the people the oven.",
     "Redistribution patches outcomes after the rent has been taken. Predistribution changes who receives the rent in the first "
     "place: seed every citizen with titled capital at birth and let it compound. A check preserves a person for a season; a "
     "stake changes their standing for good.",
     "In Working Paper 2026-01 (The Bottleneck Republic), redirecting the same asset-building subsidy into universal citizen "
     "stakes, on the same random seeds, cut bottleneck rent from 1.37% to 0.63%, raised the bottom half's wealth share from 2.1% "
     "to 3.8%, and pulled the technological breakthrough from year 44.5 to year 19, in 30 of 30 paired seeds.",
     "If real baby-bond and citizen-fund programs fail to raise the bottom half's wealth share, or the transition speed-up does "
     "not survive a fiscal layer in the model, the Republic loses its economic case.",
     "The Evolutionary Economy", "index.html"),
    ("III", "Ownership must be universal, titled and entrenched",
     "Every stake in one name, for every citizen, with no gate, built so that abolishing it is a visible taking from every family.",
     "Every ownership program in American history worked where it reached and failed where it was gated. Russia handed out paper "
     "deeds without teaching what a deed was worth and got oligarchy in four years. So the design standard is universal, "
     "automatic, individually titled, equity never leverage, education welded on, and entrenched at a size that cannot be "
     "quietly repealed.",
     "The Republic regime in our model seeds the bottom half heavier and titles every stake to a household; its gains appear "
     "across every seed precisely because no household is gated out. The pillars it rests on already work: Connecticut baby "
     "bonds, employee ownership, Norway's citizen fund, auto-enrollment.",
     "If gated, means-tested versions deliver the same ownership gains at lower cost, universality is a preference, not a principle.",
     "The Charter", "codex.html"),
    ("III", "Markets are the servant, never the sovereign",
     "A market economy is a tool. A market society is a corruption.",
     "A movement built on a trading desk must be the first to say what is not for sale: votes, verdicts, offices, organs, children "
     "and the basic dignity of a person. The market allocates capital better than anything else we know. It does not get to "
     "decide what a person is worth.",
     "This is a boundary, not a model output, and we hold it on purpose. Our models price bottlenecks, risk and rent; none of "
     "them prices a vote. Where the Hyper Model reads the economy, it arms judgment and stops; it does not decide.",
     "This one is a moral commitment rather than an empirical claim. Its test is conduct: if the Party ever trades a non-market "
     "good for advantage, it has broken the Charter, and the record should say so.",
     "The Charter", "codex.html"),
    ("III", "Politics is inside the model",
     "Policy is not chosen from outside the economy. Voters, parties and elections are part of the system, and the regime that "
     "wins must be able to keep winning.",
     "A good policy that cannot survive the next election is a bad design. Incumbents pursue ideology when safe and buy votes "
     "before elections when not; voters judge growth, jobs, inflation and their own income. Any reform has to earn its own "
     "re-election.",
     "In the Evolutionary Economy's Democracy regime, nobody picks the policy: two parties compete in a Frey (1978) "
     "politico-economic loop. The Republic platform still speeds the transition (breakthrough at year 23.5 against 44.5), and the "
     "party that defends broad ownership governs a median 68% of years, against 42% for the party that runs on tearing it down.",
     "If, in the Democracy regime, the ownership platform loses office often enough that its gains are repealed before they "
     "compound, the reform does not survive politics and needs redesign.",
     "The Evolutionary Economy", "index.html"),
    ("IV", "Every claim carries its falsifier",
     "A conviction you cannot disprove is a faith. Name, in advance, the evidence that would prove you wrong, and publish it "
     "beside the claim.",
     "That is why every principle on this page ends the way it does. The party that names its own falsifiers cannot be ambushed "
     "by them, and the citizen can check the work instead of trusting the speaker.",
     "Every working paper in our pipeline carries a falsifiers section. Every conviction call is logged with a date and graded "
     "against SPY. The October 21 tier list was graded in public: the rotation call hit, and the SCCO call missed and was logged "
     "as a miss.",
     "If our published falsifiers are written so loosely that no outcome could ever trigger one, this principle is being "
     "violated, and readers should call it out.",
     "Prediction ledger", "hyper.html"),
    ("IV", "Models earn their weight by being right",
     "No theory gets authority by being elegant. It gets weight in proportion to its record, and loses weight when it is wrong.",
     "Govern the way a disciplined desk trades: every signal is a position, every position is marked to market, and capital "
     "flows to the signals that pay. Judge the judgment, grade the graders, publish the accuracy.",
     "The Hyper Model makes eight dated 30-day calls a day and moves each engine's weight with its record (multiplicative "
     "weights). Its backtests are honest: engine hit rates of 41–53%, close to a coin flip, because macro data is a weak "
     "short-term market timer. The Market Mind scores eight theories on what actually happened and learns which fits which market.",
     "If adaptive weights fail to beat equal weights over a year of live calls, the feedback loop adds nothing, and we will say so.",
     "The Hyper Model", "hyper.html"),
    ("IV", "Revise under evidence; concede in public",
     "When the evidence turns, turn with it, in the open. A doctrine that cannot concede a point cannot be trusted with a country.",
     "Conviction and revisability together: certain enough to act, humble enough to be corrected. Every attack our critics land "
     "becomes a design parameter, not a wound.",
     "We withdrew the rigid energy-peg version of the Electron Standard and replaced it with an indexed unit of account (Chile's "
     "Unidad de Fomento), because a hard peg forces pro-cyclical tightening. When debugging the Gamma Ecology showed runaway "
     "bubbles were inflating its results, we cut the headline from 59.5% to 51.6% short-gamma volatility and published the "
     "smaller number.",
     "If the record shows a revision forced by evidence that we did not publish, this principle has failed, and so has the "
     "standing of everything above it.",
     "The Codex", "codex.html"),
]

CREED = ("We own the bottlenecks, so the people own their future. We price time, not just scarcity. We treat the economy as a "
         "living population, not a resting machine. We size for the one path we get to live. We seed at the start instead of "
         "patching at the end. We keep the market a servant. We publish every claim beside the evidence that would break it, "
         "and we let our models earn their authority one graded call at a time.")


def esc(s):
    return html.escape(s, quote=True)


def build_md():
    out = [f"# The Principles of the Eudaimon Economy", f"*{VERSION} · {DATED} · Eudaimon Capitol*", "", f"> **Axiom.** {AXIOM}", "", PREAMBLE, ""]
    n = 0
    for b, title, sub in BOOKS:
        out += [f"## Book {b} · {title}", f"*{sub}*", ""]
        for p in PRINCIPLES:
            if p[0] != b:
                continue
            n += 1
            _, t, st, me, ev, fa, ll, lh = p
            out += [f"### {n}. {t}", f"**{st}**", "", me, "", f"- **In our models:** {ev}", f"- **Falsifier:** {fa}", f"- **See it live:** {ll} ({lh})", ""]
    out += ["## The Creed", "", CREED, "", "---", "Every principle above is generated from `data/build_principles.py` in LaKelX/eudaimon-model. Revisions are versioned and public."]
    return "\n".join(out)


def build_html():
    toc, body = [], []
    n = 0
    for b, title, sub in BOOKS:
        items = []
        for p in PRINCIPLES:
            if p[0] != b:
                continue
            n += 1
            _, t, st, me, ev, fa, ll, lh = p
            ext = ' target="_blank" rel="noopener noreferrer"' if lh.startswith("http") else ""
            toc.append(f'<a href="#p{n}"><span>{n:02d}</span>{esc(t)}</a>')
            items.append(f'''<article class="pr" id="p{n}">
  <div class="num">{n:02d}</div>
  <div class="txt">
    <h3>{esc(t)}</h3>
    <p class="st">{esc(st)}</p>
    <p>{esc(me)}</p>
    <div class="ev"><span class="lbl">In our models</span><p>{esc(ev)}</p><a href="{esc(lh)}"{ext}>See it live: {esc(ll)} →</a></div>
    <div class="fa"><span class="lbl">Falsifier</span><p>{esc(fa)}</p></div>
  </div>
</article>''')
        body.append(f'<section class="book" id="book{b}"><header><span class="bn">BOOK {b}</span><h2>{esc(title)}</h2><p>{esc(sub)}</p></header>{"".join(items)}</section>')
    return TEMPLATE.replace("__TOC__", "".join(toc)).replace("__BODY__", "".join(body)).replace("__AXIOM__", esc(AXIOM)) \
        .replace("__PREAMBLE__", esc(PREAMBLE)).replace("__CREED__", esc(CREED)).replace("__VERSION__", VERSION).replace("__DATED__", DATED) \
        .replace("__COUNT__", str(len(PRINCIPLES)))


TEMPLATE = r'''<!doctype html>
<html lang="en" translate="no">
<head>
<meta charset="utf-8">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 32 32%22%3E%3Crect width=%2232%22 height=%2232%22 rx=%226%22 fill=%22%230b0b0c%22/%3E%3Cpath d=%22M16 5l7 11-7 11-7-11z%22 fill=%22%23c9a75e%22/%3E%3C/svg%3E">
<meta name="google" content="notranslate">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Eudaimon Economic Principles</title>
<meta name="description" content="The laws of the economy Eudaimon built: __COUNT__ principles, each with the evidence from our models and the falsifier that would prove it wrong.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Inter:wght@400;500;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" rel="stylesheet">
<style>
  :root { --bg:#0b0b0c; --panel:#121214; --panel2:#18181b; --line:#26262a; --text:#ecebe7; --muted:#9a978f; --faint:#6d6a64; --gold:#c9a75e; --gold2:#e4c98a;
    --mono:"JetBrains Mono", ui-monospace, Menlo, monospace; --serif:"Source Serif 4", Georgia, serif; }
  * { box-sizing:border-box; }
  html { scroll-behavior:smooth; }
  body { margin:0; background:var(--bg); color:var(--text); font:16px/1.65 Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
  .wrap { max-width:1240px; margin:0 auto; padding:18px 16px 80px; overflow-x:clip; }
  nav.top { display:flex; gap:16px; flex-wrap:wrap; font-size:13px; margin-bottom:28px; }
  nav.top a { color:var(--muted); text-decoration:none; } nav.top a.on { color:var(--gold); }
  .hero { border:1px solid var(--line); border-radius:14px; padding:48px 40px; background:radial-gradient(ellipse at 80% 0%, #2a2414 0%, var(--panel) 55%); position:relative; overflow:hidden; }
  .hero::after { content:""; position:absolute; right:-60px; top:-60px; width:260px; height:260px; border:1px solid #3a3220; transform:rotate(45deg); }
  .kick { font:700 12px var(--mono); letter-spacing:.16em; color:var(--gold); }
  h1 { font:600 clamp(34px,5vw,58px)/1.08 var(--serif); margin:12px 0 22px; max-width:820px; }
  .axiom { font:italic 400 clamp(20px,2.4vw,27px)/1.4 var(--serif); color:var(--gold2); border-left:3px solid var(--gold); padding-left:18px; max-width:860px; margin:0 0 22px; }
  .pre { color:#cfccc4; max-width:780px; margin:0; }
  .meta { margin-top:22px; font:12px var(--mono); color:var(--faint); }
  .layout { display:grid; grid-template-columns:270px minmax(0,1fr); gap:36px; margin-top:34px; }
  @media (max-width:960px) { .layout { grid-template-columns:1fr; } .toc { position:static !important; max-height:none !important; } }
  .toc { position:sticky; top:16px; align-self:start; max-height:calc(100vh - 32px); overflow-y:auto; border:1px solid var(--line); border-radius:12px; background:var(--panel); padding:14px; }
  .toc .h { font:700 11px var(--mono); letter-spacing:.12em; color:var(--muted); margin:6px 0 8px; }
  .toc a { display:flex; gap:10px; padding:5px 6px; border-radius:6px; color:#d6d4ce; text-decoration:none; font-size:13.5px; line-height:1.35; }
  .toc a:hover { background:var(--panel2); color:var(--text); } .toc a span { font:600 11.5px var(--mono); color:var(--gold); min-width:20px; padding-top:1px; }
  .toc .bk { font:700 10.5px var(--mono); letter-spacing:.12em; color:var(--faint); margin:12px 6px 4px; }
  .book { margin-bottom:46px; }
  .book header { border-bottom:1px solid var(--line); padding-bottom:12px; margin-bottom:6px; }
  .bn { font:700 12px var(--mono); letter-spacing:.16em; color:var(--gold); }
  .book h2 { font:600 34px/1.15 var(--serif); margin:4px 0 2px; } .book header p { margin:0; color:var(--muted); font-style:italic; font-family:var(--serif); font-size:18px; }
  .pr { display:grid; grid-template-columns:72px minmax(0,1fr); gap:18px; padding:28px 0; border-bottom:1px solid #1d1d21; scroll-margin-top:16px; }
  .num { font:700 40px/1 var(--mono); color:#3a3220; }
  .pr h3 { font:600 25px/1.25 var(--serif); margin:2px 0 8px; }
  .pr .st { font:500 18.5px/1.5 Inter, sans-serif; color:var(--gold2); margin:0 0 12px; }
  .pr p { margin:0 0 12px; color:#d6d4ce; max-width:780px; }
  .lbl { display:block; font:700 10.5px var(--mono); letter-spacing:.14em; text-transform:uppercase; margin-bottom:4px; }
  .ev { background:var(--panel); border:1px solid var(--line); border-left:3px solid var(--gold); border-radius:0 10px 10px 0; padding:12px 16px; margin:14px 0 10px; max-width:820px; }
  .ev .lbl { color:var(--gold); } .ev p { font-size:15px; margin-bottom:8px; } .ev a { font:600 12.5px var(--mono); color:var(--gold); text-decoration:none; } .ev a:hover { text-decoration:underline; }
  .fa { border:1px dashed #3a3a40; border-radius:10px; padding:10px 16px; max-width:820px; } .fa .lbl { color:var(--muted); } .fa p { font-size:14.5px; margin:0; color:#bdbab2; }
  @media (max-width:600px) { .pr { grid-template-columns:1fr; gap:4px; } .num { font-size:28px; } .hero { padding:32px 20px; } }
  .creed { border:1px solid var(--line); border-radius:14px; padding:40px; background:radial-gradient(ellipse at 20% 100%, #2a2414 0%, var(--panel) 60%); margin-top:10px; }
  .creed p { font:italic 400 clamp(19px,2.2vw,24px)/1.55 var(--serif); color:var(--text); max-width:900px; margin:10px 0 0; }
  .foot { margin-top:22px; font:12.5px var(--mono); color:var(--faint); }
  .foot a { color:var(--muted); }
  @media print { nav.top, .toc { display:none; } .layout { display:block; } body { background:#fff; color:#111; } .hero, .creed, .ev { background:#fff !important; } }
</style>
</head>
<body>
<div class="wrap">
  <nav class="top">
    <a href="index.html">The Evolutionary Economy</a><a href="hyper.html">Hyper Model</a><a href="principles.html" class="on">Principles</a><a href="market.html">The Market Mind</a><a href="lineage.html">The Lineage</a><a href="reality.html">Reality Board</a><a href="codex.html">The Codex</a><a href="terminal.html">Dealer Terminal</a><a href="gex-evo.html">Gamma Ecology</a><a href="field.html">The Field</a><a href="https://lakelx.github.io/eudaimon-chamber/">The Chamber</a>
  </nav>
  <div class="hero">
    <div class="kick">EUDAIMON CAPITOL · __VERSION__</div>
    <h1>The Principles of the Eudaimon Economy</h1>
    <p class="axiom">__AXIOM__</p>
    <p class="pre">__PREAMBLE__</p>
    <div class="meta">__COUNT__ principles · 4 books · each with its evidence and its falsifier · __DATED__</div>
  </div>
  <div class="layout">
    <aside class="toc" aria-label="Contents"><div class="h">CONTENTS</div>__TOC__</aside>
    <main>__BODY__
      <section class="creed"><div class="kick">THE CREED</div><p>__CREED__</p></section>
      <p class="foot">Generated from <a href="https://github.com/LaKelX/eudaimon-model/blob/main/data/build_principles.py">data/build_principles.py</a>. Revisions are versioned and public. Numbers come from seeded simulations and live data on this site; they are research results, not forecasts or investment advice.</p>
    </main>
  </div>
</div>
<script>
// group the contents list by book
(() => { const toc = document.querySelector(".toc"), links = [...toc.querySelectorAll("a")]; const books = [...document.querySelectorAll(".book")];
  books.forEach(b => { const first = b.querySelector(".pr"); const a = links.find(l => l.getAttribute("href") === "#" + first.id); const d = document.createElement("div"); d.className = "bk"; d.textContent = b.querySelector(".bn").textContent + " · " + b.querySelector("h2").textContent.toUpperCase(); toc.insertBefore(d, a); }); })();
</script>
</body>
</html>
'''

if __name__ == "__main__":
    open(os.path.join(ROOT, "principles.html"), "w").write(build_html())
    md_target = os.environ.get("PRINCIPLES_MD", os.path.join(ROOT, "PRINCIPLES.md"))
    open(md_target, "w").write(build_md())
    print("wrote principles.html and", md_target, "·", len(PRINCIPLES), "principles")
