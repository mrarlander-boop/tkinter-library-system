"""Корневой контроллер приложения Tkinter (единое окно без дублей)."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from typing import Optional

from ..database import LibraryDatabase
from ..models import User
from ..service import LibraryService
from .login_view import LoginView
from .main_view import MainView
from .theme import COLORS, configure_styles


class LibraryApp:
    """Управляет жизненным циклом единственного окна приложения."""

    def __init__(
        self,
        db_path: str | Path = "library.db",
        root: Optional[tk.Tk] = None,
    ) -> None:
        self.db = LibraryDatabase(db_path)
        self.service = LibraryService(self.db)

        self.root = root if root is not None else tk.Tk()
        self.root.configure(bg=COLORS["bg"])
        configure_styles(self.root)

        self.current_view: Optional[tk.Frame] = None
        self.show_login()

    def _clear_view(self) -> None:
        if self.current_view is not None and self.current_view.winfo_exists():
            self.current_view.destroy()
        self.current_view = None

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def show_login(self) -> None:
        """Отображает окно авторизации."""
        self._clear_view()
        self.root.title("Библиотечная система — Авторизация")
        self.root.minsize(500, 480)
        self.root.resizable(False, False)

        self.current_view = LoginView(
            parent=self.root,
            service=self.service,
            on_login_success=self.show_main,
            on_exit=self.root.destroy,
        )
        self.current_view.pack(fill="both", expand=True)
        self._center_window(520, 500)

    def show_main(self, user: User) -> None:
        """Открывает главное окно после успешной авторизации."""
        self._clear_view()
        self.root.title(f"Библиотечная система — {user.full_name} ({user.role_label})")
        self.root.resizable(True, True)
        self.root.minsize(1020, 640)

        self.current_view = MainView(
            parent=self.root,
            service=self.service,
            user=user,
            on_logout=self.show_login,
        )
        self.current_view.pack(fill="both", expand=True)
        self._center_window(1180, 720)

    def run(self) -> None:
        """Запускает главный цикл событий Tkinter."""
        self.root.mainloop()
