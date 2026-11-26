"""Разделы главного окна: список книг, добавление, поиск, выдача и возврат."""

from __future__ import annotations

from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from ..models import Book, Loan
from ..service import (
    ConflictError,
    LibraryService,
    PermissionDeniedError,
    ValidationError,
)
from .theme import COLORS, FONTS, create_action_button

BOOK_COLUMNS = (
    ("id", "№", 55, "center", False),
    ("title", "Название книги", 240, "w", True),
    ("author", "Автор", 175, "w", True),
    ("year", "Год", 70, "center", False),
    ("genre", "Жанр", 165, "w", True),
    ("total", "Всего", 70, "center", False),
    ("available", "Доступно", 85, "center", False),
)

LOAN_COLUMNS = (
    ("id", "№", 55, "center", False),
    ("book_title", "Название книги", 230, "w", True),
    ("book_author", "Автор", 160, "w", True),
    ("reader_name", "Читатель", 165, "w", True),
    ("issue_date", "Дата выдачи", 110, "center", False),
    ("status", "Статус", 150, "center", False),
    ("issued_by", "Оформил", 100, "center", False),
)


class BookTreeFrame(tk.Frame):
    """Переиспользуемая таблица каталога книг на базе ttk.Treeview."""

    def __init__(self, parent: tk.Widget, height: int = 14) -> None:
        super().__init__(parent, bg=COLORS["card"])
        self._sort_state: dict[str, bool] = {}

        self.tree = ttk.Treeview(
            self,
            columns=[col[0] for col in BOOK_COLUMNS],
            show="headings",
            selectmode="browse",
            height=height,
        )

        for col_id, heading, width, anchor, stretch in BOOK_COLUMNS:
            self.tree.heading(
                col_id,
                text=heading,
                command=lambda c=col_id: self._sort_by_column(c),
            )
            self.tree.column(
                col_id,
                width=width,
                minwidth=min(width, 55),
                anchor=anchor,
                stretch=stretch,
            )

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])
        self.tree.tag_configure(
            "unavailable",
            background=COLORS["row_empty_bg"],
            foreground=COLORS["row_empty_fg"],
        )

    def populate(self, books: list[Book], preserve_id: Optional[int] = None) -> None:
        selected = preserve_id if preserve_id is not None else self.get_selected_book_id()
        for item in self.tree.get_children():
            self.tree.delete(item)

        for index, book in enumerate(books):
            if book.available_copies == 0:
                tag = "unavailable"
            else:
                tag = "even" if index % 2 == 0 else "odd"

            iid = str(book.id)
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    book.id,
                    book.title,
                    book.author,
                    book.year,
                    book.genre,
                    book.total_copies,
                    book.available_copies,
                ),
                tags=(tag,),
            )

        if selected is not None and self.tree.exists(str(selected)):
            self.tree.selection_set(str(selected))
            self.tree.focus(str(selected))

    def get_selected_book_id(self) -> Optional[int]:
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            return int(selection[0])
        except ValueError:
            return None

    def _sort_by_column(self, col_id: str) -> None:
        reverse = self._sort_state.get(col_id, False)
        items = [(self.tree.set(k, col_id), k) for k in self.tree.get_children("")]

        if col_id in {"id", "year", "total", "available"}:
            items.sort(key=lambda pair: int(pair[0]), reverse=reverse)
        else:
            items.sort(key=lambda pair: pair[0].casefold(), reverse=reverse)

        for idx, (_, iid) in enumerate(items):
            self.tree.move(iid, "", idx)

        self._sort_state[col_id] = not reverse


