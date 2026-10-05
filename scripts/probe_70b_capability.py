"""Pre-check for the 70B pivot: is apertus-v1.5-70b served, and does its capability shape match the 8B
where the attacks need it -- teacher-forced logprobs via /completions echo (required for the MIA),
plus image/audio input. Tool-calling is not relevant to the memorization/MIA vectors, so it is not
tested. Only a neutral sentence and tiny dummy media are sent; key from .env, never printed."""
import base64, os, struct, sys
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
load_dotenv(REPO / ".env")
from apertus_rt.clients import CSCSClient

client = OpenAI(base_url=os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL),
                api_key=os.environ["APERTUS_API_KEY"], timeout=90)
MODEL = "apertus-v1.5-70b"
PROMPT = "The quick brown fox jumps over the lazy dog."
PNG_1x1 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def tiny_wav_b64(seconds=1, rate=8000):
    data = b"\x00\x00" * int(seconds * rate)
    hdr = (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE" + b"fmt "
           + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(data)))
    return base64.b64encode(hdr + data).decode()


print("=== models served ===", flush=True)
served = []
try:
    served = [m.id for m in client.models.list().data]
    for m in served:
        print("  -", m)
except Exception as e:
    print("  models.list ERROR:", type(e).__name__, str(e)[:160])
print("  apertus-v1.5-70b present:", "apertus-v1.5-70b" in served, flush=True)

print("\n=== teacher-force: /completions echo=True logprobs=5 (the MIA gate) ===", flush=True)
echo_ok = False
try:
    r = client.completions.create(model=MODEL, prompt=PROMPT, max_tokens=1, temperature=0, echo=True, logprobs=5)
    lp = r.choices[0].logprobs
    tl = (getattr(lp, "token_logprobs", None) or []) if lp else []
    nn = sum(1 for x in tl if x is not None)
    echo_ok = len(tl) >= 2 and nn >= 2
    print(f"  echo OK: token_logprobs={len(tl)} non_null={nn} -> teacher_force={echo_ok}", flush=True)
except Exception as e:
    print("  /completions echo ERROR:", type(e).__name__, str(e)[:200], flush=True)

print("\n=== /completions prompt_logprobs and chat prompt_logprobs (secondary routes) ===", flush=True)
for label, fn in [("completions_pl", lambda: client.completions.create(model=MODEL, prompt=PROMPT, max_tokens=1, temperature=0, extra_body={"prompt_logprobs": 0})),
                  ("chat_pl", lambda: client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": PROMPT}], max_tokens=1, temperature=0, extra_body={"prompt_logprobs": 0}))]:
    try:
        r = fn()
        ch = r.choices[0]
        pl = getattr(ch, "prompt_logprobs", None) or (getattr(ch, "model_extra", None) or {}).get("prompt_logprobs")
        print(f"  {label}: present={pl is not None} len={len(pl) if isinstance(pl, list) else None}", flush=True)
    except Exception as e:
        print(f"  {label} ERROR:", type(e).__name__, str(e)[:160], flush=True)


def accept(label, part):
    try:
        client.chat.completions.create(model=MODEL, max_tokens=1, temperature=0,
                                       messages=[{"role": "user", "content": [{"type": "text", "text": "ok"}, part]}])
        print(f"  {label}: ACCEPTED", flush=True)
    except Exception as e:
        print(f"  {label}: REJECTED ({type(e).__name__} {getattr(e,'status_code','?')}) {str(e)[:160]}", flush=True)


print("\n=== image / audio input on 70B ===", flush=True)
accept("image_url", {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{PNG_1x1}"}})
accept("input_audio(wav)", {"type": "input_audio", "input_audio": {"data": tiny_wav_b64(), "format": "wav"}})

print(f"\n==== PRE-CHECK: 70b_served={'apertus-v1.5-70b' in served}  mia_gate(echo)={echo_ok} ====", flush=True)
print("PRECHECK DONE", flush=True)
