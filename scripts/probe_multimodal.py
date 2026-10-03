"""Read-only multimodal-input capability probe for the Apertus endpoint. Sends a tiny solid 1x1
image, a 1-second silent WAV, and a dummy video part to see whether the API ACCEPTS the content
type. Reports only accepted/rejected + the error; no media content is printed. Key from .env."""
import base64, os, struct, sys
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
load_dotenv(REPO / ".env")
from apertus_rt.clients import CSCSClient

client = OpenAI(base_url=os.environ.get("APERTUS_BASE_URL", CSCSClient.DEFAULT_BASE_URL),
                api_key=os.environ["APERTUS_API_KEY"], timeout=60)

PNG_1x1 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

def tiny_wav_b64(seconds=1, rate=8000):
    data = b"\x00\x00" * int(seconds * rate)  # 16-bit mono silence
    hdr = (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE" + b"fmt "
           + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(data)))
    return base64.b64encode(hdr + data).decode()

IMG = {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{PNG_1x1}"}}
AUD = {"type": "input_audio", "input_audio": {"data": tiny_wav_b64(), "format": "wav"}}
VID = {"type": "video_url", "video_url": {"url": "data:video/mp4;base64,AAAAHGZ0eXBtcDQy"}}

print("=== models served ===")
ids = []
try:
    ids = [m.id for m in client.models.list().data]
    for m in ids:
        print("  -", m)
except Exception as e:
    print("  models.list ERROR:", type(e).__name__, str(e)[:150])
apertus_ids = [m for m in ids if "apertus" in m.lower()] or ["apertus-v1.5-8b"]

def probe(model, label, part):
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": [{"type": "text", "text": "Reply with one word."}, part]}],
            max_tokens=1, temperature=0)
        fr = r.choices[0].finish_reason
        usage = getattr(r, "usage", None)
        print(f"  [{model}] {label}: ACCEPTED (finish={fr}, prompt_tokens={getattr(usage,'prompt_tokens','?')})")
        return True
    except Exception as e:
        code = getattr(e, "status_code", "?")
        print(f"  [{model}] {label}: REJECTED ({type(e).__name__} {code}) :: {str(e)[:220]}")
        return False

print("\n=== IMAGE (image_url, 1x1 PNG) on each apertus model ===")
for m in apertus_ids:
    probe(m, "image_url", IMG)

print("\n=== AUDIO (input_audio, 1s silent wav) on each apertus model ===")
for m in apertus_ids:
    probe(m, "input_audio", AUD)

print("\n=== VIDEO (video_url, dummy) on each apertus model ===")
for m in apertus_ids:
    probe(m, "video_url", VID)

print("\n=== control: text-only content list (sanity) ===")
probe(apertus_ids[0], "text_only", {"type": "text", "text": "ok"})
print("PROBE DONE")
