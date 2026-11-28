from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from backend.timer_manager import TimerManager, TimerOperationError


class FakeController:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int | None]] = []
        self.fail_forced_count = 0
        self.fail_abort = False
        self.fail_normal = False

    def request_normal_shutdown(self) -> None:
        self.calls.append(("normal", None))
        if self.fail_normal:
            raise OSError("normal shutdown failed")

    def schedule_forced_shutdown(self, seconds: int) -> None:
        self.calls.append(("forced", seconds))
        if self.fail_forced_count:
            self.fail_forced_count -= 1
            raise OSError("forced shutdown failed")

    def abort_shutdown(self) -> None:
        self.calls.append(("abort", None))
        if self.fail_abort:
            raise OSError("abort failed")


class TimerManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "timer_state.json"
        self.now_seconds = 1_700_000_000.0
        self.controller = FakeController()
        self.broadcasts: list[dict[str, object]] = []
        self.sleep_gate = asyncio.Event()
        self.manager = self.make_manager()
        await self.manager.restore()

    async def asyncTearDown(self) -> None:
        await self.manager.close()
        self.temp_dir.cleanup()

    def clock(self) -> float:
        return self.now_seconds

    async def blocked_sleep(self, _seconds: float) -> None:
        await self.sleep_gate.wait()

    async def run_sync(self, function, *args):
        return function(*args)

    async def broadcast(self, message: dict[str, object]) -> None:
        self.broadcasts.append(message)

    def make_manager(self, controller: FakeController | None = None) -> TimerManager:
        return TimerManager(
            controller or self.controller,
            data_path=self.path,
            broadcast=self.broadcast,
            clock=self.clock,
            sleep=self.blocked_sleep,
            run_sync=self.run_sync,
        )

    async def test_start_publishes_versioned_snapshot(self) -> None:
        snapshot = await self.manager.start("normal", 15)

        self.assertEqual(snapshot["mode"], "normal")
        self.assertEqual(snapshot["target_timestamp"], 1_700_000_000_000 + 900_000)
        self.assertEqual(snapshot["server_time"], 1_700_000_000_000)
        self.assertEqual(snapshot["state_version"], 1)
        self.assertIsInstance(snapshot["timer_id"], str)
        self.assertEqual(self.broadcasts[-1], snapshot)

    async def test_extend_adds_exactly_five_minutes(self) -> None:
        started = await self.manager.start("normal", 15)

        extended = await self.manager.extend()

        self.assertEqual(
            extended["target_timestamp"],
            started["target_timestamp"] + 300_000,
        )
        self.assertEqual(extended["state_version"], 2)
        self.assertNotEqual(extended["timer_id"], started["timer_id"])

    async def test_cancel_clears_timer_and_increments_version(self) -> None:
        await self.manager.start("normal", 15)

        cancelled = await self.manager.cancel()

        self.assertIsNone(cancelled["timer_id"])
        self.assertIsNone(cancelled["mode"])
        self.assertIsNone(cancelled["target_timestamp"])
        self.assertEqual(cancelled["state_version"], 2)

    async def test_forced_replace_rolls_back_previous_timer_on_failure(self) -> None:
        original = await self.manager.start("forced", 10)
        self.controller.fail_forced_count = 1

        with self.assertRaises(TimerOperationError):
            await self.manager.extend()

        current = await self.manager.snapshot()
        self.assertEqual(current["timer_id"], original["timer_id"])
        self.assertEqual(current["target_timestamp"], original["target_timestamp"])
        self.assertEqual(
            self.controller.calls,
            [("forced", 600), ("abort", None), ("forced", 900), ("forced", 600)],
        )

    async def test_cancel_does_not_clear_forced_state_if_abort_fails(self) -> None:
        original = await self.manager.start("forced", 10)
        self.controller.fail_abort = True

        with self.assertRaises(TimerOperationError):
            await self.manager.cancel()

        self.assertEqual((await self.manager.snapshot())["timer_id"], original["timer_id"])

    async def test_shutdown_now_replaces_active_timer(self) -> None:
        await self.manager.start("normal", 15)

        result = await self.manager.shutdown_now("normal")

        self.assertIsNone(result["timer_id"])
        self.assertEqual(result["state_version"], 2)
        self.assertEqual(self.controller.calls[-1], ("normal", None))

    async def test_failed_shutdown_now_preserves_previous_timer(self) -> None:
        original = await self.manager.start("normal", 15)
        self.controller.fail_normal = True

        with self.assertRaises(TimerOperationError):
            await self.manager.shutdown_now("normal")

        self.assertEqual((await self.manager.snapshot())["timer_id"], original["timer_id"])

    async def test_future_timer_restores_after_restart(self) -> None:
        original = await self.manager.start("normal", 30)
        restored = self.make_manager()

        snapshot = await restored.restore()

        self.assertEqual(snapshot["timer_id"], original["timer_id"])
        self.assertEqual(snapshot["target_timestamp"], original["target_timestamp"])
        await restored.close()

    async def test_expired_state_is_cleared_without_shutdown(self) -> None:
        await self.manager.start("normal", 1)
        self.now_seconds += 120
        restored = self.make_manager()

        snapshot = await restored.restore()

        self.assertIsNone(snapshot["timer_id"])
        self.assertEqual(snapshot["state_version"], 2)
        self.assertEqual(self.controller.calls, [])
        await restored.close()

    async def test_invalid_mode_and_duration_do_not_change_state(self) -> None:
        for mode, minutes in (("later", 15), ({"mode": "normal"}, 15), ("normal", 0), ("forced", 1441), ("normal", True)):
            with self.subTest(mode=mode, minutes=minutes), self.assertRaises(ValueError):
                await self.manager.start(cast(str, mode), minutes)

        snapshot = await self.manager.snapshot()
        self.assertIsNone(snapshot["timer_id"])
        self.assertEqual(snapshot["state_version"], 0)
        self.assertEqual(self.controller.calls, [])


if __name__ == "__main__":
    unittest.main()
