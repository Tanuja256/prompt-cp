# Prompt Technique Benchmark

How much does the *way you ask* change an LLM's accuracy? This project runs the
same 150 GSM8K grade-school math problems through four prompting techniques
(zero-shot, few-shot, chain-of-thought, few-shot chain-of-thought) on two
models of different size (`openai/gpt-oss-20b` and `openai/gpt-oss-120b`,
served by Groq), then compares accuracy (with 95% confidence
intervals), cost in tokens/latency, parse failures, and error types.

## How it works

```
GSM8K test split ──sample 150 (seed 42)──► questions ─┐
GSM8K train split ──pick 5──► few-shot examples ──────┤
                                                      ▼
            prompts.py builds the prompt for each technique
                                                      ▼
            llm_client.py calls Groq (temperature 0, retries)
                                                      ▼
            parser.py extracts "Final answer: <number>"
                                                      ▼
            results/raw_results.csv  (one row per model × technique × question)
                                                      ▼
            analyze.py → tables, charts, error analysis, summary
```

| File | What it does |
|---|---|
| `config.py` | All settings: models, N, seed, temperature, max tokens, paths, flags |
| `data_loader.py` | Loads GSM8K, samples questions, extracts the answer after `####`, builds the few-shot pool from the **train** split |
| `prompts.py` | The prompt templates. Every one ends with `Final answer: <number>` |
| `llm_client.py` | `call_llm(...)`: the only provider-specific file. Retries with exponential backoff; records tokens, hidden reasoning text, finish reason and latency; turns API errors into readable messages |
| `parser.py` | Regex answer extraction, number normalisation, and a lenient fallback (last number) |
| `run_experiment.py` | Main runner: parallel calls, resumable, settings fingerprint per row, saves every 10 rows, `--quick` mode |
| `analyze.py` | Accuracy, Wilson CIs, paired McNemar tests, lenient accuracy, cost estimates, charts, parse failures, error analysis (keeps your manual tags), summary |
| `app.py` + `views/` + `ui/` | Streamlit app: Overview, Compare techniques (saved or live), Results, Questions, Error analysis |
| `tests/` | Parser cases, arithmetic checker (incl. LaTeX), statistics, resume logic, manual-tag merge, app page smoke tests |

## Setup (local)

```bash
cd prompt-benchmark
pip install -r requirements.txt
```

Get a free API key at https://console.groq.com/keys. Easiest: copy `.env.example` to `.env`
and put the key there. Or set it as an environment variable:

```powershell
# Windows PowerShell (current session)
$env:GROQ_API_KEY = "gsk_..."
```
```bash
# macOS / Linux
export GROQ_API_KEY="gsk_..."
```

## Setup (Google Colab)

1. Upload the `prompt-benchmark` folder (or `git clone` your repo) and `%cd prompt-benchmark`.
2. Click the key icon (Secrets) in the left sidebar, add `GROQ_API_KEY`, and enable notebook access.
3. `!pip install -q -r requirements.txt`
4. Run the commands below with a `!` prefix.

## Run

```bash
python -m pytest tests -v           # 1. tests (no API calls)
python run_experiment.py --quick    # 2. 10-question smoke test  -> results/quick_test_results.csv
python analyze.py --quick           #    check the quick outputs look right
python run_experiment.py            # 3. full run (150 q × 4 techniques × 2 models = 1,200 calls)
python analyze.py                   # 4. tables, charts, significance tests, error analysis
streamlit run app.py                # 5. the app
```

If the full run crashes or you stop it with Ctrl+C, run the same command
again. Rows already in the CSV are skipped.

- **Parallel calls:** `--workers N` (default `MAX_WORKERS = 4` in `config.py`; `--workers 1` = one at a time).
- **Changed a prompt or setting?** Each row stores a fingerprint of its exact prompt, temperature,
  max tokens and reasoning effort. Rows that no longer match are reported and kept;
  `--rerun-stale` replaces them. Rows from before fingerprints existed are always treated as done.
- **Older CSVs** are upgraded automatically with the new columns (a `.bak` copy is kept).

## The app

`streamlit run app.py` opens five pages:

| Page | What it shows |
|---|---|
| **Overview** | Headline numbers, the findings, how the experiment works, the four techniques |
| **Compare techniques** | One question through all four techniques side by side: answer, ✅/❌, tokens (input / hidden reasoning / visible), time, estimated cost, prompt, response and hidden reasoning. Pick a benchmark question (or 🎲 random) and use the **saved** answers (instant, free, works offline), or **run live**, including on your own question, with a reasoning-effort switch |
| **Results** | Interactive charts, CI table, strict vs lenient accuracy, cost per 1,000 questions, McNemar tests, every parse failure, CSV downloads |
| **Questions** | All benchmark questions with a ✅/❌ per model × technique; filter by *techniques disagree*, *wrong everywhere*, *parse failures*, or text; click a row to read every answer |
| **Error analysis** | Auto-tag counts, read each wrong answer, set a manual tag from a dropdown and save it |

Saved mode needs no API key. Live mode needs `GROQ_API_KEY` in `.env`; repeated runs of the
same question and settings are served from memory, so they don't cost extra calls.

**Suggested 3-minute demo:** Overview (headline) → Compare, saved mode, the robe question (q1,
the default) to show identical answers with very different token bars → switch to live, set reasoning
effort to *high*, and watch the hidden tokens grow → Questions → *Wrong everywhere* → q1309,
where the model is right and the answer key is wrong.

To enable self-consistency (5 CoT samples at temperature 0.7, majority vote),
set `USE_SELF_CONSISTENCY = True` in `config.py`. It costs 5× the calls of CoT.

