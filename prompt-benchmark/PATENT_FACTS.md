# 1. TITLE CANDIDATES

1. System and method for paired evaluation of large-language-model prompting techniques
2. System and method for resumable benchmarking of prompt variants using shared test inputs
3. System and method for measuring prompt accuracy, token use, latency, and answer-format compliance
4. System and method for validating prompt comparisons with paired statistical tests
5. System and method for tracking prompt-setting changes in a language-model evaluation pipeline

Basis for these candidates: the implemented experiment runner, prompt builders, parser, and analysis functions in [run_experiment.py](run_experiment.py), [prompts.py](prompts.py), [parser.py](parser.py), and [analyze.py](analyze.py). These are descriptive title suggestions, not conclusions about legal novelty.

# 2. TECHNICAL FIELD

- Technical areas: large-language-model evaluation, prompt engineering, natural-language processing, automated software testing, and statistical analysis of model outputs. Basis: [prompts.py](prompts.py) / `build_prompt`; [run_experiment.py](run_experiment.py) / `run_one`; [analyze.py](analyze.py) / `summary_table` and `significance_tests`.
- Practical use: compare prompt templates on a shared question set. Basis: [run_experiment.py](run_experiment.py) / `main` and `plan_jobs`.
- Practical use: measure answer accuracy together with token use and response time. Basis: [analyze.py](analyze.py) / `summary_table` and `avg_cost_usd`.
- Practical use: identify answer-format failures separately from wrong numeric answers. Basis: [parser.py](parser.py) / `extract_answer`; [analyze.py](analyze.py) / `add_lenient`.
- Practical use: repeat an evaluation after interruption without resubmitting completed rows. Basis: [run_experiment.py](run_experiment.py) / `load_done`, `plan_jobs`, and `main`.
- Practical use: browse saved benchmark answers and compare techniques interactively. Basis: [views/compare.py](views/compare.py) / page flow and [ui/components.py](ui/components.py) / `replay_rows`.

# 3. PROBLEM SOLVED (to support the "prior art limitations" section)

The following are engineering problems addressed by this implementation; they are not claims about all existing systems.

1. **Unequal questions can confound a prompt comparison.** The pipeline samples test questions once from the GSM8K test split with a fixed seed and applies the same list to all model-technique combinations; examples are independently selected from the train split. Source: [data_loader.py](data_loader.py) / `load_test_questions`, `load_few_shot_pool`; [run_experiment.py](run_experiment.py) / `main`.
2. **Different response formats can make answer extraction inconsistent.** Prompt builders request a common `Final answer: <number>` convention, and a shared parser supports common punctuation, Markdown, LaTeX boxes, numeric formats, and last-occurrence selection. Source: [prompts.py](prompts.py) / `FORMAT_RULE`, `build_zero_shot`, `build_few_shot`, `build_cot`, `build_few_shot_cot`; [parser.py](parser.py) / `extract_answer`.
3. **Sampling noise can obscure technique differences.** A seeded sample makes the chosen data repeatable; Wilson intervals summarize accuracy uncertainty; exact McNemar comparisons use paired question outcomes. Temperature is configured as 0 for the main run. Source: [config.py](config.py) / `SEED`, `TEMPERATURE`; [data_loader.py](data_loader.py) / `load_test_questions`; [analyze.py](analyze.py) / `wilson_interval`, `mcnemar_exact`, `significance_tests`.
4. **A crash or transient service failure can waste completed work.** The runner appends buffered rows every `SAVE_EVERY` rows and again in `finally`; on a later invocation it skips completed keys and retries calls that did not produce saved rows. The client retries selected transient API errors with exponential backoff. Source: [run_experiment.py](run_experiment.py) / `main`, `load_done`, `append_rows`; [llm_client.py](llm_client.py) / `call_llm`.
5. **Old answers can be mistaken for results produced by changed prompts/settings.** The runner hashes the prompt and generation settings and identifies mismatching rows as stale; `--rerun-stale` removes them for rerun. Legacy rows with no hash are deliberately treated as done, so this protection does not apply to them. Source: [run_experiment.py](run_experiment.py) / `settings_hash`, `plan_jobs`, `load_done`, `main`.
6. **A single accuracy score hides operational costs.** The analysis reports average input/output/reasoning tokens, latency, and estimated token cost per question; output tokens include hidden reasoning when provided by the API. Cost is estimated from configured prices, not measured billing. Source: [llm_client.py](llm_client.py) / `call_llm`; [analyze.py](analyze.py) / `summary_table`, `avg_cost_usd`; [config.py](config.py) / `PRICES_PER_MILLION`.
7. **An accuracy difference can be asserted without accounting for paired questions.** Every technique is scored against the same question IDs; the analysis reports exact paired McNemar results and 95% Wilson intervals. No multiplicity correction is applied. Source: [analyze.py](analyze.py) / `significance_tests`, `mcnemar_exact`, `wilson_interval`.
8. **Failures and wrong answers can be hard to inspect.** Provider errors are converted to readable messages, parse failures are recorded, and a heuristic tagger labels a sample of wrong answers while preserving manual labels across analysis runs. Source: [llm_client.py](llm_client.py) / `friendly_error`; [run_experiment.py](run_experiment.py) / `main`; [analyze.py](analyze.py) / `auto_tag`, `error_analysis`, `load_manual_tags`.

# 4. OBJECTIVES

- To compare four prompting techniques on a shared sample of GSM8K test questions. Source: [config.py](config.py) / `TECHNIQUES`; [run_experiment.py](run_experiment.py) / `main`.
- To keep few-shot examples separate from test questions by loading them from the train split. Source: [data_loader.py](data_loader.py) / `load_few_shot_pool`.
- To use a shared numeric answer format and extract final answers consistently. Source: [prompts.py](prompts.py) / prompt builders; [parser.py](parser.py) / `extract_answer`.
- To record per-call answer, token, latency, and parse information in a CSV. Source: [run_experiment.py](run_experiment.py) / `COLUMNS`, `run_one`, `append_rows`.
- To resume an interrupted evaluation and identify rows made under changed prompt/generation settings. Source: [run_experiment.py](run_experiment.py) / `load_done`, `settings_hash`, `plan_jobs`, `main`.
- To retry selected transient LLM API errors and expose non-retryable authentication/model errors. Source: [llm_client.py](llm_client.py) / `RETRYABLE`, `call_llm`; [run_experiment.py](run_experiment.py) / `FATAL_ERRORS`.
- To report accuracy with confidence intervals and paired significance tests. Source: [analyze.py](analyze.py) / `wilson_interval`, `significance_tests`.
- To report estimated token cost and latency, flag parse failures, and make outputs viewable in an app. Source: [analyze.py](analyze.py) / `summary_table`, `error_analysis`; [app.py](app.py) / `pages`.

