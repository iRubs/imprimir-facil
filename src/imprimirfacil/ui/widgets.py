from __future__ import annotations

import gettext

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

_ = gettext.gettext


def label(text: str, *, selectable: bool = False) -> Gtk.Label:
    widget = Gtk.Label(label=_(text), xalign=0)
    widget.set_line_wrap(True)
    widget.set_selectable(selectable)
    return widget


def button(text: str, callback, css: str | None = None) -> Gtk.Button:
    widget = Gtk.Button.new_with_mnemonic(_(text))
    widget.connect("clicked", callback)
    if css:
        widget.get_style_context().add_class(css)
    return widget


def combo(values: list[tuple[str, str]], active: str) -> Gtk.ComboBoxText:
    widget = Gtk.ComboBoxText()
    for key, text in values:
        widget.append(key, _(text))
    widget.set_active_id(active)
    return widget


def spin(value: float, low: float, high: float, step: float = 1) -> Gtk.SpinButton:
    widget = Gtk.SpinButton.new_with_range(low, high, step)
    widget.set_value(value)
    if step < 1:
        widget.set_digits(2)
    return widget


def entry(text: str = "", placeholder: str = "") -> Gtk.Entry:
    widget = Gtk.Entry()
    widget.set_text(text)
    widget.set_placeholder_text(_(placeholder))
    return widget


def check(text: str, active: bool = False) -> Gtk.CheckButton:
    widget = Gtk.CheckButton.new_with_mnemonic(_(text))
    widget.set_active(active)
    return widget


def scroll(child) -> Gtk.ScrolledWindow:
    widget = Gtk.ScrolledWindow()
    widget.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    widget.add(child)
    return widget


class Form(Gtk.Grid):
    def __init__(self):
        super().__init__(column_spacing=18, row_spacing=8, margin=8)
        self.row = 0

    def add_field(self, text: str, widget):
        title = label(text)
        title.set_use_underline(True)
        title.set_mnemonic_widget(widget)
        self.attach(title, 0, self.row, 1, 1)
        widget.set_hexpand(True)
        self.attach(widget, 1, self.row, 1, 1)
        self.row += 1
        widget.get_accessible().set_name(_(text).replace("_", ""))
        return widget