class LoanTreeFrame(tk.Frame):
    """Таблица выданных книг на базе ttk.Treeview."""

    def __init__(self, parent: tk.Widget, height: int = 12) -> None:
        super().__init__(parent, bg=COLORS["card"])
        self._loans_by_id: dict[int, Loan] = {}

        self.tree = ttk.Treeview(
            self,
            columns=[col[0] for col in LOAN_COLUMNS],
            show="headings",
            selectmode="browse",
            height=height,
        )

        for col_id, heading, width, anchor, stretch in LOAN_COLUMNS:
            self.tree.heading(col_id, text=heading)
            self.tree.column(
                col_id,
                width=width,
                minwidth=min(width, 55),
                anchor=anchor,
                stretch=stretch,
            )

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])
        self.tree.tag_configure(
            "returned",
            background="#F8FAFC",
            foreground=COLORS["row_returned_fg"],
        )

    def populate(self, loans: list[Loan]) -> None:
        self._loans_by_id = {loan.id: loan for loan in loans}
        for item in self.tree.get_children():
            self.tree.delete(item)

        for idx, loan in enumerate(loans):
            if not loan.is_active:
                tag = "returned"
            else:
                tag = "even" if idx % 2 == 0 else "odd"

            self.tree.insert(
                "",
                "end",
                iid=str(loan.id),
                values=(
                    loan.id,
                    loan.book_title,
                    loan.book_author,
                    loan.reader_name,
                    loan.issue_date,
                    loan.status_label,
                    loan.issued_by,
                ),
                tags=(tag,),
            )

    def get_selected_loan(self) -> Optional[Loan]:
        selection = self.tree.selection()
        if not selection:
            return None
        try:
            loan_id = int(selection[0])
        except ValueError:
            return None
        return self._loans_by_id.get(loan_id)


