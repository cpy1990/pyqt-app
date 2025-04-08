"""
Dialog module initialization.

This module provides access to all dialog classes used in the application.
"""

from src.dialogs.add_library_dialog import AddLibraryDialog
from src.dialogs.confirm_dialog import ConfirmDialog
from src.dialogs.message_dialog import MessageDialog
from src.dialogs.settings_dialog import SettingsDialog

__all__ = [
    "AddLibraryDialog",
    "ConfirmDialog",
    "MessageDialog",
    "SettingsDialog"
] 