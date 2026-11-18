# Demo Script: Prompt Technique Benchmark

Target time: **about 8 minutes**, plus questions.
Every number here comes from `results/raw_results.csv` and the `analyze.py` outputs (checked on 18 Nov 2026).
If you re-run the experiment, re-check the numbers (see the end).

---

## 0. Quick facts sheet (keep this page next to you)

**Setup:** 150 GSM8K test questions × 2 models × 4 techniques = **1,200 calls**. All 1,200 rows are saved.
Temperature 0, reasoning effort "low", max 1,024 tokens. **0 replies were cut off** by the token limit.

### Accuracy (correct out of 150, with 95% Wilson confidence interval)

| Technique | gpt-oss-20b | gpt-oss-120b |
|---|---|---|
| Zero-shot | **96.7%** (145) [92.4–98.6] | **96.7%** (145) [92.4–98.6] |
| Few-shot | 96.0% (144) [91.5–98.2] | **96.7%** (145) [92.4–98.6] |
| Chain-of-thought (CoT) | 94.7% (142) [89.8–97.3] | **96.7%** (145) [92.4–98.6] |
| Few-shot CoT | 95.3% (143) [90.7–97.7] | 96.0% (144) [91.5–98.2] |

- **Best technique:** 20b → zero-shot (96.7%). 120b → a three-way tie: zero-shot, few-shot and CoT (96.7%).
- **Biggest gain over zero-shot:** none. No technique beat zero-shot on either model.
  Closest: 20b few-shot (−0.7 points); 120b CoT and few-shot (±0.0 points).
- **Gap between best and worst:** 2.0 points (96.7% vs 94.7%).
- **Significance (exact McNemar test, paired):** **0 of 12** technique pairs differ significantly.
  The smallest p-value is **0.25** (20b zero-shot vs CoT: zero-shot alone was right on 3 questions, CoT alone on 0).

### Cost: averages per question

| Technique | Input tokens | Output tokens (20b / 120b) | Hidden reasoning tokens (20b / 120b) | Latency in seconds (20b / 120b) |
|---|---|---|---|---|
| Zero-shot | 160 | 71 / 78 | 57 / 64 | 2.20 / 2.24 |
| Few-shot | 469 | 78 / 90 | 64 / 76 | 2.66 / 2.79 |
| CoT | 172 | 84 / 205 | 57 / 70 | 2.09 / 2.96 |
| Few-shot CoT | 776 | 106 / 196 | 74 / 65 | 3.58 / 4.65 |

- Few-shot CoT sends **4.9×** the input tokens of zero-shot (776 vs 160).
- CoT on the 120b model writes **2.6×** the output tokens of zero-shot (205 vs 78).
- On 120b, few-shot CoT is about **2.1× slower** than zero-shot (4.65s vs 2.24s).
- Output tokens **include** the hidden reasoning tokens.

### Parse failures (no readable "Final answer:" line)

- 20b CoT: **1.3%** (2 of 150). 20b few-shot CoT: **0.7%** (1 of 150). Every other cell: **0%**.
- All 3 replies were a bare number, and **all 3 numbers were correct** (q432 → "30", q865 → "23", q283 → "68").
- **Lenient accuracy** (bare numbers accepted): 20b CoT goes **94.7% → 96.0%**, and 20b few-shot CoT **95.3% → 96.0%**.

### Did the model actually "think step by step"? (important, see Section i)

Share of replies that were **only** the answer line, with no visible working:

| | Zero-shot | Few-shot | CoT | Few-shot CoT |
|---|---|---|---|---|
| gpt-oss-20b | 98% | 100% | **66%** | **77%** |
| gpt-oss-120b | 99% | 100% | **0%** | **0%** |

So the **20b model mostly ignored the "step by step" instruction**. The 120b model always followed it.

### Wrong answers

- Wrong answers per technique: 20b = 5 / 6 / 8 / 7. 120b = 5 / 5 / 5 / 6 (zero / few / CoT / few-CoT). **47 total.**
- **Wrong in all 8 runs:** q255 (ambiguous question) and q1309 (wrong answer key).
- Error-analysis sample: **40** wrong answers. Auto tags: 37 *unclear (needs manual)*, 2 *format/parse failure*,
  1 *calculation mistake* (that one is a false alarm, see Section j).

### Tests

