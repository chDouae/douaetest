# AI SQL Optimizer - FastAPI Backend Entry Point
# Author: CHATER Douae
# Purpose: API entry point for session management and secure query execution

import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import logging
from typing import Optional
from datetime import datetime

from backend.app.core.security import get_session_manager
from backend.app.services.db_service import (
    get_database_service,
    QueryValidationError,
    DatabaseConnectionError
)
from backend.app.services.query_analyzer import QueryAnalyzer

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), '../../backend/.env'))

# Configure logging
logging.basicConfig(
    level=logging.getLevelName(os.getenv('API_LOG_LEVEL', 'INFO')),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# Pydantic Models for API Request/Response
# ============================================================================

class CreateSessionRequest(BaseModel):
    """Request model for creating a new session."""
    host: str = Field(..., description="Database host address", example="localhost")
    dbname: str = Field(..., description="Database name", example="mydb")
    user: str = Field(..., description="Database user", example="postgres")
    password: str = Field(..., description="Database password", example="password123")


class CreateSessionResponse(BaseModel):
    """Response model for session creation."""
    success: bool
    session_id: str
    message: str
    created_at: Optional[str] = None
    created_at: str


class ExplainQueryRequest(BaseModel):
    """Request model for EXPLAIN query."""
    session_id: str = Field(..., description="Active session ID")
    query: str = Field(..., min_length=1, description="SELECT query to analyze")
    analyze: bool = Field(default=True, description="Run ANALYZE (actual execution stats)")

    @property
    def query_stripped(self) -> str:
        """Return trimmed query."""
        return self.query.strip() if self.query else ""


class ExplainQueryResponse(BaseModel):
    """Response model for EXPLAIN results."""
    success: bool
    explain_plan: Optional[list] = None
    execution_time_ms: Optional[float] = None
    rows_examined: Optional[int] = None
    planning_time_ms: Optional[float] = None
    query: str
    timestamp: str
    error: Optional[str] = None


class ExecuteQueryRequest(BaseModel):
    """Request model for executing a SELECT query."""
    session_id: str = Field(..., description="Active session ID")
    query: str = Field(..., min_length=1, description="SELECT query to execute")
    limit: int = Field(default=1000, description="Maximum rows to return")

    @property
    def query_stripped(self) -> str:
        """Return trimmed query."""
        return self.query.strip() if self.query else ""


class ExecuteQueryResponse(BaseModel):
    """Response model for query execution."""
    success: bool
    columns: Optional[list] = None
    rows: Optional[list] = None
    row_count: Optional[int] = None
    execution_time_ms: Optional[float] = None
    query: str
    timestamp: str
    error: Optional[str] = None


class AnalyzeQueryRequest(BaseModel):
    """Request model for SQL query analysis (extract components)."""
    query: str = Field(..., min_length=1, description="SELECT query to analyze")


class AnalyzeQueryResponse(BaseModel):
    """Response model for query component analysis."""
    success: bool
    fields: Optional[list] = None
    tables: Optional[list] = None
    joins: Optional[list] = None
    where_clause: Optional[dict] = None
    complexity: Optional[str] = None
    field_count: Optional[int] = None
    table_count: Optional[int] = None
    join_count: Optional[int] = None
    condition_count: Optional[int] = None
    query: str
    timestamp: str
    error: Optional[str] = None


class RevokeSessionRequest(BaseModel):
    """Request model for revoking a session."""
    session_id: str = Field(..., description="Session ID to revoke")


class RevokeSessionResponse(BaseModel):
    """Response model for session revocation."""
    success: bool
    message: str


class SessionInfoResponse(BaseModel):
    """Response model for session information."""
    success: bool
    session_info: Optional[dict] = None
    error: Optional[str] = None


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="AI SQL Optimizer Backend",
    description="Secure database analysis and optimization API",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

# Configure CORS for local development
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files (HTML interface)
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


# ============================================================================
# Static File Routes
# ============================================================================

@app.get("/", tags=["UI"])
async def root():
    """Serve the web interface."""
    static_file = Path(__file__).parent.parent / "static" / "index.html"
    if static_file.exists():
        return FileResponse(static_file)
    return {"message": "Web interface not available. Use /api/docs for API documentation."}


@app.get("/index.html", tags=["UI"])
async def index():
    """Serve the web interface."""
    return await root()


# Get service instances
def get_session_manager_instance():
    """Dependency for SessionManager - returns singleton."""
    return get_session_manager()


def get_db_service(session_manager = Depends(get_session_manager_instance)):
    """Dependency for DatabaseService - uses the same SessionManager."""
    return get_database_service(session_manager)


# ============================================================================
# Health Check Endpoint
# ============================================================================

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "AI SQL Optimizer Backend"
    }


# ============================================================================
# Session Management Endpoints
# ============================================================================

