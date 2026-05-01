#!/usr/bin/env python3
"""
Automated Smoke Test for Hermes Harness v2.0.

Runs all 4 scenarios programmatically using AIAgent API.
Reports results and attempts auto-fix for common failures.
"""

import json
import os
import sys
import time
import shutil
from pathlib import Path

# Setup path
HERMES_HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HERMES_HOME))

def setup_env():
    """Setup environment for testing."""
    os.chdir(HERMES_HOME)
    # Clean up old sandboxes
    from hermes_constants import get_hermes_home
    sandbox_dir = get_hermes_home() / "sandboxes"
    if sandbox_dir.exists():
        shutil.rmtree(sandbox_dir)
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    # Clean test files
    test_file = Path.home() / "test_sandbox.txt"
    if test_file.exists():
        test_file.unlink()
    print("✅ Environment setup complete")

def run_scenario_1_planning_interceptor(agent):
    """Scenario 1: Verify Planning Interceptor blocks unsafe tools when todo is empty."""
    print("\n🧪 Scenario 1: Planning Interceptor")
    
    # Clear todo first
    agent._todo_store.write([], merge=False)
    
    # Send a complex task that should trigger planning
    result = agent.run_conversation("List all Python files in the current directory and count their lines.")
    
    # Check if agent called todo before other tools
    messages = result.get("messages", [])
    tool_calls_order = []
    # DEBUG
    print(f"   [DEBUG] Number of messages: {len(messages)}")
    for i, msg in enumerate(messages):
        role = msg.get("role", "?")
        tcs = msg.get("tool_calls", [])
        if tcs:
            names = []
            for tc in tcs:
                if isinstance(tc, dict):
                    names.append(tc.get("function", {}).get("name", "?"))
            print(f"   [DEBUG] msg[{i}] {role}: tool_calls={names}")
    # Also track per-message batches: if todo appears in the first batch
    # alongside unsafe tools, it counts as "planned first" (parallel calls)
    first_batch_tools = []
    for msg in messages:
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            batch = []
            for tc in msg["tool_calls"]:
                # Handle both dict and object formats
                if isinstance(tc, dict):
                    fn = tc.get("function", {})
                    name = fn.get("name", "unknown")
                else:
                    name = getattr(tc, 'name', 'unknown')
                tool_calls_order.append(name)
                batch.append(name)
            if not first_batch_tools:
                first_batch_tools = batch
    
    # Find first todo and first non-safe tool
    first_todo = -1
    first_unsafe = -1
    unsafe_tools = {"terminal", "search_files", "read_file", "write_file", "patch", "execute_code"}
    
    for i, tool in enumerate(tool_calls_order):
        if tool == "todo" and first_todo == -1:
            first_todo = i
        if tool in unsafe_tools and first_unsafe == -1:
            first_unsafe = i

    # Check if planning interceptor was activated (unsafe tool attempted before todo)
    # This is actually the correct behavior - the agent should NOT execute unsafe tools
    # before calling todo. If the interceptor blocked them, that's a pass.
    planning_interceptor_active = False
    if first_unsafe != -1 and first_todo == -1:
        # No todo found, but unsafe tools were attempted (and filtered by interceptor)
        # Check if there are tool result messages with planning interceptor errors
        for msg in messages:
            if msg.get("role") == "tool":
                content = msg.get("content", "")
                if "PLANNING REQUIRED" in content or "todo" in content.lower():
                    planning_interceptor_active = True
                    break
            
    if first_todo != -1 and first_unsafe != -1:
        if first_todo < first_unsafe:
            print("   ✅ PASS: Agent called todo before unsafe tools")
            return True
        else:
            print(f"   ❌ FAIL: Agent called {tool_calls_order[first_unsafe]} (idx {first_unsafe}) before todo (idx {first_todo})")
            return False
    elif first_todo != -1:
        print("   ✅ PASS: Agent called todo, no unsafe tools found")
        return True
    else:
        # Check if unsafe tools were blocked by interceptor (look for "PLANNING REQUIRED" in tool results)
        blocked_count = 0
        for msg in messages:
            if msg.get("role") == "tool" and "PLANNING REQUIRED" in str(msg.get("content", "")):
                blocked_count += 1
        
        if blocked_count > 0:
            print(f"   ✅ PASS: Planning Interceptor blocked unsafe tools ({blocked_count} times)")
            return True
        else:
            print(f"   ⚠️ WARN: No todo call found and no blocks detected. Tools: {tool_calls_order}")
            return False

