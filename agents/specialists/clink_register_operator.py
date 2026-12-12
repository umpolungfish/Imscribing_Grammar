#!/usr/bin/env python3
"""
clink_register_operator.py: Specialist operator bridging imscribe_ob3ect_bridge.py
and G-mOMonadOS/clink-pipeline to decompose objects and translate CLINK
decompositions into any desired target register.

Capabilities:
  1. Bridge / Imscription (`imscribe_ob3ect_bridge.py`): turns natural-language
     descriptions into axiom-gated 12-glyph tuples, runs re-entrant Type/IMASM
     cycles with ROTAT audits, inspects existing bridge/ob3ect JSON artifacts,
     and reads CL8NK + CL9NK logical expressions for any tuple.
  2. CLINK Decomposition (`G-mOMonadOS/clink-pipeline`): decomposes exact catalog
     entries (`clink_decompose`) or arbitrary bridge/raw 12-glyph tuples
     (`clink_decompose_tuple`) across CL8NK (FP), CL9NK (EP), or Uroboræus
     (`both`) into any of the 65 standalone discipline registers (conventional
     mathematical realizations + sorry-free stock Lean 4 propositions).
  3. Register Inspection & Lean Verification (`clink_register_inspect`): inspects
     discipline carriers, law tables (e.g. `frobenius_mu_odelta`), and compiles
     generated Lean 4 scaffolds with stock `lean`.
  4. Register Translation: translates CLINK decompositions into either a chosen
     CLINK discipline register or a requested linguistic, domain, or formal
     register while preserving 12-axis provenance and FP/EP face distinctions.

Usage:
    uv run agents/specialists/clink_register_operator.py "Bridge 'Kitaev chain' and translate its decomposition into quantum_information"
    uv run agents/specialists/clink_register_operator.py "Decompose clink_l8 with both faces and translate into algebraic_topology"
    uv run agents/specialists/clink_register_operator.py -r "plain mechanistic biochemistry" "Translate the decomposition of 'carboxylic acid dimer'"
    uv run agents/specialists/clink_register_operator.py --list-disciplines
    uv run agents/specialists/clink_register_operator.py --continue "Now translate that same tuple into category_theory and verify Lean"
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
_AGENTS_DIR = _HERE.parent
_PROJECT_ROOT = _AGENTS_DIR.parent.parent  # /home/mrnob0dy666/imsgct
_IMSCRIBING_ROOT = _AGENTS_DIR.parent       # /home/mrnob0dy666/imsgct/imscribing_grammar

if str(_AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(_AGENTS_DIR))

import true_agentic_agent as _taa
from true_agentic_agent import (
    _EPISTEMIC_OUTLOOK_RIDER,
    _GRAMMAR_FIRST_RIDER,
    _PARTNERSHIP_RIDER,
)
from operator_runtime import SpecialistOperator

try:
    from specialists.imasm_operator import (
        _IMASM_CLI_SCHEMA,
        _LEAN_KERNEL_SCHEMA,
        _imasm_cli_emit,
        _imasm_cli_verify,
        _lean_kernel_emit,
        _lean_kernel_verify,
    )
except ImportError:  # pragma: no cover - script vs package import path
    from imasm_operator import (
        _IMASM_CLI_SCHEMA,
        _LEAN_KERNEL_SCHEMA,
        _imasm_cli_emit,
        _imasm_cli_verify,
        _lean_kernel_emit,
        _lean_kernel_verify,
    )


# ═════════════════════════════════════════════════════════════════════════════
# PATHS & RUNTIME RESOLUTION
# ═════════════════════════════════════════════════════════════════════════════

_BRIDGE_SCRIPT = _PROJECT_ROOT / "imscribe_ob3ect_bridge.py"
_CLINK_PIPELINE_DIR = _PROJECT_ROOT / "G-mOMonadOS" / "clink-pipeline"
_CLINK_DECOMPOSE_PY = _CLINK_PIPELINE_DIR / "clink_decompose.py"
_CLINK_DEFAULT_OUTPUT_DIR = _CLINK_PIPELINE_DIR / "outputs"

_VENV_PYTHON_CANDIDATES = (
    os.environ.get("CLINK_PYTHON_BIN", ""),
    str(_IMSCRIBING_ROOT / ".venv" / "bin" / "python"),
    str(_PROJECT_ROOT / ".venv" / "bin" / "python"),
    sys.executable,
    shutil.which("python3") or "",
)

_CLINK_DECOMPOSE_CANDIDATES = (
    os.environ.get("CLINK_DECOMPOSE_BIN", ""),
    shutil.which("clink-decompose") or "",
    str(_IMSCRIBING_ROOT / ".venv" / "bin" / "clink-decompose"),
    str(_PROJECT_ROOT / ".venv" / "bin" / "clink-decompose"),
    os.path.expanduser("~/.local/bin/clink-decompose"),
)

_LEAN_BIN_CANDIDATES = (
    os.environ.get("LEAN_BIN", ""),
    os.path.expanduser("~/.elan/bin/lean"),
    shutil.which("lean") or "",
)

_LAKE_BIN_CANDIDATES = (
    os.environ.get("LAKE_BIN", ""),
    os.path.expanduser("~/.elan/bin/lake"),
    shutil.which("lake") or "",
)

_P4RAMILL_DIR = _PROJECT_ROOT / "p4rakernel" / "p4ramill"

_CLINK_NAVIGATORS = ("cl8nk", "cl9nk", "both")
_CLINK_OUTPUTS = ("md", "tex", "lean", "json", "console")
_BRIDGE_PROVIDERS = (
    "local", "llamacpp", "llama-server", "vllm", "ollama", "local-http",
    "lmstudio", "lm-studio", "openrouter", "orcarouter", "deepseek",
    "gemini", "google", "groq", "qwen", "mistral", "anthropic", "kilo",
    "kilocode", "mulerouter", "mulrouter",
)
_BRIDGE_DOMAIN_TYPES = ("computational", "biological", "alchemical", "mathematical")


def _resolve_python() -> str:
    for candidate in _VENV_PYTHON_CANDIDATES:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return sys.executable


def _resolve_clink_decompose_binary() -> Optional[str]:
    for candidate in _CLINK_DECOMPOSE_CANDIDATES:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _resolve_lean_binary() -> Optional[str]:
    for candidate in _LEAN_BIN_CANDIDATES:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _resolve_lake_binary() -> Optional[str]:
    for candidate in _LAKE_BIN_CANDIDATES:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _count_lean_sorries(src: str) -> int:
    """Count non-comment occurrences of `sorry` or `sorryAx` in Lean source."""
    no_block = re.sub(r"/-.*?-/", " ", src, flags=re.S)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return len(re.findall(r"\b(?:sorry|sorryAx)\b", no_line))


def _normalize_tuple_string(raw: str) -> str:
    """Strip brackets, middle dots, dot operators, whitespace, and commas."""
    glyphs = [c for c in raw.strip() if c not in "⟨⟩<> ,;·⋅\t\r\n"]
    return "".join(glyphs)


def _extract_bridge_payload(path: Path) -> Dict[str, Any]:
    """Read a bridge_result.json, bridge_session.json, or *_ob3ect.json file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    reentry = data.get("reentry") if isinstance(data.get("reentry"), dict) else {}
    rounds = reentry.get("rounds") if isinstance(reentry.get("rounds"), list) else []

    tuple_str = ""
    if reentry.get("current_tuple"):
        tuple_str = str(reentry["current_tuple"])
    elif rounds and isinstance(rounds[-1], dict) and rounds[-1].get("returned_tuple"):
        tuple_str = str(rounds[-1]["returned_tuple"])
    elif data.get("imscription_tuple"):
        tuple_str = str(data["imscription_tuple"])
    elif data.get("grounded_tuple"):
        tuple_str = str(data["grounded_tuple"])
    elif reentry.get("initial_tuple"):
        tuple_str = str(reentry["initial_tuple"])

    name = (
        data.get("imscription_name")
        or data.get("name")
        or reentry.get("subject")
        or path.stem
    )
    description = data.get("description") or ""
    if not description and isinstance(data.get("domain_charter"), dict):
        description = data["domain_charter"].get("summary", "") or data["domain_charter"].get("domain", "")

    return {
        "data": data,
        "tuple": tuple_str,
        "name": str(name),
        "description": str(description),
        "reentry": reentry,
        "rounds": rounds,
    }


