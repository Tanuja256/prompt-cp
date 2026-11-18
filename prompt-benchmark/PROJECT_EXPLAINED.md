# Prompt Technique Benchmark: Project Explained

A plain-language guide to what this project is, how it works, and what it found.
Read it top to bottom, or use **Section 9** as a script for presenting it.

---

## 1. The project in one sentence

> We ask two AI models the same 150 math word problems in four different ways,
> and measure whether *how we ask* changes how often they get the right answer,
> and how much each style costs.

---

## 2. The question behind it

When people use large language models (LLMs) such as ChatGPT, they often hear tips like:

- "Give the model some examples first" (**few-shot prompting**)
- "Tell it to think step by step" (**chain-of-thought prompting**)

Research papers from 2022 showed these tricks gave big accuracy gains on math problems.
But those tricks also make prompts and answers **longer**, and longer means **slower and more
expensive**.

So this project asks:

1. Do these prompting techniques still improve accuracy on today's models?
2. Is any gain worth the extra cost (tokens and time)?
3. Does the answer differ between a smaller and a larger model?

---

## 3. Key terms (explain these first)

| Term | Plain meaning |
|---|---|
| **LLM** | A large language model: an AI that reads text and writes text back. |
| **Prompt** | The text we send to the model: the instructions plus the question. |
| **Token** | A small piece of text (about ¾ of a word). APIs charge per token, so tokens ≈ cost. |
| **GSM8K** | A public dataset of about 8,500 grade-school math word problems, each with the correct answer. A standard test for LLM reasoning. |
| **Zero-shot** | Just ask the question. No examples, no "show your work". |
| **Few-shot** | Show the model 5 solved examples (question + answer), then ask the new question. |
| **Chain-of-thought (CoT)** | Ask the model to "think step by step" and show its reasoning before answering. |
| **Few-shot CoT** | Show 5 solved examples *with their step-by-step working*, then ask. |
| **Reasoning model** | A newer kind of model that "thinks" privately (hidden tokens) before it replies. Both models used here are reasoning models. |
| **Confidence interval (CI)** | A range that says "the true accuracy is probably somewhere in here". If two ranges overlap a lot, the difference between them may just be luck. |

---

## 4. What was tested

| Setting | Value |
|---|---|
| Dataset | 150 questions randomly sampled from the GSM8K **test** split (fixed seed 42, so always the same 150) |
| Models | `openai/gpt-oss-20b` (smaller, 20B parameters) and `openai/gpt-oss-120b` (larger, 120B parameters), both run through the Groq API |
| Techniques | zero-shot, few-shot, chain-of-thought, few-shot chain-of-thought |
| Total API calls | 150 questions × 4 techniques × 2 models = **1,200** |
| Temperature | 0 (the model gives its most likely answer, so runs are close to repeatable) |
| Measured | Accuracy (with 95% CI), input tokens, output tokens, hidden reasoning tokens, response time, how often the answer couldn't be read, and why answers were wrong |

---

## 5. How it works, step by step

```
 ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
 │ 1. Load data │──►│ 2. Build the │──►│ 3. Ask the   │──►│ 4. Read the  │──►│ 5. Save one  │
 │  150 test Qs │   │    prompt    │   │    model     │   │    answer &  │   │  row to CSV  │
 │  5 examples  │   │ (4 styles)   │   │  (Groq API)  │   │   grade it   │   │              │
 └──────────────┘   └──────────────┘   └──────────────┘   └──────────────┘   └──────┬───────┘
                                                                                     │ ×1,200
                                                                                     ▼
                                                                         ┌─────────────────────┐
                                                                         │ 6. Analyse: tables, │
                                                                         │ charts, error tags  │
                                                                         └─────────────────────┘
```

### Step 1: Load the data ([data_loader.py](data_loader.py))
- Downloads GSM8K.
- Picks 150 questions from the **test** split using a fixed random seed.
- Picks 5 solved examples from the **train** split for the few-shot prompts.
  Using a *different* split means no test question can accidentally appear as an example
  (this is called avoiding **data leakage**).
- GSM8K stores the correct answer after `####`; the loader pulls that number out.

### Step 2: Build the prompt ([prompts.py](prompts.py))
One small function per technique. Every prompt ends with the same rule:
**reply with `Final answer: <number>`**. That shared ending means one answer reader works for
every technique.

### Step 3: Ask the model ([llm_client.py](llm_client.py))
- Sends the prompt to Groq and gets back the text, token counts and time taken.
- If the API is busy or rate-limited, it waits and retries (2s, 4s, 8s, …).
- This is the **only** file that knows about Groq. To switch to another provider you'd only
  rewrite this file.

### Step 4: Read and grade the answer ([parser.py](parser.py))
- Finds the last `Final answer: …` in the reply and pulls out the number.
- Copes with messy formats: `**Final answer:** $1,234.50`, `Final answer is 7`,
  `\boxed{42}`, etc. There are 27 tests for these cases in [tests/test_parser.py](tests/test_parser.py).