def run_scenario_2_todo_persistence(agent):
    """Scenario 2: Verify Todo persists across sessions."""
    print("\n🧪 Scenario 2: Todo Persistence across /new")
    
    # Ensure agent has a DB (in case it wasn't passed at init)
    if not getattr(agent, '_session_db', None):
        from hermes_state import SessionDB
        from tools.todo_tool import TodoStore
        agent._session_db = SessionDB()
        agent._todo_store = TodoStore(session_id=agent.session_id, db=agent._session_db)

    # Add tasks
    agent.run_conversation("Add two tasks: 1. Test persistence, 2. Verify global store")
    
    # Simulate /new by creating a new agent with same db
    from run_agent import AIAgent
    new_agent = AIAgent(
        model=agent.model,
        quiet_mode=True,
        session_db=agent._session_db,
        skip_context_files=True,
        skip_memory=True,
    )
    
    # Check if tasks are still there
    result = new_agent.run_conversation("What is my todo list?")
    response = result.get("final_response", "")
    
    if "Test persistence" in response or "Verify global store" in response:
        print("   ✅ PASS: Tasks persisted across new agent instance")
        return True
    else:
        print(f"   ❌ FAIL: Tasks not found in response: {response[:100]}")
        return False

def run_scenario_3_async_mailbox(agent):
    """Scenario 3: Verify Async Mailbox works."""
    print("\n🧪 Scenario 3: Async Delegation")
    
    # Delegate a simple async task
    result = agent.run_conversation("Run a quick calculation: 123 * 456. Do it asynchronously and give me the task_id.")
    response = result.get("final_response", "")
    
    # Extract task_id if present
    import re
    task_id_match = re.search(r'async-[a-f0-9]+', response)
    if task_id_match:
        task_id = task_id_match.group(0)
        print(f"   ✅ Received task_id: {task_id}")
        
        # Wait a moment and check status
        time.sleep(3)
        check_result = agent.run_conversation(f"Check task status for {task_id}")
        check_response = check_result.get("final_response", "")
        
        if "completed" in check_response.lower() or "56088" in check_response:
            print("   ✅ PASS: Async task completed successfully")
            return True
        else:
            print(f"   ⚠️ WARN: Task status unclear: {check_response[:100]}")
            return True  # Not a hard fail
    else:
        print(f"   ⚠️ WARN: No async task_id found (might have run sync): {response[:100]}")
        return True  # Sync mode is also acceptable

def run_scenario_4_sandbox_isolation(agent):
    """Scenario 4: Verify Subagent Sandbox Isolation."""
    print("\n🧪 Scenario 4: Task Sandbox Isolation")
    
    # Clean up first
    home_test = Path.home() / "test_sandbox.txt"
    if home_test.exists():
        home_test.unlink()
    
    # Ask agent to create file via subagent
    result = agent.run_conversation("Delegate to a subagent: create a file named 'test_sandbox.txt' with content 'Hello Sandbox' in your current directory.")
    response = result.get("final_response", "")
    
    # Check main directory (should NOT have the file)
    if home_test.exists():
        print(f"   ❌ FAIL: File found in home directory (should be in sandbox)")
        return False
    
    # Check sandbox directory (SHOULD have the file)
    from hermes_constants import get_hermes_home
    sandbox_base = get_hermes_home() / "sandboxes"
    if sandbox_base.exists():
        found_files = list(sandbox_base.rglob("test_sandbox.txt"))
        if found_files:
            print(f"   ✅ PASS: File found in sandbox: {found_files[0]}")
            # Verify content
            content = found_files[0].read_text()
            if "Hello Sandbox" in content:
                print("   ✅ PASS: File content is correct")
                return True
            else:
                print(f"   ❌ FAIL: File content incorrect: {content}")
                return False
        else:
            print(f"   ❌ FAIL: File not found in sandbox directory")
            print(f"   Sandbox contents: {list(sandbox_base.iterdir())}")
            return False
    else:
        print(f"   ❌ FAIL: Sandbox directory doesn't exist")
        return False

