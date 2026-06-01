import unittest

from bot.client import BinanceAPIError, BinanceClientError, BinanceFuturesClient


class FakeResponse:
    def __init__(self, *, status_code=200, text="", payload=None, ok=True):
        self.status_code = status_code
        self.text = text
        self._payload = payload
        self.ok = ok

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class HandleResponseTests(unittest.TestCase):
    def test_raises_binance_api_error_for_json_error_payload(self):
        response = FakeResponse(
            status_code=400,
            text='{"code":-1121,"msg":"Invalid symbol."}',
            payload={"code": -1121, "msg": "Invalid symbol."},
            ok=False,
        )

        with self.assertRaises(BinanceAPIError) as context:
            BinanceFuturesClient._handle_response(response)

        self.assertEqual(context.exception.code, -1121)
        self.assertEqual(context.exception.message, "Invalid symbol.")

    def test_raises_binance_api_error_for_non_json_http_failure(self):
        response = FakeResponse(
            status_code=500,
            text="Server exploded",
            payload=ValueError("not json"),
            ok=False,
        )

        with self.assertRaises(BinanceAPIError) as context:
            BinanceFuturesClient._handle_response(response)

        self.assertEqual(context.exception.code, 500)
        self.assertEqual(context.exception.http_status, 500)

    def test_raises_client_error_for_non_json_success_response(self):
        response = FakeResponse(
            status_code=200,
            text="OK but not JSON",
            payload=ValueError("not json"),
            ok=True,
        )

        with self.assertRaises(BinanceClientError):
            BinanceFuturesClient._handle_response(response)


if __name__ == "__main__":
    unittest.main()