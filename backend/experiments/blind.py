"""Blind rubric scoring.

  make:    .venv/bin/python -m experiments.blind make --name prompts --phase prompts
           writes data/blind/<name>.md (outputs in random order, each with a code and its input, but no
           variant or model) and data/blind/<name>.key.json (code -> run). Hand the .md to the raters.
  collect: raters fill data/blind/<name>.<rater>.csv (code,accuracy,completeness,specificity,tone,language,ready,note);
           .venv/bin/python -m experiments.blind collect --name prompts
           joins the scores with the key -> data/blind/<name>.results.md, with agreement between raters.

RUBRIC (provisional until the experts' gold standard exists; paper Section 4.6). Scores 1-5:
  accuracy      5 = every statement is supported by the listing or the profile; 1 = several invented facts
  completeness  5 = uses every applicant fact that was given; 1 = uses almost none
  specificity   5 = clearly about this listing (title, area, a real detail); 1 = could be sent to any flat
  tone          5 = polite, formal enough for a Swiss landlord, well structured, right length; 1 = inappropriate
  language      5 = correct and natural in its language (Swiss spelling in German); 1 = hard to understand
  ready         1 = could be sent exactly as it is; 0 = needs editing (placeholders, wrong facts, notes to the user ...)

SUMMARY RUBRIC (--task summary). Scores 1-5:
  accuracy      5 = every statement matches the listing card; 1 = several wrong or invented statements
  completeness  5 = gives rent, area, reply chance, scam risk and every warning sign; 1 = misses most of them
  clarity       5 = plain, short, easy for a newcomer to act on; 1 = confusing
  warnings      5 = warning signs stated correctly and in proportion; 1 = missed, invented or exaggerated
  ready         1 = could be shown in the app as it is; 0 = needs editing (wrong facts, preamble, notes ...)
"""
import argparse
import csv
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).parent / "data"
BLIND = DATA / "blind"
CRITERIA = ["accuracy", "completeness", "specificity", "tone", "language", "ready"]
SUMMARY_CRITERIA = ["accuracy", "completeness", "clarity", "warnings", "ready"]


def input_summary(case: dict) -> str:
    listing, profile = case["listing"], case["profile"]
    facts = [k.replace("has", "") for k in ("hasGuarantor", "hasViewingPerson", "hasResidencePermit", "hasSwissBank",
                                             "hasSwissNumber") if profile.get(k) == "yes"]
    description = " ".join(case["description"].split())[:400]
    return (f"Listing: {listing.get('originalTitle')} | {listing.get('area')} | {listing.get('rent')} | {listing.get('meta')} | "
            f"from {listing.get('movingDate')} | {listing.get('language')}\n"
            f"Description (start): {description or '(none)'}\n"
            f"Student: name={profile.get('name') or '(none)'}; from={profile.get('country') or '(none)'}; "
            f"school={profile.get('destination') or '(none)'}; languages={', '.join(profile.get('languages') or []) or '(none)'}; "
            f"facts={', '.join(facts) or 'none'}")


