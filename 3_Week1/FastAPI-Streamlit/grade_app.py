# ======================================================================
#  STUDENT GRADE MANAGER  (Week 1 - Day 4, Streamlit)
#  Run   : streamlit run grade_app.py
#  Idea  : Day 2 Grade Manager, now in the browser.
#  Key   : st.session_state keeps the student list between reruns.
# ======================================================================

import streamlit as st


# ----------------------------------------------------------------------
# 1. GRADE LOGIC  (copied unchanged from Day 2)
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


# ----------------------------------------------------------------------
# 2. PAGE SETUP
# ----------------------------------------------------------------------
st.set_page_config(page_title="Student Grade Manager", page_icon="🎓")
st.title("🎓 Student Grade Manager")
st.caption("Grades: A ≥ 90 · B ≥ 80 · C ≥ 70 · D ≥ 60 · E below 60")


# ----------------------------------------------------------------------
# 3. MEMORY THAT SURVIVES RERUNS
#    Streamlit runs this whole file again on every click.
#    A plain `students = []` would be reset each time.
#    session_state is created ONCE per browser tab and then kept.
# ----------------------------------------------------------------------
if "students" not in st.session_state:
    st.session_state.students = []


# ----------------------------------------------------------------------
# 4. INPUT FORM
#    min_value / max_value make the box itself reject marks outside 0-100.
#    clear_on_submit empties the boxes after each Add.
# ----------------------------------------------------------------------
with st.form("add_student", clear_on_submit=True):
    name = st.text_input("Student name")
    mark = st.number_input(
        "Mark (0-100)",
        min_value=0,
        max_value=100,
        value=None,              # start empty instead of 0
        step=1,
        placeholder="Enter a mark between 0 and 100",
    )
    submitted = st.form_submit_button("Add student")


# ----------------------------------------------------------------------
# 5. VALIDATE AND SAVE
# ----------------------------------------------------------------------
if submitted:
    clean_name = name.strip()

    if not clean_name:
        st.error("Please enter a student name.")
    elif mark is None:
        st.error("Please enter a mark.")
    elif not 0 <= mark <= 100:                     # extra safety check
        st.error("Mark must be between 0 and 100.")
    else:
        st.session_state.students.append(
            {"Name": clean_name, "Mark": int(mark), "Grade": get_grade(mark)}
        )
        st.success(f"Added {clean_name} ({int(mark)}) - Grade {get_grade(mark)}")


# ----------------------------------------------------------------------
# 6. TABLE + SUMMARY METRICS
# ----------------------------------------------------------------------
students = st.session_state.students

if students:
    st.subheader(f"Students ({len(students)})")
    st.dataframe(students, hide_index=True)

    marks = [s["Mark"] for s in students]
    col1, col2, col3 = st.columns(3)
    col1.metric("Average", f"{sum(marks) / len(marks):.1f}")
    col2.metric("Highest", max(marks))
    col3.metric("Lowest", min(marks))

    # Optional: start again
    if st.button("Clear all students"):
        st.session_state.students = []
        st.rerun()
else:
    st.info("No students yet. Add one using the form above.")