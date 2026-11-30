"""The user test's questionnaire (paper, Sections 4.3 and 7.3).

Testers open it with the "Feedback" button (src/Feedback.tsx, where the wording of every item
is). Answers are stored here under the participant number only (T01, ..., given when the
entrance code is entered): no name, no e-mail address.

    SUS          System Usability Scale, 10 items          -> sus score 0-100
    pu1-pu3      TAM perceived usefulness                   -> H3: mean at least 4
    peou1-peou3  TAM perceived ease of use                  -> H3: mean at least 4
    bi1-bi2      intention to use
    trust        "I trust Flatty's estimate ..."            -> H2: share who agree (4-5), group A vs B
    understand   "I understand why ..."                     -> checks that group B really saw less
    problems     which pain points from Table 1 Flatty helped with

Command line (from backend/):

    .venv/bin/python -m app.user_test codes add S0A S0B     # entrance codes; the last letter is the group
    .venv/bin/python -m app.user_test codes list
    .venv/bin/python -m app.user_test participants          # who entered when (T01, T02, ...) and in which group
    .venv/bin/python -m app.user_test summary               # the numbers for H2 and H3, per group
    .venv/bin/python -m app.user_test export results.csv    # every answer, for the appendix

Developers can also download the CSV at /api/tester/responses.csv (testers can't).
"""

import csv
import io
import sys
from statistics import mean

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import db, tester_codes
from .site_gate import current_tester

SUS = [f"sus{i}" for i in range(1, 11)]
SCALES = {"usefulness": ["pu1", "pu2", "pu3"], "ease_of_use": ["peou1", "peou2", "peou3"], "intention": ["bi1", "bi2"]}
LIKERT = SUS + [item for items in SCALES.values() for item in items] + ["trust", "understand"]
# The rows of Table 1 in the paper, plus "none".
PROBLEMS = ["which_listings", "why_no_reply", "scams", "writing", "many_sites", "none"]

router = APIRouter(prefix="/api/tester")


class Answers(BaseModel):
    likert: dict[str, int]
    problems: list[str] = []
    comment: str = Field("", max_length=4000)


@router.post("/responses", status_code=201)
def submit(answers: Answers, request: Request):
    if set(answers.likert) != set(LIKERT) or any(not 1 <= value <= 5 for value in answers.likert.values()):
        raise HTTPException(status_code=400, detail={"code": "incomplete", "message": "Please answer every statement."})
    if not set(answers.problems) <= set(PROBLEMS):
        raise HTTPException(status_code=400, detail={"code": "bad_problem", "message": "Unknown answer."})
    tester = current_tester(request) or {"id": "", "group": ""}
    with db.connect() as conn:
        db.save_test_response(conn, tester["id"], tester["group"],
                              {"likert": answers.likert, "problems": answers.problems}, answers.comment.strip())
    return {"ok": True}


@router.get("/responses.csv")  # the site gate keeps testers out of this one
def download():
    return Response(export_csv(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="flatty-user-test.csv"', "Cache-Control": "no-store"})


def sus_score(likert: dict[str, int]) -> float:
    """Brooke (1996): odd items count (answer - 1), even items (5 - answer); the sum times 2.5."""
    return 2.5 * sum(likert[f"sus{i}"] - 1 if i % 2 else 5 - likert[f"sus{i}"] for i in range(1, 11))


def scored(row: dict) -> dict:
    likert = row["answers"]["likert"]
    return {
        "participant": row["participant"] or "(team)",
        "group": row["test_group"],
        "submitted_at": row["submitted_at"],
        "sus": sus_score(likert),
        **{scale: round(mean(likert[item] for item in items), 2) for scale, items in SCALES.items()},
        "trust": likert["trust"],
        "understand": likert["understand"],
        "problems": ";".join(row["answers"]["problems"]),
        "comment": row["comment"] or "",
        **{item: likert[item] for item in LIKERT},
    }


def export_csv() -> str:
    with db.connect() as conn:
        rows = [scored(row) for row in db.test_responses(conn)]
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return out.getvalue()


def summary() -> str:
    with db.connect() as conn:
        rows = [scored(row) for row in db.test_responses(conn) if row["participant"]]  # testers only
    if not rows:
        return "No answers from testers yet."
    lines = [f"{'Group':<7}{'n':>3}{'SUS':>8}{'Useful':>8}{'Ease':>7}{'Intent':>8}{'Trust agree':>13}{'Understand':>12}"]
    for group, label in (("A", "A"), ("B", "B"), (None, "All")):
        part = [row for row in rows if group is None or row["group"] == group]
        if not part:
            continue
        agree = sum(row["trust"] >= 4 for row in part) / len(part)
        lines.append(
            f"{label:<7}{len(part):>3}{mean(r['sus'] for r in part):>8.1f}{mean(r['usefulness'] for r in part):>8.2f}"
            f"{mean(r['ease_of_use'] for r in part):>7.2f}{mean(r['intention'] for r in part):>8.2f}"
            f"{agree:>12.0%} {mean(r['understand'] for r in part):>11.2f}"
        )
    counts = {problem: sum(problem in row["problems"].split(";") for row in rows) for problem in PROBLEMS}
    lines += [
        "",
        "H2: trust agree = share answering 4 or 5. Confirmed if A is at least 20 percentage points above B.",
        "H3: confirmed if Useful and Ease are both at least 4.00 (All).",
        "",
        "Flatty helped with (Table 1): " + ", ".join(f"{problem} {count}" for problem, count in counts.items()),
    ]
    return "\n".join(lines)


def main(args: list[str]) -> int:
    groups = {"A": "facts shown", "B": "level only"}
    if args[:2] == ["codes", "add"] and len(args) > 2:
        try:
            created = tester_codes.add(args[2:])
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1
        for code, new in created:
            print(f"{code}   (group {code[-1]}: {groups[code[-1]]}){'' if new else '  already existed'}")
        print(f"\nSaved in {tester_codes.CODES_FILE}. Testers type the code on the password page.")
        return 0
    if args == ["codes", "list"]:
        found = tester_codes.codes()
        print("\n".join(f"{code}   (group {group}: {groups[group]})" for code, group in found.items())
              if found else f"No entrance codes yet ({tester_codes.CODES_FILE}).")
        return 0
    if args == ["participants"]:
        with db.connect() as conn:
            rows = db.testers(conn)
            answered = {row["participant"] for row in db.test_responses(conn)}
        for row in rows:
            print(f"{row['id']}   group {row['test_group']}   entered {row['entered_at']}"
                  f"{'   questionnaire sent' if row['id'] in answered else ''}")
        if not rows:
            print("Nobody has entered an entrance code yet.")
        return 0
    if args == ["summary"]:
        print(summary())
        return 0
    if args and args[0] == "export" and len(args) <= 2:
        text = export_csv()
        if len(args) == 2:
            with open(args[1], "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
            print(f"Wrote {args[1]}.")
        else:
            sys.stdout.write(text)
        return 0
    print(__doc__.split("Command line (from backend/):", 1)[1].split("Developers", 1)[0].rstrip(), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
