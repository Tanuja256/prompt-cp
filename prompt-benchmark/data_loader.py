"""
data_loader.py - load GSM8K, sample test questions, build the few-shot pool.

GSM8K answer format example:
    "Natalia sold 48/2 = <<48/2=24>>24 clips in May.
     Natalia sold 48+24 = <<48+24=72>>72 clips altogether.
     #### 72"
The number after "####" is the ground truth.
"""
import json
import os
import random
import re

from datasets import load_dataset

import config


def extract_ground_truth(answer_text):
    """Return the number after '####' as a clean string, e.g. '1,200 ' -> '1200'."""
    final = answer_text.split("####")[-1]
    return final.replace(",", "").replace("$", "").strip()


def clean_solution(answer_text):
    """
    Turn a raw GSM8K solution into readable step-by-step reasoning that
    ends in our standard format ("Final answer: <number>").
    """
    reasoning = answer_text.split("####")[0]
    # Remove calculator annotations like <<48/2=24>>
    reasoning = re.sub(r"<<[^>]*>>", "", reasoning).strip()
    return f"{reasoning}\nFinal answer: {extract_ground_truth(answer_text)}"


def load_test_questions(n=config.N_QUESTIONS, seed=config.SEED):
    """
    Randomly sample n questions from the GSM8K test split.
    The fixed seed means every run (and every model/technique) gets
    exactly the same questions.
    Returns a list of dicts: {question_id, question, correct_answer}.
    """
    test = load_dataset("openai/gsm8k", "main", split="test")
    rng = random.Random(seed)
    indices = sorted(rng.sample(range(len(test)), n))
    return [
        {
            "question_id": int(i),   # index in the test split = stable id
            "question": test[i]["question"],
            "correct_answer": extract_ground_truth(test[i]["answer"]),
        }
        for i in indices
    ]


def load_few_shot_pool(k=config.N_FEW_SHOT, seed=config.SEED):
    """
    Pick k solved examples from the TRAIN split (never the test split, so no
    test question can leak into a prompt).
    Each example has the question, the final answer, and cleaned reasoning.
    """
    train = load_dataset("openai/gsm8k", "main", split="train")
    rng = random.Random(seed)
    indices = rng.sample(range(len(train)), k)
    return [
        {
            "question": train[i]["question"],
            "answer": extract_ground_truth(train[i]["answer"]),
            "reasoning": clean_solution(train[i]["answer"]),
        }
        for i in indices
    ]


def load_few_shot_pool_cached(path=config.FEW_SHOT_CACHE):
    """
    Same as load_few_shot_pool(), but saved to a small JSON file after the first
    load, so the app can rebuild prompts without downloading GSM8K again.
    """
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cached = json.load(f)
        if cached.get("seed") == config.SEED and len(cached.get("examples", [])) == config.N_FEW_SHOT:
            return cached["examples"]
    examples = load_few_shot_pool()
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"seed": config.SEED, "examples": examples}, f, indent=2, ensure_ascii=False)
    return examples


if __name__ == "__main__":
    # Quick sanity check: python data_loader.py
    qs = load_test_questions(3)
    for q in qs:
        print(q["question_id"], "|", q["correct_answer"], "|", q["question"][:80], "...")
    print("\nFirst few-shot example:\n")
    print(load_few_shot_pool()[0]["reasoning"])
