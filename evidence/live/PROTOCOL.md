# Frozen live comparison

One paired run on the three known development fixtures from 5ee7ec4, in order clamp, mean, dedup. Each pair starts from the same source, first with one attempt and then with up to three. Every model call counts. Stop on public pass. Score by public pass plus independent acceptance of the replayed patch. No retuning, selective retries or warm-up. Failures count. Keep the scripted evidence separate.

```sh
python3 -m agent all --compare --windows --model qwen3.5:9b --digest 56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90 --tokens 768 --test-seconds 10 --model-seconds 180
```

This protocol's commit pins the files under tasks and acceptance, the literal system prompt and options in agent/providers.py, and context construction in agent/loop.py. Send JSON with the current source, public tests, trailing public output (elapsed time masked) and edit feedback. Use Windows curl on loopback with Ollama generate, JSON format, streaming and thinking disabled, temperature 0, seed 42, context 4096 and 768 generated tokens shared per arm per task. Check the installed digest before each generation. Other settings use installed defaults.

Record raw replies, contexts, prompt and generated token counts, provider latency, attempts, public logs, acceptance verdicts, regressions and elapsed seconds including replay. Shared setup is excluded. Fixed order permits cache and model loading effects. This tiny known set cannot measure generalization.
