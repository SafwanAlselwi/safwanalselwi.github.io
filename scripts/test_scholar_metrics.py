import unittest

from sync_scholar_metrics import parse_metrics


class ScholarMetricsTest(unittest.TestCase):
    table = """<table id="gsc_rsb_st">
        <tr><th></th><th>All</th><th>Since 2021</th></tr>
        <tr><td><a>Citations</a></td><td>2,533</td><td>2527</td></tr>
        <tr><td><a>h-index</a></td><td>13</td><td>12</td></tr></table>"""

    def test_all_time_column(self):
        self.assertEqual(parse_metrics(self.table), {"citationCount": 2533, "hIndex": 13})

    def test_rejects_unusable_responses(self):
        for html in ("Please verify you are human", self.table.replace("All", "Recent"),
                     self.table.replace("2,533", "—"), self.table.replace("h-index", "other")):
            with self.subTest(html=html), self.assertRaises(ValueError):
                parse_metrics(html)
