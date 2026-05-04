#!/usr/bin/env python3
"""Tests for todo tool persistence to SQLite."""

import json
import sys
import tempfile
from pathlib import Path

# Ensure the repo root is on the path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hermes_state import SessionDB
from tools.todo_tool import TodoStore, todo_tool, VALID_STATUSES


def _make_db():
    """Create a SessionDB backed by a temp file."""
    tmp = tempfile.mktemp(suffix=".db")
    return SessionDB(Path(tmp))


class DummyTodoStore(TodoStore):
    """TodoStore with an exposed _items for testing."""
    pass


def test_todo_store_in_memory():
    """Test that TodoStore works in memory-only mode (no DB)."""
    store = TodoStore()
    assert not store.has_items()

    items = store.write([
        {"id": "1", "content": "Task A", "status": "pending"},
        {"id": "2", "content": "Task B", "status": "pending"},
    ])
    assert len(items) == 2
    assert store.has_items()

    read_items = store.read()
    assert len(read_items) == 2
    assert read_items[0]["id"] == "1"
    assert read_items[1]["id"] == "2"
    print("  [PASS] test_todo_store_in_memory")


def test_todo_store_persist_and_load():
    """Test that todos survive a DB round-trip."""
    db = _make_db()
    session_id = "test-session-persist"

    # Create store with DB
    store = TodoStore(session_id=session_id, db=db)
    store.write([
        {"id": "a", "content": "Do something", "status": "pending"},
        {"id": "b", "content": "Do another", "status": "in_progress"},
    ])

    # New store instance should load from DB
    store2 = TodoStore(session_id=session_id, db=db)
    items = store2.read()
    assert len(items) == 2
    assert items[0]["id"] == "a"
    assert items[0]["status"] == "pending"
    assert items[1]["id"] == "b"
    assert items[1]["status"] == "in_progress"

    # Update via store2 and check store3
    store2.write([
        {"id": "a", "content": "Do something", "status": "completed"},
        {"id": "b", "content": "Do another", "status": "completed"},
    ])

    store3 = TodoStore(session_id=session_id, db=db)
    items3 = store3.read()
    assert items3[0]["status"] == "completed"
    assert items3[1]["status"] == "completed"

    db.close()
    print("  [PASS] test_todo_store_persist_and_load")


def test_todo_store_merge_mode():
    """Test merge mode with DB persistence."""
    db = _make_db()
    session_id = "test-session-merge"

    store = TodoStore(session_id=session_id, db=db)
    store.write([
        {"id": "1", "content": "Task 1", "status": "pending"},
        {"id": "2", "content": "Task 2", "status": "pending"},
    ])

    # Merge update
    store.write([
        {"id": "1", "content": "Task 1 updated", "status": "in_progress"},
    ], merge=True)

    items = store.read()
    assert len(items) == 2
    assert items[0]["content"] == "Task 1 updated"
    assert items[0]["status"] == "in_progress"
    assert items[1]["content"] == "Task 2"
    assert items[1]["status"] == "pending"

    # Verify persistence
    store2 = TodoStore(session_id=session_id, db=db)
    items2 = store2.read()
    assert len(items2) == 2
    assert items2[0]["content"] == "Task 1 updated"

    db.close()
    print("  [PASS] test_todo_store_merge_mode")


def test_todo_store_session_isolation():
    """Test that different sessions don't share todos."""
    db = _make_db()

    store_a = TodoStore(session_id="session-a", db=db)
    store_a.write([{"id": "a1", "content": "A task", "status": "pending"}])

    store_b = TodoStore(session_id="session-b", db=db)
    store_b.write([{"id": "b1", "content": "B task", "status": "pending"}])

    # Reload both
    store_a2 = TodoStore(session_id="session-a", db=db)
    store_b2 = TodoStore(session_id="session-b", db=db)

    assert len(store_a2.read()) == 1
    assert store_a2.read()[0]["id"] == "a1"
    assert len(store_b2.read()) == 1
    assert store_b2.read()[0]["id"] == "b1"

    db.close()
    print("  [PASS] test_todo_store_session_isolation")