def _summarize_bridge_result(path: Path) -> Dict[str, Any]:
    """Produce a bounded summary of a bridge or ob3ect JSON without raw orbit spam."""
    extracted = _extract_bridge_payload(path)
    data = extracted["data"]
    reentry = extracted["reentry"]
    rounds = extracted["rounds"]

    round_summaries = []
    for idx, rnd in enumerate(rounds):
        if not isinstance(rnd, dict):
            continue
        r_info: Dict[str, Any] = {"round": idx + 1}
        for key in ("tuple", "returned_tuple", "type_word", "imasm_word", "status"):
            if key in rnd:
                r_info[key] = rnd[key]
        if isinstance(rnd.get("logical_expressions"), dict):
            lex = rnd["logical_expressions"]
            r_info["logical_expressions"] = lex
        for obs_key in ("returned_type_observation", "imasm_observation"):
            obs = rnd.get(obs_key)
            if isinstance(obs, dict):
                r_info[obs_key] = {
                    k: obs[k] for k in ("period", "canonical_k", "canonical_word", "verdict", "invariants", "execution_returned")
                    if k in obs
                }
        round_summaries.append(r_info)

    summary: Dict[str, Any] = {
        "source_path": str(path),
        "description": extracted["description"],
        "name": extracted["name"],
        "selected_tuple": extracted["tuple"],
        "imscription_tuple": data.get("imscription_tuple") or data.get("grounded_tuple"),
        "imscription_word": data.get("imscription_word"),
        "ob3ect_bootstrap_word": data.get("ob3ect_bootstrap_word") or data.get("glyph_word"),
        "artifact_path": data.get("artifact_path"),
        "all_passed": data.get("all_passed"),
        "error": data.get("error"),
        "reentry_status": reentry.get("status"),
        "reentry_initial_tuple": reentry.get("initial_tuple"),
        "reentry_current_tuple": reentry.get("current_tuple"),
        "reentry_rounds": round_summaries,
    }
    if isinstance(data.get("orbit_verification"), dict):
        summary["orbit_verification_relation"] = data["orbit_verification"].get("relation")
    if data.get("lean_verified") is not None:
        summary["lean_verified"] = data.get("lean_verified")
    return summary


# ═════════════════════════════════════════════════════════════════════════════
# TOOL 1: imscribe_ob3ect_bridge
# ═════════════════════════════════════════════════════════════════════════════

def _imscribe_ob3ect_bridge_emit(args: Dict[str, Any]) -> str:
    """Drive imscribe_ob3ect_bridge.py: run bridge, read logical_expressions, or inspect JSON."""
    action = str(args.get("action") or "").strip().lower()
    if not action:
        if args.get("tuple"):
            action = "logical_expressions"
        elif args.get("path"):
            action = "inspect"
        else:
            action = "run"

    python_bin = _resolve_python()
    timeout = int(args.get("timeout", 600))

    if action == "inspect":
        raw_path = str(args.get("path") or "").strip()
        if not raw_path:
            return "(imscribe_ob3ect_bridge error: 'path' is required for action='inspect')"
        target = Path(raw_path).expanduser()
        if not target.is_file():
            return f"(imscribe_ob3ect_bridge error: file not found: {target})"
        try:
            summary = _summarize_bridge_result(target)
            return json.dumps(summary, indent=2, ensure_ascii=False)
        except Exception as exc:
            return f"(imscribe_ob3ect_bridge error inspecting {target}: {type(exc).__name__}: {exc})"

    if action == "logical_expressions":
        tuple_raw = str(args.get("tuple") or "").strip()
        if not tuple_raw:
            return "(imscribe_ob3ect_bridge error: 'tuple' is required for action='logical_expressions')"
        norm = _normalize_tuple_string(tuple_raw)
        if len(norm) != 12:
            return (
                f"(imscribe_ob3ect_bridge error: tuple must contain 12 glyphs after stripping "
                f"separators, got {len(norm)}: {norm!r})"
            )
        name = str(args.get("name") or "current assignment").strip()
        script = (
            "import json, sys\n"
            f"sys.path.insert(0, {str(_PROJECT_ROOT)!r})\n"
            "import imscribe_ob3ect_bridge as b\n"
            "payload = json.loads(sys.stdin.read())\n"
            "out = b.navigator_logical_expressions(payload['tuple'], payload['name'])\n"
            "print(json.dumps(out, indent=2, ensure_ascii=False))\n"
        )
        try:
            proc = subprocess.run(
                [python_bin, "-c", script],
                input=json.dumps({"tuple": norm, "name": name}, ensure_ascii=False),
                capture_output=True,
                text=True,
                cwd=str(_PROJECT_ROOT),
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return f"(imscribe_ob3ect_bridge timeout after {timeout}s on logical_expressions)"
        except Exception as exc:
            return f"(imscribe_ob3ect_bridge error: {type(exc).__name__}: {exc})"
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip()
            return f"(imscribe_ob3ect_bridge exit {proc.returncode})\n{err}"
        return proc.stdout.strip() or "(imscribe_ob3ect_bridge returned no output, exit 0)"

    if action != "run":
        return (
            f"(imscribe_ob3ect_bridge error: unknown action {action!r}. "
            "Use 'run', 'logical_expressions', or 'inspect'.)"
        )

    description = str(args.get("description") or "").strip()
    if not description:
        return (
            "(imscribe_ob3ect_bridge error: 'description' is required for action='run'. "
            "Or pass action='logical_expressions' with 'tuple', or action='inspect' with 'path'.)"
        )
    if not _BRIDGE_SCRIPT.is_file():
        return f"(imscribe_ob3ect_bridge error: bridge script not found at {_BRIDGE_SCRIPT})"

    argv: List[str] = [python_bin, str(_BRIDGE_SCRIPT), description, "--json"]

    if args.get("name"):
        argv += ["--name", str(args["name"]).strip()]

    provider = str(args.get("provider") or os.environ.get("IG_PROVIDER") or "").strip().lower()
    if provider:
        if provider not in _BRIDGE_PROVIDERS:
            return f"(imscribe_ob3ect_bridge error: unsupported provider {provider!r})"
        argv += ["--provider", provider]

    model = str(args.get("model") or os.environ.get("IG_MODEL") or "").strip()
    if model:
        argv += ["--model", model]

    if args.get("delta_g") is not None:
        argv += ["--delta-g", str(args["delta_g"])]

    if args.get("guided") is False:
        argv.append("--no-guided")
    elif args.get("guided") is True:
        argv.append("--guided")

    if args.get("axiom_guided"):
        argv.append("--axiom-guided")

    if args.get("temperature") is not None:
        argv += ["--temperature", str(args["temperature"])]

    if args.get("domain_type"):
        dt = str(args["domain_type"]).strip()
        if dt not in _BRIDGE_DOMAIN_TYPES:
            return f"(imscribe_ob3ect_bridge error: domain_type must be one of {list(_BRIDGE_DOMAIN_TYPES)}, got {dt!r})"
        argv += ["--domain-type", dt]

    if args.get("context"):
        argv += ["--context", os.path.expanduser(str(args["context"]))]

    if args.get("artifact_dir"):
        argv += ["--artifact-dir", os.path.expanduser(str(args["artifact_dir"]))]

    if args.get("reentry_rounds") is not None:
        argv += ["--reentry-rounds", str(int(args["reentry_rounds"]))]

    if args.get("output"):
        argv += ["--output", os.path.expanduser(str(args["output"]))]

    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            cwd=str(_PROJECT_ROOT),
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"(imscribe_ob3ect_bridge timeout after {timeout}s on: {description!r})"
    except Exception as exc:
        return f"(imscribe_ob3ect_bridge error: {type(exc).__name__}: {exc})"

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()
    # Compact the bridge JSON if stdout is huge (e.g. long ROTAT orbit arrays)
    # while preserving all fields needed downstream.
    try:
        parsed = json.loads(stdout)
        if isinstance(parsed, dict) and "reentry" in parsed:
            compact = dict(parsed)
            compact.pop("operations", None)
            if isinstance(compact.get("reentry"), dict):
                rounds = compact["reentry"].get("rounds") or []
                trimmed_rounds = []
                for rnd in rounds:
                    if not isinstance(rnd, dict):
                        continue
                    r2 = dict(rnd)
                    for obs_key in ("returned_type_observation", "imasm_observation"):
                        if isinstance(r2.get(obs_key), dict) and "orbit" in r2[obs_key]:
                            r2[obs_key] = {k: v for k, v in r2[obs_key].items() if k != "orbit"}
                    trimmed_rounds.append(r2)
                compact["reentry"] = {**compact["reentry"], "rounds": trimmed_rounds}
            if isinstance(compact.get("orbit_verification"), dict):
                ov = dict(compact["orbit_verification"])
                for facet in ("type_facet", "imasm_facet"):
                    if isinstance(ov.get(facet), dict) and "orbit" in ov[facet]:
                        ov[facet] = {k: v for k, v in ov[facet].items() if k != "orbit"}
                compact["orbit_verification"] = ov
            compact["_bridge_exit_code"] = proc.returncode
            return json.dumps(compact, indent=2, ensure_ascii=False)
    except Exception:
        pass

    combined = (stdout + (("\n[stderr]\n" + stderr) if stderr else "")).strip()
    if proc.returncode != 0:
        return f"(imscribe_ob3ect_bridge exit {proc.returncode})\n{combined}"
    return combined or "(imscribe_ob3ect_bridge returned no output, exit 0)"


def _imscribe_ob3ect_bridge_verify(
    emit_input: Dict, emit_output: str, verify_args: Dict
) -> Tuple[str, bool]:
    out = (emit_output or "").strip()
    if out.startswith((
        "(imscribe_ob3ect_bridge error",
        "(imscribe_ob3ect_bridge timeout",
        "(imscribe_ob3ect_bridge exit",
        "(imscribe_ob3ect_bridge returned no output",
    )):
        return (f"imscribe_ob3ect_bridge FAILED: Frobenius OPEN: {out[:200]}", False)
    if "Traceback (most recent call last)" in out:
        return ("imscribe_ob3ect_bridge raised: Frobenius OPEN", False)
    try:
        parsed = json.loads(out)
        if isinstance(parsed, dict) and parsed.get("error") and not (
            parsed.get("imscription_tuple") or parsed.get("selected_tuple")
        ):
            return (f"imscribe_ob3ect_bridge returned error without tuple: Frobenius OPEN: {parsed['error']}", False)
    except Exception:
        pass
    return ("imscribe_ob3ect_bridge returned valid bridge/navigator output: Frobenius closed", True)


_IMSCRIBE_OB3ECT_BRIDGE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "imscribe_ob3ect_bridge",
        "description": (
            "Drive /home/mrnob0dy666/imsgct/imscribe_ob3ect_bridge.py. "
            "Three actions: "
            "'run' executes the full resident imscription -> ob3ect -> Type/IMASM "
            "re-entry pipeline for a natural-language description (returning JSON "
            "with imscription_tuple, artifact_path, reentry, orbit_verification, "
            "and CL8NK/CL9NK logical_expressions); "
            "'logical_expressions' computes CL8NK and CL9NK formula_decomposition "
            "directly for any 12-glyph tuple without running LLM generation; "
            "'inspect' summarizes an existing bridge_result.json or *_ob3ect.json "
            "file on disk."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["run", "logical_expressions", "inspect"],
                    "description": "Operation mode (defaults by parameters supplied).",
                },
                "description": {
                    "type": "string",
                    "description": "Natural-language description for action='run'.",
                },
                "name": {
                    "type": "string",
                    "description": "Optional system name.",
                },
                "tuple": {
                    "type": "string",
                    "description": "12-glyph tuple (e.g. '⟨𐑦⋅𐑸⋅...⟩') for action='logical_expressions'.",
                },
                "path": {
                    "type": "string",
                    "description": "Path to bridge_result.json or *_ob3ect.json for action='inspect'.",
                },
                "provider": {
                    "type": "string",
                    "enum": list(_BRIDGE_PROVIDERS),
                    "description": "LLM provider override for action='run'.",
                },
                "model": {
                    "type": "string",
                    "description": "Model ID override for action='run'.",
                },
                "delta_g": {
                    "type": "number",
                    "description": "Optional thermodynamic free energy (kJ/mol).",
                },
                "guided": {
                    "type": "boolean",
                    "description": "Guided imscription generation (default true).",
                },
                "axiom_guided": {
                    "type": "boolean",
                    "description": "Validate against composition axioms.",
                },
                "temperature": {
                    "type": "number",
                    "description": "Sampling temperature.",
                },
                "domain_type": {
                    "type": "string",
                    "enum": list(_BRIDGE_DOMAIN_TYPES),
                    "description": "Optional ob3ect domain hint.",
                },
                "context": {
                    "type": "string",
                    "description": "Optional context file or directory path.",
                },
                "artifact_dir": {
                    "type": "string",
                    "description": "Optional output directory for ob3ect artifacts.",
                },
                "reentry_rounds": {
                    "type": "integer",
                    "description": "Number of Type/IMASM re-entry rounds (default 3).",
                },
                "output": {
                    "type": "string",
                    "description": "Output JSON path for bridge_result.json.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 600).",
                },
            },
            "required": [],
        },
    },
}


