"""Единая цветовая палитра, шрифты и настройка стилей ttk."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#F4F6FA",
    "card": "#FFFFFF",
    "sidebar": "#1E293B",
    "sidebar_hover": "#334155",
    "sidebar_active": "#2563EB",
    "sidebar_text": "#F8FAFC",
    "sidebar_muted": "#94A3B8",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "success": "#16A34A",
    "success_hover": "#15803D",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "secondary": "#E2E8F0",
    "secondary_hover": "#CBD5E1",
    "text": "#0F172A",
    "muted": "#64748B",
    "border": "#CBD5E1",
    "row_even": "#FFFFFF",
    "row_odd": "#F8FAFC",
    "row_empty_bg": "#FEF2F2",
    "row_empty_fg": "#991B1B",
    "row_returned_fg": "#64748B",
    "badge_admin_bg": "#DBEAFE",
    "badge_admin_fg": "#1E40AF",
    "badge_lib_bg": "#DCFCE7",
    "badge_lib_fg": "#166534",
}

FONTS = {
    "app_title": ("Segoe UI", 16, "bold"),
    "section_title": ("Segoe UI", 14, "bold"),
    "subtitle": ("Segoe UI", 10),
    "body": ("Segoe UI", 10),
    "body_bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "stat_value": ("Segoe UI", 16, "bold"),
    "stat_label": ("Segoe UI", 9),
    "nav": ("Segoe UI", 10, "bold"),
}


def configure_styles(root: tk.Tk) -> None:
    """Применяет единую тему оформления для виджетов ttk."""
    style = ttk.Style(root)
    available = style.theme_names()
    if "clam" in available:
        style.theme_use("clam")

    style.configure(
        "Treeview",
        background=COLORS["card"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["card"],
        rowheight=28,
        font=FONTS["body"],
        borderwidth=1,
        relief="solid",
    )
    style.configure(
        "Treeview.Heading",
        background="#E2E8F0",
        foreground=COLORS["text"],
        font=FONTS["body_bold"],
        padding=(8, 6),
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", "#DBEAFE")],
        foreground=[("selected", "#0F172A")],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", "#CBD5E1")],
    )
    style.configure(
        "TCombobox",
        fieldbackground=COLORS["card"],
        background=COLORS["card"],
        foreground=COLORS["text"],
        padding=4,
    )


def create_action_button(
    parent: tk.Widget,
    text: str,
    command,
    variant: str = "primary",
    width: int | None = None,
) -> tk.Button:
    """Создаёт стилизованную кнопку tk.Button с единым оформлением."""
    palettes = {
        "primary": (COLORS["primary"], "#FFFFFF", COLORS["primary_hover"]),
        "success": (COLORS["success"], "#FFFFFF", COLORS["success_hover"]),
        "danger": (COLORS["danger"], "#FFFFFF", COLORS["danger_hover"]),
        "secondary": (COLORS["secondary"], COLORS["text"], COLORS["secondary_hover"]),
    }
    bg, fg, active_bg = palettes.get(variant, palettes["primary"])
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=fg,
        disabledforeground="#94A3B8",
        relief="flat",
        bd=0,
        cursor="hand2",
        font=FONTS["body_bold"],
        padx=14,
        pady=7,
    )
    if width is not None:
        btn.configure(width=width)
    return btn
