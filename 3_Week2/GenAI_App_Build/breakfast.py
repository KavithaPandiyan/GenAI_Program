"""🍳 The Breakfast Oracle: ask LangChain for 5 healthy breakfast ideas (Week 2 · Day 5).

Run:  streamlit run breakfast.py
Needs OPENAI_API_KEY in the environment or in a .env file next to this file.
"""
import os
import random
import re

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

load_dotenv()  # reads OPENAI_API_KEY from .env; the key is never hard-coded

# ---------- Page setup & styling ----------
st.set_page_config(page_title="The Breakfast Oracle", page_icon="🍳", layout="centered")

st.markdown(
    """
<style>
.stApp {
    background: linear-gradient(160deg, #fff7e6 0%, #ffe9d6 45%, #fde2e4 100%);
}
.hero {
    text-align: center;
    padding: 1.2rem 1rem 0.4rem 1rem;
}
.hero .chef { font-size: 4.2rem; display: inline-block; animation: wobble 2.4s ease-in-out infinite; }
@keyframes wobble { 0%,100% {transform: rotate(-8deg);} 50% {transform: rotate(8deg);} }
.hero h1 { font-size: 2.6rem; margin: 0.2rem 0; color: #7a3e00; }
.hero p  { font-size: 1.1rem; color: #9a5b1f; margin: 0; }
.idea-card {
    background: #ffffff;
    border-radius: 18px;
    padding: 0.9rem 1.1rem;
    margin: 0.6rem 0;
    box-shadow: 0 6px 18px rgba(170, 90, 20, 0.15);
    border-left: 8px solid var(--accent);
    display: flex; gap: 0.9rem; align-items: center;
    animation: pop 0.45s ease-out both;
}
@keyframes pop { from {transform: scale(0.85); opacity: 0;} to {transform: scale(1); opacity: 1;} }
.idea-emoji { font-size: 2.2rem; }
.idea-num   { font-weight: 800; color: var(--accent); font-size: 1.1rem; }
.idea-name  { font-weight: 700; font-size: 1.08rem; color: #3b2a1a; }
.idea-why   { color: #6b5a4a; font-size: 0.95rem; }
.verdict {
    text-align: center; font-size: 1.15rem; font-weight: 700;
    border-radius: 14px; padding: 0.7rem; margin-top: 0.8rem;
}
.same { background: #e3f9e5; color: #1b6e2a; }
.diff { background: #fff1c2; color: #8a5a00; }
div.stButton > button {
    border-radius: 999px; font-weight: 700; padding: 0.55rem 1.4rem;
    background: #ff8c42; color: white; border: none;
}
div.stButton > button:hover { background: #ff7a1f; color: white; }
footer {visibility: hidden;}
</style>
<div class="hero">
  <div class="chef">👩‍🍳</div>
  <h1>The Breakfast Oracle</h1>
  <p>Ask the AI chef for 5 healthy breakfasts. No more "just coffee" mornings ☕🙅‍♀️</p>
</div>
""",
    unsafe_allow_html=True,
)

if not os.getenv("OPENAI_API_KEY"):
    st.error("🔑 OPENAI_API_KEY not found. Put it in your .env file and restart the app.")
    st.stop()

# ---------- Controls ----------
with st.sidebar:
    st.header("🧑‍🍳 Kitchen settings")
    cuisine = st.selectbox(
        "Cuisine", ["South Indian", "North Indian", "Any Indian", "Continental", "Surprise me"]
    )
    diet = st.radio("Diet", ["Vegetarian", "Eggetarian", "Non-vegetarian", "Vegan"], horizontal=False)
    minutes = st.slider("Max cooking time (minutes)", 5, 45, 20, step=5)
    same_every_time = st.toggle(
        "🔒 Same 5 every run (temperature 0)",
        value=False,
        help="Off: the model's default temperature, so ideas change between runs. "
        "On: temperature 0, so the model picks its most likely answer every time.",
    )

