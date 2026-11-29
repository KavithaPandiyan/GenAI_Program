# URL Shortener (FastAPI + Streamlit + SQLite)

SocialEagleAI assignment: turn a long URL into a short link, redirect visitors, count clicks.

## Features
- Shorten any http/https URL into a 6-character code (random Base62)
- Optional custom alias (e.g. `/my-resume`) and expiry in days
- Redirect with click counting
- Streamlit page with a table of all links and their clicks

## Project structure
```
url_shortener/
├── backend/
│   ├── __init__.py
│   ├── database.py   # SQLite connection + urls table
│   ├── utils.py      # make_code(), URL and alias checks
│   ├── models.py     # Pydantic request/response models
│   └── main.py       # FastAPI endpoints
├── frontend/
│   └── app.py        # Streamlit UI
├── data/             # urls.db is created here on first run
├── requirements.txt
└── README.md
```

## Run (Windows cmd)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

:: Terminal 1 (project root)
uvicorn backend.main:app --reload

:: Terminal 2 (project root, venv active)
streamlit run frontend/app.py
```
API docs: http://127.0.0.1:8000/docs

## API
| Method | Endpoint | What it does |
| --- | --- | --- |
| POST | /shorten | Create a short link |
| GET | /{short_code} | Redirect to the long URL (+1 click) |
| GET | /stats/{short_code} | Clicks and details for one link |
| GET | /links | All links |
