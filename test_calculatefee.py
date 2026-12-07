import unittest
from decimal import Decimal

from calculatefee import calculate_fee


class CalculateFeeTests(unittest.TestCase):
    def test_expected_fees(self):
        cases = (
            ("10.00", "2.00"),
            ("50.00", "2.00"),
            ("66.67", "2.00"),
            ("100.00", "3.00"),
            ("1000.00", "30.00"),
        )
        for amount, expected_fee in cases:
            with self.subTest(amount=amount):
                self.assertEqual(calculate_fee(amount), Decimal(expected_fee))

    def test_rounds_percentage_to_cents_half_up(self):
        self.assertEqual(calculate_fee("83.50"), Decimal("2.51"))

    def test_accepts_numeric_amounts(self):
        self.assertEqual(calculate_fee(100), Decimal("3.00"))
        self.assertEqual(calculate_fee(100.0), Decimal("3.00"))

    def test_rejects_amounts_outside_transfer_limits(self):
        for amount in ("9.99", "1000.01", "NaN", "Infinity"):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    calculate_fee(amount)

    def test_rejects_amounts_with_sub_cent_precision(self):
        with self.assertRaises(ValueError):
            calculate_fee("66.671")

    def test_rejects_boolean_amount(self):
        with self.assertRaises(ValueError):
            calculate_fee(True)


if __name__ == "__main__":
    unittest.main()
