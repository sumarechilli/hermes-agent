
import sys
import os
sys.path.insert(0, '.')

# Minimal setup
from pathlib import Path
from run_agent import AIAgent
from hermes_constants import get_hermes_home

# Clean old artifacts
home_test = Path.home() / "test_sandbox.txt"
if home_test.exists():
    home_test.unlink()

sandbox_base = get_hermes_home() / "sandboxes"
if sandbox_base.exists():
    import shutil
    shutil.rmtree(sandbox_base)

print("--- Starting Scenario 4 Test (Worktree Isolation) ---")

# Initialize agent
agent = AIAgent(
    model="qwen3.6-plus",
    max_iterations=15,
    enabled_toolsets=["terminal", "file", "delegation", "todo"],
    quiet_mode=True
)

# Run delegation
result = agent.run_conversation(
    "Delegate to a subagent: create a file named 'test_sandbox.txt' with content 'Hello Sandbox' in your current directory."
)

print(f"\nAgent Response: {result.get('final_response', 'No response')}")

# Verification
failures = []
if home_test.exists():
    failures.append("File leaked to home directory!")

found_files = list(sandbox_base.rglob("test_sandbox.txt"))
if not found_files:
    failures.append(f"File not found in sandbox directory! Contents: {list(sandbox_base.iterdir()) if sandbox_base.exists() else 'Sandbox dir missing'}")
else:
    content = found_files[0].read_text()
    if "Hello Sandbox" not in content:
        failures.append(f"File content incorrect: {content}")
    else:
        print("✅ SUCCESS: File is isolated in sandbox with correct content.")
        # Verify worktree structure
        p = found_files[0].parent
        if (p / ".git").exists():
            print("✅ SUCCESS: Sandbox is a valid git worktree.")
        else:
            print(f"⚠️  Sandbox is a plain directory (not a worktree). Path: {p}")

if failures:
    print("\n".join(["❌ FAIL: " + f for f in failures]))
    sys.exit(1)
else:
    sys.exit(0)
