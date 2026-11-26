"""Юнит-тесты сервисного слоя и разграничения прав ролей."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from library_app.database import LibraryDatabase
from library_app.service import (
    AuthError,
    ConflictError,
    LibraryService,
    PermissionDeniedError,
    ValidationError,
)


class ServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = LibraryDatabase(Path(self._tmp.name) / "service_test.db")
        self.service = LibraryService(self.db)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_requires_authentication_before_operations(self) -> None:
        with self.assertRaises(AuthError):
            self.service.list_books()
        with self.assertRaises(AuthError):
            self.service.login("admin", "")
        with self.assertRaises(AuthError):
            self.service.login("admin", "badpass")

    def test_librarian_permissions_restrict_book_mutations(self) -> None:
        user = self.service.login("librarian", "lib123")
        self.assertFalse(user.is_admin)

        books = self.service.list_books()
        self.assertGreaterEqual(len(books), 10)

        with self.assertRaises(PermissionDeniedError):
            self.service.add_book("Новая", "Автор", 2022, "Роман", 2)

        with self.assertRaises(PermissionDeniedError):
            self.service.update_book(books[0].id, "Новое", "Автор", 2022, "Роман", 5)

        with self.assertRaises(PermissionDeniedError):
            self.service.delete_book(books[0].id)

        # Но библиотекарь может искать, выдавать и возвращать книги
        found = self.service.search_books(title="война")
        self.assertEqual(len(found), 1)
        book = found[0]
        before = book.available_copies

        loan = self.service.issue_book(book.id, "Олег Смирнов", "2026-11-26")
        self.assertEqual(self.service.get_book(book.id).available_copies, before - 1)

        self.service.return_loan(loan.id, "2026-11-26")
        self.assertEqual(self.service.get_book(book.id).available_copies, before)

    def test_admin_full_lifecycle(self) -> None:
        admin = self.service.login("admin", "admin123")
        self.assertTrue(admin.is_admin)

        # Некорректные данные не сохраняются
        with self.assertRaises(ValidationError):
            self.service.add_book("Книга", "Автор", "не_год", "Роман", 2)
        with self.assertRaises(ValidationError):
            self.service.add_book("Книга", "Автор", 2020, "Роман", -3)

        # Корректное добавление, редактирование, выдача, возврат и удаление
        book = self.service.add_book("Чистая архитектура", "Роберт Мартин", 2017, "Программирование", 1)
        updated = self.service.update_book(book.id, "Чистая архитектура (2-е изд.)", "Роберт Мартин", 2018, "Программирование", 1)
        self.assertEqual(updated.year, 2018)

        loan = self.service.issue_book(book.id, "Елена Волкова", "2026-11-26")
        with self.assertRaises(ConflictError):
            self.service.issue_book(book.id, "Другой читатель", "2026-11-26")

        self.service.return_loan(loan.id, "2026-11-26")
        self.service.delete_book(book.id)
        self.assertIsNone(self.service.get_book(book.id))

        self.service.logout()
        self.assertIsNone(self.service.current_user)


if __name__ == "__main__":
    unittest.main()
