# Hermes Harness v2.0 Refactoring Plan

**Status**: Phase 1 - Initialization
**Status**: Phase 1 - In Progress (1.2 Done)

## Phase Roadmap

- [ ] **Phase 1: Todo-Driven Loop & Skill Injection**
  - [x] Modify `todo` tool to support persistent state (Task Graph).
  - [x] Implement "Planning Interceptor" in `run_agent.py` (Force plan before execution).
  - [ ] Refactor `prompt_builder.py` for Two-Layer Skill Injection.
  - [ ] **Gate**: `pytest` passes, Manual test of "Plan -> Execute".

- [ ] **Phase 2: Context Compact & Task Isolation**
  - [ ] Refactor `context_compressor.py` (Active vs Archived).
  - [ ] Implement Auto-Sandbox for `delegate_task` (Isolated `workdir`).
  - [ ] **Gate**: `pytest` passes, Long-context stability test.

- [ ] **Phase 3: Async Collaboration**
  - [ ] Implement Async Mailbox in `hermes_state.py`.
  - [ ] Update `delegate_tool.py` for Async modes.
  - [ ] **Gate**: Parallel execution test, Latency check.

## Current Focus
- Initializing Phase 1 environment.