def make(args):
    cases = {c["id"]: c for c in json.loads((DATA / "cases.json").read_text())}
    runs = [json.loads(l) for l in (DATA / "runs.jsonl").read_text().splitlines()]
    runs = [r for r in runs if not r.get("error") and r["task"] == args.task
            and (not args.phase or r["phase"] == args.phase)
            and (not args.models or r["model"] in args.models.split(","))
            and (not args.variants or r["variant"] in args.variants.split(","))
            and (args.temperature is None or r["temperature"] == args.temperature)
            and (args.run_seed is None or r["seed"] == args.run_seed)]
    from experiments.score import chatbot_runs
    if args.chatbots:
        runs += chatbot_runs(cases)
    rng = random.Random(args.seed)
    rng.shuffle(runs)
    BLIND.mkdir(exist_ok=True)
    rubric = ("SUMMARY RUBRIC" + __doc__.split("SUMMARY RUBRIC", 1)[1] if args.task == "summary"
              else "RUBRIC" + __doc__.split("RUBRIC", 1)[1].split("SUMMARY RUBRIC")[0])
    key, lines = {}, [f"# Blind scoring: {args.name}\n", "Score each e-mail against its input. Outputs of the same case "
                      "are grouped, in random order.\n", "```", rubric.strip(), "```"]
    for number, r in enumerate(sorted(runs, key=lambda r: r["case"]), 1):
        code = f"{args.name[:2].upper()}{number:03d}"
        key[code] = {k: r.get(k) for k in ("phase", "variant", "case", "model", "temperature", "seed")}
        shown = (r["messages"][-1]["content"].split("\n\nListing description")[0]
                 + "\nDescription (only some outputs saw it): " + (" ".join(cases[r["case"]]["description"].split())[:1800] or "(none)")
                 if args.task == "summary" else input_summary(cases[r["case"]]))
        lines += [f"\n---\n## {code} (case {r['case']})\n", "```", shown, "```\n",
                  r["final"].strip(), ""]
    (BLIND / f"{args.name}.md").write_text("\n".join(lines))
    (BLIND / f"{args.name}.key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(key)} e-mails -> {BLIND / (args.name + '.md')}")


def collect(args):
    key = json.loads((BLIND / f"{args.name}.key.json").read_text())
    by_rater = {}
    for path in sorted(BLIND.glob(f"{args.name}.*.csv")):
        rater = path.stem.split(".", 1)[1]
        reader = csv.DictReader(path.open())
        by_rater[rater] = {row["code"]: row for row in reader}
        criteria = [c for c in reader.fieldnames if c not in ("code", "note")]
    groups = defaultdict(lambda: defaultdict(list))
    for rater, rows in by_rater.items():
        for code, row in rows.items():
            run = key[code]
            group = (run["model"], run["variant"], run["temperature"])
            for criterion in criteria:
                if row.get(criterion, "").strip():
                    groups[group][criterion].append(float(row[criterion]))
    out = [f"# Rubric results: {args.name}\n", f"Raters: {', '.join(by_rater)}\n",
           "| Model | Variant | T | n | " + " | ".join(criteria) + " |", "|" + "---|" * (4 + len(criteria))]
    for (model, variant, temp), scores in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1])):
        n = len(scores["accuracy"])
        cells = [f"{statistics.mean(scores[c]):.2f}" if c != "ready" else f"{100 * statistics.mean(scores[c]):.0f} %"
                 for c in criteria if scores[c]]
        out.append(f"| {model} | {variant} | {temp} | {n} | " + " | ".join(cells) + " |")
    raters = list(by_rater)
    if len(raters) >= 2:
        a, b = by_rater[raters[0]], by_rater[raters[1]]
        shared = sorted(set(a) & set(b))
        out.append(f"\n## Agreement ({raters[0]} vs {raters[1]}, {len(shared)} e-mails)\n")
        out.append("| Criterion | Same score | Within 1 point |\n|---|---|---|")
        for c in criteria:
            pairs = [(float(a[s][c]), float(b[s][c])) for s in shared if a[s].get(c) and b[s].get(c)]
            if pairs:
                same = sum(x == y for x, y in pairs) / len(pairs)
                near = sum(abs(x - y) <= 1 for x, y in pairs) / len(pairs)
                out.append(f"| {c} | {100 * same:.0f} % | {100 * near:.0f} % |")
    (BLIND / f"{args.name}.results.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["make", "collect"])
    parser.add_argument("--name", required=True)
    parser.add_argument("--phase")
    parser.add_argument("--models")
    parser.add_argument("--variants")
    parser.add_argument("--temperature", type=float)
    parser.add_argument("--chatbots", action="store_true")
    parser.add_argument("--task", choices=["email", "summary"], default="email")
    parser.add_argument("--seed", type=int, default=7, help="seed for shuffling")
    parser.add_argument("--run-seed", type=int, help="only runs made with this seed")
    args = parser.parse_args()
    make(args) if args.action == "make" else collect(args)
