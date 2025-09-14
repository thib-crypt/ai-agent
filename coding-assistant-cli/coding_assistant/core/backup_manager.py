"""
Système de backup et versioning pour l'assistant de codage
"""
import json
import shutil
import hashlib
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import tarfile
import gzip
import threading
from contextlib import contextmanager


class BackupType(str, Enum):
    """Types de backup disponibles"""
    AUTO = "auto"
    MANUAL = "manual"
    SNAPSHOT = "snapshot"
    INCREMENTAL = "incremental"


class BackupStatus(str, Enum):
    """Status d'un backup"""
    CREATED = "created"
    ACTIVE = "active"
    ARCHIVED = "archived"
    CORRUPTED = "corrupted"
    DELETED = "deleted"


@dataclass
class Snapshot:
    """Représente un snapshot du projet"""
    id: str
    timestamp: float
    description: str
    backup_type: BackupType
    status: BackupStatus = BackupStatus.CREATED
    file_count: int = 0
    total_size: int = 0
    checksum: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    files: List[str] = field(default_factory=list)
    
    @property
    def datetime(self) -> datetime:
        return datetime.fromtimestamp(self.timestamp)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "description": self.description,
            "backup_type": self.backup_type.value,
            "status": self.status.value,
            "file_count": self.file_count,
            "total_size": self.total_size,
            "checksum": self.checksum,
            "metadata": self.metadata,
            "files": self.files
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Snapshot":
        return cls(
            id=data["id"],
            timestamp=data["timestamp"],
            description=data["description"],
            backup_type=BackupType(data["backup_type"]),
            status=BackupStatus(data.get("status", "created")),
            file_count=data.get("file_count", 0),
            total_size=data.get("total_size", 0),
            checksum=data.get("checksum", ""),
            metadata=data.get("metadata", {}),
            files=data.get("files", [])
        )


