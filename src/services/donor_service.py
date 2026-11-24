"""Donor service for business rules BR-07 to BR-09 (donor response window, deemed approval, rejection validity)"""
from datetime import datetime

from src.models.porting_request import PortingRequest


class DonorService:
    DONOR_RESPONSE_WINDOW_MS = 48 * 60 * 60 * 1000

    def is_response_within_window(self, request: PortingRequest) -> bool:
        if not request.donor_responded_at:
            return False
        if not request.submitted_at:
            return False
        elapsed_ms = int((request.donor_responded_at - request.submitted_at).total_seconds() * 1000)
        return elapsed_ms <= self.DONOR_RESPONSE_WINDOW_MS

    def should_auto_approve(self, request: PortingRequest, current_time: datetime) -> bool:
        if request.donor_responded_at:
            return False
        if not request.submitted_at:
            return False
        elapsed_seconds = (current_time - request.submitted_at).total_seconds()
        elapsed_ms = elapsed_seconds * 1000
        return elapsed_ms >= self.DONOR_RESPONSE_WINDOW_MS

    def is_valid_donor_rejection(self, reason_str: str) -> bool:
        if not reason_str:
            return False
        valid_codes = {"OUTSTANDING_DUES", "AGE_ON_NETWORK", "UPC_MISMATCH_EXPIRED",
                       "CONTRACTUAL_LOCK", "COURT_LEA_ORDER"}
        valid_descriptions = {
            "Outstanding postpaid dues >= Rs 1",
            "Age on network < 90 days",
            "UPC mismatch or expired",
            "Contractual lock-in with written consent",
            "Number under court/LEA order"
        }
        normalized = reason_str.strip()
        return normalized in valid_codes or normalized in valid_descriptions