#!/usr/bin/env python3
"""
agentic-OS State Manager
========================
Checkpoint/resume for long-running executions

MIT License
Copyright (c) 2024 Nrupal Akolkar
"""

import asyncio
import json
import hashlib
import pickle
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Set, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


def _get_encryptor():
    """Lazy-load encryption module."""
    try:
        from omega_phase_encryptor import OmegaPhaseEncryptor
        return OmegaPhaseEncryptor("state_manager")
    except ImportError:
        return None

_ENCRYPTOR = None


class CheckpointStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskState:
    task_id: str
    name: str
    status: str
    result: Any = None
    error: Optional[str] = None
    progress: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    attempts: int = 0


@dataclass
class Checkpoint:
    checkpoint_id: str
    execution_id: str
    created_at: str
    status: CheckpointStatus
    tasks: Dict[str, TaskState] = field(default_factory=dict)
    memory_state: Dict[str, Any] = field(default_factory=dict)
    engine_state: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, Any] = field(default_factory=dict)
    version: str = "1.0"
    
    def to_dict(self) -> Dict[str, Any]:
        """To dict — returns {'checkpoint_id': self.checkpoint_id, 'execution_id': sel....
        Returns: {'checkpoint_id': self.checkpoint_id, 'execution_id': self.execution_id, 'created_at'....
        Calls: asdict(), self.tasks.items()."""
        return {
            "checkpoint_id": self.checkpoint_id,
            "execution_id": self.execution_id,
            "created_at": self.created_at,
            "status": self.status.value,
            "tasks": {k: asdict(v) for k, v in self.tasks.items()},
            "memory_state": self.memory_state,
            "engine_state": self.engine_state,
            "metrics": self.metrics,
            "version": self.version
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Checkpoint":
        """From dict — returns cls(checkpoint_id=data['checkpoint_id'], execution_id=dat....
        Returns: cls(checkpoint_id=data['checkpoint_id'], execution_id=data['execution_id'], created_a....
        Calls: cls(), TaskState(), items(), CheckpointStatus(), data.get().
        Parameters: data (Dict[str, Any])."""
        tasks = {
            k: TaskState(**v) for k, v in data.get("tasks", {}).items()
        }
        return cls(
            checkpoint_id=data["checkpoint_id"],
            execution_id=data["execution_id"],
            created_at=data["created_at"],
            status=CheckpointStatus(data["status"]),
            tasks=tasks,
            memory_state=data.get("memory_state", {}),
            engine_state=data.get("engine_state", {}),
            metrics=data.get("metrics", {}),
            version=data.get("version", "1.0")
        )


class CheckpointManager:
    def __init__(
        self,
        storage_path: str = ".checkpoints",
        max_checkpoints: int = 10,
        auto_save_interval: float = 30.0
    ):
        """Initialise a CheckpointManager instance. Sets self.storage_path, self.max_checkpoints, self.auto_save_interval, self._dirty.
        Calls: Path(), self.storage_path.mkdir().
        Parameters: storage_path (str), default '.checkpoints'; max_checkpoints (int), default 10; auto_save_interval (float), default 30.0."""
        self.storage_path = Path(storage_path)
        self.max_checkpoints = max_checkpoints
        self.auto_save_interval = auto_save_interval
        
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self._current_checkpoint: Optional[Checkpoint] = None
        self._execution_id: Optional[str] = None
        self._tasks: Dict[str, TaskState] = {}
        self._memory_state: Dict[str, Any] = {}
        self._engine_state: Dict[str, Any] = {}
        self._dirty = False
        self._auto_save_task: Optional[asyncio.Task] = None
        self._listeners: List[Callable[[Checkpoint], None]] = []
    
    def start_execution(self, execution_id: str) -> str:
        """Start execution — returns checkpoint_id.
        Returns: checkpoint_id.
        Updates instance state: self._execution_id, self._current_checkpoint, self._tasks, self._memory_state, self._engine_state, self._dirty.
        Side effects: logging.
        Calls: Checkpoint(), self._start_auto_save(), hexdigest(), isoformat(), hashlib.sha256().
        Parameters: execution_id (str)."""
        checkpoint_id = hashlib.sha256(
            f"{execution_id}_{datetime.utcnow().isoformat()}".encode()
        ).hexdigest()[:16]
        
        self._execution_id = execution_id
        self._current_checkpoint = Checkpoint(
            checkpoint_id=checkpoint_id,
            execution_id=execution_id,
            created_at=datetime.utcnow().isoformat(),
            status=CheckpointStatus.ACTIVE
        )
        self._tasks = {}
        self._memory_state = {}
        self._engine_state = {}
        self._dirty = True
        
        self._start_auto_save()
        
        logger.info(f"Started execution {execution_id} with checkpoint {checkpoint_id}")
        return checkpoint_id
    
    def update_task(
        self,
        task_id: str,
        name: str,
        status: str,
        result: Any = None,
        error: Optional[str] = None,
        progress: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Update task — updates self._dirty.
        Updates instance state: self._dirty.
        Calls: TaskState(), task.metadata.update(), isoformat(), datetime.utcnow().
        Parameters: task_id (str); name (str); status (str); result (Any), default None; error (Optional[str]), default None; progress (float), default 0.0; metadata (Optional[Dict[str, Any]]), default None."""
        if task_id in self._tasks:
            task = self._tasks[task_id]
            task.status = status
            task.result = result
            task.error = error
            task.progress = progress
            if metadata:
                task.metadata.update(metadata)
            
            if status in ("completed", "failed", "cancelled"):
                task.completed_at = datetime.utcnow().isoformat()
        else:
            self._tasks[task_id] = TaskState(
                task_id=task_id,
                name=name,
                status=status,
                result=result,
                error=error,
                progress=progress,
                metadata=metadata or {},
                started_at=datetime.utcnow().isoformat()
            )
        
        self._dirty = True
    
    def update_memory_state(self, key: str, value: Any):
        """Update memory state — updates self._dirty.
        Updates instance state: self._dirty.
        Parameters: key (str); value (Any)."""
        self._memory_state[key] = value
        self._dirty = True
    
    def update_engine_state(self, key: str, value: Any):
        """Update engine state — updates self._dirty.
        Updates instance state: self._dirty.
        Parameters: key (str); value (Any)."""
        self._engine_state[key] = value
        self._dirty = True
    
    def set_metrics(self, metrics: Dict[str, Any]):
        """Set metrics — updates self._dirty.
        Updates instance state: self._dirty.
        Parameters: metrics (Dict[str, Any])."""
        if self._current_checkpoint:
            self._current_checkpoint.metrics = metrics
            self._dirty = True
    
    async def save(self, force: bool = False) -> Optional[str]:
        """Save — returns self._current_checkpoint.checkpoint_id.
        Returns: self._current_checkpoint.checkpoint_id.
        Updates instance state: self._dirty.
        Side effects: file I/O, logging.
        Calls: self._tasks.copy(), self._memory_state.copy(), self._engine_state.copy(), json.dumps(), self._enforce_max_checkpoints().
        Parameters: force (bool), default False.
        Runs as a coroutine (async)."""
        global _ENCRYPTOR
        if not self._current_checkpoint or not self._dirty and not force:
            return None

        self._current_checkpoint.tasks = self._tasks.copy()
        self._current_checkpoint.memory_state = self._memory_state.copy()
        self._current_checkpoint.engine_state = self._engine_state.copy()

        checkpoint_path = self.storage_path / f"{self._current_checkpoint.checkpoint_id}.json"
        checkpoint_path_enc = self.storage_path / f"{self._current_checkpoint.checkpoint_id}.enc"

        data = json.dumps(self._current_checkpoint.to_dict(), indent=2, default=str)

        if _ENCRYPTOR is None:
            _ENCRYPTOR = _get_encryptor()

        if _ENCRYPTOR:
            try:
                _ENCRYPTOR.encrypt_string(data, self._current_checkpoint.checkpoint_id)
                logger.info(f"Encrypted checkpoint {self._current_checkpoint.checkpoint_id}")
                self._dirty = False
                self._enforce_max_checkpoints()
                return self._current_checkpoint.checkpoint_id
            except Exception as e:
                logger.warning(f"Encryption failed, falling back to plaintext: {e}")

        with open(checkpoint_path, "w") as f:
            json.dump(self._current_checkpoint.to_dict(), f, indent=2, default=str)

        await self._save_binaries()

        self._dirty = False
        self._enforce_max_checkpoints()

        for listener in self._listeners:
            try:
                listener(self._current_checkpoint)
            except Exception as e:
                logger.error(f"Checkpoint listener error: {e}")

        logger.info(f"Saved checkpoint {self._current_checkpoint.checkpoint_id}")
        return self._current_checkpoint.checkpoint_id
    
    async def _save_binaries(self):
        """Save binaries — works through json.dumps().
        Side effects: file I/O.
        Calls: json.dumps(), _get_encryptor(), open(), pickle.dump(), _ENCRYPTOR.encrypt_string().
        Runs as a coroutine (async)."""
        global _ENCRYPTOR
        if self._memory_state or self._engine_state:
            binary_path = self.storage_path / f"{self._current_checkpoint.checkpoint_id}.bin"
            binary_path_enc = self.storage_path / f"{self._current_checkpoint.checkpoint_id}.bin.enc"

            data = json.dumps({
                "memory_state": self._memory_state,
                "engine_state": self._engine_state
            }, default=str)

            if _ENCRYPTOR is None:
                _ENCRYPTOR = _get_encryptor()

            if _ENCRYPTOR:
                try:
                    _ENCRYPTOR.encrypt_string(data, f"{self._current_checkpoint.checkpoint_id}_bin")
                    return
                except Exception:
                    pass

            with open(binary_path, "wb") as f:
                pickle.dump({
                    "memory_state": self._memory_state,
                    "engine_state": self._engine_state
                }, f)
    
    def _enforce_max_checkpoints(self):
        """Enforce max checkpoints — works through sorted().
        Side effects: logging.
        Calls: sorted(), old_checkpoint.unlink(), binary_path.unlink(), binary_path_enc.unlink(), list()."""
        all_checkpoints = sorted(
            list(self.storage_path.glob("*.json")) + list(self.storage_path.glob("*.enc")),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        for old_checkpoint in all_checkpoints[self.max_checkpoints:]:
            checkpoint_id = old_checkpoint.stem
            binary_path = self.storage_path / f"{checkpoint_id}.bin"
            binary_path_enc = self.storage_path / f"{checkpoint_id}.bin.enc"

            old_checkpoint.unlink(missing_ok=True)
            binary_path.unlink(missing_ok=True)
            binary_path_enc.unlink(missing_ok=True)

            logger.info(f"Removed old checkpoint {checkpoint_id}")
    
    def _start_auto_save(self):
        """Start auto save — updates self._auto_save_task.
        Updates instance state: self._auto_save_task.
        Calls: asyncio.create_task(), self._auto_save_task.cancel(), asyncio.get_running_loop(), auto_save_loop(), asyncio.sleep()."""
        if self._auto_save_task:
            self._auto_save_task.cancel()
        
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        
        async def auto_save_loop():
            while True:
                await asyncio.sleep(self.auto_save_interval)
                if self._dirty:
                    await self.save()
        
        self._auto_save_task = asyncio.create_task(auto_save_loop())
    
    def stop_auto_save(self):
        """Stop auto save — updates self._auto_save_task.
        Updates instance state: self._auto_save_task.
        Calls: self._auto_save_task.cancel()."""
        if self._auto_save_task:
            self._auto_save_task.cancel()
            self._auto_save_task = None
    
    async def complete(self, status: CheckpointStatus = CheckpointStatus.COMPLETED):
        """Complete — works through self.stop_auto_save().
        Calls: self.stop_auto_save(), self.save().
        Parameters: status (CheckpointStatus), default CheckpointStatus.COMPLETED.
        Runs as a coroutine (async)."""
        if self._current_checkpoint:
            self._current_checkpoint.status = status
            await self.save(force=True)
            self.stop_auto_save()
    
    async def resume(self, checkpoint_id: str) -> Checkpoint:
        """Resume — returns self._current_checkpoint.
        Returns: self._current_checkpoint.
        Raises: FileNotFoundError.
        Updates instance state: self._current_checkpoint, self._execution_id, self._tasks, self._memory_state, self._engine_state, self._dirty.
        Side effects: file I/O, logging.
        Calls: Checkpoint.from_dict(), self._current_checkpoint.tasks.copy(), self._current_checkpoint.memory_state...(), self._current_checkpoint.engine_state...(), _get_encryptor().
        Parameters: checkpoint_id (str).
        Runs as a coroutine (async)."""
        global _ENCRYPTOR
        checkpoint_path = self.storage_path / f"{checkpoint_id}.json"
        checkpoint_path_enc = self.storage_path / f"{checkpoint_id}.enc"

        if _ENCRYPTOR is None:
            _ENCRYPTOR = _get_encryptor()

        data = None

        if _ENCRYPTOR and checkpoint_path_enc.exists():
            try:
                decrypted = _ENCRYPTOR.decrypt_string(checkpoint_id)
                data = json.loads(decrypted)
            except Exception as e:
                logger.warning(f"Encrypted checkpoint load failed: {e}")

        if not data and not checkpoint_path.exists():
            raise FileNotFoundError(f"Checkpoint {checkpoint_id} not found")

        if not data:
            with open(checkpoint_path) as f:
                data = json.load(f)

        self._current_checkpoint = Checkpoint.from_dict(data)
        self._execution_id = self._current_checkpoint.execution_id
        self._tasks = self._current_checkpoint.tasks.copy()
        self._memory_state = self._current_checkpoint.memory_state.copy()
        self._engine_state = self._current_checkpoint.engine_state.copy()

        binary_path = self.storage_path / f"{checkpoint_id}.bin"
        binary_path_enc = self.storage_path / f"{checkpoint_id}.bin.enc"

        if _ENCRYPTOR and binary_path_enc.exists():
            try:
                decrypted = _ENCRYPTOR.decrypt_string(f"{checkpoint_id}_bin")
                bin_data = json.loads(decrypted)
                self._memory_state = bin_data.get("memory_state", {})
                self._engine_state = bin_data.get("engine_state", {})
            except Exception:
                pass
        elif binary_path.exists():
            with open(binary_path, "rb") as f:
                bin_data = pickle.load(f)
                self._memory_state = bin_data.get("memory_state", {})
                self._engine_state = bin_data.get("engine_state", {})

        self._dirty = False
        logger.info(f"Resumed execution from checkpoint {checkpoint_id}")

        return self._current_checkpoint
    
    def list_checkpoints(self) -> List[Dict[str, Any]]:
        """List checkpoints — returns sorted(checkpoints, key=lambda x: x['created_at'], revers....
        Returns: sorted(checkpoints, key=lambda x: x['created_at'], reverse=True).
        Side effects: file I/O, logging.
        Calls: self.storage_path.glob(), sorted(), checkpoints.append(), open(), json.load()."""
        checkpoints = []
        for path in self.storage_path.glob("*.json"):
            try:
                with open(path) as f:
                    data = json.load(f)
                checkpoints.append({
                    "checkpoint_id": data["checkpoint_id"],
                    "execution_id": data["execution_id"],
                    "created_at": data["created_at"],
                    "status": data["status"],
                    "task_count": len(data.get("tasks", {}))
                })
            except Exception as e:
                logger.error(f"Error reading checkpoint {path}: {e}")
        
        return sorted(checkpoints, key=lambda x: x["created_at"], reverse=True)
    
    def delete_checkpoint(self, checkpoint_id: str):
        """Delete checkpoint — works through checkpoint_path.unlink().
        Side effects: logging.
        Calls: checkpoint_path.unlink(), binary_path.unlink().
        Parameters: checkpoint_id (str)."""
        checkpoint_path = self.storage_path / f"{checkpoint_id}.json"
        binary_path = self.storage_path / f"{checkpoint_id}.bin"
        
        checkpoint_path.unlink(missing_ok=True)
        binary_path.unlink(missing_ok=True)
        
        logger.info(f"Deleted checkpoint {checkpoint_id}")
    
    def on_checkpoint(self, listener: Callable[[Checkpoint], None]):
        """On checkpoint — works through self._listeners.append().
        Calls: self._listeners.append().
        Parameters: listener (Callable[[Checkpoint], None])."""
        self._listeners.append(listener)
    
    def get_current_checkpoint(self) -> Optional[Checkpoint]:
        """Get current checkpoint — returns self._current_checkpoint.
        Returns: self._current_checkpoint."""
        return self._current_checkpoint
    
    def get_task(self, task_id: str) -> Optional[TaskState]:
        """Get task — returns self._tasks.get(task_id).
                Returns: self._tasks.get(task_id).
                Calls: self._tasks.get().
                Parameters: task_id (str).
        Context: CheckpointManager in engine/state_manager.py. First step: return self._tasks.get(task_id)."""
        return self._tasks.get(task_id)
    
    def get_all_tasks(self) -> Dict[str, TaskState]:
        """Get all tasks — returns self._tasks.copy().
        Returns: self._tasks.copy().
        Calls: self._tasks.copy()."""
        return self._tasks.copy()
    
    def get_memory_state(self, key: Optional[str] = None) -> Any:
        """Get memory state — works through self._memory_state.copy().
        Returns: self._memory_state.copy(); self._memory_state.get(key).
        Calls: self._memory_state.copy(), self._memory_state.get().
        Parameters: key (Optional[str]), default None."""
        if key:
            return self._memory_state.get(key)
        return self._memory_state.copy()
    
    def get_engine_state(self, key: Optional[str] = None) -> Any:
        """Get engine state — works through self._engine_state.copy().
        Returns: self._engine_state.copy(); self._engine_state.get(key).
        Calls: self._engine_state.copy(), self._engine_state.get().
        Parameters: key (Optional[str]), default None."""
        if key:
            return self._engine_state.get(key)
        return self._engine_state.copy()


class ResumableExecutor:
    def __init__(
        self,
        checkpoint_manager: Optional[CheckpointManager] = None,
        auto_checkpoint: bool = True,
        checkpoint_interval: float = 30.0
    ):
        """Initialise a ResumableExecutor instance. Sets self.checkpoint_manager, self.auto_checkpoint.
        Calls: set(), CheckpointManager().
        Parameters: checkpoint_manager (Optional[CheckpointManager]), default None; auto_checkpoint (bool), default True; checkpoint_interval (float), default 30.0."""
        self.checkpoint_manager = checkpoint_manager or CheckpointManager(
            auto_save_interval=checkpoint_interval
        )
        self.auto_checkpoint = auto_checkpoint
        self._execution_id: Optional[str] = None
        self._checkpoint_id: Optional[str] = None
        self._completed_tasks: Set[str] = set()
        self._task_results: Dict[str, Any] = {}
    
    async def execute(
        self,
        execution_id: str,
        tasks: List[Dict[str, Any]],
        executor_func: Callable
    ) -> Dict[str, Any]:
        """Execute — invokes the executor_func callable and returns its result.
        Returns: self._task_results.
        Updates instance state: self._execution_id, self._checkpoint_id.
        Side effects: logging.
        Calls: self.checkpoint_manager.start_execution(), self.checkpoint_manager.on_checkpoint(), self.checkpoint_manager.update_task(), self.checkpoint_manager.complete(), self._completed_tasks.add().
        Parameters: execution_id (str); tasks (List[Dict[str, Any]]); executor_func (Callable).
        Runs as a coroutine (async)."""
        self._execution_id = execution_id
        
        self._checkpoint_id = self.checkpoint_manager.start_execution(execution_id)
        
        if self.auto_checkpoint:
            self.checkpoint_manager.on_checkpoint(self._on_checkpoint)
        
        for task_data in tasks:
            task_id = task_data["id"]
            
            if task_id in self._completed_tasks:
                logger.info(f"Skipping completed task {task_id}")
                continue
            
            self.checkpoint_manager.update_task(
                task_id=task_id,
                name=task_data.get("name", task_id),
                status="running"
            )
            
            try:
                result = await executor_func(task_data)
                
                self._task_results[task_id] = result
                self._completed_tasks.add(task_id)
                
                self.checkpoint_manager.update_task(
                    task_id=task_id,
                    name=task_data.get("name", task_id),
                    status="completed",
                    result=result
                )
                
                await self.checkpoint_manager.save()
                
            except Exception as e:
                self.checkpoint_manager.update_task(
                    task_id=task_id,
                    name=task_data.get("name", task_id),
                    status="failed",
                    error=str(e)
                )
                await self.checkpoint_manager.save()
                raise
        
        await self.checkpoint_manager.complete()
        return self._task_results
    
    def _on_checkpoint(self, checkpoint: Checkpoint):
        """On checkpoint.
        Side effects: logging.
        Parameters: checkpoint (Checkpoint)."""
        logger.info(f"Checkpoint saved: {checkpoint.checkpoint_id}")
    
    async def resume(self, checkpoint_id: str, executor_func: Callable) -> Dict[str, Any]:
        """Resume — returns self._task_results.
        Returns: self._task_results.
        Updates instance state: self._execution_id, self._checkpoint_id.
        Side effects: logging.
        Calls: checkpoint.tasks.items(), self.checkpoint_manager.resume(), self._completed_tasks.add(), len(), self.execute().
        Parameters: checkpoint_id (str); executor_func (Callable).
        Runs as a coroutine (async)."""
        checkpoint = await self.checkpoint_manager.resume(checkpoint_id)
        
        self._execution_id = checkpoint.execution_id
        self._checkpoint_id = checkpoint_id
        
        for task_id, task_state in checkpoint.tasks.items():
            if task_state.status == "completed":
                self._completed_tasks.add(task_id)
                self._task_results[task_id] = task_state.result
        
        logger.info(f"Resuming execution with {len(self._completed_tasks)} completed tasks")
        
        pending_tasks = [
            {"id": tid, "name": ts.name}
            for tid, ts in checkpoint.tasks.items()
            if ts.status not in ("completed", "failed", "cancelled")
        ]
        
        if pending_tasks:
            try:
                await self.execute(
                    self._execution_id,
                    pending_tasks,
                    executor_func
                )
            except Exception as e:
                logger.error(f"Error during resume: {e}")
                await self.checkpoint_manager.complete(CheckpointStatus.FAILED)
                raise
        
        return self._task_results


if __name__ == "__main__":
    import asyncio
    
    async def main():
        print("=" * 60)
        print("agentic-OS State Manager Demo")
        print("=" * 60)
        
        manager = CheckpointManager(storage_path=".test_checkpoints")
        
        exec_id = "demo-execution-001"
        checkpoint_id = manager.start_execution(exec_id)
        print(f"\nStarted execution {exec_id}")
        print(f"Checkpoint ID: {checkpoint_id}")
        
        manager.update_task(
            task_id="task-1",
            name="Fetch Data",
            status="running",
            progress=0.5
        )
        
        await asyncio.sleep(0.5)
        
        manager.update_task(
            task_id="task-1",
            name="Fetch Data",
            status="completed",
            result={"data": "sample data"},
            progress=1.0
        )
        
        manager.update_task(
            task_id="task-2",
            name="Process Data",
            status="completed",
            result={"processed": True}
        )
        
        manager.update_memory_state("working_memory", {"counter": 42})
        manager.update_engine_state("engine_mode", "parallel")
        
        saved_id = await manager.save()
        print(f"\nSaved checkpoint: {saved_id}")
        
        checkpoint = manager.get_current_checkpoint()
        print(f"\nCheckpoint status: {checkpoint.status.value}")
        print(f"Tasks: {len(checkpoint.tasks)}")
        for tid, task in checkpoint.tasks.items():
            print(f"  - {task.name}: {task.status}")
        
        checkpoints = manager.list_checkpoints()
        print(f"\nAll checkpoints: {len(checkpoints)}")
        
        shutil.rmtree(".test_checkpoints", ignore_errors=True)
        print("\n" + "=" * 60)
    
    asyncio.run(main())
