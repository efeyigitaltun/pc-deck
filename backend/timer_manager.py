"""Authoritative, persistent shutdown timer state and transitions."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from .paths import data_file_path

logger = logging.getLogger(__name__)


class _ShutdownController(Protocol):
    def request_normal_shutdown(self) -> None: ...

    def schedule_forced_shutdown(self, seconds: int) -> None: ...

    def abort_shutdown(self) -> None: ...


class TimerOperationError(RuntimeError):
    """A timer transition could not be applied safely."""


@dataclass(frozen=True)
class _TimerState:
    timer_id: str | None
    mode: str | None
    target_timestamp: int | None
    state_version: int


async def _run_in_thread(function: Callable[..., Any], *args: Any) -> Any:
    return await asyncio.to_thread(function, *args)


async def _async_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


class TimerManager:
    """Manage one normal or forced shutdown countdown at a time."""

    MAX_TIMER_MINUTES = 1440
    EXTENSION_MILLISECONDS = 5 * 60 * 1000

    def __init__(
        self,
        controller: _ShutdownController,
        *,
        data_path: Path | None = None,
        broadcast: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = _async_sleep,
        run_sync: Callable[..., Awaitable[Any]] = _run_in_thread,
    ) -> None:
        self.controller = controller
        self.data_path = data_path or data_file_path("timer_state.json")
        self._broadcast = broadcast or self._noop_broadcast
        self._clock = clock
        self._sleep = sleep
        self._run_sync = run_sync
        self._lock = asyncio.Lock()
        self._state = self._load_state()
        self._timer_task: asyncio.Task[None] | None = None
        self._restored = False

    @staticmethod
    async def _noop_broadcast(_: dict[str, Any]) -> None:
        return None

    def _now_ms(self) -> int:
        return int(self._clock() * 1000)

    def _load_state(self) -> _TimerState:
        if not self.data_path.exists():
            return _TimerState(None, None, None, 0)

        try:
            raw: Any = json.loads(self.data_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Could not read timer state {self.data_path}: {exc}") from exc

        if not isinstance(raw, dict):
            raise TypeError(f"Invalid timer state in {self.data_path}")
        version = raw.get("state_version")
        timer_id = raw.get("timer_id")
        mode = raw.get("mode")
        target = raw.get("target_timestamp")
        if isinstance(version, bool) or not isinstance(version, int) or version < 0:
            raise ValueError(f"Invalid timer state version in {self.data_path}")
        if timer_id is None:
            if mode is not None or target is not None:
                raise ValueError(f"Inconsistent inactive timer state in {self.data_path}")
            return _TimerState(None, None, None, version)
        if (
            not isinstance(timer_id, str)
            or not isinstance(mode, str)
            or mode not in {"normal", "forced"}
            or isinstance(target, bool)
            or not isinstance(target, int)
        ):
            raise ValueError(f"Invalid active timer state in {self.data_path}")
        return _TimerState(timer_id, mode, target, version)

    def _persist(self, state: _TimerState) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.data_path.with_suffix(self.data_path.suffix + ".tmp")
        payload = {
            "timer_id": state.timer_id,
            "mode": state.mode,
            "target_timestamp": state.target_timestamp,
            "state_version": state.state_version,
        }
        temporary_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(self.data_path)

    def _snapshot_unlocked(self) -> dict[str, Any]:
        return {
            "type": "timer_state",
            "timer_id": self._state.timer_id,
            "mode": self._state.mode,
            "target_timestamp": self._state.target_timestamp,
            "server_time": self._now_ms(),
            "state_version": self._state.state_version,
        }

    async def snapshot(self) -> dict[str, Any]:
        async with self._lock:
            return self._snapshot_unlocked()

    async def _publish(self, message: dict[str, Any]) -> None:
        try:
            await self._broadcast(message)
        except Exception:
            # Timer state remains authoritative; a reconnect receives a fresh snapshot.
            logger.exception("Timer state broadcast failed")

    def _schedule_task_locked(self, state: _TimerState) -> None:
        if state.timer_id is None or state.target_timestamp is None:
            self._timer_task = None
            return
        self._timer_task = asyncio.create_task(
            self._wait_for_expiry(state.timer_id, state.target_timestamp),
            name=f"shutdown-timer-{state.timer_id}",
        )

    def _cancel_task_locked(self) -> None:
        task = self._timer_task
        self._timer_task = None
        if task is not None and task is not asyncio.current_task() and not task.done():
            task.cancel()

    async def restore(self) -> dict[str, Any]:
        """Resume a future timer from disk; discard expired state without firing it."""
        async with self._lock:
            if self._restored:
                return self._snapshot_unlocked()
            self._restored = True
            if self._state.timer_id is not None:
                if self._state.target_timestamp is None or self._state.target_timestamp <= self._now_ms():
                    self._state = _TimerState(
                        None,
                        None,
                        None,
                        self._state.state_version + 1,
                    )
                    self._persist(self._state)
                else:
                    self._schedule_task_locked(self._state)
            return self._snapshot_unlocked()

    async def close(self) -> None:
        """Stop the in-process clock while retaining persistent timer metadata."""
        async with self._lock:
            task = self._timer_task
            self._timer_task = None
            if task is not None and task is not asyncio.current_task() and not task.done():
                task.cancel()
        if task is not None and task is not asyncio.current_task():
            await asyncio.gather(task, return_exceptions=True)

    async def _wait_for_expiry(self, timer_id: str, target_timestamp: int) -> None:
        remaining = max(0, (target_timestamp - self._now_ms()) / 1000)
        await self._sleep(remaining)
        await self._expire(timer_id)

    async def _expire(self, timer_id: str) -> None:
        expired_mode: str | None = None
        snapshot: dict[str, Any] | None = None
        persistence_error: Exception | None = None
        async with self._lock:
            if self._state.timer_id != timer_id:
                return
            expired_mode = self._state.mode
            next_state = _TimerState(
                None,
                None,
                None,
                self._state.state_version + 1,
            )
            try:
                self._persist(next_state)
            except OSError as exc:
                persistence_error = exc
            self._state = next_state
            self._timer_task = None
            snapshot = self._snapshot_unlocked()

        if snapshot is not None:
            await self._publish(snapshot)
        if persistence_error is not None:
            await self._publish({
                "type": "system_error",
                "message": "Timer bitti ancak durum dosyası güncellenemedi.",
            })
        if expired_mode == "normal":
            try:
                await self._run_sync(self.controller.request_normal_shutdown)
            except Exception:
                logger.exception("Normal shutdown request failed when timer expired")
                await self._publish({
                    "type": "system_error",
                    "message": "Normal kapatma isteği Windows'a iletilemedi.",
                })

    async def _change(self, operation: Callable[[], Awaitable[None]]) -> dict[str, Any]:
        error: Exception | None = None
        snapshot: dict[str, Any]
        changed = False
        async with self._lock:
            version_before = self._state.state_version
            try:
                await operation()
            except Exception as exc:  # noqa: BLE001 - publish failed rollback state before re-raising
                error = exc
            changed = self._state.state_version != version_before
            snapshot = self._snapshot_unlocked()

        if changed:
            await self._publish(snapshot)
        if error is not None:
            raise error
        return snapshot

    @staticmethod
    def _validate_mode(mode: str) -> None:
        if not isinstance(mode, str) or mode not in {"normal", "forced"}:
            raise ValueError("Kapatma modu 'normal' veya 'forced' olmalı.")

    @classmethod
    def _validate_minutes(cls, minutes: int) -> None:
        if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= cls.MAX_TIMER_MINUTES:
            raise ValueError("Süre 1–1440 dakika arasında tam sayı olmalı.")

    def _forced_seconds(self, target_timestamp: int) -> int:
        remaining_ms = target_timestamp - self._now_ms()
        seconds = max(0, math.ceil(remaining_ms / 1000))
        if seconds > 86_400:
            raise ValueError("Zorunlu kapatma süresi 24 saati aşamaz.")
        return seconds

    async def _run_controller(self, function: Callable[..., Any], *args: Any) -> None:
        try:
            await self._run_sync(function, *args)
        except Exception as exc:
            raise TimerOperationError("Windows zamanlayıcı işlemi başarısız oldu.") from exc

    async def _restore_forced_locked(self, previous: _TimerState) -> bool:
        if previous.mode != "forced" or previous.target_timestamp is None:
            return True
        try:
            seconds = self._forced_seconds(previous.target_timestamp)
            await self._run_sync(self.controller.schedule_forced_shutdown, seconds)
            return True
        except Exception:
            logger.exception("Failed to restore the previous forced shutdown timer")
            return False

    def _clear_after_rollback_failure_locked(self, previous: _TimerState) -> None:
        self._cancel_task_locked()
        self._state = _TimerState(None, None, None, previous.state_version + 1)
        try:
            self._persist(self._state)
        except OSError:
            pass

    async def _rollback_locked(
        self,
        previous: _TimerState,
        *,
        abort_new_forced: bool,
        old_forced_aborted: bool,
    ) -> bool:
        rollback_ok = True
        if abort_new_forced:
            try:
                await self._run_sync(self.controller.abort_shutdown)
            except Exception:
                logger.exception("Failed to abort the new forced shutdown during rollback")
                rollback_ok = False
        if old_forced_aborted and not await self._restore_forced_locked(previous):
            rollback_ok = False
        if not rollback_ok:
            self._clear_after_rollback_failure_locked(previous)
        return rollback_ok

    async def _replace_locked(self, next_state: _TimerState) -> None:
        previous = self._state
        old_forced_aborted = False
        new_forced_started = False

        if previous.mode == "forced":
            await self._run_controller(self.controller.abort_shutdown)
            old_forced_aborted = True

        if next_state.mode == "forced":
            try:
                seconds = self._forced_seconds(next_state.target_timestamp or 0)
                await self._run_controller(self.controller.schedule_forced_shutdown, seconds)
                new_forced_started = True
            except Exception as exc:
                rollback_ok = await self._rollback_locked(
                    previous,
                    abort_new_forced=False,
                    old_forced_aborted=old_forced_aborted,
                )
                if not rollback_ok:
                    raise TimerOperationError(
                        "Yeni zorunlu timer kurulamadı; önceki timer geri yüklenemedi ve durum temizlendi."
                    ) from exc
                raise TimerOperationError(
                    "Yeni zorunlu timer kurulamadı; önceki timer korundu."
                ) from exc

        try:
            self._persist(next_state)
        except OSError as exc:
            rollback_ok = await self._rollback_locked(
                previous,
                abort_new_forced=new_forced_started,
                old_forced_aborted=old_forced_aborted,
            )
            if not rollback_ok:
                raise TimerOperationError(
                    "Timer kaydedilemedi; Windows timer'ı geri yüklenemedi ve durum temizlendi."
                ) from exc
            raise TimerOperationError("Timer durumu diske kaydedilemedi; önceki timer korundu.") from exc

        self._cancel_task_locked()
        self._state = next_state
        self._schedule_task_locked(next_state)

    async def start(self, mode: str, minutes: int) -> dict[str, Any]:
        self._validate_mode(mode)
        self._validate_minutes(minutes)

        async def operation() -> None:
            target = self._now_ms() + minutes * 60_000
            next_state = _TimerState(
                str(uuid4()),
                mode,
                target,
                self._state.state_version + 1,
            )
            await self._replace_locked(next_state)

        return await self._change(operation)

    async def extend(self) -> dict[str, Any]:
        async def operation() -> None:
            previous = self._state
            if previous.timer_id is None or previous.mode is None or previous.target_timestamp is None:
                raise TimerOperationError("Uzatılacak aktif timer yok.")
            if previous.target_timestamp <= self._now_ms():
                raise TimerOperationError("Timer zaten sona ermiş.")
            target = previous.target_timestamp + self.EXTENSION_MILLISECONDS
            next_state = _TimerState(
                str(uuid4()),
                previous.mode,
                target,
                previous.state_version + 1,
            )
            await self._replace_locked(next_state)

        return await self._change(operation)

    async def cancel(self) -> dict[str, Any]:
        async def operation() -> None:
            previous = self._state
            if previous.timer_id is None:
                raise TimerOperationError("İptal edilecek aktif timer yok.")
            next_state = _TimerState(None, None, None, previous.state_version + 1)
            await self._replace_locked(next_state)

        return await self._change(operation)

    async def shutdown_now(self, mode: str) -> dict[str, Any]:
        self._validate_mode(mode)

        async def operation() -> None:
            previous = self._state
            old_forced_aborted = False
            if previous.mode == "forced":
                await self._run_controller(self.controller.abort_shutdown)
                old_forced_aborted = True

            next_state = _TimerState(None, None, None, previous.state_version + 1)
            try:
                self._persist(next_state)
            except OSError as exc:
                if old_forced_aborted and not await self._restore_forced_locked(previous):
                    self._clear_after_rollback_failure_locked(previous)
                    raise TimerOperationError(
                        "Durum dosyası temizlenemedi; önceki Windows timer'ı geri yüklenemedi."
                    ) from exc
                raise TimerOperationError("Anlık kapatma hazırlanamadı; önceki timer korundu.") from exc

            try:
                if mode == "normal":
                    await self._run_controller(self.controller.request_normal_shutdown)
                else:
                    await self._run_controller(self.controller.schedule_forced_shutdown, 0)
            except Exception as exc:
                if old_forced_aborted and not await self._restore_forced_locked(previous):
                    self._clear_after_rollback_failure_locked(previous)
                    raise TimerOperationError(
                        "Anlık kapatma başarısız; önceki zorunlu timer geri yüklenemedi."
                    ) from exc
                try:
                    self._persist(previous)
                except OSError:
                    pass
                raise TimerOperationError("Anlık kapatma komutu başarısız; önceki timer korundu.") from exc

            self._cancel_task_locked()
            self._state = next_state

        return await self._change(operation)
