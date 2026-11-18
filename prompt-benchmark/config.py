"""
config.py - every setting for the experiment lives here.

Change values in this file instead of editing the code in other files.
"""
import os

# ---------------------------------------------------------------------------
# Models (Groq). The "small" model is fast/cheap, the "large" one is stronger.
# If Groq retires a model, replace the name here (see console.groq.com/docs/models).
# ---------------------------------------------------------------------------
MODELS = [
    "openai/gpt-oss-20b",    # MODEL_A: small / fast   (20B parameters)
    "openai/gpt-oss-120b",   # MODEL_B: large / stronger (120B parameters)
]

# gpt-oss models are "reasoning models": they think privately before answering.
# We set this to "low" so the built-in thinking stays small and the effect of
# OUR prompt techniques is still visible. Options: "low", "medium", "high".
# Set to None for models that don't support it.
REASONING_EFFORT = "low"

# Name of the environment variable (or Colab secret) that holds the API key.
API_KEY_ENV_VAR = "GROQ_API_KEY"

# ---------------------------------------------------------------------------
# Dataset settings
# ---------------------------------------------------------------------------
N_QUESTIONS = 150        # how many test questions to sample for the full run
QUICK_TEST_N = 10        # how many questions to use in --quick mode
SEED = 42                # fixed seed -> same questions every time
N_FEW_SHOT = 5           # number of solved examples in few-shot prompts

# ---------------------------------------------------------------------------
# Generation settings
# ---------------------------------------------------------------------------
TEMPERATURE = 0.0        # 0 = (almost) deterministic; used for all main runs
MAX_TOKENS = 1024        # fixed cap on response length (includes hidden reasoning tokens)

# Prompt techniques to run (names must match functions in prompts.py).
TECHNIQUES = ["zero_shot", "few_shot", "cot", "few_shot_cot"]

# Optional: self-consistency = run CoT several times at a higher temperature
# and take the majority-vote answer. It costs SC_SAMPLES x more API calls.
USE_SELF_CONSISTENCY = False
SC_SAMPLES = 5
SC_TEMPERATURE = 0.7
if USE_SELF_CONSISTENCY:
    TECHNIQUES.append("self_consistency")

# ---------------------------------------------------------------------------
# API politeness / reliability
# ---------------------------------------------------------------------------
MAX_WORKERS = 4             # API calls run in parallel by run_experiment.py (1 = one at a time)
SLEEP_BETWEEN_CALLS = 0.5   # seconds to wait after every call (avoids rate limits)
MAX_RETRIES = 6             # how many times to retry a failed call
BACKOFF_BASE = 2.0          # wait 2, 4, 8, 16... seconds between retries

# ---------------------------------------------------------------------------
# Answer checking
# ---------------------------------------------------------------------------
TOLERANCE = 1e-4   # predicted and correct answers match if |a - b| < TOLERANCE

# ---------------------------------------------------------------------------
# Cost estimates: US$ per 1 million tokens as (input, output) for each model.
# Output includes hidden reasoning tokens, which are billed as output.
# These are only used for the "estimated cost" columns. Prices change: check
# https://groq.com/pricing and update. Remove a model to hide its cost.
# ---------------------------------------------------------------------------
PRICES_PER_MILLION = {
    "openai/gpt-oss-20b": (0.075, 0.30),
    "openai/gpt-oss-120b": (0.15, 0.60),
}

# ---------------------------------------------------------------------------
# Error analysis
# ---------------------------------------------------------------------------
# Choices offered for the hand-written `manual_tag` column (app "Errors" page).
ERROR_TAGS = [
    "calculation mistake",
    "misunderstood question",
    "wrong reasoning step",
    "format/parse failure",
    "no answer",
    "dataset label wrong",
    "ambiguous question",
    "other",
]

# Known problems in specific GSM8K test questions (shown in the app).
DATASET_NOTES = {
    1309: "Answer key looks wrong: the parts add up to 2180, but the label says 2280.",
    255: "Ambiguous: the question says 'ten stalls' and later 'twenty stalls'.",
}

# ---------------------------------------------------------------------------
# Paths (all relative to this file, so it works locally and in Colab)
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
RESULTS_CSV = os.path.join(RESULTS_DIR, "raw_results.csv")
QUICK_RESULTS_CSV = os.path.join(RESULTS_DIR, "quick_test_results.csv")
ERROR_ANALYSIS_CSV = os.path.join(RESULTS_DIR, "error_analysis.csv")
FEW_SHOT_CACHE = os.path.join(RESULTS_DIR, "few_shot_examples.json")   # lets the app work offline
SAVE_EVERY = 10    # write the CSV to disk after every N new rows

os.makedirs(RESULTS_DIR, exist_ok=True)
