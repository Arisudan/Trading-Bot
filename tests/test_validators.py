import unittest
from decimal import Decimal

from bot.validators import validate_order_inputs, validate_price, validate_quantity


class ValidateQuantityTests(unittest.TestCase):
    def test_accepts_positive_decimal_string(self):
        self.assertEqual(validate_quantity("0.001"), Decimal("0.001"))

    def test_rejects_non_positive_quantity(self):
        with self.assertRaises(ValueError):
            validate_quantity("0")


class ValidatePriceTests(unittest.TestCase):
    def test_returns_none_for_empty_price(self):
        self.assertIsNone(validate_price(None))

    def test_accepts_positive_price(self):
        self.assertEqual(validate_price("3500"), Decimal("3500"))


class ValidateOrderInputsTests(unittest.TestCase):
    def test_requires_price_for_limit_order(self):
        with self.assertRaises(ValueError):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="BUY",
                order_type="LIMIT",
                quantity="0.001",
            )

    def test_requires_stop_price_for_stop_market_order(self):
        with self.assertRaises(ValueError):
            validate_order_inputs(
                symbol="BTCUSDT",
                side="BUY",
                order_type="STOP_MARKET",
                quantity="0.001",
            )

    def test_normalises_case_and_returns_decimals(self):
        validated = validate_order_inputs(
            symbol=" btcusdt ",
            side="buy",
            order_type="market",
            quantity="0.001",
        )

        self.assertEqual(validated["symbol"], "BTCUSDT")
        self.assertEqual(validated["side"], "BUY")
        self.assertEqual(validated["order_type"], "MARKET")
        self.assertEqual(validated["quantity"], Decimal("0.001"))


if __name__ == "__main__":
    unittest.main()