"""
run_experiment.py - run every (model, technique, question) and save results.

Usage:
    python run_experiment.py                  # full run (config.N_QUESTIONS questions)
    python run_experiment.py --quick          # 10-question smoke test
    python run_experiment.py --workers 1      # one call at a time (default: config.MAX_WORKERS)
    python run_experiment.py --models openai/gpt-oss-20b --techniques cot
    python run_experiment.py --rerun-stale    # redo rows made with different settings

Resumable: rows already in the results CSV are skipped, so after a crash
just run the same command again.

Settings fingerprint: every row stores a short hash of the exact prompt and
generation settings (temperature, max tokens, reasoning effort). If you change
a prompt or a setting, old rows no longer match; the runner warns you, and
--rerun-stale replaces them. Rows saved before fingerprints existed have an
empty hash and are always treated as done.
"""
import argparse
import hashlib
import json
import os
import shutil
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone

import groq
import pandas as pd
from tqdm import tqdm

import config
from data_loader import load_few_shot_pool, load_test_questions
from llm_client import call_llm, friendly_error
from parser import extract_answer, is_correct
from prompts import build_prompt

COLUMNS = [
    "model", "technique", "question_id", "question", "correct_answer",
    "raw_response", "predicted_answer", "is_correct", "parse_failed",
    "input_tokens", "output_tokens", "reasoning_tokens", "latency",
    # added later; older CSVs are upgraded automatically (empty values)
    "finish_reason", "reasoning_text", "settings_hash", "timestamp",
]

# Errors that will never succeed on retry: stop the whole run.
FATAL_ERRORS = (groq.AuthenticationError, groq.NotFoundError, groq.PermissionDeniedError)

_USE_CONFIG = object()