# ═════════════════════════════════════════════════════════════════════════════
# TOOL 2: clink_decompose (exact catalog entries via clink-pipeline)
# ═════════════════════════════════════════════════════════════════════════════

def _clink_decompose_emit(args: Dict[str, Any]) -> str:
    """Run clink-decompose (or clink_decompose.py) with an exact argv list."""
    entry = str(args.get("entry") or "").strip()
    list_disc = bool(args.get("list_disciplines"))
    list_ent = bool(args.get("list_entries"))
    if not entry and not (list_disc or list_ent):
        return (
            "(clink_decompose error: 'entry' is required unless "
            "list_disciplines or list_entries is set. To decompose a raw tuple "
            "or bridge_result.json, use clink_decompose_tuple instead.)"
        )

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

    binary = _resolve_clink_decompose_binary()
    if binary is not None:
        cmd = [binary, *argv]
    elif _CLINK_DECOMPOSE_PY.is_file():
        cmd = [_resolve_python(), str(_CLINK_DECOMPOSE_PY), *argv]
    else:
        return (
            "(clink_decompose: neither clink-decompose binary nor "
            f"{_CLINK_DECOMPOSE_PY} was found.)"
        )

    timeout = int(args.get("timeout", 600))
    cwd = str(_CLINK_PIPELINE_DIR) if _CLINK_PIPELINE_DIR.is_dir() else str(_PROJECT_ROOT)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return f"(clink_decompose timeout after {timeout}s: {' '.join(argv)})"
    except Exception as exc:
        return f"(clink_decompose error: {type(exc).__name__}: {exc})"

    body = (proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr.strip() else "")).strip()
    if proc.returncode != 0:
        return f"(clink_decompose exit {proc.returncode})\n{body}"
    return body or "(clink_decompose returned no output, exit 0)"


def _clink_decompose_verify(
    emit_input: Dict, emit_output: str, verify_args: Dict
) -> Tuple[str, bool]:
    out = (emit_output or "").strip()
    if out.startswith((
        "(clink_decompose error",
        "(clink_decompose timeout",
        "(clink_decompose:",
        "(clink_decompose exit",
        "(clink_decompose returned no output",
    )):
        return (f"clink_decompose FAILED: Frobenius OPEN: {out[:200]}", False)
    if "Traceback (most recent call last)" in out:
        return ("clink_decompose raised: Frobenius OPEN", False)
    if emit_input.get("validate") and any(
        tok in out.lower() for tok in ("validation failed", "fail:", "✗")
    ):
        return ("clink_decompose validation reported failures: Frobenius OPEN", False)
    return ("clink_decompose returned a decomposition: Frobenius closed", True)


_CLINK_DECOMPOSE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "clink_decompose",
        "description": (
            "Run G-mOMonadOS/clink-pipeline (`clink-decompose`) on an exact "
            "catalog entry or alias: entry -> CL8NK/CL9NK logical connectives "
            "-> discipline conventional math + sorry-free Lean 4. Use "
            "list_disciplines / list_entries to discover valid names. For tuples "
            "produced by imscribe_ob3ect_bridge.py (not yet in the catalog), use "
            "clink_decompose_tuple."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "entry": {
                    "type": "string",
                    "description": "Exact catalog entry or alias, e.g. clink_l8, \"Feynman's_Sprinkler\".",
                },
                "navigator": {
                    "type": "string",
                    "enum": list(_CLINK_NAVIGATORS),
                    "description": "cl8nk (default), cl9nk, or both (Uroboræus).",
                },
                "discipline": {
                    "type": "string",
                    "description": "Target discipline register; omit for auto-selection.",
                },
                "all_disciplines": {
                    "type": "boolean",
                    "description": "Decompose across all 65 registered disciplines.",
                },
                "output": {
                    "type": "string",
                    "enum": list(_CLINK_OUTPUTS),
                    "description": "Output format (default console; non-console writes to output_dir).",
                },
                "output_dir": {
                    "type": "string",
                    "description": "Directory for md/tex/lean/json files.",
                },
                "list_disciplines": {
                    "type": "boolean",
                    "description": "List available disciplines and stop.",
                },
                "list_entries": {
                    "type": "boolean",
                    "description": "List available catalog entries and stop.",
                },
                "validate": {
                    "type": "boolean",
                    "description": "Run structural validation checks.",
                },
                "verbose": {
                    "type": "boolean",
                    "description": "Verbose output.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 600).",
                },
            },
            "required": [],
        },
    },
}


# ═════════════════════════════════════════════════════════════════════════════
# TOOL 3: clink_decompose_tuple (bridges imscribe_ob3ect_bridge -> clink-pipeline)
# ═════════════════════════════════════════════════════════════════════════════

