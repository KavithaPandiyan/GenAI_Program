"""
STEP 5 - app.py  (Streamlit frontend)
Start the backend first, then run:   streamlit run frontend/app.py
The frontend NEVER touches the database. It only calls the API with requests.
"""
import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="URL Shortener", page_icon="🔗")
st.title("🔗 URL Shortener")

# ---------- Form: create a short link ----------
with st.form("shorten_form"):
    long_url = st.text_input("Long URL", placeholder="https://example.com/very/long/link")
    custom_alias = st.text_input("Custom alias (optional)", placeholder="my-resume")
    expires = st.number_input("Expires in days (0 = never)", min_value=0, max_value=365, value=0)
    submitted = st.form_submit_button("Shorten")

if submitted:
    payload = {
        "long_url": long_url.strip(),
        "custom_alias": custom_alias.strip() or None,
        "expires_in_days": int(expires) or None,
    }
    try:
        res = requests.post(f"{API_URL}/shorten", json=payload, timeout=10)
        if res.status_code == 200:
            data = res.json()
            st.success("Short link created!")
            st.code(data["short_url"])          # st.code gives a copy button
        else:
            st.error(res.json().get("detail", "Something went wrong"))
    except requests.exceptions.ConnectionError:
        st.error("Backend is not running. Start it with: uvicorn backend.main:app --reload")

# ---------- Table: my links and clicks ----------
st.subheader("My links")
if st.button("Refresh"):
    pass  # clicking any button re-runs the script, which reloads the table

try:
    links = requests.get(f"{API_URL}/links", timeout=10).json()
    if links:
        st.dataframe(
            [
                {"Short URL": l["short_url"], "Long URL": l["long_url"],
                 "Clicks": l["clicks"], "Created": l["created_at"], "Expires": l["expires_at"] or "never"}
                for l in links
            ],
            use_container_width=True,
        )
    else:
        st.info("No links yet. Create one above.")
except requests.exceptions.ConnectionError:
    st.warning("Cannot load links: backend is not running.")
