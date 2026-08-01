import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError, OperationalError

from database.db import _engine_options
from database.models import Base
from database.retry import retry_database


def operational_error() -> OperationalError:
    return OperationalError("SELECT 1", {}, ConnectionError("timeout"))


class RetryDatabaseTests(unittest.TestCase):
    def test_returns_on_first_attempt(self) -> None:
        operation = Mock(return_value="ok")
        wrapped = retry_database()(operation)

        self.assertEqual(wrapped(), "ok")
        operation.assert_called_once_with()

    @patch("database.retry.random.uniform", return_value=0)
    @patch("database.retry.time.sleep")
    def test_retries_operational_error_with_new_attempt(
        self,
        sleep: Mock,
        _uniform: Mock,
    ) -> None:
        operation = Mock(side_effect=[operational_error(), operational_error(), "ok"])
        dispose = Mock()
        wrapped = retry_database(
            attempts=5,
            base_delay=3,
            dispose_callback=dispose,
        )(operation)

        self.assertEqual(wrapped(), "ok")
        self.assertEqual(operation.call_count, 3)
        self.assertEqual(dispose.call_count, 2)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [3, 6])

    @patch("database.retry.time.sleep")
    def test_raises_after_last_attempt(self, _sleep: Mock) -> None:
        operation = Mock(side_effect=operational_error())
        dispose = Mock()
        wrapped = retry_database(attempts=3, dispose_callback=dispose)(operation)

        with self.assertRaises(OperationalError):
            wrapped()

        self.assertEqual(operation.call_count, 3)
        self.assertEqual(dispose.call_count, 3)

    @patch("database.retry.time.sleep")
    def test_does_not_retry_integrity_error(self, sleep: Mock) -> None:
        error = IntegrityError("INSERT", {}, ValueError("duplicate"))
        operation = Mock(side_effect=error)
        dispose = Mock()
        wrapped = retry_database(dispose_callback=dispose)(operation)

        with self.assertRaises(IntegrityError):
            wrapped()

        operation.assert_called_once_with()
        dispose.assert_not_called()
        sleep.assert_not_called()


class DatabaseConfigurationTests(unittest.TestCase):
    def test_postgresql_engine_has_resilient_connection_options(self) -> None:
        with patch("database.db.DB_CONNECT_TIMEOUT", 10):
            options = _engine_options(
                "postgresql://user:password@example.com/database"
            )

        self.assertTrue(options["pool_pre_ping"])
        self.assertEqual(options["pool_recycle"], 300)
        self.assertEqual(options["connect_args"]["connect_timeout"], 10)
        self.assertEqual(
            options["connect_args"]["application_name"],
            "kufar-parser",
        )

    def test_notification_product_id_is_unique(self) -> None:
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)

        indexes = inspect(engine).get_indexes("notifications")

        self.assertTrue(
            any(
                index.get("unique")
                and index.get("column_names") == ["product_id"]
                for index in indexes
            )
        )


if __name__ == "__main__":
    unittest.main()