LOADING_LINES = [
    "Waking up the dosa tawa... 🔥",
    "Negotiating with the idli batter... 🫓",
    "Asking grandma for approval... 👵",
    "Counting the proteins one by one... 🥚",
    "Hiding the sugar from the AI... 🍬🙈",
    "Soaking the oats in wisdom... 🥣",
]
FOOD_EMOJIS = ["🥣", "🫓", "🥚", "🥗", "🍳", "🥞", "🍌", "🥜", "🍲", "🫘", "🥛", "🍠"]
ACCENTS = ["#ff8c42", "#2ec4b6", "#e76f51", "#8e7dbe", "#3a86ff"]


def build_prompt(cuisine, diet, minutes):
    # "Healthy" is spelled out here, instead of letting the model decide.
    cuisine_line = "any cuisine" if cuisine == "Surprise me" else cuisine
    return f"""Give me exactly 5 healthy {cuisine_line} breakfast ideas.

Diet: {diet}.

"Healthy" means:
- high in protein or fibre (millets, oats, lentils, sprouts, eggs, vegetables, nuts)
- little or no added sugar, not deep-fried
- can be made in about {minutes} minutes or less on a weekday morning

Format rules:
- a numbered list from 1 to 5
- one line per idea, written as: dish name - short reason it is healthy
- no introduction, no closing sentence, nothing else"""


def parse_ideas(text):
    """Turn '1. Ragi dosa - high fibre' lines into (name, reason) pairs."""
    ideas = []
    for line in text.splitlines():
        m = re.match(r"^\s*\d+[.)]\s*(.+)$", line)
        if not m:
            continue
        body = m.group(1).replace("**", "").strip()
        parts = re.split(r"\s+[-–—]\s+|:\s+", body, maxsplit=1)
        name = parts[0].strip()
        why = parts[1].strip() if len(parts) > 1 else ""
        ideas.append((name, why))
    return ideas


# ---------- Calorie split-up (structured output) ----------
class Ingredient(BaseModel):
    name: str = Field(description="ingredient name")
    quantity: str = Field(description="amount for one serving, e.g. '1 cup (80 g)'")
    calories: int = Field(description="estimated kcal from this ingredient")


class CalorieBreakdown(BaseModel):
    serving_size: str = Field(description="what one serving means, e.g. '2 medium dosas'")
    ingredients: list[Ingredient]
    total_calories: int = Field(description="sum of the ingredient calories, in kcal")
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    tip: str = Field(description="one short, practical tip to make it even healthier")


def get_calories(dish, diet):
    """Ask the model for a per-serving calorie split, as a typed object (not free text)."""
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    structured = llm.with_structured_output(CalorieBreakdown)
    return structured.invoke(
        f"Estimate the calorie split-up for ONE typical home-made serving of '{dish}' "
        f"({diet}). List each main ingredient with its quantity and estimated kcal. "
        "Make total_calories equal to the sum of the ingredient calories. "
        "Use typical Indian home-cooking amounts."
    )


def show_calories(dish, diet):
    cache = st.session_state.setdefault("calories", {})
    key = f"{dish}|{diet}"
    if key not in cache:
        with st.spinner(f"Weighing every grain of {dish}... ⚖️"):
            cache[key] = get_calories(dish, diet)
    info = cache[key]

    st.markdown(f"**🔥 About {info.total_calories} kcal** per serving ({info.serving_size})")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("💪 Protein", f"{info.protein_g:.0f} g")
    m2.metric("🍞 Carbs", f"{info.carbs_g:.0f} g")
    m3.metric("🧈 Fat", f"{info.fat_g:.0f} g")
    m4.metric("🌾 Fibre", f"{info.fibre_g:.0f} g")

    df = pd.DataFrame(
        [{"Ingredient": x.name, "Quantity": x.quantity, "kcal": x.calories} for x in info.ingredients]
    )
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.bar_chart(df.set_index("Ingredient")["kcal"], horizontal=True)
    st.caption(f"💡 {info.tip}")
    st.caption("These are AI estimates. Real values depend on your recipe and portion size.")


