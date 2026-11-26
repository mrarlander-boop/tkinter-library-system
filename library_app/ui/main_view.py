"""Главное окно приложения с боковой навигацией и переключением разделов."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Callable, Optional

from ..models import User
from ..service import ConflictError, LibraryService, PermissionDeniedError
from .book_dialog import BookEditDialog
from .theme import COLORS, FONTS
from .views import (
    AddBookView,
    BookListView,
    IssueBookView,
    ReturnBookView,
    SearchView,
)


class MainView(tk.Frame):
    """Главный экран приложения: боковое меню, статистика и единая область разделов."""

    SECTION_LIST = "list"
    SECTION_ADD = "add"
    SECTION_SEARCH = "search"
    SECTION_ISSUE = "issue"
    SECTION_RETURN = "return"

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        user: User,
        on_logout: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.user = user
        self.on_logout = on_logout

        self._active_section: Optional[str] = None
        self._nav_buttons: dict[str, tk.Button] = {}
        self._sections: dict[str, tk.Frame] = {}
        self._edit_dialog: Optional[BookEditDialog] = None
        self._stat_vars: dict[str, tk.StringVar] = {
            "titles_count": tk.StringVar(value="0"),
            "total_copies": tk.StringVar(value="0"),
            "available_copies": tk.StringVar(value="0"),
            "active_loans": tk.StringVar(value="0"),
        }

        self._build_ui()
        self.refresh_all()
        self.show_section(self.SECTION_LIST)

    def _build_ui(self) -> None:
        # Боковая панель навигации
        sidebar = tk.Frame(self, bg=COLORS["sidebar"], width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=18, pady=20)
        brand.pack(fill="x")

        tk.Label(
            brand,
            text="Библиотечная\nсистема",
            font=FONTS["app_title"],
            bg=COLORS["sidebar"],
            fg=COLORS["sidebar_text"],
            justify="left",
        ).pack(anchor="w")

        user_box = tk.Frame(sidebar, bg="#263449", padx=14, pady=10)
        user_box.pack(fill="x", padx=14, pady=(0, 16))

        tk.Label(
            user_box,
            text=self.user.full_name,
            font=FONTS["body_bold"],
            bg="#263449",
            fg=COLORS["sidebar_text"],
            wraplength=175,
            justify="left",
        ).pack(anchor="w")

        badge_bg = COLORS["badge_admin_bg"] if self.user.is_admin else COLORS["badge_lib_bg"]
        badge_fg = COLORS["badge_admin_fg"] if self.user.is_admin else COLORS["badge_lib_fg"]
        tk.Label(
            user_box,
            text=self.user.role_label,
            font=FONTS["small"],
            bg=badge_bg,
            fg=badge_fg,
            padx=8,
            pady=2,
        ).pack(anchor="w", pady=(6, 0))

        # Кнопки навигации (точные названия по заданию)
        nav_items = [
            (self.SECTION_LIST, "Список книг", True),
            (self.SECTION_ADD, "Добавить книгу", self.user.is_admin),
            (self.SECTION_SEARCH, "Поиск", True),
            (self.SECTION_ISSUE, "Выдать книгу", True),
            (self.SECTION_RETURN, "Вернуть книгу", True),
        ]

        nav_container = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=12)
        nav_container.pack(fill="x")

        for key, title, enabled in nav_items:
            btn = tk.Button(
                nav_container,
                text=title,
                command=lambda k=key: self.show_section(k),
                bg=COLORS["sidebar"],
                fg=COLORS["sidebar_text"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground=COLORS["sidebar_text"],
                disabledforeground="#64748B",
                relief="flat",
                bd=0,
                anchor="w",
                padx=14,
                pady=10,
                font=FONTS["nav"],
                cursor="hand2" if enabled else "arrow",
            )
            if not enabled:
                btn.configure(state="disabled")
            btn.pack(fill="x", pady=3)
            self._nav_buttons[key] = btn

        # Кнопка выхода в нижней части боковой панели
        bottom_bar = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=12, pady=16)
        bottom_bar.pack(side="bottom", fill="x")

        self.logout_btn = tk.Button(
            bottom_bar,
            text="Выйти из аккаунта",
            command=self._handle_logout,
            bg="#334155",
            fg=COLORS["sidebar_text"],
            activebackground="#DC2626",
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            anchor="w",
            padx=14,
            pady=10,
            font=FONTS["nav"],
            cursor="hand2",
        )
        self.logout_btn.pack(fill="x")

        # Правая рабочая область
        workspace = tk.Frame(self, bg=COLORS["bg"])
        workspace.pack(side="right", fill="both", expand=True)

        # Верхняя панель статистики
        stats_bar = tk.Frame(workspace, bg=COLORS["bg"], padx=20, pady=14)
        stats_bar.pack(fill="x")

        stat_defs = [
            ("titles_count", "Наименований книг", COLORS["primary"]),
            ("total_copies", "Всего экземпляров", COLORS["text"]),
            ("available_copies", "Доступно сейчас", COLORS["success"]),
            ("active_loans", "Выдано читателям", "#D97706"),
        ]
        for idx, (stat_key, label, value_color) in enumerate(stat_defs):
            card = tk.Frame(
                stats_bar,
                bg=COLORS["card"],
                highlightbackground=COLORS["border"],
                highlightthickness=1,
                padx=14,
                pady=10,
            )
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 10, 0))
            tk.Label(
                card,
                textvariable=self._stat_vars[stat_key],
                font=FONTS["stat_value"],
                bg=COLORS["card"],
                fg=value_color,
            ).pack(anchor="w")
            tk.Label(
                card,
                text=label,
                font=FONTS["stat_label"],
                bg=COLORS["card"],
                fg=COLORS["muted"],
            ).pack(anchor="w")
            stats_bar.columnconfigure(idx, weight=1)

        # Контейнер разделов (все разделы живут в одном окне без лишних копий)
        self.content_area = tk.Frame(workspace, bg=COLORS["bg"])
        self.content_area.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        self.list_view = BookListView(
            self.content_area,
            service=self.service,
            on_edit_book=self.open_edit_dialog,
            on_delete_book=self.delete_book,
            on_issue_book=self.open_issue_for_book,
            on_refresh_all=self.refresh_all,
        )
        self.add_view = AddBookView(
            self.content_area,
            service=self.service,
            on_data_changed=self.refresh_all,
        )
        self.search_view = SearchView(
            self.content_area,
            service=self.service,
            on_edit_book=self.open_edit_dialog,
            on_delete_book=self.delete_book,
            on_issue_book=self.open_issue_for_book,
        )
        self.issue_view = IssueBookView(
            self.content_area,
            service=self.service,
            on_data_changed=self.refresh_all,
        )
        self.return_view = ReturnBookView(
            self.content_area,
            service=self.service,
            on_data_changed=self.refresh_all,
        )

        self._sections = {
            self.SECTION_LIST: self.list_view,
            self.SECTION_ADD: self.add_view,
            self.SECTION_SEARCH: self.search_view,
            self.SECTION_ISSUE: self.issue_view,
            self.SECTION_RETURN: self.return_view,
        }

    def show_section(self, section_key: str) -> None:
        """Переключает активный раздел внутри главного окна без создания новых окон."""
        if section_key == self.SECTION_ADD and not self.user.is_admin:
            messagebox.showwarning(
                "Доступ ограничен",
                "Добавление книг доступно только администратору.",
                parent=self,
            )
            return

        if section_key not in self._sections:
            return

        if self._active_section is not None:
            self._sections[self._active_section].pack_forget()

        self._active_section = section_key
        view = self._sections[section_key]
        view.pack(fill="both", expand=True)

        if hasattr(view, "refresh"):
            view.refresh()

        for key, btn in self._nav_buttons.items():
            if btn["state"] == "disabled":
                continue
            if key == section_key:
                btn.configure(bg=COLORS["sidebar_active"])
            else:
                btn.configure(bg=COLORS["sidebar"])

    def refresh_all(self) -> None:
        """Обновляет таблицы всех разделов и показатели статистики."""
        stats = self.service.get_statistics()
        for key, var in self._stat_vars.items():
            var.set(str(stats[key]))

        self.list_view.refresh()
        self.add_view.refresh()
        self.search_view.refresh()
        self.issue_view.refresh()
        self.return_view.refresh()

    def open_edit_dialog(self, book_id: Optional[int]) -> None:
        if not self.user.is_admin:
            messagebox.showwarning(
                "Доступ ограничен",
                "Редактирование книг доступно только администратору.",
                parent=self,
            )
            return

        if book_id is None:
            messagebox.showwarning(
                "Строка не выбрана",
                "Выберите книгу в таблице для редактирования.",
                parent=self,
            )
            return

        # Защита от создания дублирующих диалоговых окон
        if self._edit_dialog is not None and self._edit_dialog.winfo_exists():
            self._edit_dialog.lift()
            self._edit_dialog.focus_force()
            return

        book = self.service.get_book(book_id)
        if book is None:
            messagebox.showerror("Ошибка", "Выбранная книга не найдена.", parent=self)
            self.refresh_all()
            return

        self._edit_dialog = BookEditDialog(
            parent=self,
            service=self.service,
            book=book,
            on_saved=lambda _updated: self.refresh_all(),
        )

    def delete_book(self, book_id: Optional[int]) -> None:
        if not self.user.is_admin:
            messagebox.showwarning(
                "Доступ ограничен",
                "Удаление книг доступно только администратору.",
                parent=self,
            )
            return

        if book_id is None:
            messagebox.showwarning(
                "Строка не выбрана",
                "Выберите книгу в таблице для удаления.",
                parent=self,
            )
            return

        book = self.service.get_book(book_id)
        if book is None:
            messagebox.showerror("Ошибка", "Выбранная книга не найдена.", parent=self)
            self.refresh_all()
            return

        confirmed = messagebox.askyesno(
            "Подтверждение удаления",
            f"Вы действительно хотите удалить книгу «{book.title}» ({book.author})?",
            parent=self,
        )
        if not confirmed:
            return

        try:
            self.service.delete_book(book.id)
        except (ConflictError, PermissionDeniedError) as exc:
            messagebox.showerror("Невозможно удалить", str(exc), parent=self)
            return

        self.refresh_all()
        messagebox.showinfo(
            "Книга удалена",
            f"Книга «{book.title}» удалена из каталога.",
            parent=self,
        )

    def open_issue_for_book(self, book_id: Optional[int]) -> None:
        self.show_section(self.SECTION_ISSUE)
        if book_id is not None:
            self.issue_view.preselect_book(book_id)

    def _handle_logout(self) -> None:
        if self._edit_dialog is not None and self._edit_dialog.winfo_exists():
            self._edit_dialog.destroy()
        self.service.logout()
        self.on_logout()
