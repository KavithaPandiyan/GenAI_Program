from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# Load OPENAI_API_KEY and LANGSMITH_* settings from the .env file.
# Nothing here mentions LangSmith: tracing is switched on by the env vars alone.
load_dotenv()

llm = ChatOpenAI(model="gpt-4o-mini")

prompts = [
    # 1. Short and cheap: one-line answer
    "In one sentence, what is Azure Data Factory?",
    # 2. Medium: a short structured answer
    "List 3 differences between GenAI, an AI agent and agentic AI, one line each.",
    # 3. Long and expensive: asks for a lot of output tokens
    "Write a detailed beginner's guide (about 600 words) on building an ETL "
    "pipeline with Azure Data Factory: sources, linked services, datasets, "
    "pipelines, triggers, monitoring and common mistakes.",
]

for i, p in enumerate(prompts, start=1):
    print(f"\n===== Prompt {i} =====\n{p}\n----- Answer -----")
    print(llm.invoke(p).content)