#!/usr/bin/env python3
"""
Integration test for updated backend with pg8000.
Tests: Session creation, query validation, and database EXPLAIN/execution.
"""

import sys
import os
import json
from pathlib import Path

# Add parent directory to path to access backend modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.security import SessionManager
from app.services.db_service import SecureDatabaseService, QueryValidator, QueryValidationError
from dotenv import load_dotenv

# Load environment
load_dotenv()

def test_session_creation(sm):
    """Test: Session manager can create valid sessions."""
    print("\n✓ Testing Session Creation...")
    
    session_id = sm.create_session(
        host="localhost",
        dbname="boutique ",  # Note: trailing space in actual database name
        user="postgres",
        password="0987654321234"
    )
    print(f"  ✓ Created session: {session_id[:16]}...")
    
    # Verify we can retrieve credentials
    retrieved = sm.get_credentials(session_id)
    assert retrieved is not None, "Failed to retrieve credentials"
    assert retrieved.dbname == "boutique ", "Retrieved wrong database name"
    print(f"  ✓ Credentials retrieved successfully")
    
    return session_id

def test_query_validation():
    """Test: Query validator blocks DDL/DML and allows SELECT."""
    print("\n✓ Testing Query Validation...")
    
    # Test SELECT (should pass)
    try:
        QueryValidator.is_select_only("SELECT * FROM users LIMIT 10")
        print("  ✓ SELECT query validated")
    except QueryValidationError as e:
        print(f"  ✗ SELECT validation failed: {e}")
        return False
    
    # Test INSERT (should fail)
    try:
        QueryValidator.is_select_only("INSERT INTO users VALUES (1, 'test')")
        print("  ✗ INSERT should have been blocked!")
        return False
    except QueryValidationError:
        print("  ✓ INSERT correctly blocked")
    
    # Test UPDATE (should fail)
    try:
        QueryValidator.is_select_only("UPDATE users SET name='test'")
        print("  ✗ UPDATE should have been blocked!")
        return False
    except QueryValidationError:
        print("  ✓ UPDATE correctly blocked")
    
    return True

def test_database_connection(sm, session_id):
    """Test: Database service can connect and run EXPLAIN."""
    print("\n✓ Testing Database Connection & EXPLAIN...")
    
    db_service = SecureDatabaseService(sm)
    
    try:
        # Test simple EXPLAIN
        result = db_service.run_secure_explain(
            session_id=session_id,
            user_query="SELECT * FROM information_schema.tables LIMIT 1",
            analyze=False
        )
        
        assert result['success'], "EXPLAIN failed"
        print(f"  ✓ EXPLAIN succeeded")
        print(f"    - Planning time: {result.get('planning_time_ms', 0)}ms")
        print(f"    - Rows examined: {result.get('rows_examined', 0)}")
        
        return True
        
    except Exception as e:
        print(f"  ✗ EXPLAIN failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_query_execution(sm, session_id):
    """Test: Database service can execute SELECT queries."""
    print("\n✓ Testing Query Execution...")
    
    db_service = SecureDatabaseService(sm)
    
    try:
        # Test simple SELECT
        result = db_service.run_secure_query(
            session_id=session_id,
            user_query="SELECT 1 as test_value",
            limit=10
        )
        
        assert result['success'], "Query execution failed"
        print(f"  ✓ Query execution succeeded")
        print(f"    - Rows returned: {result['row_count']}")
        print(f"    - Columns: {result['columns']}")
        
        return True
        
    except Exception as e:
        print(f"  ✗ Query execution failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("=" * 70)
    print("Backend Integration Test (pg8000 + FastAPI)")
    print("=" * 70)
    
    # Run tests with shared SessionManager
    try:
        sm = SessionManager()  # Single instance for all tests
        session_id = test_session_creation(sm)
        query_valid = test_query_validation()
        db_conn = test_database_connection(sm, session_id)
        query_exec = test_query_execution(sm, session_id)
        
        print("\n" + "=" * 70)
        if query_valid and db_conn and query_exec:
            print("✓ All integration tests PASSED")
            print("=" * 70)
            return 0
        else:
            print("✗ Some tests FAILED")
            print("=" * 70)
            return 1
            
    except Exception as e:
        print(f"\n✗ Test suite failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
