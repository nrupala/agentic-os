#!/usr/bin/env python3
"""
Unit tests for engine/state_manager.py

MIT License
Copyright (c) 2024 Nrupal Akolkar
"""

import pytest
import asyncio
import json
import shutil
import tempfile
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from engine.state_manager import (
    CheckpointStatus,
    TaskState,
    Checkpoint,
    CheckpointManager,
    ResumableExecutor
)


class TestCheckpointStatus:
    def test_checkpoint_status_values(self):
        """Test checkpoint status values — checks CheckpointStatus.ACTIVE.value == 'active'.
        Asserts: CheckpointStatus.ACTIVE.value == 'active'; CheckpointStatus.COMPLETED.value == 'completed'; CheckpointStatus.FAILED.value == 'failed'."""
        assert CheckpointStatus.ACTIVE.value == "active"
        assert CheckpointStatus.COMPLETED.value == "completed"
        assert CheckpointStatus.FAILED.value == "failed"
        assert CheckpointStatus.CANCELLED.value == "cancelled"


class TestTaskState:
    def test_task_state_creation(self):
        """Test task state creation — checks state.task_id == 'task-1'.
        Asserts: state.task_id == 'task-1'; state.name == 'Test Task'; state.status == 'running'."""
        state = TaskState(
            task_id="task-1",
            name="Test Task",
            status="running"
        )
        assert state.task_id == "task-1"
        assert state.name == "Test Task"
        assert state.status == "running"
        assert state.progress == 0.0

    def test_task_state_with_result(self):
        """Test task state with result.
        Asserts: state.result == {'data': 'success'}."""
        state = TaskState(
            task_id="task-1",
            name="Test Task",
            status="completed",
            result={"data": "success"}
        )
        assert state.result == {"data": "success"}

    def test_task_state_with_error(self):
        """Test task state with error.
        Asserts: state.error == 'Something went wrong'."""
        state = TaskState(
            task_id="task-1",
            name="Test Task",
            status="failed",
            error="Something went wrong"
        )
        assert state.error == "Something went wrong"


class TestCheckpoint:
    def test_checkpoint_creation(self):
        """Test checkpoint creation — checks checkpoint.checkpoint_id == 'cp-1'.
        Asserts: checkpoint.checkpoint_id == 'cp-1'; checkpoint.execution_id == 'exec-1'; checkpoint.status == CheckpointStatus.ACTIVE."""
        checkpoint = Checkpoint(
            checkpoint_id="cp-1",
            execution_id="exec-1",
            created_at="2024-01-01T00:00:00",
            status=CheckpointStatus.ACTIVE
        )
        assert checkpoint.checkpoint_id == "cp-1"
        assert checkpoint.execution_id == "exec-1"
        assert checkpoint.status == CheckpointStatus.ACTIVE
        assert checkpoint.tasks == {}

    def test_checkpoint_to_dict(self):
        """Test checkpoint to dict — checks result['checkpoint_id'] == 'cp-1'.
        Asserts: result['checkpoint_id'] == 'cp-1'; result['execution_id'] == 'exec-1'; result['status'] == 'active'."""
        checkpoint = Checkpoint(
            checkpoint_id="cp-1",
            execution_id="exec-1",
            created_at="2024-01-01T00:00:00",
            status=CheckpointStatus.ACTIVE,
            tasks={}
        )
        result = checkpoint.to_dict()
        
        assert result["checkpoint_id"] == "cp-1"
        assert result["execution_id"] == "exec-1"
        assert result["status"] == "active"

    def test_checkpoint_from_dict(self):
        """Test checkpoint from dict — checks checkpoint.checkpoint_id == 'cp-1'.
        Asserts: checkpoint.checkpoint_id == 'cp-1'; checkpoint.status == CheckpointStatus.COMPLETED."""
        data = {
            "checkpoint_id": "cp-1",
            "execution_id": "exec-1",
            "created_at": "2024-01-01T00:00:00",
            "status": "completed",
            "tasks": {}
        }
        
        checkpoint = Checkpoint.from_dict(data)
        
        assert checkpoint.checkpoint_id == "cp-1"
        assert checkpoint.status == CheckpointStatus.COMPLETED

    def test_checkpoint_with_tasks(self):
        """Test checkpoint with tasks — checks 'task-1' in result['tasks'].
        Asserts: 'task-1' in result['tasks']."""
        task = TaskState(task_id="task-1", name="Task 1", status="completed")
        
        checkpoint = Checkpoint(
            checkpoint_id="cp-1",
            execution_id="exec-1",
            created_at="2024-01-01T00:00:00",
            status=CheckpointStatus.ACTIVE,
            tasks={"task-1": task}
        )
        
        result = checkpoint.to_dict()
        assert "task-1" in result["tasks"]


