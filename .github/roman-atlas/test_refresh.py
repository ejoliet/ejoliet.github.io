from unittest import TestCase, main
from unittest.mock import patch

import refresh

NOW = "2026-12-27T01:00:00Z"


def sample(count=5, status="Scheduled", at=NOW):
    return {
        "title": "An observation",
        "status": status,
        "statusAt": at,
        "mast": {"at": at, "count": count, "mission": "wfi"},
    }


class Changes(TestCase):
    def test_initial_counts(self):
        self.assertEqual(refresh.changes({1: {"status": "Scheduled"}}, {1: sample()}, NOW), [])

    def test_new_program_status_first_data_and_more(self):
        old = {1: sample(0), 2: sample()}
        new = {1: sample(4, "Completed"), 2: sample(10), 3: sample(0)}
        events = refresh.changes(old, new, NOW)
        self.assertEqual(
            [(e["id"], e["kind"]) for e in events],
            [(1, "status"), (1, "mast"), (2, "mast"), (3, "new")],
        )
        self.assertEqual(events[0]["before"], "Scheduled")
        self.assertEqual(events[2]["after"] - events[2]["before"], 5)

    def test_stale_sources_and_removals(self):
        old = {1: sample(), 2: sample(), 3: sample()}
        new = {1: sample(7, "Approved", "2026-12-20T00:00:00Z"), 2: sample(2), 3: sample()}
        self.assertEqual(refresh.changes(old, new, NOW), [])

    @patch("refresh.request")
    def test_bad_source(self, request):
        request.return_value = b'{"totalResults":0,"search_params":{"conditions":[]}}'
        with self.assertRaises(ValueError):
            refresh.mast_count((1006, "wfi"))

    @patch("refresh.request")
    def test_official_record(self, request):
        request.return_value = b"""<main><h1>COM/WFI 1006</h1>
          <b>Title:</b> Demo<br><b>Cycle:</b> 0<br>
          <b>Program Status:</b><a>Program has been Completed</a></main>"""
        self.assertEqual(refresh.program(1006)["status"], "Completed")
        with self.assertRaises(ValueError):
            refresh.program(1007)


if __name__ == "__main__":
    main()