**61 tests pass** (`python -m pytest tests -q`):
- `test_parser.py`: 29 (27 tricky answer formats + 2 helper tests)
- `test_error_tagger.py`: 3
- `test_analysis.py`: 21
- `test_app.py`: 8

---

## 1. Before-the-demo checklist

### The day before
- [ ] `cd prompt-benchmark`, then run `python -m pytest tests -q`. It must say **61 passed**.
- [ ] Run `python analyze.py`. It refreshes every table and chart in `results/` without any API calls.
- [ ] Do a **full rehearsal** with a timer. Aim for 8 minutes.
- [ ] **Save backup screenshots** into a folder like `demo_backup/`:
  1. Overview page (headline numbers)
  2. Compare page, saved mode, **q1039**, gpt-oss-20b only: zero-shot card says *Wrong · expected 160*, few-shot says *Correct*
  3. Compare page, saved mode, **q1266**, gpt-oss-20b only: the token chart (CoT bar is much longer)
  4. Results → Accuracy tab (bar chart with error bars)
  5. Results → Cost & speed tab (scatter chart)
  6. Results → Significance tab ("0 of 12")
  7. Questions page, filter **Wrong everywhere**, q1309 opened
  8. The terminal showing `61 passed`
- [ ] Also keep these as backup: `results/accuracy_bar_chart.png` and `results/accuracy_vs_tokens.png` (made by analyze.py).

### 30 minutes before
- [ ] Check the internet. Have a **phone hotspot** ready.
- [ ] Check your Groq usage at **console.groq.com** (Settings → Limits / Usage). I could not see your limits from here, so look at the real numbers.
  The live demo costs very little. Running q1039 on gpt-oss-20b is 4 calls: **1,573 input + 259 output = 1,832 tokens** (from your saved run).
  Running both models doubles the calls (8).
- [ ] **Rate-limit safety:**
  - Do **not** re-run the full experiment on demo day. 1,200 calls could use up your daily limit.
  - In the live demo, select **only gpt-oss-20b** (half the calls).
  - Optional warm-up: run the live demo once before the teacher arrives and **leave the app running**. The app remembers live answers for the same question and settings, so clicking Run again is instant and makes no new API call. If you do this, say so honestly if asked ("this one is from my warm-up run").
