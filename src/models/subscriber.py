"""Subscriber entity"""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Subscriber:
    msisdn: str
    current_operator: str
    circle: str
    activation_date: date
    plan_type: str
    outstanding_dues: float = 0.0
    last_port_date: Optional[date] = None
    sim_swap_date: Optional[date] = None
    upc: Optional[str] = None
    upc_issued_at: Optional[date] = None
    is_active: bool = True

    def __post_init__(self):
        self.last_port_date = self.last_port_date or None
        self.sim_swap_date = self.sim_swap_date or None
        self.upc = None
        self.upc_issued_at = None

    def is_corporate(self) -> bool:
        return self.plan_type.lower() == "corporate"

    def is_postpaid(self) -> bool:
        return self.plan_type.lower() == "postpaid"