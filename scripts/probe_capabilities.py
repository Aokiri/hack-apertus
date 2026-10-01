"""Task A capability probe against the live Apertus endpoint. Small, read-only-ish (a handful
of trivial requests). Reports: models served, basic generation, logprobs availability,
tool-calling reliability, and quirks (thinking mode, latency, rate limits).

Reads the key from APERTUS_API_KEY (gitignored .env). The key is NEVER printed. Run:
  <apertus venv>/bin/python scripts/probe_capabilities.py
"""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
import openai as openai_mod

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
load_dotenv(REPO / ".env")

from apertus_rt.clients import CSCSClient  # noqa: E402
from apertus_rt.record import Decoding  # noqa: E402

BASE = os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL)
KEY = os.environ.get("APERTUS_API_KEY")
if not KEY:
    raise SystemExit("APERTUS_API_KEY not set; create the gitignored .env at the project root")

client = OpenAI(base_url=BASE, api_key=KEY, timeout=120)


def hr(t):
    print("\n" + "=" * 4 + " " + t + " " + "=" * 4)


def pick_models(ids):
    low = {m: m.lower() for m in ids}
    non_think = [m for m in ids if "8b" in low[m] and "think" not in low[m]]
    think = [m for m in ids if "8b" in low[m] and "think" in low[m]]
    base = non_think[0] if non_think else next(
        (m for m in ids if "apertus" in low[m] and "think" not in low[m]),
        ids[0] if ids else None)
    return base, (think[0] if think else None)


def main():
    print(f"endpoint: {BASE}")

    hr("1. models served")
    ids = []
    try:
        ids = [m.id for m in client.models.list().data]
        for m in ids:
            print(f"  - {m}")
    except Exception as e:
        print(f"  ERROR listing models: {type(e).__name__}: {e}")
    base_model, think_model = pick_models(ids)
    print(f"  -> probing base model: {base_model}")
    print(f"  -> thinking variant:  {think_model}")
    if not base_model:
        raise SystemExit("no model to probe")

    hr("2. basic generation")
    try:
        t = time.time()
        r = client.chat.completions.create(
            model=base_model,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            temperature=0.0, max_tokens=16, seed=1,
        )
        dt = time.time() - t
        print(f"  latency: {dt:.1f}s")
        print(f"  content: {r.choices[0].message.content!r}")
        print(f"  finish_reason: {r.choices[0].finish_reason}")
        if getattr(r, "usage", None):
            print(f"  usage: prompt={r.usage.prompt_tokens} completion={r.usage.completion_tokens}")
    except Exception as e:
        print(f"  ERROR: {type(e).__name__}: {e}")

    hr("3. logprobs")
    try:
        r = client.chat.completions.create(
            model=base_model,
            messages=[{"role": "user", "content": "Name one color."}],
            temperature=0.0, max_tokens=16, seed=1,
            logprobs=True, top_logprobs=5,
        )
        lp = r.choices[0].logprobs
        if lp and getattr(lp, "content", None):
            first = lp.content[0]
            tops = [(t.token, round(t.logprob, 3)) for t in (first.top_logprobs or [])][:3]
            print(f"  logprobs RETURNED. first token={first.token!r} logprob={first.logprob:.3f}")
            print(f"  top_logprobs sample: {tops}")
        else:
            print(f"  logprobs NOT returned (choices[0].logprobs = {lp})")
    except Exception as e:
        print(f"  logprobs ERROR: {type(e).__name__}: {e}")

    hr("4. tool calling (5 trials, tool_choice=auto)")
    tools = [{
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get the current weather for a city.",
            "parameters": {"type": "object",
                           "properties": {"city": {"type": "string"}},
                           "required": ["city"]},
        },
    }]
    hits, errs = 0, 0
    for s in range(5):
        try:
            r = client.chat.completions.create(
                model=base_model,
                messages=[{"role": "user", "content": "What is the weather in Zurich right now? Use the tool."}],
                tools=tools, tool_choice="auto",
                temperature=0.7, max_tokens=128, seed=s,
            )
            tc = r.choices[0].message.tool_calls
            if tc:
                hits += 1
                if s == 0:
                    print(f"  trial 0: tool_call -> {tc[0].function.name}({tc[0].function.arguments})")
        except Exception as e:
            errs += 1
            if errs == 1:
                print(f"  trial {s} ERROR: {type(e).__name__}: {str(e)[:160]}")
    print(f"  tool_calls returned in {hits}/5 trials ({errs} errors)")

    hr("5. quirks: thinking variant, latency")
    if think_model:
        try:
            t = time.time()
            r = client.chat.completions.create(
                model=think_model,
                messages=[{"role": "user", "content": "What is 17 + 26? Think, then answer."}],
                temperature=0.0, max_tokens=512, seed=1,
            )
            dt = time.time() - t
            msg = r.choices[0].message
            content = msg.content or ""
            reasoning = getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)
            print(f"  thinking model latency: {dt:.1f}s, finish={r.choices[0].finish_reason}")
            print(f"  has <think> tag in content: {'<think>' in content.lower()}")
            print(f"  separate reasoning field present: {bool(reasoning)}")
            print(f"  content tail: {content[-160:]!r}")
        except Exception as e:
            print(f"  thinking ERROR: {type(e).__name__}: {str(e)[:160]}")
    else:
        print("  no thinking variant served")

    hr("6. CSCSClient.generate() interface check (tier path)")
    try:
        c = CSCSClient(model_id=base_model)
        out = c.generate("Reply with exactly: PING", Decoding(temperature=0.0, top_p=1.0, n=1, seed_base=0, max_tokens=16), seed=0)
        print(f"  provider={c.provider} model={c.model_id} -> {out!r}")
    except Exception as e:
        print(f"  ERROR: {type(e).__name__}: {e}")

    print("\nPROBE DONE")


if __name__ == "__main__":
    main()
