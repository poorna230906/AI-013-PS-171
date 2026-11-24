"""Command type enumeration"""
from enum import Enum


class CommandType(str, Enum):
    SMS_PORT = "SMS_PORT"
    SUBMIT_PORT = "SUBMIT_PORT"
    DONOR_RESPONSE = "DONOR_RESPONSE"
    RETENTION_OFFER = "RETENTION_OFFER"
    ACCEPT_OFFER = "ACCEPT_OFFER"
    CANCEL = "CANCEL"
    EXECUTE_WINDOW = "EXECUTE_WINDOW"
    TICK = "TICK"