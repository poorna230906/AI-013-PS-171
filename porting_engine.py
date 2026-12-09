#!/usr/bin/env python3
"""
Mobile Number Portability State Machine - PS-171
Main Engine

This is the clearing house engine that processes port-out requests
through a strict state machine with UPC validation and rejection rules.
"""

import csv
import sys
import os
import random
import re
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Set, Tuple
from collections import defaultdict
from enum import Enum


# ============================================================================
# ENUMS AND MODELS
# ============================================================================

class RequestState(str, Enum):
    UPC_ISSUED = "UPC_ISSUED"
    SUBMITTED = "SUBMITTED"
    DONOR_REVIEW = "DONOR_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SCHEDULED = "SCHEDULED"
    PORTED = "PORTED"
    CANCELLED = "CANCELLED"


class RejectionReason(str, Enum):
    OUTSTANDING_DUES = "OUTSTANDING_DUES"
    AGE_ON_NETWORK = "AGE_ON_NETWORK"
    UPC_MISMATCH_EXPIRED = "UPC_MISMATCH_EXPIRED"
    CONTRACTUAL_LOCK = "CONTRACTUAL_LOCK"
    COURT_LEA_ORDER = "COURT_LEA_ORDER"


class PortingStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DEFERRED = "DEFERRED"


class CommandLine:
    def __init__(self, timestamp: datetime, command: str, payload: str):
        self.timestamp = timestamp
        self.command = command
        self.payload = payload

    @property
    def msisdn(self) -> Optional[str]:
        if self.payload:
            parts = self.payload.split(",")
            if parts:
                return parts[0].strip()
        return None

    @classmethod
    def from_csv_row(cls, row: dict) -> "CommandLine":
        timestamp = datetime.strptime(f"{row['timestamp']} {row['time']}", '%Y-%m-%d %H:%M:%S')
        return cls(timestamp=timestamp, command=row['command'], payload=row.get('payload', ''))


# ============================================================================
# ENTITIES
# ============================================================================

class Subscriber:
    def __init__(self, msisdn: str, current_operator: str, circle: str,
                 activation_date: date, plan_type: str, outstanding_dues: float = 0.0,
                 last_port_date: Optional[date] = None, sim_swap_date: Optional[date] = None):
        self.msisdn = msisdn
        self.current_operator = current_operator
        self.circle = circle
        self.activation_date = activation_date
        self.plan_type = plan_type
        self.outstanding_dues = outstanding_dues
        self.last_port_date = last_port_date
        self.sim_swap_date = sim_swap_date
        self.upc = None
        self.upc_issued_at = None

    def is_corporate(self) -> bool:
        return self.plan_type.lower() == "corporate"

    def is_postpaid(self) -> bool:
        return self.plan_type.lower() == "postpaid"


class Bill:
    def __init__(self, customer_identifier: str, bill_date: date, due_date: date, amount: float):
        self.customer_identifier = customer_identifier
        self.bill_date = bill_date
        self.due_date = due_date
        self.amount = amount
        self.generated = True


class PortingRequest:
    def __init__(self, msisdn: str):
        self.msisdn = msisdn
        self.current_state = RequestState.UPC_ISSUED
        self.upc = None
        self.upc_issued_at = None
        self.submitted_at = None
        self.donor_responded_at = None
        self.scheduled_at = None
        self.ported_at = None
        self.cancelled_at = None
        self.rejection_reason = None
        self.cancellation_reason = None
        self.retention_offer_sent = False
        self.accepted = False
        self.deferred = False
        self.target_operator = None
        self.delay_days = 0
        self.is_corporate = False
        self.status = PortingStatus.ACTIVE

    def set_state(self, state: RequestState):
        self.current_state = state

    def is_in_state(self, state: RequestState) -> bool:
        return self.current_state == state


# ============================================================================
# STATE MACHINE
# ============================================================================

