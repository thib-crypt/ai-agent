"""
Contexte de projet pour l'assistant de codage
"""
import json
import os
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .backup_manager import BackupManager
from .session_manager import SessionManager


class ProjectType(str, Enum):
    """Types de projet supportés"""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    CPP = "cpp"
    GO = "go"
    RUST = "rust"
    PHP = "php"
    RUBY = "ruby"
    MIXED = "mixed"
    UNKNOWN = "unknown"


@dataclass
class ProjectInfo:
    """Informations sur un projet"""
    name: str
    path: Path
    project_type: ProjectType
    description: str = ""
    version: str = "1.0.0"
    main_language: str = ""
    languages: List[str] = field(default_factory=list)
    dependencies: Dict[str, List[str]] = field(default_factory=dict)
    entry_points: List[str] = field(default_factory=list)
    config_files: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire"""
        return {
            "name": self.name,
            "path": str(self.path),
            "project_type": self.project_type.value,
            "description": self.description,
            "version": self.version,
            "main_language": self.main_language,
            "languages": self.languages,
            "dependencies": self.dependencies,
            "entry_points": self.entry_points,
            "config_files": self.config_files
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProjectInfo":
        """Crée depuis un dictionnaire"""
        data = data.copy()
        data["path"] = Path(data["path"])
        data["project_type"] = ProjectType(data["project_type"])
        return cls(**data)


class ProjectContext:
    """Contexte de projet avec intégration backup et sessions"""
    
    def __init__(self, project_root: str | Path):
        self.project_root = Path(project_root).resolve()
        self.config_dir = self.project_root / ".codeai"
        self.config_file = self.config_dir / "project.json"
        
        # Gestionnaires
        self.backup_manager = BackupManager(self.project_root)
        self.session_manager = SessionManager()
        
        # Informations du projet
        self._project_info: Optional[ProjectInfo] = None
        
        # Cache des analyses
        self._file_cache: Dict[str, Dict[str, Any]] = {}
        self._last_scan_time: Optional[datetime] = None
        
        # Initialiser
        self._initialize()
    
    def _initialize(self):
        """Initialise le contexte de projet"""
        # Créer les répertoires de configuration
        self.config_dir.mkdir(exist_ok=True)
        
        # Charger ou créer les informations de projet
        if self.config_file.exists():
            self._load_project_info()
        else:
            self._create_project_info()
    
    def _load_project_info(self):
        """Charge les informations de projet depuis le fichier"""
        try:
            data = json.loads(self.config_file.read_text())
            self._project_info = ProjectInfo.from_dict(data)
        except Exception as e:
            print(f"Erreur lors du chargement de la configuration: {e}")
            self._create_project_info()
    
    def _create_project_info(self):
        """Crée les informations de projet par analyse automatique"""
        # Analyser le projet pour déterminer son type
        project_type, main_language = self._detect_project_type()
        
        # Détecter les langages utilisés
        languages = self._detect_languages()
        
        # Trouver les points d'entrée
        entry_points = self._find_entry_points()
        
        # Trouver les fichiers de configuration
        config_files = self._find_config_files()
        
        # Créer l'objet ProjectInfo
        self._project_info = ProjectInfo(
            name=self.project_root.name,
            path=self.project_root,
            project_type=project_type,
            main_language=main_language,
            languages=languages,
            entry_points=entry_points,
            config_files=config_files
        )
        
        # Sauvegarder
        self._save_project_info()
    
    def _save_project_info(self):
        """Sauvegarde les informations de projet"""
        if self._project_info:
            self.config_file.write_text(
                json.dumps(self._project_info.to_dict(), indent=2)
            )
    
    def _detect_project_type(self) -> tuple[ProjectType, str]:
        """Détecte le type de projet et le langage principal"""
        # Fichiers indicateurs de type de projet
        indicators = {
            ProjectType.PYTHON: ["setup.py", "pyproject.toml", "requirements.txt", "Pipfile"],
            ProjectType.JAVASCRIPT: ["package.json", "yarn.lock", "npm-shrinkwrap.json"],
            ProjectType.TYPESCRIPT: ["tsconfig.json", "package.json"],
            ProjectType.JAVA: ["pom.xml", "build.gradle", "build.gradle.kts"],
            ProjectType.CPP: ["CMakeLists.txt", "Makefile", "configure.ac"],
            ProjectType.GO: ["go.mod", "go.sum"],
            ProjectType.RUST: ["Cargo.toml", "Cargo.lock"],
            ProjectType.PHP: ["composer.json", "composer.lock"],
            ProjectType.RUBY: ["Gemfile", "Gemfile.lock", "*.gemspec"]
        }
        
        # Compter les extensions de fichiers
        file_counts = {}
        for file_path in self.project_root.rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower()
                file_counts[ext] = file_counts.get(ext, 0) + 1
        
        # Vérifier les indicateurs spécifiques
        for project_type, files in indicators.items():
            for indicator in files:
                if indicator.startswith("*."):
                    # Pattern de fichier
                    pattern = indicator[1:]  # Enlever l'astérisque
                    if any(f.name.endswith(pattern) for f in self.project_root.rglob("*") if f.is_file()):
                        main_lang = self._project_type_to_language(project_type)
                        return project_type, main_lang
                else:
                    # Fichier spécifique
                    if (self.project_root / indicator).exists():
                        main_lang = self._project_type_to_language(project_type)
                        return project_type, main_lang
        
        # Détecter par extensions de fichiers les plus communes
        language_extensions = {
            ".py": ("python", ProjectType.PYTHON),
            ".js": ("javascript", ProjectType.JAVASCRIPT),
            ".ts": ("typescript", ProjectType.TYPESCRIPT),
            ".java": ("java", ProjectType.JAVA),
            ".cpp": ("cpp", ProjectType.CPP),
            ".cc": ("cpp", ProjectType.CPP),
            ".c": ("c", ProjectType.CPP),
            ".go": ("go", ProjectType.GO),
            ".rs": ("rust", ProjectType.RUST),
            ".php": ("php", ProjectType.PHP),
            ".rb": ("ruby", ProjectType.RUBY)
        }
        
        # Trouver l'extension la plus fréquente
        if file_counts:
            most_common_ext = max(file_counts.items(), key=lambda x: x[1])[0]
            if most_common_ext in language_extensions:
                lang, proj_type = language_extensions[most_common_ext]
                return proj_type, lang
        
        return ProjectType.UNKNOWN, "text"
    
    def _project_type_to_language(self, project_type: ProjectType) -> str:
        """Convertit un type de projet en langage principal"""
        mapping = {
            ProjectType.PYTHON: "python",
            ProjectType.JAVASCRIPT: "javascript",
            ProjectType.TYPESCRIPT: "typescript",
            ProjectType.JAVA: "java",
            ProjectType.CPP: "cpp",
            ProjectType.GO: "go",
            ProjectType.RUST: "rust",
            ProjectType.PHP: "php",
            ProjectType.RUBY: "ruby"
        }
        return mapping.get(project_type, "text")
    
    def _detect_languages(self) -> List[str]:
        """Détecte tous les langages utilisés dans le projet"""
        language_extensions = {
            ".py": "python",
            ".js": "javascript",
            ".jsx": "javascript",
            ".ts": "typescript",
            ".tsx": "typescript",
            ".java": "java",
            ".cpp": "cpp",
            ".cc": "cpp",
            ".cxx": "cpp",
            ".c": "c",
            ".h": "c",
            ".hpp": "cpp",
            ".go": "go",
            ".rs": "rust",
            ".php": "php",
            ".rb": "ruby",
            ".cs": "csharp",
            ".swift": "swift",
            ".kt": "kotlin",
            ".scala": "scala",
            ".html": "html",
            ".css": "css",
            ".scss": "scss",
            ".sass": "sass",
            ".less": "less",
            ".xml": "xml",
            ".json": "json",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".sql": "sql",
            ".sh": "bash",
            ".bat": "batch",
            ".ps1": "powershell"
        }
        
        languages = set()
        
        for file_path in self.project_root.rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower()
                if ext in language_extensions:
                    languages.add(language_extensions[ext])
        
        return sorted(list(languages))
    
    def _find_entry_points(self) -> List[str]:
        """Trouve les points d'entrée potentiels"""
        entry_patterns = [
            "main.py", "app.py", "server.py", "run.py", "__main__.py",
            "index.js", "app.js", "server.js", "main.js",
            "index.ts", "app.ts", "server.ts", "main.ts",
            "Main.java", "Application.java", "App.java",
            "main.go", "main.rs", "main.cpp", "main.c"
        ]
        
        entry_points = []
        
        for pattern in entry_patterns:
            for file_path in self.project_root.rglob(pattern):
                if file_path.is_file():
                    rel_path = file_path.relative_to(self.project_root)
                    entry_points.append(str(rel_path))
        
        return entry_points
    
    def _find_config_files(self) -> List[str]:
        """Trouve les fichiers de configuration"""
        config_patterns = [
            "package.json", "tsconfig.json", "webpack.config.js",
            "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
            "pom.xml", "build.gradle", "build.gradle.kts",
            "Cargo.toml", "go.mod", "composer.json",
            "Gemfile", "Rakefile",
            ".gitignore", ".dockerignore", "Dockerfile",
            ".env", ".env.example",
            "Makefile", "CMakeLists.txt",
            "*.yml", "*.yaml", "*.ini", "*.cfg", "*.conf"
        ]
        
        config_files = []
        
        for pattern in config_patterns:
            if pattern.startswith("*."):
                # Pattern avec wildcard
                suffix = pattern[1:]
                for file_path in self.project_root.rglob(f"*{suffix}"):
                    if file_path.is_file() and file_path.parent == self.project_root:
                        config_files.append(file_path.name)
            else:
                # Fichier spécifique
                file_path = self.project_root / pattern
                if file_path.exists():
                    config_files.append(pattern)
        
        return sorted(list(set(config_files)))
    
    @property
    def project_info(self) -> ProjectInfo:
        """Obtient les informations de projet"""
        if not self._project_info:
            self._create_project_info()
        
        # S'assurer qu'on a toujours une ProjectInfo valide
        if not self._project_info:
            # Fallback en cas d'erreur de création
            self._project_info = ProjectInfo(
                name=self.project_root.name,
                path=self.project_root,
                project_type=ProjectType.UNKNOWN,
                main_language="text"
            )
        
        return self._project_info
    
    def refresh_project_info(self):
        """Actualise les informations de projet"""
        self._create_project_info()
    
    def create_backup(self, description: str) -> str:
        """Crée un backup du projet"""
        return self.backup_manager.create_snapshot(description)
    
    def list_backups(self, limit: Optional[int] = None):
        """Liste les backups disponibles"""
        return self.backup_manager.list_snapshots(limit)
    
    def restore_backup(self, snapshot_id: str) -> bool:
        """Restaure un backup"""
        return self.backup_manager.rollback_to_snapshot(snapshot_id)
    
    def create_session(self, name: str, description: str = "") -> str:
        """Crée une nouvelle session de codage"""
        return self.session_manager.create_session(
            name=name,
            project_path=str(self.project_root),
            description=description
        )
    
    def list_sessions(self):
        """Liste les sessions du projet"""
        return self.session_manager.list_sessions(
            project_path=str(self.project_root)
        )
    
    def load_session(self, session_id: str):
        """Charge une session"""
        return self.session_manager.load_session(session_id)
    
    def get_project_summary(self) -> Dict[str, Any]:
        """Obtient un résumé du projet"""
        info = self.project_info
        
        # Statistiques des fichiers
        file_stats = self._calculate_file_stats()
        
        # Informations de backup
        backup_info = self.backup_manager.get_storage_info()
        
        # Informations de sessions
        session_stats = self.session_manager.get_global_statistics()
        
        return {
            "project": {
                "name": info.name,
                "type": info.project_type.value,
                "main_language": info.main_language,
                "languages": info.languages,
                "path": str(info.path),
                "version": info.version,
                "entry_points": info.entry_points,
                "config_files": info.config_files
            },
            "files": file_stats,
            "backups": {
                "total_snapshots": backup_info["total_snapshots"],
                "backup_size_mb": backup_info["backup_dir_size_mb"]
            },
            "sessions": {
                "total_sessions": session_stats["total_sessions"],
                "active_sessions": session_stats["active_sessions"]
            },
            "last_updated": datetime.now().isoformat()
        }
    
    def _calculate_file_stats(self) -> Dict[str, Any]:
        """Calcule les statistiques des fichiers du projet"""
        stats = {
            "total_files": 0,
            "total_directories": 0,
            "code_files": 0,
            "total_lines": 0,
            "languages": {},
            "largest_file": {"name": "", "size": 0}
        }
        
        code_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".cpp", ".cc", 
            ".c", ".h", ".hpp", ".go", ".rs", ".php", ".rb", ".cs", ".swift"
        }
        
        for item in self.project_root.rglob("*"):
            if item.name.startswith('.'):
                continue
                
            if item.is_file():
                stats["total_files"] += 1
                
                # Taille du fichier
                size = item.stat().st_size
                if size > stats["largest_file"]["size"]:
                    stats["largest_file"] = {
                        "name": str(item.relative_to(self.project_root)),
                        "size": size
                    }
                
                # Fichier de code
                ext = item.suffix.lower()
                if ext in code_extensions:
                    stats["code_files"] += 1
                    
                    # Compter les langages
                    stats["languages"][ext] = stats["languages"].get(ext, 0) + 1
                    
                    # Compter les lignes (approximatif)
                    try:
                        content = item.read_text(encoding='utf-8', errors='ignore')
                        lines = content.count('\n') + 1
                        stats["total_lines"] += lines
                    except:
                        pass
                        
            elif item.is_dir():
                stats["total_directories"] += 1
        
        return stats
    
    def validate_project(self) -> Dict[str, Any]:
        """Valide la configuration du projet"""
        validation = {
            "valid": True,
            "warnings": [],
            "errors": [],
            "suggestions": []
        }
        
        info = self.project_info
        
        # Vérifier les points d'entrée
        if not info.entry_points:
            validation["warnings"].append("Aucun point d'entrée détecté")
        
        # Vérifier les fichiers de configuration manquants
        if info.project_type == ProjectType.PYTHON:
            if "requirements.txt" not in info.config_files and "pyproject.toml" not in info.config_files:
                validation["suggestions"].append("Considérez ajouter un fichier requirements.txt ou pyproject.toml")
        
        elif info.project_type == ProjectType.JAVASCRIPT:
            if "package.json" not in info.config_files:
                validation["errors"].append("Fichier package.json manquant pour un projet JavaScript")
                validation["valid"] = False
        
        # Vérifier la structure du projet
        has_src = (self.project_root / "src").exists()
        has_tests = any(
            (self.project_root / test_dir).exists() 
            for test_dir in ["tests", "test", "__tests__", "spec"]
        )
        
        if not has_src and info.project_type != ProjectType.UNKNOWN:
            validation["suggestions"].append("Considérez organiser votre code dans un dossier 'src'")
        
        if not has_tests:
            validation["suggestions"].append("Considérez ajouter des tests pour votre projet")
        
        # Vérifier .gitignore
        if not (self.project_root / ".gitignore").exists():
            validation["suggestions"].append("Considérez ajouter un fichier .gitignore")
        
        return validation
    
    def cleanup(self):
        """Nettoie les ressources du contexte"""
        # Sauvegarder les informations actuelles
        self._save_project_info()
        
        # Nettoyer les caches
        self._file_cache.clear()
    
    def __enter__(self):
        """Support du context manager"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Support du context manager"""
        self.cleanup()