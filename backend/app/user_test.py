"""The user test's questionnaire (paper, Sections 4.3 and 7.3).

Testers open it with the "Feedback" button (src/Feedback.tsx, where the wording of every item
is). Answers are stored here under the participant number only (T01, ..., given when the
entrance code is entered): no name, no e-mail address.

    sus1-sus10      System Usability Scale, plain wording        -> SUS score 0-100
    use1-use2       usefulness (TAM, shortened)                  -> H3: mean at least 4
    ease1-ease2     ease of use (TAM, shortened)                 -> H3: mean at least 4
    intent1         intention to use
    trust           "I trust Flatty's guess ..."                 -> H2: share who agree (4-5), group A vs B
    understand      "I understand why ..."                       -> checks that group B really saw less
    wrote_email     yes / no; only after "yes":
      email_send      would they use it: yes / maybe / no
      email_changes   how much they would change: nothing / little / lot
      email_accuracy  1-5, not accurate at all ... completely accurate
      email_wrong     anything wrong or made up: yes / no / not_sure   (H1 from the user's side)
      email comment   what they would change (free text)
    comment         how they liked Flatty, anything else (free text)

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
SCALES = {"usefulness": ["use1", "use2"], "ease_of_use": ["ease1", "ease2"], "intention": ["intent1"]}
LIKERT = SUS + [item for items in SCALES.values() for item in items] + ["trust", "understand"]
# Asked only when wrote_email is "yes".
EMAIL_LIKERT = ["email_accuracy"]
EMAIL_CHOICES = {"email_send": ["yes", "maybe", "no"], "email_changes": ["nothing", "little", "lot"],
                 "email_wrong": ["yes", "no", "not_sure"]}

router = APIRouter(prefix="/api/tester")


class Answers(BaseModel):
    likert: dict[str, int]
    choices: dict[str, str]
    emailComment: str = Field("", max_length=4000)
    comment: str = Field("", max_length=4000)


def _incomplete() -> HTTPException:
    return HTTPException(status_code=400, detail={"code": "incomplete", "message": "Please answer every question."})


@router.post("/responses", status_code=201)
def submit(answers: Answers, request: Request):
    wrote = answers.choices.get("wrote_email")
    if wrote not in ("yes", "no"):
        raise _incomplete()
    likert_ids = LIKERT + (EMAIL_LIKERT if wrote == "yes" else [])
    choice_ids = ["wrote_email"] + (list(EMAIL_CHOICES) if wrote == "yes" else [])
    if set(answers.likert) != set(likert_ids) or any(not 1 <= value <= 5 for value in answers.likert.values()):
        raise _incomplete()
    if set(answers.choices) != set(choice_ids) or any(answers.choices[key] not in EMAIL_CHOICES[key]
                                                      for key in choice_ids if key != "wrote_email"):
        raise _incomplete()
    tester = current_tester(request) or {"id": "", "group": ""}
    stored = {"likert": answers.likert, "choices": answers.choices,
              "email_comment": answers.emailComment.strip() if wrote == "yes" else ""}
    with db.connect() as conn:
        db.save_test_response(conn, tester["id"], tester["group"], stored, answers.comment.strip())
    return {"ok": True}


@router.get("/responses.csv")  # the site gate keeps testers out of this one
def download():
    return Response(export_csv(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="flatty-user-test.csv"', "Cache-Control": "no-store"})


def sus_score(likert: dict[str, int]) -> float:
    """Brooke (1996): odd items count (answer - 1), even items (5 - answer); the sum times 2.5."""
    return 2.5 * sum(likert[f"sus{i}"] - 1 if i % 2 else 5 - likert[f"sus{i}"] for i in range(1, 11))


def scored(row: dict) -> dict:
    likert, choices = row["answers"]["likert"], row["answers"]["choices"]
    return {
        "participant": row["participant"] or "(team)",
        "group": row["test_group"],
        "submitted_at": row["submitted_at"],
        "sus": sus_score(likert),
        **{scale: round(mean(likert[item] for item in items), 2) for scale, items in SCALES.items()},
        "trust": likert["trust"],
        "understand": likert["understand"],
        "wrote_email": choices["wrote_email"],
        **{key: choices.get(key, "") for key in EMAIL_CHOICES},
        "email_accuracy": likert.get("email_accuracy", ""),
        "email_comment": row["answers"].get("email_comment", ""),
        "comment": row["comment"] or "",
        **{item: likert[item] for item in LIKERT},  # every statement, for the appendix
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
    lines += [
        "",
        "H2: trust agree = share answering 4 or 5. Confirmed if A is at least 20 percentage points above B.",
        "H3: confirmed if Useful and Ease are both at least 4.00 (All).",
    ]
    emails = [row for row in rows if row["wrote_email"] == "yes"]
    lines += ["", f"The email ({len(emails)} of {len(rows)} testers let Flatty write one):"]
    if emails:
        count = lambda key, value: sum(row[key] == value for row in emails)
        lines += [
            f"  Would use it:        yes {count('email_send', 'yes')}, maybe {count('email_send', 'maybe')}, no {count('email_send', 'no')}",
            f"  Would change:        nothing {count('email_changes', 'nothing')}, a little {count('email_changes', 'little')}, a lot {count('email_changes', 'lot')}",
            f"  Accuracy (1-5):      mean {mean(row['email_accuracy'] for row in emails):.2f}",
            f"  Wrong or made up:    yes {count('email_wrong', 'yes')}, no {count('email_wrong', 'no')}, not sure {count('email_wrong', 'not_sure')}",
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