def show_ideas(ideas, emojis, run_id, diet):
    for i, (name, why) in enumerate(ideas):
        st.markdown(
            f"""
<div class="idea-card" style="--accent:{ACCENTS[i % len(ACCENTS)]}; animation-delay:{i * 0.08}s">
  <div class="idea-emoji">{emojis[i]}</div>
  <div>
    <span class="idea-num">#{i + 1}</span>
    <span class="idea-name"> {name}</span><br>
    <span class="idea-why">{why}</span>
  </div>
</div>""",
            unsafe_allow_html=True,
        )
        # Click a dish to open (or close) its calorie split-up.
        open_key = f"open_{run_id}_{i}"
        label = "🙈 Hide calories" if st.session_state.get(open_key) else f"🔍 Calorie split-up: {name}"
        if st.button(label, key=f"btn_{run_id}_{i}"):
            st.session_state[open_key] = not st.session_state.get(open_key, False)
            st.rerun()
        if st.session_state.get(open_key):
            with st.container(border=True):
                show_calories(name, diet)


# ---------- Cook! ----------
if "runs" not in st.session_state:
    st.session_state.runs = []  # each run: {"text": ..., "reply": ..., "fixed": ...}

col1, col2 = st.columns(2)
cook = col1.button("🍳 Cook me 5 ideas!", use_container_width=True)
clear = col2.button("🧽 Wash the dishes (reset)", use_container_width=True)

if clear:
    st.session_state.runs = []
    st.session_state.calories = {}
    st.rerun()

if cook:
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0 if same_every_time else None)
    with st.spinner(random.choice(LOADING_LINES)):
        reply = llm.invoke(build_prompt(cuisine, diet, minutes))
    st.session_state.run_count = st.session_state.get("run_count", 0) + 1
    st.session_state.runs.append(
        {
            "text": reply.content,
            "reply": reply,
            "fixed": same_every_time,
            "diet": diet,
            "id": st.session_state.run_count,
            # pick emojis once, so they don't reshuffle every time a button is clicked
            "emojis": random.sample(FOOD_EMOJIS, k=5),
        }
    )
    st.session_state.runs = st.session_state.runs[-2:]  # keep the last two to compare

runs = st.session_state.runs
if runs:
    latest = runs[-1]
    st.subheader(f"🍽️ Today's menu (run #{latest['id']})")
    ideas = parse_ideas(latest["text"])[:5]
    if ideas:
        show_ideas(ideas, latest["emojis"], latest["id"], latest["diet"])
    else:
        st.write(latest["text"])  # fallback if the format wasn't followed

    # Compare with the previous run
    if len(runs) == 2:
        same = runs[0]["text"].strip() == runs[1]["text"].strip()
        if same:
            st.markdown(
                '<div class="verdict same">🎯 Same 5 ideas as last time! The chef is consistent.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="verdict diff">🎲 Different ideas from last time! That\'s temperature at work.</div>',
                unsafe_allow_html=True,
            )
        with st.expander("👀 Compare the two runs side by side"):
            a, b = st.columns(2)
            a.markdown("**Previous run**")
            a.text(runs[0]["text"])
            b.markdown("**This run**")
            b.text(runs[1]["text"])
    else:
        st.caption("Tip: click Cook again to see if the AI chef repeats itself 😉")

    with st.expander("🔬 Peek inside: what invoke() really returns"):
        st.caption(
            "invoke() gives back an AIMessage object, not a string. "
            "We only display reply.content; the rest is metadata."
        )
        st.code(repr(latest["reply"]), language="python")
        usage = latest["reply"].usage_metadata or {}
        if usage:
            st.write(
                f"Tokens used: **{usage.get('input_tokens', 0)}** in, "
                f"**{usage.get('output_tokens', 0)}** out"
            )
else:
    st.info("👆 Pick your settings on the left, then hit **Cook me 5 ideas!**")