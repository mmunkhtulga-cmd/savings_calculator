"""Steady: a beginner investment guide.  Run with:  streamlit run app.py"""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from engine import (
    DEFAULT_RATES, PRODUCTS, choose_top3, eligibility, evaluate, fixed_path,
    history_stats, load_series, monthly_needed, months_needed, required_return,
)

# palette carried over from the mouse picker
BG, SURFACE, LINE = "#232C33", "#2B363E", "#3A4752"
TEXT, MUTED, TEAL, SKY = "#DADFF7", "#B5B2C2", "#5A7D7C", "#A0C1D1"

st.set_page_config(page_title="Steady: grow your money", page_icon="◼", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;12..96,800&family=Figtree:wght@400;500;600&display=swap');
html, body, .stApp, .stMarkdown, button, input, label, textarea { font-family: 'Figtree','Segoe UI',system-ui,sans-serif; }
h1, h2, h3, .display { font-family: 'Bricolage Grotesque','Segoe UI',system-ui,sans-serif !important; letter-spacing: -0.02em; }
.block-container { max-width: 1180px; padding-top: 2rem; padding-bottom: 4rem; }
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }
.stAppDeployButton, [data-testid="stToolbar"] { display: none; }

.brand { display:flex; align-items:baseline; gap:14px; margin-bottom: 4px; }
.brand .logo { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:800; font-size:2rem; color:#DADFF7; letter-spacing:-0.03em; }
.brand .tag { color:#B5B2C2; font-size:1rem; }

.steps { display:flex; gap:10px; margin: 18px 0 26px 0; }
.steps .s { flex:1; }
.steps .sq { height:44px; background:#2B363E; border:1px solid #3A4752; border-radius:4px; display:flex; align-items:center; padding-left:14px;
  font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; color:#B5B2C2; font-size:1.05rem; }
.steps .s.done .sq { background:#5A7D7C; border-color:#5A7D7C; color:#DADFF7; }
.steps .s.now .sq { background:#DADFF7; border-color:#DADFF7; color:#232C33; }
.steps .lab { margin-top:6px; font-size:.85rem; color:#B5B2C2; }
.steps .s.now .lab { color:#DADFF7; font-weight:600; }

.q-title { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:2.1rem; line-height:1.1; margin: 0 0 6px 0; color:#DADFF7; }
.q-sub { color:#B5B2C2; margin-bottom: 18px; font-size:1.02rem; max-width: 60ch; }
.hint { background:#2B363E; border-left:4px solid #5A7D7C; padding:12px 16px; border-radius:2px; color:#DADFF7; margin: 10px 0 4px 0; max-width: 64ch; }

div[data-testid="stButton"] button { border-radius:4px; font-weight:600; padding: .55rem 1.3rem; }
button[data-testid="stBaseButton-primary"], div[data-testid="stButton"] button[kind="primary"] { background:#5A7D7C; border:1px solid #5A7D7C; color:#DADFF7; }
button[data-testid="stBaseButton-primary"]:hover { background:#6a8f8e; border-color:#6a8f8e; color:#fff; }
button[data-testid="stBaseButton-secondary"], div[data-testid="stButton"] button[kind="secondary"] { background:transparent; border:1px solid #3A4752; color:#DADFF7; }
button[data-testid="stBaseButton-secondary"]:hover { border-color:#A0C1D1; color:#A0C1D1; }

/* results */
.hero { display:grid; grid-template-columns: 1.7fr 1fr; gap:18px; margin: 6px 0 22px 0; }
.hero .main { background:#2B363E; border:1px solid #3A4752; border-radius:4px; padding:26px 28px; }
.hero .kicker { color:#A0C1D1; font-weight:600; margin-bottom:8px; }
.hero h2 { font-size:2.15rem; line-height:1.08; margin:0 0 10px 0; color:#DADFF7; font-weight:800; }
.hero p { color:#B5B2C2; margin:0; font-size:1.05rem; max-width:62ch; line-height:1.5; }
.hero .side { display:grid; grid-template-columns: 1fr 1fr; gap:12px; }
.box { background:#2B363E; border:1px solid #3A4752; border-radius:4px; padding:14px; display:flex; flex-direction:column; justify-content:flex-end; min-height:112px; }
.box b { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-size:1.55rem; line-height:1.05; color:#DADFF7; }
.box span { color:#B5B2C2; font-size:.85rem; margin-top:4px; }
.box.accent { background:#5A7D7C; border-color:#5A7D7C; }
.box.accent span { color:#DADFF7; }

.fix { display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; margin: 0 0 22px 0; }
.fix .box { min-height:120px; }
.fix-title { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:1.2rem; margin: 6px 0 10px 0; }

.sec { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:1.5rem; margin: 26px 0 4px 0; color:#DADFF7; }
.sec-sub { color:#B5B2C2; margin-bottom: 14px; }

.cards { display:grid; gap:14px; align-items:stretch; }
.card { background:#2B363E; border:1px solid #3A4752; border-radius:4px; padding:18px 18px 16px 18px; height:100%; }
.card.first { border:2px solid #5A7D7C; }
.card .role { display:inline-block; background:#3A4752; color:#DADFF7; border-radius:2px; padding:3px 9px; font-size:.82rem; font-weight:600; }
.card.first .role { background:#5A7D7C; }
.card h3 { min-height:2.3em; margin:12px 0 8px 0; font-size:1.5rem; line-height:1.1; font-weight:700; color:#DADFF7; }
.risk { display:flex; align-items:center; gap:8px; color:#B5B2C2; font-size:.88rem; margin-bottom:10px; }
.risk .sqs { display:flex; gap:4px; }
.risk i { width:16px; height:16px; background:#3A4752; display:block; border-radius:2px; }
.risk i.on { background:#A0C1D1; }
.card p.plain { color:#DADFF7; font-size:.98rem; line-height:1.45; margin:0 0 14px 0; min-height:5.6em; }
.tiles { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
.tile { aspect-ratio: 1.15/1; background:#232C33; border:1px solid #3A4752; border-radius:3px; padding:10px; display:flex; flex-direction:column; justify-content:flex-end; }
.tile b { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-size:1.35rem; line-height:1.05; color:#DADFF7; }
.tile span { color:#B5B2C2; font-size:.78rem; margin-top:4px; line-height:1.2; }
.tile.good { background:#5A7D7C; border-color:#5A7D7C; }
.tile.good span { color:#DADFF7; }
.tile.mid { background:#3b5a66; border-color:#3b5a66; }
.tile.mid span { color:#DADFF7; }
.card .basis { color:#B5B2C2; font-size:.82rem; margin-top:10px; line-height:1.35; }
.card .watch { color:#B5B2C2; font-size:.88rem; margin-top:10px; padding-top:10px; border-top:1px solid #3A4752; line-height:1.4; }
.card .watch b { color:#DADFF7; }

.report { background:#2B363E; border:1px solid #3A4752; border-radius:4px; padding:20px 26px; }
.report ul { margin:0; padding-left:1.1rem; }
.report li { margin: 8px 0; line-height:1.5; color:#DADFF7; max-width: 86ch; }
.report li b { color:#A0C1D1; }
.foot { color:#B5B2C2; font-size:.85rem; margin-top: 30px; max-width: 80ch; }
@media (max-width: 900px) { .cards { grid-template-columns: 1fr !important; } .hero { grid-template-columns: 1fr; } .fix { grid-template-columns: 1fr; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------- helpers
def mnt(x: float) -> str:
    return f"₮{x:,.0f}"


def mnt_short(x: float) -> str:
    if x >= 1e9:
        return f"₮{x / 1e9:.1f}B"
    if x >= 1e6:
        return f"₮{x / 1e6:.1f}M"
    if x >= 1e3:
        return f"₮{x / 1e3:.0f}K"
    return f"₮{x:.0f}"


def pct(x: float, digits: int = 0) -> str:
    return f"{x * 100:.{digits}f}%"


def when_label(years: float) -> str:
    months = int(round(years * 12))
    if months < 12:
        return f"{months} months"
    y, m = divmod(months, 12)
    out = f"{y} year" + ("s" if y != 1 else "")
    return out + (f" {m} months" if m else "")


@st.cache_data
def get_series():
    return load_series()


def show_chart(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:  # older Streamlit
        st.altair_chart(chart, use_container_width=True)


GOALS = ["Electronics", "Car", "Tuition", "House", "Travel", "Something else"]
GOAL_TIPS = {
    "Electronics": "Phones and laptops lose value fast, so this is a short goal. Keep the money safe and buy when you can pay in full.",
    "Car": "Prices and running costs add up: insurance, fuel and repairs come on top of the price tag.",
    "Tuition": "Tuition has a fixed date you can't move. Money like this should be protected, not gambled.",
    "House": "Houses are big, long goals. A down payment is the first target, and the number is usually larger than people expect.",
    "Travel": "Usually a short goal. A plain, safe place for the money is the right tool here.",
    "Something else": "Whatever it is, the same rule applies: the sooner you need the money, the safer it should be.",
}
STEPS = ["Goal", "Time", "Amount", "Money type"]

DEFAULT_ANS = dict(
    goal_type="Electronics", goal_name="", years=3.0, goal=20_000_000, start=1_000_000,
    income=2_000_000, monthly=450_000, bonds=True, money="need", adj=False,
)

if "ans" not in st.session_state:
    st.session_state.ans = dict(DEFAULT_ANS)
    st.session_state.step = 1
    st.session_state.rates_pct = {k: v * 100 for k, v in DEFAULT_RATES.items()}
ans = st.session_state.ans


def go(step: int):
    st.session_state.step = step
    st.rerun()


# ------------------------------------------------------------------------ header
def header(step: int):
    st.markdown(
        '<div class="brand"><span class="logo">Steady</span>'
        '<span class="tag">Where could your money go? Real market history, plain English.</span></div>',
        unsafe_allow_html=True,
    )
    if step <= 4:
        cells = []
        for i, label in enumerate(STEPS, start=1):
            cls = "done" if i < step else "now" if i == step else ""
            cells.append(f'<div class="s {cls}"><div class="sq">{i}</div><div class="lab">{label}</div></div>')
        st.markdown(f'<div class="steps">{"".join(cells)}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------------------ wizard
def step_goal():
    st.markdown('<div class="q-title">What are you saving for?</div>'
                '<div class="q-sub">Pick the closest one. This helps us choose sensible defaults.</div>',
                unsafe_allow_html=True)
    goal = st.pills("Goal", GOALS, default=ans["goal_type"], key="w_goal", label_visibility="collapsed")
    goal = goal or ans["goal_type"]
    st.markdown(f'<div class="hint">{GOAL_TIPS[goal]}</div>', unsafe_allow_html=True)
    name = st.text_input("Give it a name (optional)", value=ans["goal_name"], key="w_name",
                         placeholder="e.g. New laptop for uni")
    if st.button("Next", type="primary"):
        ans.update(goal_type=goal, goal_name=name.strip())
        go(2)


def horizon_note(y: float) -> str:
    if y < 1:
        return "Under a year: only the safest options make sense. The stock market can fall 20% in a few months and you wouldn't have time to recover."
    if y < 3:
        return "1 to 3 years: still safe-money territory. Stocks can lose money over a stretch this short, so we won't suggest them."
    if y < 5:
        return "3 to 5 years: a small amount of stocks starts to make sense, if you can handle some ups and downs."
    if y < 10:
        return "5 to 10 years: enough time for stocks to ride out most dips."
    return "10+ years: this is where stocks have historically done their best work, because time smooths out the bad years."


def step_time():
    st.markdown('<div class="q-title">When do you need the money?</div>'
                '<div class="q-sub">The deadline decides how much risk is sensible. Short deadline, safer money.</div>',
                unsafe_allow_html=True)
    years = st.slider("Years from now", 0.5, 20.0, float(ans["years"]), 0.5, format="%g years", key="w_years")
    st.markdown(f'<div class="hint">{horizon_note(years)}</div>', unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 1, 6])
    if c1.button("Back"):
        ans.update(years=years)
        go(1)
    if c2.button("Next", type="primary"):
        ans.update(years=years)
        go(3)


def step_amount():
    st.markdown('<div class="q-title">How much, and how fast can you save?</div>'
                '<div class="q-sub">Rough numbers are fine. You can change them later.</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    goal = c1.number_input("Goal amount (₮)", 100_000, 5_000_000_000, int(ans["goal"]), 500_000, format="%d", key="w_goal_amt")
    start = c2.number_input("Already saved (₮)", 0, 5_000_000_000, int(ans["start"]), 100_000, format="%d", key="w_start")
    c3, c4 = st.columns(2)
    income = c3.number_input("Monthly income (₮)", 0, 100_000_000, int(ans["income"]), 100_000, format="%d", key="w_income")
    monthly = c4.number_input("You can save per month (₮)", 0, 100_000_000, int(ans["monthly"]), 50_000, format="%d", key="w_monthly")
    bonds = st.toggle("Include government bonds as an option", value=bool(ans["bonds"]), key="w_bonds")

    months = int(round(ans["years"] * 12))
    problem = None
    if income and monthly > income:
        problem = "You can't save more than you earn. Lower the monthly amount."
    elif income:
        share = monthly / income
        saved_alone = start + monthly * months
        note = f"That is {share * 100:.0f}% of your income. By your deadline you'd have put aside {mnt(saved_alone)} on your own, before any growth."
        if share > 0.5:
            note += " Saving more than half of what you earn is hard to keep up, so be honest with yourself."
        st.markdown(f'<div class="hint">{note}</div>', unsafe_allow_html=True)
    if problem:
        st.warning(problem)
    c5, c6, _ = st.columns([1, 1.4, 6])
    if c5.button("Back"):
        ans.update(goal=goal, start=start, income=income, monthly=monthly, bonds=bonds)
        go(2)
    if c6.button("Next", type="primary", disabled=bool(problem)):
        ans.update(goal=goal, start=start, income=income, monthly=monthly, bonds=bonds)
        go(4)


def step_money():
    st.markdown('<div class="q-title">What kind of money is this?</div>'
                '<div class="q-sub">This decides how much risk is okay.</div>', unsafe_allow_html=True)
    options = ["I need it by the deadline", "Spare money I can leave alone"]
    captions = [
        "It has a job to do on a set date (tuition, a purchase). We keep risk low.",
        "If it dips for a while, you won't panic or need to pull it out. We can include growth options.",
    ]
    idx = 0 if ans["money"] == "need" else 1
    choice = st.radio("Money type", options, index=idx, captions=captions, key="w_money", label_visibility="collapsed")
    c1, c2, _ = st.columns([1, 1.8, 6])
    if c1.button("Back"):
        ans.update(money="need" if choice == options[0] else "spare")
        go(3)
    if c2.button("Show my plan", type="primary"):
        ans.update(money="need" if choice == options[0] else "spare")
        go(5)


# ----------------------------------------------------------------------- results
def risk_squares(n: int) -> str:
    return "".join(f'<i class="{"on" if i < n else ""}"></i>' for i in range(5))


def tile(value: str, label: str, cls: str = "") -> str:
    return f'<div class="tile {cls}"><b>{value}</b><span>{label}</span></div>'


def card_html(role: str, o, first: bool, years: float, infl: float) -> str:
    p = o.product
    deflate = (1 + infl) ** years
    if o.product.kind == "fixed":
        hit = "Yes" if o.reaches_goal else "Not quite"
        tiles = [
            tile(hit, "Reaches your goal?", "good" if o.reaches_goal else ""),
            tile(mnt_short(o.final_typ), "You'd have"),
            tile(pct(o.rate, 1), "Yearly rate (edit below)"),
            tile(mnt_short(o.final_typ / deflate), "In today's prices"),
        ]
        basis = "Steady rate assumed. If your bank changes the rate, the result changes too."
    else:
        cls = "good" if o.chance >= 0.7 else "mid" if o.chance >= 0.4 else ""
        shown = "95%+" if o.chance > 0.95 else pct(o.chance)
        tiles = [
            tile(shown, "Past runs that reached your goal", cls),
            tile(mnt_short(o.final_typ), "Typical result"),
            tile(mnt_short(o.final_bad), "Bad case (1 in 10)"),
            tile(mnt_short(o.final_good), "Good case (1 in 10)"),
        ]
        wy = o.window_years
        basis = (f"Replays {o.runs} real start dates over {when_label(wy)} of history. "
                 f"Typical result in today's prices: {mnt_short(o.final_typ / deflate)}.")
        if wy * 12 < years * 12 - 0.5:
            basis += " History is shorter than your time frame, so the rest continues at that period's average."
        if o.runs < 60:
            basis += " Few start dates and one market cycle: a rough guide only."
        basis += " Past runs never guarantee the future."
    return (
        f'<div class="card {"first" if first else ""}">'
        f'<span class="role">{role}</span><h3>{p.name}</h3>'
        f'<div class="risk"><span>Risk</span><span class="sqs">{risk_squares(p.risk)}</span></div>'
        f'<p class="plain">{p.plain}</p>'
        f'<div class="tiles">{"".join(tiles)}</div>'
        f'<div class="basis">{basis}</div>'
        f'<div class="watch"><b>Watch out:</b> {p.watch_out}</div></div>'
    )


def growth_chart(o, goal_eff: float, start: float, monthly: float, months: int):
    years = np.arange(months + 1) / 12
    df = pd.DataFrame({"years": years, "bad": o.path_bad, "typ": o.path_typ, "good": o.path_good})
    alone = fixed_path(start, monthly, 0.0, months)
    names = ["With growth (typical)", "Saved by you, no growth"]
    long = pd.concat([
        pd.DataFrame({"years": years, "value": o.path_typ, "series": names[0]}),
        pd.DataFrame({"years": years, "value": alone, "series": names[1]}),
    ])
    x = alt.X("years:Q", title="Years from now", axis=alt.Axis(tickMinStep=1 if months > 24 else 0.5))
    y_axis = alt.Axis(labelExpr="'₮' + format(datum.value, '~s')", title=None)
    layers = []
    if o.product.kind == "history":
        layers.append(alt.Chart(df).mark_area(opacity=0.35, color=TEAL).encode(
            x=x, y=alt.Y("bad:Q", axis=y_axis), y2="good:Q"))
    layers.append(alt.Chart(long).mark_line(strokeWidth=3).encode(
        x=x, y=alt.Y("value:Q", axis=y_axis),
        color=alt.Color("series:N", scale=alt.Scale(domain=names, range=[SKY, MUTED]),
                        legend=alt.Legend(orient="top", title=None, labelColor=TEXT, symbolType="stroke")),
        strokeDash=alt.StrokeDash("series:N", scale=alt.Scale(domain=names, range=[[1, 0], [6, 4]]), legend=None)))
    goal_df = pd.DataFrame({"y": [goal_eff]})
    layers.append(alt.Chart(goal_df).mark_rule(color=TEXT, strokeDash=[2, 3], size=2).encode(y="y:Q"))
    layers.append(alt.Chart(goal_df).mark_text(align="left", dx=6, dy=-8, color=TEXT, fontWeight="bold").encode(
        y="y:Q", x=alt.value(2), text=alt.value(f"Goal {mnt_short(goal_eff)}")))
    chart = (alt.layer(*layers).properties(height=330)
             .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE, tickColor=LINE)
             .configure_view(stroke=None).configure(background="transparent"))
    show_chart(chart)


def results():
    S = get_series()
    years = float(ans["years"])
    months = int(round(years * 12))
    goal, start, monthly = float(ans["goal"]), float(ans["start"]), float(ans["monthly"])
    label = ans["goal_name"] or ans["goal_type"]
    rp = st.session_state.rates_pct

    # layout slots, filled in this order so settings are read before the numbers are used
    c_toggle = st.container()
    c_hero = st.container()
    c_fix = st.container()
    c_picks = st.container()
    c_chart = st.container()
    c_report = st.container()
    c_more = st.container()

    with c_more:
        st.markdown('<div class="sec">Under the hood</div><div class="sec-sub">Change the assumptions or see where the numbers come from.</div>', unsafe_allow_html=True)
        with st.expander("Rates I assumed (edit these)"):
            st.caption("Savings, term deposit and bond rates are rough placeholders. Check what your bank and the government actually offer today. "
                       "Inflation is the Bank of Mongolia's August 2026 figure.")
            a, b, c, d = st.columns(4)
            rp["savings"] = a.number_input("Savings account (% a year)", 0.0, 50.0, float(rp["savings"]), 0.5, key="rate_savings")
            rp["term"] = b.number_input("Term deposit (% a year)", 0.0, 50.0, float(rp["term"]), 0.5, key="rate_term")
            rp["bonds"] = c.number_input("Government bonds (% a year)", 0.0, 50.0, float(rp["bonds"]), 0.5, key="rate_bonds")
            rp["inflation"] = d.number_input("Inflation (% a year)", 0.0, 50.0, float(rp["inflation"]), 0.5, key="rate_infl")
    rates = {k: v / 100 for k, v in rp.items()}
    infl = rates["inflation"]

    with c_toggle:
        ans["adj"] = st.toggle("Plan for prices going up", value=bool(ans["adj"]), key="r_adj",
                               help="Things cost more later. This raises your goal by the inflation rate so you save enough for the price you'll actually pay.")
    goal_eff = goal * (1 + infl) ** years if ans["adj"] else goal

    # ---- core numbers
    need = required_return(goal_eff, start, monthly, months)
    saved_alone = fixed_path(start, monthly, 0.0, months)[-1]
    safe_rates = [rates["term"]] + ([rates["bonds"]] if ans["bonds"] and years >= 1 else [])
    best_safe = max(safe_rates)

    outs = []
    for p in PRODUCTS:
        ok, _why = eligibility(p, years, ans["money"], ans["bonds"])
        if ok:
            outs.append(evaluate(p, goal_eff, start, monthly, months, rates, S))
    top = choose_top3(outs, ans["money"], years)

    # ---- hero
    if need <= 0:
        kicker, head = f"Your goal: {label}", "You can get there by saving alone."
        sub = (f"Putting aside {mnt(monthly)} a month gets you {mnt(saved_alone)} in {when_label(years)}. "
               "Growth makes it faster, but it isn't required.")
        need_txt = "0%"
    elif need > 0.6:
        kicker, head = f"Your goal: {label}", "This goal is too big for this time frame."
        sub = ("No normal investment grows money fast enough to cover the gap. Chasing it with risky bets usually ends in losses. "
               "Below are three ways to fix it.")
        need_txt = "60%+" if np.isinf(need) else pct(need)
    elif need <= best_safe:
        kicker, head = f"Your goal: {label}", f"Your money needs to grow about {pct(need)} a year."
        sub = "That is within reach of safe options like deposits or bonds, so you don't need to gamble."
        need_txt = pct(need)
    elif need <= best_safe + 0.08:
        kicker, head = f"Your goal: {label}", f"Your money needs to grow about {pct(need)} a year."
        sub = "Safe options fall a bit short. You'd need some stocks and a fair amount of luck, or a small change to the plan."
        need_txt = pct(need)
    else:
        kicker, head = f"Your goal: {label}", f"Your money needs to grow about {pct(need)} a year."
        sub = "That is a stretch. Even stocks only reach this in their best years, so consider the fixes below."
        need_txt = pct(need)

    with c_hero:
        st.markdown(
            f'<div class="hero"><div class="main"><div class="kicker">{kicker}</div><h2>{head}</h2><p>{sub}</p></div>'
            f'<div class="side">'
            f'<div class="box accent"><b>{mnt_short(goal_eff)}</b><span>Goal{" (adjusted for prices)" if ans["adj"] else ""}</span></div>'
            f'<div class="box"><b>{when_label(years)}</b><span>Time frame</span></div>'
            f'<div class="box"><b>{mnt_short(monthly)}</b><span>Saved per month</span></div>'
            f'<div class="box"><b>{need_txt}</b><span>Yearly growth needed</span></div>'
            f'</div></div>', unsafe_allow_html=True)

    # ---- fixes if nothing reaches the goal
    reached = any(o.chance >= 0.4 for _, o in top)
    if not reached:
        more_month = monthly_needed(goal_eff, start, best_safe, months)
        m_needed = months_needed(goal_eff, start, monthly, best_safe)
        reachable = fixed_path(start, monthly, best_safe, months)[-1]
        wait = ("more than 50 years" if m_needed is None else when_label(m_needed / 12))
        with c_fix:
            st.markdown(f'<div class="fix-title">Three ways to close the gap (using the safest rate, {pct(best_safe, 1)})</div>'
                        f'<div class="fix">'
                        f'<div class="box"><b>{mnt_short(more_month)}</b><span>Save this much per month instead</span></div>'
                        f'<div class="box"><b>{wait}</b><span>Or wait this long and keep saving {mnt_short(monthly)}</span></div>'
                        f'<div class="box"><b>{mnt_short(reachable)}</b><span>Or aim for this amount by your deadline</span></div>'
                        f'</div>', unsafe_allow_html=True)

    # ---- picks
    with c_picks:
        title = "Your top picks" if reached else "The closest options"
        sub_t = ("Ordered by the least risk that still gets you there." if ans["money"] == "need" or years < 3
                 else "One safe, one balanced, one growth pick, so you can see the trade-off.")
        st.markdown(f'<div class="sec">{title}</div><div class="sec-sub">{sub_t}</div>', unsafe_allow_html=True)
        if top:
            cards = "".join(card_html(role, o, i == 0, years, infl) for i, (role, o) in enumerate(top))
            st.markdown(f'<div class="cards" style="grid-template-columns: repeat({len(top)}, 1fr);">{cards}</div>',
                        unsafe_allow_html=True)
        if len(top) < 3 and top:
            st.caption("Fewer than three options are shown because the rest are too risky for this time frame or money type.")

    # ---- growth chart
    with c_chart:
        if top:
            st.markdown('<div class="sec">How it could grow</div>'
                        '<div class="sec-sub">The shaded area runs from the bad case to the good case. The dotted line is your goal.</div>',
                        unsafe_allow_html=True)
            names = [o.product.name for _, o in top]
            pick = st.radio("Show growth for", names, horizontal=True, label_visibility="collapsed", key="r_chart_pick")
            chosen = next(o for _, o in top if o.product.name == pick)
            growth_chart(chosen, goal_eff, start, monthly, months)

    # ---- short report
    bullets = []
    bullets.append(f"<b>The plan:</b> save {mnt(monthly)} a month for {when_label(years)} towards {mnt(goal_eff)}"
                   + (f", starting with {mnt(start)}." if start else "."))
    bullets.append(f"<b>On your own:</b> that adds up to {mnt_short(saved_alone)} with no growth at all.")
    if top:
        role, o = top[0]
        if o.product.kind == "fixed":
            verdict = f"would end near {mnt_short(o.final_typ)}"
        else:
            verdict = f"typically ends near {mnt_short(o.final_typ)} (bad case {mnt_short(o.final_bad)})"
        bullets.append(f"<b>Best fit:</b> {o.product.name} {verdict}.")
    bullets.append(f"<b>Reality check:</b> prices are rising about {pct(infl, 1)} a year in this model. "
                   f"{mnt_short(goal)} of stuff today would cost about {mnt_short(goal * (1 + infl) ** years)} in {when_label(years)}. "
                   f"{'Your goal is already adjusted for this.' if ans['adj'] else 'Turn on “Plan for prices going up” to include this.'}")
    if ans["money"] == "need":
        bullets.append("<b>Rule of thumb:</b> money you need on a date belongs somewhere boring. Boring is the feature.")
    else:
        bullets.append("<b>Rule of thumb:</b> only put spare money in stocks, and don't touch it when the market drops. Selling in a dip is how people lose.")
    with c_report:
        st.markdown('<div class="sec">Your plan in 30 seconds</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="report"><ul>{"".join(f"<li>{b}</li>" for b in bullets)}</ul></div>', unsafe_allow_html=True)

    # ---- more
    with c_more:
        with st.expander("Why not the other options?"):
            shown = {o.product.key for _, o in top}
            lines = []
            for p in PRODUCTS:
                if p.key in shown:
                    continue
                ok, why = eligibility(p, years, ans["money"], ans["bonds"])
                if ok:
                    extra = ""
                    if p.kind == "history" and p.key == "mse" and S["mse"].years < 10:
                        extra = f" Only {S['mse'].years:.0f} years of history, so its numbers are shakier."
                    lines.append(f"**{p.name}:** eligible, but others fit your goal better.{extra}")
                else:
                    lines.append(f"**{p.name}:** {why}")
            st.markdown("\n\n".join(lines) if lines else "All options are shown above.")

        with st.expander("Words explained"):
            st.markdown(
                "**Return / yield:** how much your money grows in a year, as a percentage.  \n"
                "**Inflation:** prices rising. If your money grows 8% but prices rise 12%, you can buy less than before.  \n"
                "**Bond:** you lend money to the government (or a company). They pay interest and return your money on a set date.  \n"
                "**Term deposit:** a bank account where you lock the money for a fixed time in return for a better rate.  \n"
                "**Index (like the MSE Top 20 or S&P 500):** a scoreboard that tracks a group of big companies together, so you aren't betting on one.  \n"
                "**Risk:** how much the value can swing, including downwards.  \n"
                "**Bad case / good case:** we replay history from every possible start month. Bad case is the 1-in-10 worst result, good case the 1-in-10 best."
            )

        with st.expander("About the data"):
            mse, sp = S["mse"], S["sp"]
            rows = []
            for s in (mse, sp):
                h = history_stats(s)
                rows.append({
                    "Series": f"{s.name} ({s.currency})",
                    "History": f"{h['from']:%b %Y} to {h['to']:%b %Y}",
                    "Average per year": pct(h["avg_year"], 1),
                    "Biggest fall": f"{pct(h['worst_drop'])} ({h['worst_drop_when']:%b %Y})",
                    "Worst calendar year": pct(h["worst_year"]),
                    "Best calendar year": pct(h["best_year"]),
                })
            st.dataframe(pd.DataFrame(rows), hide_index=True)
            both = pd.concat([mse.level.rename("MSE Top 20"), sp.level.rename("S&P 500 (rebuilt)")], axis=1, sort=True)
            both = both.loc[both.dropna().index[0]:].dropna()
            both = (both / both.iloc[0] * 100).reset_index().melt("date", var_name="series", value_name="value")
            chart = (alt.Chart(both).mark_line(strokeWidth=2.5).encode(
                x=alt.X("date:T", title=None), y=alt.Y("value:Q", title="Growth of 100 since the start"),
                color=alt.Color("series:N", scale=alt.Scale(range=[SKY, MUTED]),
                                legend=alt.Legend(orient="top", title=None, labelColor=TEXT, symbolType="stroke")))
                .properties(height=260)
                .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE)
                .configure_view(stroke=None).configure(background="transparent"))
            show_chart(chart)
            st.markdown(
                f"- **MSE Top 20:** {mse.note} The newest data point in this draft is {mse.level.index[-1]:%b %Y}. Currency: tugrik.\n"
                f"- **S&P 500:** {sp.note} Currency: US dollars, so tugrik exchange-rate moves aren't included yet.\n"
                "- Past results don't promise future ones. A stretch of years can look amazing and the next one can lose money.\n"
                "- Fixed products (savings, deposit, bonds) use the rates you set above, not historical data."
            )

    st.markdown('<div class="foot">Steady is a learning tool, not financial advice. Numbers are estimates built from past data and rough rate assumptions.</div>',
                unsafe_allow_html=True)
    b1, b2, _ = st.columns([2, 1.3, 5])
    if b1.button("Change my answers"):
        go(1)
    if b2.button("Start over"):
        st.session_state.ans = dict(DEFAULT_ANS)
        go(1)


# -------------------------------------------------------------------------- main
step = st.session_state.step
header(step)
if step == 1:
    step_goal()
elif step == 2:
    step_time()
elif step == 3:
    step_amount()
elif step == 4:
    step_money()
else:
    results()
