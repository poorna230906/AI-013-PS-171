"""UPC validator for business rules BR-01 to BR-05, BR-19, BR-20"""
import random
import re
from datetime import date
from typing import Set

from src.models.subscriber import Subscriber


class UPCAValidator:
    EXTENDED_VALIDITY_CIRCLES: Set[str] = {"J&K", "Assam", "North East"}
    UPC_FORMAT_LENGTH = 8
    LOCALITY_VALIDITY_DAYS = 4
    EXTENDED_VALIDITY_DAYS = 30
    SIM_SWAP_BLOCK_DAYS = 7
    MIN_NETWORK_AGE_DAYS = 90

    def is_valid_upc(self, upc: str, subscriber: Subscriber, current_date: date) -> bool:
        if not upc or not subscriber:
            return False
        if len(upc) != self.UPC_FORMAT_LENGTH:
            return False
        if not re.match(r'^[A-Za-z]{2}\d{6}$', upc):
            return False
        if not upc.startswith(subscriber.current_operator.upper()):
            return False
        if subscriber.upc_issued_at is None:
            return False

        validity_days = self.EXTENDED_VALIDITY_DAYS if subscriber.circle in self.EXTENDED_VALIDITY_CIRCLES \
                         else self.LOCALITY_VALIDITY_DAYS
        days_elapsed = (current_date - subscriber.upc_issued_at).days
        return days_elapsed < validity_days

    def can_generate_upc(self, subscriber: Subscriber, current_date: date) -> bool:
        if not subscriber:
            return False

        if subscriber.sim_swap_date:
            days_since = (current_date - subscriber.sim_swap_date).days
            if days_since < self.SIM_SWAP_BLOCK_DAYS:
                return False

        if subscriber.activation_date:
            days_since = (current_date - subscriber.activation_date).days
            if days_since <= self.MIN_NETWORK_AGE_DAYS:
                return False

        if subscriber.last_port_date:
            days_since = (current_date - subscriber.last_port_date).days
            if days_since < self.MIN_NETWORK_AGE_DAYS:
                return False

        if subscriber.upc_issued_at:
            days_since = (current_date - subscriber.upc_issued_at).days
            if days_since < self.MIN_NETWORK_AGE_DAYS:
                return False

        return True

    def is_age_eligible(self, subscriber: Subscriber, current_date: date) -> bool:
        if not subscriber.activation_date:
            return False
        days_on_network = (current_date - subscriber.activation_date).days
        return days_on_network > self.MIN_NETWORK_AGE_DAYS

    def generate_upc(self, operator_code: str) -> str:
        number = random.randint(100000, 999999)
        return f"{operator_code.upper()}{number}"