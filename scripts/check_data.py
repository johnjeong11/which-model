"""data/ 아래 사실 파일과 문제 파일을 검사한다.

    python scripts/check_data.py            문제 형식과 점수를 검사하고 점수표를 보여 준다
    python scripts/check_data.py 파일.yaml ...      적어 준 문제 파일만 검사한다
    python scripts/check_data.py --review 파일.md   사람이 읽을 검토용 문서를 만든다
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from whichmodel import content  # noqa: E402
from whichmodel.labels import DOMAIN_KO, GRADE_KO, LEVEL_KO, QUALITY_KO  # noqa: E402



def grid(scenario, node, facts):
    """모델 × 추론도 점수표를 마크다운 표로 만든다. 기본 추론도 칸에는 *를 붙인다."""
    lines = ["| | " + " | ".join(facts.effort_ids) + " |", "|---|" + "---|" * len(facts.effort_ids)]
    for model in facts.model_ids:
        cells = []
        for effort in facts.effort_ids:
            outcome = content.resolve(node, {"model": model, "effort": effort}, facts)
            cell = "%d %s" % (outcome["points"], GRADE_KO[outcome["grade"]])
            if effort == facts.default_effort(model):
                cell += " *"
            if outcome.get("next"):
                cell += " →"
            cells.append(cell)
        lines.append("| %s | " % facts.model(model)["name"] + " | ".join(cells) + " |")
    return "\n".join(lines)


def outcome_block(label, outcome, facts):
    rules = ", ".join(outcome["basis"])
    lines = [
        "**%s** — %d점, %s" % (label, outcome["points"], GRADE_KO[outcome["grade"]]),
        "",
        "- 품질 %s · 시간 %s · 비용 %s"
        % (QUALITY_KO[outcome["quality"]], LEVEL_KO[outcome["time"]], LEVEL_KO[outcome["cost"]]),
        "- 결과: " + facts.render(outcome["result"]),
        "- 왜: " + facts.render(outcome["why"]),
        "- 근거: " + rules,
    ]
    if outcome.get("habits"):
        lines.append("- 버릇 표시: " + ", ".join(outcome["habits"]))
    if outcome.get("next"):
        lines.append("- 다음 단계: " + outcome["next"])
    return "\n".join(lines)


def review(scenarios, facts):
    out = []
    for scenario in scenarios:
        situation = scenario["situation"]
        out += [
            "## %s (%s)" % (scenario["title"], DOMAIN_KO[scenario["domain"]]),
            "",
            "- 일: " + facts.render(situation["task"]),
            "- 주어진 맥락: " + facts.render(situation["context"]),
            "- 시간: " + situation["constraints"]["time"],
            "- 비용: " + situation["constraints"]["cost"],
            "- 틀렸을 때: " + situation["constraints"]["risk"],
        ]
        if "used" in situation:
            out.append("- 쓴 설정: %s + %s" % (facts.model(situation["used"]["model"])["name"], situation["used"]["effort"]))
        if "outcome" in situation:
            out.append("- 나온 결과: " + facts.render(situation["outcome"]))
        out.append("")
        for node_id, node in scenario["nodes"].items():
            if node["kind"] == "model_effort":
                out += [
                    "### 모델과 추론도 고르기",
                    "",
                    "칸의 숫자는 점수, `*`는 그 모델의 기본 추론도, `→`는 다음 단계가 있는 가지다.",
                    "",
                    grid(scenario, node, facts),
                    "",
                ]
                for outcome in node["outcomes"]:
                    when = outcome["when"]
                    label = "%s × %s" % (
                        ", ".join(facts.model(m)["name"] for m in when["model"]),
                        ", ".join(when["effort"]),
                    )
                    out += [outcome_block(label, outcome, facts), ""]
            else:
                out += ["### 고르기 (%s)" % node_id, "", "> " + facts.render(node["prompt"]), ""]
                for option in node["options"]:
                    out += [outcome_block(option["label"], option, facts), ""]
        out += ["**정리:** " + facts.render(scenario["lesson"]), ""]
    return "\n".join(out)


def main(argv):
    facts = content.load_facts()
    if argv and not argv[0].startswith("--"):
        scenarios = content.load_scenarios(only=[Path(arg).name for arg in argv])
        argv = []
    else:
        scenarios = content.load_scenarios()
    errors = []
    for scenario in scenarios:
        errors += content.validate(scenario, facts)
    for rule_id, rule in facts.rules.items():
        for source in rule["sources"]:
            if source["src"] not in facts.sources:
                errors.append("facts.yaml: 규칙 %s가 없는 출처 %r를 가리킨다" % (rule_id, source["src"]))
    if errors:
        print("\n".join(errors))
        return 1

    if len(argv) == 2 and argv[0] == "--review":
        Path(argv[1]).write_text(review(scenarios, facts), encoding="utf-8")
        print("검토용 문서를 썼다: " + argv[1])
        return 0

    for scenario in scenarios:
        print("\n%s  [%s]" % (scenario["title"], scenario["id"]))
        for node in scenario["nodes"].values():
            if node["kind"] == "model_effort":
                print(grid(scenario, node, facts))
        totals = sorted({content.walk(scenario, p, facts)["points"] for p in content.all_paths(scenario, facts)})
        print("가능한 총점: " + ", ".join(str(t) for t in totals))
    print("\n문제 %d개, 근거 규칙 %d개. 잘못 없음." % (len(scenarios), len(facts.rules)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
