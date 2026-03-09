# AI SQL Optimizer - Secure Database Service Module
# Author: CHATER Douae
# Purpose: Execute queries safely with EXPLAIN analysis, validation, and transaction safety

import logging
import json
import re
from typing import Optional, Dict, Any, List
import pg8000
import sqlparse
from sqlparse.sql import IdentifierList, Identifier, Where
from sqlparse.tokens import Keyword, DML

from backend.app.core.security import get_session_manager


logger = logging.getLogger(__name__)


class QueryValidationError(Exception):
    """Raised when query validation fails."""
    pass


class DatabaseConnectionError(Exception):
    """Raised when database connection fails."""
    pass


class DatabaseQueryError(Exception):
    """Raised when database query execution fails."""
    pass


class QueryValidator:
    """Validates SQL queries to ensure they are SELECT-only for safety."""

    # List of forbidden SQL keywords for DDL/DML operations
    FORBIDDEN_KEYWORDS = [
        'INSERT',
        'UPDATE',
        'DELETE',
        'CREATE',
        'ALTER',
        'DROP',
        'TRUNCATE',
        'RENAME',
        'GRANT',
        'REVOKE',
        'REPLACE',
        'WITH',  # CTE with mutations
    ]

    @staticmethod
    def is_select_only(query: str) -> bool:
        """
        Validate that query is a SELECT statement only (no DDL/DML).

        Args:
            query: SQL query string to validate

        Returns:
            True if query is a valid SELECT statement

        Raises:
            QueryValidationError: If query contains forbidden operations
        """
        if not query or not isinstance(query, str):
            raise QueryValidationError("Query must be a non-empty string")

        # Normalize whitespace
        normalized_query = ' '.join(query.split()).strip()

        # Parse the query
        try:
            parsed = sqlparse.parse(normalized_query)
        except Exception as e:
            raise QueryValidationError(f"Failed to parse SQL query: {str(e)}")

        if not parsed:
            raise QueryValidationError("Query appears to be empty")

        # Check each statement (should be only one)
        if len(parsed) > 1:
            raise QueryValidationError("Multiple statements detected. Only single SELECT queries are allowed")

        statement = parsed[0]

        # Verify first meaningful token is SELECT
        first_keyword = None
        for token in statement.tokens:
            # Skip whitespace and newlines
            if token.is_whitespace:
                continue
            
            # Get token upper value
            token_upper = token.value.upper().strip()
            
            # If it's a keyword or DML token, capture it
            if token.ttype in (Keyword, DML) or token_upper in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP', 'TRUNCATE', 'WITH'):
                first_keyword = token_upper
                break
            # Also check if token text starts with a SQL keyword
            elif token_upper in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP', 'TRUNCATE', 'WITH'):
                first_keyword = token_upper
                break

        if first_keyword != 'SELECT':
            raise QueryValidationError(
                f"Query must start with SELECT, found: {first_keyword if first_keyword else 'unknown'}"
            )

        # Check for common dangerous patterns using regex first (faster)
        dangerous_patterns = [
            (r'\b(INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|TRUNCATE)\b', 'DDL/DML operation'),
        ]

        for pattern, desc in dangerous_patterns:
            if re.search(pattern, normalized_query, re.IGNORECASE):
                match = re.search(pattern, normalized_query, re.IGNORECASE)
                raise QueryValidationError(
                    f"Forbidden operation detected: {match.group(0).upper()}. "
                    "Only SELECT queries are allowed."
                )

        # Also do token-based check for forbidden keywords
        for token in statement.flatten():
            token_upper = token.value.upper().strip()
            
            # Check against forbidden keywords
            if token_upper in QueryValidator.FORBIDDEN_KEYWORDS and token_upper != 'SELECT':
                raise QueryValidationError(
                    f"Forbidden operation detected: {token_upper}. "
                    "Only SELECT queries are allowed."
                )

        logger.debug(f"Query validation passed")
        return True


