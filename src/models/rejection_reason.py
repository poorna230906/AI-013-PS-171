"""Rejection reason enumeration"""
from enum import Enum


class RejectionReason(str, Enum):
    OUTSTANDING_DUES = "OUTSTANDING_DUES"
    AGE_ON_NETWORK = "AGE_ON_NETWORK"
    UPC_MISMATCH_EXPIRED = "UPC_MISMATCH_EXPIRED"
    CONTRACTUAL_LOCK = "CONTRACTUAL_LOCK"
    COURT_LEA_ORDER = "COURT_LEA_ORDER"

    @classmethod
    def is_valid(cls, reason_str: str) -> bool:
        if not reason_str:
            return False
        for reason in cls:
            if reason.name == reason_str or reason.value == reason_str:
                return True
        return False

    @classmethod
    def from_string(cls, reason_str: str):
        if not reason_str:
            return None
        for reason in cls:
            if reason.name == reason_str or reason.value == reason_str:
                return reason
        return None