- Compares it to the correct answer as numbers (so `18` and `18.0` match).
- If no answer can be found, it's marked as a **parse failure**.

### Step 5: Save results ([run_experiment.py](run_experiment.py))
- Loops over every model × technique × question and writes one row per call to
  `results/raw_results.csv`.
- Saves every 10 rows. If the run crashes or is stopped, running it again **skips what's
  already done** and continues.
- `--quick` mode runs only 10 questions as a cheap smoke test first.

### Step 6: Analyse ([analyze.py](analyze.py))
Turns the raw CSV into:
- an accuracy table, with 95% Wilson confidence intervals
- a cost table (tokens and time)
- two charts (accuracy bars, and accuracy vs. output tokens)
- a parse-failure table
- an error-analysis sheet: 20 wrong answers per model, auto-tagged as *no answer*,
  *format failure*, *calculation mistake* (it re-checks sums like `12 * 4 = 46`), or
  *unclear*, with a column for tagging by hand (kept when the analysis is re-run).
- a **paired significance test** (McNemar) for every pair of techniques. Because every technique
  answered the same questions, it compares only the questions where two techniques disagreed.
- **lenient accuracy**: the score if a bare number is accepted when the model forgot the
  `Final answer:` line. This separates formatting slips from maths mistakes.

### The app ([app.py](app.py))
A Streamlit web app (`streamlit run app.py`) with five pages:
- **Overview:** headline numbers and findings.
- **Compare techniques:** one question through all four techniques side by side, showing
  answer, ✅/❌, tokens and cost. It uses saved benchmark answers (instant, no API key needed) or
  runs live, including on your own question, with a switch for how hard the model "thinks".
- **Results:** interactive charts and tables.
- **Questions:** all 150 questions with a ✅/❌ grid; click one to read every answer.
- **Error analysis:** read the wrong answers and tag why they went wrong.

---

## 6. One question traced through all four techniques

**Question:** *"A robe takes 2 bolts of blue fiber and half that much white fiber. How many bolts
in total does it take?"* Correct answer: **3**. Model: gpt-oss-120b.

| Technique | What the prompt adds | Model's visible reply | Input tokens | Output tokens | Correct? |
|---|---|---|---|---|---|
| Zero-shot | nothing | `Final answer: 3` | 128 | 40 | ✅ |
| Few-shot | 5 solved examples | `Final answer: 3` | 437 | 44 | ✅ |
| CoT | "think step by step" | "2 blue… half is 1 white… 2 + 1 = 3. Final answer: 3" | 140 | 100 | ✅ |
| Few-shot CoT | 5 examples with working | similar step-by-step reply | 744 | 99 | ✅ |

Same answer every time, but few-shot CoT used **about 6× the input tokens** of zero-shot.
That pattern is what the whole experiment found, at scale.

---

## 7. Results

**Accuracy (with 95% confidence interval)**

| Technique | gpt-oss-20b (small) | gpt-oss-120b (large) |
|---|---|---|
| Zero-shot | **96.7%** [92.4–98.6] | **96.7%** [92.4–98.6] |
| Few-shot | 96.0% [91.5–98.2] | **96.7%** [92.4–98.6] |
| CoT | 94.7% [89.8–97.3] | **96.7%** [92.4–98.6] |
| Few-shot CoT | 95.3% [90.7–97.7] | 96.0% [91.5–98.2] |

**Average cost per question**

| Technique | Input tokens | Output tokens (20b / 120b) | Time in seconds (20b / 120b) |
|---|---|---|---|
| Zero-shot | 160 | 71 / 78 | 2.2 / 2.2 |
| Few-shot | 469 | 78 / 90 | 2.7 / 2.8 |
| CoT | 172 | 84 / 205 | 2.1 / 3.0 |
| Few-shot CoT | 776 | 106 / 196 | 3.6 / 4.7 |

Charts: [results/accuracy_bar_chart.png](results/accuracy_bar_chart.png) and
[results/accuracy_vs_tokens.png](results/accuracy_vs_tokens.png).

### The five main findings

1. **No technique beat simply asking (zero-shot).** All eight results are within 2 percentage
   points, and every confidence interval overlaps, so none of the differences is meaningful.
2. **Fancier prompts cost more for no gain.** Few-shot CoT used ~4.9× the input tokens of
   zero-shot; CoT on the large model used ~2.6× the output tokens. Accuracy was equal or lower.
3. **Why: these models already think on their own.** gpt-oss models produce ~55–75 hidden
   reasoning tokens per question before answering, even on "low" effort. So a zero-shot prompt
   already gets chain-of-thought for free. The big gains in older papers came from models that
   answered instantly without thinking.
4. **The small model sometimes ignores the format.** All 3 parse failures came from gpt-oss-20b
   (it replied with a bare number). All 3 of those numbers were actually right, so part of its
   small CoT dip is formatting, not math.
