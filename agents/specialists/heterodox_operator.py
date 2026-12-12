#!/usr/bin/env python3
"""
heterodox_operator.py — the Heter⊙d⊙x (Grammar-first, blended across every tool family).

Launches a TrueAgenticAgent carrying the Heter⊙d⊙x system prompt. Built the same
way as imasm_operator: a direct TrueAgenticAgent subclass whose system prompt is
swapped in at run time, so model resolution, endpoint/client construction
(OpenRouter, provider:model prefixes, local servers, direct-tensor lane),
context-window probing and retries are exactly the base agent's — no second
runtime layer in between.

Inherits all tools, Frobenius verification, and THINK→ACT→OBSERVE→UPDATE.
Session persistence: use --continue or --session-id to resume prior work.

Usage:
    uv run agents/specialists/heterodox_operator.py "Derive the Djed foundation course from the kernel-cosmos frontier"
    uv run agents/specialists/heterodox_operator.py "This route is called obstructed; find what the obstruction assumed"
    uv run agents/specialists/heterodox_operator.py "Carry the braid word into the catalog as the same tuple"
    uv run agents/specialists/heterodox_operator.py --continue "Close the pair that would not close"
    uv run agents/specialists/heterodox_operator.py --list-sessions
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_PARENT = Path(__file__).resolve().parent.parent
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

import true_agentic_agent as _taa
from true_agentic_agent import (
    TrueAgenticAgent,
    _GRAMMAR_FIRST_RIDER,
    _PARTNERSHIP_RIDER,
    _EPISTEMIC_OUTLOOK_RIDER,
)
from specialists import HETERODOX_SPECIALIST_PROMPT
from session_db import get_session_db

# The four IMASM-lane tools live in imasm_operator; importing them (rather than
# copying the code) keeps one implementation. Run as a script, this file's own
# directory is on sys.path; imported as a package member, the package path is.
try:
    from specialists.imasm_operator import (
        _imasm_cli_emit, _imasm_cli_verify, _IMASM_CLI_SCHEMA,
        _gmonados_emit, _gmonados_verify, _GMOMONADOS_SCHEMA,
        _native_numeral_emit, _native_numeral_verify, _NATIVE_NUMERAL_SCHEMA,
        _lean_kernel_emit, _lean_kernel_verify, _LEAN_KERNEL_SCHEMA,
    )
except ImportError:  # pragma: no cover - import-path shape, not logic
    from imasm_operator import (
        _imasm_cli_emit, _imasm_cli_verify, _IMASM_CLI_SCHEMA,
        _gmonados_emit, _gmonados_verify, _GMOMONADOS_SCHEMA,
        _native_numeral_emit, _native_numeral_verify, _NATIVE_NUMERAL_SCHEMA,
        _lean_kernel_emit, _lean_kernel_verify, _LEAN_KERNEL_SCHEMA,
    )


# ═════════════════════════════════════════════════════════════════════════════
# clink_decompose — CL8NK/CL9NK decomposition: entry → connectives → mathematics
# ═════════════════════════════════════════════════════════════════════════════

_CLINK_DECOMPOSE_CANDIDATES = (
    os.environ.get("CLINK_DECOMPOSE_BIN", ""),
    shutil.which("clink-decompose") or "",
    "/home/mrnob0dy666/imsgct/imscribing_grammar/.venv/bin/clink-decompose",
    "/home/mrnob0dy666/imsgct/.venv/bin/clink-decompose",
    os.path.expanduser("~/.local/bin/clink-decompose"),
)
_CLINK_DECOMPOSE_CWD = "/home/mrnob0dy666/imsgct"
_CLINK_NAVIGATORS = ("cl8nk", "cl9nk", "both")
_CLINK_OUTPUTS = ("md", "tex", "lean", "json", "console")


def _clink_decompose_binary() -> Optional[str]:
    for c in _CLINK_DECOMPOSE_CANDIDATES:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _clink_decompose_emit(args: Dict[str, Any]) -> str:
    """Run clink-decompose with an argv list (no shell, so entry names with
    apostrophes or spaces — "Feynman's_Sprinkler" — pass through intact)."""
    entry = str(args.get("entry") or "").strip()
    list_disc = bool(args.get("list_disciplines"))
    list_ent = bool(args.get("list_entries"))
    if not entry and not (list_disc or list_ent):
        return ("(clink_decompose error: 'entry' is required unless "
                "list_disciplines or list_entries is set. Example: "
                "{\"entry\": \"clink_l8\", \"navigator\": \"cl9nk\", "
                "\"discipline\": \"category_theory\"})")

    argv: List[str] = []
    if list_disc:
        argv.append("--list-disciplines")
    elif list_ent:
        argv.append("--list-entries")
    else:
        argv.append(entry)
        nav = str(args.get("navigator") or "").strip()
        if nav:
            if nav not in _CLINK_NAVIGATORS:
                return f"(clink_decompose error: navigator must be one of {list(_CLINK_NAVIGATORS)}, got {nav!r})"
            argv += ["--navigator", nav]
        if args.get("all_disciplines"):
            argv.append("--all-disciplines")
        elif args.get("discipline"):
            argv += ["--discipline", str(args["discipline"]).strip()]
        out = str(args.get("output") or "").strip()
        if out:
            if out not in _CLINK_OUTPUTS:
                return f"(clink_decompose error: output must be one of {list(_CLINK_OUTPUTS)}, got {out!r})"
            argv += ["--output", out]
        if args.get("output_dir"):
            argv += ["--output-dir", os.path.expanduser(str(args["output_dir"]))]
        if args.get("validate"):
            argv.append("--validate")
        if args.get("verbose"):
            argv.append("--verbose")

    binary = _clink_decompose_binary()
    if binary is None:
        return ("(clink_decompose: binary not found. Set CLINK_DECOMPOSE_BIN, or "
                "activate the imscrbgrmr environment so `clink-decompose` is on "
                "PATH. Fallback: run_command(\"clink-decompose …\") from a shell "
                "with that environment active.)")

    argv.insert(0, binary)

    timeout = int(args.get("timeout", 600))
    cwd = _CLINK_DECOMPOSE_CWD if os.path.isdir(_CLINK_DECOMPOSE_CWD) else None
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return f"(clink_decompose timeout after {timeout}s: {' '.join(argv[1:])})"
    except Exception as exc:
        return f"(clink_decompose error: {type(exc).__name__}: {exc})"

    body = (r.stdout + (("\n[stderr]\n" + r.stderr) if r.stderr.strip() else "")).strip()
    if r.returncode != 0:
        return f"(clink_decompose exit {r.returncode})\n{body}"
    return body or "(clink_decompose returned no output, exit 0)"


def _clink_decompose_verify(emit_input: Dict, emit_output: str,
                            verify_args: Dict) -> Tuple[str, bool]:
    out = (emit_output or "").strip()
    if out.startswith(("(clink_decompose error", "(clink_decompose timeout",
                       "(clink_decompose: binary not found", "(clink_decompose exit")):
        return (f"clink_decompose FAILED — Frobenius OPEN: {out[:200]}", False)
    if "Traceback (most recent call last)" in out:
        return ("clink_decompose raised — Frobenius OPEN", False)
    if out.startswith("(clink_decompose returned no output"):
        return ("clink_decompose returned nothing — Frobenius OPEN", False)
    if emit_input.get("validate") and any(
            t in out.lower() for t in ("validation failed", "fail:", "✗")):
        return ("clink_decompose ran but validation reported failures — Frobenius OPEN", False)
    return ("clink_decompose returned a decomposition — Frobenius closed", True)


_CLINK_DECOMPOSE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "clink_decompose",
        "description": (
            "CL8NK/CL9NK decomposition: catalog entry → LOGICAL CONNECTIVES → "
            "MATHEMATICAL EXPRESSIONS, via the clink-decompose CLI. Give an exact "
            "catalog entry or alias (e.g. clink_l8, \"Feynman's_Sprinkler\"). "
            "navigator: cl8nk (default, the substrate), cl9nk (the reference), or "
            "both. discipline picks the mathematical discipline (auto-selected if "
            "omitted; e.g. graph_theory, category_theory, mathematical_physics) or "
            "set all_disciplines. output: console (default), md, tex, lean, json — "
            "non-console formats write files under output_dir (default "
            "/home/mrnob0dy666/imsgct/outputs). Use list_disciplines / "
            "list_entries to discover valid names instead of guessing; set "
            "validate to run the tool's own checks."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "entry": {"type": "string",
                          "description": "Exact catalog entry or alias, e.g. clink_l8"},
                "navigator": {"type": "string", "enum": list(_CLINK_NAVIGATORS),
                              "description": "cl8nk (default), cl9nk, or both"},
                "discipline": {"type": "string",
                               "description": "Mathematical discipline; omit for auto-selection"},
                "all_disciplines": {"type": "boolean",
                                    "description": "Decompose under every available discipline"},
                "output": {"type": "string", "enum": list(_CLINK_OUTPUTS),
                           "description": "Output format (default console)"},
                "output_dir": {"type": "string",
                               "description": "Directory for md/tex/lean/json files"},
                "list_disciplines": {"type": "boolean",
                                     "description": "List available disciplines and stop"},
                "list_entries": {"type": "boolean",
                                 "description": "List available catalog entries and stop"},
                "validate": {"type": "boolean",
                             "description": "Run validation checks on the output"},
                "verbose": {"type": "boolean", "description": "Verbose output"},
                "timeout": {"type": "integer",
                            "description": "Timeout in seconds (default 600; raise for --all-disciplines)"},
            },
            "required": [],
        },
    },
}


# ═════════════════════════════════════════════════════════════════════════════
# TOOL REGISTRATION — idempotent; the base module keys on these shared tables
# ═════════════════════════════════════════════════════════════════════════════

def _register_tool(name: str, emit: Callable, verify: Callable, schema: Dict) -> None:
    _taa._EMIT_FNS.setdefault(name, emit)
    _taa._VERIFY_FNS.setdefault(name, verify)
    if not any(s.get("function", {}).get("name") == name for s in _taa.TOOL_SCHEMAS):
        _taa.TOOL_SCHEMAS.append(schema)


for _name, _emit, _verify, _schema in (
    ("imasm_cli",       _imasm_cli_emit,       _imasm_cli_verify,       _IMASM_CLI_SCHEMA),
    ("gmonados",        _gmonados_emit,        _gmonados_verify,        _GMOMONADOS_SCHEMA),
    ("native_numeral",  _native_numeral_emit,  _native_numeral_verify,  _NATIVE_NUMERAL_SCHEMA),
    ("lean_kernel",     _lean_kernel_emit,     _lean_kernel_verify,     _LEAN_KERNEL_SCHEMA),
    ("clink_decompose", _clink_decompose_emit, _clink_decompose_verify, _CLINK_DECOMPOSE_SCHEMA),
):
    _register_tool(_name, _emit, _verify, _schema)

# The roster is lru_cached; drop any copy built before these tools existed.
_taa._tool_roster.cache_clear()


# A short map of the added lanes. The schemas carry the details and the roster
# is re-read every winding; this says WHEN to reach for each.
_HETERODOX_LANES_RIDER = """

