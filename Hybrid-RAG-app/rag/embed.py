"""Turns text into vectors with OpenAI. Used for the chunks and for each question."""
import os
import sys

import faiss
import numpy as np
from langsmith.wrappers import wrap_openai
from openai import OpenAI

import config


def embed(texts):
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is missing. Add it to the .env file in Hybrid-RAG-app.")
    client = wrap_openai(OpenAI())
    answer = client.embeddings.create(model=config.EMBED_MODEL, input=texts)
    vectors = np.array([row.embedding for row in answer.data], dtype="float32")
    faiss.normalize_L2(vectors)
    return vectors