# 5. COMPLETE SYSTEM DESCRIPTION

## 100 — Configuration

- **Files/functions:** [config.py](config.py); module-level constants.
- **Inputs:** source settings and optional command-line overrides consumed by [run_experiment.py](run_experiment.py) / `main`.
- **Outputs:** model list, data/generation settings, paths, retry and worker settings, cost rates, error labels, and dataset notes.
- **Operation:** defines settings in one module; computes paths relative to `config.py`; creates `results/` if absent.
- **Defaults:** models `openai/gpt-oss-20b`, `openai/gpt-oss-120b`; `N_QUESTIONS=150`; `QUICK_TEST_N=10`; `SEED=42`; `N_FEW_SHOT=5`; `TEMPERATURE=0.0`; `MAX_TOKENS=1024`; `REASONING_EFFORT="low"`; `MAX_WORKERS=4`; `SLEEP_BETWEEN_CALLS=0.5`; `MAX_RETRIES=6`; `BACKOFF_BASE=2.0`; `SAVE_EVERY=10`; `TOLERANCE=1e-4`; self-consistency disabled with 5 samples at temperature 0.7 if enabled.
- **Special techniques:** configurable static token prices; GSM8K note strings for q1309 and q255; optional self-consistency adds its technique name to `TECHNIQUES` when enabled.

## 101 — Dataset loading and sampling

- **Files/functions:** [data_loader.py](data_loader.py) / `extract_ground_truth`, `clean_solution`, `load_test_questions`, `load_few_shot_pool`, `load_few_shot_pool_cached`.
- **Inputs:** the Hugging Face dataset identifier `openai/gsm8k`, configuration count/seed, and GSM8K question/answer fields.
- **Outputs:** question dictionaries with stable test-split index IDs, question text, and answer text; five train-split examples with answer and cleaned reasoning; cached example JSON.
- **Operation:** loads the `main` config; samples test indices using `random.Random(seed)` and sorts them; extracts text following `####`, removing commas and dollar signs; samples train examples using a separate seeded RNG; removes GSM8K `<<...>>` annotations from example reasoning.
- **Special techniques:** test/train split separation; fixed-seed sampling; cache validated by seed and example count. The loader does not explicitly check that requested sample size is within dataset bounds.

## 102 — Prompt builder

- **Files/functions:** [prompts.py](prompts.py) / `build_zero_shot`, `build_few_shot`, `build_cot`, `build_few_shot_cot`, `build_self_consistency`, `build_prompt`.
- **Inputs:** question, examples, technique name.
- **Outputs:** one text prompt.
- **Operation:** zero-shot asks for only a final number; few-shot includes question/final-answer examples; CoT requests step-by-step reasoning; few-shot CoT includes worked examples and then the new question. Every prompt requests a common final-answer convention, although the exact instruction wording is not identical in every builder.
- **Optional technique:** `build_self_consistency` aliases the CoT builder. Voting is implemented in [run_experiment.py](run_experiment.py) / `run_one`, not in the prompt module.
- **Special techniques:** one builder lookup table; shared output-format intent; optional self-consistency uses repeated CoT calls and majority voting.

## 103 — LLM client

- **Files/functions:** [llm_client.py](llm_client.py) / `get_api_key`, `get_client`, `has_api_key`, `friendly_error`, `call_llm`.
- **Inputs:** model ID, prompt, temperature, max tokens, reasoning effort; API key from environment, `.env`, or Colab Secrets.
- **Outputs:** visible response, reasoning text if returned, input/output/reasoning token counts, finish reason, latency; raises errors for callers to handle.
- **Operation:** loads `.env` at the configured project path; lazily creates one Groq client; submits one user message; times the API request; sleeps after a successful request; returns usage fields.
- **Defaults/special techniques:** main-call defaults come from module settings; retries `RateLimitError`, connection/timeouts, and internal server errors, up to configured attempts, with exponential waits based on `BACKOFF_BASE` plus 0–1 seconds random jitter. It does not retry all API error types. Output token count includes hidden reasoning when reported.
- **Key handling:** code does not print the API key. The actual `.env` was not opened.

## 104 — Answer parsing and grading

- **Files/functions:** [parser.py](parser.py) / `normalize_number`, `extract_answer`, `extract_answer_lenient`, `is_correct`.
- **Inputs:** model response text, answer-key value, numeric tolerance.
- **Outputs:** parsed float or `None`, parse-failure flag, correctness boolean.
- **Operation:** regex finds `Final answer` numeric values; chooses the last match; removes dollar signs, commas, spaces; optionally falls back to the last number for lenient scoring; compares values using absolute difference less than `1e-4`.
- **Special techniques:** case-insensitive pattern; support for selected Markdown, LaTeX `\boxed{}`, signs, decimal and comma formats; lenient fallback is a secondary metric and does not change strict correctness.

## 105 — Experiment runner and orchestration

- **Files/functions:** [run_experiment.py](run_experiment.py) / `run_one`, `plan_jobs`, `main`.
- **Inputs:** sampled questions/examples, model and technique lists, CLI arguments (`--quick`, `--n`, `--models`, `--techniques`, `--workers`, `--rerun-stale`).
- **Outputs:** one result dictionary per completed call, progress/errors on standard output, and rows sent to the CSV store.
- **Operation:** plans model × technique × question jobs; submits jobs to a thread pool; parses each output and grades it; buffers completed rows; appends at `SAVE_EVERY`; appends remaining rows in `finally`; cancels pending futures on shutdown.
- **Special techniques:** bounded worker count; quick sample; same loaded questions and examples reused across jobs; fatal auth/not-found/permission errors stop the run; other per-call exceptions are reported and not saved so another invocation can try them. Self-consistency does `SC_SAMPLES` sequential calls per job at `SC_TEMPERATURE`, votes among exact parsed float values, and sums usage/latency.
- **Current configured main settings:** 150 questions, 2 models, 4 techniques, 1,200 combinations; 4 workers by default. These are configuration values, not verified historical run metadata (see section 15).

## 106 — Results store and resume state