class SecureDatabaseService:
    """
    Executes queries securely with EXPLAIN analysis, validation, and rollback safety.
    """

    EXPLAIN_FORMAT = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)"
    EXPLAIN_ONLY_FORMAT = "EXPLAIN (FORMAT JSON)"

    def __init__(self, session_manager=None, connection_timeout: int = 10):
        """
        Initialize SecureDatabaseService.

        Args:
            session_manager: Optional SessionManager instance (uses singleton if not provided)
            connection_timeout: Database connection timeout in seconds
        """
        self.connection_timeout = connection_timeout
        self.session_manager = session_manager or get_session_manager()

    def _create_connection(self, credentials):
        """
        Create a secure database connection.

        Args:
            credentials: DatabaseCredentials object

        Returns:
            pg8000 connection object

        Raises:
            DatabaseConnectionError: If connection fails
        """
        try:
            conn = pg8000.connect(
                host=credentials.host,
                database=credentials.dbname,
                user=credentials.user,
                password=credentials.password,
                timeout=self.connection_timeout
            )
            logger.info(f"Database connection established to {credentials.host}:{credentials.dbname}")
            return conn
        except Exception as e:
            logger.error(f"Database connection failed: {str(e)}")
            raise DatabaseConnectionError(
                f"Failed to connect to database at {credentials.host}: {str(e)}"
            )

    def run_secure_explain(
        self,
        session_id: str,
        user_query: str,
        analyze: bool = True
    ) -> Dict[str, Any]:
        """
        Execute a SELECT query with EXPLAIN analysis in a safe transaction.

        Security guarantees:
        - Validates query is SELECT-only (no DDL/DML)
        - Wraps in EXPLAIN with ANALYZE and BUFFERS
        - Uses READ-ONLY transaction
        - Always ROLLBACKs at the end (no side effects)
        - Credentials never logged or exposed

        Args:
            session_id: Valid session ID from SessionManager
            user_query: User's SQL SELECT query
            analyze: Whether to run ANALYZE (default: True). If False, just explains plan

        Returns:
            Dictionary containing:
            {
                'success': bool,
                'explain_plan': list (JSON parsed),
                'execution_time_ms': float,
                'rows_examined': int,
                'planning_time_ms': float,
                'query': str (original query),
                'timestamp': str (ISO format)
            }

        Raises:
            QueryValidationError: If query is not SELECT-only
            DatabaseConnectionError: If database connection fails
            Exception: For other database/execution errors
        """
        from datetime import datetime
        import time

        Logger = logger  # Avoid credential logging

        # Step 1: Validate query
        try:
            QueryValidator.is_select_only(user_query)
        except QueryValidationError as e:
            Logger.warning(f"Query validation failed: {str(e)}")
            raise

        # Step 2: Get credentials from session
        credentials = self.session_manager.get_credentials(session_id)
        if credentials is None:
            Logger.warning(f"Invalid or expired session: {session_id[:8]}...")
            raise ValueError("Invalid or expired session. Please create a new session.")

        # Step 3: Connect to database
        conn = None
        cursor = None
        start_time = time.time()

        try:
            conn = self._create_connection(credentials)

            # Step 4: Build EXPLAIN query
            explain_prefix = self.EXPLAIN_FORMAT if analyze else self.EXPLAIN_ONLY_FORMAT
            explain_query = f"{explain_prefix}\n{user_query}"

            Logger.debug(f"Executing EXPLAIN query (session: {session_id[:8]}...)")

            # Step 5: Execute in transaction (will always rollback)
            cursor = conn.cursor()

            # Set read-only mode for extra safety
            cursor.execute("SET TRANSACTION READ ONLY")

            # Execute EXPLAIN
            cursor.execute(explain_query)
            result = cursor.fetchall()

            # pg8000 returns pre-parsed dicts directly, not JSON strings
            # result[0][0] is already a dict from pg8000, not a JSON string
            explain_plan = result[0][0]
            
            # Ensure it's in list format for consistency
            if isinstance(explain_plan, dict):
                explain_plan = [explain_plan]

            # Extract metrics from the plan
            execution_time_ms = 0
            planning_time_ms = 0
            rows_examined = 0

            if isinstance(explain_plan, list) and len(explain_plan) > 0:
                plan = explain_plan[0]
                execution_time_ms = plan.get('Execution Time', 0)
                planning_time_ms = plan.get('Planning Time', 0)

                # Try to extract total rows
                if 'Plan' in plan:
                    plan_detail = plan['Plan']
                    rows_examined = plan_detail.get('Actual Rows', 
                                                   plan_detail.get('Rows', 0))

            execution_time = time.time() - start_time

            return {
                'success': True,
                'explain_plan': explain_plan,
                'execution_time_ms': execution_time * 1000,  # Convert to milliseconds
                'rows_examined': rows_examined,
                'planning_time_ms': planning_time_ms,
                'query': user_query,
                'timestamp': datetime.utcnow().isoformat()
            }

        except DatabaseConnectionError:
            raise

        except Exception as e:
            Logger.error(f"Database error during query execution: {str(e)}")
            raise DatabaseConnectionError(f"Database error: {str(e)}")

        finally:
            # Step 6: Always rollback and cleanup
            if cursor:
                try:
                    cursor.execute("ROLLBACK")
                    cursor.close()
                except:
                    pass

            if conn:
                try:
                    conn.rollback()  # Ensure rollback
                    conn.close()
                    Logger.debug(f"Database connection closed and rolled back (session: {session_id[:8]}...)")
                except:
                    pass

    def run_secure_query(
        self,
        session_id: str,
        user_query: str,
        limit: int = 1000
    ) -> Dict[str, Any]:
        """
        Execute a SELECT query and return results safely (with row limit).

        Security guarantees:
        - Validates query is SELECT-only
        - Uses READ-ONLY transaction
        - Always ROLLBACKs
        - Limits result rows

        Args:
            session_id: Valid session ID
            user_query: SELECT query
            limit: Maximum rows to return (default: 1000)

        Returns:
            Dictionary with results, column names, and metadata
        """
        from datetime import datetime
        import time

        # Validate query
        try:
            QueryValidator.is_select_only(user_query)
        except QueryValidationError as e:
            logger.warning(f"Query validation failed: {str(e)}")
            raise

        # Get credentials
        credentials = self.session_manager.get_credentials(session_id)
        if credentials is None:
            raise ValueError("Invalid or expired session.")

        conn = None
        cursor = None
        start_time = time.time()

        try:
            conn = self._create_connection(credentials)
            cursor = conn.cursor()

            # Set read-only
            cursor.execute("SET TRANSACTION READ ONLY")

            # Execute with LIMIT (only add LIMIT if not already present)
            import re
            has_limit = re.search(r'\bLIMIT\s+\d+\s*$', user_query.strip(), re.IGNORECASE)
            
            if has_limit:
                # Query already has LIMIT, use as-is
                limited_query = user_query
            else:
                # Add LIMIT to prevent huge result sets
                limited_query = f"{user_query} LIMIT {limit}"
            
            cursor.execute(limited_query)

            # Fetch results
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

            execution_time = time.time() - start_time

            return {
                'success': True,
                'columns': columns,
                'rows': rows,
                'row_count': len(rows),
                'execution_time_ms': execution_time * 1000,
                'query': user_query,
                'timestamp': datetime.utcnow().isoformat()
            }

        except DatabaseConnectionError:
            raise

        except Exception as e:
            logger.error(f"Database error: {str(e)}")
            raise DatabaseConnectionError(f"Database error: {str(e)}")

        finally:
            if cursor:
                try:
                    cursor.close()
                except:
                    pass

            if conn:
                try:
                    conn.rollback()
                    conn.close()
                except:
                    pass


# Factory function for easy instantiation
def get_database_service(session_manager=None) -> SecureDatabaseService:
    """
    Create and return a SecureDatabaseService instance.
    
    Args:
        session_manager: Optional SessionManager instance. If not provided, uses singleton.
    """
    return SecureDatabaseService(session_manager=session_manager)
