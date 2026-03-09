# AI SQL Optimizer - Backend Architecture Guide
# Author: CHATER Douae
# Date: February 2026

## Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entry point
│   ├── core/
│   │   ├── __init__.py
│   │   └── security.py            # SessionManager for credential management
│   └── services/
│       ├── __init__.py
│       └── db_service.py          # Secure database query execution
```

## Core Components

### 1. Security Module (backend/app/core/security.py)

**Purpose**: In-memory session management with secure credential storage

**Key Classes**:
- `DatabaseCredentials`: Dataclass holding database connection details with cleanup capability
- `SessionManager`: Main session management system

**Features**:
- Session ID generation using `secrets.token_urlsafe(32)` - cryptographically secure
- Automatic 15-minute session expiration
- Thread-safe operations using locks
- Explicit credential cleanup with memory overwrite
- Garbage collection triggering after cleanup
- Global singleton instance via `get_session_manager()`

**API Methods**:
```python
# Create session
session_id = session_manager.create_session(
    host="localhost",
    dbname="mydb",
    user="postgres",
    password="secret"
)

# Retrieve credentials (validates session)
credentials = session_manager.get_credentials(session_id)

# Revoke session (cleanup)
session_manager.revoke_session(session_id)

# Get session metadata
info = session_manager.get_session_info(session_id)

# Cleanup expired sessions
session_manager.cleanup_expired_sessions()

# Revoke all sessions
session_manager.revoke_all_sessions()
```

**Security Guarantees**:
- Credentials stored ONLY in RAM (never on disk)
- Session IDs cannot be guessed (256-bit entropy)
- Automatic expiration after 15 minutes
- Explicit cleanup overwrites memory before deletion
- Thread-safe access

---

### 2. Database Service Module (backend/app/services/db_service.py)

**Purpose**: Execute SQL queries securely with validation, analysis, and rollback safety

**Key Classes**:

#### QueryValidator
Validates that queries are SELECT-only (prevents DDL/DML injection)

**Methods**:
```python
# Validate query is SELECT-only
QueryValidator.is_select_only(query)  # Raises QueryValidationError if unsafe
```

**Checks**:
- Ensures query is a single SELECT statement
- Blocks DDL: INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, TRUNCATE, RENAME, GRANT, REVOKE
- Detects dangerous patterns using regex
- Parses SQL using sqlparse library

#### SecureDatabaseService
Executes queries with EXPLAIN analysis and transaction safety

**Key Methods**:

1. **run_secure_explain(session_id, user_query, analyze=True)**
   - Executes SELECT with `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`
   - Returns query plan with execution statistics
   - Always ROLLBACKs transaction (no side effects)
   - Returns: dict with explain_plan, execution_time_ms, rows_examined, etc.

2. **run_secure_query(session_id, user_query, limit=1000)**
   - Executes SELECT query and returns results
   - Limits rows to prevent memory issues
   - Returns: dict with columns, rows, row_count, execution_time_ms

**Security Guarantees**:
- All queries validated as SELECT-only
- Executed in READ-ONLY transaction
- Always ROLLBACKs (no mutations)
- Connection timeout: 10 seconds (configurable)
- Row limits prevent memory exhaustion
- Credentials validated via SessionManager

---

### 3. FastAPI Application (backend/app/main.py)

**Purpose**: RESTful API entry point for session and query management

**Features**:
- Automatic API documentation: `/api/docs`
- Pydantic models for request/response validation
- Dependency injection for service instances
- Global error handling

**API Endpoints**:

#### Session Management

1. **POST /api/v1/session/create**
   - Create new secure session
   - Request: host, dbname, user, password
   - Response: session_id, created_at

2. **POST /api/v1/session/revoke**
   - Revoke and cleanup session
   - Request: session_id
   - Response: success message

3. **GET /api/v1/session/{session_id}/info**
   - Get session metadata
   - Response: created_at, last_accessed, expires_in_seconds

#### Query Analysis

4. **POST /api/v1/query/explain**
   - Analyze query with EXPLAIN
   - Request: session_id, query, analyze (boolean)
   - Response: explain_plan (JSON), execution_time_ms, planning_time_ms, rows_examined

5. **POST /api/v1/query/execute**
   - Execute SELECT query with results
   - Request: session_id, query, limit (default: 1000)
   - Response: columns, rows, row_count, execution_time_ms

#### Admin

6. **POST /api/v1/admin/cleanup**
   - Force cleanup of expired sessions
   - Response: count of cleaned sessions

7. **GET /health**
   - Simple health check

---

## Usage Example

### 1. Create Session
```bash
curl -X POST http://localhost:8000/api/v1/session/create \
  -H "Content-Type: application/json" \
  -d '{
    "host": "localhost",
    "dbname": "postgres",
    "user": "postgres",
    "password": "yourpassword"
  }'
