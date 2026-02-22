from decimal import Decimal


# Business logic layer


def score_match(freelancer_skills: list[str], job_stack: list[str]) -> tuple[Decimal, dict]:
    fs = {s.lower().strip() for s in (freelancer_skills or []) if s}
    js = {s.lower().strip() for s in (job_stack or []) if s}

    if not js:
        return Decimal("0"), {"reason": "job_stack_empty"}

    overlap = sorted(fs.intersection(js))
    score = Decimal(len(overlap)) / Decimal(len(js))

    explanation = {
        "overlap": overlap,
        "job_stack_size": len(js),
        "freelancer_skill_size": len(fs),
    }
    return score.quantize(Decimal("0.001")), explanation
