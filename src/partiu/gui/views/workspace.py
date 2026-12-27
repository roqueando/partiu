"""Placeholder shown for a Professional workspace that is not built yet."""

from __future__ import annotations

from tkinter import ttk

from ..workspaces import Workspace


class WorkspacePlaceholder(ttk.Frame):
    def __init__(self, parent, workspace: Workspace):
        super().__init__(parent, padding=24)
        ttk.Label(self, text=workspace.label, font=("", 16, "bold")).pack(anchor="w")
        ttk.Label(self, text=workspace.description, foreground="#777").pack(
            anchor="w", pady=(4, 16)
        )
        ttk.Label(self, text="Em desenvolvimento.", foreground="#777").pack(anchor="w")