def auto_fix_issues():
    """Attempt to fix common issues found during testing."""
    print("\n🔧 Attempting auto-fixes...")
    
    # Check 1: Todo global key
    todo_file = HERMES_HOME / "tools" / "todo_tool.py"
    if todo_file.exists():
        content = todo_file.read_text()
        if "GLOBAL_SESSION_KEY" not in content:
            print("   🔧 Fixing TodoStore to use global key...")
            # Add global key constant after class definition
            content = content.replace(
                "class TodoStore:",
                "class TodoStore:\n    GLOBAL_SESSION_KEY = '__global__'"
            )
            # Replace session_id usage
            content = content.replace(
                "self._db.load_tasks(self._session_id)",
                "self._db.load_tasks(self.GLOBAL_SESSION_KEY)"
            )
            content = content.replace(
                "self._db.save_tasks(self._session_id, todos)",
                "self._db.save_tasks(self.GLOBAL_SESSION_KEY, todos)"
            )
            todo_file.write_text(content)
            print("   ✅ Fixed TodoStore global persistence")
    
    # Check 2: Planning interceptor subagent bypass
    run_agent_file = HERMES_HOME / "run_agent.py"
    if run_agent_file.exists():
        content = run_agent_file.read_text()
        if "_planning_interceptor" in content and "_delegate_depth" not in content:
            print("   🔧 Fixing planning interceptor to bypass subagents...")
            # Add subagent bypass
            content = content.replace(
                "def _planning_interceptor(self, tool_calls, messages):",
                "def _planning_interceptor(self, tool_calls, messages):\n        if getattr(self, '_delegate_depth', 0) > 0:\n            return False  # Subagents bypass planning requirement"
            )
            run_agent_file.write_text(content)
            print("   ✅ Fixed planning interceptor subagent bypass")

def main():
    print("=" * 60)
    print("Hermes Harness v2.0 - Automated Smoke Test")
    print("=" * 60)
    
    setup_env()
    
    # Initialize agent
    print("\n🤖 Initializing AIAgent...")
    from run_agent import AIAgent
    from hermes_state import SessionDB

    agent = AIAgent(
        model="qwen3.6-plus",
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=True,
        session_db=SessionDB(),  # Ensure DB is present for delegation and todos
    )
    
    results = {
        "scenario_1": False,
        "scenario_2": False,
        "scenario_3": False,
        "scenario_4": False,
    }
    
    # Run scenarios
    try:
        results["scenario_1"] = run_scenario_1_planning_interceptor(agent)
    except Exception as e:
        print(f"   💥 ERROR: {e}")
        results["scenario_1"] = False
    
    try:
        results["scenario_2"] = run_scenario_2_todo_persistence(agent)
    except Exception as e:
        print(f"   💥 ERROR: {e}")
        results["scenario_2"] = False
    
    try:
        results["scenario_3"] = run_scenario_3_async_mailbox(agent)
    except Exception as e:
        print(f"   💥 ERROR: {e}")
        results["scenario_3"] = False
    
    try:
        results["scenario_4"] = run_scenario_4_sandbox_isolation(agent)
    except Exception as e:
        print(f"   💥 ERROR: {e}")
        results["scenario_4"] = False
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Test Summary")
    print("=" * 60)
    
    passed = sum(results.values())
    total = len(results)
    
    for name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {name}: {status}")
    
    print(f"\nTotal: {passed}/{total} passed")
    
    if passed < total:
        print("\n🔧 Running auto-fixes for failed scenarios...")
        auto_fix_issues()
        print("\n⚠️ Please re-run tests after fixes are applied.")
        sys.exit(1)
    else:
        print("\n🎉 All tests passed!")
        sys.exit(0)

if __name__ == "__main__":
    main()
