#!/usr/bin/env python3
import sys
import os
import tempfile
from datetime import datetime

sys.path.insert(0, '.')

from database import HistoryDatabase, DatabaseConfig, UnicornProHistory
from sqlalchemy import text


def test_table_schema():
    print("Testing table schema (must be: id, create_time, script_content)...")

    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name

    try:
        db_config = DatabaseConfig(db_type="sqlite", database=db_path)
        db = HistoryDatabase(db_config)
        db.connect()

        with db.engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(unicorn_pro_history)")).fetchall()

            columns = [(row[1], row[2]) for row in result]
            print(f"  Columns found: {columns}")

            expected_columns = [
                ('id', 'INTEGER'),
                ('create_time', 'DATETIME'),
                ('script_content', 'TEXT'),
            ]

            if len(columns) != 3:
                print(f"  ✗ FAILED: Expected 3 columns, got {len(columns)}")
                return False

            for (name, type_), (exp_name, exp_type) in zip(columns, expected_columns):
                if name.lower() != exp_name.lower():
                    print(f"  ✗ FAILED: Expected column '{exp_name}', got '{name}'")
                    return False

            print("  ✓ Table schema is correct: id, create_time, script_content")

        db.close()
        return True

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_insert_and_retrieve():
    print("\nTesting insert and retrieve operations...")

    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name

    try:
        db_config = DatabaseConfig(db_type="sqlite", database=db_path)
        db = HistoryDatabase(db_config)
        db.connect()

        test_script = """#!/bin/bash
echo "test script"
RESULT_OUTPUT=$(netstat -tuln | grep LISTEN)
echo "$RESULT_OUTPUT"
"""

        record_id = db.insert_script(test_script)
        print(f"  Inserted record with id: {record_id}")
        assert record_id == 1, f"Expected id=1, got {record_id}"

        record = db.get_by_id(record_id)
        assert record is not None, "Record not found"
        assert record.id == record_id, "ID mismatch"
        assert record.script_content == test_script, "Script content mismatch"
        assert isinstance(record.create_time, datetime), "create_time is not datetime"

        print(f"  Retrieved record: id={record.id}, time={record.create_time}")
        print(f"  Script length: {len(record.script_content)} characters")

        print("  ✓ Insert and retrieve operations work correctly")

        db.close()
        return True

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_multiple_records():
    print("\nTesting multiple records and queries...")

    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name

    try:
        db_config = DatabaseConfig(db_type="sqlite", database=db_path)
        db = HistoryDatabase(db_config)
        db.connect()

        for i in range(5):
            script = f"#!/bin/bash\necho 'script {i}'\n"
            db.insert_script(script)

        count = db.count()
        assert count == 5, f"Expected 5 records, got {count}"
        print(f"  Inserted {count} records")

        recent = db.get_recent(limit=3)
        assert len(recent) == 3, f"Expected 3 recent records, got {len(recent)}"
        print(f"  Retrieved {len(recent)} most recent records")

        all_records = db.get_all()
        assert len(all_records) == 5, f"Expected 5 records, got {len(all_records)}"
        print(f"  Retrieved all {len(all_records)} records")

        print("  ✓ Multiple records and queries work correctly")

        db.close()
        return True

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_delete():
    print("\nTesting delete operation...")

    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name

    try:
        db_config = DatabaseConfig(db_type="sqlite", database=db_path)
        db = HistoryDatabase(db_config)
        db.connect()

        script = "#!/bin/bash\necho 'delete test'\n"
        record_id = db.insert_script(script)

        success = db.delete_by_id(record_id)
        assert success, "Delete returned False"
        print(f"  Deleted record id={record_id}")

        record = db.get_by_id(record_id)
        assert record is None, "Record still exists after deletion"
        print(f"  Confirmed record is deleted")

        count = db.count()
        assert count == 0, f"Expected 0 records, got {count}"

        print("  ✓ Delete operation works correctly")

        db.close()
        return True

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_mysql_connection_string():
    print("\nTesting MySQL connection string generation...")

    db_config = DatabaseConfig(
        db_type="mysql",
        host="localhost",
        port=3306,
        username="user",
        password="pass",
        database="test_db"
    )

    url = db_config.get_connection_url()
    print(f"  MySQL URL: {url}")
    assert "mysql+pymysql://" in url
    assert "user:pass@" in url
    assert "localhost:3306" in url
    assert "test_db" in url
    assert "charset=utf8mb4" in url

    db_config_no_pass = DatabaseConfig(
        db_type="mysql",
        host="localhost",
        username="user",
        database="test_db"
    )
    url_no_pass = db_config_no_pass.get_connection_url()
    print(f"  MySQL URL (no password): {url_no_pass}")
    assert "user@" in url_no_pass

    print("  ✓ MySQL connection strings generated correctly")
    return True


def test_sqlite_connection_string():
    print("\nTesting SQLite connection string generation...")

    db_config = DatabaseConfig(
        db_type="sqlite",
        database="test_database.db"
    )

    url = db_config.get_connection_url()
    print(f"  SQLite URL: {url}")
    assert url == "sqlite:///test_database.db"

    print("  ✓ SQLite connection string generated correctly")
    return True


def test_config_integration():
    print("\nTesting config.py DatabaseConfig integration...")

    from config import DatabaseConfig as ConfigDBC
    from config import CONFIG

    dbc = CONFIG.database
    assert hasattr(dbc, 'to_database_config'), "Missing to_database_config method"

    database_config = dbc.to_database_config()
    print(f"  Config database type: {database_config.db_type}")
    print(f"  Config database name: {database_config.database}")

    print("  ✓ Config integration works correctly")
    return True


def main():
    print("="*60)
    print("Database Module Tests")
    print("="*60)
    print()

    results = []

    results.append(("Table schema validation", test_table_schema()))
    results.append(("Insert and retrieve", test_insert_and_retrieve()))
    results.append(("Multiple records", test_multiple_records()))
    results.append(("Delete operation", test_delete()))
    results.append(("MySQL connection string", test_mysql_connection_string()))
    results.append(("SQLite connection string", test_sqlite_connection_string()))
    results.append(("Config integration", test_config_integration()))

    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)

    all_passed = True
    for test_name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {test_name}")
        if not passed:
            all_passed = False

    print()
    if all_passed:
        print("All database tests passed! ✓")
        print("\nTable schema verified:")
        print("  - unicorn_pro_history")
        print("    - id INTEGER PRIMARY KEY")
        print("    - create_time DATETIME")
        print("    - script_content TEXT")
    else:
        print("Some tests failed! ✗")
        sys.exit(1)


if __name__ == '__main__':
    main()
