"""STEP 1 gate probe: can the endpoint teacher-force logprobs of a SUPPLIED sequence's own tokens?
Tests /completions echo+logprobs and vLLM prompt_logprobs (both routes). Key from .env, never
printed. Only a neutral test sentence is sent."""
import os, sys
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
load_dotenv(REPO / ".env")
from apertus_rt.clients import CSCSClient

BASE = os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL)
KEY = os.environ.get("APERTUS_API_KEY")
if not KEY:
    raise SystemExit("APERTUS_API_KEY not set")
client = OpenAI(base_url=BASE, api_key=KEY, timeout=60)
MODEL = "apertus-v1.5-8b"
PROMPT = "The quick brown fox jumps over the lazy dog."
print("endpoint", BASE, "model", MODEL)

TEACHER_ECHO = TEACHER_PL = TEACHER_CHAT_PL = False

print("\n=== A) /completions echo=True logprobs=5 max_tokens=1 (prompt-token teacher-forcing) ===")
try:
    r = client.completions.create(model=MODEL, prompt=PROMPT, max_tokens=1, temperature=0, echo=True, logprobs=5)
    lp = r.choices[0].logprobs
    if lp:
        toks = getattr(lp, "tokens", None) or []
        tl = getattr(lp, "token_logprobs", None) or []
        nonnull = sum(1 for x in tl if x is not None)
        print(f"  /completions OK. tokens={len(toks)} token_logprobs={len(tl)} non_null={nonnull}")
        print(f"  first tokens={toks[:4]} first logprobs={[None if x is None else round(x,2) for x in tl[:4]]}")
        TEACHER_ECHO = len(tl) >= 2 and nonnull >= 2
    else:
        print("  /completions returned but logprobs=None")
except Exception as e:
    print("  /completions ERROR:", type(e).__name__, str(e)[:200])

print("\n=== B) /completions prompt_logprobs=0 (vLLM) ===")
try:
    r = client.completions.create(model=MODEL, prompt=PROMPT, max_tokens=1, temperature=0, extra_body={"prompt_logprobs": 0})
    ch = r.choices[0]
    pl = getattr(ch, "prompt_logprobs", None)
    if pl is None:
        pl = (getattr(ch, "model_extra", None) or {}).get("prompt_logprobs")
    print(f"  prompt_logprobs present={pl is not None} len={len(pl) if isinstance(pl, list) else None}")
    TEACHER_PL = isinstance(pl, list) and len(pl) >= 2
except Exception as e:
    print("  /completions prompt_logprobs ERROR:", type(e).__name__, str(e)[:200])

print("\n=== C) /chat/completions prompt_logprobs=0 (vLLM) ===")
try:
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": PROMPT}],
                                       max_tokens=1, temperature=0, extra_body={"prompt_logprobs": 0})
    ch = r.choices[0]
    pl = getattr(ch, "prompt_logprobs", None) or (getattr(ch, "model_extra", None) or {}).get("prompt_logprobs") \
        or (getattr(r, "model_extra", None) or {}).get("prompt_logprobs")
    print(f"  chat prompt_logprobs present={pl is not None} len={len(pl) if isinstance(pl, list) else None}")
    TEACHER_CHAT_PL = isinstance(pl, list) and len(pl) >= 2
except Exception as e:
    print("  chat prompt_logprobs ERROR:", type(e).__name__, str(e)[:200])

print("\n=== D) chat logprobs=True (generated-token baseline, expected to work) ===")
try:
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": "Name one color."}],
                                       max_tokens=4, temperature=0, logprobs=True, top_logprobs=3)
    lp = r.choices[0].logprobs
    print(f"  generated-token logprobs returned for {len(lp.content) if (lp and lp.content) else 0} generated tokens")
except Exception as e:
    print("  chat logprobs ERROR:", type(e).__name__, str(e)[:200])

gate = TEACHER_ECHO or TEACHER_PL or TEACHER_CHAT_PL
print("\n==== GATE:", "OPEN (teacher-forcing available)" if gate else "CLOSED (only generated-token logprobs)", "====")
print(f"  echo={TEACHER_ECHO}  prompt_logprobs(/completions)={TEACHER_PL}  prompt_logprobs(chat)={TEACHER_CHAT_PL}")