# ---------------------------------------------------------------------------
# Settings fingerprint
# ---------------------------------------------------------------------------
def settings_hash(prompt, technique, reasoning_effort=_USE_CONFIG):
    """Short hash of everything that changes the model's answer for one row."""
    if reasoning_effort is _USE_CONFIG:
        reasoning_effort = config.REASONING_EFFORT
    settings = {
        "prompt": prompt,
        "temperature": config.TEMPERATURE,
        "max_tokens": config.MAX_TOKENS,
        "reasoning_effort": reasoning_effort,
    }
    if technique == "self_consistency":
        settings.update(sc_samples=config.SC_SAMPLES, sc_temperature=config.SC_TEMPERATURE)
    return hashlib.sha1(json.dumps(settings, sort_keys=True).encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# CSV helpers
# ---------------------------------------------------------------------------
def ensure_schema(csv_path):
    """
    If the CSV was written by an older version (fewer columns), rewrite it with
    the current columns so new rows can be appended safely. A backup copy is
    kept next to it as <name>.bak.
    """
    if not os.path.exists(csv_path):
        return
    header = pd.read_csv(csv_path, nrows=0).columns.tolist()
    if header == COLUMNS:
        return
    missing = [c for c in COLUMNS if c not in header]
    shutil.copyfile(csv_path, csv_path + ".bak")
    pd.read_csv(csv_path).reindex(columns=COLUMNS).to_csv(csv_path, index=False)
    print(f"Upgraded {os.path.basename(csv_path)} (added columns: {', '.join(missing)}); "
          f"backup saved as {os.path.basename(csv_path)}.bak")


def load_done(csv_path):
    """Return {(model, technique, question_id): settings_hash or None} for rows in the CSV."""
    if not os.path.exists(csv_path):
        return {}
    df = pd.read_csv(csv_path, usecols=lambda c: c in {"model", "technique", "question_id", "settings_hash"})
    hashes = df["settings_hash"] if "settings_hash" in df else pd.Series([None] * len(df))
    return {
        (m, t, int(q)): (h if isinstance(h, str) and h else None)
        for m, t, q, h in zip(df["model"], df["technique"], df["question_id"], hashes)
    }


def drop_rows(csv_path, keys):
    """Remove rows whose (model, technique, question_id) is in `keys`."""
    keys = set(keys)
    df = pd.read_csv(csv_path)
    mask = [(m, t, int(q)) not in keys for m, t, q in zip(df["model"], df["technique"], df["question_id"])]
    df[mask].to_csv(csv_path, index=False)


def append_rows(rows, csv_path):
    """Append rows to the CSV (writes the header only if the file is new)."""
    if not rows:
        return
    write_header = not os.path.exists(csv_path)
    pd.DataFrame(rows, columns=COLUMNS).to_csv(csv_path, mode="a", header=write_header, index=False)


# ---------------------------------------------------------------------------
# One call
# ---------------------------------------------------------------------------
def run_one(model, technique, q, examples, reasoning_effort=_USE_CONFIG):
    """
    Build prompt -> call LLM -> parse -> return one result row (dict).
    `q` needs "question_id", "question" and "correct_answer" (may be None for
    a question without an answer key). Also used by the Streamlit app.
    The returned dict has an extra "prompt" key that is not saved to the CSV.
    """
    if reasoning_effort is _USE_CONFIG:
        reasoning_effort = config.REASONING_EFFORT
    prompt = build_prompt(technique, q["question"], examples)

    if technique == "self_consistency":
        # Sample several CoT answers at a higher temperature, then majority-vote.
        calls = [call_llm(model, prompt, temperature=config.SC_TEMPERATURE, reasoning_effort=reasoning_effort)
                 for _ in range(config.SC_SAMPLES)]
        answers = [extract_answer(c["text"])[0] for c in calls]
        valid = [a for a in answers if a is not None]
        predicted = Counter(valid).most_common(1)[0][0] if valid else None
        parse_failed = predicted is None
        sep = "\n\n=====\n\n"
        raw = sep.join(c["text"] for c in calls)
        reasoning_text = sep.join(c["reasoning_text"] for c in calls)
        finish_reason = ",".join(sorted({str(c["finish_reason"]) for c in calls}))
        in_tok = sum(c["input_tokens"] or 0 for c in calls)
        out_tok = sum(c["output_tokens"] or 0 for c in calls)
        reason_tok = sum(c["reasoning_tokens"] or 0 for c in calls)
        latency = round(sum(c["latency"] for c in calls), 3)
    else:
        result = call_llm(model, prompt, reasoning_effort=reasoning_effort)
        predicted, parse_failed = extract_answer(result["text"])
        raw, reasoning_text, finish_reason = result["text"], result["reasoning_text"], result["finish_reason"]
        in_tok, out_tok, reason_tok, latency = (
            result["input_tokens"], result["output_tokens"], result["reasoning_tokens"], result["latency"])

    return {
        "model": model,
        "technique": technique,
        "question_id": q["question_id"],
        "question": q["question"],
        "correct_answer": q["correct_answer"],
        "raw_response": raw,
        "predicted_answer": predicted,
        "is_correct": is_correct(predicted, q["correct_answer"]),
        "parse_failed": parse_failed,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "reasoning_tokens": reason_tok,
        "latency": latency,
        "finish_reason": finish_reason,
        "reasoning_text": reasoning_text,
        "settings_hash": settings_hash(prompt, technique, reasoning_effort),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt": prompt,
    }


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def plan_jobs(models, techniques, questions, examples, done):
    """Split all combinations into (jobs to run, stale keys made with other settings)."""
    jobs, stale = [], []
    for m in models:
        for t in techniques:
            for q in questions:
                key = (m, t, q["question_id"])
                if key in done:
                    old = done[key]
                    if old is None or old == settings_hash(build_prompt(t, q["question"], examples), t):
                        continue   # already done with the same settings (or a legacy row)
                    stale.append(key)
                jobs.append((m, t, q))
    return jobs, stale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="run only 10 questions")
    ap.add_argument("--n", type=int, default=None, help="override number of questions")
    ap.add_argument("--models", nargs="+", default=config.MODELS)
    ap.add_argument("--techniques", nargs="+", default=config.TECHNIQUES)
    ap.add_argument("--workers", type=int, default=config.MAX_WORKERS, help="parallel API calls")
    ap.add_argument("--rerun-stale", action="store_true",
                    help="replace rows that were made with different prompts/settings")
    args = ap.parse_args()

    n = config.QUICK_TEST_N if args.quick else (args.n or config.N_QUESTIONS)
    csv_path = config.QUICK_RESULTS_CSV if args.quick else config.RESULTS_CSV

    # Same questions and same examples for every model and technique.
    questions = load_test_questions(n)
    examples = load_few_shot_pool()

    ensure_schema(csv_path)
    done = load_done(csv_path)
    jobs, stale = plan_jobs(args.models, args.techniques, questions, examples, done)
    if stale and args.rerun_stale:
        drop_rows(csv_path, stale)
        print(f"Removed {len(stale)} stale rows; they will be run again.")
    elif stale:
        stale_set = set(stale)
        jobs = [j for j in jobs if (j[0], j[1], j[2]["question_id"]) not in stale_set]
        print(f"WARNING: {len(stale)} saved rows were made with different prompts/settings "
              f"than config.py now has. They are kept. Use --rerun-stale to replace them.")

    print(f"{len(questions)} questions x {len(args.models)} models x {len(args.techniques)} techniques; "
          f"{len(done) - len(stale)} already done, "
          f"{len(jobs)} to run with {args.workers} worker(s) -> {csv_path}")

    buffer, skipped = [], 0
    pool = ThreadPoolExecutor(max_workers=max(1, args.workers))
    futures = {pool.submit(run_one, m, t, q, examples): (m, t, q["question_id"]) for m, t, q in jobs}
    pending = set(futures)
    try:
        with tqdm(total=len(futures), desc="Running") as bar:
            while pending:
                # Short timeout so Ctrl+C is noticed quickly (also on Windows).
                finished, pending = wait(pending, timeout=1.0, return_when=FIRST_COMPLETED)
                for fut in finished:
                    m, t, qid = futures[fut]
                    try:
                        buffer.append(fut.result())
                    except FATAL_ERRORS as e:
                        tqdm.write(f"Stopping: {friendly_error(e)}")
                        raise
                    except Exception as e:
                        # Not saved, so the next run will retry it.
                        skipped += 1
                        tqdm.write(f"Skipping {m}/{t}/q{qid}: {friendly_error(e)}")
                    bar.update(1)
                    if len(buffer) >= config.SAVE_EVERY:
                        append_rows(buffer, csv_path)
                        buffer = []
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        append_rows(buffer, csv_path)   # always save whatever we have, even on Ctrl+C

    if skipped:
        print(f"\n{skipped} call(s) failed and were skipped. Run the same command again to retry them.")
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        print("\nAccuracy so far:")
        print(df.pivot_table(index="technique", columns="model", values="is_correct", aggfunc="mean").round(3))


if __name__ == "__main__":
    main()
