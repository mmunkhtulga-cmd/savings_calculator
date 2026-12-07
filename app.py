"""Steady: a beginner investment guide.  Run with:  streamlit run app.py

Flow: 4 question steps -> page 1 (your plan + top 3 picks) -> page 2 (analysis).
"""
from __future__ import annotations

from datetime import date

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from storage import GuestStore, MAX_GOALS, SqliteStore, user_key
from engine import (
    DEFAULT_RATES, PRODUCTS, choose_top3, eligibility, evaluate, fixed_path,
    history_stats, load_rates, load_series, monthly_needed, months_needed, required_return,
)

# white on black with a gold accent
BG, SURFACE, LINE = "#0B0B0D", "#16161A", "#2C2C33"
TEXT, MUTED, GOLD, ORANGE = "#FFFFFF", "#A9A9B3", "#FFC629", "#FF8A3D"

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
.brand .logo { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:800; font-size:2rem; color:#FFC629; letter-spacing:-0.03em; }
.brand .tag { color:#A9A9B3; font-size:1rem; }

.steps { display:flex; gap:10px; margin: 18px 0 26px 0; }
.steps .s { flex:1; }
.steps .sq { height:44px; background:#16161A; border:1px solid #2C2C33; border-radius:4px; display:flex; align-items:center; padding-left:14px;
  font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; color:#A9A9B3; font-size:1.05rem; }
.steps .s.done .sq { background:#16161A; border-color:#FFC629; color:#FFC629; }
.steps .s.now .sq { background:#FFC629; border-color:#FFC629; color:#0B0B0D; }
.steps .lab { margin-top:6px; font-size:.85rem; color:#A9A9B3; }
.steps .s.now .lab { color:#FFFFFF; font-weight:600; }

.q-title { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:2.1rem; line-height:1.1; margin: 0 0 6px 0; color:#FFFFFF; }
.q-sub { color:#A9A9B3; margin-bottom: 18px; font-size:1.02rem; max-width: 60ch; }
.hint { background:#16161A; border-left:4px solid #FFC629; padding:12px 16px; border-radius:2px; color:#FFFFFF; margin: 10px 0 4px 0; max-width: 64ch; }

div[data-testid="stButton"] button { border-radius:4px; font-weight:700; padding: .55rem 1.3rem; }
button[data-testid="stBaseButton-primary"], div[data-testid="stButton"] button[kind="primary"] { background:#FFC629; border:1px solid #FFC629; color:#0B0B0D; }
button[data-testid="stBaseButton-primary"]:hover { background:#FFD75E; border-color:#FFD75E; color:#0B0B0D; }
button[data-testid="stBaseButton-primary"] p { color:#0B0B0D; }
button[data-testid="stBaseButton-secondary"], div[data-testid="stButton"] button[kind="secondary"] { background:transparent; border:1px solid #2C2C33; color:#FFFFFF; }
button[data-testid="stBaseButton-secondary"]:hover { border-color:#FFC629; color:#FFC629; }
[data-testid="stCaptionContainer"] { color:#A9A9B3; }
div[data-testid="stButton"] button:disabled { opacity:.4; cursor:not-allowed; }

/* results */
.hero { display:grid; grid-template-columns: 1.6fr 1fr; gap:18px; margin: 6px 0 22px 0; }
.hero .main { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:26px 28px; }
.hero .kicker { color:#FFC629; font-weight:700; margin-bottom:8px; }
.hero h2 { font-size:2.15rem; line-height:1.08; margin:0 0 10px 0; color:#FFFFFF; font-weight:800; }
.hero p { color:#A9A9B3; margin:0; font-size:1.05rem; max-width:62ch; line-height:1.5; }
.hero .side { display:grid; grid-template-columns: 1fr 1fr; gap:12px; }
.box { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:14px; display:flex; flex-direction:column; justify-content:flex-end; min-height:112px; overflow:hidden; }
.box b { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-size:1.55rem; line-height:1.05; color:#FFFFFF; white-space:nowrap; }
.box b.sm { font-size:1.25rem; } .box b.xs { font-size:1.05rem; }
.box span { color:#A9A9B3; font-size:.85rem; margin-top:4px; }
.box.accent { background:#FFC629; border-color:#FFC629; }
.box.accent b { color:#0B0B0D; } .box.accent span { color:#0B0B0D; }

.fix { display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; margin: 0 0 22px 0; }
.fix .box { min-height:120px; }
.fix-title { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:1.2rem; margin: 6px 0 10px 0; }

.sec { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-weight:700; font-size:1.5rem; margin: 26px 0 4px 0; color:#FFFFFF; }
.sec-sub { color:#A9A9B3; margin-bottom: 14px; }

.cards { display:grid; gap:14px; align-items:stretch; }
.card { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:18px 18px 16px 18px; height:100%; }
.card.first { border:2px solid #FFC629; }
.card .role { display:inline-block; background:#2C2C33; color:#FFFFFF; border-radius:2px; padding:3px 9px; font-size:.82rem; font-weight:700; }
.card.first .role { background:#FFC629; color:#0B0B0D; }
.card h3 { min-height:2.3em; margin:12px 0 8px 0; font-size:1.5rem; line-height:1.1; font-weight:700; color:#FFFFFF; }
.risk { display:flex; align-items:center; gap:8px; color:#A9A9B3; font-size:.88rem; margin-bottom:10px; }
.risk .sqs { display:flex; gap:4px; }
.risk i { width:16px; height:16px; background:#2C2C33; display:block; border-radius:2px; }
.risk i.on { background:#FFC629; }
.card p.plain { color:#FFFFFF; font-size:.98rem; line-height:1.45; margin:0 0 14px 0; min-height:5.8em; }
.tiles { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
.tile { aspect-ratio: 1.15/1; background:#0B0B0D; border:1px solid #2C2C33; border-radius:3px; padding:10px; display:flex; flex-direction:column; justify-content:flex-end; overflow:hidden; }
.tile b { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-size:1.35rem; line-height:1.05; color:#FFFFFF; white-space:nowrap; }
.tile b.sm { font-size:1.08rem; } .tile b.xs { font-size:.9rem; }
.tile span { color:#A9A9B3; font-size:.78rem; margin-top:4px; line-height:1.2; }
.tile.good { background:#FFC629; border-color:#FFC629; }
.tile.good b, .tile.good span { color:#0B0B0D; }
.tile.mid { background:#6b5210; border-color:#6b5210; }
.tile.mid span { color:#FFFFFF; }
.card .basis { color:#A9A9B3; font-size:.82rem; margin-top:10px; line-height:1.35; }
.card .watch { color:#A9A9B3; font-size:.88rem; margin-top:10px; padding-top:10px; border-top:1px solid #2C2C33; line-height:1.4; }
.card .watch b { color:#FFFFFF; }

.report { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:20px 26px; }
.report ul { margin:0; padding-left:1.1rem; }
.report li { margin: 8px 0; line-height:1.5; color:#FFFFFF; max-width: 90ch; }
.report li b { color:#FFC629; }
.next { background:#16161A; border:1px solid #2C2C33; border-left:4px solid #FFC629; border-radius:2px; padding:14px 18px; margin: 26px 0 12px 0; color:#FFFFFF; }
.gcard { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:18px 18px 14px 18px; }
.gcard .gtop { display:flex; justify-content:space-between; align-items:center; gap:8px; }
.gcard .gtype { background:#2C2C33; color:#FFFFFF; border-radius:2px; padding:3px 9px; font-size:.82rem; font-weight:700; }
.gcard .pill { border-radius:2px; padding:3px 9px; font-size:.82rem; font-weight:700; background:#FFC629; color:#0B0B0D; }
.gcard .pill.behind { background:#FF8A3D; }
.gcard h3 { margin:12px 0 4px 0; font-size:1.45rem; line-height:1.1; color:#FFFFFF; }
.gcard .gmeta { color:#A9A9B3; font-size:.88rem; margin-bottom:14px; }
.bar { height:22px; background:#0B0B0D; border:1px solid #2C2C33; border-radius:3px; overflow:hidden; position:relative; }
.bar .fill { height:100%; background:#FFC629; }
.bar .mark { position:absolute; top:-1px; bottom:-1px; width:3px; background:#FFFFFF; }
.gcard .gnums { display:flex; justify-content:space-between; align-items:baseline; margin-top:10px; color:#A9A9B3; font-size:.92rem; }
.gcard .gnums b { font-family:'Bricolage Grotesque','Segoe UI',system-ui,sans-serif; font-size:1.3rem; color:#FFFFFF; }
.gcard .gnote { color:#A9A9B3; font-size:.85rem; margin-top:8px; line-height:1.4; }
.gcard .gnote b { color:#FFFFFF; }
.choice { background:#16161A; border:1px solid #2C2C33; border-radius:4px; padding:26px 26px 22px 26px; min-height:230px; }
.choice.first { border:2px solid #FFC629; }
.choice h3 { font-size:1.7rem; margin:0 0 8px 0; color:#FFFFFF; }
.choice p { color:#A9A9B3; margin:0 0 12px 0; line-height:1.5; }
.choice ul { margin:0; padding-left:1.1rem; color:#FFFFFF; line-height:1.7; }
.foot { color:#A9A9B3; font-size:.85rem; margin-top: 30px; max-width: 80ch; }
@media (max-width: 900px) { .cards { grid-template-columns: 1fr !important; } .hero { grid-template-columns: 1fr; } .fix { grid-template-columns: 1fr; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------- helpers
def mnt(x: float) -> str:
    """₮1.234.567  (a dot after every thousand)"""
    return "₮" + f"{x:,.0f}".replace(",", ".")


def pct(x: float, digits: int = 0) -> str:
    return f"{x * 100:.{digits}f}%"


def fit(text: str) -> str:
    n = len(text)
    return "xs" if n >= 13 else "sm" if n >= 10 else ""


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


DOT_AXIS = alt.Axis(labelExpr="'₮' + replace(format(datum.value, ','), /,/g, '.')", title=None)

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
PAGES = ["Your plan", "Analysis", "My goals"]

DEFAULT_ANS = dict(
    goal_type="Electronics", goal_name="", years=3.0, goal=20_000_000, start=1_000_000,
    income=2_000_000, monthly=450_000, bonds=True, money="need", adj=False,
)

if "ans" not in st.session_state:
    st.session_state.ans = dict(DEFAULT_ANS)
    st.session_state.step = 0
    st.session_state.rates_pct = {k: v * 100 for k, v in DEFAULT_RATES.items()}
ans = st.session_state.ans


def auth_configured() -> bool:
    try:
        return "auth" in st.secrets
    except Exception:
        return False


AUTH_ON = auth_configured()


def logged_in() -> bool:
    return AUTH_ON and bool(getattr(st.user, "is_logged_in", False))


def get_store():
    """Signed in -> saved on the server. No Google login set up -> guest (this tab only).
    Login is set up but nobody is signed in -> None (ask them to sign in)."""
    if logged_in():
        email = getattr(st.user, "email", None) or getattr(st.user, "sub", None) or "unknown"
        return SqliteStore(user_key(str(email)))
    if not AUTH_ON or st.session_state.get("mode") == "guest":
        return GuestStore()
    return None


def go(step: int):
    st.session_state.step = step
    st.rerun()


# ------------------------------------------------------------------------ header
def account_bar():
    _, c_goals, c_acc = st.columns([5, 1.6, 2.6])
    if c_goals.button("My goals", key="nav_goals"):
        go(7)
    if logged_in():
        first = (getattr(st.user, "name", "") or "you").split(" ")[0]
        c_acc.button(f"Sign out ({first})", key="nav_out", on_click=st.logout)
    elif AUTH_ON:
        c_acc.button("Sign in with Google", key="nav_in", type="primary", on_click=st.login)
    else:
        c_acc.caption("Guest mode: goals last until you close this tab")


def header(step: int):
    st.markdown(
        '<div class="brand"><span class="logo">Steady</span>'
        '<span class="tag">Where could your money go? Real market history, plain English.</span></div>',
        unsafe_allow_html=True,
    )
    if step == 0:
        return
    account_bar()
    labels, cur = (STEPS, step) if step <= 4 else (PAGES, step - 4)
    cells = []
    for i, label in enumerate(labels, start=1):
        cls = "done" if i < cur else "now" if i == cur else ""
        cells.append(f'<div class="s {cls}"><div class="sq">{i}</div><div class="lab">{label}</div></div>')
    st.markdown(f'<div class="steps">{"".join(cells)}</div>', unsafe_allow_html=True)


# --------------------------------------------------------------------------- menu
def page_start():
    st.markdown('<div class="q-title" style="margin-top:28px;">How do you want to start?</div>'
                '<div class="q-sub">You can plan a goal either way. An account just lets you keep your goals and track your progress.</div>',
                unsafe_allow_html=True)
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(
            '<div class="choice"><h3>Continue as guest</h3>'
            '<p>Jump straight in. No sign-up.</p>'
            '<ul><li>Plan goals and see your top picks</li><li>Save goals while this tab stays open</li>'
            '<li>Goals are gone when you close the tab</li></ul></div>', unsafe_allow_html=True)
        if st.button("Continue as guest", key="start_guest"):
            st.session_state.mode = "guest"
            go(1)
    with right:
        st.markdown(
            '<div class="choice first"><h3>Sign in with Google</h3>'
            '<p>Your own account, no new password to remember.</p>'
            '<ul><li>Everything in guest mode</li><li>Goals saved to your account</li>'
            '<li>Track progress with a bar and come back any time</li></ul></div>', unsafe_allow_html=True)
        st.button("Sign in with Google", key="start_google", type="primary", on_click=st.login, disabled=not AUTH_ON)
        if not AUTH_ON:
            st.caption("Google sign-in isn't set up on this server yet. See .streamlit/secrets.toml.example.")
    st.markdown('<div class="foot">Steady is a learning tool, not financial advice. We only save your goals, and your email is stored as a scrambled code.</div>',
                unsafe_allow_html=True)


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
    c1.caption(f"= {mnt(goal)}")
    start = c2.number_input("Already saved (₮)", 0, 5_000_000_000, int(ans["start"]), 100_000, format="%d", key="w_start")
    c2.caption(f"= {mnt(start)}")
    c3, c4 = st.columns(2)
    income = c3.number_input("Monthly income (₮)", 0, 100_000_000, int(ans["income"]), 100_000, format="%d", key="w_income")
    c3.caption(f"= {mnt(income)}")
    monthly = c4.number_input("You can save per month (₮)", 0, 100_000_000, int(ans["monthly"]), 50_000, format="%d", key="w_monthly")
    c4.caption(f"= {mnt(monthly)}")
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


# ------------------------------------------------------------------- shared maths
def compute() -> dict:
    """Everything both result pages need, built from the answers and the current rate settings."""
    S = get_series()
    years = float(ans["years"])
    months = int(round(years * 12))
    goal, start, monthly = float(ans["goal"]), float(ans["start"]), float(ans["monthly"])
    rates = {k: v / 100 for k, v in st.session_state.rates_pct.items()}
    infl = rates["inflation"]
    goal_eff = goal * (1 + infl) ** years if ans["adj"] else goal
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
    low = float(load_rates()["mnt"]["2016":].min()) / 100
    low_final = fixed_path(start, monthly, low, months)[-1]
    return dict(low=low, low_final=low_final, S=S, years=years, months=months, goal=goal, start=start, monthly=monthly, rates=rates,
                infl=infl, goal_eff=goal_eff, need=need, saved_alone=saved_alone, best_safe=best_safe,
                outs=outs, top=top)


# ------------------------------------------------------------------------- page 1
def risk_squares(n: int) -> str:
    return "".join(f'<i class="{"on" if i < n else ""}"></i>' for i in range(5))


def tile(value: str, label: str, cls: str = "") -> str:
    return f'<div class="tile {cls}"><b class="{fit(value)}">{value}</b><span>{label}</span></div>'


def box(value: str, label: str, cls: str = "") -> str:
    return f'<div class="box {cls}"><b class="{fit(value)}">{value}</b><span>{label}</span></div>'


def card_html(role: str, o, first: bool, years: float, infl: float, extra: str = "") -> str:
    p = o.product
    deflate = (1 + infl) ** years
    if p.kind == "fixed":
        tiles = [
            tile("Yes" if o.reaches_goal else "Not quite", "Reaches your goal?", "good" if o.reaches_goal else ""),
            tile(mnt(o.final_typ), "You'd have"),
            tile(pct(o.rate, 1), "Yearly rate (edit on the analysis page)"),
            tile(mnt(o.final_typ / deflate), "In today's prices"),
        ]
        basis = "Steady rate assumed. If your bank changes the rate, the result changes too."
        if p.key == "term":
            basis += extra
    else:
        cls = "good" if o.chance >= 0.7 else "mid" if o.chance >= 0.4 else ""
        shown = "95%+" if o.chance > 0.95 else pct(o.chance)
        tiles = [
            tile(shown, "Past runs that reached your goal", cls),
            tile(mnt(o.final_typ), "Typical result"),
            tile(mnt(o.final_bad), "Bad case (1 in 10)"),
            tile(mnt(o.final_good), "Good case (1 in 10)"),
        ]
        wy = o.window_years
        basis = (f"Replays {o.runs} real start dates over {when_label(wy)} of history. "
                 f"Typical result in today's prices: {mnt(o.final_typ / deflate)}.")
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


def page_plan():
    c_toggle = st.container()
    with c_toggle:
        ans["adj"] = st.toggle("Plan for prices going up", value=bool(ans["adj"]), key="r_adj",
                               help="Things cost more later. This raises your goal by the inflation rate so you save enough for the price you'll actually pay.")
    c = compute()
    years, goal_eff, need, top = c["years"], c["goal_eff"], c["need"], c["top"]
    monthly, saved_alone, best_safe = c["monthly"], c["saved_alone"], c["best_safe"]
    label = ans["goal_name"] or ans["goal_type"]

    if need <= 0:
        head = "You can get there by saving alone."
        sub = (f"Putting aside {mnt(monthly)} a month gets you {mnt(saved_alone)} in {when_label(years)}. "
               "Growth makes it faster, but it isn't required.")
        need_txt = "0%"
    elif need > 0.6:
        head = "This goal is too big for this time frame."
        sub = ("No normal investment grows money fast enough to cover the gap. Chasing it with risky bets usually ends in losses. "
               "Below are three ways to fix it.")
        need_txt = "60%+" if np.isinf(need) else pct(need)
    elif need <= best_safe:
        head = f"Your money needs to grow about {pct(need)} a year."
        sub = "That is within reach of safe options like deposits or bonds, so you don't need to gamble."
        need_txt = pct(need)
    elif need <= best_safe + 0.08:
        head = f"Your money needs to grow about {pct(need)} a year."
        sub = "Safe options fall a bit short. You'd need some stocks and a fair amount of luck, or a small change to the plan."
        need_txt = pct(need)
    else:
        head = f"Your money needs to grow about {pct(need)} a year."
        sub = "That is a stretch. Even stocks only reach this in their best years, so consider the fixes below."
        need_txt = pct(need)

    st.markdown(
        f'<div class="hero"><div class="main"><div class="kicker">Your goal: {label}</div><h2>{head}</h2><p>{sub}</p></div>'
        f'<div class="side">'
        f'{box(mnt(goal_eff), "Goal" + (" (adjusted for prices)" if ans["adj"] else ""), "accent")}'
        f'{box(when_label(years), "Time frame")}'
        f'{box(mnt(monthly), "Saved per month")}'
        f'{box(need_txt, "Yearly growth needed")}'
        f'</div></div>', unsafe_allow_html=True)

    reached = any(o.chance >= 0.4 for _, o in top)
    if not reached:
        more_month = monthly_needed(goal_eff, c["start"], best_safe, c["months"])
        m_needed = months_needed(goal_eff, c["start"], monthly, best_safe)
        reachable = fixed_path(c["start"], monthly, best_safe, c["months"])[-1]
        wait = "more than 50 years" if m_needed is None else when_label(m_needed / 12)
        st.markdown(f'<div class="fix-title">Three ways to close the gap (using the safest rate, {pct(best_safe, 1)})</div>'
                    f'<div class="fix">'
                    f'{box(mnt(more_month), "Save this much per month instead")}'
                    f'{box(wait, "Or wait this long and keep saving " + mnt(monthly))}'
                    f'{box(mnt(reachable), "Or aim for this amount by your deadline")}'
                    f'</div>', unsafe_allow_html=True)

    sub_t = ("Ordered by the least risk that still gets you there." if ans["money"] == "need" or years < 3
             else "One safe, one balanced, one growth pick, so you can see the trade-off.")
    st.markdown(f'<div class="sec">{"Your top picks" if reached else "The closest options"}</div>'
                f'<div class="sec-sub">{sub_t}</div>', unsafe_allow_html=True)
    if top:
        extra = (f" If bank rates fall to {pct(c['low'], 1)} (the lowest since 2016), you'd end near {mnt(c['low_final'])}."
                 if c["low"] < c["rates"]["term"] else "")
        cards = "".join(card_html(role, o, i == 0, years, c["infl"], extra) for i, (role, o) in enumerate(top))
        st.markdown(f'<div class="cards" style="grid-template-columns: repeat({len(top)}, 1fr);">{cards}</div>',
                    unsafe_allow_html=True)
        if len(top) < 3:
            st.caption("Fewer than three options are shown because the rest are too risky for this time frame or money type.")

    if top:
        st.markdown('<div class="sec">Save this goal</div>'
                    '<div class="sec-sub">Keep it in your goal list and track your progress as you save.</div>', unsafe_allow_html=True)
        store = get_store()
        if store is None:
            st.markdown('<div class="hint">Sign in with Google to save goals to your own account.</div>', unsafe_allow_html=True)
            st.button("Sign in with Google", key="save_login", type="primary", on_click=st.login)
        else:
            names = [o.product.name for _, o in top]
            s1, s2, _ = st.columns([2.2, 1.6, 4])
            chosen_name = s1.selectbox("Which pick are you going with?", names, key="save_pick")
            s2.write("")
            s2.write("")
            if s2.button("Save to my goals", type="primary", key="save_goal"):
                o = next(o for _, o in top if o.product.name == chosen_name)
                try:
                    store.add(dict(
                        name=label, goal_type=ans["goal_type"], target=float(goal_eff), goal_input=float(c["goal"]),
                        adj=int(bool(ans["adj"])), start=float(c["start"]), monthly=float(monthly), years=float(years),
                        money=ans["money"], product_key=o.product.key, product_name=o.product.name,
                        balance=float(c["start"]),
                    ))
                    go(7)
                except ValueError as err:
                    st.warning(str(err))

    st.markdown('<div class="next">Next: see how each pick could grow, the numbers behind it, and the data it is built on.</div>',
                unsafe_allow_html=True)
    b1, b2, b3, _ = st.columns([2, 1.8, 1.3, 4])
    if b1.button("See the full analysis", type="primary"):
        go(6)
    if b2.button("Change my answers"):
        go(1)
    if b3.button("Start over"):
        st.session_state.ans = dict(DEFAULT_ANS)
        go(1)
    st.markdown('<div class="foot">Steady is a learning tool, not financial advice. Numbers are estimates built from past data and rough rate assumptions.</div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------------- page 2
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
    layers = []
    if o.product.kind == "history":
        layers.append(alt.Chart(df).mark_area(opacity=0.22, color=GOLD).encode(
            x=x, y=alt.Y("bad:Q", axis=DOT_AXIS), y2="good:Q"))
    layers.append(alt.Chart(long).mark_line(strokeWidth=3).encode(
        x=x, y=alt.Y("value:Q", axis=DOT_AXIS),
        color=alt.Color("series:N", scale=alt.Scale(domain=names, range=[GOLD, TEXT]),
                        legend=alt.Legend(orient="top", title=None, labelColor=TEXT, symbolType="stroke")),
        strokeDash=alt.StrokeDash("series:N", scale=alt.Scale(domain=names, range=[[1, 0], [6, 4]]), legend=None)))
    goal_df = pd.DataFrame({"y": [goal_eff]})
    layers.append(alt.Chart(goal_df).mark_rule(color=TEXT, strokeDash=[2, 3], size=2).encode(y="y:Q"))
    layers.append(alt.Chart(goal_df).mark_text(align="left", dx=6, dy=-8, color=TEXT, fontWeight="bold").encode(
        y="y:Q", x=alt.value(2), text=alt.value(f"Goal {mnt(goal_eff)}")))
    chart = (alt.layer(*layers).properties(height=330)
             .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE, tickColor=LINE)
             .configure_view(stroke=None).configure(background="transparent"))
    show_chart(chart)


def page_analysis():
    c_back = st.container()
    c_chart = st.container()
    c_table = st.container()
    c_report = st.container()
    c_more = st.container()

    # settings first, so every number below uses them
    rp = st.session_state.rates_pct
    with c_more:
        st.markdown('<div class="sec">Under the hood</div><div class="sec-sub">Change the assumptions or see where the numbers come from.</div>', unsafe_allow_html=True)
        with st.expander("Rates I assumed (edit these)"):
            st.caption("The term deposit rate starts at the Bank of Mongolia's average tugrik deposit rate (October 2026). "
                       "Savings and bond rates are rough placeholders, so check what your bank and the government actually offer. "
                       "Inflation is the Bank of Mongolia's August 2026 figure.")
            a, b, c3, d = st.columns(4)
            rp["savings"] = a.number_input("Savings account (% a year)", 0.0, 50.0, float(rp["savings"]), 0.5, key="rate_savings")
            rp["term"] = b.number_input("Term deposit (% a year)", 0.0, 50.0, float(rp["term"]), 0.5, key="rate_term")
            rp["bonds"] = c3.number_input("Government bonds (% a year)", 0.0, 50.0, float(rp["bonds"]), 0.5, key="rate_bonds")
            rp["inflation"] = d.number_input("Inflation (% a year)", 0.0, 50.0, float(rp["inflation"]), 0.5, key="rate_infl")

    c = compute()
    years, months, goal_eff = c["years"], c["months"], c["goal_eff"]
    start, monthly, infl = c["start"], c["monthly"], c["infl"]
    top, outs, S = c["top"], c["outs"], c["S"]

    with c_back:
        if st.button("← Back to my plan"):
            go(5)
        st.markdown(f'<div class="q-title">The analysis</div>'
                    f'<div class="q-sub">Goal {mnt(goal_eff)} in {when_label(years)}, saving {mnt(monthly)} a month'
                    f'{" (adjusted for rising prices)" if ans["adj"] else ""}.</div>', unsafe_allow_html=True)

    with c_chart:
        st.markdown('<div class="sec">How it could grow</div>'
                    '<div class="sec-sub">The shaded area runs from the bad case to the good case. The dotted line is your goal.</div>',
                    unsafe_allow_html=True)
        top_ids = {id(t) for _, t in top}
        order = [o for _, o in top] + [o for o in outs if id(o) not in top_ids]
        names = [o.product.name for o in order]
        pick = st.radio("Show growth for", names, horizontal=True, label_visibility="collapsed", key="r_chart_pick")
        chosen = next(o for o in order if o.product.name == pick)
        growth_chart(chosen, goal_eff, start, monthly, months)

    with c_table:
        st.markdown('<div class="sec">All your options side by side</div>'
                    '<div class="sec-sub">Everything that is sensible for your time frame and money type.</div>', unsafe_allow_html=True)
        rows = []
        for o in sorted(outs, key=lambda o: (o.product.risk, -o.final_typ)):
            fixed = o.product.kind == "fixed"
            rows.append({
                "Option": o.product.name,
                "Risk (1 calm to 5 wild)": o.product.risk,
                "Reaches goal": ("Yes" if o.reaches_goal else "No") if fixed else ("95%+" if o.chance > 0.95 else pct(o.chance)),
                "Typical result": mnt(o.final_typ),
                "Bad case": "same" if fixed else mnt(o.final_bad),
                "Good case": "same" if fixed else mnt(o.final_good),
                "In today's prices": mnt(o.final_typ / (1 + infl) ** years),
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption("For stock-style options, “Reaches goal” is the share of real past start dates that ended at or above your goal.")

    bullets = [
        f"<b>The plan:</b> save {mnt(monthly)} a month for {when_label(years)} towards {mnt(goal_eff)}"
        + (f", starting with {mnt(start)}." if start else "."),
        f"<b>On your own:</b> that adds up to {mnt(c['saved_alone'])} with no growth at all.",
    ]
    if top:
        o = top[0][1]
        verdict = (f"would end near {mnt(o.final_typ)}" if o.product.kind == "fixed"
                   else f"typically ends near {mnt(o.final_typ)} (bad case {mnt(o.final_bad)})")
        bullets.append(f"<b>Best fit:</b> {o.product.name} {verdict}.")
    bullets.append(f"<b>Reality check:</b> prices are rising about {pct(infl, 1)} a year in this model. "
                   f"{mnt(c['goal'])} of stuff today would cost about {mnt(c['goal'] * (1 + infl) ** years)} in {when_label(years)}. "
                   f"{'Your goal is already adjusted for this.' if ans['adj'] else 'Turn on “Plan for prices going up” on your plan page to include this.'}")
    bullets.append("<b>Rule of thumb:</b> " + (
        "money you need on a date belongs somewhere boring. Boring is the feature." if ans["money"] == "need" else
        "only put spare money in stocks, and don't touch it when the market drops. Selling in a dip is how people lose."))
    with c_report:
        st.markdown('<div class="sec">Your plan in 30 seconds</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="report"><ul>{"".join(f"<li>{b}</li>" for b in bullets)}</ul></div>', unsafe_allow_html=True)

    with c_more:
        with st.expander("Why not the other options?"):
            shown = {o.product.key for o in outs}
            lines = []
            for p in PRODUCTS:
                if p.key in shown:
                    continue
                ok, why = eligibility(p, years, ans["money"], ans["bonds"])
                lines.append(f"**{p.name}:** {why}")
            st.markdown("\n\n".join(lines) if lines else "Every option is shown in the table above.")

        with st.expander("Words explained"):
            st.markdown(
                "**Return / yield:** how much your money grows in a year, as a percentage.  \n"
                "**Inflation:** prices rising. If your money grows 8% but prices rise 12%, you can buy less than before.  \n"
                "**Bond:** you lend money to the government (or a company). They pay interest and return your money on a set date.  \n"
                "**Term deposit:** a bank account where you lock the money for a fixed time in return for a better rate.  \n"
                "**Index (like the MSE Top 20 or S&P 500):** a scoreboard that tracks a group of big companies together, so you aren't betting on one.  \n"
                "**Gold:** a metal people buy to hold value. It pays nothing, so the price has to rise for you to gain.  \n"
                "**Dollar savings:** a bank account held in US dollars. You earn a little interest and gain or lose as the dollar moves against the tugrik.  \n"
                "**Risk:** how much the value can swing, including downwards.  \n"
                "**Bad case / good case:** we replay history from every possible start month. Bad case is the 1-in-10 worst result, good case the 1-in-10 best."
            )

        with st.expander("About the data"):
            rows = []
            for key in ("mse", "sp", "gold", "usd_dep"):
                s = S[key]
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
            both = pd.concat([S["mse"].level.rename("MSE Top 20"), S["sp"].level.rename("S&P 500"),
                              S["gold"].level.rename("Gold")], axis=1, sort=True).dropna()
            both.index.name = "date"
            both = (both / both.iloc[0] * 100).reset_index().melt("date", var_name="series", value_name="value")
            chart = (alt.Chart(both).mark_line(strokeWidth=2.5).encode(
                x=alt.X("date:T", title=None), y=alt.Y("value:Q", title=f"Growth of 100 since {both['date'].min():%b %Y}"),
                color=alt.Color("series:N", scale=alt.Scale(domain=["MSE Top 20", "S&P 500", "Gold"], range=[GOLD, TEXT, ORANGE]),
                                legend=alt.Legend(orient="top", title=None, labelColor=TEXT, symbolType="stroke")))
                .properties(height=260)
                .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE)
                .configure_view(stroke=None).configure(background="transparent"))
            show_chart(chart)
            rates_h = load_rates()
            dep_df = pd.concat([rates_h["mnt"].rename("Tugrik deposits"), rates_h["fx"].rename("Dollar deposits")], axis=1)
            dep_df.index.name = "date"
            dep_df = dep_df.reset_index().melt("date", var_name="series", value_name="value")
            dep_chart = (alt.Chart(dep_df).mark_line(strokeWidth=2.5).encode(
                x=alt.X("date:T", title=None), y=alt.Y("value:Q", title="Average bank deposit rate (% a year)"),
                color=alt.Color("series:N", scale=alt.Scale(domain=["Tugrik deposits", "Dollar deposits"], range=[GOLD, TEXT]),
                                legend=alt.Legend(orient="top", title=None, labelColor=TEXT, symbolType="stroke")))
                .properties(height=220)
                .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE)
                .configure_view(stroke=None).configure(background="transparent"))
            show_chart(dep_chart)
            st.markdown(
                f"- **MSE Top 20:** {S['mse'].note}\n"
                f"- **S&P 500:** {S['sp'].note}\n"
                f"- **Gold:** {S['gold'].note}\n"
                f"- **Dollar savings:** {S['usd_dep'].note}\n"
                "- **Deposit rates:** Bank of Mongolia monthly averages. The tugrik rate has ranged from about 7% to 13.5%, so a deposit rate is not locked in forever.\n"
                "- **Exchange rate:** tugrik per US dollar, monthly, from the National Statistics Office. Much of the past stock and gold gain in tugrik came from the tugrik weakening, which may not repeat.\n"
                "- Past results don't promise future ones. A stretch of years can look amazing and the next one can lose money.\n"
                "- Savings account and bond rates are the ones you set above, not historical data."
            )

    st.markdown('<div class="foot">Steady is a learning tool, not financial advice. Numbers are estimates built from past data and rough rate assumptions.</div>',
                unsafe_allow_html=True)
    b1, b2, _ = st.columns([2, 1.8, 5])
    if b1.button("← Back to my plan", key="back_bottom"):
        go(5)
    if b2.button("Change my answers", key="chg_bottom"):
        go(1)


# ------------------------------------------------------------------------- page 3
def add_months(d: date, n: int) -> date:
    return (pd.Timestamp(d) + pd.DateOffset(months=n)).date()


def goal_progress(g: dict, S, rates: dict) -> dict:
    """Where the saver is against the plan today."""
    months = int(round(g["years"] * 12))
    created = date.fromisoformat(g["created_at"])
    today = date.today()
    elapsed = max(0, min(months, (today.year - created.year) * 12 + today.month - created.month))
    product = next(p for p in PRODUCTS if p.key == g["product_key"])
    o = evaluate(product, g["target"], g["start"], g["monthly"], months, rates, S)
    expected = float(o.path_typ[elapsed])
    balance, target = float(g["balance"]), float(g["target"])
    left = months - elapsed
    if balance >= target:
        label, behind = "Goal reached", False
    elif elapsed >= months:
        label, behind = "Deadline passed", True
    elif balance >= expected:
        label, behind = "Ahead of plan", False
    elif balance >= 0.95 * expected:
        label, behind = "On track", False
    else:
        label, behind = f"Behind by {mnt(expected - balance)}", True
    return dict(pct=min(1.0, balance / target) if target else 0.0, expected=expected, label=label, behind=behind,
                left=left, deadline=add_months(created, months), exp_pct=min(1.0, expected / target) if target else 0.0)


def page_goals():
    S = get_series()
    rates = {k: v / 100 for k, v in st.session_state.rates_pct.items()}
    best_safe = max(rates["term"], rates["bonds"])
    st.markdown('<div class="q-title">My goals</div>'
                '<div class="q-sub">Update your balance whenever you like. The white marker shows where your plan says you should be today.</div>',
                unsafe_allow_html=True)
    store = get_store()
    if store is None:
        st.markdown('<div class="hint">Sign in with Google to see and save your goals.</div>', unsafe_allow_html=True)
        st.button("Sign in with Google", key="goals_login", type="primary", on_click=st.login)
        return
    if not store.persistent:
        st.markdown('<div class="hint">Guest mode: Google login isn\'t set up on this server, so these goals disappear when you close the tab.</div>',
                    unsafe_allow_html=True)
    goals = store.list()
    if not goals:
        st.markdown('<div class="hint">No goals yet. Plan one, then press "Save to my goals" on the plan page.</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, g in enumerate(goals):
        pr = goal_progress(g, S, rates)
        with cols[i % 2]:
            catch = ""
            if pr["label"] not in ("Goal reached",) and pr["left"] > 0:
                need_m = monthly_needed(g["target"], g["balance"], best_safe, pr["left"])
                catch = (f"To still hit it, save about <b>{mnt(need_m)}</b> a month at a safe {pct(best_safe, 1)}.")
            st.markdown(
                f'<div class="gcard"><div class="gtop"><span class="gtype">{g["goal_type"]}</span>'
                f'<span class="pill {"behind" if pr["behind"] else ""}">{pr["label"]}</span></div>'
                f'<h3>{g["name"]}</h3>'
                f'<div class="gmeta">Plan: {g["product_name"]}, deadline {pr["deadline"]:%d %b %Y}'
                f'{" (" + when_label(pr["left"] / 12) + " left)" if pr["left"] > 0 else ""}</div>'
                f'<div class="bar"><div class="fill" style="width:{pr["pct"] * 100:.1f}%"></div>'
                f'<div class="mark" style="left:{pr["exp_pct"] * 100:.1f}%"></div></div>'
                f'<div class="gnums"><span><b>{mnt(g["balance"])}</b> of {mnt(g["target"])}</span><span>{pr["pct"] * 100:.0f}%</span></div>'
                f'<div class="gnote">Your plan says about <b>{mnt(pr["expected"])}</b> by today. Last updated {g["updated_at"]}. {catch}</div></div>',
                unsafe_allow_html=True)
            u1, u2, u3 = st.columns([2.4, 1.2, 1.2])
            new_bal = u1.number_input("My balance now (₮)", 0, 5_000_000_000, int(g["balance"]), 50_000, format="%d", key=f"bal_{g['id']}")
            u1.caption(f"= {mnt(new_bal)}")
            u2.write("")
            u2.write("")
            if u2.button("Update", key=f"upd_{g['id']}"):
                store.set_balance(g["id"], new_bal)
                st.rerun()
            u3.write("")
            u3.write("")
            with u3.popover("Delete"):
                st.write("Delete this goal?")
                if st.button("Yes, delete", key=f"del_{g['id']}"):
                    store.delete(g["id"])
                    st.rerun()
            st.write("")

    b1, b2, _ = st.columns([2, 2, 4])
    if b1.button("Plan a new goal", type="primary", key="new_goal"):
        st.session_state.ans = dict(DEFAULT_ANS)
        go(1)
    if goals:
        with b2.popover("Delete all my goals"):
            st.write("This removes every saved goal and can't be undone.")
            if st.button("Yes, delete everything", key="del_all"):
                store.delete_all()
                st.rerun()
    st.markdown(f'<div class="foot">You can keep up to {MAX_GOALS} goals. Only your goals are saved, '
                'not your name, and your email is stored as a scrambled code. Progress compares your balance with the typical outcome of the pick you chose, '
                'so it is a guide, not a promise.</div>', unsafe_allow_html=True)


# -------------------------------------------------------------------------- main
if st.session_state.step == 0 and logged_in():
    st.session_state.step = 1
step = st.session_state.step
header(step)
if step == 0:
    page_start()
elif step == 1:
    step_goal()
elif step == 2:
    step_time()
elif step == 3:
    step_amount()
elif step == 4:
    step_money()
elif step == 5:
    page_plan()
elif step == 6:
    page_analysis()
else:
    page_goals()