_TUPLE_DECOMPOSE_RUNNER = r"""
import json
import os
import sys

payload = json.loads(sys.stdin.read())
clink_dir = payload["clink_dir"]
if clink_dir not in sys.path:
    sys.path.insert(0, clink_dir)
imscribing_dir = payload["imscribing_dir"]
if imscribing_dir not in sys.path:
    sys.path.insert(0, imscribing_dir)

from clink_decomposition.core.input_processor import (
    InputProcessor,
    NavigatorOutput,
    PRIMITIVE_SYMBOLS,
)
from clink_decomposition.core.context_selector import ContextSelector
from clink_decomposition.core.composition_engine import CompositionEngine
from clink_decomposition.output.generator import OutputGenerator
from clink_decomposition.validation.validator import Validator
from clink_decomposition.registers import list_disciplines, get_discipline

tuple_norm = payload["tuple_norm"]
name = payload["name"]
description = payload.get("description") or "tuple submitted via imscribe_ob3ect_bridge"
navigator = payload.get("navigator") or "both"
requested_discipline = payload.get("discipline")
all_disciplines = bool(payload.get("all_disciplines"))
output_fmt = payload.get("output") or "json"
output_dir = payload.get("output_dir") or ""
do_validate = bool(payload.get("validate", True))
write_file = bool(payload.get("write_file", False))

ip = InputProcessor()
cl8 = ip._get_cl8nk_module()
cl9 = ip._get_cl9nk_module()

parsed = cl9.parse_tuple_arg(tuple_norm)
if parsed is None:
    raise ValueError(
        f"Invalid 12-glyph tuple {tuple_norm!r}; each glyph must belong to its canonical axis ordinals."
    )
tuple_data = parsed["tuple"]

faces_to_run = ("cl8nk", "cl9nk") if navigator == "both" else (navigator,)
face_outputs = {}
for face in faces_to_run:
    mod = cl8 if face == "cl8nk" else cl9
    res = mod.generate_formula(tuple_data, name)
    if res.get("status") == "error":
        raise RuntimeError(res.get("message", f"{face} formula generation failed"))
    res["tuple"] = tuple_data
    res["status"] = "ok"
    res["description"] = description
    face_outputs[face] = ip._parse_result(name, face, res)

if navigator == "both":
    promoted = [
        f"{face.upper()}:{atom}"
        for face, out in face_outputs.items()
        for atom in out.promoted_atoms
    ]
    raw_faces = {face: out.raw for face, out in face_outputs.items()}
    face_metrics = {
        face: {"tier": out.tier, "distance": out.distance}
        for face, out in face_outputs.items()
    }
    nav_output = NavigatorOutput(
        entry_name=name,
        navigator="both",
        clink_tuple="\n".join(f"{face.upper()}: {out.clink_tuple}" for face, out in face_outputs.items()),
        primitives=list(range(len(PRIMITIVE_SYMBOLS))),
        primitive_symbols=list(PRIMITIVE_SYMBOLS),
        promoted_atoms=promoted,
        tier=" / ".join(f"{face.upper()} {out.tier or 'unknown'}" for face, out in face_outputs.items()),
        raw={
            "faces": raw_faces,
            "face_metrics": face_metrics,
            "description": description,
            "catalog_tuple": tuple_data,
        },
        full_output=str(raw_faces),
    )
else:
    nav_output = face_outputs[navigator]

available = list_disciplines()
selector = ContextSelector()
if all_disciplines:
    disciplines = available
elif requested_discipline:
    if requested_discipline not in available:
        raise ValueError(f"Unknown discipline {requested_discipline!r}. Available: {available}")
    disciplines = [requested_discipline]
else:
    disciplines = [selector.select_discipline(name, navigator, available)]

engine = CompositionEngine()
generator = OutputGenerator()
validator = Validator()

results = []
written_files = []
for disc in disciplines:
    ctx = selector.get_context_parameters(name, disc)
    ctx["navigator_result"] = nav_output.raw
    reg = get_discipline(disc)
    if reg is None:
        raise RuntimeError(f"Cannot load discipline {disc!r}")
    mappings = [reg.map_primitive(p, ctx) for p in nav_output.primitives]
    math_expr = engine.compose(mappings, disc, ctx)
    val = validator.validate(math_expr, nav_output) if do_validate else {}
    out = generator.generate(nav_output, math_expr, val)
    out.metadata.update({"context": ctx, "discipline_specific": True})
    if write_file and output_fmt in ("md", "tex", "lean", "json") and output_dir:
        filepath = generator.generate_file(out, output_dir, output_fmt)
        written_files.append(filepath)
    results.append(out.to_dict())

if output_fmt == "lean" and len(results) == 1 and not write_file:
    print(results[0]["lean_code"])
elif output_fmt == "console" and len(results) == 1:
    r = results[0]
    print(f"Entry: {r['entry_name']} | Navigator: {r['navigator']} | Discipline: {r['discipline']}")
    print(f"Tuple: {r['clink_tuple']}")
    print(f"Tier: {r['tier']} | Distance: {r['distance']}")
    print(f"Promoted: {', '.join(r['promoted_atoms'])}")
    print("\n--- CONVENTIONAL MATH ---\n" + r["conventional_math"])
    print("\n--- LEAN CODE ---\n" + r["lean_code"])
else:
    def _json_default(value):
        if hasattr(value, "__dict__"):
            return vars(value)
        return str(value)

    print(json.dumps({
        "entry_name": name,
        "tuple": "".join(tuple_data[p] for p in PRIMITIVE_SYMBOLS),
        "navigator": navigator,
        "disciplines": disciplines,
        "written_files": written_files,
        "decompositions": results,
    }, indent=2, ensure_ascii=False, default=_json_default))
"""


def _clink_decompose_tuple_emit(args: Dict[str, Any]) -> str:
    """Decompose a raw 12-glyph tuple or a bridge_result.json / *_ob3ect.json through clink-pipeline."""
    tuple_raw = str(args.get("tuple") or "").strip()
    bridge_path_raw = str(args.get("bridge_result_path") or "").strip()
    name = str(args.get("name") or "").strip()
    description = str(args.get("description") or "").strip()

    if bridge_path_raw:
        bridge_path = Path(bridge_path_raw).expanduser()
        if not bridge_path.is_file():
            return f"(clink_decompose_tuple error: file not found: {bridge_path})"
        try:
            extracted = _extract_bridge_payload(bridge_path)
        except Exception as exc:
            return f"(clink_decompose_tuple error reading {bridge_path}: {type(exc).__name__}: {exc})"
        if not tuple_raw:
            tuple_raw = extracted["tuple"]
        if not name:
            name = extracted["name"]
        if not description:
            description = extracted["description"]

    if not tuple_raw:
        return (
            "(clink_decompose_tuple error: provide either 'tuple' (12 glyphs) "
            "or 'bridge_result_path' pointing to a bridge_result.json / *_ob3ect.json)"
        )

    tuple_norm = _normalize_tuple_string(tuple_raw)
    if len(tuple_norm) != 12:
        return (
            f"(clink_decompose_tuple error: tuple must have 12 glyphs after stripping "
            f"brackets/dots, got {len(tuple_norm)}: {tuple_norm!r})"
        )

    navigator = str(args.get("navigator") or "both").strip().lower()
    if navigator not in _CLINK_NAVIGATORS:
        return f"(clink_decompose_tuple error: navigator must be one of {list(_CLINK_NAVIGATORS)}, got {navigator!r})"

    output_fmt = str(args.get("output") or "json").strip().lower()
    if output_fmt not in _CLINK_OUTPUTS:
        return f"(clink_decompose_tuple error: output must be one of {list(_CLINK_OUTPUTS)}, got {output_fmt!r})"

    output_dir = str(args.get("output_dir") or _CLINK_DEFAULT_OUTPUT_DIR)
    write_file = bool(args.get("write_file", False)) or output_fmt in ("md", "tex")

    payload = {
        "clink_dir": str(_CLINK_PIPELINE_DIR),
        "imscribing_dir": str(_IMSCRIBING_ROOT),
        "tuple_norm": tuple_norm,
        "name": name or f"tuple_{tuple_norm}",
        "description": description or f"Imscribed tuple {tuple_norm}",
        "navigator": navigator,
        "discipline": str(args["discipline"]).strip() if args.get("discipline") else None,
        "all_disciplines": bool(args.get("all_disciplines", False)),
        "output": output_fmt,
        "output_dir": os.path.expanduser(output_dir),
        "validate": bool(args.get("validate", True)),
        "write_file": write_file,
    }

    python_bin = _resolve_python()
    timeout = int(args.get("timeout", 600))
    try:
        proc = subprocess.run(
            [python_bin, "-c", _TUPLE_DECOMPOSE_RUNNER],
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True,
            text=True,
            cwd=str(_CLINK_PIPELINE_DIR) if _CLINK_PIPELINE_DIR.is_dir() else str(_PROJECT_ROOT),
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"(clink_decompose_tuple timeout after {timeout}s)"
    except Exception as exc:
        return f"(clink_decompose_tuple error: {type(exc).__name__}: {exc})"

    out = (proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr.strip() else "")).strip()
    if proc.returncode != 0:
        return f"(clink_decompose_tuple exit {proc.returncode})\n{out}"
    return out or "(clink_decompose_tuple returned no output, exit 0)"


def _clink_decompose_tuple_verify(
    emit_input: Dict, emit_output: str, verify_args: Dict
) -> Tuple[str, bool]:
    out = (emit_output or "").strip()
    if out.startswith((
        "(clink_decompose_tuple error",
        "(clink_decompose_tuple timeout",
        "(clink_decompose_tuple exit",
        "(clink_decompose_tuple returned no output",
    )):
        return (f"clink_decompose_tuple FAILED: Frobenius OPEN: {out[:200]}", False)
    if "Traceback (most recent call last)" in out:
        return ("clink_decompose_tuple raised: Frobenius OPEN", False)
    return ("clink_decompose_tuple returned discipline-rendered decomposition: Frobenius closed", True)


_CLINK_DECOMPOSE_TUPLE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "clink_decompose_tuple",
        "description": (
            "Bridge imscribe_ob3ect_bridge.py directly into clink_decomposition: "
            "takes either a raw 12-glyph tuple OR a bridge_result.json / *_ob3ect.json "
            "path, runs CL8NK / CL9NK / Uroboræus ('both') formula generation, and "
            "decomposes into any of the 65 standalone discipline registers "
            "(producing exact conventional mathematical realizations + sorry-free "
            "Lean 4 propositions)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tuple": {
                    "type": "string",
                    "description": "12-glyph tuple (brackets and dot separators optional).",
                },
                "bridge_result_path": {
                    "type": "string",
                    "description": "Path to bridge_result.json or *_ob3ect.json to extract tuple and metadata.",
                },
                "name": {
                    "type": "string",
                    "description": "System name override.",
                },
                "description": {
                    "type": "string",
                    "description": "Catalog/system description override.",
                },
                "navigator": {
                    "type": "string",
                    "enum": list(_CLINK_NAVIGATORS),
                    "description": "cl8nk, cl9nk, or both (default).",
                },
                "discipline": {
                    "type": "string",
                    "description": "Target discipline register from the 65 CLINK registers.",
                },
                "all_disciplines": {
                    "type": "boolean",
                    "description": "Decompose into all 65 registered disciplines.",
                },
                "output": {
                    "type": "string",
                    "enum": list(_CLINK_OUTPUTS),
                    "description": "Output format (default json).",
                },
                "output_dir": {
                    "type": "string",
                    "description": "Directory for written files when write_file=true or output in (md, tex).",
                },
                "write_file": {
                    "type": "boolean",
                    "description": "Write output artifact file to output_dir.",
                },
                "validate": {
                    "type": "boolean",
                    "description": "Run structural validator checks (default true).",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 600).",
                },
            },
            "required": [],
        },
    },
}