class BackupManager:
    """Gestionnaire de backup et versioning pour les projets"""
    
    def __init__(
        self,
        project_root: Path,
        backup_dir: Optional[Path] = None,
        max_snapshots: int = 50,
        max_size_mb: int = 1000,
        cleanup_days: int = 30,
        auto_backup: bool = True
    ):
        self.project_root = Path(project_root).resolve()
        self.backup_dir = backup_dir or (self.project_root / ".codeai" / "backups")
        self.max_snapshots = max_snapshots
        self.max_size_mb = max_size_mb
        self.cleanup_days = cleanup_days
        self.auto_backup = auto_backup
        
        # Configuration des patterns à exclure par défaut
        self.exclude_patterns = {
            ".git/*", ".svn/*", ".hg/*",
            "__pycache__/*", "*.pyc", "*.pyo",
            "node_modules/*", "dist/*", "build/*",
            ".env", ".env.local", ".env.production",
            "*.log", "*.tmp", "*.cache",
            ".DS_Store", "Thumbs.db",
            ".codeai/*",  # Exclure nos propres backups
            "*.min.js", "*.min.css"
        }
        
        # Base de données pour les métadonnées
        self.db_path = self.backup_dir / "snapshots.db"
        
        # Lock pour les opérations thread-safe
        self._lock = threading.Lock()
        
        # Initialiser le système
        self._initialize()
    
    def _initialize(self):
        """Initialise le système de backup"""
        # Créer les répertoires nécessaires
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        (self.backup_dir / "snapshots").mkdir(exist_ok=True)
        (self.backup_dir / "temp").mkdir(exist_ok=True)
        
        # Initialiser la base de données
        self._init_database()
    
    def _init_database(self):
        """Initialise la base de données SQLite"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS snapshots (
                    id TEXT PRIMARY KEY,
                    timestamp REAL NOT NULL,
                    description TEXT NOT NULL,
                    backup_type TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'created',
                    file_count INTEGER DEFAULT 0,
                    total_size INTEGER DEFAULT 0,
                    checksum TEXT,
                    metadata TEXT,
                    files TEXT,
                    created_at REAL DEFAULT (julianday('now'))
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS file_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    modified_time REAL NOT NULL,
                    FOREIGN KEY (snapshot_id) REFERENCES snapshots (id)
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_snapshots_timestamp 
                ON snapshots (timestamp)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_file_versions_snapshot 
                ON file_versions (snapshot_id)
            """)
            
            conn.commit()
    
    def create_snapshot(self, description: str, backup_type: BackupType = BackupType.MANUAL) -> str:
        """Crée un nouveau snapshot du projet"""
        with self._lock:
            snapshot_id = self._generate_snapshot_id()
            timestamp = datetime.now().timestamp()
            
            # Créer le répertoire du snapshot
            snapshot_dir = self.backup_dir / "snapshots" / snapshot_id
            snapshot_dir.mkdir(parents=True, exist_ok=True)
            
            # Scanner et copier les fichiers
            files_info = self._scan_and_backup_files(snapshot_dir)
            
            # Calculer le checksum du snapshot
            checksum = self._calculate_snapshot_checksum(files_info)
            
            # Créer l'objet snapshot
            snapshot = Snapshot(
                id=snapshot_id,
                timestamp=timestamp,
                description=description,
                backup_type=backup_type,
                file_count=len(files_info),
                total_size=sum(info["size"] for info in files_info.values()),
                checksum=checksum,
                files=list(files_info.keys()),
                metadata={
                    "project_root": str(self.project_root),
                    "created_by": "backup_manager",
                    "version": "1.0.0"
                }
            )
            
            # Sauvegarder dans la base de données
            self._save_snapshot_to_db(snapshot, files_info)
            
            # Sauvegarder les métadonnées JSON
            metadata_file = snapshot_dir / "metadata.json"
            metadata_file.write_text(json.dumps(snapshot.to_dict(), indent=2))
            
            # Nettoyage automatique si nécessaire
            if self.auto_backup:
                self._cleanup_old_snapshots()
            
            return snapshot_id
    
    def _generate_snapshot_id(self) -> str:
        """Génère un ID unique pour le snapshot"""
        timestamp = datetime.now()
        base_id = timestamp.strftime("snap_%Y%m%d_%H%M%S")
        
        # Ajouter un suffixe si l'ID existe déjà
        counter = 1
        snapshot_id = base_id
        
        while (self.backup_dir / "snapshots" / snapshot_id).exists():
            snapshot_id = f"{base_id}_{counter:03d}"
            counter += 1
        
        return snapshot_id
    
    def _scan_and_backup_files(self, snapshot_dir: Path) -> Dict[str, Dict[str, Any]]:
        """Scanne et sauvegarde les fichiers du projet"""
        files_info = {}
        
        for file_path in self._get_project_files():
            try:
                # Calculer le hash du fichier
                content = file_path.read_bytes()
                file_hash = hashlib.md5(content).hexdigest()
                
                # Informations du fichier
                stat = file_path.stat()
                rel_path = file_path.relative_to(self.project_root)
                
                files_info[str(rel_path)] = {
                    "hash": file_hash,
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                    "full_path": str(file_path)
                }
                
                # Copier le fichier dans le snapshot
                backup_file_path = snapshot_dir / rel_path
                backup_file_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Compression pour économiser l'espace
                if file_path.suffix in ['.txt', '.py', '.js', '.ts', '.html', '.css', '.json', '.xml', '.yml', '.yaml']:
                    # Compresser les fichiers texte
                    with gzip.open(f"{backup_file_path}.gz", 'wb') as gz_file:
                        gz_file.write(content)
                else:
                    # Copier les fichiers binaires tels quels
                    shutil.copy2(file_path, backup_file_path)
                
            except Exception as e:
                print(f"Erreur lors de la sauvegarde de {file_path}: {e}")
                continue
        
        return files_info
    
    def _get_project_files(self) -> List[Path]:
        """Obtient la liste des fichiers du projet à sauvegarder"""
        files = []
        
        def should_exclude(file_path: Path) -> bool:
            rel_path = file_path.relative_to(self.project_root)
            for pattern in self.exclude_patterns:
                if rel_path.match(pattern) or any(part.startswith('.') and part != '.' for part in rel_path.parts):
                    return True
            return False
        
        for file_path in self.project_root.rglob("*"):
            if file_path.is_file() and not should_exclude(file_path):
                files.append(file_path)
        
        return files
    
    def _calculate_snapshot_checksum(self, files_info: Dict[str, Dict[str, Any]]) -> str:
        """Calcule le checksum d'un snapshot"""
        # Créer une signature basée sur tous les hashs de fichiers
        all_hashes = []
        for file_path, info in sorted(files_info.items()):
            all_hashes.append(f"{file_path}:{info['hash']}")
        
        combined = "\n".join(all_hashes)
        return hashlib.sha256(combined.encode()).hexdigest()[:16]
    
    def _save_snapshot_to_db(self, snapshot: Snapshot, files_info: Dict[str, Dict[str, Any]]):
        """Sauvegarde le snapshot dans la base de données"""
        with sqlite3.connect(self.db_path) as conn:
            # Sauvegarder le snapshot
            conn.execute("""
                INSERT INTO snapshots 
                (id, timestamp, description, backup_type, status, file_count, total_size, checksum, metadata, files)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                snapshot.id,
                snapshot.timestamp,
                snapshot.description,
                snapshot.backup_type.value,
                snapshot.status.value,
                snapshot.file_count,
                snapshot.total_size,
                snapshot.checksum,
                json.dumps(snapshot.metadata),
                json.dumps(snapshot.files)
            ))
            
            # Sauvegarder les informations des fichiers
            for file_path, info in files_info.items():
                conn.execute("""
                    INSERT INTO file_versions 
                    (snapshot_id, file_path, file_hash, file_size, modified_time)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    snapshot.id,
                    file_path,
                    info["hash"],
                    info["size"],
                    info["modified"]
                ))
            
            conn.commit()
    
    def list_snapshots(self, limit: Optional[int] = None) -> List[Snapshot]:
        """Liste tous les snapshots disponibles"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
                SELECT id, timestamp, description, backup_type, status, 
                       file_count, total_size, checksum, metadata, files
                FROM snapshots 
                ORDER BY timestamp DESC
            """
            
            if limit:
                query += f" LIMIT {limit}"
            
            cursor = conn.execute(query)
            snapshots = []
            
            for row in cursor:
                snapshot_data = {
                    "id": row[0],
                    "timestamp": row[1],
                    "description": row[2],
                    "backup_type": row[3],
                    "status": row[4],
                    "file_count": row[5],
                    "total_size": row[6],
                    "checksum": row[7],
                    "metadata": json.loads(row[8]) if row[8] else {},
                    "files": json.loads(row[9]) if row[9] else []
                }
                snapshots.append(Snapshot.from_dict(snapshot_data))
        
        return snapshots
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Snapshot]:
        """Obtient un snapshot spécifique"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT id, timestamp, description, backup_type, status, 
                       file_count, total_size, checksum, metadata, files
                FROM snapshots 
                WHERE id = ?
            """, (snapshot_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            snapshot_data = {
                "id": row[0],
                "timestamp": row[1],
                "description": row[2],
                "backup_type": row[3],
                "status": row[4],
                "file_count": row[5],
                "total_size": row[6],
                "checksum": row[7],
                "metadata": json.loads(row[8]) if row[8] else {},
                "files": json.loads(row[9]) if row[9] else []
            }
            
            return Snapshot.from_dict(snapshot_data)
    
    def rollback_to_snapshot(self, snapshot_id: str) -> bool:
        """Restaure le projet à partir d'un snapshot"""
        with self._lock:
            snapshot = self.get_snapshot(snapshot_id)
            if not snapshot:
                raise ValueError(f"Snapshot {snapshot_id} introuvable")
            
            snapshot_dir = self.backup_dir / "snapshots" / snapshot_id
            if not snapshot_dir.exists():
                raise FileNotFoundError(f"Répertoire du snapshot {snapshot_id} introuvable")
            
            # Créer un backup automatique avant la restauration
            auto_backup_id = self.create_snapshot(
                f"Auto backup before rollback to {snapshot_id}",
                BackupType.AUTO
            )
            
            try:
                # Restaurer tous les fichiers
                for file_rel_path in snapshot.files:
                    self._restore_file(snapshot_dir, file_rel_path)
                
                # Nettoyer les fichiers qui n'existaient pas dans le snapshot
                self._cleanup_extra_files(set(snapshot.files))
                
                return True
                
            except Exception as e:
                # En cas d'erreur, restaurer le backup automatique
                print(f"Erreur pendant la restauration: {e}")
                print(f"Restauration du backup automatique {auto_backup_id}")
                return self.rollback_to_snapshot(auto_backup_id)
    
    def rollback_file(self, file_path: str, snapshot_id: str) -> bool:
        """Restaure un fichier spécifique depuis un snapshot"""
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            raise ValueError(f"Snapshot {snapshot_id} introuvable")
        
        if file_path not in snapshot.files:
            raise ValueError(f"Fichier {file_path} introuvable dans le snapshot {snapshot_id}")
        
        snapshot_dir = self.backup_dir / "snapshots" / snapshot_id
        return self._restore_file(snapshot_dir, file_path)
    
    def _restore_file(self, snapshot_dir: Path, file_rel_path: str) -> bool:
        """Restaure un fichier depuis un snapshot"""
        try:
            backup_file_path = snapshot_dir / file_rel_path
            backup_file_gz = Path(f"{backup_file_path}.gz")
            target_file_path = self.project_root / file_rel_path
            
            # Créer le répertoire parent si nécessaire
            target_file_path.parent.mkdir(parents=True, exist_ok=True)
            
            if backup_file_gz.exists():
                # Décompresser le fichier
                with gzip.open(backup_file_gz, 'rb') as gz_file:
                    content = gz_file.read()
                target_file_path.write_bytes(content)
            elif backup_file_path.exists():
                # Copier le fichier non compressé
                shutil.copy2(backup_file_path, target_file_path)
            else:
                print(f"Fichier de backup introuvable: {backup_file_path}")
                return False
            
            return True
            
        except Exception as e:
            print(f"Erreur lors de la restauration de {file_rel_path}: {e}")
            return False
    
    def _cleanup_extra_files(self, snapshot_files: Set[str]):
        """Nettoie les fichiers qui n'existaient pas dans le snapshot"""
        current_files = set(
            str(f.relative_to(self.project_root))
            for f in self._get_project_files()
        )
        
        extra_files = current_files - snapshot_files
        
        for file_rel_path in extra_files:
            file_path = self.project_root / file_rel_path
            try:
                if file_path.exists():
                    file_path.unlink()
                    print(f"Fichier supprimé: {file_path}")
            except Exception as e:
                print(f"Erreur lors de la suppression de {file_path}: {e}")
    
    def delete_snapshot(self, snapshot_id: str) -> bool:
        """Supprime un snapshot"""
        with self._lock:
            snapshot = self.get_snapshot(snapshot_id)
            if not snapshot:
                return False
            
            # Supprimer le répertoire du snapshot
            snapshot_dir = self.backup_dir / "snapshots" / snapshot_id
            if snapshot_dir.exists():
                shutil.rmtree(snapshot_dir)
            
            # Supprimer de la base de données
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM file_versions WHERE snapshot_id = ?", (snapshot_id,))
                conn.execute("DELETE FROM snapshots WHERE id = ?", (snapshot_id,))
                conn.commit()
            
            return True
    
    def _cleanup_old_snapshots(self):
        """Nettoie les anciens snapshots selon les règles configurées"""
        snapshots = self.list_snapshots()
        
        # Supprimer les snapshots trop anciens
        cutoff_time = datetime.now() - timedelta(days=self.cleanup_days)
        
        snapshots_to_delete = []
        
        # Règles de nettoyage :
        # 1. Supprimer les snapshots automatiques trop anciens
        # 2. Garder au maximum max_snapshots
        # 3. Respecter la limite de taille
        
        auto_snapshots = [s for s in snapshots if s.backup_type == BackupType.AUTO]
        manual_snapshots = [s for s in snapshots if s.backup_type == BackupType.MANUAL]
        
        # Supprimer les backups automatiques anciens
        for snapshot in auto_snapshots:
            if snapshot.datetime < cutoff_time:
                snapshots_to_delete.append(snapshot.id)
        
        # Limiter le nombre total de snapshots
        all_snapshots = sorted(snapshots, key=lambda s: s.timestamp, reverse=True)
        if len(all_snapshots) > self.max_snapshots:
            excess_snapshots = all_snapshots[self.max_snapshots:]
            for snapshot in excess_snapshots:
                if snapshot.backup_type == BackupType.AUTO:  # Ne supprimer que les auto
                    snapshots_to_delete.append(snapshot.id)
        
        # Supprimer les snapshots marqués
        for snapshot_id in set(snapshots_to_delete):
            self.delete_snapshot(snapshot_id)
    
    def get_storage_info(self) -> Dict[str, Any]:
        """Obtient des informations sur l'utilisation du stockage"""
        snapshots = self.list_snapshots()
        
        total_size = 0
        snapshot_count_by_type = {}
        
        for snapshot in snapshots:
            total_size += snapshot.total_size
            backup_type = snapshot.backup_type.value
            snapshot_count_by_type[backup_type] = snapshot_count_by_type.get(backup_type, 0) + 1
        
        # Taille du répertoire de backup
        backup_dir_size = sum(
            f.stat().st_size for f in self.backup_dir.rglob('*') if f.is_file()
        )
        
        return {
            "total_snapshots": len(snapshots),
            "snapshots_by_type": snapshot_count_by_type,
            "total_project_size_mb": round(total_size / (1024 * 1024), 2),
            "backup_dir_size_mb": round(backup_dir_size / (1024 * 1024), 2),
            "backup_dir_path": str(self.backup_dir),
            "max_snapshots": self.max_snapshots,
            "cleanup_days": self.cleanup_days
        }
    
    def verify_snapshot(self, snapshot_id: str) -> Dict[str, Any]:
        """Vérifie l'intégrité d'un snapshot"""
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            return {"valid": False, "error": "Snapshot introuvable"}
        
        snapshot_dir = self.backup_dir / "snapshots" / snapshot_id
        if not snapshot_dir.exists():
            return {"valid": False, "error": "Répertoire du snapshot introuvable"}
        
        verification = {
            "valid": True,
            "snapshot_id": snapshot_id,
            "checked_files": 0,
            "missing_files": [],
            "corrupted_files": [],
            "extra_files": []
        }
        
        # Vérifier tous les fichiers du snapshot
        for file_rel_path in snapshot.files:
            backup_file = snapshot_dir / file_rel_path
            backup_file_gz = Path(f"{backup_file}.gz")
            
            verification["checked_files"] += 1
            
            if not backup_file.exists() and not backup_file_gz.exists():
                verification["missing_files"].append(file_rel_path)
                verification["valid"] = False
        
        # Vérifier les fichiers supplémentaires
        for file_path in snapshot_dir.rglob("*"):
            if file_path.is_file() and file_path.name != "metadata.json":
                rel_path = file_path.relative_to(snapshot_dir)
                expected_path = str(rel_path).replace('.gz', '')
                
                if expected_path not in snapshot.files:
                    verification["extra_files"].append(str(rel_path))
        
        return verification
    
    @contextmanager
    def auto_backup_context(self, description: str):
        """Context manager pour créer un backup automatique avant une opération"""
        backup_id = None
        try:
            if self.auto_backup:
                backup_id = self.create_snapshot(f"Auto: {description}", BackupType.AUTO)
            yield backup_id
        except Exception as e:
            if backup_id:
                print(f"Erreur détectée, restauration du backup {backup_id}")
                self.rollback_to_snapshot(backup_id)
            raise e