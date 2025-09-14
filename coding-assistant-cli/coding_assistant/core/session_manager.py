"""
Gestionnaire de sessions pour l'assistant de codage
"""
import json
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
import sqlite3
import threading
from contextlib import contextmanager

# Import du système de base
import sys
sys.path.append(str(Path(__file__).parent.parent.parent.parent))

from core.agent import AIAgent, ConversationMessage, ConversationRole


class SessionStatus(str, Enum):
    """Status d'une session"""
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


@dataclass
class CodingSession:
    """Représente une session de codage"""
    id: str
    name: str
    project_path: str
    created_at: datetime
    updated_at: datetime
    status: SessionStatus = SessionStatus.ACTIVE
    description: str = ""
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Statistiques de la session
    files_modified: int = 0
    lines_added: int = 0
    lines_deleted: int = 0
    commands_executed: int = 0
    tools_used: Set[str] = field(default_factory=set)
    
    # État de l'agent
    agent_config: Dict[str, Any] = field(default_factory=dict)
    conversation_messages: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit la session en dictionnaire"""
        data = asdict(self)
        data["created_at"] = self.created_at.isoformat()
        data["updated_at"] = self.updated_at.isoformat()
        data["status"] = self.status.value
        data["tools_used"] = list(self.tools_used)
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CodingSession":
        """Crée une session depuis un dictionnaire"""
        data = data.copy()
        data["created_at"] = datetime.fromisoformat(data["created_at"])
        data["updated_at"] = datetime.fromisoformat(data["updated_at"])
        data["status"] = SessionStatus(data["status"])
        data["tools_used"] = set(data.get("tools_used", []))
        return cls(**data)


@dataclass
class SessionContext:
    """Contexte d'une session active"""
    session: CodingSession
    agent: AIAgent
    working_directory: Path
    temp_files: List[Path] = field(default_factory=list)
    active_tasks: List[str] = field(default_factory=list)
    
    def cleanup(self):
        """Nettoie les ressources temporaires de la session"""
        for temp_file in self.temp_files:
            if temp_file.exists():
                try:
                    if temp_file.is_file():
                        temp_file.unlink()
                    else:
                        import shutil
                        shutil.rmtree(temp_file)
                except Exception as e:
                    print(f"Erreur lors du nettoyage de {temp_file}: {e}")


