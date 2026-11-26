"""Автоматические тесты графического интерфейса Tkinter."""

from __future__ import annotations

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from library_app.ui.app import LibraryApp
from library_app.ui.login_view import LoginView
from library_app.ui.main_view import MainView


class GuiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "gui_test.db"
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = LibraryApp(db_path=self.db_path, root=self.root)
        self.root.update_idletasks()

    def tearDown(self) -> None:
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        self._tmp.cleanup()

    def test_login_screen_masks_password_and_handles_invalid_credentials(self) -> None:
        self.assertIsInstance(self.app.current_view, LoginView)
        login_view = self.app.current_view
        assert isinstance(login_view, LoginView)
        self.assertEqual(login_view.password_entry.cget("show"), "*")

        login_view.username_var.set("admin")
        login_view.password_var.set("wrong")
        with patch("library_app.ui.login_view.messagebox.showerror") as mock_err:
            ok = login_view.attempt_login()
            self.assertFalse(ok)
            mock_err.assert_called_once()
        self.assertIsInstance(self.app.current_view, LoginView)

    def test_admin_workflow_add_search_edit_issue_return_delete_without_extra_windows(self) -> None:
        login_view = self.app.current_view
        assert isinstance(login_view, LoginView)
        login_view.username_var.set("admin")
        login_view.password_var.set("admin123")
        self.assertTrue(login_view.attempt_login())
        self.root.update_idletasks()

        self.assertIsInstance(self.app.current_view, MainView)
        main_view = self.app.current_view
        assert isinstance(main_view, MainView)

        # Проверяем, что все 6 обязательных кнопок присутствуют
        nav_texts = {btn.cget("text") for btn in main_view._nav_buttons.values()}
        nav_texts.add(main_view.logout_btn.cget("text"))
        expected = {
            "Добавить книгу",
            "Список книг",
            "Поиск",
            "Выдать книгу",
            "Вернуть книгу",
            "Выйти из аккаунта",
        }
        self.assertEqual(nav_texts, expected)

        # В каталоге отображается >= 10 демонстрационных книг
        initial_count = len(main_view.list_view.table.tree.get_children())
        self.assertGreaterEqual(initial_count, 10)

        # Переход между разделами не создаёт лишних Toplevel-окон
        for section in (
            MainView.SECTION_ADD,
            MainView.SECTION_SEARCH,
            MainView.SECTION_ISSUE,
            MainView.SECTION_RETURN,
            MainView.SECTION_LIST,
        ):
            main_view.show_section(section)
            self.root.update_idletasks()
            toplevels = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]
            self.assertEqual(len(toplevels), 0)

        # Попытка редактирования без выбранной строки блокируется предупреждением
        with patch("library_app.ui.main_view.messagebox.showwarning") as mock_warn:
            main_view.open_edit_dialog(None)
            mock_warn.assert_called_once()

        # Добавление новой книги через форму
        main_view.show_section(MainView.SECTION_ADD)
        add_view = main_view.add_view
        add_view.title_var.set("Пикник на обочине")
        add_view.author_var.set("Аркадий и Борис Стругацкие")
        add_view.year_var.set("1972")
        add_view.genre_var.set("Научная фантастика")
        add_view.copies_var.set("2")

        with patch("library_app.ui.views.messagebox.showinfo") as mock_info:
            self.assertTrue(add_view.submit())
            mock_info.assert_called_once()

        self.assertEqual(len(main_view.list_view.table.tree.get_children()), initial_count + 1)

        # Поиск по части слова в другом регистре + сообщение при отсутствии совпадений
        main_view.show_section(MainView.SECTION_SEARCH)
        search_view = main_view.search_view
        search_view.title_var.set("ПИКН")
        found = search_view.perform_search(notify_empty=True)
        self.assertEqual(len(found), 1)
        new_book_id = found[0].id

        search_view.title_var.set("нет_такой_книги_123")
        with patch("library_app.ui.views.messagebox.showinfo") as mock_empty:
            empty = search_view.perform_search(notify_empty=True)
            self.assertEqual(empty, [])
            mock_empty.assert_called_once()

        # Редактирование выбранной книги (диалог открывается в одном экземпляре)
        main_view.open_edit_dialog(new_book_id)
        self.root.update_idletasks()
        self.assertIsNotNone(main_view._edit_dialog)
        dlg = main_view._edit_dialog
        assert dlg is not None
        # Повторный вызов не создаёт дубликат окна
        main_view.open_edit_dialog(new_book_id)
        self.assertIs(main_view._edit_dialog, dlg)

        dlg.copies_var.set("1")
        with patch("library_app.ui.book_dialog.messagebox.showinfo") as mock_saved:
            self.assertTrue(dlg.save_changes())
            mock_saved.assert_called_once()

        # Выдача книги
        main_view.open_issue_for_book(new_book_id)
        issue_view = main_view.issue_view
        issue_view.reader_var.set("Сергей Кузнецов")
        with patch("library_app.ui.views.messagebox.showinfo") as mock_issued:
            self.assertTrue(issue_view.submit_issue())
            mock_issued.assert_called_once()

        book_after_issue = self.app.service.get_book(new_book_id)
        assert book_after_issue is not None
        self.assertEqual(book_after_issue.available_copies, 0)

        # Возврат книги через отдельный список выданных книг
        main_view.show_section(MainView.SECTION_RETURN)
        return_view = main_view.return_view
        matching_loans = [
            iid
            for iid in return_view.table.tree.get_children()
            if return_view.table.tree.set(iid, "reader_name") == "Сергей Кузнецов"
        ]
        self.assertEqual(len(matching_loans), 1)
        return_view.table.tree.selection_set(matching_loans[0])
        with patch("library_app.ui.views.messagebox.showinfo") as mock_ret:
            self.assertTrue(return_view.submit_return())
            mock_ret.assert_called_once()

        book_after_return = self.app.service.get_book(new_book_id)
        assert book_after_return is not None
        self.assertEqual(book_after_return.available_copies, 1)

        # Удаление книги с подтверждением askyesno
        with (
            patch("library_app.ui.main_view.messagebox.askyesno", return_value=True) as mock_ask,
            patch("library_app.ui.main_view.messagebox.showinfo") as mock_del_info,
        ):
            main_view.delete_book(new_book_id)
            mock_ask.assert_called_once()
            mock_del_info.assert_called_once()

        self.assertIsNone(self.app.service.get_book(new_book_id))

        # Выход из аккаунта возвращает экран входа без лишних окон
        main_view.logout_btn.invoke()
        self.root.update_idletasks()
        self.assertIsInstance(self.app.current_view, LoginView)

    def test_librarian_ui_disables_admin_only_controls(self) -> None:
        login_view = self.app.current_view
        assert isinstance(login_view, LoginView)
        login_view.username_var.set("librarian")
        login_view.password_var.set("lib123")
        self.assertTrue(login_view.attempt_login())
        self.root.update_idletasks()

        main_view = self.app.current_view
        assert isinstance(main_view, MainView)
        self.assertEqual(str(main_view._nav_buttons[MainView.SECTION_ADD].cget("state")), "disabled")
        self.assertEqual(str(main_view.list_view.edit_btn.cget("state")), "disabled")
        self.assertEqual(str(main_view.list_view.delete_btn.cget("state")), "disabled")
        self.assertEqual(str(main_view.search_view.edit_btn.cget("state")), "disabled")
        self.assertEqual(str(main_view.search_view.delete_btn.cget("state")), "disabled")


if __name__ == "__main__":
    unittest.main()
