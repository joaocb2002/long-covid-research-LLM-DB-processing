import json
import sqlite3
import unittest
from argparse import Namespace
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from requests.structures import CaseInsensitiveDict

import archive_history as history
import collect_threads as collector
from fetch_posts import ArchiveTimeout, RateLimitError, get_json


class ArchiveDatasetTests(unittest.TestCase):
    def test_rate_limit_response_uses_arctic_shift_reset_headers(self):
        session = Mock()
        session.get.return_value.status_code = 429
        cases = [({"x-ratelimit-reset": "180"}, 180),
                 ({"X-RateLimit-Reset-At": "1795600240"}, 240),
                 ({"X-RateLimit-Reset": "180", "X-RateLimit-Reset-At": "1795600240000",
                   "Retry-After": "260"}, 260)]
        for headers, expected in cases:
            with self.subTest(headers=headers), patch("fetch_posts.time.time", return_value=1795600000):
                session.get.return_value.headers = CaseInsensitiveDict(headers)
                with self.assertRaises(RateLimitError) as failure:
                    get_json(session, "https://example.test", {}, "Arctic Shift")
                self.assertEqual(failure.exception.retry_after, expected)

    def test_archive_query_timeout_uses_only_explicit_retry_after(self):
        session = Mock()
        session.get.return_value.status_code = 422
        session.get.return_value.json.return_value = {"error": "Timeout. Maybe slow down a bit"}
        reset = {"X-RateLimit-Reset": "180", "X-RateLimit-Reset-At": "1795600240"}
        for headers, expected in [(reset, None), ({**reset, "Retry-After": "40"}, 40)]:
            with self.subTest(headers=headers), patch("fetch_posts.time.time", return_value=1795600000):
                session.get.return_value.headers = CaseInsensitiveDict(headers)
                with self.assertRaises(ArchiveTimeout) as failure:
                    get_json(session, "https://example.test", {}, "Arctic Shift")
                self.assertEqual(failure.exception.retry_after, expected)

    def test_resume_comment_page_and_reuse_thread_for_a_new_query(self):
        timestamp = 1_795_600_000
        post = {"id": "post1", "title": "Anxiety and fight or flight", "subreddit": "programming",
                "author": "ExampleUser", "created_utc": timestamp, "num_comments": 101}
        first_comments = [
            {"id": f"c{index}", "parent_id": "t3_post1", "author": "exampleuser",
             "body": "A comment", "created_utc": timestamp + index}
            for index in range(100)
        ]
        last = {"id": "last", "parent_id": "t1_c0", "author": "replyuser", "body": "A reply",
                "created_utc": timestamp + 101}

        with TemporaryDirectory() as root:
            args = Namespace(subreddit="programming", output_dir=Path(root), after=None,
                             limit=5000, include_usernames=True, stats_file=Path(root) / "COLLECTION_STATS.md")
            pages = [history.Page([post], None, []), history.Page(first_comments, timestamp + 98, ["c99"]),
                     KeyboardInterrupt()]
            with patch.object(collector, "download_page", side_effect=pages):
                with self.assertRaises(KeyboardInterrupt):
                    collector.backfill(Mock(), args, ["fight-or-flight"])
            snapshot = args.stats_file.read_text(encoding="utf-8")
            self.assertIn("post scan is **complete**", snapshot)
            self.assertIn("| fight-or-flight | 1 | 1 | 1 | 0 |", snapshot)
            initial_folder, = (Path(root) / "programming" / "fight-or-flight").iterdir()
            args.limit = None

            def resume_page(*args, state, **kwargs):
                self.assertEqual(state["cursor"], timestamp + 98)
                self.assertEqual(state["boundary_ids"], ["c99"])
                return history.Page([last], None, [])

            with patch.object(collector, "download_page", side_effect=resume_page) as fetch:
                self.assertEqual(collector.backfill(Mock(), args, ["fight-or-flight", "anxiety"]), 0)
                fetch.assert_called_once()

            with patch.object(collector, "download_page") as fetch:
                self.assertEqual(collector.backfill(Mock(), args, ["anxiety", "fight-or-flight"]), 0)
                fetch.assert_not_called()
            self.assertEqual(list(initial_folder.parent.iterdir()), [initial_folder])
            self.assertIn("| fight-or-flight | 1 | 0 | 1 | 1 |", args.stats_file.read_text(encoding="utf-8"))

            exported, = Path(root).rglob("post1.json")
            for index_path in Path(root).rglob("index.json"):
                entry, = json.loads(index_path.read_text())["results"]
                self.assertEqual((index_path.parent / entry["file"]).resolve(), exported)
            thread = json.loads(exported.read_text())
            self.assertEqual(len(thread["comments"]), 101)
            self.assertFalse(thread["comments_may_be_incomplete"])
            self.assertEqual(thread["post"]["reddit_id"], "t3_post1")
            self.assertEqual(thread["post"]["author_id"], thread["comments"][0]["author_id"])
            self.assertEqual(thread["comments"][-1]["parent_id"], "t1_c0")

    def test_legacy_migration_reuses_thread_and_recovers_unindexed_file(self):
        with TemporaryDirectory() as root:
            args = Namespace(output_dir=Path(root), subreddit="programming", include_usernames=True)
            scan = {"started_at": "2026-11-25T00:00:00+00:00"}
            shared = collector.shared_thread_directory(args, scan)
            thread = {"post": {"id": "p1"}, "comments": [{"id": "c1"}], "comments_may_be_incomplete": False}
            indices = []
            for query, rank in (("anxiety", 2), ("dysautonomia", 4)):
                folder = args.output_dir / args.subreddit / query / "run"
                folder.mkdir(parents=True)
                path = folder / "index.json"
                path.write_text(json.dumps({"query": query, "include_usernames": True, "results": [],
                                            "search": {"archive_snapshot_at": scan["started_at"]}}))
                (folder / "p1.json").write_text(json.dumps({"query": query, "rank": rank, **thread}))
                indices.append((path, rank))
            collector.migrate_legacy_exports(args, scan, shared)
            stored, = Path(root).rglob("p1.json")
            self.assertEqual(json.loads(stored.read_text()), thread)
            for path, rank in indices:
                entry, = json.loads(path.read_text())["results"]
                self.assertEqual(entry["rank"], rank)
                self.assertEqual((path.parent / entry["file"]).resolve(), stored)

    def test_small_first_page_paginates_past_underreported_comment_count(self):
        post = {"id": "post1", "permalink": "https://www.reddit.com/comments/post1/", "comment_count": 0}
        comments = [{"id": f"c{index}", "body": "Comment", "created_utc": 1_795_600_000 + index}
                    for index in range(26)]
        responses = [{"data": comments[:25]}, {"data": comments[24:]}]
        with TemporaryDirectory() as root, history.open_checkpoint(Path(root) / "dataset.sqlite3") as db:
            with patch.object(history, "get_json", side_effect=responses) as request, patch.object(history.time, "sleep"):
                collected, incomplete, _ = collector.archive_thread(Mock(), db, post, b"secret", usernames=False)
                collector.archive_thread(Mock(), db, post, b"secret", usernames=False)
            self.assertEqual([call.args[2]["limit"] for call in request.call_args_list], [25, 100])
            self.assertEqual(request.call_args_list[1].args[2]["after"], comments[24]["created_utc"] - 1)
            self.assertEqual([row["id"] for row in collected], [row["id"] for row in comments])
            self.assertFalse(incomplete)

    def test_rate_limit_wait_survives_process_restart(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "dataset.sqlite3"
            state = collector.page_state()
            with history.open_checkpoint(path) as db, patch.object(history.time, "time", return_value=1000), \
                    patch.object(history.random, "uniform", return_value=2), \
                    patch.object(history, "read_page", side_effect=RateLimitError("HTTP 429", 180)), \
                    patch.object(history.time, "sleep", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    history.download_page(db, Mock(), "https://example.test", {}, ascending=False, state=state)

            with history.open_checkpoint(path) as db, patch.object(history.time, "time", return_value=1010), \
                    patch.object(history.time, "sleep") as sleep, \
                    patch.object(history, "read_page", return_value=history.Page([], None, [])):
                history.download_page(db, Mock(), "https://example.test", {}, ascending=False, state=state)
                sleep.assert_called_once_with(172)
                self.assertIsNone(history.read_state(db, "retry"))

    def test_ranking_keeps_all_matches_without_an_explicit_limit(self):
        with TemporaryDirectory() as root, history.open_checkpoint(Path(root) / "dataset.sqlite3") as db:
            rows = []
            for number in range(5002):
                post = {"id": str(number), "title": "Anxiety" if number == 0 else "Other title",
                        "body": "Anxiety", "created_at": f"{number:05d}"}
                rows.append((post["id"], number, json.dumps(post)))
            db.executemany("INSERT INTO posts VALUES (?, ?, ?)", rows)
            matches, count = collector.dataset_matches(db, "anxiety", {"before": 6000}, None, 5000)
            self.assertEqual(count, 5002)
            self.assertEqual(len(matches), 5000)
            self.assertEqual(matches[0]["id"], "0")
            uncapped, count = collector.dataset_matches(db, "anxiety", {"before": 6000}, None, None)
            self.assertEqual(len(uncapped), count)
            self.assertEqual(uncapped[:5000], matches)

    def test_report_reader_does_not_block_a_checkpoint_commit(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "dataset.sqlite3"
            with history.open_checkpoint(path) as writer, closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader:
                writer.execute("PRAGMA busy_timeout = 50")
                reader.execute("BEGIN")
                self.assertEqual(reader.execute("SELECT count(*) FROM comments").fetchone()[0], 0)

                history.save_records(writer, "comments:p1", {"finished": True},
                                     "INSERT INTO comments VALUES (?, ?, ?, ?)", [("p1", "c1", 1, "{}")])
                self.assertEqual(reader.execute("SELECT count(*) FROM comments").fetchone()[0], 0)
                reader.commit()
                self.assertEqual(reader.execute("SELECT count(*) FROM comments").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
