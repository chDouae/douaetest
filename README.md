# AI SQL Optimizer - Quick Start Guide
# Author: CHATER Douae

## ⚠️ IMPORTANT: Security Notice

**Credentials are DYNAMIC and user-provided!** Never store database passwords in code or configuration files that will be committed to GitHub. 

👉 See [START.md](START.md) for setup instructions with proper credential management.

## 1. Install Dependencies

```powershell
pip install -r requirements.txt
```

## 2. Configure Environment (OPTIONAL)

The application is **fully dynamic** - users provide their own database credentials via the web interface.

If you prefer to avoid re-entering credentials each time during **local development only**:
```powershell
cd backend
copy .env.example .env
notepad .env  # Edit with YOUR OWN credentials
cd ..
```

⚠️ **Remember**: `.env` files are **NEVER committed to GitHub** (see `.gitignore`)

## 3. Run Backend Server

```powershell
python -m backend.app.main
```

Expected output:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete
```

## 4. Open API Documentation

Visit: http://localhost:8000/api/docs

You'll see interactive Swagger UI with all endpoints.

## 5. Test the API

### Option A: Using curl (PowerShell)

**Step 1: Create a Session** (Replace with YOUR credentials)
```powershell
$body = @{
    host = "your_host"           # Replace with your PostgreSQL host
    dbname = "your_database"      # Replace with your database name
    user = "your_user"            # Replace with your username
    password = "your_password"    # Replace with your password
} | ConvertTo-Json

$response = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/session/create" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body

$sessionId = ($response.Content | ConvertFrom-Json).session_id
Write-Host "Session ID: $sessionId"
```

**Step 2: Explain a Query**
```powershell
$body = @{
    session_id = $sessionId
    query = "SELECT * FROM your_table LIMIT 5"
    analyze = $true
} | ConvertTo-Json

Invoke-WebRequest -Uri "http://localhost:8000/api/v1/query/explain" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body | ConvertFrom-Json | ConvertTo-Json -Depth 10
```

**Step 3: Revoke Session**
```powershell
$body = @{
    session_id = $sessionId
} | ConvertTo-Json

Invoke-WebRequest -Uri "http://localhost:8000/api/v1/session/revoke" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body
```

### Option B: Using Python Script

Create `test_api.py`:

```python
import requests
import json

BASE_URL = "http://localhost:8000"

# Configuration - REPLACE WITH YOUR CREDENTIALS
DB_CONFIG = {
    "host": "your_host",          # ← Change this
    "dbname": "your_database",    # ← Change this
    "user": "your_user",          # ← Change this
    "password": "your_password"   # ← Change this
}

# 1. Create session
print("1. Creating session...")
response = requests.post(f"{BASE_URL}/api/v1/session/create", json=DB_CONFIG)
session_data = response.json()
session_id = session_data['session_id']
print(f"Session ID: {session_id}\n")

# 2. Explain query
print("2. Running EXPLAIN on query...")
response = requests.post(f"{BASE_URL}/api/v1/query/explain", json={
    "session_id": session_id,
    "query": "SELECT * FROM pg_tables LIMIT 5",
    "analyze": True
})
explain_data = response.json()
print(json.dumps(explain_data, indent=2))
print()

# 3. Execute query
print("3. Executing query...")
response = requests.post(f"{BASE_URL}/api/v1/query/execute", json={
    "session_id": session_id,
    "query": "SELECT table_name FROM pg_tables LIMIT 3",
    "limit": 100
})
result = response.json()
if result['success']:
    print(f"Columns: {result['columns']}")
    print(f"Rows: {result['rows'][:2]}")  # Print first 2 rows
    print(f"Execution time: {result['execution_time_ms']:.2f}ms")
print()

# 4. Revoke session
print("4. Revoking session...")
response = requests.post(f"{BASE_URL}/api/v1/session/revoke", json={
    "session_id": session_id
})
print(response.json())
```

Run it:
```powershell
python test_api.py
```

## 5. File Structure Created

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app
│   ├── core/
│   │   ├── __init__.py
│   │   └── security.py            # Session Manager
│   └── services/
│       ├── __init__.py
│       └── db_service.py          # Database Service
├── __init__.py
```

## 6. Key Security Features

✅ Credentials stored only in RAM (not on disk)
✅ Secure session ID generation (256-bit entropy)
✅ Automatic 15-minute session expiration
✅ DDL/DML prevention (SELECT-only queries)
✅ Transaction rollback (no side effects)
✅ Explicit credential cleanup
✅ Thread-safe operations

## 7. Troubleshooting

**Port 8000 already in use?**
```powershell
python -m backend.app.main --port 8001
```

**PostgreSQL connection failed?**
- Ensure PostgreSQL is running
- Check credentials (user, password, host, dbname)
- Verify PostgreSQL is listening on port 5432

**ModuleNotFoundError?**
```powershell
# Set PYTHONPATH
$env:PYTHONPATH = "C:\Users\Dell Vostro 5402\Documents\stage ntt\AI_SQL_OPTIMIZER"
python -m backend.app.main
```

## 8. Next Steps

1. ✅ Core backend architecture complete
2. ⬜ Add LLM integration for query optimization
3. ⬜ Implement A/B testing framework
4. ⬜ Build frontend UI
5. ⬜ Add authentication/authorization
6. ⬜ Deploy to production

---

For detailed architecture docs, see: `docs/BACKEND_ARCHITECTURE.md`
