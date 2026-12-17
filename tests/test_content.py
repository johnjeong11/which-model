"""문제 파일과 채점 계산."""
import copy

from whichmodel import content


def test_every_scenario_is_valid(facts, scenarios):
    errors = [e for s in scenarios.values() for e in content.validate(s, facts)]
    assert errors == []


def test_first_set_has_the_planned_mix(scenarios):
    kinds = [(s["type"], s["domain"]) for s in scenarios.values()]
    assert kinds.count(("tree", "general")) == 6
    assert kinds.count(("tree", "dev")) == 6
    assert kinds.count(("diagnose", "general")) == 5
    assert kinds.count(("diagnose", "dev")) == 5


def test_best_first_pick_scores_ten(facts, scenarios):
    walk = content.walk(scenarios["tree-intermittent-logout"], [{"model": "opus", "effort": "medium"}], facts)
    assert walk["points"] == 10
    assert walk["done"]
    assert walk["habits"] == []


def test_recovering_after_a_weak_pick_adds_partial_points(facts, scenarios):
    scenario = scenarios["tree-intermittent-logout"]
    first = content.walk(scenario, [{"model": "sonnet", "effort": "high"}], facts)
    assert (first["points"], first["done"], first["next_node"]) == (4, False, "retry_stuck")
    recovered = content.walk(scenario, [{"model": "sonnet", "effort": "high"}, {"option": "model"}], facts)
    assert recovered["points"] == 7
    assert recovered["done"]
    assert recovered["habits"] == ["under_model"]


def test_context_trap_splits_points_between_pick_and_next_move(facts, scenarios):
    scenario = scenarios["tree-event-notice"]
    best = content.walk(scenario, [{"model": "haiku", "effort": "medium"}, {"option": "context"}], facts)
    assert best["points"] == 10
    missed = content.walk(scenario, [{"model": "haiku", "effort": "medium"}, {"option": "effort"}], facts)
    assert missed["points"] == 5
    assert missed["habits"] == ["skipped_context"]


def test_overkill_is_marked_as_a_habit(facts, scenarios):
    walk = content.walk(scenarios["tree-meeting-minutes"], [{"model": "fable", "effort": "max"}], facts)
    assert walk["points"] == 1
    assert set(walk["habits"]) == {"over_model", "over_effort"}


def test_impossible_next_moves_are_hidden(facts, scenarios):
    node = scenarios["tree-event-notice"]["nodes"]["retry"]
    ids = lambda pick: [o["id"] for o in content.available_options(node, pick)]  # noqa: E731
    assert ids({"model": "haiku", "effort": "medium"}) == ["context", "effort", "model"]
    assert ids({"model": "haiku", "effort": "max"}) == ["context", "model"]
    assert ids({"model": "fable", "effort": "max"}) == ["context"]


def test_diagnose_scenario_scores_its_single_choice(facts, scenarios):
    scenario = scenarios["diag-translation-terms"]
    assert content.walk(scenario, [{"option": "context"}], facts)["points"] == 10
    assert content.walk(scenario, [], facts)["setting"] == scenario["situation"]["used"]


def test_every_path_stays_within_ten_points(facts, scenarios):
    for scenario in scenarios.values():
        totals = [content.walk(scenario, picks, facts)["points"] for picks in content.all_paths(scenario, facts)]
        assert max(totals) == content.MAX_POINTS, scenario["id"]
        assert min(totals) >= 0, scenario["id"]


def test_validate_reports_a_missing_combination(facts, scenarios):
    broken = copy.deepcopy(scenarios["tree-meeting-minutes"])
    broken["nodes"]["pick"]["outcomes"].pop()
    errors = content.validate(broken, facts)
    assert any("조합의 결과가 없다" in e for e in errors)


def test_validate_reports_a_wrong_total(facts, scenarios):
    broken = copy.deepcopy(scenarios["tree-meeting-minutes"])
    broken["nodes"]["pick"]["outcomes"][0]["points"] = 9
    assert any("가장 좋은 길의 점수" in e for e in content.validate(broken, facts))


def test_validate_reports_an_unknown_rule(facts, scenarios):
    broken = copy.deepcopy(scenarios["diag-translation-terms"])
    broken["nodes"]["fix"]["options"][0]["basis"] = ["no_such_rule"]
    assert any("facts.yaml에 없는 근거" in e for e in content.validate(broken, facts))


def test_placeholders_follow_the_facts_file(facts):
    assert facts.render("{opus}의 기본값은 {opus_default}") == "Opus 5.5의 기본값은 medium"
