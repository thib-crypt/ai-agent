"""
Core components du plugin Coding Assistant
"""

from .backup_manager import BackupManager
from .session_manager import SessionManager
from .project_context import ProjectContext

__all__ = ["BackupManager", "SessionManager", "ProjectContext"]