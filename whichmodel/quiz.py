"""한 회에 낼 문제를 고르고, 끝난 회차를 정리한다.

이 모듈은 Streamlit을 import하지 않는다.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Optional

ROUND_SIZE = 7
TREE_SHARE = 4  # 한 회 7문제 가운데 선택 트리의 몫. 나머지는 실패 진단이다.

# 버릇 표시(content.HABITS)를 진단 세 가지로 묶는다
HABIT_GROUPS = {
    "over": ("over_model", "over_effort"),
    "under": ("under_model", "under_effort"),
    "context": ("skipped_context",),
}
HABIT_GROUP_KO = {"over": "과하게 고름", "under": "부족하게 고름", "context": "맥락 점검을 건너뜀"}


def pool(scenarios: List[Dict[str, Any]], domain: str) -> List[Dict[str, Any]]:
    """분야에 맞는 문제. domain이 all이면 모두."""
    return [s for s in scenarios if domain == "all" or s["domain"] == domain]


def pick_round(
    scenarios: List[Dict[str, Any]],
    domain: str,
    play_counts: Optional[Dict[str, int]] = None,
    rng: Optional[random.Random] = None,
    size: int = ROUND_SIZE,
) -> List[str]:
    """한 회에 낼 문제의 id를 고른다. 덜 풀어 본 문제가 먼저 나오고 유형을 섞는다."""
    rng = rng or random.Random()
    play_counts = play_counts or {}

    def ordered(kind: str) -> List[str]:
        ids = [s["id"] for s in pool(scenarios, domain) if s["type"] == kind]
        rng.shuffle(ids)
        return sorted(ids, key=lambda i: play_counts.get(i, 0))  # 안정 정렬이라 같은 횟수끼리는 섞인 채다

    trees, others = ordered("tree"), ordered("diagnose")
    want_trees = min(len(trees), max(TREE_SHARE, size - len(others)))
    chosen = trees[:want_trees] + others[: size - want_trees]
    chosen = chosen[:size]
    rng.shuffle(chosen)
    return chosen


def summarize(answers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """한 회의 답을 총점, 유형별 점수, 버릇으로 정리한다.

    answers의 항목: scenario_id, type, points, max_points, habits(버릇 표시 목록)
    """
    by_type: Dict[str, Dict[str, int]] = {}
    habits = {group: {"count": 0, "scenarios": []} for group in HABIT_GROUPS}
    for answer in answers:
        entry = by_type.setdefault(answer["type"], {"points": 0, "max_points": 0, "count": 0})
        entry["points"] += answer["points"]
        entry["max_points"] += answer["max_points"]
        entry["count"] += 1
        for group, tags in HABIT_GROUPS.items():
            # 한 문제에서 같은 묶음의 표시가 여럿이어도 한 번으로 센다
            if any(tag in answer["habits"] for tag in tags):
                habits[group]["count"] += 1
                habits[group]["scenarios"].append(answer["scenario_id"])
    return {
        "points": sum(a["points"] for a in answers),
        "max_points": sum(a["max_points"] for a in answers),
        "count": len(answers),
        "by_type": by_type,
        "habits": habits,
    }


def habit_messages(summary: Dict[str, Any]) -> List[Dict[str, str]]:
    """버릇 진단을 읽을 문장으로 만든다. 두 문제 이상에서 보이면 버릇으로 본다."""
    total = summary["count"]
    habits = summary["habits"]
    messages = []
    if habits["over"]["count"] >= 2:
        messages.append({
            "group": "over",
            "title": "과하게 고르는 편이다",
            "text": "%d문제 가운데 %d문제에서 일이 필요로 하는 것보다 큰 모델이나 높은 추론도를 골랐다. "
            "결과는 같고 값과 시간만 더 든다. 일상적인 일은 작은 모델과 그 모델의 기본 추론도로 충분하다."
            % (total, habits["over"]["count"]),
        })
    if habits["under"]["count"] >= 2:
        messages.append({
            "group": "under",
            "title": "부족하게 고르는 편이다",
            "text": "%d문제 가운데 %d문제에서 일에 비해 작은 모델을 고르거나 추론도를 기본값 아래로 낮췄다. "
            "원인을 모르는 문제, 낯선 분야, 오래 이어지는 작업은 큰 모델을 고를 신호다."
            % (total, habits["under"]["count"]),
        })
    if habits["context"]["count"] >= 1:
        messages.append({
            "group": "context",
            "title": "맥락 점검을 건너뛰었다",
            "text": "%d문제에서 원인이 맥락이나 지시에 있었는데 모델이나 추론도를 바꿨다. "
            "결과가 틀렸으면 설정을 만지기 전에, 필요한 자료와 지시를 주었는지부터 본다."
            % habits["context"]["count"],
        })
    if not messages:
        if habits["over"]["count"] or habits["under"]["count"]:
            text = "과하게 고른 문제가 %d개, 부족하게 고른 문제가 %d개 있었지만 한쪽으로 쏠리지는 않았다." % (
                habits["over"]["count"],
                habits["under"]["count"],
            )
        else:
            text = "과하게 고르거나 부족하게 고른 문제가 없었고, 맥락도 먼저 살폈다."
        messages.append({"group": "none", "title": "뚜렷한 버릇은 보이지 않는다", "text": text})
    return messages


def compare(previous: List[Dict[str, Any]], current: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """이번 회차를 같은 별명의 지난 회차들과 견준다. 지난 회차가 없으면 None.

    previous의 항목: score, max_score (끝낸 순서대로). 문제 수가 달라도 견줄 수 있게 백분율로 본다.
    """
    done = [r for r in previous if r.get("max_score")]
    if not done:
        return None

    def percent(points: int, max_points: int) -> int:
        return round(100 * points / max_points) if max_points else 0

    now = percent(current["points"], current["max_points"])
    last = percent(done[-1]["score"], done[-1]["max_score"])
    past = [percent(r["score"], r["max_score"]) for r in done]
    return {
        "now": now,
        "last": last,
        "change": now - last,
        "best_before": max(past),
        "average_before": round(sum(past) / len(past)),
        "rounds_before": len(done),
        "is_best": now > max(past),
    }