- [ ] Start the app from the `prompt-benchmark` folder:
  ```
  cd prompt-benchmark
  python -m streamlit run app.py
  ```
  (Use `python -m streamlit`, not plain `streamlit`. Python's Scripts folder is not on your Windows PATH.)
- [ ] In the app sidebar, check that it says **"Live API: key found"**. It never shows the key itself.

### Tabs to keep open
- Browser: the app (Overview page).
- VS Code: `prompts.py`, `README.md` (scrolled to the diagram), `parser.py`, `run_experiment.py`, `analyze.py`.
- A terminal in `prompt-benchmark/`.

### Secrets: never on screen
- **Do not open `.env`.** It holds your API key. Close it if it's open in a VS Code tab.
- Don't type `cat .env`, `echo $GROQ_API_KEY` or `Get-Content .env` in the terminal.
- `config.py` and `.env.example` are **safe**: they have no real key. The key lives only in `.env`, which git ignores.
- When the app starts, the terminal shows your network IP address. Minimise the terminal or clear it before sharing your screen.

---

## 2. The spoken script (about 8 minutes)

### a. Opening and the problem (0:30)

**[SAY]**
"Good morning. My project is called Prompt Technique Benchmark.
When people use AI models, they hear tips like 'give it examples' or 'tell it to think step by step'.
Those tips make prompts longer, and longer prompts cost more money and more time.
So my question is simple: do these tricks still make modern models more accurate? And is the extra cost worth it?
I tested this with 1,200 real API calls, and every answer was checked automatically."

**[DO]** Show the app's **Overview** page.

**[WHY]** It sets the one question the whole project answers: accuracy versus cost.

---

### b. Dataset and why GSM8K (0:30)

**[SAY]**
"I used GSM8K. It's a well-known set of school-level math word problems.
I picked it because every problem has one exact number as the answer, so a program can check it. No human grading needed.
I randomly took 150 questions from the **test** part, using a fixed seed of 42, so I get the same 150 every time.
For the few-shot examples, I took 5 solved problems from the **train** part.
That way, a test question can never show up as an example inside a prompt. This is called avoiding data leakage."

**[DO]** Open `data_loader.py` briefly. Point at `split="test"` in `load_test_questions` and `split="train"` in `load_few_shot_pool`.

**[WHY]** Auto-checkable answers make 1,200 calls possible. The train/test split keeps the test fair.

---

### c. The 4 techniques (0:50)

**[DO]** Open `prompts.py`.

**[SAY]**
"Here are my four prompts. They all end the same way: the model must write 'Final answer:' and a number. So one checker works for all four."

1. **Zero-shot.**
   **[SAY]** "Zero-shot just asks. No examples. I even say, 'Do not show any working.'"
   The real text:
   > Solve the following math word problem.
   > Reply ONLY with a single line of the form "Final answer: \<number\>". Do not show any working.
   > Question: …

2. **Few-shot.**
   **[SAY]** "Few-shot shows 5 solved examples first, but only the question and the final answer. No working."
   > Solve the math word problem. Here are some solved examples.
   > Question: … Final answer: … (×5)
   > Now solve this one. Reply ONLY with "Final answer: \<number\>".

3. **Chain-of-thought.**
   **[SAY]** "Chain-of-thought adds one line: 'Let's think step by step.' So the model should show its working."
   > Solve the following math word problem. Let's think step by step, showing your reasoning.
   > End your response with a line of the form "Final answer: \<number\>" (just the number, no units).

4. **Few-shot chain-of-thought.**
   **[SAY]** "The last one combines both: 5 examples **with** full step-by-step working, then the new question."
   > Solve the math word problem step by step, like the examples.
   > Question: … Answer: \<full worked solution\> … Final answer: … (×5)

**[SAY]** "So, two ideas: do you show examples, and do you ask for reasoning. Two times two gives four techniques."

**[WHY]** The 2×2 design separates the effect of examples from the effect of reasoning.

---

### d. The 2 models and why two (0:15)

**[SAY]**
"I used two models from the same family, gpt-oss-20b and gpt-oss-120b, through Groq's free API.
One is small and one is about six times bigger. I wanted to see if prompt style matters more for a small model."

**[WHY]** Same family and provider, so the main difference is size.

---

### e. How the pipeline works (0:50)

**[DO]** Show this diagram from `README.md`:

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

**[SAY]** (one line per file)
- "`data_loader.py` loads GSM8K and picks the 150 questions and the 5 examples."
- "`prompts.py` builds the four prompts."
- "`llm_client.py` is the only file that talks to Groq. It records tokens and time, and retries if the API is busy."
- "`parser.py` finds the number after 'Final answer' and compares it with the correct answer."
- "`run_experiment.py` runs all 1,200 combinations and saves each one as a row in a CSV file."
- "`analyze.py` turns that CSV into tables, charts, significance tests and an error sheet."
- "And `app.py` is the web app I'm showing you now."

**[WHY]** One job per file. To switch AI provider, only `llm_client.py` changes.

---

### f. Fairness decisions (0:25)

**[SAY]**
"I made a few choices to keep it fair.
Every model and technique gets the **same 150 questions** and the **same 5 examples**, because of the fixed seed.
**Temperature is 0**, so the model gives its most likely answer, not a random one.
Every prompt asks for the **same answer format**, so the checker treats them equally.
The run is **resumable**: it saves every 10 rows, and if it crashes, it skips what's already done.
And if Groq says 'too many requests', it **waits and retries**: 2 seconds, then 4, then 8, and so on. That's called exponential backoff."

**[DO]** Optional: show `config.py` (safe, no key). Point at `SEED = 42`, `TEMPERATURE = 0.0`, `MAX_RETRIES = 6`.

**[WHY]** Without these, a difference could come from luck or setup instead of the prompt.

---

### g. LIVE DEMO in the app (1:20)

> **Heads-up: the app works differently from a "pick one technique" demo.** The Compare page runs **all four techniques at once** and shows them side by side. You don't choose a technique; you choose the question and the model.
>
> **Why not "zero-shot wrong, CoT right"?** That never happened in your data, for either model. The best real example is **q1039 on gpt-oss-20b**: zero-shot and CoT both said **80** (wrong), while few-shot and few-shot CoT said **160** (right).

**Step 1: saved answers (guaranteed to work)**

**[DO]**
1. Click **Compare techniques** in the left menu.
2. Under **Question**, keep **Benchmark question** selected.
3. Click the **Pick a question** box, type `1039`, and choose *q1039 · Jim is making a comforter…*
4. Under **Answers from**, keep **Saved benchmark run** selected.
5. Under **Models**, click **gpt-oss-120b** to turn it off, so only **gpt-oss-20b** is selected.

**What you will see (gpt-oss-20b):**

| Card | Answer | Badge | Tokens (in / out) |
|---|---|---|---|
| Zero-shot | 80 | Wrong · expected 160 | 159 / 42 |
| Few-shot | 160 | Correct | 468 / 81 |
| Chain-of-thought | 80 | Wrong · expected 160 | 171 / 52 |
| Few-shot CoT | 160 | Correct | 775 / 84 |

**[SAY]**
"This question says Jim needs **two** pieces of fabric. Each piece is 8 by 10, so 80 square feet, and two pieces make 160.
With zero-shot, the small model answered 80. It forgot the word 'two'.
Chain-of-thought also said 80. Look at its response: it just says 'Jim needs 80 square feet'. It didn't really show any steps.
But both techniques **with examples** got 160.
So on this one question, examples helped. But it's only one question, and on the full 150 it evens out. I'll show that next."

**[DO]** Point at the red *Wrong* badges, then the green *Correct* ones. Open **Response** on the CoT card to show the one-line answer.

**Step 2: run it live (optional, about 3 seconds)**

**[DO]**
1. Under **Answers from**, click **Run live now**.
2. Keep **Reasoning effort** on **low** (same as the benchmark).
3. Click **Run 4 calls**.

**[SAY]**
"Now it's calling Groq for real, all four in parallel."

**What to expect:** most likely the same pattern (80, 160, 80, 160). **But be careful:** this question is a borderline case, and Groq at temperature 0 is close to, but not perfectly, deterministic. If the live answers differ, say:
"See, this one is on the edge. That's exactly why I don't trust a single question, and why I ran 150 of them and used confidence intervals."

In live mode, each card also has a **Hidden reasoning** expander. Open one and say:
"This is the model's private thinking. It happens even in zero-shot."

**Step 3 (if time): show the length difference**

**[DO]** Switch back to **Saved benchmark run** and pick **q1266** (*The Kennel house keeps 3 German Shepherds…*). Scroll to **Where the tokens go**.

**[SAY]**
"Here all four techniques got 147, which is right. But CoT wrote 198 output tokens and zero-shot wrote 57. Same answer, more than three times the output."

**[WHY]** It shows the core idea on real data: the prompt changes the cost a lot, but usually not the answer.

---

### h. Results walkthrough (0:55)

**[DO]** Click **Results**. Stay on the **Accuracy** tab.

**Accuracy bar chart with error bars**

**[SAY]**
"Each bar is one technique on one model. They're all between 94.7% and 96.7%.
The thin black lines are error bars, a 95% confidence interval. In plain words: if I tested on a different 150 questions, the score would probably land somewhere inside that line.
Notice that **all the lines overlap a lot**. That means none of these differences is clearly real."

**[DO]** Turn on **Zoom in on the top of the scale** so the error bars are easy to see. Say: "I'm zooming in, which makes small gaps look bigger."

**Teacher should notice:** every error bar overlaps every other one.

**[DO]** Click the **Significance** tab.

**[SAY]** "I also ran a paired test called McNemar's test. It found 0 of 12 pairs significant. The smallest p-value was 0.25, which is far from 0.05."

**Accuracy vs tokens chart**

**[DO]** Click the **Cost & speed** tab.

**[SAY]**
"This chart shows cost against accuracy. Further right means more output tokens. Higher means more accurate.
If spending more tokens bought more accuracy, the points would climb to the right. They don't. They stay flat."

**Teacher should notice:** the 120b CoT and few-shot CoT points are far to the right (about 200 tokens) but no higher.

**Parse failure rate**

**[DO]** Click the **Parse failures** tab.

**[SAY]**
"Only 3 replies out of 1,200 broke the answer format, all from the small model.
And all 3 were the correct number, just without the 'Final answer' label.
If I count them, the small model's CoT score goes from 94.7 to 96.0. So part of its small drop was formatting, not maths."

**[WHY]** Accuracy alone isn't enough. You need uncertainty, cost and format errors too.

---

### i. Honest interpretation (0:30)

**[SAY]**
"So my honest finding: **prompting tricks didn't improve accuracy here.** The scores are close, the confidence intervals overlap, and the statistical test agrees.
I think the reason is that gpt-oss models are reasoning models. They think privately before answering, about 57 to 76 hidden tokens per question, even on 'low' effort.
So even my zero-shot prompt already gets step-by-step thinking for free.
One more thing I found: the small model mostly **ignored** my 'think step by step' instruction. In CoT mode, 66% of its replies were just the final answer line. The big model followed it every time.
The old papers that showed big gains from CoT used models that answered instantly without thinking. That's different from these."

**[WHY]** A "no difference" result is still a real result, if you can show it's not just noise.

---

### j. Error analysis (0:35)

**[DO]** Click **Error analysis**.

**[SAY]**
"For the wrong answers, I wrote a simple rule-based tagger. It checks three things in order.
One: is there no number, or was the reply cut off? Then it's 'no answer'.
Two: is the format broken? Then it's 'format failure'.
Three: it finds sums written like '12 times 4 equals 46' and recalculates them. If the maths is wrong, it's a 'calculation mistake'.
Anything else is 'unclear' and needs a human."

**Real wrong answers to mention (use the Questions page; type part of the question into the search box):**
- **q781 (pizzas)**, 20b: "64 dollars for four pizzas, two cost 30." The answer is 17. The small model said **2** with all four techniques. The big model got 17 every time.
- **q539 (tip)**, 20b: the answer is 35. Zero-shot and few-shot CoT said 35, few-shot said **60**, CoT said **40**. Same question, three different answers.

**The label mistake:**

**[DO]** Click **Questions** → **Wrong everywhere** → tick the row for **q1309**.

**[SAY]**
"This question was wrong in all 8 runs. So I checked it by hand.
Kim raises 750, Alexandra 430, Maryam 700 and Sarah 300. That adds up to **2,180**. Every run said 2,180.
But the dataset's answer key says **2,280**. So the dataset is wrong here, not the model.
Question 255 is also wrong in all 8. It says 'ten stalls' and later 'twenty stalls', so it's ambiguous."

**Be honest about the tagger** (say only if asked, or if you show that row):
"The one 'calculation mistake' tag is actually a false alarm. It's q93, where the model wrote a chain like '40 times 1 over 1.1 equals 40 over 1.1'. My tagger reads the second expression as a final number. The model's maths was fine. It just read '10% faster' differently from the answer key."

**[WHY]** It shows I checked my data and didn't just trust the scores.

---

### k. Testing (0:15)

**[DO]** In the terminal: `python -m pytest tests -q`

**[SAY]**
"I have 61 automated tests, and all pass. 29 are for the answer parser, including 27 tricky formats like bold text, dollar signs, commas and LaTeX boxes.
There are also tests for the error tagger, the statistics, the resume logic, and that every app page loads."

> **Note:** there is **no "fake-LLM" test** in your code. The resume tests check the skip logic (`test_plan_jobs_skips_done_and_flags_stale`) and the CSV upgrade (`test_ensure_schema_upgrades_old_csv`) without calling any API, but they don't simulate a fake model. So say "resume logic tests", not "fake-LLM test". Or ask me to add one before the demo.

**[WHY]** If the parser marks a right answer as wrong, every score is wrong. The tests guard against that.

---

### l. Problems I faced (0:25)

**[SAY]** (pick 3 or 4)
- "**Hidden reasoning tokens.** These models think privately, and that thinking counts as output tokens. So I set reasoning effort to 'low' and saved those tokens in a separate column."
- "**Rate limits.** Groq sometimes said 'too many requests'. I added retries with exponential backoff and a short pause after every call."
- "**API key loading.** An old key saved in Windows kept overriding the new one. I made the `.env` file win, using `override=True`."
- "**Windows PATH.** The `streamlit` command wasn't found, because Python's Scripts folder isn't on PATH. Running `python -m streamlit` fixes it."
- "**Model retirement.** Groq retires models, so I keep the model names in one place, `config.py`, to swap them easily."
- "**Error tagger bug.** My tagger only understood `*` and `x` for multiplication. But about 19% of replies wrote maths in LaTeX, like `\times` and `\frac`. I added a step that converts LaTeX to plain maths first."

> **Check these against your memory.** The code supports each one: the `override=True` comment in `llm_client.py`, the model-retirement comment in `config.py`, the LaTeX fix in `analyze.py`, the PATH warning shown when packages were installed. But only you know the real story. For example, the LaTeX fix and the "keep manual tags" fix were made in our last session, so be ready to explain them in your own words.

**[WHY]** Shows real engineering, not just a happy path.

---

### m. Limitations and future work (0:20)

**[SAY]**
"Limitations: one dataset, only math. Two models, from one family. 150 questions per setting and only one run.
Both models reason privately, so even zero-shot isn't really 'no reasoning'.
At around 96% accuracy, there's not much room to show differences. With 150 questions, I can't detect a gap smaller than about 4 to 5 points.
And at least one answer key in GSM8K is wrong.
With more time, I'd add a harder dataset, a model that doesn't reason privately, more questions, and self-consistency. That's already in my code, just switched off in `config.py`."

**[WHY]** Knowing the limits shows you understand the result.

---

### n. Conclusion (0:20)

**[SAY]**
"To sum up: on 150 GSM8K problems, the simplest prompt, zero-shot, was as accurate as any fancier technique on both models.
The fancier prompts used up to 4.9 times more input tokens and were up to twice as slow, for no gain.
For reasoning models, prompt engineering is less about magic phrases and more about measuring cost and accuracy honestly.
Thank you."

**One-line resume summary:**
> Built an automated LLM prompt benchmark (1,200 API calls, 2 models, 4 techniques) on GSM8K. Showed that zero-shot matched few-shot and chain-of-thought (96.7% vs 94.7–96.7%, 0 of 12 differences significant) while using up to 4.9× fewer input tokens. Found a mislabelled GSM8K item. 61 automated tests.

---

## 3. Teacher Q&A

1. **Why temperature 0?**
   So the model gives its most likely answer every time. Then the only thing changing is the prompt, not randomness.

2. **Is temperature 0 fully deterministic?**
   Almost, but not perfectly, on Groq. Tiny differences on the server can still flip a borderline answer. That's one reason I use 150 questions and confidence intervals.

3. **Why confidence intervals?**
   150 questions is a sample. A score of 96.7% could be a bit higher or lower on other questions. The interval shows that range, so I don't over-read small gaps.

4. **Why Wilson and not the normal formula?**
   My accuracies are near 100%. The simple formula can give ranges above 100% or that are too narrow there. Wilson stays between 0 and 100% and is more accurate near the edges.

5. **What do the error bars mean?**
   The 95% confidence interval. If two bars overlap a lot, the difference could just be luck.

6. **Overlapping intervals isn't a proper test. Did you test properly?**
   Yes. I also ran McNemar's test. It's a paired test, because every technique answered the same questions. It only looks at questions where two techniques disagreed. 0 of 12 pairs were significant.

7. **How do you know the parser isn't marking right answers as wrong?**
   Three ways. 27 tricky-format test cases pass. I read the parse failures by hand: there were only 3, and they were bare numbers. And lenient accuracy, which accepts bare numbers, changes the 20b CoT score by just 1.3 points.

8. **Why are parse failures counted as wrong?**
   Following the format is part of the task. Real programs need a readable answer. I also report lenient accuracy, so you can see both.

9. **Why GSM8K?**
   Every answer is one number, so checking is automatic and objective. It's well known, so results are comparable. It's also the dataset where chain-of-thought first showed big gains.

10. **Why these models?**
    They're free on Groq, fast, and the same family in two sizes. So I can compare size without changing everything else.

11. **What's the difference between few-shot and CoT?**
    Few-shot shows examples of solved problems. CoT asks the model to write its reasoning. Few-shot is about showing, CoT is about thinking out loud. My fourth technique combines both.

12. **What is exponential backoff?**
    When the API says "too many requests", I wait and retry. Each time the wait doubles: 2, 4, 8, 16 seconds, plus a little random time. So I don't keep hitting a busy server.

13. **Why make it resumable?**
    1,200 calls take a while, and the internet or the API can fail. It saves every 10 rows. If it stops, I run the same command and it skips the finished rows. No wasted calls.

14. **What is data leakage?**
    When test data sneaks into the training or prompt. If a test question appeared as a few-shot example, the model would just copy the answer. I take examples from the train split and questions from the test split, so that can't happen.

15. **Why are the results so close?**
    GSM8K is fairly easy for these models, about 96%, so there's little room left. And they reason privately, so zero-shot already gets "thinking" for free.

16. **How is this prompt engineering and not just an app?**
    The app is only for showing results. The real work is the experiment: designing four controlled prompts, running them fairly, measuring accuracy and cost, and testing if the differences are real.

17. **What does each file do?**
    `data_loader` gets the data. `prompts` builds prompts. `llm_client` calls the API. `parser` checks answers. `run_experiment` runs everything. `analyze` makes tables and charts. `app` shows them.

18. **How does the error tagger work?**
    Simple rules in order: no number or cut-off reply → "no answer". Broken format → "format failure". A written sum that recalculates wrong → "calculation mistake". Anything else → "unclear", for a human.

19. **Is the tagger reliable?**
    Not fully. 37 of 40 sampled errors came out "unclear". And the one "calculation mistake" (q93) is a false alarm caused by a chained equation. Manual labels are better, so the app lets me add them.

20. **Did the models really do chain-of-thought?**
    The big model did, every time. The small one mostly didn't: 66% of its CoT replies were just the answer line. That's an interesting finding by itself. A small model doesn't always follow instructions.

21. **What's `reasoning_effort`?**
    A setting for gpt-oss models that controls how much they think privately. I used "low" so their built-in thinking stays small, and the prompt's effect stays visible.

22. **Why max tokens 1,024? Could answers be cut off?**
    1,024 includes hidden reasoning. I checked: 0 of 1,200 replies hit the limit. The longest output was 584 tokens.

23. **Were the few-shot examples the same for every question?**
    Yes. The same 5 examples, picked once with seed 42 from the train split. That keeps it fair, but a different set of 5 might change the few-shot results a little.

24. **What would you do with more time?**
    A harder dataset to escape the 96% ceiling. A non-reasoning model to see if CoT helps it. More questions. Several runs. Self-consistency, which is already in my code but switched off.

25. **What would you change?**
    Try two or three wordings per technique, because one wording might be unlucky. And label all the errors by hand.

26. **Why did q1309 fail everywhere?**
    The dataset's answer key is wrong. The true total is 2,180, and the key says 2,280. All 8 runs said 2,180.

27. **Could GSM8K be in the models' training data?**
    Possibly. It's public. That could make all scores a bit high. But it affects every technique equally, so the comparison is still fair.

28. **How much did this cost?**
    It ran on Groq's free tier. I track tokens per call. The dollar estimates in the app use prices I set in `config.py`, which I haven't checked against Groq's current price page, so I don't quote dollar figures.

29. **You use `eval()` in the error tagger. Isn't that unsafe?**
    The regex only lets through digits, dots, spaces and + − × ÷. And `eval` runs with no built-in functions. So it can only do arithmetic.

30. **What does the 'settings hash' column do?**
    Each new row saves a short fingerprint of the exact prompt and settings. If I change a prompt later, the runner notices old rows don't match and warns me. My current 1,200 rows were made before this feature, so they have no hash and are treated as done.

---

## 4. Backup plan

| Problem | What to say | What to show instead |
|---|---|---|
| **Internet fails** | "The internet is down, but my app can replay my saved results. These are the real answers from the benchmark." | The app still works in **Saved benchmark run** mode, with no internet needed. Do the q1039 demo in saved mode. Skip "Run live now". |
| **Groq rate limit** (card shows "Groq rate limit reached") | "I hit the free API's rate limit. That's exactly why my experiment has retries and is resumable. Here are the saved results for the same question." | Switch to **Saved benchmark run**. Or show screenshot 2. |
| **Live answer differs from saved** | "This question is borderline. That's why one question proves nothing, and I used 150 with confidence intervals." | The Results → Accuracy tab. |
| **Streamlit crashes or won't start** | "Let me show the same results from the files the analysis produced." | Open `results/accuracy_bar_chart.png` and `results/accuracy_vs_tokens.png`. Open `results/accuracy_with_ci.csv` and `results/significance_tests.csv` in VS Code. Or use your saved screenshots. |
| **App is slow on first load** | "It's loading 1,200 results." | Wait. First load is slower, then it's cached. |
| **Laptop issue** | Use the screenshots on your phone, and section 0 of this file. | |

To restart the app: press Ctrl+C in the terminal, then run `python -m streamlit run app.py` again from the `prompt-benchmark` folder.

---

## 5. Last-minute rehearsal tips

### 3-line cheat card

1. **Question:** do prompt tricks beat plain asking? **Answer:** no. Zero-shot 96.7% on both models. 0 of 12 differences significant. Few-shot CoT costs 4.9× the input tokens.
2. **Why:** reasoning models think privately (57–76 hidden tokens). The small model ignored "step by step" 66% of the time.
3. **Demo:** Compare → q1039 → 20b only → saved (80 / 160 / 80 / 160). Then Questions → Wrong everywhere → q1309 (the key says 2,280, the truth is 2,180).

### General tips
- Speak slowly. Pause after each number.
- If you forget a line, look at the cheat card and say the idea in your own words.
- Don't apologise for "no difference". Say it confidently: it's a real, tested result.
- Rehearse the live demo clicks 3 times, so your hands know them.

### 3-minute version

**(0:30) Problem.**
"Prompt tips like examples or 'think step by step' make prompts longer and costlier. Do they still help modern models? I tested 150 GSM8K math problems × 2 models × 4 techniques = 1,200 calls, all checked automatically."

**(0:30) Method.**
"Same 150 questions with seed 42. Few-shot examples come from the train split, so there's no leakage. Temperature 0. Every prompt ends with 'Final answer:', so one parser checks all of them."

**(0:45) Demo.**
[DO] Compare → q1039 → gpt-oss-20b only → Saved.
"Zero-shot said 80 and missed the word 'two'. Few-shot got 160. But that's one question."

**(0:45) Results.**
[DO] Results → Accuracy chart.
"Across all 150, every technique is between 94.7% and 96.7%. The error bars overlap, and McNemar's test finds 0 of 12 significant. Few-shot CoT used 4.9 times the input tokens for no gain. The reason: these models reason privately, so zero-shot already thinks."

**(0:30) Honesty and close.**
"Two questions failed everywhere. One, q1309, has a wrong answer key in the dataset. Limits: one dataset, two models, 150 questions. With more time, I'd use a harder dataset and a non-reasoning model. 61 tests pass. Thank you."

---

## Things I could not verify, or that look risky for the demo

1. **"Zero-shot wrong, CoT right" does not exist in your data**, for either model. CoT never fixed a zero-shot mistake. The live demo uses q1039 instead, where *few-shot* fixes it. Don't promise a CoT win.
2. **No fake-LLM resume test exists.** Your resume tests check the skip logic and the CSV upgrade without an API, but they don't simulate a fake model. Say "resume logic tests", or ask me to add a fake-LLM test.
3. **The only "calculation mistake" tag is a false alarm (q93).** The tagger misreads chained equations like `40 × 1/1.10 = 40/1.10`. It's a real bug. Don't present q93 as a maths error. I can fix it if you want, but then the auto-tag counts in section 0 would change.
4. **q93 may be a third ambiguous item.** The key says 36 (10% less time), and the model says 36.36 (10% more speed). Both readings are defensible. The README only mentions q1309 and q255.
5. **Live results may differ from saved ones.** q1039 is a borderline question. Do the saved view first.
6. **Hidden reasoning text only appears in live mode.** Your saved 1,200 rows were made before that column existed, so the "Hidden reasoning" expander won't appear on saved cards.
7. **I could not check your Groq limits.** Look them up at console.groq.com before the demo.
8. **Dollar costs aren't verified.** `PRICES_PER_MILLION` in `config.py` was filled in from memory. Check groq.com/pricing or don't quote dollars (the app shows "$ per question" columns).
9. **The "problems I faced" stories** (model retirement, PATH, key loading) are supported by comments and evidence in the code, but the details are yours to confirm. The LaTeX tagger fix, McNemar test, lenient accuracy and the multipage app were added in our last session, so be ready to explain them in your own words.
10. **The app's look hasn't been checked in a real browser by me.** The tests confirm every page loads with your data, but click through it yourself once.
11. **Nothing is committed to git yet.** Make a commit before demo day so you can roll back if something breaks.
12. **Timestamps:** the saved rows have no timestamp column, so you can't say exactly when the run happened from the data.