@app.post("/api/v1/session/create", response_model=CreateSessionResponse, tags=["Session"])
async def create_session(
    request: CreateSessionRequest,
    session_manager = Depends(get_session_manager_instance)
):
    """
    Create a new secure session with database credentials.

    Credentials are stored ONLY in RAM and will be automatically deleted
    after 15 minutes of inactivity or manual revocation.

    **Security Note**: This endpoint should be served over HTTPS only.
    """
    try:
        session_id = session_manager.create_session(
            host=request.host,
            dbname=request.dbname,
            user=request.user,
            password=request.password
        )

        return CreateSessionResponse(
            success=True,
            session_id=session_id,
            message=f"Session created successfully. Session will expire in 15 minutes.",
            created_at=datetime.utcnow().isoformat()
        )

    except ValueError as e:
        logger.error(f"Session creation failed: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid credentials: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error during session creation: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@app.post("/api/v1/session/revoke", response_model=RevokeSessionResponse, tags=["Session"])
async def revoke_session(
    request: RevokeSessionRequest,
    session_manager = Depends(get_session_manager_instance)
):
    """
    Explicitly revoke and cleanup a session.

    This immediately deletes the credentials from RAM.
    """
    success = session_manager.revoke_session(request.session_id)

    if success:
        return RevokeSessionResponse(
            success=True,
            message="Session revoked successfully"
        )
    else:
        raise HTTPException(
            status_code=404,
            detail="Session not found or already expired"
        )


@app.get("/api/v1/session/{session_id}/info", response_model=SessionInfoResponse, tags=["Session"])
async def get_session_info(
    session_id: str,
    session_manager = Depends(get_session_manager_instance)
):
    """
    Get metadata about an active session (without exposing credentials).

    Returns creation time, last access time, expiration time, etc.
    """
    info = session_manager.get_session_info(session_id)

    if info is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found or expired"
        )

    return SessionInfoResponse(
        success=True,
        session_info=info
    )


# ============================================================================
# Query Analysis Endpoints
# ============================================================================

@app.post("/api/v1/query/explain", response_model=ExplainQueryResponse, tags=["Query Analysis"])
async def explain_query(
    request: ExplainQueryRequest,
    db_service = Depends(get_db_service)
):
    """
    Analyze a SELECT query with EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON).

    This endpoint:
    - Validates the query is SELECT-only
    - Executes EXPLAIN to get the query plan
    - Returns execution statistics
    - ROLLBACKs the transaction (no side effects)

    **Security**: Query is executed in a READ-ONLY transaction and always rolled back.
    """
    # Validate query is not empty after stripping
    if not request.query_stripped:
        logger.warning(f"Empty query submitted (original length: {len(request.query)})")
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty. Please provide a valid SELECT query."
        )
    
    logger.info(f"EXPLAIN query received (session: {request.session_id[:8]}..., length: {len(request.query_stripped)})")
    
    try:
        result = db_service.run_secure_explain(
            session_id=request.session_id,
            user_query=request.query_stripped,
            analyze=request.analyze
        )
        
        logger.info(f"EXPLAIN succeeded: {result.get('rows_examined', 0)} rows")

        return ExplainQueryResponse(
            success=True,
            explain_plan=result['explain_plan'],
            execution_time_ms=result['execution_time_ms'],
            rows_examined=result['rows_examined'],
            planning_time_ms=result['planning_time_ms'],
            query=result['query'],
            timestamp=result['timestamp']
        )

    except QueryValidationError as e:
        logger.warning(f"Query validation error: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Query validation failed: {str(e)}"
        )

    except ValueError as e:
        logger.warning(f"Invalid session: {str(e)}")
        raise HTTPException(
            status_code=401,
            detail=str(e)
        )

    except DatabaseConnectionError as e:
        logger.error(f"Database connection error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {str(e)}"
        )

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return ExplainQueryResponse(
            success=False,
            query=request.query_stripped,
            timestamp=datetime.utcnow().isoformat(),
            error=str(e)
        )


