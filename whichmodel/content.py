"""사실 파일과 문제 파일을 읽고, 검증하고, 고른 길을 따라 채점한다.

이 모듈은 Streamlit을 import하지 않는다. 화면 코드와 나중의 웹서버가 함께 쓴다.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import yaml

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

GRADES = ("best", "fine", "over", "under", "miss")
HABITS = ("over_model", "over_effort", "under_model", "under_effort", "skipped_context")
QUALITY = ("wrong", "weak", "good", "great")
LEVELS = ("low", "medium", "high", "very_high")
NODE_KINDS = ("model_effort", "choice")
TYPES = ("tree", "diagnose")
DOMAINS = ("general", "dev")
MAX_POINTS = 10

Pick = Dict[str, str]  # {"model": ..., "effort": ...} 또는 {"option": ...}


class Facts:
    def __init__(self, raw: Dict[str, Any]):
        self.raw = raw
        self.models: List[Dict[str, Any]] = raw["models"]
        self.efforts: List[Dict[str, Any]] = raw["efforts"]
        self.rules: Dict[str, Dict[str, Any]] = raw["rules"]
        self.sources: Dict[str, Dict[str, Any]] = raw["sources"]
        self.model_ids = [m["id"] for m in self.models]
        self.effort_ids = [e["id"] for e in self.efforts]

    def model(self, model_id: str) -> Dict[str, Any]:
        return next(m for m in self.models if m["id"] == model_id)

    def default_effort(self, model_id: str) -> str:
        return self.model(model_id)["default_effort"]

    def placeholders(self) -> Dict[str, str]:
        """문제 글의 {haiku}, {opus_default} 같은 자리표시에 넣을 값."""
        values = {}
        for m in self.models:
            values[m["id"]] = m["name"]
            values[m["id"] + "_default"] = m["default_effort"]
        return values

    def render(self, text: str) -> str:
        return text.format_map(self.placeholders())


def load_facts(path: Optional[Path] = None) -> Facts:
    path = path or DATA_DIR / "facts.yaml"
    return Facts(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_scenarios(directory: Optional[Path] = None, only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """문제 파일을 모두 읽는다. only에 파일 이름을 주면 그 파일만 읽는다."""
    directory = directory or DATA_DIR / "scenarios"
    scenarios = []
    for path in sorted(directory.glob("*.yaml")):
        if only is not None and path.name not in only:
            continue
        try:
            scenario = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ValueError("%s: YAML을 읽을 수 없다 (%s)" % (path.name, exc))
        scenario["_file"] = path.name
        scenarios.append(scenario)
    return scenarios


# ── 고른 것에서 결과 찾기 ────────────────────────────────────


def expand_when(when: Dict[str, List[str]], facts: Facts) -> List[Tuple[str, str]]:
    """when 조건이 가리키는 (모델, 추론도) 쌍. 추론도의 `default`는 모델의 기본값으로 푼다."""
    pairs = []
    for model in when.get("model", facts.model_ids):
        for effort in when.get("effort", facts.effort_ids):
            if effort == "default":
                effort = facts.default_effort(model)
            pairs.append((model, effort))
    return pairs


def _matches(cond: Dict[str, List[str]], pick: Optional[Pick]) -> bool:
    if not pick or not cond:
        return False
    return all(pick.get(key) in values for key, values in cond.items())


def available_options(node: Dict[str, Any], last_pick: Optional[Pick]) -> List[Dict[str, Any]]:
    """choice 노드에서 지금 고를 수 있는 선택지. 이미 최대 추론도면 '올린다'를 숨기는 식이다."""
    return [o for o in node["options"] if not _matches(o.get("unless", {}), last_pick)]


def resolve(node: Dict[str, Any], pick: Pick, facts: Facts) -> Dict[str, Any]:
    """노드에서 고른 것에 해당하는 결과를 돌려준다."""
    if node["kind"] == "model_effort":
        target = (pick["model"], pick["effort"])
        for outcome in node["outcomes"]:
            if target in expand_when(outcome["when"], facts):
                return outcome
        raise KeyError("결과가 없는 조합: %s + %s" % target)
    for option in node["options"]:
        if option["id"] == pick["option"]:
            return option
    raise KeyError("없는 선택지: %s" % pick["option"])


def used_setting(scenario: Dict[str, Any]) -> Optional[Pick]:
    """실패 진단 문제에서 틀린 결과가 나왔을 때 쓰고 있던 모델과 추론도."""
    return scenario["situation"].get("used")


def walk(scenario: Dict[str, Any], picks: List[Pick], facts: Facts) -> Dict[str, Any]:
    """고른 순서대로 문제를 따라가며 단계별 결과와 점수를 모은다."""
    steps = []
    node_id: Optional[str] = scenario["start"]
    setting = used_setting(scenario)
    for pick in picks:
        if node_id is None:
            raise ValueError("문제가 끝났는데 고른 것이 남았다")
        outcome = resolve(scenario["nodes"][node_id], pick, facts)
        steps.append({"node": node_id, "pick": pick, "outcome": outcome})
        if "model" in pick:
            setting = pick
        node_id = outcome.get("next")
    return {
        "steps": steps,
        "points": sum(s["outcome"]["points"] for s in steps),
        "habits": [h for s in steps for h in s["outcome"].get("habits", [])],
        "next_node": node_id,
        "setting": setting,  # 마지막으로 고른(또는 쓰고 있던) 모델과 추론도
        "done": node_id is None,
    }


def all_paths(scenario: Dict[str, Any], facts: Facts) -> Iterator[List[Pick]]:
    """문제에서 갈 수 있는 모든 길. 검증과 트리 보기에 쓴다."""

    def from_node(node_id: str, last_pick: Optional[Pick]) -> Iterator[List[Pick]]:
        node = scenario["nodes"][node_id]
        if node["kind"] == "model_effort":
            candidates = [
                ({"model": m, "effort": e}, resolve(node, {"model": m, "effort": e}, facts))
                for m in facts.model_ids
                for e in facts.effort_ids
            ]
        else:
            candidates = [({"option": o["id"]}, o) for o in available_options(node, last_pick)]
        for pick, outcome in candidates:
            anchor = pick if "model" in pick else last_pick
            if outcome.get("next"):
                for rest in from_node(outcome["next"], anchor):
                    yield [pick] + rest
            else:
                yield [pick]

    return from_node(scenario["start"], used_setting(scenario))


# ── 검증 ────────────────────────────────────────────────────


def _check_outcome(where: str, outcome: Dict[str, Any], scenario: Dict[str, Any], facts: Facts) -> List[str]:
    errors = []
    for key in ("grade", "points", "quality", "time", "cost", "result", "why", "basis"):
        if key not in outcome:
            errors.append("%s: %s 항목이 없다" % (where, key))
    if errors:
        return errors
    if outcome["grade"] not in GRADES:
        errors.append("%s: 모르는 grade %r" % (where, outcome["grade"]))
    if outcome["quality"] not in QUALITY:
        errors.append("%s: 모르는 quality %r" % (where, outcome["quality"]))
    for key in ("time", "cost"):
        if outcome[key] not in LEVELS:
            errors.append("%s: 모르는 %s %r" % (where, key, outcome[key]))
    if not isinstance(outcome["points"], int) or outcome["points"] < 0:
        errors.append("%s: points는 0 이상의 정수여야 한다" % where)
    for habit in outcome.get("habits", []):
        if habit not in HABITS:
            errors.append("%s: 모르는 habit %r" % (where, habit))
    if outcome.get("habits") and outcome["grade"] in ("best", "fine"):
        errors.append("%s: %s 등급에는 버릇 표시를 달지 않는다" % (where, outcome["grade"]))
    if not outcome["basis"]:
        errors.append("%s: 근거(basis)가 비어 있다" % where)
    for rule in outcome["basis"]:
        if rule not in facts.rules:
            errors.append("%s: facts.yaml에 없는 근거 %r" % (where, rule))
    if outcome.get("next") and outcome["next"] not in scenario["nodes"]:
        errors.append("%s: 없는 노드로 이어진다 %r" % (where, outcome["next"]))
    for key in ("result", "why"):
        try:
            facts.render(outcome[key])
        except (KeyError, IndexError, ValueError) as exc:
            errors.append("%s: %s의 자리표시를 풀 수 없다 (%s)" % (where, key, exc))
    return errors


def _check_situation(name: str, scenario: Dict[str, Any], facts: Facts) -> List[str]:
    errors = []
    situation = scenario["situation"]
    texts = {"lesson": scenario["lesson"]}
    for key in ("task", "context", "constraints"):
        if key not in situation:
            errors.append("%s: situation.%s 항목이 없다" % (name, key))
    for key in ("time", "cost", "risk"):
        if key not in situation.get("constraints", {}):
            errors.append("%s: situation.constraints.%s 항목이 없다" % (name, key))
        else:
            texts["constraints." + key] = situation["constraints"][key]
    for key in ("task", "context", "outcome"):
        if key in situation:
            texts[key] = situation[key]
    if scenario["type"] == "diagnose":
        # 실패 진단은 틀린 결과와 그때의 설정을 보고 시작한다
        for key in ("used", "outcome"):
            if key not in situation:
                errors.append("%s: 실패 진단 문제에 situation.%s 항목이 없다" % (name, key))
        start = scenario["nodes"].get(scenario["start"], {})
        if start.get("kind") != "choice":
            errors.append("%s: 실패 진단 문제는 choice 노드로 시작해야 한다" % name)
    used = situation.get("used")
    if used is not None:
        if used.get("model") not in facts.model_ids:
            errors.append("%s: situation.used의 모델을 모른다 %r" % (name, used.get("model")))
        if used.get("effort") not in facts.effort_ids:
            errors.append("%s: situation.used의 추론도를 모른다 %r" % (name, used.get("effort")))
    for node_id, node in scenario["nodes"].items():
        if "prompt" in node:
            texts["%s.prompt" % node_id] = node["prompt"]
    for key, text in texts.items():
        try:
            facts.render(text)
        except (KeyError, IndexError, ValueError) as exc:
            errors.append("%s: %s의 자리표시를 풀 수 없다 (%s)" % (name, key, exc))
    return errors


def validate(scenario: Dict[str, Any], facts: Facts) -> List[str]:
    """문제 하나의 잘못을 사람이 읽을 수 있는 문장으로 돌려준다. 빈 목록이면 통과."""
    name = scenario.get("id", scenario.get("_file", "?"))
    errors: List[str] = []
    for key in ("id", "type", "domain", "title", "situation", "start", "nodes", "lesson"):
        if key not in scenario:
            errors.append("%s: %s 항목이 없다" % (name, key))
    if errors:
        return errors
    if scenario["type"] not in TYPES:
        errors.append("%s: 모르는 type %r" % (name, scenario["type"]))
    if scenario["domain"] not in DOMAINS:
        errors.append("%s: 모르는 domain %r" % (name, scenario["domain"]))
    errors += _check_situation(name, scenario, facts)
    if scenario["start"] not in scenario["nodes"]:
        errors.append("%s: start가 없는 노드를 가리킨다" % name)
        return errors

    for node_id, node in scenario["nodes"].items():
        where = "%s/%s" % (name, node_id)
        if node.get("kind") not in NODE_KINDS:
            errors.append("%s: 모르는 kind %r" % (where, node.get("kind")))
            continue
        if node["kind"] == "model_effort":
            seen: Dict[Tuple[str, str], int] = {}
            for i, outcome in enumerate(node["outcomes"]):
                for model in outcome["when"].get("model", []):
                    if model not in facts.model_ids:
                        errors.append("%s: 모르는 모델 %r" % (where, model))
                for effort in outcome["when"].get("effort", []):
                    if effort not in facts.effort_ids + ["default"]:
                        errors.append("%s: 모르는 추론도 %r" % (where, effort))
                for pair in expand_when(outcome["when"], facts):
                    seen[pair] = seen.get(pair, 0) + 1
                errors += _check_outcome("%s[%d]" % (where, i), outcome, scenario, facts)
            for model in facts.model_ids:
                for effort in facts.effort_ids:
                    count = seen.get((model, effort), 0)
                    if count == 0:
                        errors.append("%s: %s + %s 조합의 결과가 없다" % (where, model, effort))
                    elif count > 1:
                        errors.append("%s: %s + %s 조합의 결과가 %d개다" % (where, model, effort, count))
        else:
            if "prompt" not in node:
                errors.append("%s: prompt가 없다" % where)
            ids = [o.get("id") for o in node["options"]]
            if len(set(ids)) != len(ids):
                errors.append("%s: 선택지 id가 겹친다" % where)
            for option in node["options"]:
                if "label" not in option:
                    errors.append("%s/%s: label이 없다" % (where, option.get("id")))
                errors += _check_outcome("%s/%s" % (where, option.get("id")), option, scenario, facts)
    if errors:
        return errors

    best = 0
    reached = set()
    for picks in all_paths(scenario, facts):
        result = walk(scenario, picks, facts)
        best = max(best, result["points"])
        reached.update(step["node"] for step in result["steps"])
    if best != MAX_POINTS:
        errors.append("%s: 가장 좋은 길의 점수가 %d점이다 (%d점이어야 한다)" % (name, best, MAX_POINTS))
    for node_id in scenario["nodes"]:
        if node_id not in reached:
            errors.append("%s/%s: 어느 길로도 닿지 않는 노드다" % (name, node_id))
    return errors
