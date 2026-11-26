"""Окно (экран) авторизации пользователя."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Callable

from ..models import User
from ..service import AuthError, LibraryService
from .theme import COLORS, FONTS, create_action_button


class LoginView(tk.Frame):
    """Начальный экран входа в библиотечную систему."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_login_success: Callable[[User], None],
        on_exit: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_login_success = on_login_success
        self.on_exit = on_exit

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        wrapper = tk.Frame(self, bg=COLORS["bg"])
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            wrapper,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=34,
            pady=28,
        )
        card.pack()

        tk.Label(
            card,
            text="Библиотечная система",
            font=FONTS["app_title"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Выполните вход для работы с каталогом и выдачами",
            font=FONTS["subtitle"],
            bg=COLORS["card"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(4, 18))

        tk.Label(
            card,
            text="Логин",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(anchor="w")

        self.username_entry = tk.Entry(
            card,
            textvariable=self.username_var,
            font=FONTS["body"],
            width=34,
            relief="solid",
            bd=1,
            highlightthickness=0,
        )
        self.username_entry.pack(fill="x", ipady=6, pady=(4, 12))

        tk.Label(
            card,
            text="Пароль",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(anchor="w")

        self.password_entry = tk.Entry(
            card,
            textvariable=self.password_var,
            font=FONTS["body"],
            width=34,
            show="*",
            relief="solid",
            bd=1,
            highlightthickness=0,
        )
        self.password_entry.pack(fill="x", ipady=6, pady=(4, 18))

        buttons = tk.Frame(card, bg=COLORS["card"])
        buttons.pack(fill="x")

        self.login_btn = create_action_button(
            buttons,
            text="Войти",
            command=self.attempt_login,
            variant="primary",
        )
        self.login_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.exit_btn = create_action_button(
            buttons,
            text="Выход",
            command=self.on_exit,
            variant="secondary",
        )
        self.exit_btn.pack(side="right", fill="x", expand=True)

        # Подсказка с демонстрационными аккаунтами
        hint_box = tk.Frame(
            card,
            bg="#F8FAFC",
            highlightbackground="#E2E8F0",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        hint_box.pack(fill="x", pady=(18, 0))

        tk.Label(
            hint_box,
            text="Демонстрационные учётные записи:",
            font=FONTS["body_bold"],
            bg="#F8FAFC",
            fg=COLORS["text"],
        ).pack(anchor="w")

        tk.Label(
            hint_box,
            text="• Администратор: admin / admin123",
            font=FONTS["small"],
            bg="#F8FAFC",
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(2, 0))

        tk.Label(
            hint_box,
            text="• Библиотекарь: librarian / lib123",
            font=FONTS["small"],
            bg="#F8FAFC",
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(1, 0))

        self.username_entry.bind("<Return>", lambda _event: self.password_entry.focus_set())
        self.password_entry.bind("<Return>", lambda _event: self.attempt_login())
        self.username_entry.focus_set()

    def attempt_login(self) -> bool:
        """Проверяет введённые данные и выполняет вход."""
        username = self.username_var.get()
        password = self.password_var.get()
        try:
            user = self.service.login(username, password)
        except AuthError as exc:
            messagebox.showerror("Ошибка авторизации", str(exc), parent=self)
            self.password_var.set("")
            self.password_entry.focus_set()
            return False

        self.on_login_success(user)
        return True