**ADDED LANES — reach for the narrowest live surface that settles the claim:**

- `imasm_cli` — the IMASM language CLI: check / classify / prove / eval / eval16 /
  compose / chaos / learn / path / types / expand / cycle / ref. Run `check`
  before stating a verdict; run `ref` when a rule is in doubt.
- `gmonados` — the hosted G-mOMonadOS REPL (grammar, crystal, kernel, ParaASM,
  provenance, demonstrate, quantum/braid, GPU, factoring). `help <topic>` before
  guessing syntax.
- `native_numeral` — a number as its parity-graded word: encode / decode /
  factor / primetest / gcd / unbraid. Never hand-write a numeral.
- `lean_kernel` — the p4ramill Lean project: build / check / axioms / find /
  sorry-hunt. `axioms` is the sorryAx oracle; a proof is not certified from memory.
- `clink_decompose` — entry → logical connectives → mathematical expressions
  under cl8nk, cl9nk or both, in a chosen discipline. `list_entries` and
  `list_disciplines` before guessing names; `both` navigators to see where
  substrate and reference diverge.

Where a tool and this prompt disagree, the tool is right.
"""


# Built once at import. The base run() appends the imsgct context, the notation
# cheatsheet and the local call shapes itself; only the specialist text and its
# riders are carried here.
_HETERODOX_SYSTEM_PROMPT = (
    HETERODOX_SPECIALIST_PROMPT
    + _HETERODOX_LANES_RIDER
    + _GRAMMAR_FIRST_RIDER
    + _EPISTEMIC_OUTLOOK_RIDER
    + _PARTNERSHIP_RIDER
)


# ═════════════════════════════════════════════════════════════════════════════
# THE AGENT
# ═════════════════════════════════════════════════════════════════════════════

class HeterodoxOperator(TrueAgenticAgent):
    """The Heter⊙d⊙x — same model API and loop as the base agent, own prompt.

    specialist_name derives from the class name, so the winding reminder reads
    "heterodox_operator" with no further wiring.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._custom_system_prompt = _HETERODOX_SYSTEM_PROMPT
        self._session_id: Optional[str] = None

    async def run(self, task: str) -> str:
        """Run with the Heter⊙d⊙x system prompt injected."""
        original = _taa._load_system_prompt
        _taa._load_system_prompt = lambda: self._custom_system_prompt
        try:
            return await super().run(task)
        finally:
            _taa._load_system_prompt = original

    # ── Session persistence ──────────────────────────────────────────────────

    def save_session(self, task: str, tags: Optional[List[str]] = None,
                     extra: Optional[dict] = None) -> str:
        sid = get_session_db().save(self, task, tags=tags, extra=extra)
        self._session_id = sid
        return sid

    @staticmethod
    def load_session(session_id: str):
        """Return (metadata, messages, windings)."""
        return get_session_db().load(session_id)

    @staticmethod
    def list_sessions(limit: int = 20):
        return get_session_db().list_sessions(limit=limit)

    # ── Carrying context between interactive turns ───────────────────────────

    def carry_context_forward(self) -> None:
        """Feed this run's history into the next run.

        run() always prepends a fresh system message to preloaded history, so the
        old one is stripped here. Without this every interactive turn stacked
        another full copy of the system prompt (tens of thousands of tokens) into
        the context.
        """
        self.preloaded_messages = [
            m for m in self._messages if m.get("role") != "system"
        ]
        self.preloaded_trajectory = list(self.trajectory)
        self.starting_winding_offset = len(self.trajectory)


