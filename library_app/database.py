"""Слой хранения данных на базе SQLite."""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator, Optional

from .models import Book, Loan, ROLE_ADMIN, ROLE_LIBRARIAN, User


class DatabaseError(Exception):
    """Базовая ошибка работы с базой данных."""


class ConflictError(DatabaseError):
    """Ошибка нарушения бизнес-инварианта или состояния данных."""


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Создаёт солёный PBKDF2-HMAC-SHA256 хэш пароля."""
    salt_bytes = salt if salt is not None else os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        100_000,
    )
    return f"{salt_bytes.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверяет пароль против сохранённого хэша."""
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt_bytes = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        100_000,
    )
    return hmac.compare_digest(candidate, expected)


def _py_casefold(value: Optional[str]) -> str:
    """Unicode-регистронезависимое преобразование (корректно для кириллицы)."""
    if value is None:
        return ""
    return value.casefold()


DEMO_BOOKS: list[tuple[str, str, int, str, int]] = [
    ("Война и мир", "Лев Толстой", 1869, "Классическая литература", 4),
    ("Преступление и наказание", "Фёдор Достоевский", 1866, "Классическая литература", 3),
    ("Мастер и Маргарита", "Михаил Булгаков", 1967, "Классическая литература", 5),
    ("Евгений Онегин", "Александр Пушкин", 1833, "Поэзия", 3),
    ("1984", "Джордж Оруэлл", 1949, "Научная фантастика", 4),
    ("Дюна", "Фрэнк Герберт", 1965, "Научная фантастика", 2),
    ("Властелин колец", "Дж. Р. Р. Толкин", 1954, "Фэнтези", 3),
    ("Убийство в Восточном экспрессе", "Агата Кристи", 1934, "Детектив", 2),
    ("Чистый код", "Роберт Мартин", 2008, "Программирование", 3),
    ("Грокаем алгоритмы", "Адитья Бхаргава", 2016, "Программирование", 4),
    ("Краткая история времени", "Стивен Хокинг", 1988, "Научпоп", 2),
    ("Sapiens. Краткая история человечества", "Юваль Ной Харари", 2011, "История", 3),
]