- **Files/functions:** [run_experiment.py](run_experiment.py) / `COLUMNS`, `ensure_schema`, `load_done`, `drop_rows`, `append_rows`; files under [results/](results/).
- **Inputs:** result dictionaries and the selected full/quick CSV path.
- **Outputs:** append-only CSV rows in normal operation; `.bak` copy when schema upgrade is needed.
- **Current code schema, exact column order:** `model`, `technique`, `question_id`, `question`, `correct_answer`, `raw_response`, `predicted_answer`, `is_correct`, `parse_failed`, `input_tokens`, `output_tokens`, `reasoning_tokens`, `latency`, `finish_reason`, `reasoning_text`, `settings_hash`, `timestamp`.
- **Resume/stale operation:** completed keys are `(model, technique, question_id)`. A stored matching hash is skipped. A changed hash is stale; with `--rerun-stale`, the old row is removed before scheduling. Legacy rows with an empty/missing hash are treated as complete. Older schemas are reindexed to the current columns and backed up.
- **Important observed output detail:** the stored full [results/raw_results.csv](results/raw_results.csv) has 1,200 rows but only the first 13 columns above. It does not contain `finish_reason`, `reasoning_text`, `settings_hash`, or `timestamp`. The current quick CSV has the newer 18-column schema.

## 107 — Statistical analysis

- **Files/functions:** [analyze.py](analyze.py) / `wilson_interval`, `mcnemar_exact`, `significance_tests`, `summary_table`, `add_lenient`.
- **Inputs:** stored rows with question IDs, correctness, parse status and metrics.
- **Outputs:** strict/lenient accuracy and intervals, pairwise per-model McNemar CSV, and summary CSV.
- **Operation:** Wilson score interval uses default `z=1.96`; exact two-sided McNemar uses only discordant paired outcomes and computes a binomial-tail p-value; significance flag uses `p < 0.05`.
- **Limitations in implementation:** no multiple-comparison adjustment; missing pairs are dropped; no causal claim is computed.

## 108 — Token, latency, and estimated cost analysis

- **Files/functions:** [analyze.py](analyze.py) / `summary_table`, `avg_cost_usd`; [config.py](config.py) / `PRICES_PER_MILLION`.
- **Inputs:** input/output/reasoning token counts, latency, model name, configured price tuple.
- **Outputs:** averages per model-technique and estimated USD per question; CSV in [results/cost_length_table.csv](results/cost_length_table.csv).
- **Operation:** averages recorded metrics by model and technique; calculates estimated dollars from input/output token averages and configured per-million rates. It does not query actual provider billing.

## 109 — Error tagger and manual label retention

- **Files/functions:** [analyze.py](analyze.py) / `normalize_math`, `has_arithmetic_error`, `auto_tag`, `load_manual_tags`, `error_analysis`; [views/errors.py](views/errors.py) / tagging UI.
- **Inputs:** wrong-answer rows, response text, existing manual tags.
- **Outputs:** up to 20 sampled wrong answers per model, auto tags, manual-tag values and raw response in `error_analysis.csv`.
- **Operation:** parse failures with no digits or an output-token count at the configured cap are tagged `no answer`; other parse failures get `format/parse failure`; recognized incorrect arithmetic gets `calculation mistake`; others are `unclear (needs manual)`. Prior manual tags and rows carrying them are retained across reruns.
- **Special techniques:** arithmetic expression detection includes selected LaTeX normalization and a 1% relative error threshold. Tags are heuristic, not verified semantic diagnoses.

## 110 — Charts

- **Files/functions:** [analyze.py](analyze.py) / `plot_accuracy_bars`, `plot_accuracy_vs_tokens`; [ui/charts.py](ui/charts.py) / `accuracy_bars`, `accuracy_vs_tokens`, `token_breakdown`, `tag_counts`.
- **Inputs:** summary rows, selected models/techniques, app answer cards/error tags.
- **Outputs:** static Matplotlib PNGs and interactive Plotly charts.
- **Operation:** static accuracy grouped bars show Wilson intervals; static accuracy-vs-output-token chart uses a logarithmic x-axis and fixed upper accuracy bound; app charts show accuracy/intervals, token use, and error-tag counts.

## 111 — Streamlit application

- **Files/functions:** [app.py](app.py) / page registration; [views/overview.py](views/overview.py), [views/compare.py](views/compare.py), [views/results.py](views/results.py), [views/questions.py](views/questions.py), [views/errors.py](views/errors.py); shared code in [ui/data.py](ui/data.py), [ui/components.py](ui/components.py), [ui/charts.py](ui/charts.py).
- **Inputs:** saved CSVs and cached few-shot examples; optional Groq key and user-provided question for live comparison.
- **Outputs:** five navigable app pages:
  - **Overview:** headline metrics, findings, experiment steps, technique descriptions.
  - **Compare techniques:** benchmark question or user question; saved or live mode; model selection; answer cards, prompts, response text, reasoning text if available, correctness, tokens, latency, cost.
  - **Results:** Accuracy, Cost & speed, Significance, Parse failures, and Download tabs.
  - **Questions:** question/result grid and filters for disagreement, wrong everywhere, any wrong, parse failures, and text; row detail shows answers.
  - **Error analysis:** error-tag counts, selected wrong response, editable manual tags, save action.
- **Special techniques:** saved mode uses stored results without an API call; live mode caches successful responses in process memory keyed by question/settings; file-based data caches use modification times. Live failures are displayed and not cached.

## 112 — Test suite

- **Files:** [tests/test_analysis.py](tests/test_analysis.py), [tests/test_app.py](tests/test_app.py), [tests/test_error_tagger.py](tests/test_error_tagger.py), [tests/test_parser.py](tests/test_parser.py).
- **Observed test counts:** `test_analysis.py` 21; `test_app.py` 8; `test_error_tagger.py` 3; `test_parser.py` 29; total 61 tests.
- **Coverage shown by test names/cases:** Wilson interval and McNemar behavior; arithmetic checking including LaTeX; lenient/strict parsing; manual-tag preservation; settings-hash and stale-row planning; CSV schema upgrade; app page smoke rendering and select interactions.

# 6. END-TO-END WORKFLOW

