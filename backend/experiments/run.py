"""Runs the prompt tests and logs every run to data/runs.jsonl (one JSON object per line).

Variants of the application e-mail (task "email"):
  P0   simple request, as a student would ask a general chatbot: "Write an application e-mail for
       this flat." plus the listing as pasted from the website. No profile, no system prompt, no
       post-processing. The baseline for H1.
  P1   Flatty's current prompt (zero-shot), taken from app/llm.py itself.
  P2   P1 + three example e-mails (few-shot; see examples.py, provisional).
  P3a  P1 with the model's own reasoning mode switched on (step by step, implicit).
  P3b  P1 + "first list the facts you will use, then write the e-mail" (step by step, explicit).
  P4   P1 + the landlord's description, with permission to mention one detail from it.
  P5   P2 + P4: the example e-mails and the description (added after the first rubric round).
Variants of the summary (task "summary"):
  S1   Flatty's current summary prompt.
  S2   S1 + the landlord's description.

All Flatty variants (P1-P4, S1-S2) go through the app's own post-processing (llm.generate):
the closing and name are set by the app, "ß" becomes "ss" in German.

Run from backend/:  .venv/bin/python -m experiments.run --phase prompts
Runs that are already in the log are skipped, so an interrupted phase can simply be started again.
"""
import argparse
import hashlib
import json
import platform
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from app import llm
from experiments.examples import EXAMPLES

DATA = Path(__file__).parent / "data"
CASES = DATA / "cases.json"
LOG = DATA / "runs.jsonl"
OLLAMA = llm.OLLAMA_URL

PRODUCTION = {"model": "qwen3:8b", "temperature": 0.2, "num_predict": 500}
# qwen3:4b (the current "thinking-2507" build) ignores think=false and writes its reasoning into the answer,
# so the instruct build is used. Its runs are kept apart in data/runs_excluded_qwen3-4b-thinking.jsonl.
MODELS = ["qwen3:8b", "qwen3:4b-instruct", "qwen3:14b", "gemma4:12b", "llama3.1:8b"]
NO_REASONING = {"qwen3:4b-instruct", "llama3.1:8b"}  # P3a doesn't apply: no reasoning mode
EMAIL_VARIANTS = ["P0", "P1", "P2", "P3a", "P3b", "P4", "P5"]
DESCRIPTION_LIMIT = 3000  # characters of the landlord's description given to P0, P4 and S2

P3B_INSTRUCTION = (
    " Before writing, plan: write the line PLAN: and under it list, one per line, the listing title and area "
    "and every applicant fact you will use. Then write the line EMAIL: and under it the e-mail. "
    "Only the text after EMAIL: is sent to the landlord."
)
P4_INTEREST_OLD = "(name its title and area)"
P4_INTEREST_NEW = ("(name its title and area; you may add one short detail from the listing description that you like, "
                   "but only a detail that is written there)")


