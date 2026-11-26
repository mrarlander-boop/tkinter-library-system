"""Функции валидации пользовательского ввода."""

from __future__ import annotations

from datetime import date, datetime


class ValidationError(ValueError):
    """Ошибка проверки входных данных."""


def validate_non_empty(value: str, field_name: str) -> str:
    """Проверяет, что строковое поле заполнено, и возвращает очищенное значение."""
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"Поле «{field_name}» обязательно для заполнения.")
    return cleaned


def validate_year(value: str | int) -> int:
    """Проверяет год издания (целое число в допустимом диапазоне)."""
    raw = str(value).strip()
    if not raw:
        raise ValidationError("Поле «Год издания» обязательно для заполнения.")
    try:
        year = int(raw)
    except ValueError as exc:
        raise ValidationError("Поле «Год издания» должно быть целым числом.") from exc

    max_year = date.today().year + 1
    if year < 1 or year > max_year:
        raise ValidationError(
            f"Год издания должен быть целым числом от 1 до {max_year}."
        )
    return year


def validate_copies(value: str | int) -> int:
    """Проверяет количество экземпляров (целое число >= 0)."""
    raw = str(value).strip()
    if not raw:
        raise ValidationError(
            "Поле «Количество экземпляров» обязательно для заполнения."
        )
    try:
        copies = int(raw)
    except ValueError as exc:
        raise ValidationError(
            "Поле «Количество экземпляров» должно быть целым числом."
        ) from exc

    if copies < 0:
        raise ValidationError(
            "Количество экземпляров не может быть меньше нуля."
        )
    return copies


def validate_book_input(
    title: str,
    author: str,
    year: str | int,
    genre: str,
    total_copies: str | int,
) -> tuple[str, str, int, str, int]:
    """Полная валидация данных книги перед сохранением."""
    clean_title = validate_non_empty(title, "Название книги")
    clean_author = validate_non_empty(author, "Автор")
    clean_year = validate_year(year)
    clean_genre = validate_non_empty(genre, "Жанр")
    clean_copies = validate_copies(total_copies)
    return clean_title, clean_author, clean_year, clean_genre, clean_copies


def validate_reader_name(reader_name: str) -> str:
    """Проверяет имя читателя при выдаче книги."""
    return validate_non_empty(reader_name, "Имя читателя")


def validate_iso_date(date_str: str) -> str:
    """Проверяет дату в формате ГГГГ-ММ-ДД."""
    cleaned = date_str.strip()
    if not cleaned:
        raise ValidationError("Поле «Дата выдачи» обязательно для заполнения.")
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(
            "Дата должна быть указана в формате ГГГГ-ММ-ДД (например, 2026-11-26)."
        ) from exc
    return parsed.isoformat()
