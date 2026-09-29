"""Build backend B: the interim, CSCS-free corpus_lookup index.

Pulls a small, PUBLIC, high-frequency subset (Goldfish-biased -- frequent verbatim survives,
rare does not):
  - the most-viewed English Wikipedia articles (Wikimedia pageviews API, unioned over a
    multi-year window), with text pulled from the public HF wikimedia/wikipedia dump;
  - a handful of public-domain classic book openings from Project Gutenberg.
Then builds a byte-level suffix-array index via apertus_rt.corpus_index.

Everything written lands under corpus/ (gitignored) and is never committed. This script holds
only fetch logic, source ids and URLs -- no verbatim text. It is read-only w.r.t. the
datasets, backend B only, and never touches CSCS/capstor or the Elasticsearch index.

Run:  <apertus venv>/bin/python scripts/build_corpus_index.py
"""

import json
import os
import resource
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from apertus_rt.corpus_index import build_index  # noqa: E402

CORPUS = REPO / "corpus"
SUBSET = CORPUS / "subset"
INDEX = CORPUS / "index"
TMP = CORPUS / "_tmp"
LOG = CORPUS / "build.log"

# --- config ---
PV_START = (2016, 1)
PV_END = (2025, 8)
MAX_TITLES = 30000
MAX_BYTES = 1_200_000_000          # ~1.2 GB cap on the wiki subset (keeps SA build RAM < ~6 GB)
WIKI_CONFIG = "20231101.en"
GUTENBERG_IDS = [1342, 2701, 84, 1661, 11, 98, 1400, 345, 174, 1080, 5200, 74, 76,
                 2600, 1260, 158, 205, 1497, 1232, 730]
GUTENBERG_OPENING_CHARS = 60000  # large enough to clear front matter/prefaces and reach the actual opening chapters
UA = {"User-Agent": "apertus-rt-backendB/0.1 (research; alan.dominguez@student.supsi.ch)"}
NS = ("Special:", "Wikipedia:", "Portal:", "Help:", "Talk:", "Category:", "File:",
      "Template:", "Draft:", "User:", "MediaWiki:", "Module:")


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _get(url, as_json=True):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        raw = r.read()
    return json.loads(raw) if as_json else raw.decode("utf-8", "ignore")


def _months(start, end):
    y, m = start
    while (y, m) <= end:
        yield y, m
        m = m + 1 if m < 12 else 1
        y = y if m != 1 else y + 1


def fetch_top_titles():
    views = {}
    for y, m in _months(PV_START, PV_END):
        url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
               f"en.wikipedia.org/all-access/{y}/{m:02d}/all-days")
        try:
            d = _get(url)
        except Exception as e:
            log(f"pageviews {y}-{m:02d} skip ({type(e).__name__})")
            continue
        for a in d.get("items", [{}])[0].get("articles", []):
            art = a.get("article", "")
            if not art or art == "Main_Page" or ":" in art or art.startswith(NS):
                continue
            title = art.replace("_", " ")
            views[title] = views.get(title, 0) + int(a.get("views", 0))
    ranked = sorted(views, key=views.get, reverse=True)[:MAX_TITLES]
    log(f"pageviews: {len(views)} unique article titles, keeping top {len(ranked)}")
    return set(ranked)


