import unittest
from datetime import date, datetime, timedelta

from src.models.subscriber import Subscriber
from src.models.bill import Bill
from src.models.porting_request import PortingRequest
from src.services.upc_validator import UPCAValidator
from src.services.state_machine import StateMachine
from src.services.donor_service import DonorService
from src.services.dues_calculator import DuesCalculator
from src.services.window_scheduler import WindowScheduler
from src.services.statistics_reporter import StatisticsReporter


class TestMNPValidation(unittest.TestCase):
    def setUp(self):
        self.validator = UPCAValidator()

    def test_br01_upc_format(self):
        upc = self.validator.generate_upc("JI")
        self.assertEqual(len(upc), 8)
        self.assertTrue(upc.startswith("JI"))
        self.assertTrue(upc[2:].isdigit())

    def test_br02_upc_validity_period(self):
        sub_kerala = Subscriber(
            msisdn="9876543210",
            current_operator="JI",
            circle="Kerala",
            activation_date=date(2023, 1, 1),
            plan_type="prepaid"
        )
        sub_kerala.upc_issued_at = date(2025, 1, 1)

        # Intra-circle valid for 4 days
        self.assertTrue(self.validator.is_valid_upc("JI123456", sub_kerala, date(2025, 1, 4)))
        self.assertFalse(self.validator.is_valid_upc("JI123456", sub_kerala, date(2025, 1, 5)))

        # J&K circle valid for 30 days
        sub_jk = Subscriber(
            msisdn="7654321098",
            current_operator="JK",
            circle="J&K",
            activation_date=date(2023, 1, 1),
            plan_type="prepaid"
        )
        sub_jk.upc_issued_at = date(2025, 1, 1)
        self.assertTrue(self.validator.is_valid_upc("JK123456", sub_jk, date(2025, 1, 25)))
        self.assertFalse(self.validator.is_valid_upc("JK123456", sub_jk, date(2025, 2, 1)))

    def test_br04_sim_swap_block(self):
        sub = Subscriber(
            msisdn="9876543210",
            current_operator="JI",
            circle="Kerala",
            activation_date=date(2023, 1, 1),
            plan_type="prepaid",
            sim_swap_date=date(2025, 1, 10)
        )
        # 5 days since swap -> blocked
        self.assertFalse(self.validator.can_generate_upc(sub, date(2025, 1, 15)))
        # 8 days since swap -> allowed
        self.assertTrue(self.validator.can_generate_upc(sub, date(2025, 1, 18)))

    def test_br05_activation_age(self):
        sub_recent = Subscriber(
            msisdn="9876543210",
            current_operator="JI",
            circle="Kerala",
            activation_date=date(2025, 1, 1),
            plan_type="prepaid"
        )
        self.assertFalse(self.validator.is_age_eligible(sub_recent, date(2025, 2, 1)))

        sub_old = Subscriber(
            msisdn="9876543210",
            current_operator="JI",
            circle="Kerala",
            activation_date=date(2023, 1, 1),
            plan_type="prepaid"
        )
        self.assertTrue(self.validator.is_age_eligible(sub_old, date(2025, 1, 1)))


class TestStateMachine(unittest.TestCase):
    def setUp(self):
        self.sm = StateMachine()

    def test_valid_transitions(self):
        self.assertTrue(self.sm.is_valid_transition("UPC_ISSUED", "SUBMITTED"))
        self.assertTrue(self.sm.is_valid_transition("SUBMITTED", "DONOR_REVIEW"))
        self.assertTrue(self.sm.is_valid_transition("DONOR_REVIEW", "APPROVED"))
        self.assertTrue(self.sm.is_valid_transition("DONOR_REVIEW", "REJECTED"))
        self.assertTrue(self.sm.is_valid_transition("APPROVED", "SCHEDULED"))
        self.assertTrue(self.sm.is_valid_transition("SCHEDULED", "PORTED"))

    def test_invalid_transitions(self):
        self.assertFalse(self.sm.is_valid_transition("UPC_ISSUED", "PORTED"))
        self.assertFalse(self.sm.is_valid_transition("PORTED", "CANCELLED"))


class TestServices(unittest.TestCase):
    def test_br12_window_scheduler(self):
        scheduler = WindowScheduler({"Kerala": 50})
        # 2025-01-15 is Wednesday. 3 working days: Thu(16), Fri(17), Sat(18). Next window: Sun(19) skipped -> Mon(20) or Sat
        next_w = scheduler.calculate_next_window(date(2025, 1, 15), is_intra_circle=True)
        self.assertIsInstance(next_w, date)
        self.assertGreater(next_w, date(2025, 1, 15))

    def test_br18_statistics_reporter(self):
        reporter = StatisticsReporter()
        req = PortingRequest(msisdn="9876543210")
        reporter.record_ported(req, circle="Kerala", operator="JI")
        stats = reporter.get_statistics()
        self.assertEqual(stats["total_ports_processed"], 1)
        self.assertAlmostEqual(stats["total_charges"], 6.46)


if __name__ == "__main__":
    unittest.main()