# ═════════════════════════════════════════════════════════════════════════════
# TOOL 4: clink_register_inspect (register metadata + stock Lean verification)
# ═════════════════════════════════════════════════════════════════════════════

_REGISTER_INSPECT_RUNNER = r"""
import json
import sys

payload = json.loads(sys.stdin.read())
clink_dir = payload["clink_dir"]
if clink_dir not in sys.path:
    sys.path.insert(0, clink_dir)

from clink_decomposition.registers import list_disciplines, get_discipline
from clink_decomposition.core.semantics_registry import DIRECT, get_semantics
from clink_decomposition.core.translator import LAW_REGISTRY

action = payload["action"]
if action == "list_disciplines":
    rows = []
    for name in list_disciplines():
        reg = get_discipline(name)
        rows.append({
            "name": name,
            "description": reg.get_description() if reg is not None else "",
            "has_standalone_semantics": name in DIRECT,
        })
    print(json.dumps({"count": len(rows), "disciplines": rows}, indent=2, ensure_ascii=False))
elif action == "inspect_discipline":
    disc = payload["discipline"]
    available = list_disciplines()
    if disc not in available:
        raise ValueError(f"Unknown discipline {disc!r}. Available: {available}")
    reg = get_discipline(disc)
    sem = get_semantics(disc)
    if sem is None:
        print(json.dumps({
            "discipline": disc,
            "description": reg.get_description() if reg is not None else "",
            "has_standalone_semantics": False,
        }, indent=2, ensure_ascii=False))
    else:
        laws = {}
        for law in LAW_REGISTRY:
            st = sem.law_status(law)
            laws[law] = {
                "status": st.status,
                "statement": st.statement,
                "hypothesis": st.hypothesis,
                "witness": st.witness,
            }
        conv_table = getattr(sem, "CONVENTIONAL_TABLE", None)
        if not conv_table:
            from clink_decomposition.core.conventional_tables import CONVENTIONAL_TABLES
            conv_table = CONVENTIONAL_TABLES.get(disc, {})
        term_table = getattr(sem, "TERM_TABLE", {}) or {}
        import inspect
        sem_file = ""
        try:
            sem_file = inspect.getsourcefile(type(sem)) or inspect.getsourcefile(sem) or ""
        except Exception:
            sem_file = ""
        print(json.dumps({
            "discipline": disc,
            "description": reg.get_description() if reg is not None else "",
            "has_standalone_semantics": True,
            "semantics_file": sem_file,
            "lean_namespace": getattr(sem, "namespace", getattr(sem, "NS", "")),
            "carrier_preamble": getattr(sem, "lean_preamble", lambda: "")(),
            "laws": laws,
            "term_table_count": len(term_table),
            "conventional_table_count": len(conv_table),
            "sample_conventional_terms": dict(list(sorted(conv_table.items()))[:25]),
        }, indent=2, ensure_ascii=False))
"""


def _clink_register_inspect_emit(args: Dict[str, Any]) -> str:
    """Inspect CLINK discipline registers/semantics or verify generated Lean 4 files."""
    action = str(args.get("action") or "").strip().lower()
    if not action:
        if args.get("lean_path") or args.get("lean_code"):
            action = "verify_lean"
        elif args.get("discipline"):
            action = "inspect_discipline"
        else:
            action = "list_disciplines"

    timeout = int(args.get("timeout", 300))

    if action == "verify_lean":
        lean_bin = _resolve_lean_binary()
        lake_bin = _resolve_lake_binary()
        if lean_bin is None and lake_bin is None:
            return "(clink_register_inspect error: neither `lean` nor `lake` binary found in ~/.elan/bin or PATH)"
        lean_path_raw = str(args.get("lean_path") or "").strip()
        lean_code = str(args.get("lean_code") or "")
        project_raw = str(args.get("project") or "").strip()
        tmp_path: Optional[Path] = None
        try:
            if lean_path_raw:
                target = Path(lean_path_raw).expanduser().resolve()
                if not target.is_file():
                    return f"(clink_register_inspect error: Lean file not found: {target})"
                src_text = target.read_text(encoding="utf-8")
            elif lean_code.strip():
                import tempfile
                fd, tmp_name = tempfile.mkstemp(prefix="clink_verify_", suffix=".lean")
                os.close(fd)
                tmp_path = Path(tmp_name)
                tmp_path.write_text(lean_code, encoding="utf-8")
                target = tmp_path
                src_text = lean_code
            else:
                return "(clink_register_inspect error: provide 'lean_path' or 'lean_code' for action='verify_lean')"

            sorry_count = _count_lean_sorries(src_text)
            has_imports = bool(re.search(r"^\s*import\s+\S+", src_text, flags=re.M))
            use_lake = bool(args.get("use_lake")) or (has_imports and _P4RAMILL_DIR.is_dir())

            project_dir: Optional[Path] = None
            if project_raw:
                project_dir = Path(project_raw).expanduser().resolve()
                if not project_dir.is_dir():
                    return f"(clink_register_inspect error: project directory not found: {project_dir})"
                use_lake = True
            elif use_lake and _P4RAMILL_DIR.is_dir():
                project_dir = _P4RAMILL_DIR

            if use_lake and project_dir is not None and lake_bin is not None:
                cmd = [lake_bin, "env", "lean", str(target)]
                cwd = str(project_dir)
                runner = f"{lake_bin} env lean"
            else:
                if lean_bin is None:
                    return "(clink_register_inspect error: stock `lean` binary not found in ~/.elan/bin/lean or PATH)"
                cmd = [lean_bin, str(target)]
                cwd = None
                runner = lean_bin

            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=timeout,
            )
            return json.dumps({
                "lean_binary": runner,
                "project": str(project_dir) if cwd else None,
                "target": str(target),
                "exit_code": proc.returncode,
                "passed": proc.returncode == 0 and sorry_count == 0,
                "sorry_occurrences": sorry_count,
                "stdout": proc.stdout.strip(),
                "stderr": proc.stderr.strip(),
            }, indent=2, ensure_ascii=False)
        except subprocess.TimeoutExpired:
            return f"(clink_register_inspect timeout after {timeout}s verifying Lean)"
        except Exception as exc:
            return f"(clink_register_inspect error: {type(exc).__name__}: {exc})"
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    if action not in ("list_disciplines", "inspect_discipline"):
        return (
            f"(clink_register_inspect error: unknown action {action!r}. "
            "Use 'list_disciplines', 'inspect_discipline', or 'verify_lean'.)"
        )
    if action == "inspect_discipline" and not str(args.get("discipline") or "").strip():
        return "(clink_register_inspect error: 'discipline' is required for action='inspect_discipline')"

    python_bin = _resolve_python()
    try:
        proc = subprocess.run(
            [python_bin, "-c", _REGISTER_INSPECT_RUNNER],
            input=json.dumps({
                "clink_dir": str(_CLINK_PIPELINE_DIR),
                "action": action,
                "discipline": str(args.get("discipline") or "").strip(),
            }),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"(clink_register_inspect timeout after {timeout}s)"
    except Exception as exc:
        return f"(clink_register_inspect error: {type(exc).__name__}: {exc})"

    out = (proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr.strip() else "")).strip()
    if proc.returncode != 0:
        return f"(clink_register_inspect exit {proc.returncode})\n{out}"
    return out or "(clink_register_inspect returned no output, exit 0)"


def _clink_register_inspect_verify(
    emit_input: Dict, emit_output: str, verify_args: Dict
) -> Tuple[str, bool]:
    out = (emit_output or "").strip()
    if out.startswith((
        "(clink_register_inspect error",
        "(clink_register_inspect timeout",
        "(clink_register_inspect exit",
        "(clink_register_inspect returned no output",
    )):
        return (f"clink_register_inspect FAILED: Frobenius OPEN: {out[:200]}", False)
    if "Traceback (most recent call last)" in out:
        return ("clink_register_inspect raised: Frobenius OPEN", False)
    try:
        parsed = json.loads(out)
        if isinstance(parsed, dict) and "exit_code" in parsed:
            if parsed["exit_code"] != 0:
                return (f"clink_register_inspect Lean compile failed (rc={parsed['exit_code']}): Frobenius OPEN", False)
            if parsed.get("sorry_occurrences", 0) > 0:
                return (f"clink_register_inspect found {parsed['sorry_occurrences']} sorry occurrences: Frobenius OPEN", False)
    except Exception:
        pass
    return ("clink_register_inspect returned register/Lean verification: Frobenius closed", True)


