"""Command line entity"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class CommandLine:
    timestamp: datetime
    command: str
    payload: str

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