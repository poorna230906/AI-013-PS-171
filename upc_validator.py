"""UPC format, validity, and subscriber eligibility rules."""
from __future__ import annotations

import re
import secrets
from datetime import date


class UPCAValidator:
    EXTENDED_VALIDITY_CIRCLES = {"J&K", "Jammu & Kashmir", "Assam", "North East"}
    LOCALITY_VALIDITY_DAYS = 4
    EXTENDED_VALIDITY_DAYS = 30
    SIM_SWAP_BLOCK_DAYS = 7
    MIN_NETWORK_AGE_DAYS = 90
    UPC_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{6}$")

    def generate_upc(self, operator_code: str) -> str:
        code = (operator_code or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise ValueError("operator code must contain exactly two letters")
        return f"{code}{secrets.randbelow(900000) + 100000}"

    def is_age_eligible(self, subscriber, current_date: date) -> bool:
        activated = getattr(subscriber, "activation_date", None)
        if not activated:
            return False
        return (current_date - activated).days > self.MIN_NETWORK_AGE_DAYS

    def can_generate_upc(self, subscriber, current_date: date) -> bool:
        if not subscriber or not getattr(subscriber, "is_active", True):
            return False
        if not self.is_age_eligible(subscriber, current_date):
            return False
        for date_field in ("last_port_date", "sim_swap_date"):
            event_date = getattr(subscriber, date_field, None)
            if event_date is None:
                continue
            elapsed = (current_date - event_date).days
            limit = self.SIM_SWAP_BLOCK_DAYS if date_field == "sim_swap_date" else self.MIN_NETWORK_AGE_DAYS
            if elapsed < limit:
                return False
        return True

    def is_valid_upc(self, upc: str, subscriber, current_date: date) -> bool:
        if not subscriber or not isinstance(upc, str) or not self.UPC_PATTERN.fullmatch(upc.upper()):
            return False
        if upc[:2].upper() != str(subscriber.current_operator).upper():
            return False
        latest_upc = getattr(subscriber, "upc", None)
        if (latest_upc is not None and latest_upc != upc) or not getattr(subscriber, "upc_issued_at", None):
            return False
        issued = subscriber.upc_issued_at
        if isinstance(issued, date) and not isinstance(issued, type(current_date)):
            issued = issued.date()
        days = (current_date - issued).days
        if days < 0:
            return False
        circle = str(getattr(subscriber, "circle", ""))
        validity = self.EXTENDED_VALIDITY_DAYS if circle.casefold() in {c.casefold() for c in self.EXTENDED_VALIDITY_CIRCLES} else self.LOCALITY_VALIDITY_DAYS
        return days < validity
