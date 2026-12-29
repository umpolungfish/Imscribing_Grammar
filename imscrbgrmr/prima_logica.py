"""Prima Logica carrier inside the generated Grammar dual frame.

The public value is one SIXTEEN_3 subset of (T, F, t, f).  Prima Logica's
internal carrier uses the isomorphic basis (N, T, F, B), with the joint map
N↦f, T↦t, F↦F, B↦T.  The map preserves information, truth, and
constructivity order.  The frame and carrier are emitted in the same
generation response; this module validates that joint carrier and computes
its append-only information walk.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

CANONICAL_LANES: Tuple[str, ...] = ("T", "F", "t", "f")
PHASES: Tuple[str, ...] = ("p00", "p10", "p01", "p11")


def _le_bit(a: bool, b: bool) -> bool:
    return not a or b


@dataclass(frozen=True)
class PrimaLogicaState:
    """One joint Prima Logica carrier value, represented by four memberships."""

    hasN: bool
    hasT: bool
    hasF: bool
    hasB: bool

    @classmethod
    def from_canonical(cls, lanes: Sequence[str]) -> "PrimaLogicaState":
        selected = frozenset(lanes)
        unknown = selected.difference(CANONICAL_LANES)
        if unknown:
            raise ValueError(f"unknown SIXTEEN_3 lane(s): {sorted(unknown)}")
        # The whole-state basis isomorphism is N↦f, T↦t, F↦F, B↦T.
        return cls(
            hasN="f" in selected,
            hasT="t" in selected,
            hasF="F" in selected,
            hasB="T" in selected,
        )

    def canonical(self) -> FrozenSet[str]:
        return frozenset(
            lane
            for lane, present in (
                ("T", self.hasB),
                ("F", self.hasF),
                ("t", self.hasT),
                ("f", self.hasN),
            )
            if present
        )

    def le_info(self, other: "PrimaLogicaState") -> bool:
        return all(_le_bit(a, b) for a, b in zip(self.bits(), other.bits()))

    def le_truth(self, other: "PrimaLogicaState") -> bool:
        # Transport of the canonical truth order through N↦f,T↦t,F↦F,B↦T.
        return (
            _le_bit(other.hasN, self.hasN)
            and _le_bit(self.hasT, other.hasT)
            and _le_bit(other.hasF, self.hasF)
            and _le_bit(self.hasB, other.hasB)
        )

    def le_constructivity(self, other: "PrimaLogicaState") -> bool:
        # Transport of the canonical constructivity order through the same map.
        return (
            _le_bit(other.hasN, self.hasN)
            and _le_bit(other.hasT, self.hasT)
            and _le_bit(self.hasF, other.hasF)
            and _le_bit(self.hasB, other.hasB)
        )

    def bits(self) -> Tuple[bool, bool, bool, bool]:
        return self.hasN, self.hasT, self.hasF, self.hasB

    def wind(self) -> "PrimaLogicaState":
        if not self.hasN:
            return PrimaLogicaState(True, self.hasT, self.hasF, self.hasB)
        if not self.hasT:
            return PrimaLogicaState(self.hasN, True, self.hasF, self.hasB)
        if not self.hasF:
            return PrimaLogicaState(self.hasN, self.hasT, True, self.hasB)
        if not self.hasB:
            return PrimaLogicaState(self.hasN, self.hasT, self.hasF, True)
        return self

    def split(self) -> Tuple["PrimaLogicaState", "PrimaLogicaState", "PrimaLogicaState"]:
        return (
            PrimaLogicaState(self.hasN, False, False, False),
            PrimaLogicaState(False, self.hasT, False, self.hasB),
            PrimaLogicaState(False, False, self.hasF, self.hasB),
        )

    @staticmethod
    def fuse(
        parts: Tuple["PrimaLogicaState", "PrimaLogicaState", "PrimaLogicaState"]
    ) -> "PrimaLogicaState":
        left, truth, falsity = parts
        return PrimaLogicaState(
            left.hasN, truth.hasT, falsity.hasF, truth.hasB and falsity.hasB
        )


def _lane_list(state: PrimaLogicaState) -> List[str]:
    return [lane for lane in CANONICAL_LANES if lane in state.canonical()]


def _trace(initial: PrimaLogicaState) -> Dict[str, Any]:
    current = initial
    completed = 0
    history: List[Dict[str, Any]] = []
    transitions: List[Dict[str, Any]] = []
    for phase_index, phase in enumerate(PHASES):
        split = current.split()
        following = current.wind()
        next_phase = PHASES[(phase_index + 1) % len(PHASES)]
        next_completed = completed + (1 if phase == "p11" else 0)
        history.append({
            "phase": phase,
            "completed_before": completed,
            "source": _lane_list(current),
            "split": [_lane_list(part) for part in split],
            "reassembles": PrimaLogicaState.fuse(split) == current,
        })
        transitions.append({
            "phase": phase,
            "next_phase": next_phase,
            "completed_before": completed,
            "completed_after": next_completed,
            "from": _lane_list(current),
            "to": _lane_list(following),
            "information_order": current.le_info(following),
            "truth_order": current.le_truth(following),
            "constructivity_order": current.le_constructivity(following),
        })
        completed = next_completed
        current = following

    return {
        "initial": _lane_list(initial),
        "final": _lane_list(current),
        "winding": {"phase": "p00", "completed": completed},
        "history": history,
        "transitions": transitions,
    }


def build_prima_logica_frame(imscription: Any, payload: Any) -> Dict[str, Any]:
    """Validate the jointly generated carrier and bind it to its six frame pairs."""
    if not isinstance(payload, dict):
        raise ValueError("the generated Grammar frame must include a prima_logica object")
    lanes = payload.get("state")
    if not isinstance(lanes, list) or any(not isinstance(x, str) for x in lanes):
        raise ValueError("prima_logica.state must be an array of SIXTEEN_3 lane labels")
    state = PrimaLogicaState.from_canonical(lanes)
    lanes = _lane_list(state)
    def slot_value(value: Any) -> Optional[str]:
        return getattr(value, "value", value)

    slots = {
        "⊢": ("dimensionality", slot_value(imscription.dimensionality)),
        "⊣": ("topology", slot_value(imscription.topology)),
        "≻": ("recognition_mode", slot_value(imscription.recognition_mode)),
        "≺": ("polarity", slot_value(imscription.polarity)),
        "⋈": ("fidelity", slot_value(imscription.fidelity)),
        "⊤": ("kinetic_character", slot_value(imscription.kinetic_character)),
        "∈": ("granularity", slot_value(imscription.granularity)),
        "∋": ("interaction_grammar", slot_value(imscription.grammar)),
        "⊙": ("criticality_phase", slot_value(imscription.criticality_phase)),
        "⊥": ("chirality", slot_value(imscription.chirality)),
        "⊞": ("stoichiometry", slot_value(imscription.stoichiometry)),
        "⊡": ("protection", slot_value(imscription.protection)),
    }
    dual_pairs = [
        {"operators": [left, right],
         "slots": [slots[left][0], slots[right][0]],
         "values": [slots[left][1], slots[right][1]]}
        for left, right in (
            ("⊢", "⊣"), ("≻", "≺"), ("⋈", "⊤"),
            ("∈", "∋"), ("⊙", "⊥"), ("⊞", "⊡"),
        )
    ]
    return {
        "frame": {
            "kind": "universal_dual_frame_SIC_POVM",
            "imscription": imscription.to_notation(),
            "dual_pairs": dual_pairs,
            "carrier": "SIXTEEN_3",
            "state": lanes,
        },
        "carrier": "SIXTEEN_3",
        "state": lanes,
        "reasoning": str(payload.get("reasoning", "")).strip(),
        "basis_transport": "N↦f, T↦t, F↦F, B↦T",
        "process": _trace(state),
        "process_kind": "append_only_information_walk",
        "formal_laws": [
            "information_order_transport",
            "truth_order_transport",
            "constructivity_order_transport",
            "split_fuse_transport",
            "information_walk_transport",
            "mu_delta",
            "wind_information_monotone",
            "advance_preserves_information",
            "run_four_carrier_total",
            "run_history_length",
        ],
    }
