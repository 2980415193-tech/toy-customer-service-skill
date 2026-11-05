"""Calculate rubric scores from human-reviewed ratings, without judging text."""
import argparse
import json
import sys

WEIGHTS = {"D1": 15, "D2": 25, "D3": 20, "D4": 10,
           "D5": 10, "D6": 10, "D7": 5, "D8": 5}


def calculate(data):
    if not isinstance(data, dict):
        raise ValueError("Input must be a JSON object")
    ratings = data.get("ratings")
    if not isinstance(ratings, dict) or set(ratings) != set(WEIGHTS):
        raise ValueError("ratings must contain exactly D1 through D8")
    reasons = data.get("reasons", {})
    if not isinstance(reasons, dict):
        raise ValueError("reasons must be an object")
    gates = data.get("gate_issues", [])
    critical = data.get("critical_unknowns", [])
    for label, items in (("gate_issues", gates), ("critical_unknowns", critical)):
        if not isinstance(items, list) or any(not isinstance(x, str) or not x.strip() for x in items):
            raise ValueError(label + " must be a list of nonempty strings")
    applicable = scoreable = 0
    subtotal = 0.0
    details = {}
    unknown = []
    for dimension, weight in WEIGHTS.items():
        rating = ratings[dimension]
        if isinstance(rating, str) and rating in ("U", "N/A"):
            reason = reasons.get(dimension)
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError(dimension + " requires a reason for U or N/A")
            if rating == "U":
                applicable += weight
                unknown.append(dimension)
            details[dimension] = {"rating": rating, "points": None, "weight": weight, "reason": reason}
        elif type(rating) is int and 0 <= rating <= 4:
            applicable += weight
            scoreable += weight
            points = weight * rating / 4
            subtotal += points
            details[dimension] = {"rating": rating, "points": points, "weight": weight}
        else:
            raise ValueError(dimension + " must be an integer from 0 to 4, U, or N/A")
    if applicable == 0:
        raise ValueError("At least one dimension must be applicable")
    coverage = scoreable / applicable
    normalized = round(subtotal / scoreable * 100, 2) if scoreable and coverage >= 0.8 else None
    status = "partial_only" if coverage < 0.8 else ("provisional" if unknown else "complete")
    grade = None
    if status == "complete" and not gates and not critical:
        grade = ("reusable" if normalized >= 90 else "qualified" if normalized >= 80
                 else "revise" if normalized >= 70 else "rewrite")
    return {"dimensions": details, "subtotal": subtotal, "scoreable_weight": scoreable,
            "applicable_weight": applicable, "coverage_percent": round(coverage * 100, 2),
            "status": status, "normalized_score": normalized, "grade": grade,
            "unknown_dimensions": unknown, "gate_issues": gates, "critical_unknowns": critical,
            "review_status": "blocked_by_gate" if gates else "needs_verification" if critical or unknown else "scoring_complete",
            "note": "Scores do not authorize messages or order actions."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="JSON input file, or - for stdin")
    args = parser.parse_args()
    try:
        if args.input == "-":
            data = json.load(sys.stdin)
        else:
            with open(args.input, encoding="utf-8-sig") as handle:
                data = json.load(handle)
        result = calculate(data)
    except (ValueError, OSError) as error:
        parser.exit(2, "Error: " + str(error) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