1. Start `run_experiment.py`; it reads defaults and CLI overrides from module 100. (Module 105)
2. Load the GSM8K `test` split and choose the configured number of question IDs with the seed. (Module 101)
3. Load five few-shot examples from the `train` split and clean their reasoning. (Module 101)
4. Select either the full-results path or quick-results path. (Modules 100, 105)
5. Check the existing CSV schema; if older, copy it to `.bak` and rewrite it with current columns. (Module 106)
6. Read existing `(model, technique, question_id)` rows and their hashes. Rows with no hash are considered done for legacy compatibility. (Module 106)
7. Build a prompt for each uncompleted combination and compare its settings hash with saved rows. (Modules 102, 105, 106)
8. If stale rows exist, keep and skip them by default; with `--rerun-stale`, remove them before scheduling replacements. (Module 105)
9. Submit planned jobs to a thread pool, capped by the workers argument (minimum one). (Module 105)
10. Build the selected technique prompt for each question. Few-shot variants receive the shared train examples. (Modules 102, 105)
11. Send each prompt to Groq with the model, temperature, max-token limit, and reasoning-effort settings. (Module 103)
12. On selected transient API errors, retry with exponential delay and jitter; authentication, missing-model, or permission errors stop the main run. (Modules 103, 105)
13. Parse the final answer and compare it with the answer key using numeric tolerance. A parse failure remains a failed strict answer. (Module 104)
14. Record response, parse/grading outputs, usage and latency, plus current-schema metadata when returned. (Modules 103, 104, 105)
15. After every ten buffered completed rows, append them to CSV. Unsuccessful calls are not saved and can be retried on a later invocation. (Module 106)
16. On shutdown or Ctrl+C, append whatever has accumulated in the buffer and cancel pending futures; a later run re-plans remaining work. (Module 105)
17. Run `analyze.py`: add lenient accuracy, compute Wilson intervals and paired McNemar comparisons, then write summary tables. (Module 107)
18. Compute average token counts, latency and estimated price; write the associated table and static charts. (Modules 108, 110)
19. Sample wrong answers, assign heuristic tags, and preserve manual tags from the previous error sheet. (Module 109)
20. Open the Streamlit app to browse saved results, compare answers, inspect questions/errors, download tables, or run live comparisons. (Module 111)

# 7. BEST METHOD OF WORKING (how to actually run it)

The exact historic final-run settings cannot be reconstructed from the stored full CSV because it has no settings hash, timestamp, finish reason, or run manifest. The following are the **current defaults in config.py** and are consistent with README's described run, not independently proven historical metadata.

- Models: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`.
- Full sample: `N_QUESTIONS=150`; quick sample: `QUICK_TEST_N=10`; seed: `42`.
- Main-run temperature: `0.0`; maximum response tokens: `1024`; reasoning effort: `"low"`.
- Default workers: `4`; max retries: `6`; retry base: `2.0` seconds; sleep after successful calls: `0.5` seconds.
- Techniques: `zero_shot`, `few_shot`, `cot`, `few_shot_cot`; self-consistency is disabled by default.

Setup and commands, from PowerShell:

```powershell
Set-Location 'C:\path\to\prompt-benchmark'
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally and add `GROQ_API_KEY=<your key>`; do not put the key in source control or share it. Alternatively set `$env:GROQ_API_KEY` for the current PowerShell session. The project reads the value via [llm_client.py](llm_client.py) / `get_api_key`; no key value is included here.

To display the current configured full-run settings (not historical run settings):

```powershell
python -c "import config; print('models=',config.MODELS); print('N_QUESTIONS=',config.N_QUESTIONS,'SEED=',config.SEED,'TEMPERATURE=',config.TEMPERATURE,'MAX_TOKENS=',config.MAX_TOKENS,'REASONING_EFFORT=',config.REASONING_EFFORT,'MAX_WORKERS=',config.MAX_WORKERS,'MAX_RETRIES=',config.MAX_RETRIES)"
```

```powershell
python -m pytest tests -v                 # tests; no API call expected
python run_experiment.py --quick          # 10 questions × 4 techniques × 2 models
python analyze.py --quick                 # analyze quick outputs
python run_experiment.py                  # configured full run
python analyze.py                         # analyze full results
streamlit run app.py                      # launch app
```

To run one worker, use `python run_experiment.py --workers 1`. To explicitly redo fingerprint-mismatched rows, use `python run_experiment.py --rerun-stale`. The runner's actual CLI and options are defined in [run_experiment.py](run_experiment.py) / `main`.

# 8. TECH STACK

- **Language:** Python. Installed environment observed for this inspection: Python 3.13.2.
- **Declared dependencies:** versions in [requirements.txt](requirements.txt) are minimum constraints, not exact pins: `datasets>=2.18`, `groq>=0.9`, `python-dotenv>=1.0`, `pandas>=2.0`, `matplotlib>=3.7`, `tqdm>=4.66`, `pytest>=7.0`, `streamlit>=1.50`, `plotly>=5.20`.
- **Installed versions observed:** datasets 5.2.0; groq 1.2.0; python-dotenv 1.0.1; pandas 2.3.1; matplotlib 3.10.5; tqdm 4.67.3; pytest 9.0.1; streamlit 1.54.0; plotly 7.1.0.
- **Dataset loader:** Hugging Face `datasets` library loads `openai/gsm8k`, config `main`; source: [data_loader.py](data_loader.py) / `load_test_questions`, `load_few_shot_pool`.
- **API provider/client:** Groq API via the `groq` Python package; key name `GROQ_API_KEY`; source: [config.py](config.py) / `API_KEY_ENV_VAR`; [llm_client.py](llm_client.py) / `call_llm`.
- **Models configured:** `openai/gpt-oss-20b`, `openai/gpt-oss-120b`; source: [config.py](config.py) / `MODELS`.
- **Other tools:** pandas for CSV/data processing; Matplotlib for static charts; Plotly and Streamlit for the app; pytest for tests; tqdm for progress display. Sources: [requirements.txt](requirements.txt), [analyze.py](analyze.py), [app.py](app.py), [run_experiment.py](run_experiment.py).

# 9. NOVEL / DISTINGUISHING FEATURES (for claims)

These are implementation features to consider, not conclusions of patentability. Features identified as common are ordinary engineering patterns in this code.

## Core method

- **Shared sampled test questions and train-only examples.** Description: a seeded test sample and separately sampled train examples are reused across comparisons. Location: [data_loader.py](data_loader.py) / `load_test_questions`, `load_few_shot_pool`; [run_experiment.py](run_experiment.py) / `main`. Difference: prevents question-sample changes and train/test example mixing within this run. Dependency: core evaluation design. **Common experimental control.**
- **Four prompt variants with a shared answer convention.** Description: zero-shot, few-shot, CoT, few-shot CoT use separate template functions with one numeric parser convention. Location: [prompts.py](prompts.py) / builders and `FORMAT_RULE`. Difference: supports same parser over the variants; does not prove all model replies comply. Dependency: parser and runner. **Common prompting technique.**
- **Paired exact statistical comparison plus Wilson intervals.** Description: accuracy intervals and exact McNemar comparisons across question-paired techniques. Location: [analyze.py](analyze.py) / `wilson_interval`, `mcnemar_exact`, `significance_tests`. Difference: accounts for pairing rather than treating technique samples as independent. Dependency: shared question IDs and correctness values. **Common statistical methods; their combination here is implementation-specific.**
- **Optional self-consistency.** Description: multiple higher-temperature CoT samples, with most-common parsed numeric answer selected. Location: [config.py](config.py) / `USE_SELF_CONSISTENCY`, `SC_SAMPLES`, `SC_TEMPERATURE`; [run_experiment.py](run_experiment.py) / `run_one`. Difference: produces a vote from repeated generations and aggregates usage. Dependency: CoT builder, API client, answer parser. **Common technique; disabled in configured main run.**

