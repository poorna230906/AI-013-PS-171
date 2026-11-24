"""Request state enumeration"""
from enum import Enum


class RequestState(str, Enum):
    UPC_ISSUED = "UPC_ISSUED"
    SUBMITTED = "SUBMITTED"
    DONOR_REVIEW = "DONOR_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SCHEDULED = "SCHEDULED"
    PORTED = "PORTED"
    CANCELLED = "CANCELLED"