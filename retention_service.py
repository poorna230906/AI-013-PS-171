"""Deterministic retention offer window and acceptance handling."""
from datetime import timedelta


class RetentionService:
    OFFER_WINDOW = timedelta(hours=24)

    def can_send_retention_offer(self, request, current_time=None) -> bool:
        if not request or request.retention_offer_sent or not request.submitted_at:
            return False
        if current_time is None:
            return False
        now = current_time
        return timedelta(0) <= now - request.submitted_at < self.OFFER_WINDOW

    def send_retention_offer(self, request, current_time=None) -> bool:
        if not self.can_send_retention_offer(request, current_time):
            return False
        request.retention_offer_sent = True
        request.retention_offer_at = current_time
        return True

    def accept_offer(self, request, current_time=None) -> bool:
        if not request or not request.retention_offer_sent:
            return False
        request.accepted = True
        return True
