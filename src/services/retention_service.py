"""Retention service for business rules BR-12, BR-13 (retention offer window and acceptance)"""
from datetime import datetime

from src.models.porting_request import PortingRequest


class RetentionService:
    RETENTION_OFFER_WINDOW_MS = 24 * 60 * 60 * 1000

    def can_send_retention_offer(self, request: PortingRequest) -> bool:
        if not request:
            return False
        if request.retention_offer_sent:
            return False
        if not request.submitted_at:
            return False
        elapsed_ms = int((datetime.now() - request.submitted_at).total_seconds() * 1000)
        return elapsed_ms < self.RETENTION_OFFER_WINDOW_MS

    def send_retention_offer(self, request: PortingRequest) -> bool:
        if not self.can_send_retention_offer(request):
            return False
        request.retention_offer_sent = True
        return True