@app.post("/api/v1/query/execute", response_model=ExecuteQueryResponse, tags=["Query Analysis"])
async def execute_query(
    request: ExecuteQueryRequest,
    db_service = Depends(get_db_service)
):
    """
    Execute a SELECT query and return results.

    Features:
    - Validates query is SELECT-only
    - Executes in READ-ONLY transaction
    - Limits results to prevent memory issues
    - ROLLBACKs transaction

    **Parameters**:
    - limit: Maximum number of rows to return (default: 1000)
    """
    # Validate query is not empty after stripping
    if not request.query_stripped:
        logger.warning(f"Empty query submitted (original length: {len(request.query)})")
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty. Please provide a valid SELECT query."
        )
    
    logger.info(f"SELECT query received (session: {request.session_id[:8]}..., length: {len(request.query_stripped)}, limit: {request.limit})")
    
    try:
        result = db_service.run_secure_query(
            session_id=request.session_id,
            user_query=request.query_stripped,
            limit=request.limit
        )
        
        logger.info(f"SELECT succeeded: {result['row_count']} rows returned")

        return ExecuteQueryResponse(
            success=True,
            columns=result['columns'],
            rows=result['rows'],
            row_count=result['row_count'],
            execution_time_ms=result['execution_time_ms'],
            query=result['query'],
            timestamp=result['timestamp']
        )

    except QueryValidationError as e:
        logger.warning(f"Query validation error: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Query validation failed: {str(e)}"
        )

    except ValueError as e:
        logger.warning(f"Invalid session: {str(e)}")
        raise HTTPException(
            status_code=401,
            detail=str(e)
        )

    except DatabaseConnectionError as e:
        logger.error(f"Database connection error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Database connection failed: {str(e)}"
        )

    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return ExecuteQueryResponse(
            success=False,
            query=request.query_stripped,
            timestamp=datetime.utcnow().isoformat(),
            error=str(e)
        )


@app.post("/api/v1/query/analyze", response_model=AnalyzeQueryResponse, tags=["Query Analysis"])
async def analyze_query(request: AnalyzeQueryRequest):
    """
    Analyze a SQL SELECT query to extract its components.

    Returns:
    - **fields**: List of SELECT fields/columns
    - **tables**: List of tables referenced
    - **joins**: List of JOIN operations with conditions
    - **where_clause**: WHERE clause breakdown with conditions and operators
    - **complexity**: Query complexity (simple/moderate/complex)

    Example query:
    ```
    SELECT u.name, o.id FROM users u
    LEFT JOIN orders o ON u.id = o.user_id
    WHERE u.status = 'active'
    ```

    Returns:
    ```json
    {
        "fields": ["name", "id"],
        "tables": ["users", "orders"],
        "joins": [{
            "type": "LEFT JOIN",
            "table": "orders",
            "condition": "u.id = o.user_id"
        }],
        "where_clause": {
            "raw": "u.status = 'active'",
            "conditions": ["u.status = 'active'"],
            "operators": []
        },
        "complexity": "moderate"
    }
    ```
    """
    try:
        query = request.query.strip()

        # Validate it's a SELECT query
        from backend.app.services.db_service import QueryValidator
        QueryValidator.is_select_only(query)

        # Analyze the query
        analysis = QueryAnalyzer.analyze_full(query)

        logger.info(f"Query analyzed: {analysis['complexity']} query with {analysis['table_count']} tables, {analysis['join_count']} joins")

        return AnalyzeQueryResponse(
            success=True,
            fields=analysis['fields'],
            tables=analysis['tables'],
            joins=analysis['joins'],
            where_clause=analysis['where_clause'],
            complexity=analysis['complexity'],
            field_count=analysis['field_count'],
            table_count=analysis['table_count'],
            join_count=analysis['join_count'],
            condition_count=analysis['condition_count'],
            query=query,
            timestamp=datetime.utcnow().isoformat()
        )

    except QueryValidationError as e:
        logger.warning(f"Query validation failed: {str(e)}")
        return AnalyzeQueryResponse(
            success=False,
            query=request.query.strip(),
            timestamp=datetime.utcnow().isoformat(),
            error=str(e)
        )

    except Exception as e:
        logger.error(f"Query analysis error: {str(e)}")
        return AnalyzeQueryResponse(
            success=False,
            query=request.query.strip(),
            timestamp=datetime.utcnow().isoformat(),
            error=f"Analysis error: {str(e)}"
        )


@app.post("/api/v1/admin/cleanup", tags=["Admin"])
async def cleanup_expired_sessions(
    session_manager = Depends(get_session_manager_instance)
):
    """
    [ADMIN] Force cleanup of all expired sessions.

    Manually triggers garbage collection and credential cleanup.
    Should be called periodically in production.
    """
    count = session_manager.cleanup_expired_sessions()
    return {
        "success": True,
        "message": f"Cleaned up {count} expired sessions",
        "timestamp": datetime.utcnow().isoformat()
    }


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# ============================================================================
# Application Startup/Shutdown
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("=" * 60)
    logger.info("AI SQL Optimizer Backend Starting")
    logger.info("=" * 60)
    logger.info("SessionManager: In-memory credentials storage (15 min timeout)")
    logger.info("Database: Secure read-only transactions with ROLLBACK")
    logger.info("API Docs: http://localhost:8000/api/docs")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down AI SQL Optimizer Backend")
    session_manager = get_session_manager()
    revoked_count = session_manager.revoke_all_sessions()
    logger.info(f"Revoked {revoked_count} sessions")


# ============================================================================
# Run Application
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )
