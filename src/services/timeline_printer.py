"""Timeline printer for porting request state transition history"""
from collections import defaultdict
from datetime import datetime
from typing import Dict, List

from src.models.porting_request import PortingRequest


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