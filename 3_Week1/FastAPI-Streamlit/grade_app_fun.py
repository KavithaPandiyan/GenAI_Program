# ======================================================================
#  🌈 FUN STUDENT GRADE MANAGER  (Streamlit practice project)
#  Run   : streamlit run grade_app_fun.py
#  What  : Enter marks for 5 subjects -> total, average, overall grade
#          + a funny animation for each grade + colourful UI.
#  Key   : st.session_state keeps all students between reruns.
# ======================================================================

import streamlit as st

# ----------------------------------------------------------------------
# 1. SETTINGS - change subjects here, everything else adapts
# ----------------------------------------------------------------------
SUBJECTS = ["Tamil", "English", "Maths", "Science", "Social"]
PASS_MARK = 35          # a student must score at least this in EVERY subject

# One entry per grade: emoji, message, colour and CSS animation name
GRADE_STYLE = {
    "A": {"emoji": "🏆", "msg": "SUPER STAR! Topper vibes!",     "color": "#22c55e", "anim": "bounce"},
    "B": {"emoji": "🚀", "msg": "Blast off! Almost at the top!", "color": "#3b82f6", "anim": "rocket"},
    "C": {"emoji": "😎", "msg": "Cool and steady!",              "color": "#a855f7", "anim": "spin"},
    "D": {"emoji": "🐢", "msg": "Slow and steady... speed up!",  "color": "#f59e0b", "anim": "walk"},
    "E": {"emoji": "😴", "msg": "Wake up! Books are waiting!",   "color": "#ef4444", "anim": "shake"},
}


# ----------------------------------------------------------------------
# 2. GRADE LOGIC (same scale as Day 2)
# ----------------------------------------------------------------------
def get_grade(mark):
    """Return the letter grade for a mark (0-100)."""
    if mark >= 90:
        return "A"
    elif mark >= 80:
        return "B"
    elif mark >= 70:
        return "C"
    elif mark >= 60:
        return "D"
    else:
        return "E"


def build_result(name, marks):
    """Work out total, average, overall grade and pass/fail for one student."""
    total = sum(marks.values())
    average = total / len(marks)
    failed = [sub for sub, m in marks.items() if m < PASS_MARK]
    # If any subject is below the pass mark, the overall grade is E
    grade = "E" if failed else get_grade(average)
    return {
        "Name": name,
        **marks,                               # one column per subject
        "Total": total,
        "Average": round(average, 1),
        "Grade": grade,
        "Result": "Fail" if failed else "Pass",
    }


# ----------------------------------------------------------------------
# 3. PAGE SETUP + COLOURFUL CSS
# ----------------------------------------------------------------------
st.set_page_config(page_title="Fun Grade Manager", page_icon="🌈", layout="wide")