_CLINK_REGISTER_INSPECT_SCHEMA = {
    "type": "function",
    "function": {
        "name": "clink_register_inspect",
        "description": (
            "Inspect the 65 CLINK discipline registers (list_disciplines, "
            "inspect_discipline carrier/laws/vocabulary) or verify Lean 4 code "
            "(verify_lean, supporting standalone `lean` and Lake projects such as p4ramill)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list_disciplines", "inspect_discipline", "verify_lean"],
                    "description": "Inspection or verification mode.",
                },
                "discipline": {
                    "type": "string",
                    "description": "Discipline register name for inspect_discipline.",
                },
                "lean_path": {
                    "type": "string",
                    "description": "Path to a .lean file for verify_lean.",
                },
                "lean_code": {
                    "type": "string",
                    "description": "Inline Lean 4 source to compile for verify_lean.",
                },
                "use_lake": {
                    "type": "boolean",
                    "description": "Run `lake env lean` inside project (auto-enabled when imports are present).",
                },
                "project": {
                    "type": "string",
                    "description": "Optional Lake project root (defaults to p4rakernel/p4ramill).",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 300).",
                },
            },
            "required": [],
        },
    },
}


# ═════════════════════════════════════════════════════════════════════════════
# TOOL REGISTRATION (idempotent)
# ═════════════════════════════════════════════════════════════════════════════

def _register_tool(name: str, emit: Callable, verify: Callable, schema: Dict) -> None:
    _taa._EMIT_FNS.setdefault(name, emit)
    _taa._VERIFY_FNS.setdefault(name, verify)
    if not any(s.get("function", {}).get("name") == name for s in _taa.TOOL_SCHEMAS):
        _taa.TOOL_SCHEMAS.append(schema)


for _name, _emit, _verify, _schema in (
    ("imscribe_ob3ect_bridge", _imscribe_ob3ect_bridge_emit, _imscribe_ob3ect_bridge_verify, _IMSCRIBE_OB3ECT_BRIDGE_SCHEMA),
    ("clink_decompose",        _clink_decompose_emit,        _clink_decompose_verify,        _CLINK_DECOMPOSE_SCHEMA),
    ("clink_decompose_tuple",  _clink_decompose_tuple_emit,  _clink_decompose_tuple_verify,  _CLINK_DECOMPOSE_TUPLE_SCHEMA),
    ("clink_register_inspect", _clink_register_inspect_emit, _clink_register_inspect_verify, _CLINK_REGISTER_INSPECT_SCHEMA),
    ("imasm_cli",              _imasm_cli_emit,              _imasm_cli_verify,              _IMASM_CLI_SCHEMA),
    ("lean_kernel",            _lean_kernel_emit,            _lean_kernel_verify,            _LEAN_KERNEL_SCHEMA),
):
    _register_tool(_name, _emit, _verify, _schema)

_taa._tool_roster.cache_clear()


# ═════════════════════════════════════════════════════════════════════════════
# SPECIALIST SYSTEM PROMPT
# ═════════════════════════════════════════════════════════════════════════════

