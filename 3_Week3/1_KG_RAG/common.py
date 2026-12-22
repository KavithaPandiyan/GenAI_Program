"""Shared settings: data folder, graph schema, name cleaning and the LLM."""
import os
import re
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

# Graph schema: every entity type is linked FROM a Scheme node with one fixed relationship.
#   (Scheme)-[:COVERS_CROP]->(Crop) and so on.
LINKS = {
    "Department": "OFFERED_BY",
    "Beneficiary": "FOR_BENEFICIARY",
    "Crop": "COVERS_CROP",
    "Item": "PROVIDES_ITEM",
    "BenefitType": "HAS_BENEFIT_TYPE",
    "Office": "APPLY_AT",
    "Funding": "FUNDED_BY",
}

# A fixed list keeps the graph clean, so "Which schemes give training?" has one node to start from.
BenefitType = Literal[
    "Subsidy",
    "Free distribution",
    "Training",
    "Demonstration",
    "Rebate or reimbursement",
    "Loan or credit",
    "Infrastructure support",
    "Other",
]


def norm(text) -> str:
    """Matching key for a name: 'Black Gram ' and 'black-gram' both become 'black gram'."""
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def get_llm():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
