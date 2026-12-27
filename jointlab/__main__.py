"""CLI entrypoint: python -m jointlab serve|analyze ..."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .errors import AnalysisError


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(prog="jointlab", description="JointLab: 3MF joint analysis and viewer")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve", help="start the local web UI (same as server.py)")
    s.add_argument("--port", type=int, default=None)
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--home", default=None, help="folder for data, logs and saves")

    a = sub.add_parser("analyze", help="analyze a 3MF (same as analyze.py)")
    a.add_argument("model", help="path to .3mf")
    a.add_argument("outdir", help="output directory")
    a.add_argument("choice", nargs="?", default="", help="plate choice (optional)")
    a.add_argument("--keep-copies", action="store_true", help="solve every copy, not one of each")
    a.add_argument("--json", action="store_true", help="print result JSON to stdout")

    args = p.parse_args(argv)
    if args.cmd == "serve":
        from jointlab import serve
        serve(open_browser=not args.no_browser, port=args.port, home=args.home)
        return 0
    if args.cmd == "analyze":
        from jointlab import analyze
        try:
            result = analyze(args.model, args.outdir, choice=args.choice, run_log=os.environ.get("JOINTLAB_RUN"), keep_copies=args.keep_copies)
        except AnalysisError as e:
            print(e.stderr, file=sys.stderr)
            print(e, file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(result))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
