"""Print a summary of the latest traced runs from LangSmith.

Run this AFTER traced_app.py. It reads LANGSMITH_API_KEY and
LANGSMITH_PROJECT from the same .env file.
"""
import os

from dotenv import load_dotenv
from langsmith import Client

load_dotenv()

PROJECT = os.getenv("LANGSMITH_PROJECT", "default")
NUM_RUNS = 3


def find_prompt(inputs):
    """Dig the user's prompt text out of the run's inputs."""
    if isinstance(inputs, dict):
        if isinstance(inputs.get("content"), str):
            return inputs["content"]
        for value in inputs.values():
            text = find_prompt(value)
            if text:
                return text
    elif isinstance(inputs, list):
        for item in inputs:
            text = find_prompt(item)
            if text:
                return text
    elif isinstance(inputs, str):
        return inputs
    return None


def short(text, width=45):
    text = " ".join((text or "").split())
    return text if len(text) <= width else text[: width - 3] + "..."


client = Client()

# Newest runs come first, so take the latest few and put them back in order.
runs = list(client.list_runs(project_name=PROJECT, run_type="llm", limit=NUM_RUNS))
runs.reverse()

if not runs:
    print(f"No runs found in project '{PROJECT}'. Is tracing on?")
    raise SystemExit(1)

most_tokens = max((r.total_tokens or 0) for r in runs)
total_cost = 0.0

print(f"Project: {PROJECT}")
for i, run in enumerate(runs, start=1):
    latency = (run.end_time - run.start_time).total_seconds() if run.end_time else 0.0
    tokens = run.total_tokens or 0
    cost = float(run.total_cost or 0)
    total_cost += cost
    prompt = '"' + short(find_prompt(run.inputs)) + '"'
    marker = "  <- the expensive one" if tokens == most_tokens else ""
    print(f"run {i}  {prompt:<48} {latency:6.2f}s  {tokens:>6,} tokens  ${cost:.6f}{marker}")

print(f"Total cost for the whole run: ${total_cost:.6f}")
