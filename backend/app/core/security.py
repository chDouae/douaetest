# Session Manager - Manage database credentials per session
# Author: CHATER Douae
# Purpose: Centralized management of database connections and credentials

import uuid
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Singleton instance
_session_manager_instance: Optional['SessionManager'] = None


@dataclass
class DatabaseCredentials:
    """Data class for database connection credentials."""
    host: str
    port: int
    dbname: str
    user: str
    password: str


class SessionManager:
    """
    Manages database sessions and credentials.
    
    Features:
    - Creates session IDs for each database configuration
    - Stores credentials in RAM only (never on disk)
    - Sessions expire after 15 minutes of inactivity
    - Supports multiple simultaneous sessions
    """
    
    def __init__(self, session_timeout_minutes: int = 15):
        """
        Initialize SessionManager.
        
        Args:
            session_timeout_minutes: Minutes before a session expires (default: 15)
        """
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.session_timeout = timedelta(minutes=session_timeout_minutes)
        logger.info(f"SessionManager initialized (timeout: {session_timeout_minutes} min)")
    
    def create_session(
        self,
        host: str,
        dbname: str,
        user: str,
        password: str,
        port: int = 5432
    ) -> str:
        """
        Create a new session with database credentials.
        
        Args:
            host: PostgreSQL host
            dbname: Database name
            user: Database user
            password: Database password
            port: PostgreSQL port (default: 5432)
        
        Returns:
            Session ID (UUID)
        
        Raises:
            ValueError: If required fields are missing
        """
        # Trim whitespace from non-password fields
        host = host.strip() if host else ""
        dbname = dbname.strip() if dbname else ""
        user = user.strip() if user else ""
        
        # Validate inputs
        if not all([host, dbname, user, password]):
            raise ValueError("All connection parameters are required")
        
        # Create session ID
        session_id = f"sess_{str(uuid.uuid4())[:8]}"
        
        # Store credentials in RAM only
        self.sessions[session_id] = {
            "credentials": DatabaseCredentials(
                host=host,
                port=port,
                dbname=dbname,
                user=user,
                password=password
            ),
            "created_at": datetime.now(),
            "last_accessed": datetime.now()
        }
        
        logger.info(f"Session created: {session_id} for {user}@{host}:{dbname}")
        return session_id
    
    def get_credentials(self, session_id: str) -> Optional[DatabaseCredentials]:
        """
        Get credentials for a session.
        
        Args:
            session_id: Session ID
        
        Returns:
            DatabaseCredentials or None if session not found/expired
        """
        if session_id not in self.sessions:
            logger.warning(f"Session not found: {session_id}")
            return None
        
        session_data = self.sessions[session_id]
        
        # Check if session expired
        if datetime.now() - session_data["last_accessed"] > self.session_timeout:
            logger.warning(f"Session expired: {session_id}")
            del self.sessions[session_id]
            return None
        
        # Update last accessed time
        session_data["last_accessed"] = datetime.now()
        return session_data["credentials"]
    
    def revoke_session(self, session_id: str) -> bool:
        """
        Revoke a session (delete credentials from memory).
        
        Args:
            session_id: Session ID to revoke
        
        Returns:
            True if session was revoked, False if not found
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Session revoked: {session_id}")
            return True
        
        logger.warning(f"Session not found for revocation: {session_id}")
        return False
    
    def list_active_sessions(self) -> list:
        """
        List all active sessions (without credentials).
        
        Returns:
            List of session info dict
        """
        active = []
        for sid, data in self.sessions.items():
            active.append({
                "session_id": sid,
                "user": data["credentials"].user,
                "host": data["credentials"].host,
                "database": data["credentials"].dbname,
                "created_at": data["created_at"].isoformat(),
                "last_accessed": data["last_accessed"].isoformat()
            })
        return active
    
    def cleanup_expired_sessions(self) -> int:
        """
        Remove expired sessions.
        
        Returns:
            Number of sessions cleaned up
        """
        now = datetime.now()
        expired = [
            sid for sid, data in self.sessions.items()
            if now - data["last_accessed"] > self.session_timeout
        ]
        
        for sid in expired:
            del self.sessions[sid]
            logger.info(f"Session expired and cleaned up: {sid}")
        
        return len(expired)
    
    def revoke_all_sessions(self) -> int:
        """
        Revoke all active sessions (clear all credentials from memory).
        
        Returns:
            Number of sessions revoked
        """
        count = len(self.sessions)
        self.sessions.clear()
        logger.info(f"All {count} sessions revoked")
        return count


def get_session_manager() -> SessionManager:
    """
    Get or create the singleton SessionManager instance.
    
    Returns:
        SessionManager singleton
    """
    global _session_manager_instance
    
    if _session_manager_instance is None:
        _session_manager_instance = SessionManager()
        logger.info("SessionManager singleton created")
    
    return _session_manager_instance