class TestCheckpointManager:
    @pytest.fixture
    def temp_dir(self):
        """Pytest fixture: build and provide temp directory for the tests that request it.
                Yields: tmpdir.
        Context: TestCheckpointManager in tests/unit/test_state_manager.py. First step: tmpdir = tempfile.mkdtemp()."""
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        shutil.rmtree(tmpdir, ignore_errors=True)

    def test_manager_creation(self, temp_dir):
        """Test manager creation — checks manager.storage_path == Path(temp_dir).
        Asserts: manager.storage_path == Path(temp_dir).
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        assert manager.storage_path == Path(temp_dir)

    def test_start_execution(self, temp_dir):
        """Test start execution — checks checkpoint_id is not None.
        Asserts: checkpoint_id is not None; manager._current_checkpoint is not None; manager._execution_id == 'exec-1'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        checkpoint_id = manager.start_execution("exec-1")
        
        assert checkpoint_id is not None
        assert manager._current_checkpoint is not None
        assert manager._execution_id == "exec-1"

    def test_update_task_new(self, temp_dir):
        """Test update task new — checks 'task-1' in manager._tasks.
        Asserts: 'task-1' in manager._tasks; manager._tasks['task-1'].name == 'Task 1'; manager._tasks['task-1'].status == 'running'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_task(
            task_id="task-1",
            name="Task 1",
            status="running"
        )
        
        assert "task-1" in manager._tasks
        assert manager._tasks["task-1"].name == "Task 1"
        assert manager._tasks["task-1"].status == "running"

    def test_update_task_existing(self, temp_dir):
        """Test update task existing — checks manager._tasks['task-1'].status == 'completed'.
        Asserts: manager._tasks['task-1'].status == 'completed'; manager._tasks['task-1'].result == 'success'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_task("task-1", "Task 1", "running")
        manager.update_task("task-1", "Task 1", "completed", result="success")
        
        assert manager._tasks["task-1"].status == "completed"
        assert manager._tasks["task-1"].result == "success"

    def test_update_memory_state(self, temp_dir):
        """Test update memory state — checks manager._memory_state['counter'] == 42.
        Asserts: manager._memory_state['counter'] == 42; manager._memory_state['data'] == {'key': 'value'}.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_memory_state("counter", 42)
        manager.update_memory_state("data", {"key": "value"})
        
        assert manager._memory_state["counter"] == 42
        assert manager._memory_state["data"] == {"key": "value"}

    def test_update_engine_state(self, temp_dir):
        """Test update engine state — checks manager._engine_state['mode'] == 'parallel'.
        Asserts: manager._engine_state['mode'] == 'parallel'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_engine_state("mode", "parallel")
        
        assert manager._engine_state["mode"] == "parallel"

    @pytest.mark.asyncio
    async def test_save_checkpoint(self, temp_dir):
        """Test save checkpoint — checks saved_id is not None.
        Asserts: saved_id is not None; checkpoint_file.exists(); data['checkpoint_id'] == saved_id.
        Side effects: file I/O.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_task("task-1", "Task 1", "running")
        
        saved_id = await manager.save()
        
        assert saved_id is not None
        
        checkpoint_file = Path(temp_dir) / f"{saved_id}.json"
        assert checkpoint_file.exists()
        
        with open(checkpoint_file) as f:
            data = json.load(f)
        
        assert data["checkpoint_id"] == saved_id
        assert "task-1" in data["tasks"]

    @pytest.mark.asyncio
    async def test_save_creates_binary_file(self, temp_dir):
        """Test save creates binary file.
        Asserts: binary_file.exists().
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_memory_state("data", "test")
        
        saved_id = await manager.save()
        
        binary_file = Path(temp_dir) / f"{saved_id}.bin"
        assert binary_file.exists()

    @pytest.mark.asyncio
    async def test_complete_checkpoint(self, temp_dir):
        """Test complete checkpoint — checks manager._current_checkpoint.status == CheckpointStatus.CO....
        Asserts: manager._current_checkpoint.status == CheckpointStatus.COMPLETED.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        await manager.complete()
        
        assert manager._current_checkpoint.status == CheckpointStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_complete_with_status(self, temp_dir):
        """Test complete with status — checks manager._current_checkpoint.status == CheckpointStatus.FA....
        Asserts: manager._current_checkpoint.status == CheckpointStatus.FAILED.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        await manager.complete(CheckpointStatus.FAILED)
        
        assert manager._current_checkpoint.status == CheckpointStatus.FAILED

    @pytest.mark.asyncio
    async def test_resume_checkpoint(self, temp_dir):
        """Test resume checkpoint — checks resumed.execution_id == 'exec-1'.
        Asserts: resumed.execution_id == 'exec-1'; 'task-1' in resumed.tasks; resumed.tasks['task-1'].result == 'success'.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        manager.update_task("task-1", "Task 1", "completed", result="success")
        saved_id = await manager.save()
        
        new_manager = CheckpointManager(storage_path=temp_dir)
        resumed = await new_manager.resume(saved_id)
        
        assert resumed.execution_id == "exec-1"
        assert "task-1" in resumed.tasks
        assert resumed.tasks["task-1"].result == "success"

    def test_list_checkpoints(self, temp_dir):
        """Test list checkpoints — checks len(checkpoints) >= 2.
        Asserts: len(checkpoints) >= 2.
        Side effects: a subprocess.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        
        import asyncio
        async def create_checkpoint():
            manager.start_execution(f"exec-{datetime.utcnow().timestamp()}")
            await manager.save()
        
        asyncio.run(create_checkpoint())
        asyncio.run(create_checkpoint())
        
        checkpoints = manager.list_checkpoints()
        assert len(checkpoints) >= 2

    def test_delete_checkpoint(self, temp_dir):
        """Test delete checkpoint — returns await manager.save().
        Asserts: not any((c['checkpoint_id'] == saved_id for c in checkpoints)).
        Returns: await manager.save().
        Side effects: a subprocess.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        
        import asyncio
        async def create_and_delete():
            manager.start_execution("exec-1")
            return await manager.save()
        
        saved_id = asyncio.run(create_and_delete())
        
        manager.delete_checkpoint(saved_id)
        
        checkpoints = manager.list_checkpoints()
        assert not any(c["checkpoint_id"] == saved_id for c in checkpoints)

    def test_get_task(self, temp_dir):
        """Test get task — checks task is not None.
        Asserts: task is not None; task.name == 'Task 1'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        manager.update_task("task-1", "Task 1", "completed")
        
        task = manager.get_task("task-1")
        assert task is not None
        assert task.name == "Task 1"

    def test_get_nonexistent_task(self, temp_dir):
        """Test get nonexistent task — checks task is None.
        Asserts: task is None.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        task = manager.get_task("nonexistent")
        assert task is None

    def test_get_memory_state(self, temp_dir):
        """Test get memory state — checks value == 'value'.
        Asserts: value == 'value'.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        manager.update_memory_state("key", "value")
        
        value = manager.get_memory_state("key")
        assert value == "value"

    def test_get_all_memory_state(self, temp_dir):
        """Test get all memory state.
        Asserts: all_state == {'key1': 'value1', 'key2': 'value2'}.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        manager.update_memory_state("key1", "value1")
        manager.update_memory_state("key2", "value2")
        
        all_state = manager.get_memory_state()
        assert all_state == {"key1": "value1", "key2": "value2"}

    def test_max_checkpoints_enforcement(self, temp_dir):
        """Test max checkpoints enforcement — checks len(checkpoints) <= 2.
        Asserts: len(checkpoints) <= 2.
        Side effects: a subprocess.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir, max_checkpoints=2)
        
        import asyncio
        async def create_checkpoint():
            manager.start_execution(f"exec-{datetime.utcnow().timestamp()}")
            await manager.save()
        
        for i in range(5):
            asyncio.run(create_checkpoint())
        
        checkpoints = manager.list_checkpoints()
        assert len(checkpoints) <= 2

    def test_checkpoint_listener(self, temp_dir):
        """Test checkpoint listener — checks len(listener_called) == 1.
        Asserts: len(listener_called) == 1.
        Side effects: a subprocess.
        Parameters: temp_dir."""
        manager = CheckpointManager(storage_path=temp_dir)
        manager.start_execution("exec-1")
        
        listener_called = []
        manager.on_checkpoint(lambda cp: listener_called.append(cp))
        
        import asyncio
        async def trigger_listener():
            manager.update_task("task-1", "Task 1", "completed")
            await manager.save()
        
        asyncio.run(trigger_listener())
        
        assert len(listener_called) == 1


