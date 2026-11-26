"""Юнит-тесты слоя хранения SQLite: seed, поиск, транзакции и сохранение между запусками."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from library_app.database import ConflictError, LibraryDatabase
from library_app.models import ROLE_ADMIN, ROLE_LIBRARIAN


class DatabaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_library.db"
        self.db = LibraryDatabase(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_initial_seed_creates_users_and_at_least_10_books(self) -> None:
        users = self.db.list_users()
        roles = {u.username: u.role for u in users}
        self.assertEqual(roles["admin"], ROLE_ADMIN)
        self.assertEqual(roles["librarian"], ROLE_LIBRARIAN)

        books = self.db.list_books()
        self.assertGreaterEqual(len(books), 10)

        # Проверяем инвариант: доступно <= всего и соответствует активным выдачам
        active_loans = self.db.list_loans(active_only=True)
        loans_by_book: dict[int, int] = {}
        for loan in active_loans:
            if loan.book_id is not None:
                loans_by_book[loan.book_id] = loans_by_book.get(loan.book_id, 0) + 1

        for book in books:
            self.assertEqual(
                book.available_copies,
                book.total_copies - loans_by_book.get(book.id, 0),
            )

    def test_authentication_checks_password_and_username(self) -> None:
        admin = self.db.authenticate_user("admin", "admin123")
        self.assertIsNotNone(admin)
        assert admin is not None
        self.assertTrue(admin.is_admin)

        librarian = self.db.authenticate_user("LIBRARIAN", "lib123")
        self.assertIsNotNone(librarian)
        assert librarian is not None
        self.assertFalse(librarian.is_admin)

        self.assertIsNone(self.db.authenticate_user("admin", "wrong"))
        self.assertIsNone(self.db.authenticate_user("unknown", "admin123"))

    def test_cyrillic_case_insensitive_partial_search(self) -> None:
        by_title = self.db.search_books(title="войн")
        self.assertEqual([b.title for b in by_title], ["Война и мир"])

        by_author_upper = self.db.search_books(author="ДОСТОЕВ")
        self.assertEqual([b.title for b in by_author_upper], ["Преступление и наказание"])

        by_genre = self.db.search_books(genre="програм")
        self.assertEqual(len(by_genre), 2)

        combined = self.db.search_books(title="алгор", author="бхарг", genre="програм")
        self.assertEqual([b.title for b in combined], ["Грокаем алгоритмы"])

        no_matches = self.db.search_books(title="несуществующая_книга_xyz")
        self.assertEqual(no_matches, [])

    def test_persistence_across_restarts(self) -> None:
        added = self.db.add_book("Солярис", "Станислав Лем", 1961, "Научная фантастика", 2)
        self.db.issue_book(added.id, "Мария Соколова", "2026-11-26", "librarian")

        # Повторное открытие БД имитирует перезапуск программы
        reopened = LibraryDatabase(self.db_path)
        reloaded = reopened.get_book(added.id)
        self.assertIsNotNone(reloaded)
        assert reloaded is not None
        self.assertEqual(reloaded.title, "Солярис")
        self.assertEqual(reloaded.total_copies, 2)
        self.assertEqual(reloaded.available_copies, 1)

        loans = reopened.list_loans(active_only=True)
        self.assertTrue(any(l.reader_name == "Мария Соколова" for l in loans))

    def test_cannot_issue_when_zero_available_or_return_beyond_total(self) -> None:
        book = self.db.add_book("Редкая книга", "Автор", 2000, "История", 1)
        loan = self.db.issue_book(book.id, "Читатель 1", "2026-11-26", "admin")

        with self.assertRaises(ConflictError):
            self.db.issue_book(book.id, "Читатель 2", "2026-11-26", "admin")

        self.db.return_loan(loan.id, "2026-11-26")

        # Повторный возврат той же выдачи запрещён
        with self.assertRaises(ConflictError):
            self.db.return_loan(loan.id, "2026-11-26")

        # Возврат книги, все экземпляры которой уже в библиотеке, запрещён
        with self.assertRaises(ConflictError):
            self.db.return_book_by_id(book.id, "2026-11-26")

    def test_update_and_delete_constraints_with_active_loans(self) -> None:
        book = self.db.add_book("Тестовая книга", "Автор", 2020, "Роман", 2)
        loan1 = self.db.issue_book(book.id, "Читатель А", "2026-11-26", "admin")
        loan2 = self.db.issue_book(book.id, "Читатель Б", "2026-11-26", "admin")

        # Нельзя уменьшить общее число ниже числа выданных экземпляров (2)
        with self.assertRaises(ConflictError):
            self.db.update_book(book.id, "Тестовая книга", "Автор", 2020, "Роман", 1)

        # Увеличение общего числа корректно пересчитывает доступные
        updated = self.db.update_book(book.id, "Новое название", "Автор", 2021, "Роман", 4)
        self.assertEqual(updated.total_copies, 4)
        self.assertEqual(updated.available_copies, 2)

        # Нельзя удалить книгу с активными выдачами
        with self.assertRaises(ConflictError):
            self.db.delete_book(book.id)

        # После возврата всех экземпляров книгу можно удалить (история возвратов сохраняется)
        self.db.return_loan(loan1.id, "2026-11-26")
        self.db.return_loan(loan2.id, "2026-11-26")
        self.db.delete_book(book.id)
        self.assertIsNone(self.db.get_book(book.id))

        history = self.db.list_loans(active_only=False)
        self.assertTrue(any(l.id == loan1.id and l.book_id is None for l in history))


if __name__ == "__main__":
    unittest.main()
