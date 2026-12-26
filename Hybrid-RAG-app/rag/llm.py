"""One place for all LLM calls. Every call is traced in LangSmith."""
import logging
import os
import sys
import warnings
from functools import lru_cache

from langsmith.wrappers import wrap_openai
from openai import OpenAI

import config

# no "HTTP Request" line for every call
for name in ("httpx", "httpx2"):
    logging.getLogger(name).setLevel(logging.WARNING)
# harmless message printed when LangSmith records a structured answer
warnings.filterwarnings("ignore", message="Pydantic serializer warnings")


@lru_cache
def client():
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is missing. Add it to the .env file in Hybrid-RAG-app.")
    return wrap_openai(OpenAI())


def model_options():
    """gpt-4 models take a temperature. Newer models think first and take a reasoning effort instead."""
    if config.OPENAI_MODEL.startswith("gpt-4"):
        return {"model": config.OPENAI_MODEL, "temperature": 0}
    return {"model": config.OPENAI_MODEL, "reasoning_effort": config.REASONING}


def ask_text(system, user):
    answer = client().chat.completions.create(
        **model_options(),
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
    return answer.choices[0].message.content.strip()


def ask_json(system, user, shape):
    """Ask the LLM and get the answer back as a filled Pydantic object."""
    answer = client().chat.completions.parse(
        **model_options(), response_format=shape,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
    return answer.choices[0].message.parsed
