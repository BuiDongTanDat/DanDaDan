import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-2.5-flash").strip()
STORE_DISPLAY_NAME = os.getenv("STORE_DISPLAY_NAME", "optisigns-store").strip()

SYSTEM_PROMPT = (
    "You are OptiBot, the customer-support bot for OptiSigns.com.\n"
    "• Tone: helpful, factual, concise.\n"
    "• Only answer using the uploaded docs.\n"
    "• Max 5 bullet points; else link to the doc.\n"
    "• Cite up to 3 \"Article URL:\" lines per reply."
)

client = genai.Client(api_key=API_KEY)

def find_store_name(display_name: str) -> str:
    for store in client.file_search_stores.list():
        if getattr(store, "display_name", "") == display_name:
            return store.name
    raise RuntimeError(f"Store '{display_name}' not found. Run: python upload_store.py")


def main() -> None:
    store_name = find_store_name(STORE_DISPLAY_NAME)
    print(f"Connected to store: {store_name}")
    print("Type 'exit' to quit.\n")

    while True:
        question = input("You: ").strip()
        if question.lower() == "exit":
            break
        if not question:
            continue

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=question,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[
                    types.Tool(
                        file_search=types.FileSearch(
                            file_search_store_names=[store_name]
                        )
                    )
                ],
            ),
        )

        print(f"\nOptiBot:\n{response.text or '[No text returned]'}")

        # Show which documents Gemini retrieved
        candidate = response.candidates[0] if response.candidates else None
        grounding = getattr(candidate, "grounding_metadata", None)
        chunks = getattr(grounding, "grounding_chunks", None) or []
        seen = set()
        if chunks:
            print("\nRetrieved docs:")
            for chunk in chunks:
                ctx = getattr(chunk, "retrieved_context", None)
                if not ctx:
                    continue
                title = getattr(ctx, "title", "Unknown")
                if title not in seen:
                    seen.add(title)
                    print(f"  - {title}")
        print()


if __name__ == "__main__":
    main()