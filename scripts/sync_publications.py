"""Save a complete Semantic Scholar author snapshot for the static homepage."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

AUTHOR = "2223947194"
BASE = f"https://api.semanticscholar.org/graph/v1/author/{AUTHOR}"
FIELDS = "title,authors,abstract,year,publicationDate,citationCount,venue,publicationTypes,url,externalIds"
OUTPUT = Path(__file__).resolve().parents[1] / "includes/publication-sync.js"


def fetch(path, **params):
    headers = {"User-Agent": "Safwan-publications-sync/1.0"}
    if key := os.getenv("S2_API_KEY"):
        headers["x-api-key"] = key
    request = Request(BASE + path + "?" + urlencode(params), headers=headers)
    for attempt in range(4):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if attempt == 3 or error.code not in (429, 500, 502, 503, 504):
                raise
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(5 * 2**attempt)


def collect(read=fetch):
    profile = read("", fields="hIndex,citationCount")
    if profile.get("authorId") != AUTHOR or not all(
        type(profile.get(k)) is int and profile[k] >= 0 for k in ("hIndex", "citationCount")
    ):
        raise ValueError("Missing or invalid author metrics")
    papers = []
    offset = 0
    while True:
        page = read("/papers", fields=FIELDS, offset=offset, limit=100)
        rows = page.get("data")
        if page.get("offset") != offset or not isinstance(rows, list) or not rows:
            raise ValueError("Incomplete author papers response")
        if not all(isinstance(row, dict) and isinstance(row.get("title"), str)
                   and row["title"].strip() for row in rows):
            raise ValueError("Invalid paper in response")
        papers.extend(rows)
        if page.get("next") is None:
            break
        if page["next"] != offset + len(rows):
            raise ValueError("Unexpected pagination offset")
        offset = page["next"]
    return {"date": datetime.now(timezone.utc).date().isoformat(), "hIndex": profile["hIndex"],
            "citationCount": profile["citationCount"], "papers": papers}


def sync(output=OUTPUT, read=fetch):
    snapshot = collect(read)
    content = "window.publicationSync = " + json.dumps(snapshot, ensure_ascii=True, indent=2) + ";\n"
    temp = output.with_suffix(".tmp")
    temp.write_text(content, encoding="utf-8")
    temp.replace(output)
    print(f"Synced {len(snapshot['papers'])} papers and author metrics for {snapshot['date']}.")


if __name__ == "__main__":
    sync()
