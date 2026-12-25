import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

API_KEY = (
    os.getenv("GEMINI_API_KEY")
    or os.getenv("API_KEY")
    or ""
).strip()
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-2.5-flash").strip()
STORE_DISPLAY_NAME = os.getenv("STORE_DISPLAY_NAME", "optisigns-store")
ARTICLES_DIR = Path(os.getenv("ARTICLES_DIR", "articles"))
MAX_TOKENS_PER_CHUNK = int(os.getenv("MAX_TOKENS_PER_CHUNK", "500"))
MAX_OVERLAP_TOKENS = int(os.getenv("MAX_OVERLAP_TOKENS", "50"))

SYSTEM_PROMPT = (
    "You are OptiBot, the customer-support bot for OptiSigns.com.\n"
    "• Tone: helpful, factual, concise.\n"
    "• Only answer using the uploaded docs.\n"
    "• Max 5 bullet points; else link to the doc.\n"
    "• Cite up to 3 \"Article URL:\" lines per reply."
)

if not API_KEY:
    raise ValueError(
        "GEMINI_API_KEY is missing."
    )
