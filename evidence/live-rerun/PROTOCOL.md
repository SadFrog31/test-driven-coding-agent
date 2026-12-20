# Live rerun protocol (written before the run)

This is a **new run**, not the frozen one in `evidence/live/` (protocol commit `8d43c10`). It never replaces that evidence.

**Why.** The frozen run graded `dedup` with the original one-case acceptance suite, which let an order-breaking fix pass. The current suite has a second, unsorted case. The earlier comparisons were not rerun after that change. This run grades the same three tasks and the same model under the current suite.

**Command** (identical flags to the frozen run), run at commit `ace6533`:

```sh
.venv/bin/python -m agent all --compare --windows --model qwen3.5:9b --digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90 --tokens 768 --test-seconds 10 --model-seconds 180
```

Windows curl to loopback Ollama, local model only, no model pull, no paid call. The runner refuses to start if the installed digest differs from the pin.

**Differences from the frozen setup** (checked with `git diff 8d43c10 HEAD` on the pinned paths):
- `acceptance/dedup.json` now has two cases (the second input is unsorted: `[3,1,2,1]`). `clamp.json`, `mean.json`, `tasks/`, `agent/loop.py`, the prompt and the generation options are unchanged.
- `agent/providers.py` gained response size and framing checks in the native HTTP request path only. `--windows` uses `windows_request`, which is unchanged.
- The runner still grades with the current suite. The new patches are also regraded under `acceptance/v2` with `scripts/regrade_v2.py`.

**One run.** Order clamp, mean, dedup; each pair first with one attempt, then up to three. An infrastructure failure (for example Ollama stopping mid-run) may be rerun once and the failure recorded. A result I dislike is not a reason to rerun.

**Expectation, stated in advance.** Temperature 0 and seed 42 make the same first-try patches likely, and `dedup` should still pass the stricter case. If every run passes on its first attempt, no retry was exercised, so no retry benefit can be measured or claimed.

**Reporting.** Live local Ollama, one model, one seed, three tasks. Reported separately from the scripted and frozen results and never pooled with them. Whatever happens is published, including a failure.
