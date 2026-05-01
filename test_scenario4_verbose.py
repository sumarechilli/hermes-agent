
import sys
import os
sys.path.insert(0, '.')

from pathlib import Path
from run_agent import AIAgent
from hermes_constants import get_hermes_home

# Clean
home_test = Path.home() / "test_sandbox.txt"
if home_test.exists(): home_test.unlink()
sandbox_base = get_hermes_home() / "sandboxes"
if sandbox_base.exists():
    import shutil
    shutil.rmtree(sandbox_base)

print("--- Starting Scenario 4 Test (Verbose) ---")

# Verbose agent
agent = AIAgent(
    model="qwen3.6-plus",
    max_iterations=20,
    enabled_toolsets=["terminal", "file", "delegation", "todo"],
    quiet_mode=False  # SHOW OUTPUT
)

result = agent.run_conversation(
    "Delegate to a subagent: create a file named 'test_sandbox.txt' with content 'Hello Sandbox' in your current directory."
)

print(f"\n>>> Final Response: {result.get('final_response', 'None')}")
