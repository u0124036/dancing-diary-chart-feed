"""Reels 候選歌單：發布時間換算、近 14 天權重與併入候選池（不呼叫外部網路）。"""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import build_feed as bf
from test_ranking_rules import _entry

NOW = dt.datetime(2026, 12, 26, 8, 0, tzinfo=dt.timezone.utc)
URL = "https://www.instagram.com/reel/{}/"
DAY_1, DAY_5, DAY_11 = URL.format("DhXZ_D1hMma"), URL.format("DhK2o_gRX4a"), URL.format("Dg9xRHpKH2d")


def _itunes(tid, title, artist):
    return {"trackId": tid, "trackName": title, "artistName": artist, "artistId": 1,
            "trackViewUrl": f"https://music.apple.com/tw/song/{tid}", "primaryGenreName": "韓國流行樂"}


class ReelsCandidatesTests(unittest.TestCase):
    def _load(self, content, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reels.json"
            path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            return bf.load_reels_candidates(path, NOW, **kwargs)

    def test_published_time_comes_from_link(self):
        taipei = dt.timezone(dt.timedelta(hours=8))
        self.assertEqual(bf.reel_published_at(DAY_5).astimezone(taipei).strftime("%m/%d %H:%M"), "12/20 20:00")
        for bad in ("https://example.com/reel/DhK2o_gRX4a/", URL.format("short"), "", None):
            self.assertIsNone(bf.reel_published_at(bad))

    def test_recency_weight_boundaries(self):
        day = dt.timedelta(days=1)
        second = dt.timedelta(seconds=1)
        for age, want in ((0 * day, 1), (7 * day, 1), (7 * day + second, 0.5), (14 * day, 0.5),
                          (14 * day + second, 0), (-second, 0)):
            self.assertEqual(bf.reel_recency_weight(NOW - age, NOW), want, age)

    def test_load_sums_weight_dedupes_links_and_limits(self):
        rows = [
            {"title": "Old", "artist": "A", "reels": [DAY_11, DAY_11]},
            {"title": "New", "artist": "B", "reels": [DAY_5]},
            {"title": "Both", "artist": "C", "reels": [DAY_1, DAY_11]},
        ]
        self.assertEqual([(c["title"], c["weight"]) for c in self._load(rows)],
                         [("Both", 1.5), ("New", 1.0), ("Old", 0.5)])
        self.assertEqual([c["title"] for c in self._load(rows, limit=1)], ["Both"])

    def test_bad_file_or_rows_never_break_daily_run(self):
        self.assertEqual(bf.load_reels_candidates("/nonexistent/reels.json", NOW), [])
        self.assertEqual(self._load("{broken"), [])
        self.assertEqual(self._load({"title": "x"}), [])
        rows = [None, {"title": "x"}, {"title": 1, "artist": "a", "reels": []},
                {"title": "Good", "artist": "A", "reels": [None, DAY_5]}]
        self.assertEqual([c["title"] for c in self._load(rows)], ["Good"])

    def test_new_song_goes_first_without_signals(self):
        pool = [_entry("1", "Magnetic", "ILLIT", tw_rank=1)]
        result = bf.enrich_pool_with_reels(
            pool, [{"title": "123-78", "artist": "BOYNEXTDOOR", "weight": 1}],
            search_fn=lambda *a: [_itunes(8, "123-78", "Someone Else"), _itunes(9, "123-78", "BOYNEXTDOOR")],
        )
        self.assertEqual([e["item"]["id"] for e in result], ["9", "1"])
        self.assertEqual([result[0][k] for k in ("twRank", "krRank", "ytPopularRank")], [None] * 3)
        self.assertEqual(bf.select_query_entries(result, 1), [result[0]])

    def test_existing_song_moves_forward_without_lookup_or_duplicate(self):
        pool = [_entry("1", "Magnetic", "ILLIT", tw_rank=1), _entry("2", "RUDE!", "Hearts2Hearts", tw_rank=99)]

        def no_lookup(*_):
            self.fail("已在候選池的歌不應再查 iTunes")

        result = bf.enrich_pool_with_reels(
            pool, [{"title": "RUDE!", "artist": "Hearts2Hearts", "weight": 1}] * 2, search_fn=no_lookup)
        self.assertEqual([e["item"]["id"] for e in result], ["2", "1"])
        self.assertEqual(result[0]["twRank"], 99)

    def test_falls_back_to_artist_search(self):
        def search(term, *_):
            return [_itunes(9, "123-78", "BOYNEXTDOOR")] if term == "BOYNEXTDOOR" else []

        result = bf.enrich_pool_with_reels(
            [], [{"title": "123-78", "artist": "BOYNEXTDOOR", "weight": 1}], search_fn=search)
        self.assertEqual([e["item"]["id"] for e in result], ["9"])

    def test_similar_title_by_same_artist_is_not_matched(self):
        want = [{"title": "Love Story", "artist": "A", "weight": 1}]
        pool = [_entry("1", "Love", "A", tw_rank=1), _entry("2", "Love Story", "A", tw_rank=2)]
        self.assertEqual([e["item"]["id"] for e in bf.enrich_pool_with_reels(pool, want)], ["2", "1"])
        result = bf.enrich_pool_with_reels(
            [], want, search_fn=lambda *a: [_itunes(1, "Love", "A"), _itunes(2, "Love Story", "A")])
        self.assertEqual([e["item"]["id"] for e in result], ["2"])

    def test_unmatched_song_is_skipped(self):
        pool = [_entry("1", "Magnetic", "ILLIT", tw_rank=1)]
        result = bf.enrich_pool_with_reels(
            pool, [{"title": "Nope", "artist": "Nobody", "weight": 1}],
            search_fn=lambda *a: [_itunes(9, "Nope", "Other")])
        self.assertEqual(result, pool)


if __name__ == "__main__":
    unittest.main()