class StateMachine:
    ALLOWED_TRANSITIONS: Dict[RequestState, Set[RequestState]] = {
        RequestState.UPC_ISSUED: {RequestState.SUBMITTED},
        RequestState.SUBMITTED: {RequestState.DONOR_REVIEW, RequestState.CANCELLED},
        RequestState.DONOR_REVIEW: {RequestState.APPROVED, RequestState.REJECTED},
        RequestState.APPROVED: {RequestState.SCHEDULED, RequestState.CANCELLED},
        RequestState.REJECTED: {RequestState.SCHEDULED, RequestState.CANCELLED},
        RequestState.SCHEDULED: {RequestState.PORTED, RequestState.CANCELLED},
        RequestState.PORTED: set(),
        RequestState.CANCELLED: set(),
    }

    CANCELLATION_TRANSITION: Dict[RequestState, RequestState] = {
        RequestState.UPC_ISSUED: RequestState.CANCELLED,
        RequestState.SUBMITTED: RequestState.CANCELLED,
        RequestState.DONOR_REVIEW: RequestState.CANCELLED,
        RequestState.APPROVED: RequestState.CANCELLED,
        RequestState.REJECTED: RequestState.CANCELLED,
        RequestState.SCHEDULED: RequestState.CANCELLED,
    }

    def is_valid_transition(self, from_state: RequestState, to_state: RequestState) -> bool:
        return to_state in self.ALLOWED_TRANSITIONS.get(from_state, set())

    def can_transition_to_cancelled(self, current_state: RequestState) -> bool:
        return current_state in self.CANCELLATION_TRANSITION

    def get_cancellation_target(self, current_state: RequestState) -> RequestState:
        return self.CANCELLATION_TRANSITION.get(current_state, RequestState.CANCELLED)


# ============================================================================
# UPC VALIDATOR
# ============================================================================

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


# ============================================================================
# DUUES CALCULATOR
# ============================================================================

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


# ============================================================================
# WINDOW SCHEDULER
# ============================================================================

class WindowScheduler:
    def __init__(self, circle_capacity: Dict[str, int]):
        self.circle_capacity = circle_capacity.copy() if circle_capacity else {}
        self.ports_processed_today: Dict[str, int] = {}
        self.pending_requests: Dict[str, List[PortingRequest]] = {}
        self.deferred_queue: List[PortingRequest] = []

        for circle in self.circle_capacity:
            self.ports_processed_today[circle] = 0
            self.pending_requests[circle] = []

    def calculate_next_window(self, current_date: date, is_intra_circle: bool) -> date:
        working_days = 3 if is_intra_circle else 5
        candidate = current_date + timedelta(days=1)

        while working_days > 0:
            if candidate.weekday() != 6:
                working_days -= 1
            if working_days > 0:
                candidate += timedelta(days=1)

        return candidate

    def can_schedule(self, request: PortingRequest, circle: str) -> bool:
        processed = self.ports_processed_today.get(circle, 0)
        capacity = self.circle_capacity.get(circle, 100)
        return processed < capacity

    def execute_window(self, current_date: date, requests_map: Dict[str, PortingRequest],
                       subscribers_map: Dict[str, Subscriber]):
        self.ports_processed_today = {c: 0 for c in self.circle_capacity}

        all_pending = []
        for circle, reqs in self.pending_requests.items():
            all_pending.extend(reqs)

        all_pending.sort(key=lambda r: r.submitted_at or datetime.min)

        for request in all_pending:
            if request.current_state in [RequestState.APPROVED, RequestState.REJECTED]:
                subscriber = subscribers_map.get(request.msisdn)
                if subscriber:
                    circle = subscriber.circle
                    if self.can_schedule(request, circle):
                        request.set_state(RequestState.SCHEDULED)
                        request.scheduled_at = datetime.combine(current_date, datetime.min.time()) if isinstance(current_date, date) else current_date.replace(hour=0, minute=0, second=0, microsecond=0)
                        self.ports_processed_today[circle] = self.ports_processed_today.get(circle, 0) + 1
                    else:
                        request.deferred = True
                        self.deferred_queue.append(request)

    def get_daily_stats(self) -> Dict[str, int]:
        return {circle: self.ports_processed_today.get(circle, 0)
                for circle in self.circle_capacity}

    def get_total_ports_processed(self) -> int:
        return sum(self.ports_processed_today.values())

    def add_to_pending(self, request: PortingRequest, circle: str):
        if circle not in self.pending_requests:
            self.pending_requests[circle] = []
        self.pending_requests[circle].append(request)

    def reset_daily_stats(self):
        self.ports_processed_today = {c: 0 for c in self.circle_capacity}


# ============================================================================
# DONOR SERVICE
# ============================================================================