## Supporting features

- **Prompt/settings fingerprint and stale-row handling.** Description: SHA-1 prefix over prompt, temperature, max tokens, reasoning effort, plus self-consistency settings where relevant; mismatches can be rerun. Location: [run_experiment.py](run_experiment.py) / `settings_hash`, `plan_jobs`, `main`. Difference: catches changes represented in the hash; legacy rows without a hash are skipped and some external factors are not included. Dependency: CSV resume state. **Useful but common caching/provenance pattern; not a complete provenance record.**
- **Crash-resilient row buffering.** Description: append every 10 completed rows and flush remaining buffer in `finally`. Location: [run_experiment.py](run_experiment.py) / `main`, `append_rows`. Difference: limits loss of completed in-memory results on interruption. Dependency: CSV store and resume logic. **Common reliability pattern.**
- **Retry with exponential backoff and jitter.** Description: retries rate limit, connection, timeout, and internal-server errors. Location: [llm_client.py](llm_client.py) / `RETRYABLE`, `call_llm`. Difference: reduces manual handling of selected transient failures; not all errors are retryable. Dependency: provider SDK. **Common reliability pattern.**
- **Strict and lenient numeric parsing.** Description: strict final-answer extraction plus last-number fallback for secondary accuracy. Location: [parser.py](parser.py) / `extract_answer`, `extract_answer_lenient`; [analyze.py](analyze.py) / `add_lenient`. Difference: separates format misses from a strict scoring miss; fallback may select an irrelevant number. Dependency: response text and answer key. **Common parsing/evaluation pattern.**
- **Heuristic arithmetic error detection and persistent manual labels.** Description: normalizes selected LaTeX arithmetic, flags inconsistent calculations, and preserves human tags. Location: [analyze.py](analyze.py) / `normalize_math`, `has_arithmetic_error`, `auto_tag`, `error_analysis`. Difference: provides inspectable first-pass categories and prevents prior manual labels from being dropped during reruns. Dependency: wrong-answer sample and result CSV. **Heuristic tagging is common; arithmetic coverage is limited.**
- **Schema upgrade with backup.** Description: rewrites older CSVs into current column order and makes a `.bak` copy. Location: [run_experiment.py](run_experiment.py) / `ensure_schema`. Difference: allows new code to append newer rows to older CSV schemas, but reindexing does not preserve unlisted extra columns. Dependency: result persistence. **Common migration technique.**

## System and interface features

- **Single provider-specific client boundary.** Description: Groq-specific calls are centralized behind `call_llm`. Location: [llm_client.py](llm_client.py) / `call_llm`; callers in [run_experiment.py](run_experiment.py) / `run_one`. Difference: one API adapter is the main provider swap point; another provider would require matching response fields and error behavior. Dependency: runner and UI call contract. **Common adapter pattern.**
- **Static report plus interactive five-page app.** Description: static CSV/PNG artifacts and UI for overview, comparison, results, questions, error analysis. Location: [analyze.py](analyze.py) / `main`; [app.py](app.py) / `pages`. Difference: provides batch and interactive views of shared saved results. Dependency: stored analysis outputs and UI helpers. **Common reporting/interface feature.**
- **Live versus saved comparison and in-memory live cache.** Description: replay stored answers offline or call selected models live; cache successful repeated live requests in process memory. Location: [ui/components.py](ui/components.py) / `replay_rows`, `_live_cache`, `run_live`; [views/compare.py](views/compare.py). Difference: permits low-cost replay and avoids repeat successful calls during the app process; cache does not persist across app restarts. Dependency: Streamlit app and client. **Common UI/cache pattern.**

# 10. RESULTS AND EVIDENCE

The numbers below are copied from the full-run files under [results/](results/), principally `accuracy_with_ci.csv`, `summary_all_metrics.csv`, `significance_tests.csv`, `parse_failure_rate.csv`, `error_analysis.csv`, and `raw_results.csv`. The raw file has no run manifest, so results are evidence of the stored data, not independently authenticated provider logs.

## Accuracy and 95% Wilson intervals

| Technique | gpt-oss-20b | gpt-oss-120b |
|---|---:|---:|
| zero_shot | 96.7% [92.4%, 98.6%] (145/150) | 96.7% [92.4%, 98.6%] (145/150) |
| few_shot | 96.0% [91.5%, 98.2%] (144/150) | 96.7% [92.4%, 98.6%] (145/150) |
| cot | 94.7% [89.8%, 97.3%] (142/150) | 96.7% [92.4%, 98.6%] (145/150) |
| few_shot_cot | 95.3% [90.7%, 97.7%] (143/150) | 96.0% [91.5%, 98.2%] (144/150) |

**What this shows:** in this stored sample, accuracy varies from 94.7% to 96.7%; the reported Wilson intervals overlap. It does not establish that the techniques are equivalent.

## McNemar paired tests

- 12 pairwise tests were stored (6 technique pairs for each of 2 models), each with 150 paired questions. All 12 `significant` values are false. The smallest stored p-value is 0.25, for 20b zero-shot versus CoT (`only_a_correct=3`, `only_b_correct=0`). Source: [results/significance_tests.csv](results/significance_tests.csv); computation: [analyze.py](analyze.py) / `significance_tests`, `mcnemar_exact`.

**What this shows:** none of the tested pairs crosses the implementation's p < 0.05 threshold in this sample; no multiplicity correction is applied.

## Token, latency, and estimated cost averages

Values are per question. Cost is the estimate from configured token prices, not an invoice amount.

| Model | Technique | Input tokens | Output tokens | Reasoning tokens | Latency (s) | Estimated USD |
|---|---|---:|---:|---:|---:|---:|
| gpt-oss-20b | zero_shot | 159.93 | 71.04 | 56.87 | 2.20434 | 0.000033307 |
| gpt-oss-20b | few_shot | 468.93 | 78.23 | 64.09 | 2.65645 | 0.000058638 |
| gpt-oss-20b | cot | 171.93 | 84.25 | 57.38 | 2.08531 | 0.000038169 |
| gpt-oss-20b | few_shot_cot | 775.93 | 106.36 | 74.30 | 3.57517 | 0.000090103 |
| gpt-oss-120b | zero_shot | 159.93 | 78.24 | 64.04 | 2.24154 | 0.000070934 |
| gpt-oss-120b | few_shot | 468.93 | 89.84 | 75.71 | 2.79225 | 0.000124244 |
| gpt-oss-120b | cot | 171.93 | 204.84 | 69.78 | 2.96341 | 0.000148694 |
| gpt-oss-120b | few_shot_cot | 775.93 | 196.25 | 65.07 | 4.65241 | 0.000234142 |

