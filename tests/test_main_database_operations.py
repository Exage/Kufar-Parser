import unittest
from unittest.mock import Mock, patch

from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

import main
from database.models import Base, Product


def operational_error() -> OperationalError:
    return OperationalError("SELECT 1", {}, ConnectionError("timeout"))


class MainDatabaseOperationTests(unittest.TestCase):
    @patch("database.retry.random.uniform", return_value=0)
    @patch("database.retry.time.sleep")
    @patch("main.get_session")
    def test_retry_uses_a_new_session(
        self,
        get_session: Mock,
        _sleep: Mock,
        _uniform: Mock,
    ) -> None:
        failed_session = Mock()
        failed_session.execute.side_effect = operational_error()

        recovered_session = Mock()
        recovered_result = recovered_session.execute.return_value
        recovered_result.scalar_one_or_none.return_value = 123

        get_session.side_effect = [failed_session, recovered_session]

        self.assertTrue(main.is_product_notified(123))
        self.assertEqual(get_session.call_count, 2)
        failed_session.close.assert_called_once_with()
        recovered_session.close.assert_called_once_with()

    def test_repeated_kufar_id_does_not_create_duplicate(self) -> None:
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine)
        items = [
            {
                "kufar_id": "same-id",
                "title": "Тестовый товар",
                "price": 100,
                "url": "https://example.test/product",
            }
        ]

        with patch("main.get_session", side_effect=session_factory):
            first_result = main.upsert_new_products(items, "Тест")
            second_result = main.upsert_new_products(items, "Тест")

        with session_factory() as session:
            product_count = session.execute(
                select(func.count()).select_from(Product)
            ).scalar_one()

        self.assertEqual(len(first_result), 1)
        self.assertEqual(second_result, [])
        self.assertEqual(product_count, 1)


if __name__ == "__main__":
    unittest.main()
