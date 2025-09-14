"""
Coding Assistant CLI Plugin

Plugin CLI moderne pour votre librairie d'Agent IA qui fournit un assistant de codage intelligent.
"""

__version__ = "0.1.0"
__author__ = "Your Name"

from .core.project_context import ProjectContext
from .core.session_manager import SessionManager
from .core.backup_manager import BackupManager

__all__ = ["ProjectContext", "SessionManager", "BackupManager"]