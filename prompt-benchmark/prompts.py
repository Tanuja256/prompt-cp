"""
prompts.py - all prompt templates.

Each technique is a function: build_<technique>(question, examples) -> prompt string.
`examples` is the few-shot pool from data_loader.load_few_shot_pool()
(techniques that don't use examples simply ignore it).

Every prompt forces the SAME ending format, "Final answer: <number>",
so one parser works for every technique.
"""

# The format rule shared by every prompt.
FORMAT_RULE = 'End your response with a line of the form "Final answer: <number>" (just the number, no units).'


def build_zero_shot(question, examples=None):
    """Ask directly, with no examples and no reasoning."""
    return (
        "Solve the following math word problem.\n"
        'Reply ONLY with a single line of the form "Final answer: <number>". '
        "Do not show any working.\n\n"
        f"Question: {question}"
    )


def build_few_shot(question, examples):
    """Show solved examples (question + final answer only, NO reasoning)."""
    shots = "\n\n".join(
        f"Question: {ex['question']}\nFinal answer: {ex['answer']}" for ex in examples
    )
    return (
        "Solve the math word problem. Here are some solved examples.\n\n"
        f"{shots}\n\n"
        'Now solve this one. Reply ONLY with "Final answer: <number>".\n\n'
        f"Question: {question}"
    )


def build_cot(question, examples=None):
    """Chain-of-thought: ask the model to reason step by step first."""
    return (
        "Solve the following math word problem. "
        "Let's think step by step, showing your reasoning.\n"
        f"{FORMAT_RULE}\n\n"
        f"Question: {question}"
    )


def build_few_shot_cot(question, examples):
    """Solved examples WITH step-by-step reasoning, then the new question."""
    shots = "\n\n".join(
        f"Question: {ex['question']}\nAnswer: {ex['reasoning']}" for ex in examples
    )
    return (
        "Solve the math word problem step by step, like the examples.\n\n"
        f"{shots}\n\n"
        f"{FORMAT_RULE}\n\n"
        f"Question: {question}\nAnswer:"
    )


# Self-consistency uses the CoT prompt; the "voting" happens in run_experiment.py.
build_self_consistency = build_cot


# Lookup table: technique name -> builder function.
TECHNIQUES = {
    "zero_shot": build_zero_shot,
    "few_shot": build_few_shot,
    "cot": build_cot,
    "few_shot_cot": build_few_shot_cot,
    "self_consistency": build_self_consistency,
}


def build_prompt(technique, question, examples):
    """Single entry point used by the runner and the Streamlit app."""
    return TECHNIQUES[technique](question, examples)
