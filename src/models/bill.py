"""Bill entity"""
from dataclasses import dataclass
from datetime import date


@dataclass
class Bill:
    customer_identifier: str
    bill_date: date
    due_date: date
    amount: float
    generated: bool = True