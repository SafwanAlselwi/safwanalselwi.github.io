"""Refresh the two all-time metrics from the public Google Scholar profile."""
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import urlopen

PROFILE = "https://scholar.google.com/citations?user=t0_UIMMAAAAJ&hl=en"
OUTPUT = Path(__file__).resolve().parents[1] / "includes/scholar-metrics.js"


class MetricsTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.rows = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.active = dict(attrs).get("id") == "gsc_rsb_st"
        if self.active and tag == "tr":
            self.rows.append([])
        if self.active and self.rows and tag in ("td", "th"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.cell is not None and tag in ("td", "th"):
            self.rows[-1].append("".join(self.cell).strip())
            self.cell = None
        if tag == "table":
            self.active = False


def parse_metrics(html):
    table = MetricsTable()
    table.feed(html)
    if not table.rows or "All" not in table.rows[0]:
        raise ValueError("Google Scholar all-time metrics table is unavailable")
    column = table.rows[0].index("All")
    fields = {"Citations": "citationCount", "h-index": "hIndex"}
    metrics = {}
    for row in table.rows[1:]:
        if len(row) > column and row[0] in fields:
            value = row[column]
            if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", value):
                raise ValueError("Invalid Google Scholar metric")
            metrics[fields[row[0]]] = int(value.replace(",", ""))
    if metrics.keys() != set(fields.values()):
        raise ValueError("Incomplete Google Scholar metrics")
    return metrics


def sync():
    with urlopen(PROFILE, timeout=30) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        metrics = parse_metrics(response.read().decode(charset, errors="replace"))
    metrics["date"] = datetime.now(timezone.utc).date().isoformat()
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_text("window.scholarMetrics = " + json.dumps(metrics) + ";\n", encoding="utf-8")
    temp.replace(OUTPUT)


if __name__ == "__main__":
    sync()
