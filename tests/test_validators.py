"""Юнит-тесты валидации пользовательского ввода."""

from __future__ import annotations

from datetime import date
import unittest

from library_app.validators import (
    ValidationError,
    validate_book_input,
    validate_copies,
    validate_iso_date,
    validate_reader_name,
    validate_year,
)


class ValidatorsTestCase(unittest.TestCase):
    def test_valid_book_input_strips_whitespace(self) -> None:
        title, author, year, genre, copies = validate_book_input(
            "  Идиот  ",
            "  Ф. М. Достоевский ",
            "1869",
            " Классическая литература ",
            "3",
        )
        self.assertEqual(title, "Идиот")
        self.assertEqual(author, "Ф. М. Достоевский")
        self.assertEqual(year, 1869)
        self.assertEqual(genre, "Классическая литература")
        self.assertEqual(copies, 3)

    def test_empty_required_fields_raise_validation_error(self) -> None:
        with self.assertRaises(ValidationError):
            validate_book_input("   ", "Автор", 2020, "Роман", 1)
        with self.assertRaises(ValidationError):
            validate_book_input("Книга", "", 2020, "Роман", 1)
        with self.assertRaises(ValidationError):
            validate_book_input("Книга", "Автор", 2020, "   ", 1)

    def test_validate_year_rules(self) -> None:
        self.assertEqual(validate_year("2024"), 2024)
        self.assertEqual(validate_year(1869), 1869)
        for bad in ("", "abc", "2024.5", "0", "-10", str(date.today().year + 5)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    validate_year(bad)

    def test_validate_copies_rules(self) -> None:
        self.assertEqual(validate_copies("0"), 0)
        self.assertEqual(validate_copies(15), 15)
        for bad in ("", "-1", "2.5", "много"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    validate_copies(bad)

    def test_validate_reader_and_date(self) -> None:
        self.assertEqual(validate_reader_name("  Анна Иванова "), "Анна Иванова")
        with self.assertRaises(ValidationError):
            validate_reader_name("   ")

        self.assertEqual(validate_iso_date("2026-11-26"), "2026-11-26")
        for bad_date in ("", "26-11-2026", "2026-13-01", "не дата"):
            with self.subTest(bad_date=bad_date):
                with self.assertRaises(ValidationError):
                    validate_iso_date(bad_date)


if __name__ == "__main__":
    unittest.main()
