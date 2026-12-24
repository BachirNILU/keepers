"""How often do the suggestions agree with the photographer? Measured only on decisions they made
themselves: a suggestion accepted in bulk agrees with itself and would inflate every number."""

from keepers.library import Library

MIN_DECISIONS = 20


def kappa(tp: int, fp: int, fn: int, tn: int) -> float | None:
    """Cohen's kappa: agreement beyond what two independent raters would reach by chance."""
    n = tp + fp + fn + tn
    if not n:
        return None
    observed = (tp + tn) / n
    chance = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n**2
    return None if chance == 1 else round((observed - chance) / (1 - chance), 3)


def scores(tp: int, fp: int, fn: int, tn: int) -> dict:
    n = tp + fp + fn + tn
    return {
        "decisions": n,
        "agreement": round((tp + tn) / n, 3) if n else None,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "kappa": kappa(tp, fp, fn, tn),
        "confusion": {"both_keep": tp, "suggested_only": fp, "you_only": fn, "both_drop": tn},
    }


def compare(lib: Library) -> dict:
    rows = lib.rows("SELECT suggestion, decision FROM photos WHERE decision_source = 'you' "
                    "AND suggestion IN ('keep', 'maybe', 'reject')")  # fmt: skip
    tp = sum(r["suggestion"] == "keep" and r["decision"] == "pick" for r in rows)
    fp = sum(r["suggestion"] == "keep" and r["decision"] == "reject" for r in rows)
    fn = sum(r["suggestion"] != "keep" and r["decision"] == "pick" for r in rows)
    tn = len(rows) - tp - fp - fn
    out = scores(tp, fp, fn, tn)
    out["enough"] = len(rows) >= MIN_DECISIONS
    return out
