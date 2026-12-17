"""한 회 문제 고르기와 결과 정리."""
import random

from whichmodel import quiz


def answer(scenario_id, kind="tree", points=10, habits=()):
    return {"scenario_id": scenario_id, "type": kind, "points": points, "max_points": 10, "habits": list(habits)}


def test_round_has_seven_distinct_problems_of_both_types(scenarios):
    ids = quiz.pick_round(list(scenarios.values()), "all", rng=random.Random(1))
    assert len(ids) == len(set(ids)) == quiz.ROUND_SIZE
    kinds = [scenarios[i]["type"] for i in ids]
    assert kinds.count("tree") == 4
    assert kinds.count("diagnose") == 3


def test_round_keeps_to_the_chosen_domain(scenarios):
    for domain in ("general", "dev"):
        ids = quiz.pick_round(list(scenarios.values()), domain, rng=random.Random(2))
        assert len(ids) == quiz.ROUND_SIZE
        assert {scenarios[i]["domain"] for i in ids} == {domain}


def test_less_played_problems_come_first(scenarios):
    trees = [s["id"] for s in scenarios.values() if s["type"] == "tree"]
    fresh = set(trees[:4])
    counts = {i: 3 for i in trees if i not in fresh}
    ids = quiz.pick_round(list(scenarios.values()), "all", play_counts=counts, rng=random.Random(3))
    assert fresh <= set(ids)


def test_summary_adds_up_scores_by_type():
    summary = quiz.summarize([answer("a", points=10), answer("b", points=4), answer("c", "diagnose", points=3)])
    assert (summary["points"], summary["max_points"], summary["count"]) == (17, 30, 3)
    assert summary["by_type"]["tree"] == {"points": 14, "max_points": 20, "count": 2}
    assert summary["by_type"]["diagnose"] == {"points": 3, "max_points": 10, "count": 1}


def test_habits_are_counted_once_per_problem():
    summary = quiz.summarize([
        answer("a", points=1, habits=["over_model", "over_effort"]),
        answer("b", points=6, habits=["over_model"]),
        answer("c", points=4, habits=["under_model"]),
        answer("d", "diagnose", points=0, habits=["skipped_context"]),
    ])
    assert summary["habits"]["over"] == {"count": 2, "scenarios": ["a", "b"]}
    assert summary["habits"]["under"]["count"] == 1
    assert summary["habits"]["context"]["count"] == 1


def test_habit_messages_need_two_problems_but_context_needs_one():
    summary = quiz.summarize([
        answer("a", habits=["over_model"]),
        answer("b", habits=["over_effort"]),
        answer("c", habits=["under_model"]),
        answer("d", habits=["skipped_context"]),
    ])
    assert [m["group"] for m in quiz.habit_messages(summary)] == ["over", "context"]


def test_no_habit_message_when_nothing_stands_out():
    assert [m["group"] for m in quiz.habit_messages(quiz.summarize([answer("a"), answer("b")]))] == ["none"]
    one_each = quiz.summarize([answer("a", habits=["over_model"]), answer("b", habits=["under_effort"])])
    assert [m["group"] for m in quiz.habit_messages(one_each)] == ["none"]


def test_compare_with_earlier_rounds():
    now = quiz.summarize([answer("a", points=8), answer("b", points=6)])  # 70%
    assert quiz.compare([], now) is None
    result = quiz.compare([{"score": 35, "max_score": 70}, {"score": 42, "max_score": 70}], now)
    assert result["now"] == 70
    assert result["last"] == 60
    assert result["change"] == 10
    assert result["best_before"] == 60
    assert result["average_before"] == 55
    assert result["is_best"] is True
