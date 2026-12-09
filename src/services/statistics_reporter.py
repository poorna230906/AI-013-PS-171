"""Statistics reporter for business rule BR-18 (port charges Rs 6.46 per successful port)"""
from collections import defaultdict
from typing import Dict

from src.models.porting_request import PortingRequest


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