class DonorService:
    DONOR_RESPONSE_WINDOW_MS = 48 * 60 * 60 * 1000

    def is_response_within_window(self, request: PortingRequest) -> bool:
        if not request.donor_responded_at:
            return False
        if not request.submitted_at:
            return False
        elapsed_ms = int((request.donor_responded_at - request.submitted_at).total_seconds() * 1000)
        return elapsed_ms <= self.DONOR_RESPONSE_WINDOW_MS

    def should_auto_approve(self, request: PortingRequest, current_time: datetime) -> bool:
        if request.donor_responded_at:
            return False
        if not request.submitted_at:
            return False
        elapsed_seconds = (current_time - request.submitted_at).total_seconds()
        elapsed_ms = elapsed_seconds * 1000
        return elapsed_ms >= self.DONOR_RESPONSE_WINDOW_MS

    def is_valid_donor_rejection(self, reason_str: str) -> bool:
        if not reason_str:
            return False
        valid_codes = {"OUTSTANDING_DUES", "AGE_ON_NETWORK", "UPC_MISMATCH_EXPIRED",
                       "CONTRACTUAL_LOCK", "COURT_LEA_ORDER"}
        valid_descriptions = {
            "Outstanding postpaid dues >= Rs 1",
            "Age on network < 90 days",
            "UPC mismatch or expired",
            "Contractual lock-in with written consent",
            "Number under court/LEA order"
        }
        normalized = reason_str.strip()
        return normalized in valid_codes or normalized in valid_descriptions


# ============================================================================
# RETENTION SERVICE
# ============================================================================

class RetentionService:
    RETENTION_OFFER_WINDOW_MS = 24 * 60 * 60 * 1000

    def can_send_retention_offer(self, request: PortingRequest) -> bool:
        if not request:
            return False
        if request.retention_offer_sent:
            return False
        if not request.submitted_at:
            return False
        elapsed_ms = int((datetime.now() - request.submitted_at).total_seconds() * 1000)
        return elapsed_ms < self.RETENTION_OFFER_WINDOW_MS

    def send_retention_offer(self, request: PortingRequest) -> bool:
        if not self.can_send_retention_offer(request):
            return False
        request.retention_offer_sent = True
        return True


# ============================================================================
# STATISTICS REPORTER
# ============================================================================

class StatisticsReporter:
    PORT_CHARGE = 6.46

    def __init__(self):
        self.daily_port_counts: Dict[str, int] = defaultdict(int)
        self.daily_charge_totals: Dict[str, float] = defaultdict(float)
        self.operator_port_counts: Dict[str, int] = defaultdict(int)
        self.total_charges = 0.0

    def record_ported(self, request: PortingRequest, circle: str, date_key: str = None, operator: str = None):
        key = date_key or "total"
        self.daily_port_counts[key] += 1
        self.total_charges += self.PORT_CHARGE
        self.daily_charge_totals[key] += self.PORT_CHARGE

        if operator:
            self.operator_port_counts[operator] += 1

    def get_statistics(self) -> dict:
        return {
            "daily_port_counts": dict(self.daily_port_counts),
            "daily_charge_totals": dict(self.daily_charge_totals),
            "operator_port_counts": dict(self.operator_port_counts),
            "total_charges": self.total_charges,
            "total_ports_processed": sum(self.daily_port_counts.values())
        }


# ============================================================================
# TIMELINE PRINTER
# ============================================================================

class TimelinePrinter:
    def __init__(self):
        self.timeline_entries: List[str] = []
        self.request_timelines: Dict[str, List[str]] = defaultdict(list)

    def record_transition(self, request: PortingRequest, timestamp: datetime,
                          from_state: str, to_state: str, reason: str = None):
        entry = f"{timestamp.isoformat()},{request.msisdn},{from_state or 'N/A'},{to_state},{reason or ''}"
        self.timeline_entries.append(entry)
        self.request_timelines[request.msisdn].append(entry)

    def print_timeline(self):
        print("timestamp,msisdn,from_state,to_state,reason")
        for entry in self.timeline_entries:
            print(entry)

    def get_all_timeline_entries(self) -> List[str]:
        return list(self.timeline_entries)


# ============================================================================
# MAIN ENGINE
# ============================================================================

