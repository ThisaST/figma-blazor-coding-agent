"""History tracking and rollback functionality for agent orchestrator."""

import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field, asdict
from loguru import logger

from figma_to_blazor_agent.generation.generator import GeneratedCode, CodeGenerationMode


@dataclass
class GenerationHistoryEntry:
    """Represents a single generation in history."""
    timestamp: datetime
    component_name: str
    file_paths: List[str]
    generation_mode: CodeGenerationMode
    llm_metadata: Dict[str, Any]
    backup_paths: List[str] = field(default_factory=list)
    notes: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "componentName": self.component_name,
            "filePaths": self.file_paths,
            "generationMode": self.generation_mode.value,
            "llmMetadata": self.llm_metadata,
            "backupPaths": self.backup_paths,
            "notes": self.notes
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GenerationHistoryEntry":
        """Create from dictionary."""
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]),
            component_name=data["componentName"],
            file_paths=data["filePaths"],
            generation_mode=CodeGenerationMode(data["generationMode"]),
            llm_metadata=data["llmMetadata"],
            backup_paths=data.get("backupPaths", []),
            notes=data.get("notes")
        )


@dataclass
class GenerationSession:
    """Represents a complete generation session."""
    session_id: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    entries: List[GenerationHistoryEntry] = field(default_factory=list)
    execution_mode: str = "full"
    success: bool = True
    notes: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "sessionId": self.session_id,
            "startedAt": self.started_at.isoformat(),
            "completedAt": self.completed_at.isoformat() if self.completed_at else None,
            "entries": [e.to_dict() for e in self.entries],
            "executionMode": self.execution_mode,
            "success": self.success,
            "notes": self.notes
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GenerationSession":
        """Create from dictionary."""
        return cls(
            session_id=data["sessionId"],
            started_at=datetime.fromisoformat(data["startedAt"]),
            completed_at=datetime.fromisoformat(data["completedAt"]) if data.get("completedAt") else None,
            entries=[GenerationHistoryEntry.from_dict(e) for e in data.get("entries", [])],
            execution_mode=data.get("executionMode", "full"),
            success=data.get("success", True),
            notes=data.get("notes")
        )


class HistoryManager:
    """Manages generation history and rollback functionality."""
    
    def __init__(self, history_dir: str = ".agent_history"):
        """
        Initialize history manager.
        
        Args:
            history_dir: Directory to store history files
        """
        self.history_dir = Path(history_dir)
        self.history_dir.mkdir(exist_ok=True)
        
        self.sessions_file = self.history_dir / "sessions.json"
        self.current_session: Optional[GenerationSession] = None
        
        logger.info(f"HistoryManager initialized with directory: {history_dir}")
    
    def start_session(
        self,
        execution_mode: str = "full",
        notes: Optional[str] = None
    ) -> GenerationSession:
        """
        Start a new generation session.
        
        Args:
            execution_mode: Execution mode for this session
            notes: Optional notes about the session
            
        Returns:
            GenerationSession
        """
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.current_session = GenerationSession(
            session_id=session_id,
            started_at=datetime.now(),
            execution_mode=execution_mode,
            notes=notes
        )
        
        logger.info(f"Started generation session: {session_id}")
        
        return self.current_session
    
    def end_session(self, success: bool = True) -> None:
        """
        End the current generation session.
        
        Args:
            success: Whether the session completed successfully
        """
        if not self.current_session:
            logger.warning("No active session to end")
            return
        
        self.current_session.completed_at = datetime.now()
        self.current_session.success = success
        
        # Save session to history
        self._save_session(self.current_session)
        
        logger.info(
            f"Ended generation session: {self.current_session.session_id} "
            f"(success={success}, entries={len(self.current_session.entries)})"
        )
        
        self.current_session = None
    
    def record_generation(
        self,
        generated_code: GeneratedCode,
        file_paths: List[str],
        backup_paths: Optional[List[str]] = None,
        notes: Optional[str] = None
    ) -> None:
        """
        Record a component generation in history.
        
        Args:
            generated_code: Generated code
            file_paths: List of file paths that were written
            backup_paths: Optional list of backup file paths
            notes: Optional notes about this generation
        """
        if not self.current_session:
            logger.warning("No active session, cannot record generation")
            return
        
        entry = GenerationHistoryEntry(
            timestamp=datetime.now(),
            component_name=generated_code.component_name,
            file_paths=file_paths,
            generation_mode=generated_code.mode,
            llm_metadata=generated_code.llm_metadata,
            backup_paths=backup_paths or [],
            notes=notes
        )
        
        self.current_session.entries.append(entry)
        
        logger.debug(f"Recorded generation: {generated_code.component_name}")
    
    def rollback_component(
        self,
        component_name: str,
        session_id: Optional[str] = None
    ) -> bool:
        """
        Rollback a specific component to its previous state.
        
        Args:
            component_name: Name of component to rollback
            session_id: Optional session ID (defaults to current session)
            
        Returns:
            True if rollback successful, False otherwise
        """
        # Find the session
        if session_id:
            session = self._load_session(session_id)
            if not session:
                logger.error(f"Session not found: {session_id}")
                return False
        else:
            session = self.current_session
            if not session:
                logger.error("No active session for rollback")
                return False
        
        # Find the component entry
        entry = None
        for e in reversed(session.entries):
            if e.component_name == component_name:
                entry = e
                break
        
        if not entry:
            logger.error(f"Component not found in session: {component_name}")
            return False
        
        # Perform rollback
        return self._perform_rollback(entry)
    
    def rollback_session(self, session_id: Optional[str] = None) -> bool:
        """
        Rollback an entire generation session.
        
        Args:
            session_id: Session ID to rollback (defaults to current session)
            
        Returns:
            True if rollback successful, False otherwise
        """
        # Find the session
        if session_id:
            session = self._load_session(session_id)
            if not session:
                logger.error(f"Session not found: {session_id}")
                return False
        else:
            session = self.current_session
            if not session:
                logger.error("No active session for rollback")
                return False
        
        logger.info(f"Rolling back session: {session.session_id} ({len(session.entries)} components)")
        
        # Rollback all entries in reverse order
        success_count = 0
        for entry in reversed(session.entries):
            if self._perform_rollback(entry):
                success_count += 1
        
        logger.info(f"Rollback completed: {success_count}/{len(session.entries)} successful")
        
        return success_count == len(session.entries)
    
    def get_session_history(self, limit: int = 10) -> List[GenerationSession]:
        """
        Get recent generation sessions.
        
        Args:
            limit: Maximum number of sessions to return
            
        Returns:
            List of GenerationSession objects
        """
        sessions = self._load_all_sessions()
        
        # Sort by start time (most recent first)
        sessions.sort(key=lambda s: s.started_at, reverse=True)
        
        return sessions[:limit]
    
    def get_component_history(
        self,
        component_name: str,
        limit: int = 5
    ) -> List[GenerationHistoryEntry]:
        """
        Get generation history for a specific component.
        
        Args:
            component_name: Name of component
            limit: Maximum number of entries to return
            
        Returns:
            List of GenerationHistoryEntry objects
        """
        all_sessions = self._load_all_sessions()
        
        entries = []
        for session in all_sessions:
            for entry in session.entries:
                if entry.component_name == component_name:
                    entries.append(entry)
        
        # Sort by timestamp (most recent first)
        entries.sort(key=lambda e: e.timestamp, reverse=True)
        
        return entries[:limit]
    
    def compare_generations(
        self,
        component_name: str,
        entry1_index: int = 0,
        entry2_index: int = 1
    ) -> Optional[Dict[str, Any]]:
        """
        Compare two generations of the same component.
        
        Args:
            component_name: Name of component
            entry1_index: Index of first entry (0 = most recent)
            entry2_index: Index of second entry
            
        Returns:
            Comparison dictionary or None if entries not found
        """
        history = self.get_component_history(component_name, limit=max(entry1_index, entry2_index) + 1)
        
        if len(history) <= max(entry1_index, entry2_index):
            logger.error(f"Not enough history entries for comparison")
            return None
        
        entry1 = history[entry1_index]
        entry2 = history[entry2_index]
        
        comparison = {
            "componentName": component_name,
            "entry1": {
                "timestamp": entry1.timestamp.isoformat(),
                "generationMode": entry1.generation_mode.value,
                "filePaths": entry1.file_paths,
                "tokensUsed": entry1.llm_metadata.get("tokens_used", 0),
                "model": entry1.llm_metadata.get("model", "unknown")
            },
            "entry2": {
                "timestamp": entry2.timestamp.isoformat(),
                "generationMode": entry2.generation_mode.value,
                "filePaths": entry2.file_paths,
                "tokensUsed": entry2.llm_metadata.get("tokens_used", 0),
                "model": entry2.llm_metadata.get("model", "unknown")
            },
            "timeDifference": (entry1.timestamp - entry2.timestamp).total_seconds()
        }
        
        return comparison
    
    def _perform_rollback(self, entry: GenerationHistoryEntry) -> bool:
        """
        Perform rollback for a single entry.
        
        Args:
            entry: History entry to rollback
            
        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Rolling back component: {entry.component_name}")
        
        try:
            # If we have backups, restore them
            if entry.backup_paths:
                for i, file_path in enumerate(entry.file_paths):
                    if i < len(entry.backup_paths):
                        backup_path = entry.backup_paths[i]
                        
                        if Path(backup_path).exists():
                            # Restore from backup
                            shutil.copy2(backup_path, file_path)
                            logger.info(f"Restored {file_path} from backup")
                        else:
                            logger.warning(f"Backup not found: {backup_path}")
            else:
                # No backups, just delete the generated files
                for file_path in entry.file_paths:
                    path = Path(file_path)
                    if path.exists():
                        path.unlink()
                        logger.info(f"Deleted generated file: {file_path}")
            
            return True
            
        except Exception as e:
            logger.error(f"Rollback failed for {entry.component_name}: {str(e)}")
            return False
    
    def _save_session(self, session: GenerationSession) -> None:
        """Save a session to history file."""
        try:
            # Load existing sessions
            sessions = self._load_all_sessions()
            
            # Add or update current session
            existing_index = None
            for i, s in enumerate(sessions):
                if s.session_id == session.session_id:
                    existing_index = i
                    break
            
            if existing_index is not None:
                sessions[existing_index] = session
            else:
                sessions.append(session)
            
            # Save to file
            sessions_data = [s.to_dict() for s in sessions]
            
            with open(self.sessions_file, 'w', encoding='utf-8') as f:
                json.dump(sessions_data, f, indent=2)
            
            logger.debug(f"Saved session: {session.session_id}")
            
        except Exception as e:
            logger.error(f"Failed to save session: {str(e)}")
    
    def _load_session(self, session_id: str) -> Optional[GenerationSession]:
        """Load a specific session from history."""
        sessions = self._load_all_sessions()
        
        for session in sessions:
            if session.session_id == session_id:
                return session
        
        return None
    
    def _load_all_sessions(self) -> List[GenerationSession]:
        """Load all sessions from history file."""
        if not self.sessions_file.exists():
            return []
        
        try:
            with open(self.sessions_file, 'r', encoding='utf-8') as f:
                sessions_data = json.load(f)
            
            sessions = [GenerationSession.from_dict(s) for s in sessions_data]
            
            return sessions
            
        except Exception as e:
            logger.error(f"Failed to load sessions: {str(e)}")
            return []
    
    def cleanup_old_sessions(self, days: int = 30) -> int:
        """
        Clean up sessions older than specified days.
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of sessions removed
        """
        sessions = self._load_all_sessions()
        cutoff_date = datetime.now().timestamp() - (days * 24 * 60 * 60)
        
        kept_sessions = []
        removed_count = 0
        
        for session in sessions:
            if session.started_at.timestamp() >= cutoff_date:
                kept_sessions.append(session)
            else:
                removed_count += 1
                # Clean up backup files
                for entry in session.entries:
                    for backup_path in entry.backup_paths:
                        try:
                            Path(backup_path).unlink(missing_ok=True)
                        except Exception as e:
                            logger.warning(f"Failed to delete backup: {str(e)}")
        
        # Save cleaned sessions
        if removed_count > 0:
            sessions_data = [s.to_dict() for s in kept_sessions]
            with open(self.sessions_file, 'w', encoding='utf-8') as f:
                json.dump(sessions_data, f, indent=2)
            
            logger.info(f"Cleaned up {removed_count} old sessions")
        
        return removed_count
