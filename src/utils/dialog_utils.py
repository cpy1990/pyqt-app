"""
Dialog utility functions.

Provides utility functions for displaying various types of dialogs.
"""

from src.dialogs.success_dialog import SuccessDialog
from src.dialogs.message_dialog import MessageDialog
from src.dialogs.confirm_dialog import ConfirmDialog
from src.utils.logger import get_logger

logger = get_logger(__name__)


def show_success(message, parent=None):
    """Show a success dialog with the given message.
    
    Args:
        message: Message to display
        parent: Parent widget
    """
    logger.debug(f"Showing success dialog: {message}")
    success_dialog = SuccessDialog(message, parent)
    success_dialog.exec_()


def show_info(title, message, parent=None):
    """Show an information dialog with the given title and message.
    
    Args:
        title: Dialog title
        message: Message to display
        parent: Parent widget
    """
    logger.debug(f"Showing info dialog: {title} - {message}")
    return MessageDialog.information(parent, title, message)


def show_warning(title, message, parent=None):
    """Show a warning dialog with the given title and message.
    
    Args:
        title: Dialog title
        message: Message to display
        parent: Parent widget
    """
    logger.debug(f"Showing warning dialog: {title} - {message}")
    return MessageDialog.warning(parent, title, message)


def show_error(title, message, parent=None):
    """Show an error dialog with the given title and message.
    
    Args:
        title: Dialog title
        message: Message to display
        parent: Parent widget
    """
    logger.debug(f"Showing error dialog: {title} - {message}")
    return MessageDialog.error(parent, title, message)


def show_confirm(title, message, parent=None):
    """Show a confirmation dialog with Yes/No buttons.
    
    Args:
        title: Dialog title
        message: Message to display
        parent: Parent widget
        
    Returns:
        bool: True if confirmed, False otherwise
    """
    logger.debug(f"Showing confirm dialog: {title} - {message}")
    confirm_dialog = ConfirmDialog(title, message, parent)
    return confirm_dialog.exec_() == ConfirmDialog.Accepted 