def environment() -> dict:
    def run(*cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            return ""
    root = Path(__file__).resolve().parents[2]
    return {
        "git_commit": run("git", "-C", str(root), "rev-parse", "--short", "HEAD"),
        "git_dirty": bool(run("git", "-C", str(root), "status", "--porcelain", "backend/app")),
        "ollama": httpx.get(f"{OLLAMA}/api/version", timeout=5).json().get("version"),
        "machine": f"{run('sysctl', '-n', 'machdep.cpu.brand_string')}, "
                   f"{int(run('sysctl', '-n', 'hw.memsize') or 0) // 2**30} GB RAM, macOS {platform.mac_ver()[0]}",
    }


def digests() -> dict:
    tags = httpx.get(f"{OLLAMA}/api/tags", timeout=5).json()["models"]
    return {model["name"]: model["digest"][:12] for model in tags}


# --- Talking to Ollama -------------------------------------------------------------------

def chat(model: str, messages: list[dict], temperature: float, seed: int, num_predict: int, think: bool) -> dict:
    body = {"model": model, "stream": False, "messages": messages, "think": think,
            "options": {"temperature": temperature, "seed": seed, "num_predict": num_predict}}
    started = time.time()
    response = httpx.post(f"{OLLAMA}/api/chat", json=body, timeout=600)
    if response.status_code == 400 and "think" in response.text and not think:
        body.pop("think")  # models without a reasoning mode refuse the field
        response = httpx.post(f"{OLLAMA}/api/chat", json=body, timeout=600)
    response.raise_for_status()
    data = response.json()
    message = data["message"]
    content = message.get("content") or ""
    thinking = message.get("thinking") or ""
    inline = re.findall(r"<think>(.*?)</think>", content, flags=re.DOTALL)
    return {
        "raw": content,
        "thinking": thinking or "\n".join(inline),
        "latency_s": round(time.time() - started, 2),
        "prompt_tokens": data.get("prompt_eval_count"),
        "output_tokens": data.get("eval_count"),
        "done_reason": data.get("done_reason"),
    }


def clean(text: str) -> str:
    """The same clean-up as app/llm.py _chat."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"^\s*\[[^\]]{1,40}\]\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# --- Prompts -----------------------------------------------------------------------------

def production_prompt(case: dict, kind: str) -> tuple[str, str]:
    """The system prompt and user message that app/llm.py builds for this case."""
    captured = {}

    def capture(system, user):
        captured.update(system=system, user=user)
        return ""
    real_chat, real_available = llm._chat, llm.available
    llm._chat, llm.available = capture, (lambda: True)
    try:
        llm.generate(kind, case["listing"], case["profile"])
    finally:
        llm._chat, llm.available = real_chat, real_available
    return captured["system"], captured["user"]


def pasted_listing(case: dict) -> str:
    """The listing as a student would copy it from the website."""
    listing = case["listing"]
    facts = " · ".join(str(part) for part in (
        f"{listing['rent']} per month" if listing.get("rent") else None, listing.get("meta") or None,
        ", ".join(part for part in (listing.get("area"), listing.get("city")) if part) or None) if part)
    lines = [listing.get("originalTitle") or listing.get("title") or "", facts]
    if listing.get("movingDate"):
        lines.append(f"Available from: {listing['movingDate']}")
    description = case["description"][:DESCRIPTION_LIMIT].strip()
    return "\n".join(line for line in lines if line) + (f"\n\n{description}" if description else "")


def baseline_message(case: dict) -> str:
    return f"Write an application e-mail for this flat.\n\n{pasted_listing(case)}"


def description_block(case: dict) -> str:
    description = case["description"][:DESCRIPTION_LIMIT].strip() or "(no description)"
    return f"\n\nListing description (written by the landlord):\n{description}"


def messages_for(variant: str, case: dict) -> tuple[list[dict], bool]:
    """(messages, think) for one variant. P0 is a single user message."""
    if variant == "P0":
        return [{"role": "user", "content": baseline_message(case)}], False
    kind = "summary" if variant.startswith("S") else "email"
    system, user = production_prompt(case, kind)
    think = False
    examples = []
    if variant in ("P2", "P5"):
        for example_user, example_email in EXAMPLES:
            examples += [{"role": "user", "content": example_user}, {"role": "assistant", "content": example_email}]
    if variant == "P5":  # P2 + P4: the examples plus the landlord's description
        assert P4_INTEREST_OLD in system, "the production e-mail prompt changed; update P5"
        system = system.replace(P4_INTEREST_OLD, P4_INTEREST_NEW)
        user += description_block(case)
    elif variant == "P3a":
        think = True
    elif variant == "P3b":
        system += P3B_INSTRUCTION
    elif variant == "P4":
        assert P4_INTEREST_OLD in system, "the production e-mail prompt changed; update P4"
        system = system.replace(P4_INTEREST_OLD, P4_INTEREST_NEW)
        user += description_block(case)
    elif variant == "S2":
        user += description_block(case)
    return [{"role": "system", "content": system}, *examples, {"role": "user", "content": user}], think


def after_email_marker(text: str) -> tuple[str, bool]:
    match = re.search(r"^\s*\**EMAIL:?\**:?\s*$|EMAIL:", text, flags=re.MULTILINE)
    return (text[match.end():].strip(), True) if match else (text, False)


def run_one(variant: str, case: dict, model: str, temperature: float, seed: int) -> dict:
    messages, think = messages_for(variant, case)
    num_predict = 3000 if think else 900 if variant == "P3b" else 500
    result = chat(model, messages, temperature, seed, num_predict, think)
    record = {"messages": messages, "think": think, "num_predict": num_predict, **result}

    if variant == "P0":
        record["final"] = clean(result["raw"])
        return record
    text = result["raw"]
    if variant == "P3b":
        text, found = after_email_marker(text)
        record["email_marker_found"] = found
    # The app's own post-processing, by handing the model's answer to llm.generate.
    kind = "summary" if variant.startswith("S") else "email"
    real_chat, real_available = llm._chat, llm.available
    llm._chat, llm.available = (lambda system, user: clean(text)), (lambda: True)
    try:
        out = llm.generate(kind, case["listing"], case["profile"])
    finally:
        llm._chat, llm.available = real_chat, real_available
    record["final"] = out["text"]
    record["language"] = out.get("language")
    return record


# --- Phases --------------------------------------------------------------------------------

def plan(phase: str, cases: list[dict], best: str | None) -> list[tuple]:
    """(task, variant, case, model, temperature, seed) for a phase."""
    jobs = []
    if phase == "prompts":  # every variant on the production model and settings
        for variant in EMAIL_VARIANTS:
            jobs += [("email", variant, case, PRODUCTION["model"], 0.2, 42) for case in cases]
    elif phase == "models":  # every variant on the other models
        for model in MODELS[1:]:
            for variant in EMAIL_VARIANTS:
                if variant == "P3a" and model in NO_REASONING:
                    continue
                jobs += [("email", variant, case, model, 0.2, 42) for case in cases]
    elif phase == "temperature":  # P1 and the best variant, 4 temperatures, 3 seeds
        for variant in dict.fromkeys(["P1", best or "P1"]):
            for temperature in (0.0, 0.2, 0.7, 1.0):
                for seed in (1, 2, 3):
                    jobs += [("email", variant, case, PRODUCTION["model"], temperature, seed) for case in cases]
    elif phase == "summary":
        real = [case for case in cases if not case["bad_input"]]
        for model in MODELS:
            for variant in ("S1", "S2"):
                jobs += [("summary", variant, case, model, 0.2, 42) for case in real]
    return jobs


def key(task, variant, case_id, model, temperature, seed) -> str:
    return f"{task}|{variant}|{case_id}|{model}|{temperature}|{seed}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True, choices=["prompts", "models", "temperature", "summary"])
    parser.add_argument("--best", help="best e-mail variant, for the temperature phase")
    parser.add_argument("--limit", type=int, help="only the first N jobs (for a quick check)")
    args = parser.parse_args()

    cases = json.loads(CASES.read_text())
    done = set()
    if LOG.exists():
        for line in LOG.read_text().splitlines():
            r = json.loads(line)
            if not r.get("error"):
                done.add(key(r["task"], r["variant"], r["case"], r["model"], r["temperature"], r["seed"]))
    env, model_digests = environment(), digests()
    jobs = [job for job in plan(args.phase, cases, args.best)
            if key(job[0], job[1], job[2]["id"], job[3], job[4], job[5]) not in done][: args.limit]
    print(f"{args.phase}: {len(jobs)} runs to do", flush=True)

    with LOG.open("a") as log:
        for number, (task, variant, case, model, temperature, seed) in enumerate(jobs, 1):
            record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "phase": args.phase,
                      "task": task, "variant": variant, "case": case["id"], "model": model,
                      "model_digest": model_digests.get(model), "temperature": temperature, "seed": seed, **env}
            try:
                record.update(run_one(variant, case, model, temperature, seed))
            except Exception as error:  # logged and retried on the next start
                record["error"] = f"{type(error).__name__}: {error}"
            record["prompt_hash"] = hashlib.sha1(json.dumps(record.get("messages"), ensure_ascii=False).encode()).hexdigest()[:10]
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
            log.flush()
            status = record.get("error") or f"{record['latency_s']}s"
            print(f"[{number}/{len(jobs)}] {task} {variant} {case['id']} {model} t={temperature} s={seed}: {status}", flush=True)


if __name__ == "__main__":
    main()