## Outputs (in `results/`)

| File | Contents |
|---|---|
| `raw_results.csv` | Every call: prompt technique, model, response, parsed answer, correctness, tokens, latency (new runs also save hidden reasoning text, finish reason, settings fingerprint, timestamp) |
| `significance_tests.csv` | Exact McNemar test for every pair of techniques, per model |
| `few_shot_examples.json` | Cached few-shot examples, so the app can rebuild prompts offline |
| `accuracy_table.csv` | Rows = techniques, columns = models |
| `accuracy_with_ci.csv` | Accuracy with 95% Wilson confidence interval |
| `accuracy_bar_chart.png` | Grouped bar chart with CI error bars |
| `cost_length_table.csv` | Average input/output/reasoning tokens, latency and estimated $ per question |
| `accuracy_vs_tokens.png` | Accuracy vs average output tokens (the cost trade-off) |
| `parse_failure_rate.csv` | How often the answer couldn't be extracted |
| `summary_all_metrics.csv` | Everything above in one long table, plus lenient accuracy |
| `error_analysis.csv` | 20 wrong answers per model with an `auto_tag` and a `manual_tag` column (fill it in the app or a spreadsheet; re-running `analyze.py` keeps your tags) |

## Results

150 GSM8K test questions × 4 techniques × 2 models = 1,200 calls (temperature 0,
reasoning effort "low").

**Accuracy (95% Wilson confidence interval)**

| Technique | gpt-oss-20b | gpt-oss-120b |
|---|---|---|
| zero_shot | **96.7%** [92.4, 98.6] | **96.7%** [92.4, 98.6] |
| few_shot | 96.0% [91.5, 98.2] | **96.7%** [92.4, 98.6] |
| cot | 94.7% [89.8, 97.3] | **96.7%** [92.4, 98.6] |
| few_shot_cot | 95.3% [90.7, 97.7] | 96.0% [91.5, 98.2] |

![Accuracy by technique](results/accuracy_bar_chart.png)

**Cost (averages per question)**

| Technique | Input tokens | Output tokens (20b / 120b) | Latency s (20b / 120b) |
|---|---|---|---|
| zero_shot | 160 | 71 / 78 | 2.2 / 2.2 |
| few_shot | 469 | 78 / 90 | 2.7 / 2.8 |
| cot | 172 | 84 / 205 | 2.1 / 3.0 |
| few_shot_cot | 776 | 106 / 196 | 3.6 / 4.7 |

![Accuracy vs output tokens](results/accuracy_vs_tokens.png)

**Findings**

1. **No technique beat zero-shot.** All 8 results fall within 2 percentage points and every
   confidence interval overlaps, so none of the differences is statistically meaningful at n=150.
2. **More prompting cost more, with no gain.** Few-shot CoT used ~4.9× the input tokens of
   zero-shot, and CoT on the 120B model ~2.6× the output tokens, for equal or lower accuracy.
3. **Why:** gpt-oss models reason internally before answering (~55–75 hidden reasoning tokens
   per question even at "low" effort), so a "zero-shot" prompt already gets chain-of-thought for
   free. Classic CoT gains were measured on models that answered directly.
4. **Format compliance matters for small models.** All 3 parse failures came from gpt-oss-20b
   (2 with CoT, 1 with few-shot CoT): it replied with a bare number. All 3 numbers were actually
   correct, so part of CoT's small dip on the 20B model is formatting, not maths.
5. **Some "errors" are dataset problems.** Two questions were "wrong" in all 8 runs: q1309 has
   an incorrect label (the true total is 2180, the label says 2280) and q255 is ambiguous (it
   says "ten stalls" and later "twenty stalls"). That alone caps measured accuracy at ~98.7%.

## Method notes

- **Same inputs everywhere:** the same 150 questions and the same 5 few-shot examples are used for every model and technique.
- **No leakage:** few-shot examples come from the train split, test questions from the test split.
- **Deterministic:** temperature 0 and max_tokens 1024 for all main runs.
- **Reasoning models:** gpt-oss models always think privately before answering. We set
  `reasoning_effort="low"` so the built-in thinking stays small and the effect of the
  prompt technique stays visible. Hidden reasoning tokens are recorded in a separate
  `reasoning_tokens` column (they are also included in `output_tokens`).
- **Confidence intervals:** 95% Wilson score intervals. If two techniques' intervals overlap heavily, the difference may be sampling noise.
- **Error tags:** a rule-based tagger marks `no answer`, `format/parse failure`, and `calculation mistake` (it re-checks arithmetic like `12 * 4 = 46`). Everything else is `unclear (needs manual)`, to be labelled by hand.

## Limitations

- One dataset (GSM8K, arithmetic word problems); results may not transfer to other tasks.
- Two models from one model family (gpt-oss), served by one provider.
- Both are reasoning models with built-in hidden thinking, so even "zero-shot" is not
  truly reasoning-free; this likely shrinks the gap between techniques.
- GSM8K contains incorrect or ambiguous items (q1309 wrong label, q255 ambiguous wording),
  which lowers every technique's measured accuracy equally.
- Ceiling effect: accuracy is ~96% everywhere, so a 150-question sample can't detect
  differences smaller than about ±4–5 points. A harder dataset would separate techniques better.
- One prompt template per technique and one random seed; temperature 0 on Groq is close to,
  but not perfectly, deterministic.
- GSM8K is public and may be in the models' training data (contamination).
- Results depend on the exact prompt wording; we test one template per technique.
- The error tagger is heuristic; manual labels are more reliable.