**What this shows:** the stored few-shot prompts average 468.93 input tokens and few-shot CoT 775.93, versus 159.93 for zero-shot. It shows a measured prompt-size/time trade-off in this run, not general pricing.

## Parse failures and wrong answers

- There are 3 strict parse failures among 1,200 rows: 2 for 20b CoT, 1 for 20b few-shot CoT; zero in the other six model-technique groups. Source: [results/parse_failure_rate.csv](results/parse_failure_rate.csv), [results/raw_results.csv](results/raw_results.csv).
- There are 47 rows with `is_correct=False` (26 for 20b and 21 for 120b), even though only 44 rows have a numeric wrong prediction; 3 parse failures also count as strict incorrect answers. Source: [results/raw_results.csv](results/raw_results.csv).
- The lenient accuracy in [results/summary_all_metrics.csv](results/summary_all_metrics.csv) is 96.0% for 20b CoT and 96.0% for 20b few-shot CoT, compared with strict 94.7% and 95.3%, respectively. Other groups have equal strict/lenient accuracy.

**What this shows:** the parser and secondary metric can distinguish a small number of unparseable-but-numeric replies from strict scoring; the raw response rows show those three numbers as 30, 23, and 68, but this CSV alone does not include finish reasons.

## Error tags and question-level data issues

- `error_analysis.csv` contains a sample of 40 wrong-answer rows: 20 per model. The observed auto-tag counts are 37 `unclear (needs manual)`, 2 `format/parse failure`, 1 `calculation mistake`; the file has no non-empty manual tags. Source: [results/error_analysis.csv](results/error_analysis.csv); tag logic: [analyze.py](analyze.py) / `auto_tag`, `error_analysis`.
- q1309 is wrong in all 8 model-technique rows. The answer key is 2280; code note says the arithmetic in the question yields 2180. q255 is wrong in all 8 rows and the code marks its wording ambiguous: it says ten stalls and later distributes cows among twenty stalls. Source: [config.py](config.py) / `DATASET_NOTES`; [results/raw_results.csv](results/raw_results.csv).
- No additional dataset-level problem is annotated in `DATASET_NOTES`. Other question IDs appear as wrong in some result rows, but those rows alone do not prove an answer-key defect.

**What this shows:** the stored outputs flag two repeatedly problematic benchmark items; the tagger labels are preliminary and 37 of the 40 sampled wrong rows remain unclear.

# 11. TECHNICAL ADVANTAGES

- **1,200 saved full-run rows:** 150 question IDs × 2 configured models × 4 techniques, 150 rows per combination. Evidence: [results/raw_results.csv](results/raw_results.csv).
- **61 automated tests passed** in the project test run, including analysis, parser, resume, schema-upgrade, tag-retention, and app smoke tests. Evidence: [tests/](tests/) and the verification command listed at the end.
- **Paired evidence:** 12 stored McNemar comparisons each use `n=150`; smallest p-value 0.25 and zero significant pairs. Evidence: [results/significance_tests.csv](results/significance_tests.csv).
- **Interval reporting:** all 8 model-technique accuracy entries have a 95% Wilson interval. Evidence: [results/accuracy_with_ci.csv](results/accuracy_with_ci.csv).
- **Parse-failure accounting:** 3/1,200 strict parse failures, all in 20b CoT/few-shot CoT cells. Evidence: [results/parse_failure_rate.csv](results/parse_failure_rate.csv).
- **Cost/time tracked:** 8 model-technique groups each include input/output/reasoning tokens and mean latency in the stored summary. Evidence: [results/summary_all_metrics.csv](results/summary_all_metrics.csv).
- **Bounded loss on interruption:** code saves each 10-row buffer and flushes leftovers in `finally`; the behavior is implemented in [run_experiment.py](run_experiment.py) / `main`, and job planning/resume behavior is tested in [tests/test_analysis.py](tests/test_analysis.py).
- **Tag sample retained:** the generated error sheet has 40 rows (20 per model) and the suite tests manual-tag retention. Evidence: [results/error_analysis.csv](results/error_analysis.csv); [tests/test_analysis.py](tests/test_analysis.py) / manual tag tests.

# 12. LIMITATIONS AND ALTERNATIVES

- The configured dataset is GSM8K only, with one `main` configuration; conclusions do not establish transfer to other tasks. Swap point: [data_loader.py](data_loader.py) / `load_test_questions`, `load_few_shot_pool`; adapt dataset fields, split handling and answer extraction.
- Only two configured models, from the gpt-oss family, and one provider are used. Swap model IDs through [config.py](config.py) / `MODELS`; provider changes require adapting [llm_client.py](llm_client.py) / `call_llm` and its result/error fields.
- One prompt template per technique is implemented. Alternative wording is possible in [prompts.py](prompts.py); results do not prove performance across other phrasings.
- Self-consistency code is present but disabled in the default configuration; it is not part of the stored full-run 4-technique results. Source: [config.py](config.py) / `USE_SELF_CONSISTENCY`; [run_experiment.py](run_experiment.py) / `run_one`.
- Temperature 0 is configured for main runs but is not a guarantee of deterministic service responses. The stored full CSV does not include historical run settings.
- The full results CSV is an older schema without the current fingerprint/timestamp/finish-reason columns. It cannot verify stale-row provenance or whether any response ended by token truncation.
- Legacy rows without a settings fingerprint are always treated as completed. Changes to model identity are represented in the resume key, but parser version, dataset revision, provider version, and configured prices are not included in the hash.
- Cost is an estimate based on configurable price constants; it is not actual billing. Source: [config.py](config.py) / `PRICES_PER_MILLION`; [analyze.py](analyze.py) / `avg_cost_usd`.
- McNemar comparisons are not adjusted for multiple tests. Source: [views/results.py](views/results.py) / Significance tab.
- The error tagger is heuristic and only analyzes a per-model sample of wrong answers; it cannot reliably assign semantic causes. Source: [analyze.py](analyze.py) / `auto_tag`, `error_analysis`.
- Strict parser correctness uses numeric equality within tolerance; it does not validate units, reasoning quality, or answer-key correctness. Source: [parser.py](parser.py) / `is_correct`.
- The existing output does not show evidence of a provider billing export, independently verified model snapshot, dataset checksum, run manifest, or multiple-seed analysis.

# 13. DIAGRAM MATERIAL

