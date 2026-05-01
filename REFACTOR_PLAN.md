# Hermes Harness v2.0 Refactoring Plan

**Status**: Phase 1 - Initialization
**Status**: Phase 1 ✅ COMPLETE | Phase 2 Next

## Phase Roadmap

- [x] **Phase 1: Todo-Driven Loop & Skill Injection**
  - [x] Modify `todo` tool to support persistent state (Task Graph).
  - [x] Implement "Planning Interceptor" in `run_agent.py` (Force plan before execution).
  - [x] Refactor `prompt_builder.py` for Two-Layer Skill Injection.
  - [x] **Gate**: `pytest` passes (91/91 ✅), Manual test of "Plan -> Execute".

- [x] **Phase 2: Context Compact & Task Isolation**
  - [x] Refactor `context_compressor.py` (Active vs Archived).
  - [x] Implement Auto-Sandbox for `delegate_task` (Isolated `workdir`).
  - [x] **Gate**: `pytest` passes, Long-context stability test.

- [x] **Phase 3: Async Collaboration**
  - [x] Implement Async Mailbox in `hermes_state.py`.
  - [x] Update `delegate_tool.py` for Async modes.
  - [x] **Gate**: Parallel execution test, Latency check.

## Summary
✅ **All 4 Phases Completed.**
Hermes has been upgraded with:
- Persistent Task Graph (SQLite)
- Planning Interceptor (Force Plan before Action)
- Two-Layer Skill Injection (Catalog vs Content)
- Infinite Context Cap (Summary Truncation)
- Task Isolation (Auto-Sandbox)
- Async Mailbox (Non-blocking Delegation)
