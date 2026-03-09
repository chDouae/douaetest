import pg8000

try:
    conn = pg8000.connect(
        host='localhost',
        user='postgres',
        password='0987654321234',
        database='postgres',
        port=5432
    )
    cursor = conn.cursor()
    
    print('Attempting to rename database...')
    cursor.execute('ALTER DATABASE "boutique " RENAME TO boutique;')
    conn.commit()
    print('✓ Database renamed successfully!')
    
    # Verify
    cursor.execute("SELECT datname FROM pg_database WHERE datname LIKE '%boutique%' ORDER BY datname;")
    rows = cursor.fetchall()
    print('\nDatabases after rename:')
    for row in rows:
        print(f'  {repr(row[0])}')
    
    conn.close()
except Exception as e:
    print(f'✗ Error: {str(e)}')
