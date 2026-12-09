"""Batch corporate eligibility with a 100-line cap and account-level dues."""
from dataclasses import dataclass
from typing import Callable, Iterable


@dataclass(frozen=True)
class CorporatePortResult:
    corporate_id: str
    approved_msisdns: tuple[str, ...]
    rejected: dict[str, str]
    status: str


class CorporatePortHandler:
    MAX_NUMBERS = 100

    def process(self, corporate_id: str, msisdns: Iterable[str], *,
                authorized: bool, account_dues: float, postpaid: bool = True,
                eligibility_check: Callable[[str], bool]) -> CorporatePortResult:
        numbers = tuple(dict.fromkeys(str(n).strip() for n in msisdns if str(n).strip()))
        if len(numbers) > self.MAX_NUMBERS:
            raise ValueError("a corporate port request may contain at most 100 numbers")
        if not authorized:
            return CorporatePortResult(corporate_id, (), {n: "AUTHORIZATION_REQUIRED" for n in numbers}, "REJECTED")
        if postpaid and account_dues >= 1.0:
            return CorporatePortResult(corporate_id, (), {n: "CORPORATE_OUTSTANDING_DUES" for n in numbers}, "REJECTED")
        approved, rejected = [], {}
        for number in numbers:
            try:
                valid = eligibility_check(number)
            except Exception as exc:
                rejected[number] = f"VALIDATION_ERROR: {exc}"
                continue
            if valid:
                approved.append(number)
            else:
                rejected[number] = "NOT_ELIGIBLE"
        return CorporatePortResult(corporate_id, tuple(approved), rejected,
                                   "APPROVED" if approved else "REJECTED")
