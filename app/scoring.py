"""Store exact integer scores internally and expose grades on a five-point scale."""

from collections.abc import Iterable

PENALTY = {"low": 5, "medium": 10, "high": 20, "critical": 30}
SCORE_RULE = "5 minus 0.25/0.5/1/1.5 per low/medium/high/critical finding, minimum 0"
SEVERITY_GUIDE = (
    "Use one finding per distinct problem. Describe the evidence and impact, "
    "then recommend a concrete change. Rate impact: low for local friction or cleanup, "
    "medium for a clear problem with a workaround, high for a broken important task "
    "or serious exposure, and critical only for a core task that is broadly blocked "
    "or a severe security impact directly supported by the evidence. "
    "Do not invent issues to fill the response or produce a numerical grade."
)


def stored_score(severities: Iterable[str]) -> int:
    return max(0, 100 - sum(PENALTY[severity] for severity in severities))


def five_point_score(score: int) -> float:
    return score / 20