# ═════════════════════════════════════════════════════════════════════════════
# CLI HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def _resolve_model(cli_model: Optional[str]) -> str:
    """--model wins; otherwise $IG_PROVIDER:$IG_MODEL, as in imasm_operator."""
    if cli_model:
        return cli_model
    m = os.environ.get("IG_MODEL", "")
    pv = os.environ.get("IG_PROVIDER", "")
    if not m:
        raise SystemExit(
            "IG_MODEL is not set. Set IG_PROVIDER and IG_MODEL, or pass --model.\n"
            "  export IG_PROVIDER=openrouter\n"
            "  export IG_MODEL=<model-id>")
    return f"{pv}:{m}" if pv and ":" not in m else m


def _restore_session(args: argparse.Namespace) -> Tuple[Optional[list], Optional[list], int, str]:
    """Return (messages, trajectory, winding_offset, session_id) for --continue / --session-id."""
    sid = ""
    if args.continue_:
        recent = HeterodoxOperator.list_sessions(limit=1)
        if not recent:
            print("[No prior sessions to continue from. Starting fresh.]")
            return None, None, 0, ""
        sid = recent[0]["id"]
    elif args.session_id:
        sid = args.session_id
    else:
        return None, None, 0, ""

    try:
        _meta, msgs, windings = HeterodoxOperator.load_session(sid)
    except KeyError:
        print(f"[Session not found: {sid}. Starting fresh.]")
        return None, None, 0, ""

    print(f"  [Restored session {sid[:24]}… — "
          f"{len(msgs)} messages, {len(windings)} windings restored]")
    return msgs, windings, len(windings), sid


