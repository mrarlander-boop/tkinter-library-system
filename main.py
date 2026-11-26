"""Точка входа в настольное приложение «Библиотечная система»."""

from __future__ import annotations

from pathlib import Path

from library_app.ui import LibraryApp


def main() -> None:
    db_path = Path(__file__).resolve().parent / "library.db"
    app = LibraryApp(db_path=db_path)
    app.run()


if __name__ == "__main__":
    main()
