"""
Tool pour les opérations sur les fichiers et la gestion du code
"""
import os
import shutil
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field
from enum import Enum

# Import du système de base de la librairie d'Agent IA
import sys
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from core.base_tool import BaseTool, ToolResult, ToolStatus, ToolError


class FileAction(str, Enum):
    """Actions disponibles pour les opérations sur fichiers"""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    COPY = "copy"
    MOVE = "move"
    BACKUP = "backup"
    LIST_DIR = "list_dir"
    GET_INFO = "get_info"


class FileOperationsSchema(BaseModel):
    """Schema des paramètres pour FileOperationsTool"""
    action: FileAction = Field(description="Action à effectuer sur le fichier")
    file_path: str = Field(description="Chemin vers le fichier cible")
    content: Optional[str] = Field(default=None, description="Contenu du fichier (pour create/update)")
    destination: Optional[str] = Field(default=None, description="Chemin de destination (pour copy/move)")
    create_dirs: bool = Field(default=True, description="Créer les répertoires parents si nécessaire")
    encoding: str = Field(default="utf-8", description="Encodage du fichier")
    backup_suffix: str = Field(default=".backup", description="Suffixe pour les fichiers de backup")


class FileOperationsTool(BaseTool):
    """Tool pour gérer les opérations sur les fichiers dans le contexte du codage"""
    
    name = "file_operations"
    description = "Gérer les fichiers du projet : créer, lire, modifier, supprimer, copier, déplacer"
    version = "1.0.0"
    author = "Coding Assistant"
    tags = ["files", "coding", "project"]
    
    def execute(self, **kwargs) -> ToolResult:
        """Execute une opération sur fichier"""
        try:
            action = kwargs.get("action")
            file_path_str = kwargs.get("file_path")
            if not file_path_str:
                raise ToolError("file_path est requis")
            file_path = Path(file_path_str)
            
            content = kwargs.get("content")
            destination = kwargs.get("destination")
            create_dirs = kwargs.get("create_dirs", True)
            encoding = kwargs.get("encoding", "utf-8")
            backup_suffix = kwargs.get("backup_suffix", ".backup")
            
            # Validation de sécurité - empêcher l'accès aux fichiers système
            if self._is_system_path(file_path):
                raise ToolError(f"Accès refusé au chemin système : {file_path}")
            
            result_data = {}
            
            if action == FileAction.CREATE:
                result_data = self._create_file(file_path, content or "", create_dirs, encoding)
            
            elif action == FileAction.READ:
                result_data = self._read_file(file_path, encoding)
            
            elif action == FileAction.UPDATE:
                result_data = self._update_file(file_path, content or "", backup_suffix, encoding)
            
            elif action == FileAction.DELETE:
                result_data = self._delete_file(file_path)
            
            elif action == FileAction.COPY:
                if not destination:
                    raise ToolError("Destination requise pour l'action copy")
                result_data = self._copy_file(file_path, Path(destination), create_dirs)
            
            elif action == FileAction.MOVE:
                if not destination:
                    raise ToolError("Destination requise pour l'action move")
                result_data = self._move_file(file_path, Path(destination), create_dirs)
            
            elif action == FileAction.BACKUP:
                result_data = self._backup_file(file_path, backup_suffix)
            
            elif action == FileAction.LIST_DIR:
                result_data = self._list_directory(file_path)
            
            elif action == FileAction.GET_INFO:
                result_data = self._get_file_info(file_path)
            
            else:
                raise ToolError(f"Action non supportée : {action}")
            
            return ToolResult(
                status=ToolStatus.SUCCESS,
                data=result_data
            )
            
        except Exception as e:
            return ToolResult(
                status=ToolStatus.ERROR,
                error=str(e)
            )
    
    def get_parameters_schema(self):
        """Retourne le schema des paramètres"""
        return FileOperationsSchema
    
    def _is_system_path(self, path: Path) -> bool:
        """Vérifie si le chemin est un chemin système dangereux"""
        system_paths = ["/etc", "/sys", "/proc", "/dev", "/boot", "/root"]
        abs_path = path.resolve()
        
        for sys_path in system_paths:
            if str(abs_path).startswith(sys_path):
                return True
        return False
    
    def _create_file(self, file_path: Path, content: str, create_dirs: bool, encoding: str) -> Dict[str, Any]:
        """Crée un nouveau fichier"""
        if file_path.exists():
            raise ToolError(f"Le fichier existe déjà : {file_path}")
        
        if create_dirs:
            file_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_path.write_text(content or "", encoding=encoding)
        
        return {
            "action": "create",
            "path": str(file_path),
            "size": file_path.stat().st_size,
            "created": True
        }
    
    def _read_file(self, file_path: Path, encoding: str) -> Dict[str, Any]:
        """Lit le contenu d'un fichier"""
        if not file_path.exists():
            raise ToolError(f"Le fichier n'existe pas : {file_path}")
        
        if file_path.is_dir():
            raise ToolError(f"Le chemin est un répertoire, pas un fichier : {file_path}")
        
        try:
            content = file_path.read_text(encoding=encoding)
            lines = content.count('\n') + 1 if content else 0
            
            return {
                "action": "read",
                "path": str(file_path),
                "content": content,
                "size": file_path.stat().st_size,
                "lines": lines,
                "encoding": encoding
            }
        except UnicodeDecodeError as e:
            raise ToolError(f"Erreur d'encodage lors de la lecture : {e}")
    
    def _update_file(self, file_path: Path, content: str, backup_suffix: str, encoding: str) -> Dict[str, Any]:
        """Met à jour un fichier existant"""
        if not file_path.exists():
            raise ToolError(f"Le fichier n'existe pas : {file_path}")
        
        # Créer un backup automatique
        backup_path = file_path.with_suffix(file_path.suffix + backup_suffix)
        shutil.copy2(file_path, backup_path)
        
        # Calculer le hash avant modification
        old_hash = hashlib.md5(file_path.read_bytes()).hexdigest()
        
        # Écrire le nouveau contenu
        file_path.write_text(content or "", encoding=encoding)
        
        # Calculer le hash après modification
        new_hash = hashlib.md5(file_path.read_bytes()).hexdigest()
        
        return {
            "action": "update",
            "path": str(file_path),
            "backup_path": str(backup_path),
            "old_hash": old_hash,
            "new_hash": new_hash,
            "size": file_path.stat().st_size,
            "changed": old_hash != new_hash
        }
    
    def _delete_file(self, file_path: Path) -> Dict[str, Any]:
        """Supprime un fichier"""
        if not file_path.exists():
            raise ToolError(f"Le fichier n'existe pas : {file_path}")
        
        was_dir = file_path.is_dir()
        
        if was_dir:
            shutil.rmtree(file_path)
        else:
            file_path.unlink()
        
        return {
            "action": "delete",
            "path": str(file_path),
            "was_directory": was_dir,
            "deleted": True
        }
    
    def _copy_file(self, source: Path, destination: Path, create_dirs: bool) -> Dict[str, Any]:
        """Copie un fichier"""
        if not source.exists():
            raise ToolError(f"Le fichier source n'existe pas : {source}")
        
        if create_dirs:
            destination.parent.mkdir(parents=True, exist_ok=True)
        
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(source, destination)
        
        return {
            "action": "copy",
            "source": str(source),
            "destination": str(destination),
            "is_directory": source.is_dir(),
            "size": destination.stat().st_size if destination.exists() else 0
        }
    
    def _move_file(self, source: Path, destination: Path, create_dirs: bool) -> Dict[str, Any]:
        """Déplace un fichier"""
        if not source.exists():
            raise ToolError(f"Le fichier source n'existe pas : {source}")
        
        if create_dirs:
            destination.parent.mkdir(parents=True, exist_ok=True)
        
        shutil.move(str(source), str(destination))
        
        return {
            "action": "move",
            "source": str(source),
            "destination": str(destination),
            "moved": True
        }
    
    def _backup_file(self, file_path: Path, backup_suffix: str) -> Dict[str, Any]:
        """Crée un backup d'un fichier"""
        if not file_path.exists():
            raise ToolError(f"Le fichier n'existe pas : {file_path}")
        
        backup_path = file_path.with_suffix(file_path.suffix + backup_suffix)
        
        if file_path.is_dir():
            shutil.copytree(file_path, backup_path, dirs_exist_ok=True)
        else:
            shutil.copy2(file_path, backup_path)
        
        return {
            "action": "backup",
            "original": str(file_path),
            "backup": str(backup_path),
            "is_directory": file_path.is_dir()
        }
    
    def _list_directory(self, dir_path: Path) -> Dict[str, Any]:
        """Liste le contenu d'un répertoire"""
        if not dir_path.exists():
            raise ToolError(f"Le répertoire n'existe pas : {dir_path}")
        
        if not dir_path.is_dir():
            raise ToolError(f"Le chemin n'est pas un répertoire : {dir_path}")
        
        items = []
        for item in dir_path.iterdir():
            item_info = {
                "name": item.name,
                "path": str(item),
                "is_directory": item.is_dir(),
                "size": item.stat().st_size if item.is_file() else 0,
                "modified": item.stat().st_mtime
            }
            
            if item.is_file():
                item_info["extension"] = item.suffix
            
            items.append(item_info)
        
        return {
            "action": "list_dir",
            "path": str(dir_path),
            "items": sorted(items, key=lambda x: (not x["is_directory"], x["name"])),
            "total_items": len(items),
            "directories": sum(1 for item in items if item["is_directory"]),
            "files": sum(1 for item in items if not item["is_directory"])
        }
    
    def _get_file_info(self, file_path: Path) -> Dict[str, Any]:
        """Récupère les informations détaillées d'un fichier"""
        if not file_path.exists():
            raise ToolError(f"Le fichier n'existe pas : {file_path}")
        
        stat = file_path.stat()
        
        info = {
            "action": "get_info",
            "path": str(file_path),
            "name": file_path.name,
            "is_directory": file_path.is_dir(),
            "size": stat.st_size,
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
            "accessed": stat.st_atime,
            "permissions": oct(stat.st_mode)[-3:]
        }
        
        if file_path.is_file():
            info["extension"] = file_path.suffix
            info["stem"] = file_path.stem
            
            # Calculer le hash pour les fichiers
            try:
                info["md5_hash"] = hashlib.md5(file_path.read_bytes()).hexdigest()
            except Exception:
                info["md5_hash"] = None
        
        return info