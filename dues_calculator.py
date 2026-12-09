"""Calculate verifiable billed dues; unbilled usage is never included."""
from datetime import date


class DuesCalculator:
    DUE_THRESHOLD_DAYS = 15

    def calculate_effective_dues(self, subscriber, bills, current_date: date) -> float:
        if subscriber is None:
            return 0.0
        total = 0.0
        corporate_ids = {getattr(subscriber, "corporate_id", None), f"CORP_{subscriber.msisdn}"}
        for bill in bills or ():
            if not getattr(bill, "generated", False) or bill.due_date is None or bill.due_date > current_date:
                continue
            if (current_date - bill.bill_date).days < 0:
                continue
            owner = str(bill.customer_identifier)
            if owner != subscriber.msisdn and not (getattr(subscriber, "is_corporate", lambda: False)() and owner in corporate_ids):
                continue
            total += max(0.0, float(bill.amount))
        return round(total, 2)

    def has_outstanding_dues(self, subscriber, bills, current_date: date) -> bool:
        return self.calculate_effective_dues(subscriber, bills, current_date) >= 1.0