class SessionManager:
    """Gestionnaire des sessions de codage"""
    
    def __init__(
        self,
        sessions_dir: Optional[Path] = None,
        max_sessions: int = 100,
        auto_save_interval: int = 300,  # 5 minutes
        session_timeout_hours: int = 24
    ):
        self.sessions_dir = sessions_dir or Path.home() / ".codeai" / "sessions"
        self.max_sessions = max_sessions
        self.auto_save_interval = auto_save_interval
        self.session_timeout_hours = session_timeout_hours
        
        # Sessions actives en mémoire
        self.active_sessions: Dict[str, SessionContext] = {}
        self.current_session_id: Optional[str] = None
        
        # Base de données pour persistance
        self.db_path = self.sessions_dir / "sessions.db"
        
        # Lock pour thread safety
        self._lock = threading.Lock()
        
        # Initialiser
        self._initialize()
    
    def _initialize(self):
        """Initialise le gestionnaire de sessions"""
        # Créer les répertoires
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        (self.sessions_dir / "conversations").mkdir(exist_ok=True)
        (self.sessions_dir / "temp").mkdir(exist_ok=True)
        
        # Initialiser la base de données
        self._init_database()
        
        # Nettoyer les sessions expirées
        self._cleanup_expired_sessions()
    
    def _init_database(self):
        """Initialise la base de données des sessions"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    project_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    description TEXT,
                    tags TEXT,
                    metadata TEXT,
                    files_modified INTEGER DEFAULT 0,
                    lines_added INTEGER DEFAULT 0,
                    lines_deleted INTEGER DEFAULT 0,
                    commands_executed INTEGER DEFAULT 0,
                    tools_used TEXT,
                    agent_config TEXT,
                    conversation_messages INTEGER DEFAULT 0
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS session_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    event_data TEXT,
                    FOREIGN KEY (session_id) REFERENCES sessions (id)
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_updated 
                ON sessions (updated_at)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_session_events_session 
                ON session_events (session_id)
            """)
            
            conn.commit()
    
    def create_session(
        self,
        name: str,
        project_path: str,
        description: str = "",
        tags: Optional[List[str]] = None,
        agent_config: Optional[Dict[str, Any]] = None
    ) -> str:
        """Crée une nouvelle session de codage"""
        with self._lock:
            session_id = str(uuid.uuid4())
            now = datetime.now()
            
            # Créer la session
            session = CodingSession(
                id=session_id,
                name=name,
                project_path=project_path,
                created_at=now,
                updated_at=now,
                description=description,
                tags=tags or [],
                agent_config=agent_config or {}
            )
            
            # Sauvegarder en base
            self._save_session_to_db(session)
            
            # Créer le répertoire de la session
            session_dir = self.sessions_dir / session_id
            session_dir.mkdir(exist_ok=True)
            
            # Sauvegarder les métadonnées
            metadata_file = session_dir / "metadata.json"
            metadata_file.write_text(json.dumps(session.to_dict(), indent=2))
            
            # Logger l'événement
            self._log_session_event(session_id, "session_created", {
                "name": name,
                "project_path": project_path
            })
            
            return session_id
    
    def load_session(self, session_id: str) -> Optional[SessionContext]:
        """Charge une session en mémoire"""
        with self._lock:
            # Vérifier si déjà en mémoire
            if session_id in self.active_sessions:
                return self.active_sessions[session_id]
            
            # Charger depuis la base de données
            session = self._load_session_from_db(session_id)
            if not session:
                return None
            
            # Créer l'agent pour cette session
            agent_config = session.agent_config or {}
            agent = AIAgent(
                name=f"coding_assistant_{session_id[:8]}",
                description="Assistant de codage pour session active",
                model=agent_config.get("model", "gpt-4.1-mini"),
                temperature=agent_config.get("temperature", 0.7),
                tools=agent_config.get("tools", ["file_operations", "code_analysis", "project_context"])
            )
            
            # Charger l'historique de conversation si disponible
            self._load_conversation_history(session_id, agent)
            
            # Créer le contexte de session
            context = SessionContext(
                session=session,
                agent=agent,
                working_directory=Path(session.project_path)
            )
            
            # Ajouter aux sessions actives
            self.active_sessions[session_id] = context
            
            # Logger l'événement
            self._log_session_event(session_id, "session_loaded", {})
            
            return context
    
    def get_current_session(self) -> Optional[SessionContext]:
        """Obtient la session actuellement active"""
        if not self.current_session_id:
            return None
        return self.active_sessions.get(self.current_session_id)
    
    def set_current_session(self, session_id: str) -> bool:
        """Définit la session courante"""
        if session_id not in self.active_sessions:
            context = self.load_session(session_id)
            if not context:
                return False
        
        self.current_session_id = session_id
        return True
    
    def save_session(self, session_id: str):
        """Sauvegarde une session"""
        with self._lock:
            if session_id not in self.active_sessions:
                return
            
            context = self.active_sessions[session_id]
            context.session.updated_at = datetime.now()
            
            # Sauvegarder en base
            self._save_session_to_db(context.session)
            
            # Sauvegarder la conversation
            self._save_conversation_history(session_id, context.agent)
            
            # Sauvegarder les métadonnées
            session_dir = self.sessions_dir / session_id
            metadata_file = session_dir / "metadata.json"
            metadata_file.write_text(json.dumps(context.session.to_dict(), indent=2))
    
    def close_session(self, session_id: str, save: bool = True):
        """Ferme une session"""
        with self._lock:
            if session_id not in self.active_sessions:
                return
            
            context = self.active_sessions[session_id]
            
            if save:
                context.session.status = SessionStatus.COMPLETED
                self.save_session(session_id)
            
            # Nettoyer les ressources temporaires
            context.cleanup()
            
            # Retirer des sessions actives
            del self.active_sessions[session_id]
            
            if self.current_session_id == session_id:
                self.current_session_id = None
            
            # Logger l'événement
            self._log_session_event(session_id, "session_closed", {"saved": save})
    
    def list_sessions(
        self,
        status: Optional[SessionStatus] = None,
        project_path: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[CodingSession]:
        """Liste les sessions selon des critères"""
        with sqlite3.connect(self.db_path) as conn:
            query = """
                SELECT id, name, project_path, created_at, updated_at, status, 
                       description, tags, metadata, files_modified, lines_added, 
                       lines_deleted, commands_executed, tools_used, agent_config, 
                       conversation_messages
                FROM sessions
                WHERE 1=1
            """
            params = []
            
            if status:
                query += " AND status = ?"
                params.append(status.value)
            
            if project_path:
                query += " AND project_path = ?"
                params.append(project_path)
            
            query += " ORDER BY updated_at DESC"
            
            if limit:
                query += f" LIMIT {limit}"
            
            cursor = conn.execute(query, params)
            sessions = []
            
            for row in cursor:
                session_data = {
                    "id": row[0],
                    "name": row[1],
                    "project_path": row[2],
                    "created_at": row[3],
                    "updated_at": row[4],
                    "status": row[5],
                    "description": row[6] or "",
                    "tags": json.loads(row[7]) if row[7] else [],
                    "metadata": json.loads(row[8]) if row[8] else {},
                    "files_modified": row[9] or 0,
                    "lines_added": row[10] or 0,
                    "lines_deleted": row[11] or 0,
                    "commands_executed": row[12] or 0,
                    "tools_used": json.loads(row[13]) if row[13] else [],
                    "agent_config": json.loads(row[14]) if row[14] else {},
                    "conversation_messages": row[15] or 0
                }
                sessions.append(CodingSession.from_dict(session_data))
            
            return sessions
    
    def delete_session(self, session_id: str, cleanup_files: bool = True) -> bool:
        """Supprime une session"""
        with self._lock:
            # Fermer la session si elle est active
            if session_id in self.active_sessions:
                self.close_session(session_id, save=False)
            
            # Supprimer de la base de données
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM session_events WHERE session_id = ?", (session_id,))
                conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
                conn.commit()
            
            # Supprimer les fichiers si demandé
            if cleanup_files:
                session_dir = self.sessions_dir / session_id
                if session_dir.exists():
                    import shutil
                    shutil.rmtree(session_dir)
            
            return True
    
    def get_session_statistics(self, session_id: str) -> Dict[str, Any]:
        """Obtient les statistiques d'une session"""
        session = self._load_session_from_db(session_id)
        if not session:
            return {}
        
        # Calculer la durée
        duration = session.updated_at - session.created_at
        
        # Obtenir les événements de la session
        events = self._get_session_events(session_id)
        
        return {
            "session_id": session_id,
            "name": session.name,
            "duration_hours": duration.total_seconds() / 3600,
            "files_modified": session.files_modified,
            "lines_added": session.lines_added,
            "lines_deleted": session.lines_deleted,
            "commands_executed": session.commands_executed,
            "tools_used": list(session.tools_used),
            "conversation_messages": session.conversation_messages,
            "events_count": len(events),
            "status": session.status.value,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat()
        }
    
    def update_session_stats(
        self,
        session_id: str,
        files_modified: int = 0,
        lines_added: int = 0,
        lines_deleted: int = 0,
        commands_executed: int = 0,
        tools_used: Optional[List[str]] = None
    ):
        """Met à jour les statistiques d'une session"""
        if session_id in self.active_sessions:
            context = self.active_sessions[session_id]
            session = context.session
            
            session.files_modified += files_modified
            session.lines_added += lines_added
            session.lines_deleted += lines_deleted
            session.commands_executed += commands_executed
            
            if tools_used:
                session.tools_used.update(tools_used)
            
            session.conversation_messages = len(context.agent.conversation.messages)
    
    def _save_session_to_db(self, session: CodingSession):
        """Sauvegarde une session dans la base de données"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO sessions
                (id, name, project_path, created_at, updated_at, status, description, 
                 tags, metadata, files_modified, lines_added, lines_deleted, 
                 commands_executed, tools_used, agent_config, conversation_messages)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session.id,
                session.name,
                session.project_path,
                session.created_at.isoformat(),
                session.updated_at.isoformat(),
                session.status.value,
                session.description,
                json.dumps(session.tags),
                json.dumps(session.metadata),
                session.files_modified,
                session.lines_added,
                session.lines_deleted,
                session.commands_executed,
                json.dumps(list(session.tools_used)),
                json.dumps(session.agent_config),
                session.conversation_messages
            ))
            conn.commit()
    
    def _load_session_from_db(self, session_id: str) -> Optional[CodingSession]:
        """Charge une session depuis la base de données"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT id, name, project_path, created_at, updated_at, status, 
                       description, tags, metadata, files_modified, lines_added, 
                       lines_deleted, commands_executed, tools_used, agent_config, 
                       conversation_messages
                FROM sessions WHERE id = ?
            """, (session_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            session_data = {
                "id": row[0],
                "name": row[1],
                "project_path": row[2],
                "created_at": row[3],
                "updated_at": row[4],
                "status": row[5],
                "description": row[6] or "",
                "tags": json.loads(row[7]) if row[7] else [],
                "metadata": json.loads(row[8]) if row[8] else {},
                "files_modified": row[9] or 0,
                "lines_added": row[10] or 0,
                "lines_deleted": row[11] or 0,
                "commands_executed": row[12] or 0,
                "tools_used": json.loads(row[13]) if row[13] else [],
                "agent_config": json.loads(row[14]) if row[14] else {},
                "conversation_messages": row[15] or 0
            }
            
            return CodingSession.from_dict(session_data)
    
    def _save_conversation_history(self, session_id: str, agent: AIAgent):
        """Sauvegarde l'historique de conversation"""
        conversation_file = self.sessions_dir / session_id / "conversation.json"
        conversation_file.parent.mkdir(exist_ok=True)
        
        conversation_data = agent.conversation.export_conversation()
        conversation_file.write_text(json.dumps(conversation_data, indent=2))
    
    def _load_conversation_history(self, session_id: str, agent: AIAgent):
        """Charge l'historique de conversation"""
        conversation_file = self.sessions_dir / session_id / "conversation.json"
        
        if conversation_file.exists():
            try:
                conversation_data = json.loads(conversation_file.read_text())
                agent.conversation.import_conversation(conversation_data)
            except Exception as e:
                print(f"Erreur lors du chargement de la conversation: {e}")
    
    def _log_session_event(self, session_id: str, event_type: str, event_data: Dict[str, Any]):
        """Logger un événement de session"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO session_events (session_id, timestamp, event_type, event_data)
                VALUES (?, ?, ?, ?)
            """, (
                session_id,
                datetime.now().isoformat(),
                event_type,
                json.dumps(event_data)
            ))
            conn.commit()
    
    def _get_session_events(self, session_id: str) -> List[Dict[str, Any]]:
        """Obtient les événements d'une session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT timestamp, event_type, event_data
                FROM session_events
                WHERE session_id = ?
                ORDER BY timestamp
            """, (session_id,))
            
            return [
                {
                    "timestamp": row[0],
                    "event_type": row[1],
                    "event_data": json.loads(row[2]) if row[2] else {}
                }
                for row in cursor
            ]
    
    def _cleanup_expired_sessions(self):
        """Nettoie les sessions expirées"""
        cutoff_time = datetime.now() - timedelta(hours=self.session_timeout_hours)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT id FROM sessions 
                WHERE updated_at < ? AND status = 'active'
            """, (cutoff_time.isoformat(),))
            
            expired_sessions = [row[0] for row in cursor]
            
            for session_id in expired_sessions:
                # Marquer comme expirée
                conn.execute("""
                    UPDATE sessions SET status = 'archived' 
                    WHERE id = ?
                """, (session_id,))
            
            conn.commit()
    
    @contextmanager
    def session_context(self, session_id: str):
        """Context manager pour travailler avec une session"""
        context = self.load_session(session_id)
        if not context:
            raise ValueError(f"Session {session_id} introuvable")
        
        old_current = self.current_session_id
        self.current_session_id = session_id
        
        try:
            yield context
        finally:
            self.save_session(session_id)
            self.current_session_id = old_current
    
    def get_global_statistics(self) -> Dict[str, Any]:
        """Obtient les statistiques globales des sessions"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT 
                    COUNT(*) as total_sessions,
                    COUNT(CASE WHEN status = 'active' THEN 1 END) as active_sessions,
                    COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_sessions,
                    SUM(files_modified) as total_files_modified,
                    SUM(lines_added) as total_lines_added,
                    SUM(lines_deleted) as total_lines_deleted,
                    SUM(commands_executed) as total_commands_executed,
                    AVG(conversation_messages) as avg_conversation_length
                FROM sessions
            """)
            
            row = cursor.fetchone()
            
            return {
                "total_sessions": row[0] or 0,
                "active_sessions": row[1] or 0,
                "completed_sessions": row[2] or 0,
                "total_files_modified": row[3] or 0,
                "total_lines_added": row[4] or 0,
                "total_lines_deleted": row[5] or 0,
                "total_commands_executed": row[6] or 0,
                "avg_conversation_length": round(row[7] or 0, 1),
                "sessions_dir": str(self.sessions_dir)
            }