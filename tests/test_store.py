"""기록 저장과 통계. 방문은 세션마다 한 번만 센다."""
import pytest

from whichmodel.store import Store, clean_nickname


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")


def play(store, nickname, scores, finish=True):
    round_id = store.start_round(nickname, "all")
    for position, (scenario_id, points) in enumerate(scores):
        store.save_answer(round_id, position, scenario_id, "tree", [{"model": "haiku", "effort": "low"}], points, 10, [])
    if finish:
        store.finish_round(round_id)
    return round_id


def test_same_session_is_counted_once(store):
    assert store.record_visit("s1") is True
    assert store.record_visit("s1") is False
    assert store.record_visit("s1") is False
    assert store.record_visit("s2") is True
    assert store.totals()["visits"] == 2


def test_visits_survive_reopening_the_file(tmp_path):
    Store(tmp_path / "a.db").record_visit("s1")
    again = Store(tmp_path / "a.db")
    again.record_visit("s1")
    assert again.totals()["visits"] == 1


def test_users_are_counted_by_nickname(store):
    play(store, "가", [("x", 10)])
    play(store, "가", [("x", 5)])
    play(store, "나", [("x", 7)], finish=False)
    totals = store.totals()
    assert totals["users"] == 2
    assert totals["rounds_started"] == 3
    assert totals["rounds_finished"] == 2


def test_finishing_a_round_stores_the_total(store):
    round_id = play(store, "가", [("x", 10), ("y", 4)], finish=False)
    assert store.finished_rounds("가") == []
    assert store.finish_round(round_id) == {"score": 14, "max_score": 20}
    rounds = store.finished_rounds("가")
    assert [(r["score"], r["max_score"]) for r in rounds] == [(14, 20)]


def test_saving_the_same_position_twice_does_not_double_count(store):
    round_id = store.start_round("가", "all")
    store.save_answer(round_id, 0, "x", "tree", [], 3, 10, [])
    store.save_answer(round_id, 0, "x", "tree", [], 3, 10, [])
    assert store.finish_round(round_id) == {"score": 3, "max_score": 10}


def test_play_counts_are_per_nickname(store):
    play(store, "가", [("x", 10), ("y", 4)])
    play(store, "가", [("x", 8)])
    play(store, "나", [("y", 1)])
    assert store.play_counts("가") == {"x": 2, "y": 1}
    assert store.play_counts("다") == {}


def test_scenario_stats_put_the_hardest_first(store):
    play(store, "가", [("easy", 10), ("hard", 2)])
    play(store, "나", [("easy", 8), ("hard", 4)])
    stats = store.scenario_stats()
    assert [s["scenario_id"] for s in stats] == ["hard", "easy"]
    assert stats[0]["plays"] == 2
    assert stats[0]["average"] == 3
    assert stats[0]["missed"] == 1
    assert stats[1]["average"] == 9
    assert stats[1]["missed"] == 0.5


def test_daily_counts_line_up_by_date(store):
    store.record_visit("s1")
    store.record_visit("s2")
    play(store, "가", [("x", 10)])
    play(store, "가", [("x", 10)])
    play(store, "나", [("x", 10)], finish=False)
    days = store.daily()
    assert len(days) == 1
    assert (days[0]["visits"], days[0]["users"], days[0]["rounds_finished"]) == (2, 2, 2)


def test_nickname_is_trimmed_and_shortened():
    assert clean_nickname("  새벽   달 ") == "새벽 달"
    assert clean_nickname("   ") == ""
    assert len(clean_nickname("가" * 50)) == 20
