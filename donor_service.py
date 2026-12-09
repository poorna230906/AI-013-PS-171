"""Donor response deadline and permitted rejection reasons."""
from datetime import timedelta
from src.models.rejection_reason import RejectionReason


class DonorService:
    RESPONSE_WINDOW = timedelta(hours=48)
    REASON_ALIASES = {
        "OUTSTANDING POSTPAID DUES >= RS 1": RejectionReason.OUTSTANDING_DUES,
        "AGE ON NETWORK < 90 DAYS": RejectionReason.AGE_ON_NETWORK,
        "UPC MISMATCH OR EXPIRED": RejectionReason.UPC_MISMATCH_EXPIRED,
        "CONTRACTUAL LOCK-IN WITH WRITTEN CONSENT": RejectionReason.CONTRACTUAL_LOCK,
        "NUMBER UNDER COURT/LEA ORDER": RejectionReason.COURT_LEA_ORDER,
    }

    def is_response_within_window(self, request) -> bool:
        return bool(request.submitted_at and request.donor_responded_at and
                    timedelta(0) <= request.donor_responded_at - request.submitted_at <= self.RESPONSE_WINDOW)

    def should_auto_approve(self, request, current_time) -> bool:
        return bool(request.submitted_at and not request.donor_responded_at and
                    current_time - request.submitted_at >= self.RESPONSE_WINDOW)

    def normalize_rejection_reason(self, reason_str):
        if not reason_str:
            return None
        normalized = str(reason_str).strip().upper().replace(" ", "_")
        try:
            return RejectionReason(normalized)
        except ValueError:
            return self.REASON_ALIASES.get(str(reason_str).strip().upper())

    def is_valid_donor_rejection(self, reason_str) -> bool:
        return self.normalize_rejection_reason(reason_str) is not None