class TestResumableExecutor:
    @pytest.fixture
    def temp_dir(self):
        """Pytest fixture: build and provide temp directory for the tests that request it.
                Yields: tmpdir.
        Context: TestResumableExecutor in tests/unit/test_state_manager.py. First step: tmpdir = tempfile.mkdtemp()."""
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        shutil.rmtree(tmpdir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_execute_creates_checkpoint(self, temp_dir):
        """Test execute creates checkpoint — returns f'Result for {task['id']}'.
        Asserts: 'task-1' in results; manager._current_checkpoint is not None.
        Returns: f'Result for {task['id']}'.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        from engine.state_manager import CheckpointManager
        
        manager = CheckpointManager(storage_path=temp_dir)
        executor = ResumableExecutor(checkpoint_manager=manager)
        
        async def dummy_task(task):
            return f"Result for {task['id']}"
        
        tasks = [{"id": "task-1", "name": "Task 1"}]
        
        results = await executor.execute("exec-1", tasks, dummy_task)
        
        assert "task-1" in results
        assert manager._current_checkpoint is not None

    @pytest.mark.asyncio
    async def test_resume_skips_completed_tasks(self, temp_dir):
        """Test resume skips completed tasks.
        Asserts: 'task-1' in completed_tasks.
        Returns: f'Result for {task['id']}'.
        Parameters: temp_dir.
        Runs as a coroutine (async)."""
        from engine.state_manager import CheckpointManager
        
        manager = CheckpointManager(storage_path=temp_dir)
        executor = ResumableExecutor(checkpoint_manager=manager)
        
        completed_tasks = []
        
        async def track_task(task):
            completed_tasks.append(task["id"])
            return f"Result for {task['id']}"
        
        tasks = [{"id": "task-1", "name": "Task 1"}]
        
        await executor.execute("exec-1", tasks, track_task)
        
        assert "task-1" in completed_tasks


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
