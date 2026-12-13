"""Fill missing abstracts from exact Crossref DOI records, retaining previous hits."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parents[1] / "includes"


def snapshot(name):
    text = (DATA / name).read_text(encoding="utf-8")
    return json.loads(text.split(" = ", 1)[1].strip().removesuffix(";"))


class AbstractText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, text):
        self.parts.append(text)

    def handle_endtag(self, tag):
        if tag.split(":")[-1] in {"p", "title", "sec"}:
            self.parts.append(" ")

    def handle_starttag(self, tag, attrs):
        if tag.split(":")[-1] == "br":
            self.parts.append(" ")


def extract(record, doi):
    if record.get("DOI", "").lower() != doi or not record.get("abstract"):
        return ""
    parser = AbstractText()
    parser.feed(record["abstract"])
    parser.close()
    return re.sub(r"^abstract\b[\s:.-]*", "", " ".join("".join(parser.parts).split()), flags=re.I)


def lookup(doi):
    url = "https://api.crossref.org/works/" + quote(doi, safe="/")
    request = Request(url, headers={"User-Agent": "SafwanPortfolio/1.0 (+https://safwanalselwi.github.io)"})
    with urlopen(request, timeout=15) as response:
        return extract(json.load(response)["message"], doi)


def main():
    papers = snapshot("scholar-publications.js") + (snapshot("publication-sync.js") or {}).get("papers", [])
    cache = snapshot("publication-abstracts.js")
    known, wanted = set(), set()
    for paper in papers:
        doi = ((paper.get("externalIds") or {}).get("DOI") or "").strip().lower()
        if doi:
            (known if (paper.get("abstract") or "").strip() else wanted).add(doi)

    initial = len(cache)
    errors = []
    for doi in sorted(wanted - known - cache.keys()):
        try:
            abstract = lookup(doi)
            if abstract:
                cache[doi] = abstract
        except HTTPError as error:
            if error.code != 404:
                errors.append(f"{doi}: HTTP {error.code}")
            if error.code in (403, 429):
                break
        except (URLError, TimeoutError, ValueError, KeyError) as error:
            errors.append(f"{doi}: {error}")
    if len(cache) != initial:
        output = DATA / "publication-abstracts.js"
        temp = output.with_suffix(".tmp")
        temp.write_text("window.publicationAbstracts = " + json.dumps(cache, indent=2, sort_keys=True)
                        + ";\n", encoding="utf-8")
        temp.replace(output)
    print(f"Recovered {len(cache) - initial} new abstracts; {len(cache)} cached.")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
