"""CLI for token-budget."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import List, Optional

from . import __version__
from .estimator import analyze_budget, estimate_costs, generate_aiignore


def cmd_analyze(args: argparse.Namespace) -> int:
    report = analyze_budget(Path(args.path))
    costs = estimate_costs(report.total_tokens)

    if args.json:
        print(json.dumps({"report": asdict(report), "costs": costs}, indent=2, ensure_ascii=False))
        return 0

    print(f"token-budget: {report.root_name}")
    print(f"  Files: {report.total_files:,} | Est. Tokens: ~{report.total_tokens:,} | Size: {report.total_bytes / 1024:.1f} KB")

    if report.top_files:
        print("\nTop Token-Heavy Files:")
        for f in report.top_files[:8]:
            tag = f" [HOG: {f.hog_reason}]" if f.is_hog else ""
            print(f"  - {f.path:<45} ~{f.tokens:>8,} tokens{tag}")

    print("\nEstimated Full-Context Input Cost:")
    print(f"  {'Model':<26} {'Est. USD':>10}  {'Context %':>9}  {'Fits?'}")
    for c in costs:
        fits = "YES" if c["fits_single_prompt"] else "OVER"
        print(
            f"  {str(c['model']):<26} ${float(c['estimated_input_usd']):>9.4f}  "
            f"{float(c['window_usage_pct']):>8.1f}%  {fits}"
        )

    if report.hogs:
        hog_tokens = sum(h.tokens for h in report.hogs)
        print(f"\nTip: Ignoring {len(report.hogs)} context hog(s) saves ~{hog_tokens:,} tokens.")
    return 0


def cmd_ignore(args: argparse.Namespace) -> int:
    report = analyze_budget(Path(args.path))
    content = generate_aiignore(report)
    if args.output:
        out = Path(args.output)
        out.write_text(content, encoding="utf-8")
        print(f"Wrote optimized ignore file to {out.resolve()}")
    else:
        sys.stdout.write(content)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="token-budget",
        description="Zero-dependency local LLM token estimator, cost comparator, and .aiignore generator.",
    )
    parser.add_argument("--version", action="version", version=f"token-budget {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="Estimate repo tokens, detect context hogs, and compare LLM costs")
    p_an.add_argument("path", nargs="?", default=".", help="Path to file or directory (default: current directory)")
    p_an.add_argument("--json", action="store_true", help="Output as JSON")
    p_an.set_defaults(func=cmd_analyze)

    p_ig = sub.add_parser("ignore", help="Generate an optimized .aiignore / .cursorignore / .claudeignore file")
    p_ig.add_argument("path", nargs="?", default=".", help="Repository path")
    p_ig.add_argument("-o", "--output", help="Output file path (prints to stdout if omitted)")
    p_ig.set_defaults(func=cmd_ignore)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, UnicodeDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
