import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from sync_publications import AUTHOR, collect, sync


class PublicationSyncTest(unittest.TestCase):
    profile = {"authorId": AUTHOR, "hIndex": 7, "citationCount": 120}
    first_page = {"offset": 0, "data": [{"title": "One"}], "next": 1}

    def test_complete_snapshot(self):
        read = Mock(side_effect=[self.profile, self.first_page, {"offset": 1, "data": [{"title": "Two"}]}])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sync.js"
            sync(path, read)
            data = json.loads(path.read_text().removeprefix("window.publicationSync = ").strip().removesuffix(";"))
        self.assertEqual([p["title"] for p in data["papers"]], ["One", "Two"])
        self.assertEqual((data["hIndex"], data["citationCount"]), (7, 120))
        self.assertEqual(read.call_args.kwargs["offset"], 1)

    def test_failed_or_truncated_response_preserves_snapshot(self):
        for failure in (TimeoutError(), {"offset": 1, "data": []}, {"data": [{"title": "Unexpected"}]}):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "sync.js"
                path.write_text("last successful snapshot")
                with self.assertRaises((TimeoutError, ValueError)):
                    sync(path, Mock(side_effect=[self.profile, self.first_page, failure]))
                self.assertEqual(path.read_text(), "last successful snapshot")

    def test_invalid_author_metrics(self):
        with self.assertRaises(ValueError):
            collect(Mock(return_value={"authorId": AUTHOR, "citationCount": 0}))
