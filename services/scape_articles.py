import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Comment
from dotenv import load_dotenv
from markdownify import MarkdownConverter

load_dotenv()

BASE_URL = (os.getenv("BASE_URL") or "https://support.optisigns.com").strip()
API_URL = f"{BASE_URL}/api/v2/help_center/en-us/articles.json"

ARTICLES_DIR = Path(os.getenv("ARTICLES_DIR", "articles"))
ARTICLE_LIMIT = int(os.getenv("ARTICLE_LIMIT", "30"))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))

REMOVE_SELECTORS = [
    "script",
    "style",
    "noscript",
    "iframe",
    "form",
    "nav",
    ".breadcrumbs",
    ".article-votes",
    ".article-footer",
    ".share-links",
    ".advertisement",
    ".ads",
    "[hidden]",
    '[aria-hidden="true"]',
]

ALLOWED_ATTRIBUTES = {
    "href",
    "src",
    "alt",
    "title",
    "id",
    "name",
    "width",
    "height",
    "class",
}


class CustomMarkdownConverter(MarkdownConverter):
    def convert_pre(self, el, text="", convert_as_inline=False, **kwargs):
        code_element = el.find("code")
        if code_element:
            code = code_element.get_text()
            classes = code_element.get("class", [])
        else:
            code = el.get_text()
            classes = el.get("class", [])

        language = ""
        for class_name in classes:
            if class_name.startswith("language-"):
                language = class_name.replace("language-", "")
                break
            if class_name.startswith("lang-"):
                language = class_name.replace("lang-", "")
                break

        code = code.strip("\n")
        longest_backticks = max(
            (len(match.group()) for match in re.finditer(r"`+", code)),
            default=0,
        )
        fence = "`" * max(3, longest_backticks + 1)
        return f"\n\n{fence}{language}\n{code}\n{fence}\n\n"


# Init converter
converter = CustomMarkdownConverter(heading_style="ATX", bullets="- ")


def fetch_articles(limit: int = ARTICLE_LIMIT) -> list[dict]:
    articles: dict[int, dict] = {}
    next_url: str | None = API_URL
    params: dict | None = {"per_page": min(max(limit, 1), 100)}
    session = requests.Session()
    session.headers.update({"User-Agent": "store-sync-bot/1.0"})

    while next_url and len(articles) < limit:
        response = session.get(next_url, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        result = response.json()

        for article in result.get("articles", []):
            article_id = article.get("id")
            if article_id and article.get("body"):
                articles[article_id] = article

        next_url = result.get("next_page")
        params = None

    return list(articles.values())[:limit]


def clean_html(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html or "", "html.parser")

    for selector in REMOVE_SELECTORS:
        for element in soup.select(selector):
            element.decompose()

    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    for element in soup.find_all(True):
        for attribute in list(element.attrs):
            if attribute not in ALLOWED_ATTRIBUTES:
                del element.attrs[attribute]

    return soup


def normalize_links(soup: BeautifulSoup) -> BeautifulSoup:
    base_domain = urlparse(BASE_URL).netloc

    for link in soup.find_all("a", href=True):
        href = link["href"].strip()
        if href.startswith("#"):
            continue

        parsed = urlparse(href)
        if parsed.netloc == base_domain:
            relative_url = parsed.path
            if parsed.query:
                relative_url += "?" + parsed.query
            if parsed.fragment:
                relative_url += "#" + parsed.fragment
            link["href"] = relative_url

    return soup


def convert_to_markdown(html: str) -> str:
    soup = clean_html(html)
    soup = normalize_links(soup)
    markdown = converter.convert(str(soup))
    markdown = markdown.replace("\r\n", "\n")
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    markdown = "\n".join(line.rstrip() for line in markdown.splitlines())
    return markdown.strip()


# Convert name page to suitable name file: How to => how-to
def slugify(title: str) -> str:
    title = title.lower()
    title = unicodedata.normalize("NFKD", title)
    title = title.encode("ascii", "ignore").decode("ascii")
    title = re.sub(r"[^a-z0-9]+", "-", title)
    return title.strip("-")


def create_markdown_document(article: dict) -> str:
    title = article["title"]
    article_id = article["id"]
    source_url = article.get("html_url", "")
    markdown_body = convert_to_markdown(article.get("body", ""))

    return f"""---
title: {json.dumps(title, ensure_ascii=False)}
article_id: {article_id}
source_url: {json.dumps(source_url, ensure_ascii=False)}
---

# {title}

Article URL: {source_url}

{markdown_body}
"""


def save_article(article: dict, output_dir: Path = ARTICLES_DIR) -> Path:
    content = create_markdown_document(article)
    slug = slugify(article["title"])
    filepath = output_dir / f"{slug}-{article['id']}.md"
    filepath.write_text(content, encoding="utf-8")
    return filepath


def scrape_articles(
    limit: int = ARTICLE_LIMIT, output_dir: Path = ARTICLES_DIR
) -> list[Path]:
    # Auto create directory if not exist
    output_dir.mkdir(parents=True, exist_ok=True)
    articles = fetch_articles(limit=limit)
    print(f"Fetched {len(articles)} articles from {BASE_URL}")

    saved_files: list[Path] = []
    for article in articles:
        try:
            saved_files.append(save_article(article, output_dir=output_dir))
        except Exception as error:
            print(f"[FAILED] {article.get('title', 'unknown')}: {error}")

    print(f"Saved {len(saved_files)} Markdown files to {output_dir.resolve()}")
    return saved_files


if __name__ == "__main__":
    scrape_articles()
