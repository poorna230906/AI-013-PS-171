"""Dues calculator for business rules BR-08 (outstanding dues check)"""
from datetime import date
from typing import List

from src.models.subscriber import Subscriber
from src.models.bill import Bill


class DuesCalculator:
    DUE_THRESHOLD_DAYS = 15

    def calculate_effective_dues(self, subscriber: Subscriber, bills: List[Bill],
                                  current_date: date) -> float:
        if not subscriber or not bills:
            return 0.0

        total_dues = 0.0
        for bill in bills:
            if not bill.generated:
                continue

            if bill.customer_identifier != subscriber.msisdn and \
               bill.customer_identifier != f"CORP_{subscriber.msisdn}" and \
               not subscriber.is_corporate():
                continue

            if not bill.bill_date or not bill.due_date:
                continue

            days_since_bill = (current_date - bill.bill_date).days

            if days_since_bill > self.DUE_THRESHOLD_DAYS:
                continue

            if bill.due_date > current_date:
                continue

            total_dues += bill.amount

        return total_dues

    def has_outstanding_dues(self, subscriber: Subscriber, bills: List[Bill],
                              current_date: date) -> bool:
        return self.calculate_effective_dues(subscriber, bills, current_date) >= 1.0