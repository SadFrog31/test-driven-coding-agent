# Draft: live retry study on unseen tasks

**Status: draft, not frozen. No inference has run under this plan.** Freeze
it in its own commit, together with every task, before the first model call.
Items marked **Decide** need the owner's choice first.

## Question

On bugs the model and prompt designer have not seen, does allowing up to
three attempts produce more independently accepted repairs than one attempt,
without new regressions? The [earlier live run](../evidence/live/RESULTS.md)
could not answer this: all three known tasks passed on the first edit.

## Tasks

- 12 new single-file tasks in the existing format: `tasks/<name>/`
  (`solution.py`, `test_public.py`), `acceptance/<name>.json` and a Docker
  test proving the buggy original fails acceptance and a correct control
  passes. Keep the current 16 KiB, LF and single-function limits.
- Mix bug types so one attempt is not always enough: boundary conditions,
  wrong operator, missing case, wrong return type, state or ordering, and
  some needing two separate edits (see the edit limit below).
- Split before any model call: **4 development tasks** (used to check the
  harness and prompt) and **8 held-out tasks** (scored once).
- **Decide:** who writes the held-out tasks. Best: someone who does not see
  the prompt or development results. Alternative: adapt bugs from a licensed
  public set such as QuixBugs (MIT), disclosing that public benchmarks may
  appear in model training data.
- Existing tasks, acceptance/v1, evidence and RESULTS.md stay unchanged.

## Arms and repeats

- Arms: attempt cap 1 and 3 from the same snapshot, as in `--compare`.
- Model: the pinned qwen3.5:9b digest, Windows loopback, same prompt hash.
- Repeats: temperature 0 with seed 42 is deterministic, so repeats need
  sampling. **Decide:** temperature 0.2 with seeds 1–5, plus one temperature
  0 run for comparison with the earlier evidence.
- Budget per arm per task: 768 generated tokens, 180 s per model call, 10 s
  per test run (current defaults).
- Size: 8 held-out tasks x 5 seeds = 40 paired runs.

## Metrics (all from report.json)

- Primary: accepted repairs per arm, with Wilson 95% intervals.
- Paired: runs where only the 3-attempt arm succeeds (b) versus only the
  1-attempt arm (c). Exact McNemar test on b and c.
- Secondary: attempts used, stop reasons, invalid edits, lost public passes,
  public-pass-but-acceptance-fail cases, prompt and generated tokens, time.
- Report every run, including provider errors and timeouts. No reruns.

## Decision rule

- Claim "retries help on these tasks" only if b > c and the exact two-sided
  McNemar p < 0.05. Otherwise report "no evidence of a retry benefit".
- Any paired regression (c > 0) is listed individually whatever the result.
- 40 pairs detect only large effects. State the intervals and do not
  generalize beyond these tasks, this model and these settings.

## Code changes needed before freezing

1. A `--seed` (and `--temperature`) option recorded in report.json, with the
   current values as defaults so earlier commands still reproduce.
2. A task list option or manifest so held-out tasks run only in the frozen
   command. `TASKS` is currently hard-coded in `agent/__main__.py`.
3. Optional: up to two replacements per attempt, if multi-edit bugs are
   included. Record it in the prompt hash and say older evidence used one.
4. A small aggregation script over several report.json files producing the
   metrics above, tested on scripted reports first.

## Procedure

1. Implement and test the code changes with scripted providers only.
2. Write all 12 tasks with Docker acceptance tests. Run `scripts/ci`.
3. Run the development tasks live and fix harness problems only. Do not
   change the prompt in response to model behaviour on held-out tasks.
4. Commit this plan as frozen (remove "draft"), with task and acceptance
   hashes, the model digest, seeds and the exact command.
5. Run the held-out command once per seed. Save raw reports under a new
   `evidence/` folder. Write results, including negative ones.

Estimated runtime from earlier warm calls (about 2–3 s per model call and
2.5 s per Docker test run): roughly 10–20 minutes for the held-out runs on
the local RTX 3060, plus model loading. Local inference has no provider cost.