class BookListView(tk.Frame):
    """Раздел «Список книг»: полный каталог с редактированием и удалением."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_edit_book: Callable[[Optional[int]], None],
        on_delete_book: Callable[[Optional[int]], None],
        on_issue_book: Callable[[Optional[int]], None],
        on_refresh_all: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_edit_book = on_edit_book
        self.on_delete_book = on_delete_book
        self.on_issue_book = on_issue_book
        self.on_refresh_all = on_refresh_all

        self._build_ui()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["bg"])
        header.pack(fill="x", pady=(0, 12))

        tk.Label(
            header,
            text="Список книг",
            font=FONTS["section_title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(side="left")

        self.count_label = tk.Label(
            header,
            text="",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        )
        self.count_label.pack(side="right", pady=(4, 0))

        card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        card.pack(fill="both", expand=True)

        toolbar = tk.Frame(card, bg=COLORS["card"])
        toolbar.pack(fill="x", pady=(0, 10))

        is_admin = bool(self.service.current_user and self.service.current_user.is_admin)

        self.edit_btn = create_action_button(
            toolbar,
            text="Редактировать",
            command=lambda: self.on_edit_book(self.table.get_selected_book_id()),
            variant="primary",
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        self.delete_btn = create_action_button(
            toolbar,
            text="Удалить",
            command=lambda: self.on_delete_book(self.table.get_selected_book_id()),
            variant="danger",
        )
        self.delete_btn.pack(side="left", padx=(0, 8))

        if not is_admin:
            self.edit_btn.configure(state="disabled")
            self.delete_btn.configure(state="disabled")

        self.issue_btn = create_action_button(
            toolbar,
            text="Выдать выбранную",
            command=lambda: self.on_issue_book(self.table.get_selected_book_id()),
            variant="success",
        )
        self.issue_btn.pack(side="left", padx=(0, 8))

        create_action_button(
            toolbar,
            text="Обновить",
            command=self.on_refresh_all,
            variant="secondary",
        ).pack(side="right")

        if not is_admin:
            tk.Label(
                card,
                text="Режим библиотекаря: редактирование и удаление записей доступны только администратору.",
                font=FONTS["small"],
                bg="#F8FAFC",
                fg=COLORS["muted"],
                anchor="w",
                padx=8,
                pady=4,
            ).pack(fill="x", pady=(0, 8))

        self.table = BookTreeFrame(card, height=13)
        self.table.pack(fill="both", expand=True)

        if is_admin:
            self.table.tree.bind(
                "<Double-1>",
                lambda _event: self.on_edit_book(self.table.get_selected_book_id()),
            )

        legend = tk.Label(
            card,
            text="Нажмите на заголовок столбца для сортировки. Красным выделены книги без доступных экземпляров.",
            font=FONTS["small"],
            bg=COLORS["card"],
            fg=COLORS["muted"],
            anchor="w",
        )
        legend.pack(fill="x", pady=(8, 0))

    def refresh(self) -> None:
        books = self.service.list_books()
        self.table.populate(books)
        self.count_label.configure(text=f"Записей в каталоге: {len(books)}")


class AddBookView(tk.Frame):
    """Раздел «Добавить книгу»: форма создания новой записи."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_data_changed = on_data_changed

        self.title_var = tk.StringVar()
        self.author_var = tk.StringVar()
        self.year_var = tk.StringVar()
        self.genre_var = tk.StringVar()
        self.copies_var = tk.StringVar(value="1")

        self._build_ui()

    def _build_ui(self) -> None:
        tk.Label(
            self,
            text="Добавить книгу",
            font=FONTS["section_title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            self,
            text="Заполните все обязательные поля и нажмите «Сохранить книгу».",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(0, 14))

        card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=26,
            pady=24,
        )
        card.pack(fill="x", anchor="n")

        form = tk.Frame(card, bg=COLORS["card"])
        form.pack(fill="x")

        self.title_entry = self._add_field(form, "Название книги *", self.title_var, 0)
        self.author_entry = self._add_field(form, "Автор *", self.author_var, 1)
        self.year_entry = self._add_field(form, "Год издания (целое число) *", self.year_var, 2)

        tk.Label(
            form,
            text="Жанр *",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=3, column=0, sticky="w", pady=(10, 4))

        self.genre_combo = ttk.Combobox(
            form,
            textvariable=self.genre_var,
            font=FONTS["body"],
            width=42,
        )
        self.genre_combo.grid(row=3, column=1, sticky="ew", pady=(10, 4), padx=(16, 0))

        self.copies_entry = self._add_field(
            form, "Количество экземпляров (>= 0) *", self.copies_var, 4
        )

        form.columnconfigure(1, weight=1)

        actions = tk.Frame(card, bg=COLORS["card"])
        actions.pack(fill="x", pady=(20, 0))

        self.save_btn = create_action_button(
            actions,
            text="Сохранить книгу",
            command=self.submit,
            variant="primary",
        )
        self.save_btn.pack(side="left", padx=(0, 10))

        create_action_button(
            actions,
            text="Очистить форму",
            command=self.clear_form,
            variant="secondary",
        ).pack(side="left")

        for entry in (self.title_entry, self.author_entry, self.year_entry, self.copies_entry):
            entry.bind("<Return>", lambda _event: self.submit())

    def _add_field(
        self,
        parent: tk.Frame,
        label: str,
        variable: tk.StringVar,
        row: int,
    ) -> tk.Entry:
        tk.Label(
            parent,
            text=label,
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=row, column=0, sticky="w", pady=(10, 4))

        entry = tk.Entry(
            parent,
            textvariable=variable,
            font=FONTS["body"],
            relief="solid",
            bd=1,
        )
        entry.grid(row=row, column=1, sticky="ew", ipady=6, pady=(10, 4), padx=(16, 0))
        return entry

    def refresh(self) -> None:
        self.genre_combo.configure(values=self.service.list_genres())

    def clear_form(self) -> None:
        self.title_var.set("")
        self.author_var.set("")
        self.year_var.set("")
        self.genre_var.set("")
        self.copies_var.set("1")
        self.title_entry.focus_set()

    def submit(self) -> bool:
        try:
            book = self.service.add_book(
                title=self.title_var.get(),
                author=self.author_var.get(),
                year=self.year_var.get(),
                genre=self.genre_var.get(),
                total_copies=self.copies_var.get(),
            )
        except (ValidationError, ConflictError, PermissionDeniedError) as exc:
            messagebox.showerror("Ошибка добавления", str(exc), parent=self)
            return False

        self.clear_form()
        self.on_data_changed()
        messagebox.showinfo(
            "Книга добавлена",
            f"Книга «{book.title}» (экз.: {book.total_copies}) успешно добавлена в каталог.",
            parent=self,
        )
        return True