def test_todo_store_no_db_fallback():
    """Test that TodoStore works without a DB (backward compat)."""
    store = TodoStore()  # No args
    store.write([{"id": "x", "content": "No DB task", "status": "pending"}])
    assert store.has_items()
    assert len(store.read()) == 1
    print("  [PASS] test_todo_store_no_db_fallback")


def test_todo_tool_function():
    """Test the todo_tool wrapper function."""
    store = TodoStore()
    result = todo_tool(
        todos=[{"id": "1", "content": "Test", "status": "pending"}],
        store=store,
    )
    data = json.loads(result)
    assert "todos" in data
    assert len(data["todos"]) == 1
    assert data["summary"]["pending"] == 1

    # Read
    result2 = todo_tool(store=store)
    data2 = json.loads(result2)
    assert len(data2["todos"]) == 1
    print("  [PASS] test_todo_tool_function")


def test_format_for_injection():
    """Test format_for_injection method."""
    store = TodoStore()
    store.write([
        {"id": "1", "content": "Done task", "status": "completed"},
        {"id": "2", "content": "Active task", "status": "in_progress"},
        {"id": "3", "content": "Pending task", "status": "pending"},
    ])
    text = store.format_for_injection()
    assert text is not None
    assert "[>]" in text  # in_progress marker
    assert "[ ]" in text  # pending marker
    assert "[x]" not in text  # completed should not appear as individual items

    # All completed → shows summary only (v2 behavior)
    store.write([{"id": "1", "content": "All done", "status": "completed"}])
    text = store.format_for_injection()
    assert text is not None
    assert "1 项已完成" in text
    assert "All done" not in text  # content should NOT appear
    print("  [PASS] test_format_for_injection")


def test_db_save_tasks_direct():
    """Test SessionDB.save_tasks / load_tasks directly."""
    db = _make_db()
    session = "direct-test-session"

    # Load empty
    tasks = db.load_tasks(session)
    assert tasks == []

    # Save tasks
    db.save_tasks(session, [
        {"id": "t1", "content": "Direct save 1", "status": "pending"},
        {"id": "t2", "content": "Direct save 2", "status": "in_progress"},
    ])

    # Load back
    tasks = db.load_tasks(session)
    assert len(tasks) == 2
    assert tasks[0]["id"] == "t1"
    assert tasks[1]["id"] == "t2"
    assert tasks[1]["status"] == "in_progress"

    # Overwrite replaces
    db.save_tasks(session, [
        {"id": "t3", "content": "New only", "status": "pending"},
    ])
    tasks = db.load_tasks(session)
    assert len(tasks) == 1
    assert tasks[0]["id"] == "t3"

    db.close()
    print("  [PASS] test_db_save_tasks_direct")


def test_sort_order_preserved():
    """Test that list order is preserved via sort_order."""
    db = _make_db()
    session = "order-test"

    store = TodoStore(session_id=session, db=db)
    store.write([
        {"id": "first", "content": "First", "status": "pending"},
        {"id": "second", "content": "Second", "status": "pending"},
        {"id": "third", "content": "Third", "status": "pending"},
    ])

    # Reload and verify order
    store2 = TodoStore(session_id=session, db=db)
    items = store2.read()
    assert items[0]["id"] == "first"
    assert items[1]["id"] == "second"
    assert items[2]["id"] == "third"

    db.close()
    print("  [PASS] test_sort_order_preserved")


if __name__ == "__main__":
    print("Running todo persistence tests...")
    test_todo_store_in_memory()
    test_todo_store_persist_and_load()
    test_todo_store_merge_mode()
    test_todo_store_session_isolation()
    test_todo_store_no_db_fallback()
    test_todo_tool_function()
    test_format_for_injection()
    test_db_save_tasks_direct()
    test_sort_order_preserved()
    print("\nAll tests passed!")
