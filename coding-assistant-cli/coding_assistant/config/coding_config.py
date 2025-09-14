"""
Configuration spécialisée pour l'assistant de codage
"""
import os
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from pydantic import BaseModel, Field

# Import du système de config de base
import sys
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from core.config import config as base_config


@dataclass
class ProjectConfig:
    """Configuration spécifique à un projet"""
    name: str = ""
    root: str = "."
    ignore_patterns: List[str] = field(default_factory=lambda: [
        "*.pyc", "__pycache__/", ".git/", "node_modules/",
        "dist/", "build/", ".env", "*.log", ".DS_Store"
    ])
    auto_backup: bool = True
    auto_analyze: bool = True
    language_preferences: Dict[str, str] = field(default_factory=dict)


@dataclass
class BackupConfig:
    """Configuration du système de backup"""
    enabled: bool = True
    max_snapshots: int = 50
    auto_backup: bool = True
    cleanup_days: int = 30
    compression_enabled: bool = True
    backup_on_edit: bool = True
    backup_on_session_start: bool = True


@dataclass
class UIConfig:
    """Configuration de l'interface utilisateur"""
    theme: str = "dark"
    show_diffs: bool = True
    confirm_changes: bool = True
    syntax_highlight: bool = True
    show_progress: bool = True
    auto_complete: bool = True
    max_history: int = 1000
    editor_integration: bool = False


@dataclass
class AIConfig:
    """Configuration de l'IA"""
    model: str = "gpt-4.1-mini"
    temperature: float = 0.1
    max_tokens: int = 4000
    timeout: int = 60
    retry_attempts: int = 3
    context_window: int = 8000
    tools_enabled: List[str] = field(default_factory=lambda: [
        "file_operations", "code_analysis", "project_context"
    ])
    custom_instructions: str = ""


@dataclass
class SessionConfig:
    """Configuration des sessions"""
    auto_save_interval: int = 300  # 5 minutes
    max_sessions: int = 100
    session_timeout_hours: int = 24
    persist_conversations: bool = True
    auto_create_session: bool = True


@dataclass 
class SecurityConfig:
    """Configuration de sécurité"""
    allowed_file_extensions: Set[str] = field(default_factory=lambda: {
        ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h", ".hpp",
        ".cs", ".php", ".rb", ".go", ".rs", ".swift", ".kt", ".scala",
        ".html", ".css", ".scss", ".sass", ".less", ".xml", ".json", ".yaml", ".yml",
        ".md", ".txt", ".cfg", ".conf", ".ini", ".toml"
    })
    forbidden_paths: Set[str] = field(default_factory=lambda: {
        "/etc", "/sys", "/proc", "/dev", "/root", "C:\\Windows", "C:\\Program Files"
    })
    max_file_size_mb: int = 10
    enable_sandbox: bool = False