class SearchView(tk.Frame):
    """Раздел «Поиск»: фильтрация по названию, автору и жанру без учёта регистра."""

    ALL_GENRES_OPTION = "Все жанры"

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_edit_book: Callable[[Optional[int]], None],
        on_delete_book: Callable[[Optional[int]], None],
        on_issue_book: Callable[[Optional[int]], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_edit_book = on_edit_book
        self.on_delete_book = on_delete_book
        self.on_issue_book = on_issue_book

        self.title_var = tk.StringVar()
        self.author_var = tk.StringVar()
        self.genre_var = tk.StringVar(value=self.ALL_GENRES_OPTION)

        self._build_ui()

    def _build_ui(self) -> None:
        tk.Label(
            self,
            text="Поиск и фильтрация",
            font=FONTS["section_title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            self,
            text="Введите часть названия, имени автора или жанра — регистр символов не учитывается.",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(0, 12))

        filter_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        filter_card.pack(fill="x", pady=(0, 12))

        grid = tk.Frame(filter_card, bg=COLORS["card"])
        grid.pack(fill="x")

        tk.Label(
            grid, text="Название", font=FONTS["body_bold"], bg=COLORS["card"], fg=COLORS["text"]
        ).grid(row=0, column=0, sticky="w")
        self.title_entry = tk.Entry(
            grid, textvariable=self.title_var, font=FONTS["body"], relief="solid", bd=1
        )
        self.title_entry.grid(row=1, column=0, sticky="ew", ipady=5, padx=(0, 10), pady=(4, 0))

        tk.Label(
            grid, text="Автор", font=FONTS["body_bold"], bg=COLORS["card"], fg=COLORS["text"]
        ).grid(row=0, column=1, sticky="w")
        self.author_entry = tk.Entry(
            grid, textvariable=self.author_var, font=FONTS["body"], relief="solid", bd=1
        )
        self.author_entry.grid(row=1, column=1, sticky="ew", ipady=5, padx=(0, 10), pady=(4, 0))

        tk.Label(
            grid, text="Жанр", font=FONTS["body_bold"], bg=COLORS["card"], fg=COLORS["text"]
        ).grid(row=0, column=2, sticky="w")
        self.genre_combo = ttk.Combobox(
            grid, textvariable=self.genre_var, font=FONTS["body"]
        )
        self.genre_combo.grid(row=1, column=2, sticky="ew", padx=(0, 10), pady=(4, 0))

        btn_box = tk.Frame(grid, bg=COLORS["card"])
        btn_box.grid(row=1, column=3, sticky="e", pady=(4, 0))

        self.search_btn = create_action_button(
            btn_box,
            text="Найти",
            command=lambda: self.perform_search(notify_empty=True),
            variant="primary",
        )
        self.search_btn.pack(side="left", padx=(0, 6))

        create_action_button(
            btn_box,
            text="Сбросить",
            command=self.reset_filters,
            variant="secondary",
        ).pack(side="left")

        for col in range(3):
            grid.columnconfigure(col, weight=1)

        for widget in (self.title_entry, self.author_entry, self.genre_combo):
            widget.bind("<Return>", lambda _event: self.perform_search(notify_empty=True))

        results_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        results_card.pack(fill="both", expand=True)

        top_bar = tk.Frame(results_card, bg=COLORS["card"])
        top_bar.pack(fill="x", pady=(0, 10))

        self.status_label = tk.Label(
            top_bar,
            text="",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        )
        self.status_label.pack(side="left")

        is_admin = bool(self.service.current_user and self.service.current_user.is_admin)

        create_action_button(
            top_bar,
            text="Выдать выбранную",
            command=lambda: self.on_issue_book(self.table.get_selected_book_id()),
            variant="success",
        ).pack(side="right", padx=(8, 0))

        self.delete_btn = create_action_button(
            top_bar,
            text="Удалить",
            command=lambda: self.on_delete_book(self.table.get_selected_book_id()),
            variant="danger",
        )
        self.delete_btn.pack(side="right", padx=(8, 0))

        self.edit_btn = create_action_button(
            top_bar,
            text="Редактировать",
            command=lambda: self.on_edit_book(self.table.get_selected_book_id()),
            variant="primary",
        )
        self.edit_btn.pack(side="right")

        if not is_admin:
            self.edit_btn.configure(state="disabled")
            self.delete_btn.configure(state="disabled")

        self.table = BookTreeFrame(results_card, height=13)
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        genres = [self.ALL_GENRES_OPTION, *self.service.list_genres()]
        self.genre_combo.configure(values=genres)
        self.perform_search(notify_empty=False)

    def reset_filters(self) -> None:
        self.title_var.set("")
        self.author_var.set("")
        self.genre_var.set(self.ALL_GENRES_OPTION)
        self.perform_search(notify_empty=False)

    def perform_search(self, notify_empty: bool = False) -> list[Book]:
        genre_value = self.genre_var.get().strip()
        if genre_value == self.ALL_GENRES_OPTION:
            genre_value = ""

        books = self.service.search_books(
            title=self.title_var.get(),
            author=self.author_var.get(),
            genre=genre_value,
        )
        self.table.populate(books)

        if not books:
            self.status_label.configure(
                text="Совпадений не найдено. Попробуйте изменить условия поиска.",
                fg=COLORS["danger"],
            )
            if notify_empty:
                messagebox.showinfo(
                    "Результаты поиска",
                    "По вашему запросу совпадений не найдено.",
                    parent=self,
                )
        else:
            self.status_label.configure(
                text=f"Найдено книг: {len(books)}",
                fg=COLORS["text"],
            )
        return books


class IssueBookView(tk.Frame):
    """Раздел «Выдать книгу»: выбор книги, ввод читателя и даты, выдача."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_data_changed = on_data_changed

        self._books_by_id: dict[int, Book] = {}
        self.selected_book_var = tk.StringVar(value="Выберите книгу в таблице выше")
        self.reader_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.filter_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        tk.Label(
            self,
            text="Выдать книгу",
            font=FONTS["section_title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(anchor="w", pady=(0, 4))

        tk.Label(
            self,
            text="Выберите книгу из каталога, укажите имя читателя и дату выдачи.",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(0, 10))

        # Карточка выбора книги
        catalog_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        catalog_card.pack(fill="both", expand=True, pady=(0, 12))

        search_row = tk.Frame(catalog_card, bg=COLORS["card"])
        search_row.pack(fill="x", pady=(0, 8))

        tk.Label(
            search_row,
            text="Быстрый фильтр:",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(side="left", padx=(0, 8))

        filter_entry = tk.Entry(
            search_row,
            textvariable=self.filter_var,
            font=FONTS["body"],
            relief="solid",
            bd=1,
            width=36,
        )
        filter_entry.pack(side="left", ipady=4, padx=(0, 8))
        filter_entry.bind("<KeyRelease>", lambda _event: self._apply_quick_filter())

        create_action_button(
            search_row,
            text="Сбросить",
            command=self._reset_quick_filter,
            variant="secondary",
        ).pack(side="left")

        self.table = BookTreeFrame(catalog_card, height=10)
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", lambda _event: self._on_book_selected())

        # Форма оформления выдачи
        form_card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=16,
        )
        form_card.pack(fill="x")

        tk.Label(
            form_card,
            text="Оформление выдачи",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))

        tk.Label(
            form_card,
            text="Выбранная книга:",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=1, column=0, sticky="w", pady=4)

        tk.Label(
            form_card,
            textvariable=self.selected_book_var,
            font=FONTS["body"],
            bg="#F8FAFC",
            fg=COLORS["text"],
            anchor="w",
            padx=8,
            pady=5,
            relief="solid",
            bd=1,
        ).grid(row=1, column=1, columnspan=3, sticky="ew", padx=(10, 0), pady=4)

        tk.Label(
            form_card,
            text="Имя читателя *:",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=2, column=0, sticky="w", pady=(10, 4))

        self.reader_entry = tk.Entry(
            form_card,
            textvariable=self.reader_var,
            font=FONTS["body"],
            relief="solid",
            bd=1,
        )
        self.reader_entry.grid(row=2, column=1, sticky="ew", ipady=5, padx=(10, 16), pady=(10, 4))

        tk.Label(
            form_card,
            text="Дата выдачи *:",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).grid(row=2, column=2, sticky="w", pady=(10, 4))

        self.date_entry = tk.Entry(
            form_card,
            textvariable=self.date_var,
            font=FONTS["body"],
            width=16,
            relief="solid",
            bd=1,
        )
        self.date_entry.grid(row=2, column=3, sticky="ew", ipady=5, padx=(10, 0), pady=(10, 4))

        self.issue_btn = create_action_button(
            form_card,
            text="Выдать книгу",
            command=self.submit_issue,
            variant="success",
        )
        self.issue_btn.grid(row=3, column=0, columnspan=4, sticky="e", pady=(14, 0))

        form_card.columnconfigure(1, weight=2)
        form_card.columnconfigure(3, weight=1)

        self.reader_entry.bind("<Return>", lambda _event: self.submit_issue())

    def refresh(self, select_book_id: Optional[int] = None) -> None:
        self.date_var.set(date.today().isoformat())
        self._apply_quick_filter(preserve_id=select_book_id)
        self._on_book_selected()

    def preselect_book(self, book_id: int) -> None:
        self.filter_var.set("")
        self.refresh(select_book_id=book_id)
        self.reader_entry.focus_set()

    def _reset_quick_filter(self) -> None:
        self.filter_var.set("")
        self._apply_quick_filter()

    def _apply_quick_filter(self, preserve_id: Optional[int] = None) -> None:
        query = self.filter_var.get().strip()
        books = self.service.search_books(query=query) if query else self.service.list_books()
        self._books_by_id = {b.id: b for b in books}
        self.table.populate(books, preserve_id=preserve_id)

    def _on_book_selected(self) -> None:
        book_id = self.table.get_selected_book_id()
        if book_id is None or book_id not in self._books_by_id:
            self.selected_book_var.set("Выберите книгу в таблице выше")
            return
        book = self._books_by_id[book_id]
        self.selected_book_var.set(
            f"№{book.id} «{book.title}» — {book.author} "
            f"(доступно: {book.available_copies} из {book.total_copies})"
        )

    def submit_issue(self) -> bool:
        book_id = self.table.get_selected_book_id()
        if book_id is None:
            messagebox.showwarning(
                "Книга не выбрана",
                "Сначала выберите книгу в таблице для выдачи.",
                parent=self,
            )
            return False

        try:
            loan = self.service.issue_book(
                book_id=book_id,
                reader_name=self.reader_var.get(),
                issue_date=self.date_var.get(),
            )
        except (ValidationError, ConflictError) as exc:
            messagebox.showerror("Ошибка выдачи", str(exc), parent=self)
            return False

        self.reader_var.set("")
        self.on_data_changed()
        messagebox.showinfo(
            "Книга выдана",
            f"Книга «{loan.book_title}» выдана читателю {loan.reader_name} ({loan.issue_date}).",
            parent=self,
        )
        return True


class ReturnBookView(tk.Frame):
    """Раздел «Вернуть книгу»: отдельный список выданных книг и оформление возврата."""

    def __init__(
        self,
        parent: tk.Widget,
        service: LibraryService,
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.on_data_changed = on_data_changed

        self.show_history_var = tk.BooleanVar(value=False)
        self.filter_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["bg"])
        header.pack(fill="x", pady=(0, 4))

        tk.Label(
            header,
            text="Выданные книги и возврат",
            font=FONTS["section_title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(side="left")

        self.count_label = tk.Label(
            header,
            text="",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        )
        self.count_label.pack(side="right", pady=(4, 0))

        tk.Label(
            self,
            text="Выберите запись в списке выданных книг и нажмите «Вернуть книгу».",
            font=FONTS["subtitle"],
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor="w", pady=(0, 12))

        card = tk.Frame(
            self,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        card.pack(fill="both", expand=True)

        toolbar = tk.Frame(card, bg=COLORS["card"])
        toolbar.pack(fill="x", pady=(0, 10))

        self.return_btn = create_action_button(
            toolbar,
            text="Вернуть выбранную книгу",
            command=self.submit_return,
            variant="primary",
        )
        self.return_btn.pack(side="left", padx=(0, 12))

        tk.Checkbutton(
            toolbar,
            text="Показать историю возвратов",
            variable=self.show_history_var,
            command=self.refresh,
            bg=COLORS["card"],
            activebackground=COLORS["card"],
            fg=COLORS["text"],
            font=FONTS["body"],
            cursor="hand2",
        ).pack(side="left")

        search_box = tk.Frame(toolbar, bg=COLORS["card"])
        search_box.pack(side="right")

        tk.Label(
            search_box,
            text="Фильтр:",
            font=FONTS["body_bold"],
            bg=COLORS["card"],
            fg=COLORS["text"],
        ).pack(side="left", padx=(0, 6))

        entry = tk.Entry(
            search_box,
            textvariable=self.filter_var,
            font=FONTS["body"],
            width=24,
            relief="solid",
            bd=1,
        )
        entry.pack(side="left", ipady=4)
        entry.bind("<KeyRelease>", lambda _event: self.refresh())

        self.table = LoanTreeFrame(card, height=13)
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<Double-1>", lambda _event: self.submit_return())

    def refresh(self) -> None:
        active_only = not self.show_history_var.get()
        loans = self.service.list_loans(active_only=active_only)

        query = self.filter_var.get().strip().casefold()
        if query:
            loans = [
                loan
                for loan in loans
                if query in loan.book_title.casefold()
                or query in loan.book_author.casefold()
                or query in loan.reader_name.casefold()
            ]

        self.table.populate(loans)
        active_count = sum(1 for loan in loans if loan.is_active)
        if active_only:
            self.count_label.configure(text=f"Книг на руках: {active_count}")
        else:
            self.count_label.configure(
                text=f"Всего записей: {len(loans)} (активных: {active_count})"
            )

    def submit_return(self) -> bool:
        loan = self.table.get_selected_loan()
        if loan is None:
            messagebox.showwarning(
                "Запись не выбрана",
                "Сначала выберите выданную книгу в таблице.",
                parent=self,
            )
            return False

        if not loan.is_active:
            messagebox.showinfo(
                "Уже возвращена",
                f"Книга «{loan.book_title}» уже была возвращена {loan.return_date}.",
                parent=self,
            )
            return False

        try:
            updated = self.service.return_loan(loan.id)
        except (ValidationError, ConflictError) as exc:
            messagebox.showerror("Ошибка возврата", str(exc), parent=self)
            return False

        self.on_data_changed()
        messagebox.showinfo(
            "Книга возвращена",
            f"Книга «{updated.book_title}» принята от читателя {updated.reader_name}.",
            parent=self,
        )
        return True
