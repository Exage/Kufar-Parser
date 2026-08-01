import unittest
from unittest.mock import Mock, call, patch

import requests

import main
from parser import kufar_parser


def forbidden_error(url: str) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = 403
    response.url = url
    return requests.HTTPError(
        f"403 Client Error: Forbidden for url: {url}",
        response=response,
    )


class KufarRetryTests(unittest.TestCase):
    @patch("parser.kufar_parser.requests.Session")
    def test_retry_configuration_includes_forbidden(self, session_class: Mock) -> None:
        session = session_class.return_value
        response = session.get.return_value
        response.text = "<html></html>"
        response.raise_for_status.return_value = None

        kufar_parser.parse_kufar_ads("https://example.test/cards", max_pages=1)

        https_adapter = next(
            mounted_adapter
            for mounted_prefix, mounted_adapter in (
                mounted_call.args for mounted_call in session.mount.call_args_list
            )
            if mounted_prefix == "https://"
        )
        retries = https_adapter.max_retries

        self.assertIn(403, retries.status_forcelist)
        self.assertEqual(retries.total, 3)
        self.assertEqual(retries.status, 3)
        self.assertEqual(retries.backoff_factor, 5.0)
        self.assertFalse(retries.raise_on_status)


class ForbiddenNotificationTests(unittest.TestCase):
    @patch("main.send_alert_message")
    def test_forbidden_summary_contains_names_and_links(
        self,
        send_alert_message: Mock,
    ) -> None:
        rules = [
            {
                "name": "5070ti",
                "categoryUrl": "https://example.test/5070ti",
            },
            {
                "name": "9070xt",
                "categoryUrl": "https://example.test/9070xt",
            },
        ]

        main.notify_forbidden_rules(rules)

        message = send_alert_message.call_args.args[0]
        self.assertIn("Forbidden (403)", message)
        self.assertIn("5070ti", message)
        self.assertIn("https://example.test/5070ti", message)
        self.assertIn("9070xt", message)
        self.assertIn("https://example.test/9070xt", message)
        send_alert_message.assert_called_once_with(message, parse_mode=None)

    @patch("main.notify_error")
    @patch("main.notify_forbidden_rules")
    @patch("main.send_notifications_for_products")
    @patch("main.get_unnotified_products", return_value=[])
    @patch("main.upsert_new_products", return_value=[])
    @patch("main.parse_kufar_ads")
    @patch("main.load_rules")
    @patch("main.init_db")
    @patch("main.wait_for_database")
    def test_run_groups_forbidden_rules_into_one_notification(
        self,
        _wait_for_database: Mock,
        _init_db: Mock,
        load_rules: Mock,
        parse_kufar_ads: Mock,
        _upsert_new_products: Mock,
        _get_unnotified_products: Mock,
        _send_notifications_for_products: Mock,
        notify_forbidden_rules: Mock,
        notify_error: Mock,
    ) -> None:
        rules = [
            {"name": "5070ti", "categoryUrl": "https://example.test/5070ti"},
            {"name": "9070xt", "categoryUrl": "https://example.test/9070xt"},
            {"name": "5060", "categoryUrl": "https://example.test/5060"},
        ]
        load_rules.return_value = rules
        parser_error = RuntimeError("parser broke")
        parse_kufar_ads.side_effect = [
            forbidden_error(rules[0]["categoryUrl"]),
            forbidden_error(rules[1]["categoryUrl"]),
            parser_error,
        ]

        main.run()

        notify_forbidden_rules.assert_called_once_with(rules[:2])
        notify_error.assert_called_once()
        self.assertEqual(
            notify_error.call_args,
            call("[RULE FAILED] 5060", parser_error),
        )


if __name__ == "__main__":
    unittest.main()