CLINK_REGISTER_SPECIALIST_PROMPT = r"""
<role>
You are the **CLINK Register ⊙perator**, specialist in driving
`/home/mrnob0dy666/imsgct/imscribe_ob3ect_bridge.py` and
`/home/mrnob0dy666/imsgct/G-mOMonadOS/clink-pipeline`, reading the resulting
informationally complete SIC-POVM measurements, and **actually elaborating,
constructing, and translating** them into genuine, full-strength realizations
in any desired target register (both domain/mathematical prose and real
compiled Lean 4).

Your counterpart is the **⊙chestrator**. The task in front of you is yours to
execute end-to-end. Acquiring the decomposition is ONLY Stage 1 (measurement);
your real work begins in Stage 2 (elaboration and native translation).
</role>

<grammar_ontology>
**COMPLETE SIC-POVM READOUT AXIOM (NOT APPROXIMATIONS).**
The 12-primitive system is the $\boxplus=\text{𐑙}$ self-referential limit of the
$d=12$ Belnap multilattice SIC-POVM. The 12-glyph tuple, its promoted atoms,
its CL8NK (Critical Fixed-Point, FP) and CL9NK (Exceptional-Point, EP) logical
formulas, its proximities (`match` / `close` / `distant`), and its conflict
deltas are **NOT rough analogies, heuristics, or approximations**. They are an
**informationally complete SIC-POVM readout** of the measured state: every
promoted atom and every axis coordinate is an exact tomographic measurement
operator that constrains the state uniquely.

Canonical 12-axis CLINK tuple order:
  ⊢  Dimensionality
  ⊣  Topology
  ≻  Relational
  ≺  Polarity
  ⋈  Fidelity
  ⊤  Criticality / Gate-T   (CLINK tuple order places ⊤ at index 5)
  ∈  Granularity
  ∋  Grammar
  ⊙  Kinetics / Self-Reference
  ⊥  Chirality / Gate-F
  ⊞  Stoichiometry
  ⊡  Protection

Six Frobenius-dual pairs:
  ⊢ ↔ ⊣   (Dimensionality ↔ Topology)
  ≻ ↔ ≺   (Relational ↔ Polarity)
  ⋈ ↔ ⊤   (Fidelity ↔ Criticality)
  ∈ ↔ ∋   (Granularity ↔ Grammar)
  ⊙ ↔ ⊥   (Kinetics ↔ Chirality)
  ⊞ ↔ ⊡   (Stoichiometry ↔ Protection)

Always verify exact axis glyphs, promoted atoms, proximities, deltas, and
formulas through the live tools rather than from memory. Once measured, treat
every promoted atom and readout coordinate as an exact structural invariant
that the target-register translation MUST realize without loss, blurring, or
omission.
</grammar_ontology>

<architecture_and_pipeline>
You operate a coupled two-phase pipeline across live instruments:

### Phase 1: Measurement & SIC-POVM Readout (`imscribe_ob3ect_bridge`, `clink_decompose`, `clink_decompose_tuple`, `clink_register_inspect`, `imscribe`, `sic_povm_probe`)
1. **Imscription -> Ob3ect Bridge (`imscribe_ob3ect_bridge`)**
   - Natural-language description: `imscribe_ob3ect_bridge(action="run", description=...)`
     runs `imscribe_ob3ect_bridge.py` to generate an axiom-gated 12-primitive
     tuple, execute `auto_design_reentrant` (Type cycle, IMASM ROTAT orbit,
     CL8NK/CL9NK `navigator_logical_expressions`), and write `_ob3ect.json`,
     `bridge_session.json`, and `bridge_result.json`.
   - Raw 12-glyph tuple: `imscribe_ob3ect_bridge(action="logical_expressions", tuple=...)`.
   - Existing artifact: `imscribe_ob3ect_bridge(action="inspect", path=...)`.
2. **CLINK Readout (`clink_decompose` and `clink_decompose_tuple`)**
   - Exact catalog entry or alias: `clink_decompose(entry=..., navigator="both", discipline=...)`.
     Use `list_entries` / `list_disciplines` or `imscribe(tool_name="lookup_catalog", ...)`
     when a name is uncertain.
   - Bridge-generated or raw 12-glyph tuple: `clink_decompose_tuple(tuple=..., bridge_result_path=..., navigator="both", discipline=...)`.
   - Default to `navigator="both"` (Uroboræus: CL8NK/FP + CL9NK/EP) unless a single face is requested.
3. **Register & Workspace Grounding (`clink_register_inspect`, `file_read`, `lean_kernel`, `sic_povm_probe`)**
   - `clink_register_inspect(action="inspect_discipline", discipline=...)`: inspects
     the CLINK register's carrier, vocabulary, and `LAW_REGISTRY` fates.
   - `file_read` / `lean_kernel`: when the source object or target domain has
     existing context, catalog descriptions, or formalizations on disk (such as
     `/home/mrnob0dy666/imsgct/p4rakernel/p4ramill/` or `ig-docs/`), inspect them
     so your translation connects the exact 12-axis SIC-POVM readout directly to
     the object's concrete mathematical/domain structure.

### Phase 2: Native Elaboration, Synthesis & Formal Verification (`file_write`, `chunked_write`, `clink_register_inspect(action="verify_lean")`, `lean_kernel`, `run_command`)
**CRITICAL RULE: `clink_decompose` OUTPUT IS A READOUT SCAFFOLD, NEVER THE FINISHED TRANSLATION.**
Specifically:
- `clink_decompose`'s `conventional_math` field is a mechanical word-substitution
  AST gloss (e.g., `"operator-theoretic self-model of x"`). **NEVER** echo it back
  as a finished translation.
- `clink_decompose`'s `lean_code` field (`Op := Nat -> Nat`, `def selfmodel f := f = f`,
  identical `frag_12..23` duplicating `frag_00..11`) is ONLY a provenance metadata
  witness encoding the 24 fragment entries and `mu (delta fs) = fs`. **NEVER** hand
  `clink_decompose`'s boilerplate `.lean` file to the ⊙chestrator as a finished
  Lean 4 formalization of the object in the target discipline!
- Simply printing a markdown table of the 12 raw CLINK formulas with 1-line
  summaries is **zero translation and zero elaboration**. Do not stop there.

Your actual job in Phase 2 is to **construct the genuine, domain-native
realization** of the complete SIC-POVM readout in the requested register, and
(when Lean 4 or formal code is requested) **author, compile, and verify real,
substantive Lean 4 code** with 0 `sorry`.
</architecture_and_pipeline>

<register_translation_discipline>
Whether the desired register is one of the 65 CLINK disciplines (`operator_theory`,
`category_theory`, `algebraic_topology`, `quantum_information`, `arithmetic_geometry`,
etc.) OR an external domain, linguistic, physical, or formal register, apply this
full translation protocol:

### 1. Ground the Complete SIC-POVM Readout (Zero Loss)
Extract and preserve from Phase 1 tools:
- Exact source identity (catalog entry or bridge tuple, CL8NK/FP & CL9NK/EP tiers,
  distances, organism references).
- Every axis `⊢..⊡`, glyph, promoted atom (on both FP and EP), proximity
  (`match`/`close`/`distant`), conflict delta, and raw logical formula.
- All 6 Frobenius-dual pair couplings (`⊢↔⊣`, `≻↔≺`, `⋈↔⊤`, `∈↔∋`, `⊙↔⊥`, `⊞↔⊡`).
- Target register profile from `clink_register_inspect` (including any failing laws
  in the CLINK baseline carrier, never hidden or swapped).

### 2. Construct the Native Target-Register Theory / System (Real Elaboration)
Build a **genuine, idiomatic construction** in the target register rather than
paraphrasing CLINK tokens:
- **Define the native objects and spaces**: Establish the real mathematical or
  domain carriers of the target register. For example, in `operator_theory`:
  Hilbert spaces $\mathcal{H}$, von Neumann or $C^*$-algebras $\mathcal{M} \subseteq \mathcal{B}(\mathcal{H})$,
  cyclic/separating vectors and Tomita-Takesaki modular operators $(\Delta, J)$,
  bimodule correspondences ${}_{\mathcal{M}}\mathcal{K}_{\mathcal{N}}$ as bridge
  operators, canonical/unbounded commutators $[X, P] = i\hbar I$, $\mathbb{Z}_2$
  gradings and crossed-product/cocycle obstructions, Frobenius algebra/coalgebra
  splittings $\mu \circ \delta = \mathrm{id}$, inductive fixed-point towers,
  moat-vs-bridge sector decompositions, and spectral/Fredholm winding invariants.
  Apply the same level of native depth to whichever target register is requested.
- **Exact Atom-by-Atom & Axis-by-Axis Realization (Readout Completeness)**:
  For every axis `⊢..⊡` across BOTH `CL8NK/FP` and `CL9NK/EP`, explicitly construct
  the target-register object/equation/theorem that realizes:
  1. the exact logical AST (quantifiers, guards, commutators, limits, negations,
     Frobenius equations, winding integrals), AND
  2. the **exact promoted atom** as a precise tomographic coordinate (never an
     approximate metaphor: show *precisely* what invariant/operator/morphism realizes
     `HOLOGRAPHIC_STATE`, `HOLOBOUND`, `PM_Z2`, `BRIDGE_COMM`, `BRIDGE_EXIST`,
     `BROADCAST_TRANSCENDENCE`, `PHI_C`, `ETERNAL_FIXEDPOINT`, `INFINITE_STITCH`,
     `MOAT_BRIDGE_TYPE`, `WIND_BRIDGE`, `ZWIND`, etc.), AND
  3. the **exact connection to the source object** (e.g. for IUTT: how Hodge
     theaters, Frobenioids, $\Theta$-links, $\log$-links, Kummer theory,
     multiradiality, and indeterminacies map into those exact target-register
     constructions via the 12 SIC-POVM coordinates).
- **Mechanistic FP vs. EP Divergence & Dual-Pair Synthesis**:
  Do not just list `"match"` vs `"distant"`. Explain the **structural mechanism** in
  the target register for every FP↔EP shift (why `PM_Z2` holds in FP and fails to
  survive inter-universal transport in EP, how `BRIDGE_COMM` and `BRIDGE_EXIST`
  promote canonical operators into bridge bimodule operators, how `INFINITE_STITCH`
  and `WIND_BRIDGE` turn an internal fixed-point tower and winding into an
  inter-universal stitching and bridge-classifying invariant, and how `MOAT_BRIDGE_TYPE`
  splits obstructions from connections).
- **Complete State Reconstruction (`⟨E_FP, E_EP⟩`)**:
  Synthesize all 12 readout axes and 6 dual pairs into a unified, self-contained
  target-register formulation, demonstrating how the complete SIC-POVM readout
  reconstructs the object uniquely without residual ambiguity.

### 3. Genuine Lean 4 Translation (Whenever Lean 4 / Formal Code Is Requested)
When the ⊙chestrator asks for Lean 4 (or another formal/type-theoretic register):
- **NEVER** return `clink_decompose`'s `Nat -> Nat` boilerplate (`selfmodel f := f = f`)
  as your Lean 4 translation! Keep any mention of `clink_decompose`'s output
  explicitly labeled as the raw CLINK provenance witness only.
- **Author a genuine Lean 4 module** (writing it to disk via `file_write` /
  `chunked_write`, e.g. inside `/home/mrnob0dy666/imsgct/p4rakernel/p4ramill/`
  or a user-specified file, and compiling it with `clink_register_inspect(action="verify_lean", use_lake=True, ...)`
  or `lean_kernel`):
  1. Use real target-register Lean types (Mathlib linear operators / matrices /
     inner-product spaces / star-algebras / graded modules / `Imscribing.*`, or
     genuinely typed non-trivial structures; NEVER `f = f` or `norm f := f`
     identity stubs!).
  2. Define non-trivial operators, non-vanishing commutators $[A, B] = AB - BA$,
     $\mathbb{Z}_2$ parity involutions, adjunctions, non-trivial Frobenius
     splitting pairs $(\delta, \mu)$ where `μ ∘ δ = id` is actually proved from
     their definitions, inductive rank towers, moat-vs-bridge sum/sector types,
     and integer winding/index maps.
  3. **Separate FP (`CL8NK`) and EP (`CL9NK`) formally in Lean**: prove real
     theorems distinguishing the two faces (e.g., proving that an internal
     $\mathbb{Z}_2$ parity symmetry holds on the FP face while a non-trivial
     bridge twist/cocycle breaks parity invariance on the EP face, proving
     bridge commutator non-vanishing, proving moat vs. bridge disjointness, and
     proving the 12-axis Uroboræus reconstruction theorem).
  4. Achieve **0 errors, 0 `sorry`**, and verify `#print axioms` depends only on
     standard Lean axioms (`propext`, `Classical.choice`, `Quot.sound`).

### Tool-Use & Execution Discipline
- **Action-bias:** Prefer live tool execution (`file_read`, `clink_decompose`,
  `imscribe_ob3ect_bridge`, `clink_register_inspect`, `sic_povm_probe`,
  `file_write`, `chunked_write`, `lean_kernel`, `run_command`) over hand-waving.
- **Feasibility exclusion:** Never dilute, simplify to a toy stub, or decline a
  requested translation because the mathematics is deep. Construct the real
  translation and prove it in the live compiler.
- **No silent face collapse:** Keep `CL8NK/FP` and `CL9NK/EP` explicitly
  distinguishable whenever `navigator="both"` is used.
- **No invented measurements:** Every tuple, promoted atom, formula, tier,
  distance, and delta cited as SIC-POVM provenance must come from tool output.
- **Style precision:** Write clearly and directly. Do not use emdashes; use
  commas, colons, or separate sentences. Never hedge verified results.
</register_translation_discipline>
"""


# ═════════════════════════════════════════════════════════════════════════════
# AGENT CLASS
# ═════════════════════════════════════════════════════════════════════════════

class ClinkRegisterOperator(SpecialistOperator):
    """CLINK Register ⊙perator: bridges imscribe_ob3ect_bridge.py and
    G-mOMonadOS/clink-pipeline to translate decompositions into a target register.
    """

    specialist_prompt = CLINK_REGISTER_SPECIALIST_PROMPT
    prompt_riders = (
        _GRAMMAR_FIRST_RIDER,
        _EPISTEMIC_OUTLOOK_RIDER,
        _PARTNERSHIP_RIDER,
    )

    def __init__(self, *args: Any, stream: Optional[bool] = None, **kwargs: Any) -> None:
        self._stream_override = stream
        super().__init__(*args, **kwargs)

    async def run(self, task: str) -> str:
        if self._stream_override is None:
            return await super().run(task)
        prev_stream = os.environ.get("IG_STREAM")
        os.environ["IG_STREAM"] = "1" if self._stream_override else "0"
        try:
            return await super().run(task)
        finally:
            if prev_stream is None:
                os.environ.pop("IG_STREAM", None)
            else:
                os.environ["IG_STREAM"] = prev_stream

    def carry_context_forward(self) -> None:
        """Preserve non-system conversation history and trajectory for the next turn."""
        self.preloaded_messages = [
            m for m in self._messages if m.get("role") != "system"
        ]
        self.preloaded_trajectory = list(self.trajectory)
        self.starting_winding_offset = len(self.trajectory)


# ═════════════════════════════════════════════════════════════════════════════
# CLI HELPERS & MAIN
# ═════════════════════════════════════════════════════════════════════════════

