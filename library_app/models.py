"""Модели данных библиотечной системы."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

ROLE_ADMIN = "admin"
ROLE_LIBRARIAN = "librarian"

ROLE_LABELS = {
    ROLE_ADMIN: "Администратор",
    ROLE_LIBRARIAN: "Библиотекарь",
}

DEFAULT_GENRES = [
    "Классическая литература",
    "Научная фантастика",
    "Фэнтези",
    "Детектив",
    "Программирование",
    "Научпоп",
    "История",
    "Психология",
    "Поэзия",
    "Приключения",
    "Роман",
    "Философия",
]


@dataclass(frozen=True)
class User:
    """Пользователь системы."""

    id: int
    username: str
    full_name: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)


@dataclass(frozen=True)
class Book:
    """Запись о книге в каталоге библиотеки."""

    id: int
    title: str
    author: str
    year: int
    genre: str
    total_copies: int
    available_copies: int

    @property
    def issued_copies(self) -> int:
        return self.total_copies - self.available_copies


@dataclass(frozen=True)
class Loan:
    """Запись о выдаче книги читателю."""

    id: int
    book_id: Optional[int]
    book_title: str
    book_author: str
    reader_name: str
    issue_date: str
    return_date: Optional[str]
    issued_by: str

    @property
    def is_active(self) -> bool:
        return self.return_date is None

    @property
    def status_label(self) -> str:
        return "Выдана" if self.is_active else f"Возвращена ({self.return_date})"