5. **Some "wrong" answers are the dataset's fault.** Two questions were wrong in all 8 runs:
   q1309 has an incorrect answer key (true total 2180, key says 2280) and q255 contradicts itself
   ("ten stalls", later "twenty stalls"). That alone caps measured accuracy at about 98.7%.

**Takeaway:** with modern reasoning models, classic prompting tricks may no longer pay for
themselves on easy math. Keep the prompt simple and spend the tokens elsewhere.

---

## 8. How fair is the test? (method and limitations)

**What makes it fair**
- Every model and technique sees the exact same 150 questions and the same 5 examples.
- Examples come from the train split, questions from the test split (no leakage).
- Temperature 0 and a fixed token limit (1,024) for every call.
- Confidence intervals show which differences could just be luck.
- The answer parser and error tagger have automated tests.

**What limits it**
- One dataset (arithmetic word problems); results may not hold for other tasks.
- Two models from the same family, from one provider.
- Both are reasoning models, so "zero-shot" still includes hidden thinking.
- **Ceiling effect:** everything scores ~96%, so 150 questions can't detect differences smaller
  than about ±4–5 points. A harder dataset would separate the techniques better.
- One prompt wording per technique; a different wording might score differently.
- GSM8K is public, so the models may have seen it during training.

---

## 9. How to present it (suggested 10-minute flow)

| # | Time | What to say | What to show |
|---|---|---|---|
| 1 | 1 min | The question: "Does the way you ask an AI change its accuracy, and is it worth the cost?" | Section 2 |
| 2 | 1 min | Define zero-shot, few-shot, CoT, tokens | Section 3 table |
| 3 | 1 min | The setup: 150 problems × 4 styles × 2 models = 1,200 calls | Section 4 |
| 4 | 2 min | The pipeline, one step per file | Section 5 diagram |
| 5 | 1 min | The robe example: same answer, 6× the tokens | Section 6 |
| 6 | 2 min | Results and the bar chart; point out the overlapping error bars | Section 7 + chart |
| 7 | 1 min | The "why": reasoning models already think | Finding 3 |
| 8 | 1 min | Limitations and what you'd do next | Section 8 |

**Live demo (optional):** run `streamlit run app.py`, then:
1. **Compare techniques**, saved mode, question q1 (the robe): four identical answers, very
   different token bars. Works with no internet or API key.
2. Switch to **Run live now** and set reasoning effort to **high**: the hidden-token count
   jumps, showing that the model's own thinking does the work.
3. **Questions → Wrong everywhere → q1309**: the model is right, and the answer key is wrong.

### Questions you may be asked

- **"So is chain-of-thought useless?"** No. It helped a lot on older models that answered
  instantly. These models already reason internally, so asking again adds little.
  On harder problems or non-reasoning models, it may still help.
- **"Is 150 questions enough?"** Enough to show that no technique is *dramatically* better.
  Not enough to detect a 1–2 point difference. That's what the confidence intervals tell you.
- **"Why temperature 0?"** So the model gives its single most likely answer, making the
  comparison about the prompt and not about randomness.
- **"Why two models?"** To see if model size changes the picture. The small one was slightly
  more sensitive to prompt style, mostly through formatting slips.
- **"How do you know an answer is correct?"** The parser pulls the number after
  `Final answer:` and compares it numerically to the dataset's answer key.
- **"What would you do next?"** Use a harder dataset (to escape the ~96% ceiling), add
  non-reasoning models, try several wordings per technique, and run self-consistency
  (already built in: set `USE_SELF_CONSISTENCY = True` in [config.py](config.py)).

---

## 10. File map

| File | Role |
|---|---|
| [config.py](config.py) | Every setting in one place (models, number of questions, seed, temperature, paths) |
| [data_loader.py](data_loader.py) | Loads GSM8K, samples questions, picks few-shot examples |
| [prompts.py](prompts.py) | The four prompt templates |
| [llm_client.py](llm_client.py) | Calls the Groq API, with retries; records tokens and time |
| [parser.py](parser.py) | Extracts and compares the final numeric answer |
| [run_experiment.py](run_experiment.py) | Runs all 1,200 calls; resumable |
| [analyze.py](analyze.py) | Builds tables, charts, confidence intervals, error analysis |
| [app.py](app.py), [views/](views/), [ui/](ui/) | The Streamlit app: pages, and shared data/chart/card helpers |
| [tests/](tests/) | Tests for the parser and the arithmetic checker |
| [results/](results/) | All output CSVs and charts |
| [README.md](README.md) | Technical setup and run instructions |

**To reproduce:**
```bash
pip install -r requirements.txt
# put GROQ_API_KEY=... in a .env file (see .env.example)
python -m pytest tests -v
python run_experiment.py --quick && python analyze.py --quick   # 10-question check
python run_experiment.py && python analyze.py                   # full run
```