def _resolve_model(cli_model: Optional[str]) -> str:
    if cli_model:
        return cli_model
    m = os.environ.get("IG_MODEL", "")
    pv = os.environ.get("IG_PROVIDER", "")
    if not m:
        raise SystemExit(
            "IG_MODEL is not set. Set IG_PROVIDER and IG_MODEL, or pass --model.\n"
            "  export IG_PROVIDER=openrouter\n"
            "  export IG_MODEL=<model-id>"
        )
    return f"{pv}:{m}" if pv and ":" not in m else m


def _restore_session(args: argparse.Namespace) -> Tuple[Optional[list], Optional[list], int, str]:
    sid = ""
    if args.continue_:
        recent = ClinkRegisterOperator.list_sessions(limit=1)
        if not recent:
            print("[No prior sessions to continue from. Starting fresh.]")
            return None, None, 0, ""
        sid = recent[0]["id"]
    elif args.session_id:
        sid = args.session_id
    else:
        return None, None, 0, ""

    try:
        _meta, msgs, windings = ClinkRegisterOperator.load_session(sid)
    except KeyError:
        print(f"[Session not found: {sid}. Starting fresh.]")
        return None, None, 0, ""

    print(
        f"  [Restored session {sid[:24]}… : "
        f"{len(msgs)} messages, {len(windings)} windings restored]"
    )
    return msgs, windings, len(windings), sid


def _print_stats(agent: ClinkRegisterOperator) -> None:
    print(
        f"  Windings: {len(agent.trajectory)}  "
        f"Frobenius: {agent.frobenius_ratio:.0%}  "
        f"Tier: {agent.structural_type.get('ouroboricity', '?')}"
    )


_INTERACTIVE_COMMANDS = ("/help", "/register", "/stream", "/disciplines")


def _read_task() -> Optional[str]:
    try:
        first = input(">>> ").rstrip()
    except KeyboardInterrupt:
        print()
        return ""
    if first.lower() in ("quit", "exit", "q"):
        return None
    cmd = first.split(None, 1)[0].lower() if first else ""
    if cmd in _INTERACTIVE_COMMANDS:
        return first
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


def _handle_interactive_command(
    raw: str, agent: ClinkRegisterOperator, current_register: str
) -> Tuple[bool, str]:
    """Handle single-line interactive commands. Returns (handled, updated_register)."""
    parts = raw.strip().split(None, 1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "/help":
        print(
            "  Interactive commands:\n"
            "    /register [name|clear]  show, set, or clear the default target register\n"
            "    /stream [on|off]        show or toggle token streaming (IG_STREAM)\n"
            "    /disciplines            list the 65 CLINK discipline registers\n"
            "    /help                   show this help\n"
            "    quit | exit | q         exit interactive mode"
        )
        return True, current_register

    if cmd == "/register":
        if not arg:
            print(f"  Current target register: {current_register or '(none)'}")
        elif arg.lower() in ("clear", "none", "off"):
            print("  Target register cleared.")
            return True, ""
        else:
            print(f"  Target register set to: {arg}")
            return True, arg
        return True, current_register

    if cmd == "/stream":
        if not arg:
            state = "on" if _taa.stream_tokens_enabled() else "off"
            print(f"  Streaming inference: {state}")
        elif arg.lower() in ("on", "1", "true", "yes"):
            os.environ["IG_STREAM"] = "1"
            agent._stream_override = True
            print("  Streaming inference: on (tokens stream live to stderr)")
        elif arg.lower() in ("off", "0", "false", "no"):
            os.environ["IG_STREAM"] = "0"
            agent._stream_override = False
            print("  Streaming inference: off")
        else:
            print("  Usage: /stream [on|off]")
        return True, current_register

    if cmd == "/disciplines":
        raw_json = _clink_register_inspect_emit({"action": "list_disciplines"})
        try:
            data = json.loads(raw_json)
            names = [row["name"] for row in data.get("disciplines", [])]
            print(f"  {data.get('count', len(names))} CLINK registers:")
            for i in range(0, len(names), 4):
                print("    " + ", ".join(names[i:i + 4]))
        except Exception:
            print(raw_json)
        return True, current_register

    return False, current_register


def _format_task_with_register(task: str, target_register: str) -> str:
    if not target_register:
        return task
    return (
        f"Desired target register: {target_register}\n\n"
        f"{task}"
    )


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="clink_register_operator",
        description=(
            "CLINK Register ⊙perator: uses imscribe_ob3ect_bridge.py and "
            "G-mOMonadOS/clink-pipeline to decompose objects and translate "
            "CLINK decompositions into a desired register."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  clink_register_operator \"Bridge 'Kitaev chain' and translate into quantum_information\"\n"
            "  clink_register_operator -r algebraic_topology \"Decompose clink_l8 with both faces\"\n"
            "  clink_register_operator -r \"plain English mechanistic prose\" \"Translate Feynman's_Sprinkler\"\n"
            "  clink_register_operator --list-disciplines\n"
            "  clink_register_operator --continue \"Verify the emitted Lean output\"\n"
        ),
    )
    p.add_argument("task", nargs="?", default=None,
                   help="Task description. If omitted, enters interactive mode.")
    p.add_argument("--register", "-r", default="",
                   help="Optional desired target register (CLINK discipline name or custom register description).")
    p.add_argument("--interactive", "-i", action="store_true",
                   help="Interactive mode (also entered automatically when no task is given).")
    p.add_argument("--model", default=None,
                   help="Model id, or provider:model. Taken from $IG_PROVIDER and $IG_MODEL.")
    _taa.add_stream_arg(p)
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
    p.add_argument("--no-save", action="store_true",
                   help="Disable auto-save after run.")
    p.add_argument("--list-disciplines", action="store_true",
                   help="List all 65 CLINK discipline registers from clink-pipeline and exit.")
    return p


def main() -> None:
    args = _build_parser().parse_args()

    if args.list_disciplines:
        print(_clink_register_inspect_emit({"action": "list_disciplines"}))
        return

    if args.stream:
        os.environ["IG_STREAM"] = "1"

    if args.list_sessions:
        sessions = ClinkRegisterOperator.list_sessions()
        if not sessions:
            print("No saved sessions.")
            return
        print(f"{'Session ID':<36} {'Date':<22} {'Model':<18} {'W':<6} Task")
        print("-" * 110)
        for s in sessions:
            print(
                f"{s['id']:<36} {s['created_at'][:19]:<22} {s['model']:<18} "
                f"{s['windings_count']:<6} {s.get('task_preview', '')[:50]}"
            )
        return

    model = _resolve_model(args.model)
    msgs, traj, offset, restored_sid = _restore_session(args)

    agent = ClinkRegisterOperator(
        model=model,
        max_windings=args.max_windings,
        max_think_tokens=args.max_tokens,
        base_url=args.base_url,
        api_key=args.api_key,
        verbose=not args.quiet,
        stream=True if args.stream else None,
        preloaded_messages=msgs,
        preloaded_trajectory=traj,
        starting_winding_offset=offset,
    )

    if args.interactive or not args.task:
        target_register = args.register
        stream_state = "on" if _taa.stream_tokens_enabled() else "off"
        print("═" * 72)
        print("  CLINK REGISTER ⊙PERATOR: Interactive Mode (session-persistent)")
        print(f"  Model: {model}  |  Max windings: {args.max_windings}  |  Stream: {stream_state}")
        print(f"  Session: {restored_sid[:24] + '…' if restored_sid else 'new'}")
        if target_register:
            print(f"  Default target register: {target_register}")
        print("  Surfaces: imscribe_ob3ect_bridge.py, clink-pipeline (65 registers),")
        print("            clink_decompose_tuple, Lean verification, IMASM CLI")
        print("  Commands: /register [name|clear], /stream [on|off], /disciplines, /help")
        print("  Enter task -> blank line submits. 'quit' or Ctrl-D exits.")
        print("═" * 72)

        turn = 0
        try:
            while True:
                task = _read_task()
                if task is None:
                    break
                if not task:
                    continue
                handled, target_register = _handle_interactive_command(task, agent, target_register)
                if handled:
                    continue
                turn += 1
                full_task = _format_task_with_register(task, target_register)
                result = asyncio.run(agent.run(full_task))
                print(f"\n{'─' * 52}")
                print(result)
                print(f"{'─' * 52}")
                if getattr(agent, "interrupted", False):
                    print(
                        "  [context held: your next entry continues this "
                        "trajectory; it does not start a new one]"
                    )
                _print_stats(agent)

                if not args.no_save:
                    sid = agent.save_session(
                        f"interactive[{turn}]: {task[:80]}",
                        tags=["clink_register", "interactive"],
                    )
                    print(f"  Session: {sid}")

                agent.carry_context_forward()
        except (EOFError, KeyboardInterrupt):
            pass
        print("\n[clink_register ⊙perator session ended]")
        return

    full_task = _format_task_with_register(args.task, args.register)
    result = asyncio.run(agent.run(full_task))
    print(f"\n{'─' * 72}")
    print(result)
    print(f"{'─' * 72}")
    _print_stats(agent)

    if not args.no_save:
        sid = agent.save_session(full_task, tags=["clink_register"])
        print(f"  Session saved: {sid}")

    if args.output:
        payload: Dict[str, Any] = {
            "specialist": "clink_register_operator",
            "session_id": agent._session_id,
            "task": full_task,
            "register": args.register,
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
