"""Сервисный слой библиотечной системы: авторизация, права доступа и операции."""

from __future__ import annotations

from datetime import date
from typing import Optional

from .database import ConflictError, LibraryDatabase
from .models import Book, DEFAULT_GENRES, Loan, User
from .validators import (
    ValidationError,
    validate_book_input,
    validate_iso_date,
    validate_reader_name,
)


class ServiceError(Exception):
    """Базовая ошибка сервисного слоя."""


class AuthError(ServiceError):
    """Ошибка аутентификации."""


class PermissionDeniedError(ServiceError):
    """Ошибка недостаточности прав доступа."""


class LibraryService:
    """Координирует валидацию, контроль ролей и операции с базой данных."""

    def __init__(self, db: LibraryDatabase) -> None:
        self.db = db
        self._current_user: Optional[User] = None

    @property
    def current_user(self) -> Optional[User]:
        return self._current_user

    def login(self, username: str, password: str) -> User:
        if not username.strip() or not password:
            raise AuthError("Введите логин и пароль.")

        user = self.db.authenticate_user(username, password)
        if user is None:
            raise AuthError("Неверный логин или пароль.")

        self._current_user = user
        return user

    def logout(self) -> None:
        self._current_user = None

    def _require_user(self) -> User:
        if self._current_user is None:
            raise AuthError("Необходимо выполнить вход в систему.")
        return self._current_user

    def _require_admin(self) -> User:
        user = self._require_user()
        if not user.is_admin:
            raise PermissionDeniedError(
                "Недостаточно прав. Это действие доступно только администратору."
            )
        return user

    # -------------------- Каталог книг --------------------

    def list_books(self) -> list[Book]:
        self._require_user()
        return self.db.list_books()

    def get_book(self, book_id: int) -> Optional[Book]:
        self._require_user()
        return self.db.get_book(book_id)

    def list_genres(self) -> list[str]:
        self._require_user()
        seen: set[str] = set()
        result: list[str] = []
        for genre in [*DEFAULT_GENRES, *self.db.list_genres()]:
            key = genre.casefold()
            if key not in seen:
                seen.add(key)
                result.append(genre)
        return result

    def add_book(
        self,
        title: str,
        author: str,
        year: str | int,
        genre: str,
        total_copies: str | int,
    ) -> Book:
        self._require_admin()
        clean_title, clean_author, clean_year, clean_genre, clean_copies = (
            validate_book_input(title, author, year, genre, total_copies)
        )
        return self.db.add_book(
            title=clean_title,
            author=clean_author,
            year=clean_year,
            genre=clean_genre,
            total_copies=clean_copies,
        )

    def update_book(
        self,
        book_id: int,
        title: str,
        author: str,
        year: str | int,
        genre: str,
        total_copies: str | int,
    ) -> Book:
        self._require_admin()
        clean_title, clean_author, clean_year, clean_genre, clean_copies = (
            validate_book_input(title, author, year, genre, total_copies)
        )
        return self.db.update_book(
            book_id=book_id,
            title=clean_title,
            author=clean_author,
            year=clean_year,
            genre=clean_genre,
            total_copies=clean_copies,
        )

    def delete_book(self, book_id: int) -> None:
        self._require_admin()
        self.db.delete_book(book_id)

    def search_books(
        self,
        query: str = "",
        title: str = "",
        author: str = "",
        genre: str = "",
    ) -> list[Book]:
        self._require_user()
        return self.db.search_books(
            query=query,
            title=title,
            author=author,
            genre=genre,
        )

    # -------------------- Выдача и возврат --------------------

    def issue_book(
        self,
        book_id: int,
        reader_name: str,
        issue_date: Optional[str] = None,
    ) -> Loan:
        user = self._require_user()
        clean_reader = validate_reader_name(reader_name)
        raw_date = issue_date if issue_date is not None else date.today().isoformat()
        clean_date = validate_iso_date(raw_date)
        return self.db.issue_book(
            book_id=book_id,
            reader_name=clean_reader,
            issue_date=clean_date,
            issued_by=user.username,
        )

    def return_loan(
        self,
        loan_id: int,
        return_date: Optional[str] = None,
    ) -> Loan:
        self._require_user()
        clean_return = (
            validate_iso_date(return_date)
            if return_date is not None
            else date.today().isoformat()
        )
        return self.db.return_loan(loan_id=loan_id, return_date=clean_return)

    def return_book(
        self,
        book_id: int,
        return_date: Optional[str] = None,
    ) -> Loan:
        self._require_user()
        clean_return = (
            validate_iso_date(return_date)
            if return_date is not None
            else date.today().isoformat()
        )
        return self.db.return_book_by_id(book_id=book_id, return_date=clean_return)

    def list_loans(self, active_only: bool = True) -> list[Loan]:
        self._require_user()
        return self.db.list_loans(active_only=active_only)

    def get_statistics(self) -> dict[str, int]:
        self._require_user()
        return self.db.get_statistics()


__all__ = [
    "AuthError",
    "ConflictError",
    "LibraryService",
    "PermissionDeniedError",
    "ServiceError",
    "ValidationError",
]
