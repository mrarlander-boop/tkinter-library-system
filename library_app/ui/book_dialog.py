"""Модальный диалог редактирования книги."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..models import Book
from ..service import ConflictError, LibraryService, PermissionDeniedError, ValidationError
from .theme import COLORS, FONTS, create_action_button


class BookEditDialog(tk.Toplevel):
    """Модальное окно редактирования выбранной книги (без дубликатов)."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        book: Book,
        on_saved: Callable[[Book], None],
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.book = book
        self.on_saved = on_saved

        self.title(f"Редактирование книги №{book.id}")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.title_var = tk.StringVar(value=book.title)
        self.author_var = tk.StringVar(value=book.author)
        self.year_var = tk.StringVar(value=str(book.year))
        self.genre_var = tk.StringVar(value=book.genre)
        self.copies_var = tk.StringVar(value=str(book.total_copies))

        self._build_ui()
        self._center_over_parent(parent.winfo_toplevel())

    def _center_over_parent(self, parent_win: tk.Misc) -> None:
        self.update_idletasks()
        width = max(480, self.winfo_reqwidth() + 24)
        height = max(430, self.winfo_reqheight() + 20)
        parent_win.update_idletasks()
        x = parent_win.winfo_rootx() + (parent_win.winfo_width() - width) // 2
        y = parent_win.winfo_rooty() + (parent_win.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")

    def _build_ui(self) -> None:
        container = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=24,
            pady=20,
        )
        container.pack(fill="both", expand=True, padx=14, pady=14)

        tk.Label(
            container,
            text=f"Редактирование записи №{self.book.id}",
            font=FONTS["section_title"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(anchor="w")

        tk.Label(
            container,
            text=(
                f"Сейчас на руках: {self.book.issued_copies} экз. • "
                f"Доступно: {self.book.available_copies} экз."
            ),
            font=FONTS["small"],
            bg=COLORS["card"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(2, 14))

        form = tk.Frame(container, bg=COLORS["card"])
        form.pack(fill="x")

        self._add_entry(form, "Название книги *", self.title_var, 0)
        self._add_entry(form, "Автор *", self.author_var, 1)
        self._add_entry(form, "Год издания *", self.year_var, 2)

        tk.Label(
            form,
            text="Жанр *",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=3, column=0, sticky="w", pady=(8, 4))

        self.genre_combo = ttk.Combobox(
            form,
            textvariable=self.genre_var,
            values=self.service.list_genres(),
            font=FONTS["body"],
        )
        self.genre_combo.grid(row=3, column=1, sticky="ew", pady=(8, 4), padx=(12, 0))

        self._add_entry(form, "Количество экземпляров *", self.copies_var, 4)

        form.columnconfigure(1, weight=1)

        actions = tk.Frame(container, bg=COLORS["card"])
        actions.pack(fill="x", pady=(20, 0))

        create_action_button(
            actions,
            text="Сохранить",
            command=self.save_changes,
            variant="primary",
        ).pack(side="right", padx=(8, 0))

        create_action_button(
            actions,
            text="Отмена",
            command=self.destroy,
            variant="secondary",
        ).pack(side="right")

        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", lambda _event: self.save_changes())

    def _add_entry(
        self,
        parent: tk.Frame,
        label_text: str,
        variable: tk.StringVar,
        row: int,
    ) -> tk.Entry:
        tk.Label(
            parent,
            text=label_text,
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=row, column=0, sticky="w", pady=(8, 4))

        entry = tk.Entry(
            parent,
            textvariable=variable,
            font=FONTS["body"],
            relief="solid",
            bd=1,
        )
        entry.grid(row=row, column=1, sticky="ew", ipady=5, pady=(8, 4), padx=(12, 0))
        return entry

    def save_changes(self) -> bool:
        try:
            updated = self.service.update_book(
                book_id=self.book.id,
                title=self.title_var.get(),
                author=self.author_var.get(),
                year=self.year_var.get(),
                genre=self.genre_var.get(),
                total_copies=self.copies_var.get(),
            )
        except (ValidationError, ConflictError, PermissionDeniedError) as exc:
            messagebox.showerror("Ошибка сохранения", str(exc), parent=self)
            return False

        parent_window = self.master
        self.on_saved(updated)
        self.destroy()
        messagebox.showinfo(
            "Книга обновлена",
            f"Изменения для книги «{updated.title}» сохранены.",
            parent=parent_window,
        )
        return True
