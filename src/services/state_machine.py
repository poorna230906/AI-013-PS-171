"""State machine for porting request transitions (BR-06)"""
from typing import Dict, Set
from enum import Enum


class StateMachine:
    ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
        "UPC_ISSUED": {"SUBMITTED"},
        "SUBMITTED": {"DONOR_REVIEW", "CANCELLED"},
        "DONOR_REVIEW": {"APPROVED", "REJECTED"},
        "APPROVED": {"SCHEDULED", "CANCELLED"},
        "REJECTED": {"SCHEDULED", "CANCELLED"},
        "SCHEDULED": {"PORTED", "CANCELLED"},
        "PORTED": set(),
        "CANCELLED": set(),
    }

    CANCELLATION_TRANSITION: Dict[str, str] = {
        "UPC_ISSUED": "CANCELLED",
        "SUBMITTED": "CANCELLED",
        "DONOR_REVIEW": "CANCELLED",
        "APPROVED": "CANCELLED",
        "REJECTED": "CANCELLED",
        "SCHEDULED": "CANCELLED",
    }

    def is_valid_transition(self, from_state: str, to_state: str) -> bool:
        return to_state in self.ALLOWED_TRANSITIONS.get(from_state, set())

    def can_transition_to_cancelled(self, current_state: str) -> bool:
        return current_state in self.CANCELLATION_TRANSITION

    def get_cancellation_target(self, current_state: str) -> str:
        return self.CANCELLATION_TRANSITION.get(current_state, "CANCELLED")

    def get_valid_next_states(self, current_state: str) -> Set[str]:
        return self.ALLOWED_TRANSITIONS.get(current_state, set())