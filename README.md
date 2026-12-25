# DanDaDan

A mini-clone utilizing the Gemini API to synchronize support articles into Markdown, store them in a Gemini File Search Store, and answer queries with cited information.

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate
py -m pip install -r requirements.txt
copy .env.sample .env
```

Set `GEMINI_API_KEY` into the `.env` file.

## How to run locally

```powershell
# Scrape at least 30 articles, sync, and exit
py main.py

# Test the assistant in the terminal
py test_chat.py

```

In `test_chat.py`:
- Enter question: `How do I add a YouTube video?` and press `Enter`.
- Type `exit` to quit.


## Vector Store and Chunking

- The scraper fetches articles via the Zendesk Help Center API, converts HTML to Markdown, and strips out navigation elements, advertisements, and scripts.
- Gemini handles uploads via API; each file uses SHA-256 hashing to skip unchanged files, upload new or updated files, or delete duplicate documents.
- Default chunking: maximum 500 tokens/chunk, 50-token overlap.- Logs report `added`, `updated`, `skipped`, `failed`, and the estimated number of chunks.

## Docker

```powershell
docker build -t mini-bot .
docker run --rm -e GEMINI_API_KEY=your_key -e API_KEY=your_key mini-bot
```

The container executes the scrape and sync process once and exits with code 0.

## Daily Job

GitHub Actions runs the synchronization daily at **02:00 UTC**:
https://github.com/BuiDongTanDat/DanDaDan/actions/workflows/daily-sync.yml

The job runs the scraper, checks for changes using SHA-256, and uploads only the delta. Logs from the latest run are saved in the `article-store-sync-log` artifact.

View the example log: [sync-log.txt](log/sync-log.txt)

## Screenshot Results
- Screenshot showing articles sync:

![Sync articles](images/Sync_articles.png)

- Screenshot showing a correct answer with citations:

![Quick sanity check](images/Quick_sanity_check.png)

- Screenshot showing test daily article sync via Github Action:

![Quick sanity check](images/Testing_daily_cron_job.png)