import unittest
from decimal import Decimal
from unittest.mock import Mock

from bot.client import BinanceAPIError
from bot.orders import place_order


class PlaceOrderTests(unittest.TestCase):
    def test_builds_market_order_payload(self):
        client = Mock()
        client.get_symbol_filters.return_value = {
            "LOT_SIZE": {"stepSize": "0.001"},
            "PRICE_FILTER": {"tickSize": "0.01"},
        }
        client.place_order.return_value = {
            "orderId": 123,
            "symbol": "BTCUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "MARKET",
            "origQty": "0.001",
            "executedQty": "0",
            "avgPrice": "0",
            "price": "0",
            "stopPrice": "0",
        }

        result = place_order(
            client=client,
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.001"),
        )

        client.place_order.assert_called_once()
        self.assertEqual(client.place_order.call_args.kwargs["type"], "MARKET")
        self.assertNotIn("price", client.place_order.call_args.kwargs)
        self.assertNotIn("stopPrice", client.place_order.call_args.kwargs)
        self.assertEqual(result["order_id"], 123)

    def test_builds_limit_order_payload_with_time_in_force(self):
        client = Mock()
        client.get_symbol_filters.return_value = {
            "LOT_SIZE": {"stepSize": "0.001"},
            "PRICE_FILTER": {"tickSize": "0.01"},
        }
        client.place_order.return_value = {
            "orderId": 456,
            "symbol": "ETHUSDT",
            "status": "NEW",
            "side": "SELL",
            "type": "LIMIT",
            "origQty": "0.1",
            "executedQty": "0",
            "avgPrice": "0",
            "price": "3500",
            "timeInForce": "GTC",
        }

        place_order(
            client=client,
            symbol="ETHUSDT",
            side="SELL",
            order_type="LIMIT",
            quantity=Decimal("0.1"),
            price=Decimal("3500"),
            time_in_force="GTC",
        )

        self.assertEqual(client.place_order.call_args.kwargs["price"], "3500")
        self.assertEqual(client.place_order.call_args.kwargs["timeInForce"], "GTC")

    def test_builds_stop_market_payload(self):
        client = Mock()
        client.get_symbol_filters.return_value = {
            "LOT_SIZE": {"stepSize": "0.001"},
            "PRICE_FILTER": {"tickSize": "0.01"},
        }
        client.place_order.return_value = {
            "orderId": 789,
            "symbol": "BTCUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "STOP_MARKET",
            "origQty": "0.001",
            "executedQty": "0",
            "avgPrice": "0",
            "price": "0",
            "stopPrice": "65000",
        }

        place_order(
            client=client,
            symbol="BTCUSDT",
            side="BUY",
            order_type="STOP_MARKET",
            quantity=Decimal("0.001"),
            stop_price=Decimal("65000"),
        )

        self.assertEqual(client.place_order.call_args.kwargs["stopPrice"], "65000")

    def test_quantizes_quantity_down_to_step(self):
        client = Mock()
        client.get_symbol_filters.return_value = {
            "LOT_SIZE": {"stepSize": "0.001"},
            "PRICE_FILTER": {"tickSize": "0.01"},
        }
        client.place_order.return_value = {
            "orderId": 101,
            "symbol": "BTCUSDT",
            "status": "NEW",
            "side": "BUY",
            "type": "MARKET",
            "origQty": "0.001",
            "executedQty": "0",
            "avgPrice": "0",
            "price": "0",
            "stopPrice": "0",
        }

        # request a quantity with extra precision; expect it to be rounded DOWN to 0.001
        place_order(
            client=client,
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.0013"),
        )

        self.assertEqual(client.place_order.call_args.kwargs["quantity"], "0.001")

    def test_retries_on_precision_error_with_reduced_precision(self):
        client = Mock()
        client.get_symbol_filters.return_value = {
            "LOT_SIZE": {"stepSize": "0.001"},
            "PRICE_FILTER": {"tickSize": "0.01"},
        }
        client.place_order.side_effect = [
            BinanceAPIError(code=-1111, message="Precision is over the maximum defined for this asset."),
            {
                "orderId": 202,
                "symbol": "BTCUSDT",
                "status": "NEW",
                "side": "BUY",
                "type": "MARKET",
                "origQty": "0.12",
                "executedQty": "0",
                "avgPrice": "0",
                "price": "0",
                "stopPrice": "0",
            },
        ]

        result = place_order(
            client=client,
            symbol="BTCUSDT",
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("0.1234"),
        )

        self.assertEqual(client.place_order.call_count, 2)
        self.assertEqual(client.place_order.call_args_list[0].kwargs["quantity"], "0.123")
        self.assertEqual(client.place_order.call_args_list[1].kwargs["quantity"], "0.12")
        self.assertEqual(result["order_id"], 202)


if __name__ == "__main__":
    unittest.main()