class PortingEngine:
    PORT_CHARGE = 6.46

    def __init__(self):
        self.subscribers: Dict[str, Subscriber] = {}
        self.requests: Dict[str, PortingRequest] = {}
        self.bills: List[Bill] = []
        self.commands: List[CommandLine] = []
        self.window_capacity: Dict[str, int] = {}

        self.state_machine = StateMachine()
        self.upc_validator = UPCAValidator()
        self.dues_calculator = DuesCalculator()
        self.donor_service = DonorService()
        self.retention_service = RetentionService()
        self.window_scheduler = None
        self.statistics_reporter = StatisticsReporter()
        self.timeline_printer = TimelinePrinter()

        self.current_time: Optional[datetime] = None

    def load_subscribers(self, filepath: str):
        """Load subscriber records from CSV file"""
        with open(filepath, 'r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                sub = Subscriber(
                    msisdn=row['msisdn'],
                    current_operator=row['currentOperator'],
                    circle=row['circle'],
                    activation_date=datetime.strptime(row['activationDate'], '%Y-%m-%d').date(),
                    plan_type=row['planType'],
                    outstanding_dues=float(row.get('outstandingDues', 0)),
                    last_port_date=datetime.strptime(row['lastPortDate'], '%Y-%m-%d').date() if row.get('lastPortDate') else None,
                    sim_swap_date=datetime.strptime(row['simSwapDate'], '%Y-%m-%d').date() if row.get('simSwapDate') else None
                )
                self.subscribers[sub.msisdn] = sub

    def load_bills(self, filepath: str):
        """Load bill records from CSV file"""
        with open(filepath, 'r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                bill = Bill(
                    customer_identifier=row['msisdn'] if 'msisdn' in row else row.get('customerIdentifier', ''),
                    bill_date=datetime.strptime(row['billDate'], '%Y-%m-%d').date(),
                    due_date=datetime.strptime(row['dueDate'], '%Y-%m-%d').date(),
                    amount=float(row['amount'])
                )
                self.bills.append(bill)

    def load_commands(self, filepath: str):
        """Load commands from CSV file"""
        with open(filepath, 'r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cmd = CommandLine.from_csv_row(row)
                self.commands.append(cmd)

    def load_window_capacity(self, filepath: str):
        """Load window capacity configuration from text file"""
        with open(filepath, 'r') as f:
            for line in f:
                if ',' in line.strip():
                    parts = line.strip().split(',')
                    circle, capacity = parts[0].strip(), parts[1].strip()
                    self.window_capacity[circle] = int(capacity)
        self.window_scheduler = WindowScheduler(self.window_capacity)

    def process_commands(self):
        """Process all commands in timestamp order"""
        self.commands.sort(key=lambda c: c.timestamp)

        for cmd in self.commands:
            self.current_time = cmd.timestamp
            handler_name = f"handle_{cmd.command.lower()}"
            handler = getattr(self, handler_name, None)
            if handler:
                handler(cmd)

    def handle_sms_port(self, cmd: CommandLine):
        """Handle SMS_PORT command - generate UPC"""
        parts = cmd.payload.split(',')
        msisdn = parts[0].strip()
        target_operator = parts[1].strip() if len(parts) > 1 else None
        is_corporate = len(parts) > 2 and parts[2].strip() == 'CORP'

        subscriber = self.subscribers.get(msisdn)
        if not subscriber:
            return

        existing_request = self.requests.get(msisdn)
        if existing_request:
            prev_state = existing_request.current_state.value
        else:
            prev_state = None  # New request, no previous state

        if self.upc_validator.can_generate_upc(subscriber, self.current_time.date()):
            upc = self.upc_validator.generate_upc(subscriber.current_operator)
            subscriber.upc = upc
            subscriber.upc_issued_at = self.current_time.date()

            request = self.requests.get(msisdn)
            if not request:
                request = PortingRequest(msisdn=msisdn)
                self.requests[msisdn] = request
                prev_state = None  # Mark as new request

            request.upc = upc
            request.upc_issued_at = self.current_time
            if target_operator:
                request.target_operator = target_operator
            request.is_corporate = is_corporate
            request.set_state(RequestState.UPC_ISSUED)

            # Only record if there was a previous state (avoid N/A transitions)
            if prev_state is not None and prev_state != "UPC_ISSUED":
                self.timeline_printer.record_transition(request, self.current_time, prev_state,
                                                         RequestState.UPC_ISSUED.value, None)

    def handle_submit_port(self, cmd: CommandLine):
        """Handle SUBMIT_PORT command"""
        msisdn = cmd.msisdn
        subscriber = self.subscribers.get(msisdn)
        if not subscriber:
            return

        request = self.requests.get(msisdn)
        if not request:
            request = PortingRequest(msisdn=msisdn)
            self.requests[msisdn] = request

        prev_state = request.current_state

        if request.current_state == RequestState.UPC_ISSUED:
            request.submitted_at = self.current_time
            request.set_state(RequestState.SUBMITTED)
            self.timeline_printer.record_transition(request, self.current_time, prev_state.value,
                                                     RequestState.SUBMITTED.value, None)

    def handle_donor_response(self, cmd: CommandLine):
        """Handle DONOR_RESPONSE command"""
        parts = cmd.payload.split(',')
        msisdn = parts[0].strip()
        reason_str = parts[1].strip() if len(parts) > 1 else None

        request = self.requests.get(msisdn)
        if not request or request.current_state != RequestState.SUBMITTED:
            return

        request.donor_responded_at = self.current_time
        prev_state = request.current_state
        request.set_state(RequestState.DONOR_REVIEW)
        self.timeline_printer.record_transition(request, self.current_time, prev_state.value,
                                                 RequestState.DONOR_REVIEW.value, None)

        subscriber = self.subscribers.get(msisdn)
        effective_dues = self.dues_calculator.calculate_effective_dues(
            subscriber, self.bills, self.current_time.date())

        final_rejection_reason = None
        is_approved = False

        # Check BR-08: Verify the rejection reason is valid and verifiable
        if reason_str:
            is_valid_reason_code = self.donor_service.is_valid_donor_rejection(reason_str)

            if is_valid_reason_code:
                # Verify the reason conditions
                if reason_str.upper().replace(" ", "_") == "OUTSTANDING_DUES":
                    if effective_dues >= 1.0:
                        final_rejection_reason = RejectionReason.OUTSTANDING_DUES.value
                    else:
                        is_approved = True  # Dues check failed, invalid reason

                elif reason_str.upper().replace(" ", "_") == "AGE_ON_NETWORK":
                    if not self.upc_validator.is_age_eligible(subscriber, self.current_time.date()):
                        final_rejection_reason = RejectionReason.AGE_ON_NETWORK.value
                    else:
                        is_approved = True  # Not under 90 days, invalid reason

                elif reason_str.upper().replace(" ", "_") == "UPC_MISMATCH_EXPIRED":
                    if not self.upc_validator.is_valid_upc(subscriber.upc, subscriber, self.current_time.date()):
                        final_rejection_reason = RejectionReason.UPC_MISMATCH_EXPIRED.value
                    else:
                        is_approved = True

                elif reason_str.upper().replace(" ", "_") == "CONTRACTUAL_LOCK":
                    final_rejection_reason = RejectionReason.CONTRACTUAL_LOCK.value
                elif reason_str.upper().replace(" ", "_") == "COURT_LEA_ORDER":
                    final_rejection_reason = RejectionReason.COURT_LEA_ORDER.value
                else:
                    is_approved = True  # Unknown valid reason, treat as invalid
            else:
                # BR-09: Invalid rejection reason is overridden to APPROVED
                is_approved = True

        if is_approved:
            request.set_state(RequestState.APPROVED)
            override_reason = f"{reason_str} (invalid reason overridden to APPROVED)" if reason_str else None
            self.timeline_printer.record_transition(request, self.current_time,
                                                     RequestState.DONOR_REVIEW.value,
                                                     RequestState.APPROVED.value, override_reason)
        elif final_rejection_reason:
            request.rejection_reason = final_rejection_reason
            request.set_state(RequestState.REJECTED)
            self.timeline_printer.record_transition(request, self.current_time,
                                                     RequestState.DONOR_REVIEW.value,
                                                     RequestState.REJECTED.value, final_rejection_reason)
        else:
            # No rejection reason provided, auto-approve
            request.set_state(RequestState.APPROVED)
            self.timeline_printer.record_transition(request, self.current_time,
                                                     RequestState.DONOR_REVIEW.value,
                                                     RequestState.APPROVED.value, None)

    def handle_retention_offer(self, cmd: CommandLine):
        """Handle RETENTION_OFFER command"""
        msisdn = cmd.msisdn
        request = self.requests.get(msisdn)
        if not request or request.current_state != RequestState.SUBMITTED:
            return

        if self.retention_service.send_retention_offer(request):
            self.timeline_printer.record_transition(request, self.current_time,
                                                     RequestState.SUBMITTED.value,
                                                     RequestState.SUBMITTED.value, "Retention offer sent")

    def handle_accept_offer(self, cmd: CommandLine):
        """Handle ACCEPT_OFFER command"""
        msisdn = cmd.msisdn
        request = self.requests.get(msisdn)
        if not request:
            return

        if request.retention_offer_sent:
            prev_state = request.current_state
            request.cancellation_reason = "RETAINED"
            request.set_state(RequestState.CANCELLED)
            self.timeline_printer.record_transition(request, self.current_time,
                                                     prev_state.value, RequestState.CANCELLED.value, "RETAINED")

    def handle_cancel(self, cmd: CommandLine):
        """Handle CANCEL command"""
        msisdn = cmd.msisdn
        request = self.requests.get(msisdn)
        if not request:
            return

        parts = cmd.payload.split(',') if cmd.payload else []
        reason = parts[0].strip() if parts else "CANCELLED"

        if self.state_machine.can_transition_to_cancelled(request.current_state):
            prev_state = request.current_state
            request.cancellation_reason = reason
            request.set_state(RequestState.CANCELLED)
            self.timeline_printer.record_transition(request, self.current_time,
                                                     prev_state.value, RequestState.CANCELLED.value, reason)

    def handle_execute_window(self, cmd: CommandLine):
        """Handle EXECUTE_WINDOW command"""
        date_str = cmd.payload.split(',')[0].strip() if cmd.payload else None
        current_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else self.current_time.date()

        self.window_scheduler.execute_window(current_date, self.requests, self.subscribers)
        self.print_window_results(current_date)

    def handle_tick(self, cmd: CommandLine):
        """Handle TICK command - process time-based transitions"""
        current_dt = self.current_time

        for request in list(self.requests.values()):
            prev_state = request.current_state

            if prev_state == RequestState.SUBMITTED:
                if self.donor_service.should_auto_approve(request, current_dt):
                    request.set_state(RequestState.APPROVED)
                    self.timeline_printer.record_transition(request, current_dt,
                                                             RequestState.SUBMITTED.value,
                                                             RequestState.APPROVED.value, None)

            elif prev_state in [RequestState.APPROVED, RequestState.REJECTED]:
                is_intra = True
                next_window = self.window_scheduler.calculate_next_window(current_dt.date(), is_intra)
                if next_window <= current_dt.date():
                    request.set_state(RequestState.SCHEDULED)
                    request.scheduled_at = datetime.combine(current_dt.date(), datetime.min.time()) if isinstance(current_dt, datetime) else current_dt.replace(hour=0, minute=0, second=0, microsecond=0)
                    self.timeline_printer.record_transition(request, current_dt,
                                                             prev_state.value,
                                                             RequestState.SCHEDULED.value, None)

            elif prev_state == RequestState.SCHEDULED:
                if not request.deferred:
                    request.set_state(RequestState.PORTED)
                    request.ported_at = current_dt
                    subscriber = self.subscribers.get(request.msisdn)
                    circle = subscriber.circle if subscriber else "DEFAULT"
                    self.timeline_printer.record_transition(request, current_dt,
                                                             RequestState.SCHEDULED.value,
                                                             RequestState.PORTED.value, None)
                    self.statistics_reporter.record_ported(request, circle)

            elif prev_state == RequestState.REJECTED:
                if request.rejection_reason != RejectionReason.AGE_ON_NETWORK.value:
                    if request.current_state == RequestState.REJECTED:
                        request.set_state(RequestState.SUBMITTED)
                        self.timeline_printer.record_transition(request, current_dt,
                                                                 RequestState.REJECTED.value,
                                                                 RequestState.SUBMITTED.value,
                                                                 "Resubmitted after rejection")

    def print_window_results(self, date_val: date):
        """Print results after window execution"""
        pass

    def print_results(self):
        """Print all results"""
        print("\n=== TIMELINE ===")
        self.timeline_printer.print_timeline()

        print("\n=== DAILY STATISTICS ===")
        print("port_charges,total_ports,total_charges_rupees")
        stats = self.statistics_reporter.get_statistics()
        print(f"total_ports,{stats['total_ports_processed']},{stats['total_charges']:.2f}")

        print("\n=== OPERATOR PORT COUNTS ===")
        for op, count in stats['operator_port_counts'].items():
            print(f"{op},{count}")


def main():
    if len(sys.argv) < 5:
        print("Usage: python porting_engine.py <subscriber.csv> <bill.csv> <command.csv> <window.txt>")
        sys.exit(1)

    engine = PortingEngine()
    engine.load_subscribers(sys.argv[1])
    engine.load_bills(sys.argv[2])
    engine.load_commands(sys.argv[3])
    engine.load_window_capacity(sys.argv[4])

    engine.process_commands()
    engine.print_results()


if __name__ == "__main__":
    main()