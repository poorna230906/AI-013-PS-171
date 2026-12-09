"""Subscriber CSV loading and UPC issuance orchestration."""
import csv
from datetime import date
from src.models.subscriber import Subscriber
from src.services.upc_validator import UPCAValidator


class SubscriberService:
    def __init__(self, validator=None):
        self.validator = validator or UPCAValidator()

    def load(self, filepath):
        subscribers = {}
        with open(filepath, newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                msisdn = (row.get("msisdn") or "").strip()
                if not msisdn or msisdn in subscribers:
                    raise ValueError(f"missing or duplicate subscriber number: {msisdn!r}")
                subscribers[msisdn] = Subscriber(
                    msisdn=msisdn,
                    current_operator=(row.get("currentOperator") or row.get("current_operator") or "").strip(),
                    circle=(row.get("circle") or "").strip(),
                    activation_date=date.fromisoformat(row["activationDate"] if "activationDate" in row else row["activation_date"]),
                    plan_type=(row.get("planType") or row.get("plan_type") or "prepaid").strip(),
                    outstanding_dues=float(row.get("outstandingDues") or row.get("outstanding_dues") or 0),
                    last_port_date=date.fromisoformat(row.get("lastPortDate") or row["last_port_date"]) if row.get("lastPortDate") or row.get("last_port_date") else None,
                    sim_swap_date=date.fromisoformat(row.get("simSwapDate") or row["sim_swap_date"]) if row.get("simSwapDate") or row.get("sim_swap_date") else None,
                )
        return subscribers

    def issue_upc(self, subscriber, current_date: date):
        if not self.validator.can_generate_upc(subscriber, current_date):
            raise ValueError("subscriber is not eligible for a new UPC")
        subscriber.upc = self.validator.generate_upc(subscriber.current_operator)
        subscriber.upc_issued_at = current_date
        return subscriber.upc
