"""Window scheduler for business rules BR-16, BR-17 (capacity and overflow)"""
from datetime import date, datetime, timedelta
from typing import Dict, List

from src.models.porting_request import PortingRequest, PortingStatus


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
                       subscribers_map: Dict[str, object]):
        self.ports_processed_today = {c: 0 for c in self.circle_capacity}

        all_pending = []
        for circle, reqs in self.pending_requests.items():
            all_pending.extend(reqs)

        all_pending.sort(key=lambda r: r.submitted_at or datetime.min)

        for request in all_pending:
            if request.current_state in ["APPROVED", "REJECTED"]:
                subscriber = subscribers_map.get(request.msisdn)
                if subscriber:
                    circle = subscriber.circle
                    if self.can_schedule(request, circle):
                        request.set_state("SCHEDULED")
                        request.scheduled_at = datetime.combine(current_date, datetime.min.time()) \
                            if isinstance(current_date, date) else current_date.replace(hour=0, minute=0, second=0, microsecond=0)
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