st.markdown("""
<style>
/* Soft rainbow background */
.stApp {
    background: linear-gradient(135deg, #fdf2f8 0%, #eff6ff 35%, #f0fdf4 70%, #fefce8 100%);
}
/* Big gradient title */
.rainbow-title {
    font-size: 2.8rem; font-weight: 900; text-align: center;
    background: linear-gradient(90deg, #ec4899, #8b5cf6, #3b82f6, #22c55e, #f59e0b);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-bottom: 0;
}
.subtitle { text-align: center; color: #6b7280; margin-top: 0; }

/* Form card */
div[data-testid="stForm"] {
    background: white; border-radius: 18px; border: 3px solid #c4b5fd;
    box-shadow: 0 8px 24px rgba(139, 92, 246, 0.15);
}
/* Colourful button */
div[data-testid="stFormSubmitButton"] button {
    background: linear-gradient(90deg, #ec4899, #8b5cf6); color: white;
    border: none; border-radius: 999px; font-weight: 700; padding: 0.5rem 2rem;
}
/* Metric cards */
div[data-testid="stMetric"] {
    background: white; border-radius: 16px; padding: 12px 16px;
    border-left: 8px solid #8b5cf6; box-shadow: 0 4px 12px rgba(0,0,0,0.06);
}

/* Result card */
.result-card {
    border-radius: 22px; padding: 24px; text-align: center; color: white;
    box-shadow: 0 10px 30px rgba(0,0,0,0.15); margin: 10px 0 20px 0;
}
.result-card h2 { margin: 0; font-size: 2rem; color: white; }
.result-card p  { margin: 4px 0; font-size: 1.1rem; }
.big-emoji { font-size: 5rem; display: inline-block; }

/* ---------- Funny animations, one per grade ---------- */
@keyframes bounce { 0%,100% {transform: translateY(0) scale(1);}
                    50% {transform: translateY(-30px) scale(1.2);} }
@keyframes rocket { 0% {transform: translate(-60px, 40px) rotate(0deg);}
                    50% {transform: translate(0, -30px) rotate(-10deg);}
                    100% {transform: translate(60px, 40px) rotate(0deg);} }
@keyframes spin   { from {transform: rotate(0deg);} to {transform: rotate(360deg);} }
@keyframes walk   { 0% {transform: translateX(-120px) scaleX(1);}
                    49% {transform: translateX(120px) scaleX(1);}
                    50% {transform: translateX(120px) scaleX(-1);}
                    100% {transform: translateX(-120px) scaleX(-1);} }
@keyframes shake  { 0%,100% {transform: rotate(0deg);}
                    20% {transform: rotate(-20deg);} 40% {transform: rotate(20deg);}
                    60% {transform: rotate(-12deg);} 80% {transform: rotate(12deg);} }

.bounce { animation: bounce 0.9s ease-in-out infinite; }
.rocket { animation: rocket 1.6s ease-in-out infinite alternate; }
.spin   { animation: spin 1.5s linear infinite; }
.walk   { animation: walk 4s linear infinite; }
.shake  { animation: shake 0.7s ease-in-out infinite; }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="rainbow-title">🌈 Fun Student Grade Manager</p>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Enter marks for every subject and see your overall grade come alive!</p>',
            unsafe_allow_html=True)


# ----------------------------------------------------------------------
# 4. MEMORY THAT SURVIVES RERUNS
# ----------------------------------------------------------------------
if "students" not in st.session_state:
    st.session_state.students = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None


# ----------------------------------------------------------------------
# 5. INPUT FORM - name + one number box per subject
# ----------------------------------------------------------------------
with st.form("add_student", clear_on_submit=True):
    st.markdown("### ✏️ Add a student")
    name = st.text_input("Student name", placeholder="e.g. Priya")

    cols = st.columns(len(SUBJECTS))             # subjects side by side
    marks = {}
    for col, subject in zip(cols, SUBJECTS):
        marks[subject] = col.number_input(
            subject, min_value=0, max_value=100, value=None, step=1,
            placeholder="0-100",
        )

    submitted = st.form_submit_button("🎯 Calculate grade")


# ----------------------------------------------------------------------
# 6. VALIDATE AND SAVE
# ----------------------------------------------------------------------
if submitted:
    clean_name = name.strip()
    missing = [s for s, m in marks.items() if m is None]

    if not clean_name:
        st.error("🙈 Please enter the student's name.")
    elif missing:
        st.error(f"🙈 Please enter marks for: {', '.join(missing)}")
    elif any(not 0 <= m <= 100 for m in marks.values()):
        st.error("🙈 Every mark must be between 0 and 100.")
    else:
        result = build_result(clean_name, {s: int(m) for s, m in marks.items()})
        st.session_state.students.append(result)
        st.session_state.last_result = result

        # Built-in Streamlit effects on top of our CSS animations
        if result["Grade"] == "A":
            st.balloons()
        elif result["Grade"] == "B":
            st.snow()
        st.toast(f"{GRADE_STYLE[result['Grade']]['emoji']} {clean_name} added!")


# ----------------------------------------------------------------------
# 7. RESULT CARD WITH ANIMATION (for the student just added)
# ----------------------------------------------------------------------
last = st.session_state.last_result
if last:
    style = GRADE_STYLE[last["Grade"]]
    fail_note = ""
    if last["Result"] == "Fail":
        weak = [s for s in SUBJECTS if last[s] < PASS_MARK]
        fail_note = f"<p>⚠️ Below {PASS_MARK} in: {', '.join(weak)}</p>"

    st.markdown(f"""
    <div class="result-card" style="background: linear-gradient(135deg, {style['color']}, #1e293b);">
        <span class="big-emoji {style['anim']}">{style['emoji']}</span>
        <h2>{last['Name']} — Grade {last['Grade']}</h2>
        <p><b>{style['msg']}</b></p>
        <p>Total {last['Total']} / {len(SUBJECTS) * 100} · Average {last['Average']} · {last['Result']}</p>
        {fail_note}
    </div>
    """, unsafe_allow_html=True)


# ----------------------------------------------------------------------
# 8. CLASS TABLE + SUMMARY
# ----------------------------------------------------------------------
students = st.session_state.students

if students:
    st.markdown("### 📋 Class report")

    # Colour the Grade column using the same colours as the cards
    def colour_grade(value):
        return f"background-color: {GRADE_STYLE[value]['color']}; color: white; font-weight: bold;"

    def colour_result(value):
        return "color: #16a34a; font-weight: bold;" if value == "Pass" else "color: #dc2626; font-weight: bold;"

    import pandas as pd                          # comes with Streamlit
    df = pd.DataFrame(students)
    styled = (df.style
                .map(colour_grade, subset=["Grade"])
                .map(colour_result, subset=["Result"])
                .format({"Average": "{:.1f}"}))
    st.dataframe(styled, hide_index=True)

    # Summary metrics
    averages = [s["Average"] for s in students]
    topper = max(students, key=lambda s: s["Average"])
    passed = sum(1 for s in students if s["Result"] == "Pass")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("👩‍🎓 Students", len(students))
    c2.metric("📊 Class average", f"{sum(averages) / len(averages):.1f}")
    c3.metric("🥇 Topper", topper["Name"], f"{topper['Average']}")
    c4.metric("✅ Passed", f"{passed} / {len(students)}")

    # Grade count as a colourful row of badges
    st.markdown("### 🎨 Grade summary")
    badges = ""
    for g, s in GRADE_STYLE.items():
        count = sum(1 for st_ in students if st_["Grade"] == g)
        badges += (f'<span style="background:{s["color"]}; color:white; padding:8px 16px; '
                   f'border-radius:999px; margin:4px; display:inline-block; font-weight:700;">'
                   f'{s["emoji"]} {g}: {count}</span>')
    st.markdown(badges, unsafe_allow_html=True)

    st.write("")
    if st.button("🧹 Clear all students"):
        st.session_state.students = []
        st.session_state.last_result = None
        st.rerun()
else:
    st.info("🌱 No students yet. Fill the form above to add the first one!")