class LibraryDatabase:
    """Инкапсулирует операции с SQLite для пользователей, книг и выдач."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_initial_data()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.create_function("py_lower", 1, _py_casefold)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin', 'librarian'))
                );

                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    genre TEXT NOT NULL,
                    total_copies INTEGER NOT NULL CHECK(total_copies >= 0),
                    available_copies INTEGER NOT NULL CHECK(
                        available_copies >= 0 AND available_copies <= total_copies
                    )
                );

                CREATE TABLE IF NOT EXISTS loans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER REFERENCES books(id) ON DELETE SET NULL,
                    book_title TEXT NOT NULL,
                    book_author TEXT NOT NULL,
                    reader_name TEXT NOT NULL,
                    issue_date TEXT NOT NULL,
                    return_date TEXT,
                    issued_by TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def _seed_initial_data(self) -> None:
        """Заполняет базу демонстрационными данными только при первом запуске."""
        with self._connect() as conn:
            seeded = conn.execute(
                "SELECT value FROM meta WHERE key = 'seeded'"
            ).fetchone()
            if seeded is not None:
                return

            user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if user_count == 0:
                conn.executemany(
                    """
                    INSERT INTO users (username, password_hash, full_name, role)
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        ("admin", hash_password("admin123"), "Администратор системы", ROLE_ADMIN),
                        ("librarian", hash_password("lib123"), "Дежурный библиотекарь", ROLE_LIBRARIAN),
                    ],
                )

            book_count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
            if book_count == 0:
                conn.executemany(
                    """
                    INSERT INTO books (title, author, year, genre, total_copies, available_copies)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (title, author, year, genre, copies, copies)
                        for title, author, year, genre, copies in DEMO_BOOKS
                    ],
                )

                # Добавляем пару демонстрационных выдач для наглядности раздела выдач/возврата
                today = date.today()
                demo_loans = [
                    ("Мастер и Маргарита", "Иван Петров", (today - timedelta(days=5)).isoformat()),
                    ("Грокаем алгоритмы", "Алина Смирнова", (today - timedelta(days=2)).isoformat()),
                ]
                for book_title, reader_name, issue_date in demo_loans:
                    book_row = conn.execute(
                        "SELECT id, title, author, available_copies FROM books WHERE title = ?",
                        (book_title,),
                    ).fetchone()
                    if book_row and book_row["available_copies"] > 0:
                        conn.execute(
                            "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                            (book_row["id"],),
                        )
                        conn.execute(
                            """
                            INSERT INTO loans (book_id, book_title, book_author, reader_name, issue_date, return_date, issued_by)
                            VALUES (?, ?, ?, ?, ?, NULL, ?)
                            """,
                            (
                                book_row["id"],
                                book_row["title"],
                                book_row["author"],
                                reader_name,
                                issue_date,
                                "librarian",
                            ),
                        )

            conn.execute("INSERT INTO meta (key, value) VALUES ('seeded', '1')")

    # -------------------- Пользователи --------------------

    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        """Возвращает пользователя при верном логине и пароле, иначе None."""
        cleaned_username = username.strip()
        if not cleaned_username or not password:
            return None

        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, username, password_hash, full_name, role
                FROM users
                WHERE py_lower(username) = py_lower(?)
                """,
                (cleaned_username,),
            ).fetchone()

        if row is None or not verify_password(password, row["password_hash"]):
            return None

        return User(
            id=row["id"],
            username=row["username"],
            full_name=row["full_name"],
            role=row["role"],
        )

    def list_users(self) -> list[User]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, username, full_name, role FROM users ORDER BY id"
            ).fetchall()
        return [
            User(
                id=row["id"],
                username=row["username"],
                full_name=row["full_name"],
                role=row["role"],
            )
            for row in rows
        ]

    # -------------------- Книги --------------------

    @staticmethod
    def _row_to_book(row: sqlite3.Row) -> Book:
        return Book(
            id=row["id"],
            title=row["title"],
            author=row["author"],
            year=row["year"],
            genre=row["genre"],
            total_copies=row["total_copies"],
            available_copies=row["available_copies"],
        )

    def list_books(self) -> list[Book]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, author, year, genre, total_copies, available_copies
                FROM books
                ORDER BY id ASC
                """
            ).fetchall()
        return [self._row_to_book(row) for row in rows]

    def get_book(self, book_id: int) -> Optional[Book]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, title, author, year, genre, total_copies, available_copies
                FROM books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
        return self._row_to_book(row) if row is not None else None

    def list_genres(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT genre FROM books ORDER BY py_lower(genre) ASC"
            ).fetchall()
        return [row["genre"] for row in rows]

    def add_book(
        self,
        title: str,
        author: str,
        year: int,
        genre: str,
        total_copies: int,
    ) -> Book:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO books (title, author, year, genre, total_copies, available_copies)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, author, year, genre, total_copies, total_copies),
            )
            book_id = cursor.lastrowid
            row = conn.execute(
                """
                SELECT id, title, author, year, genre, total_copies, available_copies
                FROM books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
        return self._row_to_book(row)

    def update_book(
        self,
        book_id: int,
        title: str,
        author: str,
        year: int,
        genre: str,
        total_copies: int,
    ) -> Book:
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT id, total_copies, available_copies
                FROM books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
            if existing is None:
                raise ConflictError("Выбранная книга не найдена в базе данных.")

            issued_copies = existing["total_copies"] - existing["available_copies"]
            if total_copies < issued_copies:
                raise ConflictError(
                    f"Нельзя указать общее количество меньше {issued_copies}: "
                    f"сейчас на руках у читателей находится {issued_copies} экз."
                )

            new_available = total_copies - issued_copies
            conn.execute(
                """
                UPDATE books
                SET title = ?, author = ?, year = ?, genre = ?,
                    total_copies = ?, available_copies = ?
                WHERE id = ?
                """,
                (title, author, year, genre, total_copies, new_available, book_id),
            )
            # Обновляем название и автора в активных выдачах для согласованности
            conn.execute(
                """
                UPDATE loans
                SET book_title = ?, book_author = ?
                WHERE book_id = ? AND return_date IS NULL
                """,
                (title, author, book_id),
            )
            row = conn.execute(
                """
                SELECT id, title, author, year, genre, total_copies, available_copies
                FROM books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
        return self._row_to_book(row)

    def delete_book(self, book_id: int) -> None:
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, total_copies, available_copies FROM books WHERE id = ?",
                (book_id,),
            ).fetchone()
            if existing is None:
                raise ConflictError("Выбранная книга не найдена в базе данных.")

            active_loans = conn.execute(
                "SELECT COUNT(*) FROM loans WHERE book_id = ? AND return_date IS NULL",
                (book_id,),
            ).fetchone()[0]
            if active_loans > 0:
                raise ConflictError(
                    f"Нельзя удалить книгу: не возвращено экземпляров — {active_loans}. "
                    "Сначала оформите возврат."
                )

            conn.execute("DELETE FROM books WHERE id = ?", (book_id,))

    def search_books(
        self,
        query: str = "",
        title: str = "",
        author: str = "",
        genre: str = "",
    ) -> list[Book]:
        """Регистронезависимый поиск по части слова по названию, автору и жанру."""
        conditions: list[str] = []
        params: list[str] = []

        if query.strip():
            q = query.strip()
            conditions.append(
                "(instr(py_lower(title), py_lower(?)) > 0 "
                "OR instr(py_lower(author), py_lower(?)) > 0 "
                "OR instr(py_lower(genre), py_lower(?)) > 0)"
            )
            params.extend([q, q, q])

        if title.strip():
            conditions.append("instr(py_lower(title), py_lower(?)) > 0")
            params.append(title.strip())

        if author.strip():
            conditions.append("instr(py_lower(author), py_lower(?)) > 0")
            params.append(author.strip())

        if genre.strip():
            conditions.append("instr(py_lower(genre), py_lower(?)) > 0")
            params.append(genre.strip())

        sql = (
            "SELECT id, title, author, year, genre, total_copies, available_copies "
            "FROM books"
        )
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY id ASC"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_book(row) for row in rows]

    # -------------------- Выдача и возврат --------------------

    @staticmethod
    def _row_to_loan(row: sqlite3.Row) -> Loan:
        return Loan(
            id=row["id"],
            book_id=row["book_id"],
            book_title=row["book_title"],
            book_author=row["book_author"],
            reader_name=row["reader_name"],
            issue_date=row["issue_date"],
            return_date=row["return_date"],
            issued_by=row["issued_by"],
        )

    def issue_book(
        self,
        book_id: int,
        reader_name: str,
        issue_date: str,
        issued_by: str,
    ) -> Loan:
        with self._connect() as conn:
            book = conn.execute(
                """
                SELECT id, title, author, total_copies, available_copies
                FROM books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
            if book is None:
                raise ConflictError("Выбранная книга не найдена.")
            if book["available_copies"] <= 0:
                raise ConflictError(
                    f"Книгу «{book['title']}» невозможно выдать: нет доступных экземпляров."
                )

            conn.execute(
                "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?",
                (book_id,),
            )
            cursor = conn.execute(
                """
                INSERT INTO loans (
                    book_id, book_title, book_author, reader_name, issue_date, return_date, issued_by
                )
                VALUES (?, ?, ?, ?, ?, NULL, ?)
                """,
                (book_id, book["title"], book["author"], reader_name, issue_date, issued_by),
            )
            loan_row = conn.execute(
                """
                SELECT id, book_id, book_title, book_author, reader_name, issue_date, return_date, issued_by
                FROM loans
                WHERE id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()
        return self._row_to_loan(loan_row)

    def return_loan(self, loan_id: int, return_date: Optional[str] = None) -> Loan:
        actual_return_date = return_date or date.today().isoformat()
        with self._connect() as conn:
            loan = conn.execute(
                """
                SELECT id, book_id, book_title, book_author, reader_name, issue_date, return_date, issued_by
                FROM loans
                WHERE id = ?
                """,
                (loan_id,),
            ).fetchone()
            if loan is None:
                raise ConflictError("Запись о выдаче не найдена.")
            if loan["return_date"] is not None:
                raise ConflictError("Эта книга уже была возвращена ранее.")

            if loan["book_id"] is not None:
                book = conn.execute(
                    "SELECT id, total_copies, available_copies FROM books WHERE id = ?",
                    (loan["book_id"],),
                ).fetchone()
                if book is not None:
                    if book["available_copies"] >= book["total_copies"]:
                        raise ConflictError(
                            "Нельзя вернуть больше экземпляров, чем числится в библиотеке."
                        )
                    conn.execute(
                        "UPDATE books SET available_copies = available_copies + 1 WHERE id = ?",
                        (book["id"],),
                    )

            conn.execute(
                "UPDATE loans SET return_date = ? WHERE id = ?",
                (actual_return_date, loan_id),
            )
            updated = conn.execute(
                """
                SELECT id, book_id, book_title, book_author, reader_name, issue_date, return_date, issued_by
                FROM loans
                WHERE id = ?
                """,
                (loan_id,),
            ).fetchone()
        return self._row_to_loan(updated)

    def return_book_by_id(self, book_id: int, return_date: Optional[str] = None) -> Loan:
        """Возвращает самую раннюю активную выдачу указанной книги."""
        with self._connect() as conn:
            book = conn.execute(
                "SELECT id, title, total_copies, available_copies FROM books WHERE id = ?",
                (book_id,),
            ).fetchone()
            if book is None:
                raise ConflictError("Выбранная книга не найдена.")
            if book["available_copies"] >= book["total_copies"]:
                raise ConflictError(
                    f"Все экземпляры книги «{book['title']}» уже находятся в библиотеке. "
                    "Нельзя вернуть больше экземпляров, чем имеется в фонде."
                )

            loan_row = conn.execute(
                """
                SELECT id FROM loans
                WHERE book_id = ? AND return_date IS NULL
                ORDER BY issue_date ASC, id ASC
                LIMIT 1
                """,
                (book_id,),
            ).fetchone()
            if loan_row is None:
                raise ConflictError("Нет активных записей о выдаче для выбранной книги.")

        return self.return_loan(loan_row["id"], return_date=return_date)

    def list_loans(self, active_only: bool = True) -> list[Loan]:
        sql = (
            "SELECT id, book_id, book_title, book_author, reader_name, "
            "issue_date, return_date, issued_by FROM loans"
        )
        if active_only:
            sql += " WHERE return_date IS NULL"
        sql += " ORDER BY CASE WHEN return_date IS NULL THEN 0 ELSE 1 END, id DESC"

        with self._connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [self._row_to_loan(row) for row in rows]

    def get_statistics(self) -> dict[str, int]:
        with self._connect() as conn:
            books_stats = conn.execute(
                """
                SELECT
                    COUNT(*) AS titles_count,
                    COALESCE(SUM(total_copies), 0) AS total_copies,
                    COALESCE(SUM(available_copies), 0) AS available_copies
                FROM books
                """
            ).fetchone()
            active_loans = conn.execute(
                "SELECT COUNT(*) FROM loans WHERE return_date IS NULL"
            ).fetchone()[0]
        return {
            "titles_count": int(books_stats["titles_count"]),
            "total_copies": int(books_stats["total_copies"]),
            "available_copies": int(books_stats["available_copies"]),
            "active_loans": int(active_loans),
        }
