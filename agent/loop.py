import http.client
import json
import re
import time

from .sandbox import execute


def passed(result):
    return set(re.findall(r"^test_case\.py::(\S+) PASSED", result["log"], re.M))


def repair(work, provider, limit, config):
    if not 1 <= limit <= 3:
        raise ValueError("attempt limit must be 1..3")

    def public():
        return execute(config.image, config.test_seconds, work.source, work.tests)

    baseline = latest = public()
    steps = []
    remaining = config.tokens
    reason = "attempt_limit"
    feedback = ""
    for index in range(limit):
        if latest["status"] == "pass":
            reason = "public_pass" if steps else "not_reproduced"
            break
        if latest["status"] not in ("fail", "collection_error"):
            reason = latest["status"]
            break
        if remaining <= 0:
            reason = "token_limit"
            break
        context = {path: work.read(path) for path in ("solution.py", "test_public.py")}
        # Keep wall-clock noise out of otherwise identical paired requests.
        log = re.sub(r" in [0-9.]+s (?==+\s*\Z)", " in <time> ", latest["log"])
        context.update(public=log[-4000:], error=feedback)
        step = {}
        steps.append(step)
        start = time.monotonic()
        try:
            raw, prompt, generated = provider.propose(
                index, context, remaining, config.model_seconds
            )
        except (
            http.client.HTTPException,
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
        ) as error:
            reason = "provider_error"
            step["error"] = type(error).__name__
            break
        finally:
            step["provider_seconds"] = round(time.monotonic() - start, 4)
        if config.model:
            step.update(context=context, raw_response=raw)
        if config.model or generated is not None:
            if type(generated) is not int or not 1 <= generated <= remaining:
                step["error"] = "unverified_token_usage"
                reason = "token_limit"
                break
            remaining -= generated
        step.update(prompt_tokens=prompt, generated_tokens=generated)
        try:
            edit = json.loads(raw)
            work.patch(edit)
        except (ValueError, TypeError, RecursionError):
            feedback = "Invalid edit. Return JSON matching the schema with one exact, unique old substring."
            step["error"] = "invalid_edit"
            continue
        feedback = ""
        step["edit"] = edit
        step["public"] = latest = public()
    if steps and latest["status"] == "pass":
        reason = "public_pass"
    elif latest["status"] not in ("fail", "pass", "collection_error"):
        reason = latest["status"]
    return dict(
        baseline=baseline,
        steps=steps,
        stop=reason,
        lost_public=sorted(passed(baseline) - passed(latest)),
    )
