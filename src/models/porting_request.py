"""Porting request entity"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class PortingStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DEFERRED = "DEFERRED"


@dataclass
class PortingRequest:
    msisdn: str
    current_state: str = "UPC_ISSUED"
    upc: Optional[str] = None
    upc_issued_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    donor_responded_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    ported_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    retention_offer_sent: bool = False
    accepted: bool = False
    deferred: bool = False
    target_operator: Optional[str] = None
    delay_days: int = 0
    is_corporate: bool = False
    status: PortingStatus = PortingStatus.ACTIVE

    def set_state(self, state: str):
        self.current_state = state

    def is_in_state(self, state: str) -> bool:
        return self.current_state == state