class CodingAssistantConfig:
    """Configuration complète pour l'assistant de codage"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = Path(config_path or "~/.codeai-config.yaml").expanduser()
        self.config_dir = self.config_path.parent
        self.config_dir.mkdir(exist_ok=True)
        
        # Configurations par défaut
        self.project = ProjectConfig()
        self.backup = BackupConfig()
        self.ui = UIConfig()
        self.ai = AIConfig()
        self.session = SessionConfig()
        self.security = SecurityConfig()
        
        # Configuration globale héritée
        self.base_config = base_config
        
        # Charger la configuration
        self.load_config()
    
    def load_config(self):
        """Charge la configuration depuis le fichier"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config_data = yaml.safe_load(f) or {}
                
                self._update_from_dict(config_data)
                
            except Exception as e:
                print(f"Erreur lors du chargement de la configuration : {e}")
        else:
            # Créer le fichier de configuration par défaut
            self.save_config()
    
    def save_config(self):
        """Sauvegarde la configuration dans le fichier"""
        config_data = self.to_dict()
        
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(config_data, f, default_flow_style=False, indent=2)
        except Exception as e:
            print(f"Erreur lors de la sauvegarde de la configuration : {e}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit la configuration en dictionnaire"""
        return {
            "project": {
                "name": self.project.name,
                "root": self.project.root,
                "ignore_patterns": self.project.ignore_patterns,
                "auto_backup": self.project.auto_backup,
                "auto_analyze": self.project.auto_analyze,
                "language_preferences": self.project.language_preferences
            },
            "backup": {
                "enabled": self.backup.enabled,
                "max_snapshots": self.backup.max_snapshots,
                "auto_backup": self.backup.auto_backup,
                "cleanup_days": self.backup.cleanup_days,
                "compression_enabled": self.backup.compression_enabled,
                "backup_on_edit": self.backup.backup_on_edit,
                "backup_on_session_start": self.backup.backup_on_session_start
            },
            "ui": {
                "theme": self.ui.theme,
                "show_diffs": self.ui.show_diffs,
                "confirm_changes": self.ui.confirm_changes,
                "syntax_highlight": self.ui.syntax_highlight,
                "show_progress": self.ui.show_progress,
                "auto_complete": self.ui.auto_complete,
                "max_history": self.ui.max_history,
                "editor_integration": self.ui.editor_integration
            },
            "ai": {
                "model": self.ai.model,
                "temperature": self.ai.temperature,
                "max_tokens": self.ai.max_tokens,
                "timeout": self.ai.timeout,
                "retry_attempts": self.ai.retry_attempts,
                "context_window": self.ai.context_window,
                "tools_enabled": self.ai.tools_enabled,
                "custom_instructions": self.ai.custom_instructions
            },
            "session": {
                "auto_save_interval": self.session.auto_save_interval,
                "max_sessions": self.session.max_sessions,
                "session_timeout_hours": self.session.session_timeout_hours,
                "persist_conversations": self.session.persist_conversations,
                "auto_create_session": self.session.auto_create_session
            },
            "security": {
                "allowed_file_extensions": list(self.security.allowed_file_extensions),
                "forbidden_paths": list(self.security.forbidden_paths),
                "max_file_size_mb": self.security.max_file_size_mb,
                "enable_sandbox": self.security.enable_sandbox
            }
        }
    
    def _update_from_dict(self, config_data: Dict[str, Any]):
        """Met à jour la configuration depuis un dictionnaire"""
        
        # Project
        if "project" in config_data:
            project_data = config_data["project"]
            self.project.name = project_data.get("name", self.project.name)
            self.project.root = project_data.get("root", self.project.root)
            self.project.ignore_patterns = project_data.get("ignore_patterns", self.project.ignore_patterns)
            self.project.auto_backup = project_data.get("auto_backup", self.project.auto_backup)
            self.project.auto_analyze = project_data.get("auto_analyze", self.project.auto_analyze)
            self.project.language_preferences = project_data.get("language_preferences", self.project.language_preferences)
        
        # Backup
        if "backup" in config_data:
            backup_data = config_data["backup"]
            self.backup.enabled = backup_data.get("enabled", self.backup.enabled)
            self.backup.max_snapshots = backup_data.get("max_snapshots", self.backup.max_snapshots)
            self.backup.auto_backup = backup_data.get("auto_backup", self.backup.auto_backup)
            self.backup.cleanup_days = backup_data.get("cleanup_days", self.backup.cleanup_days)
            self.backup.compression_enabled = backup_data.get("compression_enabled", self.backup.compression_enabled)
            self.backup.backup_on_edit = backup_data.get("backup_on_edit", self.backup.backup_on_edit)
            self.backup.backup_on_session_start = backup_data.get("backup_on_session_start", self.backup.backup_on_session_start)
        
        # UI
        if "ui" in config_data:
            ui_data = config_data["ui"]
            self.ui.theme = ui_data.get("theme", self.ui.theme)
            self.ui.show_diffs = ui_data.get("show_diffs", self.ui.show_diffs)
            self.ui.confirm_changes = ui_data.get("confirm_changes", self.ui.confirm_changes)
            self.ui.syntax_highlight = ui_data.get("syntax_highlight", self.ui.syntax_highlight)
            self.ui.show_progress = ui_data.get("show_progress", self.ui.show_progress)
            self.ui.auto_complete = ui_data.get("auto_complete", self.ui.auto_complete)
            self.ui.max_history = ui_data.get("max_history", self.ui.max_history)
            self.ui.editor_integration = ui_data.get("editor_integration", self.ui.editor_integration)
        
        # AI
        if "ai" in config_data:
            ai_data = config_data["ai"]
            self.ai.model = ai_data.get("model", self.ai.model)
            self.ai.temperature = ai_data.get("temperature", self.ai.temperature)
            self.ai.max_tokens = ai_data.get("max_tokens", self.ai.max_tokens)
            self.ai.timeout = ai_data.get("timeout", self.ai.timeout)
            self.ai.retry_attempts = ai_data.get("retry_attempts", self.ai.retry_attempts)
            self.ai.context_window = ai_data.get("context_window", self.ai.context_window)
            self.ai.tools_enabled = ai_data.get("tools_enabled", self.ai.tools_enabled)
            self.ai.custom_instructions = ai_data.get("custom_instructions", self.ai.custom_instructions)
        
        # Session
        if "session" in config_data:
            session_data = config_data["session"]
            self.session.auto_save_interval = session_data.get("auto_save_interval", self.session.auto_save_interval)
            self.session.max_sessions = session_data.get("max_sessions", self.session.max_sessions)
            self.session.session_timeout_hours = session_data.get("session_timeout_hours", self.session.session_timeout_hours)
            self.session.persist_conversations = session_data.get("persist_conversations", self.session.persist_conversations)
            self.session.auto_create_session = session_data.get("auto_create_session", self.session.auto_create_session)
        
        # Security
        if "security" in config_data:
            security_data = config_data["security"]
            self.security.allowed_file_extensions = set(security_data.get("allowed_file_extensions", list(self.security.allowed_file_extensions)))
            self.security.forbidden_paths = set(security_data.get("forbidden_paths", list(self.security.forbidden_paths)))
            self.security.max_file_size_mb = security_data.get("max_file_size_mb", self.security.max_file_size_mb)
            self.security.enable_sandbox = security_data.get("enable_sandbox", self.security.enable_sandbox)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de configuration avec notation pointée"""
        keys = key.split('.')
        obj = self
        
        try:
            for k in keys:
                obj = getattr(obj, k)
            return obj
        except AttributeError:
            return default
    
    def set(self, key: str, value: Any, save: bool = True):
        """Définit une valeur de configuration avec notation pointée"""
        keys = key.split('.')
        obj = self
        
        # Naviguer jusqu'à l'avant-dernier niveau
        for k in keys[:-1]:
            obj = getattr(obj, k)
        
        # Définir la valeur
        setattr(obj, keys[-1], value)
        
        if save:
            self.save_config()
    
    def validate_config(self) -> List[str]:
        """Valide la configuration et retourne les erreurs"""
        errors = []
        
        # Validation de l'IA
        if self.ai.temperature < 0 or self.ai.temperature > 2:
            errors.append("ai.temperature doit être entre 0 et 2")
        
        if self.ai.max_tokens < 100 or self.ai.max_tokens > 32000:
            errors.append("ai.max_tokens doit être entre 100 et 32000")
        
        # Validation du backup
        if self.backup.max_snapshots < 1:
            errors.append("backup.max_snapshots doit être au moins 1")
        
        if self.backup.cleanup_days < 1:
            errors.append("backup.cleanup_days doit être au moins 1")
        
        # Validation de sécurité
        if self.security.max_file_size_mb < 1:
            errors.append("security.max_file_size_mb doit être au moins 1")
        
        # Validation des sessions
        if self.session.max_sessions < 1:
            errors.append("session.max_sessions doit être au moins 1")
        
        if self.session.auto_save_interval < 60:
            errors.append("session.auto_save_interval doit être au moins 60 secondes")
        
        return errors
    
    def reset_to_defaults(self):
        """Remet la configuration aux valeurs par défaut"""
        self.__init__(str(self.config_path))
        self.save_config()
    
    def export_config(self, file_path: str):
        """Exporte la configuration vers un fichier"""
        export_path = Path(file_path)
        with open(export_path, 'w', encoding='utf-8') as f:
            yaml.safe_dump(self.to_dict(), f, default_flow_style=False, indent=2)
    
    def import_config(self, file_path: str):
        """Importe la configuration depuis un fichier"""
        import_path = Path(file_path)
        if not import_path.exists():
            raise FileNotFoundError(f"Fichier de configuration introuvable : {file_path}")
        
        with open(import_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)
        
        self._update_from_dict(config_data)
        self.save_config()
    
    def get_project_config(self, project_path: str) -> Dict[str, Any]:
        """Récupère la configuration spécifique à un projet"""
        project_config_file = Path(project_path) / ".codeai" / "config.yaml"
        
        if project_config_file.exists():
            try:
                with open(project_config_file, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                return {}
        
        return {}
    
    def save_project_config(self, project_path: str, project_config: Dict[str, Any]):
        """Sauvegarde la configuration spécifique à un projet"""
        project_config_dir = Path(project_path) / ".codeai"
        project_config_dir.mkdir(exist_ok=True)
        
        project_config_file = project_config_dir / "config.yaml"
        
        with open(project_config_file, 'w', encoding='utf-8') as f:
            yaml.safe_dump(project_config, f, default_flow_style=False, indent=2)
    
    def merge_with_project_config(self, project_path: str) -> "CodingAssistantConfig":
        """Crée une nouvelle instance avec la config projet mergée"""
        project_config = self.get_project_config(project_path)
        
        # Créer une copie de la configuration actuelle
        merged_config = CodingAssistantConfig(str(self.config_path))
        
        # Merger avec la configuration du projet
        if project_config:
            merged_config._update_from_dict(project_config)
        
        return merged_config
    
    def get_config_summary(self) -> Dict[str, Any]:
        """Obtient un résumé de la configuration actuelle"""
        return {
            "config_file": str(self.config_path),
            "project": {
                "name": self.project.name or "Non défini",
                "auto_backup": self.backup.auto_backup,
                "ignore_patterns_count": len(self.project.ignore_patterns)
            },
            "ai": {
                "model": self.ai.model,
                "temperature": self.ai.temperature,
                "tools_count": len(self.ai.tools_enabled)
            },
            "backup": {
                "enabled": self.backup.enabled,
                "max_snapshots": self.backup.max_snapshots
            },
            "sessions": {
                "max_sessions": self.session.max_sessions,
                "timeout_hours": self.session.session_timeout_hours
            },
            "security": {
                "allowed_extensions_count": len(self.security.allowed_file_extensions),
                "sandbox_enabled": self.security.enable_sandbox
            }
        }


# Instance globale de la configuration
_global_config: Optional[CodingAssistantConfig] = None


def get_coding_config(config_path: Optional[str] = None) -> CodingAssistantConfig:
    """Obtient l'instance globale de configuration"""
    global _global_config
    
    if _global_config is None or config_path:
        _global_config = CodingAssistantConfig(config_path)
    
    return _global_config


def reset_coding_config():
    """Remet à zéro l'instance globale de configuration"""
    global _global_config
    _global_config = None