PNG versions generated with Matplotlib are in [patent_figures/](patent_figures/). Mermaid blocks below are the editable diagram source.

## Figure 1 — Overall system architecture

```mermaid
flowchart LR
  M100["100 Configuration"] --> M101["101 Dataset loading / sampling"]
  M101 --> M105["105 Experiment runner"]
  M105 --> M102["102 Prompt builder"]
  M102 --> M103["103 Groq LLM client"]
  M103 --> M104["104 Answer parser / grader"]
  M104 --> M106["106 CSV results / resume state"]
  M106 --> M107["107 Statistical analysis"]
  M106 --> M108["108 Token, latency, cost analysis"]
  M106 --> M109["109 Error tagger / manual labels"]
  M107 --> M110["110 Charts"]
  M108 --> M110
  M109 --> M110
  M106 --> M111["111 Streamlit application"]
  M107 --> M111
  M108 --> M111
  M109 --> M111
  M112["112 Test suite"] -. validates .-> M101
  M112 -. validates .-> M102
  M112 -. validates .-> M103
  M112 -. validates .-> M104
  M112 -. validates .-> M105
  M112 -. validates .-> M107
```

- **100:** central experiment settings and paths.
- **101:** GSM8K split loading, seeded sample, few-shot examples.
- **102:** four prompt variants and optional self-consistency prompt.
- **103:** provider API calls, retries, usage and latency.
- **104:** numeric parsing and correctness comparison.
- **105:** job scheduling, resume/stale logic and buffered saving.
- **106:** raw CSV outputs, schema compatibility and saved run rows.
- **107:** accuracy intervals and paired significance tests.
- **108:** average token, time and estimated price analysis.
- **109:** sampled wrong-answer tags and manual tag retention.
- **110:** static and interactive chart generation.
- **111:** five-page Streamlit interface.
- **112:** automated unit, integration-smoke and UI checks.

## Figure 2 — End-to-end operational flow

```mermaid
flowchart TD
  A["100 Read settings / CLI"] --> B["101 Load and sample data"]
  B --> C["106 Upgrade/check existing CSV"]
  C --> D["105 Plan jobs and compare hashes"]
  D --> E{"Stale rows?"}
  E -->|rerun flag| F["106 Remove stale rows"]
  E -->|default| G["105 Skip stale rows"]
  E -->|none| H["105 Schedule remaining jobs"]
  F --> H
  G --> H
  H --> I["102 Build prompt"]
  I --> J["103 Call API / retry transient error"]
  J --> K["104 Parse and grade"]
  K --> L["106 Buffer and append rows"]
  L --> M{"More work?"}
  M -->|yes| I
  M -->|interruption| N["105 Finally flush buffer; resume later"]
  M -->|no| O["107–110 Analyze and render outputs"]
  O --> P["111 Browse report in app"]
```

- **100:** selects configured settings and run mode.
- **101:** loads the common test questions and examples.
- **106:** checks/updates CSV schema and reads saved state.
- **105:** decides which combinations need a call and handles stale rows.
- **102:** creates each technique prompt.
- **103:** makes the API call and retries selected transient failures.
- **104:** extracts a number and computes strict correctness.
- **106:** appends completed records.
- **105:** flushes buffered rows on interruption; next invocation plans remaining work.
- **107–110:** produces tables, tags and charts.
- **111:** displays saved analysis and answer details.

## Figure 3 — Fairness and data-integrity controls

```mermaid
flowchart LR
  A["101 Test split + seeded sample"] --> B["Shared question IDs for all jobs"]
  C["101 Train split examples"] --> D["Same example pool reused"]
  B --> E["105 Model × technique × question jobs"]
  D --> E
  F["100 Temperature 0 / max tokens 1024 / effort low"] --> G["102 Prompt variants"]
  E --> G
  G --> H["102 Common final-answer convention"]
  H --> I["103 API response"]
  I --> J["104 Shared parser / numeric tolerance"]
  J --> K["106 Store settings hash with row (current schema)"]
  K --> L["105 Match, skip, or mark stale"]
  L --> M["107 Paired comparisons on shared question IDs"]
```

- **100:** generation settings are defined in configuration.
- **101:** samples questions from test and examples from train with fixed seed.
- **Shared question IDs:** same sampled test cases are used across combinations.
- **Same example pool:** each technique/model receives the same few-shot examples.
- **105:** enumerates each model-technique-question combination.
- **102:** produces technique-specific prompts.
- **Common format:** prompts request `Final answer: <number>`.
- **103:** records the model response.
- **104:** extracts and grades with shared parsing rules/tolerance.
- **106:** stores a hash in rows produced using current schema.
- **105:** hash supports matching/stale logic; legacy rows without hashes are treated as done.
- **107:** paired test uses shared question IDs.
- **Caveat:** the stored full CSV does not include settings hashes, so Figure 3's fingerprint path describes current code, not metadata present in this historical artifact.

## Figure 4 — Evaluation and statistics flow

```mermaid
flowchart TD
  A["106 Raw result rows"] --> B["104 Strict parse / grade"]
  B --> C["107 Accuracy by model and technique"]
  C --> D["107 Wilson interval"]
  C --> E["107 Paired exact McNemar"]
  A --> F["108 Token / latency averages"]
  F --> G["108 Estimated cost"]
  B --> H["109 Sample incorrect rows"]
  H --> I["109 Rule-based error tags"]
  I --> J["109 Manual review / retained tags"]
  D --> K["110 Tables and charts"]
  E --> K
  G --> K
  J --> K
  K --> L["111 Results / Error Analysis / Overview pages"]
  A --> M["111 Questions / Compare pages"]
```

- **106:** supplies stored raw answers and metrics.
- **104:** parsing and strict grading provide correctness/parse status.
- **107:** aggregates accuracy per model and technique.
- **107:** computes Wilson intervals.
- **107:** compares paired outcomes with exact McNemar.
- **108:** averages token use and latency.
- **108:** estimates cost from configured token prices.
- **109:** samples wrong answers and assigns first-pass tags.
- **109:** lets users inspect and retain manual labels.
- **110:** prepares static and interactive visual outputs.
- **111:** presents metrics, questions, and error detail.

# 14. PROJECT TEAM AND FILES

- **Project name:** Prompt Technique Benchmark. Source: [README.md](README.md), [app.py](app.py) / page title.
- **Author/team names:** no author or team name was visible in the reviewed README or Python source headers.
- **Folder structure:** `.env` is intentionally omitted from this listing and was not opened. Generated Python/pytest caches are omitted.

