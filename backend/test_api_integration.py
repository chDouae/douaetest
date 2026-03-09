#!/usr/bin/env python3
"""
Test FastAPI endpoints with pg8000 backend.
"""

import sys
import json
import subprocess
import time
import requests
from pathlib import Path

def start_server():
    """Start the FastAPI server in background."""
    print("Starting FastAPI server...")
    proc = subprocess.Popen(
        [sys.executable, "backend/app/main.py"],
        cwd=str(Path(__file__).parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    time.sleep(2)  # Wait for server to start
    return proc

def test_api():
    """Test FastAPI endpoints."""
    base_url = "http://127.0.0.1:8000"
    
    print("\n✓ Testing FastAPI Endpoints")
    print("=" * 70)
    
    # Test 1: Health check
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        print(f"✓ Health check: {response.status_code}")
    except Exception as e:
        print(f"✗ Health check failed: {str(e)}")
        return False
    
    # Test 2: Create session
    try:
        response = requests.post(
            f"{base_url}/api/v1/session/create",
            json={
                "host": "localhost",
                "dbname": "boutique ",
                "user": "postgres",
                "password": "0987654321234"
            },
            timeout=5
        )
        if response.status_code == 200:
            session_id = response.json()['session_id']
            print(f"✓ Session created: {session_id[:16]}...")
        else:
            print(f"✗ Session creation failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Session creation failed: {str(e)}")
        return False
    
    # Test 3: Get session info
    try:
        response = requests.get(
            f"{base_url}/api/v1/session/{session_id}/info",
            timeout=5
        )
        if response.status_code == 200:
            print(f"✓ Session info retrieved")
        else:
            print(f"✗ Session info failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Session info failed: {str(e)}")
        return False
    
    # Test 4: Execute EXPLAIN query
    try:
        response = requests.post(
            f"{base_url}/api/v1/query/explain",
            json={
                "session_id": session_id,
                "query": "SELECT * FROM information_schema.tables LIMIT 1",
                "analyze": False
            },
            timeout=5
        )
        if response.status_code == 200:
            result = response.json()
            print(f"✓ EXPLAIN query executed: {result.get('success')}")
        else:
            print(f"✗ EXPLAIN query failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"✗ EXPLAIN query failed: {str(e)}")
        return False
    
    # Test 5: Execute SELECT query
    try:
        response = requests.post(
            f"{base_url}/api/v1/query/execute",
            json={
                "session_id": session_id,
                "query": "SELECT 1 as test_value"
            },
            timeout=5
        )
        if response.status_code == 200:
            result = response.json()
            print(f"✓ SELECT query executed: {result.get('success')}, rows: {result.get('row_count', 0)}")
        else:
            print(f"✗ SELECT query failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"✗ SELECT query failed: {str(e)}")
        return False
    
    # Test 6: Revoke session
    try:
        response = requests.post(
            f"{base_url}/api/v1/session/revoke",
            json={"session_id": session_id},
            timeout=5
        )
        if response.status_code == 200:
            print(f"✓ Session revoked")
        else:
            print(f"✗ Session revocation failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Session revocation failed: {str(e)}")
        return False
    
    return True

if __name__ == "__main__":
    print("=" * 70)
    print("API Integration Test with pg8000 Backend")
    print("=" * 70)
    
    # Start server
    server_proc = start_server()
    
    try:
        # Test API
        success = test_api()
        
        if success:
            print("\n" + "=" * 70)
            print("✓ All API tests PASSED")
            print("=" * 70)
            sys.exit(0)
        else:
            print("\n" + "=" * 70)
            print("✗ Some API tests FAILED")
            print("=" * 70)
            sys.exit(1)
    
    finally:
        # Kill server
        print("\nShutting down server...")
        server_proc.terminate()
        server_proc.wait(timeout=5)
