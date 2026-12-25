import sys

from services.scape_articles import scrape_articles
from services.upload_service import sync_articles


def main() -> None:
    print("[Main] Scraping articles...")
    saved_files = scrape_articles()
    if not saved_files:
        raise RuntimeError("No articles were scraped.")

    print("\n[Main] Syncing articles to Gemini File Search Store...")
    sync_articles()

    print("\n[Main] Completed!")
    sys.exit(0)


if __name__ == "__main__":
    main()