```text
prompt-benchmark/
|-- .env.example
|-- .gitignore
|-- .streamlit/
|   `-- config.toml
|-- README.md
|-- PROJECT_EXPLAINED.md
|-- DEMO_SCRIPT.md
|-- requirements.txt
|-- config.py
|-- data_loader.py
|-- prompts.py
|-- llm_client.py
|-- parser.py
|-- run_experiment.py
|-- analyze.py
|-- app.py
|-- tests/
|   |-- test_analysis.py
|   |-- test_app.py
|   |-- test_error_tagger.py
|   `-- test_parser.py
|-- ui/
|   |-- __init__.py
|   |-- charts.py
|   |-- components.py
|   `-- data.py
|-- views/
|   |-- compare.py
|   |-- errors.py
|   |-- overview.py
|   |-- questions.py
|   `-- results.py
|-- results/
|   |-- accuracy_bar_chart.png
|   |-- accuracy_table.csv
|   |-- accuracy_vs_tokens.png
|   |-- accuracy_with_ci.csv
|   |-- cost_length_table.csv
|   |-- error_analysis.csv
|   |-- few_shot_examples.json
|   |-- parse_failure_rate.csv
|   |-- quick_accuracy_bar_chart.png
|   |-- quick_accuracy_table.csv
|   |-- quick_accuracy_vs_tokens.png
|   |-- quick_accuracy_with_ci.csv
|   |-- quick_cost_length_table.csv
|   |-- quick_error_analysis.csv
|   |-- quick_parse_failure_rate.csv
|   |-- quick_summary_all_metrics.csv
|   |-- quick_test_results.csv
|   |-- quick_test_results.csv.bak
|   |-- quick_test_results_old.csv
|   |-- raw_results.csv
|   |-- significance_tests.csv
|   `-- summary_all_metrics.csv
`-- patent_figures/ (generated for this report)
    |-- figure_1_architecture.png
    |-- figure_2_workflow.png
    |-- figure_3_controls.png
    `-- figure_4_evaluation.png
```

# 15. OPEN QUESTIONS

- **Historical settings are not verified by the full CSV.** Current `config.py` says 150 questions, seed 42, temperature 0, max tokens 1024, low reasoning effort, 4 workers and 6 retries. The full raw CSV lacks a run manifest, settings hashes and timestamps, so do not state those as proven historical run settings without another source.
- **Full-run truncation claims cannot be verified from the stored raw export.** `finish_reason` is present in the current `COLUMNS` but absent from the full CSV. README/Demo Script claims about zero truncated replies should be checked against a new full run/export before relying on them.
- **Reasoning-text and per-call finish metadata are missing from the full export.** The full CSV has token counts but not `reasoning_text` or `finish_reason`; therefore claims about visible/hidden reasoning content or response completion need another source.
- **Stale-row protection is partial for legacy results.** `load_done` treats rows without a hash as done, including this full CSV's rows. A prompt change alone will not make these legacy rows stale automatically.
- **The app and test documentation differ slightly in descriptions.** `README.md` describes parser cases and resume/manual-tag tests at a high level; actual test files are authoritative for exact coverage. There are 61 collected tests in this environment.
- **The runner's API failure/resume interaction is not integration-tested with a fake provider.** Tests cover job planning and CSV schema upgrade, while app smoke tests use saved results. Source: [tests/test_analysis.py](tests/test_analysis.py), [tests/test_app.py](tests/test_app.py).
- **Sampled rather than exhaustive error analysis.** `error_analysis.csv` has 40 sampled rows (20 per model), not all 47 wrong rows. The sample has no manual tags.
- **q255's label is not independently established as wrong.** Code calls the wording ambiguous; don't convert ambiguity into a definitive answer-key error unless validated separately.
- **No further dataset defects are annotated.** Other wrong question IDs in the result rows may be model mistakes, ambiguous wording, or answer-key problems; this run does not resolve them.
- **Statistical limits:** one sample/seed, high accuracy and only 150 questions per comparison; McNemar p-values are not adjusted for 12 comparisons. The stored results cannot establish equivalence or generalize to other datasets/models.
- **The cost estimate is not actual provider billing.** Configured rates are static inputs and can change.
- **The arithmetic tagger is narrow and heuristic.** `auto_tag` may miss errors, and a detected arithmetic inconsistency is not necessarily the root cause of a wrong final answer.
- **A documented possible false positive exists.** The demo notes that the one `calculation mistake` tag is q93 and may be caused by how the arithmetic expression is interpreted; check that case manually before describing the tagger as reliable. Source: [DEMO_SCRIPT.md](DEMO_SCRIPT.md), [results/error_analysis.csv](results/error_analysis.csv).
- **The optional self-consistency path is not represented in the stored full run.** It is disabled by default and has no separate reported result in these artifacts.
- **No named inventor/team was found in the reviewed files.** Confirm authorship and inventorship independently before including names in an application.

## Verification commands run

Commands were run from `C:\Users\Tanuja Patange\prompt-cp\prompt-benchmark` unless noted.

```powershell
python -m pytest tests -v
```

Result: 61 passed. An initial attempt from the repository parent (`python -m pytest tests -v`) found no `tests` directory because the project is nested under `prompt-benchmark`; the successful run above used the project directory.

The result counts and environment versions were checked by a read-only Python CSV/environment audit over `results/raw_results.csv`, `results/summary_all_metrics.csv`, `results/significance_tests.csv`, `results/parse_failure_rate.csv`, `results/error_analysis.csv`, and installed package metadata. The reported accuracy, intervals, token/latency/cost averages, and McNemar values were copied from stored CSV outputs, not regenerated by making API calls.

The exact result-audit command was:

```powershell
python -c "import pandas as pd; from pathlib import Path; p=Path('results'); d=pd.read_csv(p/'raw_results.csv'); s=pd.read_csv(p/'summary_all_metrics.csv'); m=pd.read_csv(p/'significance_tests.csv'); e=pd.read_csv(p/'error_analysis.csv'); print('raw_rows',len(d),'questions',d.question_id.nunique(),'strict_wrong',int((~d.is_correct.astype(bool)).sum()),'parse_failures',int(d.parse_failed.astype(bool).sum())); print(s[['model','technique','n','correct','accuracy','ci_low','ci_high','avg_input_tokens','avg_output_tokens','avg_reasoning_tokens','avg_latency_s','avg_cost_usd']].to_string(index=False)); print('mcnemar_pairs',len(m),'smallest_p',m.p_value.min(),'significant',int(m.significant.astype(bool).sum())); print('error_sample',len(e),'auto_tags',e.auto_tag.value_counts().to_dict())"
```

The current-settings command shown in section 7 was also run. The first pytest invocation from the repository parent failed because `tests/` is inside `prompt-benchmark`; the successful test command above was run after changing to that project directory. No API experiment command was run during this verification.