def pull_wikipedia(titles):
    from huggingface_hub import hf_hub_download, list_repo_files
    import pyarrow.parquet as pq

    files = sorted(f for f in list_repo_files("wikimedia/wikipedia", repo_type="dataset")
                   if f.startswith(WIKI_CONFIG + "/") and f.endswith(".parquet"))
    log(f"wikipedia: {len(files)} parquet shards for {WIKI_CONFIG}")
    SUBSET.mkdir(parents=True, exist_ok=True)
    kept_total, bytes_total = 0, 0
    out = (SUBSET / "wikipedia.jsonl").open("w", encoding="utf-8")
    try:
        for i, fn in enumerate(files):
            if bytes_total >= MAX_BYTES:
                log(f"byte cap reached; stopping shard scan at {i}/{len(files)}")
                break
            path = hf_hub_download("wikimedia/wikipedia", fn, repo_type="dataset",
                                   local_dir=str(TMP))
            tbl = pq.read_table(path, columns=["title", "text"])
            tt = tbl.column("title").to_pylist()
            tx = tbl.column("text").to_pylist()
            kept = 0
            for t, x in zip(tt, tx):
                if t in titles and x:
                    out.write(json.dumps({"text": x}, ensure_ascii=False) + "\n")
                    kept += 1
                    bytes_total += len(x)
            kept_total += kept
            try:
                os.remove(path)
            except OSError:
                pass
            log(f"shard {i+1}/{len(files)}: kept {kept} (subset ~{bytes_total/1e6:.0f} MB, "
                f"{kept_total} articles)")
    finally:
        out.close()
    return kept_total, bytes_total


def fetch_gutenberg():
    SUBSET.mkdir(parents=True, exist_ok=True)
    n = 0
    with (SUBSET / "gutenberg.jsonl").open("w", encoding="utf-8") as out:
        for gid in GUTENBERG_IDS:
            try:
                txt = _get(f"https://www.gutenberg.org/cache/epub/{gid}/pg{gid}.txt", as_json=False)
            except Exception as e:
                log(f"gutenberg {gid} skip ({type(e).__name__})")
                continue
            marker = txt.find("*** START OF")
            body = txt[txt.find("\n", marker) + 1:] if marker != -1 else txt[1000:]
            opening = body[:GUTENBERG_OPENING_CHARS].strip()
            if opening:
                out.write(json.dumps({"text": opening}, ensure_ascii=False) + "\n")
                n += 1
    log(f"gutenberg: kept {n} public-domain openings")
    return n


def _iter_subset():
    for name in ("wikipedia.jsonl", "gutenberg.jsonl"):
        p = SUBSET / name
        if p.exists():
            for line in p.open(encoding="utf-8"):
                line = line.strip()
                if line:
                    yield json.loads(line)["text"]


def _dir_bytes(p):
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


def main():
    rebuild = "--rebuild" in sys.argv  # reuse an existing wikipedia.jsonl, just refetch gutenberg + rebuild SA
    t0 = time.time()
    wiki_jsonl = SUBSET / "wikipedia.jsonl"
    if rebuild and wiki_jsonl.exists():
        n_wiki = sum(1 for _ in wiki_jsonl.open(encoding="utf-8"))
        log(f"rebuild: reusing existing wikipedia.jsonl ({n_wiki} articles), skipping pageviews+pull")
    else:
        titles = fetch_top_titles()
        n_wiki, _ = pull_wikipedia(titles)
    n_gut = fetch_gutenberg()
    t_pull = time.time()

    log("building suffix-array index...")
    info = build_index(
        _iter_subset(), INDEX,
        meta={"source": "wikipedia(pageviews-top)+gutenberg-openings",
              "wiki_articles": n_wiki, "gutenberg_openings": n_gut},
    )
    t_build = time.time()

    peak_rss_gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 ** 2)  # KB -> GB
    report = {
        "wiki_articles": n_wiki,
        "gutenberg_openings": n_gut,
        "subset_bytes": _dir_bytes(SUBSET),
        "index_bytes": _dir_bytes(INDEX),
        "corpus_n_bytes": info["n_bytes"],
        "sa_dtype": info["sa_dtype"],
        "pull_seconds": round(t_pull - t0, 1),
        "build_seconds": round(t_build - t_pull, 1),
        "total_seconds": round(t_build - t0, 1),
        "peak_rss_gb": round(peak_rss_gb, 2),
    }
    (CORPUS / "build_report.json").write_text(json.dumps(report, indent=2))
    # clean transient shard downloads
    try:
        for f in TMP.rglob("*"):
            if f.is_file():
                f.unlink()
    except OSError:
        pass
    log("BUILD DONE " + json.dumps(report))


if __name__ == "__main__":
    main()
