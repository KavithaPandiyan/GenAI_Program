"""Settings shared by every step."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
SCHEMES_MD = DATA / "schemes.md"
CHUNKS_JSON = DATA / "chunks.json"
FAISS_FILE = DATA / "vector_db" / "index.faiss"
ENTITIES_JSON = DATA / "entities.json"  # what the LLM found, kept so a re-run is free
GRAPH_JSON = DATA / "graph.json"
MODEL_CACHE = DATA / "models"            # the reranker is downloaded here once

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
REASONING = os.getenv("REASONING", "low")             # for gpt-5 and later: none, low, medium, high
WEB_MODEL = os.getenv("WEB_MODEL", OPENAI_MODEL)      # used only when the page has no answer
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
RERANK_MODEL = "ms-marco-MiniLM-L-12-v2"

CHUNK_SIZE = 1000       # characters, without the scheme title
CANDIDATES = 10         # results taken from each search before reranking
MODERATION_MODEL = "omni-moderation-latest"     # free

MAX_QUESTION = 600      # characters
PASS_SCORE = 8          # Check 2: an answer needs this score out of 10
MAX_RETRY = 1           # how often a weak answer is written again before web search
TOP_K = 5               # chunks kept after reranking
# Different spellings of the same name: spelling in lower case -> name in the graph
ALIASES = {"ramnad": "Ramanathapuram", "sivaganga": "Sivagangai", "nilgiris": "The Nilgiris",
           "conoweeders": "Conoweeder", "cono weeder": "Conoweeder", "markers": "Marker"}

REGIONS = ["Tamil Nadu", "Central", "Kerala", "Karnataka"]
DEFAULT_REGIONS = ["Tamil Nadu", "Central"]