```
Response:
```json
{
  "success": true,
  "session_id": "Z1vX2yW3uT4sR5qP9oN8mL7kJ6iH5gF4",
  "message": "Session created successfully. Session will expire in 15 minutes.",
  "created_at": "2026-02-27T10:30:45.123456"
}
```

### 2. Explain a Query
```bash
curl -X POST http://localhost:8000/api/v1/query/explain \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "Z1vX2yW3uT4sR5qP9oN8mL7kJ6iH5gF4",
    "query": "SELECT * FROM users WHERE id > 100",
    "analyze": true
  }'
```
Response:
```json
{
  "success": true,
  "explain_plan": [
    {
      "Plan": {...},
      "Planning Time": 0.125,
      "Execution Time": 1.245
    }
  ],
  "execution_time_ms": 15.3,
  "rows_examined": 1000,
  "planning_time_ms": 0.125,
  "query": "SELECT * FROM users WHERE id > 100",
  "timestamp": "2026-02-27T10:31:12.654321"
}
```

### 3. Execute a Query
```bash
curl -X POST http://localhost:8000/api/v1/query/execute \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "Z1vX2yW3uT4sR5qP9oN8mL7kJ6iH5gF4",
    "query": "SELECT id, name FROM users LIMIT 10",
    "limit": 100
  }'
```

### 4. Revoke Session
```bash
curl -X POST http://localhost:8000/api/v1/session/revoke \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "Z1vX2yW3uT4sR5qP9oN8mL7kJ6iH5gF4"
  }'
```

---

## Installation & Setup

### Prerequisites
- Python 3.8+
- PostgreSQL (for testing)

### Installation Steps

1. **Install dependencies**:
```bash
pip install -r requirements.txt
```

2. **Run the application**:
```bash
python -m backend.app.main
# or
uvicorn backend.app.main:app --reload --port 8000
```

3. **Test with local PostgreSQL**:
```bash
# Make sure PostgreSQL is running
# Default connection: localhost:5432
```

4. **Access API documentation**:
Open browser: http://localhost:8000/api/docs

---

## Security Considerations

### What This Protects Against
1. **Credential Leakage**: Credentials stored only in RAM, never on disk
2. **SQL Injection**: All queries validated as SELECT-only
3. **DDL/DML Attacks**: TRUNCATE, DROP, INSERT, etc. blocked
4. **Unauthorized Access**: Session control prevents access without credentials
5. **Long-term Exposure**: Automatic 15-minute expiration
6. **Memory Residue**: Explicit cleanup and garbage collection

### What You Should Add
1. **HTTPS/TLS**: Always use HTTPS in production
2. **Authentication**: Add password/OAuth/API key authentication to protect endpoints
3. **Rate Limiting**: Prevent brute force attacks
4. **Audit Logging**: Log all session creation/query execution
5. **Network Isolation**: Run backend on private network or VPC
6. **Input Validation**: Additional request size limits

---

## Performance Notes

- **Session Lookup**: O(1) dictionary lookup
- **Query Validation**: O(n) where n = query length
- **EXPLAIN Execution**: Depends on query complexity (usually <100ms)
- **Memory Usage**: ~1KB per stored session

---

## Testing Recommendations

1. Test with large queries (>10MB)
2. Test with concurrent sessions
3. Test expiration mechanism
4. Test SQL injection attempts
5. Test with invalid database credentials

---

## Future Enhancements

- [ ] Implement LLM integration for query optimization suggestions
- [ ] Add A/B testing framework
- [ ] Implement query optimization rules
- [ ] Add audit logging to database
- [ ] Implement caching for common queries
- [ ] Add WebSocket support for real-time results