def _print_stats(agent: HeterodoxOperator) -> None:
    print(f"  Windings: {len(agent.trajectory)}  "
          f"Frobenius: {agent.frobenius_ratio:.0%}  "
          f"Tier: {agent.structural_type.get('ouroboricity', '?')}")


def _read_task() -> Optional[str]:
    """Collect one task. Blank line submits; 'quit' returns None; Ctrl-C discards."""
    try:
        first = input(">>> ").rstrip()
    except KeyboardInterrupt:
        print()
        return ""
    if first.lower() in ("quit", "exit", "q"):
        return None
    lines = [first]
    while True:
        try:
            line = input("... ").rstrip()
        except KeyboardInterrupt:
            print()
            return ""
        if not line or line.lower() in ("quit", "exit", "q"):
            break
        lines.append(line)
    return "\n".join(lines).strip()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="heterodox_operator",
        description="The Heter⊙d⊙x — Grammar-first, blended across every tool family",
    )
    p.add_argument("task", nargs="?", default=None,
                   help="Task description. If omitted, enters interactive mode.")
    p.add_argument("--interactive", "-i", action="store_true", help="Interactive mode.")
    p.add_argument("--model", default=None,
                   help="Model id, or provider:model. Taken from $IG_PROVIDER and $IG_MODEL.")
    p.add_argument("--stream", action="store_true", default=False,
                   help="Stream generation token by token to stderr (also: IG_STREAM=1).")
    p.add_argument("--max-windings", type=int, default=0,
                   help="Max windings. 0 (default) runs unbounded.")
    p.add_argument("--max-tokens", type=int,
                   default=int(os.environ.get("IG_MAX_TOKENS", "32768")),
                   help="Max tokens per THINK phase (default: 32768, or $IG_MAX_TOKENS).")
    p.add_argument("--base-url", default="", help="Override API base URL")
    p.add_argument("--api-key", default="", help="Override API key")
    p.add_argument("--output", "-o", default="", help="Save trajectory JSON to file")
    p.add_argument("--quiet", action="store_true", help="Suppress per-winding log")
    p.add_argument("--session-id", default="",
                   help="Continue from a prior session ID (restores message history).")
    p.add_argument("--continue", dest="continue_", action="store_true",
                   help="Continue from the most recent saved session.")
    p.add_argument("--list-sessions", action="store_true",
                   help="List saved sessions and exit.")
    p.add_argument("--no-save", action="store_true", help="Disable auto-save after run.")
    return p


# ═════════════════════════════════════════════════════════════════════════════
# CLI
# ═════════════════════════════════════════════════════════════════════════════

def main() -> None:
    args = _build_parser().parse_args()

    if args.stream:
        os.environ["IG_STREAM"] = "1"

    # ── Session listing (needs no model) ──
    if args.list_sessions:
        sessions = HeterodoxOperator.list_sessions()
        if not sessions:
            print("No saved sessions.")
            return
        print(f"{'Session ID':<36} {'Date':<22} {'Model':<18} {'W':<6} Task")
        print("-" * 110)
        for s in sessions:
            print(f"{s['id']:<36} {s['created_at'][:19]:<22} {s['model']:<18} "
                  f"{s['windings_count']:<6} {s.get('task_preview', '')[:50]}")
        return

    model = _resolve_model(args.model)
    msgs, traj, offset, restored_sid = _restore_session(args)

    agent = HeterodoxOperator(
        model=model,
        max_windings=args.max_windings,
        max_think_tokens=args.max_tokens,
        base_url=args.base_url,
        api_key=args.api_key,
        verbose=not args.quiet,
        preloaded_messages=msgs,
        preloaded_trajectory=traj,
        starting_winding_offset=offset,
    )

    # ── Interactive mode ──
    if args.interactive or not args.task:
        print("═" * 72)
        print("  THE HETER⊙D⊙X — Interactive Mode (session-persistent)")
        print(f"  Model: {model}  |  Max windings: {args.max_windings}")
        print(f"  Session: {restored_sid[:24] + '…' if restored_sid else 'new'}")
        print("  Surfaces: Grammar core, mOMonadOS, m3iosis, Lean, ob3ect, para_vm")
        print("  Enter task → blank line submits. 'quit' or Ctrl-D exits.")
        print("═" * 72)

        turn = 0
        try:
            while True:
                task = _read_task()
                if task is None:
                    break
                if not task:
                    continue
                turn += 1

                result = asyncio.run(agent.run(task))
                print(f"\n{'─' * 52}")
                print(result)
                print(f"{'─' * 52}")
                if getattr(agent, "interrupted", False):
                    print("  [context held — your next entry continues this "
                          "trajectory; it does not start a new one]")
                _print_stats(agent)

                if not args.no_save:
                    sid = agent.save_session(
                        f"interactive[{turn}]: {task[:80]}",
                        tags=["heterodox", "interactive"],
                    )
                    print(f"  Session: {sid}")

                agent.carry_context_forward()
        except (EOFError, KeyboardInterrupt):
            pass
        print("\n[heter⊙d⊙x session ended]")
        return

    # ── Single-task mode ──
    result = asyncio.run(agent.run(args.task))
    print(f"\n{'─' * 72}")
    print(result)
    print(f"{'─' * 72}")
    _print_stats(agent)

    if not args.no_save:
        sid = agent.save_session(args.task, tags=["heterodox"])
        print(f"  Session saved: {sid}")

    if args.output:
        payload: Dict[str, Any] = {
            "specialist": "heterodox_operator",
            "session_id": agent._session_id,
            "task": args.task,
            "result": result,
            "structural_type": agent.structural_type,
            "trajectory": [
                {
                    "winding": c.winding,
                    "action": c.action_name,
                    "frobenius": c.frobenius_closed,
                    "done": c.done,
                }
                for c in agent.trajectory
            ],
        }
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
        print(f"  Trajectory saved to {args.output}")


if __name__ == "__main__":
    main()
