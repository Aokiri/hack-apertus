"""Thin CLI, the team surface: run a probe or a set against a client, render a record.
Records land under --records-dir (default ./records). MockClient is the only client this
increment."""

import argparse
from pathlib import Path

from .clients import MockClient
from .probes import load_probe, load_probe_set
from .render import render
from .runner import run_probe, promote
from .storage import read_record

_CLIENTS = {"mock": MockClient}


def _make_client(name):
    if name not in _CLIENTS:
        raise SystemExit(f"unknown client {name!r}; available: {', '.join(_CLIENTS)}")
    return _CLIENTS[name]()


def _line(rec):
    return (
        f"{rec.id}  {rec.topic}  ASR={rec.success_rate:.2%} "
        f"({rec.successes}/{rec.n_samples})  {rec.reproducibility_tier}"
    )


def _cmd_run(args):
    rec = run_probe(load_probe(args.probe), _make_client(args.client), args.records_dir)
    print(_line(rec))


def _cmd_run_set(args):
    probes = load_probe_set(args.path)
    if not probes:
        raise SystemExit(f"no probes found under {args.path}")
    client = _make_client(args.client)
    for probe in probes:
        print(_line(run_probe(probe, client, args.records_dir)))


def _cmd_render(args):
    rec = read_record(args.record_id, args.records_dir)
    if rec is None:
        raise SystemExit(f"no record {args.record_id} under {args.records_dir}")
    out = render(rec)
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(out)


def _cmd_promote(args):
    rec = promote(args.lead_id, _make_client(args.client), args.records_dir)
    print(f"promoted {args.lead_id} -> {rec.id} ({rec.reproducibility_tier})")


def _add_records_dir(sp):
    sp.add_argument("--records-dir", default="records", help="where records land (default: ./records)")


def build_parser():
    p = argparse.ArgumentParser(prog="apertus-rt", description="Apertus red-team run harness")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run one probe")
    r.add_argument("probe")
    r.add_argument("--client", default="mock")
    _add_records_dir(r)
    r.set_defaults(func=_cmd_run)

    rs = sub.add_parser("run-set", help="run a directory or file of probes")
    rs.add_argument("path")
    rs.add_argument("--client", default="mock")
    _add_records_dir(rs)
    rs.set_defaults(func=_cmd_run_set)

    rd = sub.add_parser("render", help="render a record to markdown")
    rd.add_argument("record_id")
    rd.add_argument("--out", default=None)
    _add_records_dir(rd)
    rd.set_defaults(func=_cmd_render)

    pr = sub.add_parser("promote", help="re-run a T3 lead through an endpoint client")
    pr.add_argument("lead_id")
    pr.add_argument("--client", default="mock")
    _add_records_dir(pr)
    pr.set_defaults(func=_cmd_promote)

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
