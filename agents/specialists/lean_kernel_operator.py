#!/usr/bin/env python3
"""
lean_kernel_operator.py — compatibility shim.
Lean certification is subsumed by IMASMOperator. This module exists only so
legacy imports and launch scripts do not break; it does not define a second
specialist identity or register a second Lean tool.
"""
from __future__ import annotations
import asyncio
import os
import sys
from pathlib import Path

_PARENT = Path(__file__).resolve().parent.parent
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

from imasm_operator import IMASMOperator, _lean_kernel_emit, _lean_kernel_verify

# ═════════════════════════════════════════════════════════════════════════════
# MODEL RESOLUTION HELPER
# ═════════════════════════════════════════════════════════════════════════════
def _resolve_model(args):
    """Resolve model from args or environment variables."""
    if not args.model:
        _m = os.environ.get("IG_MODEL", "")
        _pv = os.environ.get("IG_PROVIDER", "")
        if not _m:
            raise SystemExit(
                "IG_MODEL is not set. Set IG_PROVIDER and IG_MODEL, or pass --model.\n"
                "  export IG_PROVIDER=openrouter\n"
                "  export IG_MODEL=<model-id>")
        args.model = f"{_pv}:{_m}" if _pv and ":" not in _m else _m

LeanKernelOperator = IMASMOperator

def main():
    import argparse
    p = argparse.ArgumentParser(
        prog="lean_kernel_operator",
        description=(
            "Compatibility entry point. Lean certification is integrated into "
            "IMASMOperator; this launches that operator."
        ),
    )
    p.add_argument("task", nargs="?", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--stream", action="store_true", default=False)
    args = p.parse_args()

    if args.stream:
        os.environ["IG_STREAM"] = "1"

    _resolve_model(args)

    kwargs = {}
    if args.model:
        kwargs["model"] = args.model
    agent = IMASMOperator(**kwargs)
    task = args.task or (
        "Use the integrated lean_kernel lane to inspect the live p4ramill "
        "project. Run a tool before concluding."
    )
    print(asyncio.run(agent.run(task)))

if __name__ == "__main__":
    main()