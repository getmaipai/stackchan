"""Headless end-to-end voice path: firmware simulator -> real service -> real bridge -> the hub's
own speech clients -> stand-in hub, and back. It finds the loop-blocking class of bug (a reply that
never plays, a frozen event loop) without the unit.
"""

from __future__ import annotations

import asyncio
import threading
import time
import unittest
from types import SimpleNamespace

from stackchan_sim import StackChanFirmware
from websockets.asyncio.server import serve

import maipai_body.bodies.stackchan.turn as turn_module
from maipai_body.bodies.stackchan.avatar.server import control_avatar
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.bodies.stackchan.xiaozhi.server import XiaozhiDeviceClient, XiaozhiServer
from maipai_body.measure.stand_in_hub import StandInHub
from maipai_bot_host.speech.stt_stream import SttStreamClient
from maipai_bot_host.speech.tts_playback import TtsPlaybackClient
from maipai_bot_host.speech.turn_client import TurnClient

DEVICE_ID = "02:00:00:00:00:77"
CLIENT_ID = "00000000-0000-4000-8000-000000000077"
APOLOGY = "I couldn't understand that. Please try again."


class VoiceEndToEnd(unittest.IsolatedAsyncioTestCase):
    hub_options: dict = {}

    async def asyncSetUp(self) -> None:
        self.hub = StandInHub(**self.hub_options)
        self.hub.start()
        self.pairing = PairingStore()
        self.service = XiaozhiServer(self.pairing, robot=None)
        link = SimpleNamespace(
            hub_client=SimpleNamespace(
                session_cookie=self.hub.session_cookie, active_base_url=self.hub.http_url
            ),
            pairing_store=SimpleNamespace(load=lambda: SimpleNamespace(base_url=self.hub.http_url)),
        )
        self.expression_log: list[str] = []
        self.bridge = StackChanTurnBridge(
            self.service,
            link,
            SimpleNamespace(speaker=None),
            stt_factory=lambda base, cookie: SttStreamClient(self.hub.stt_url, cookie),
            turn_factory=TurnClient,
            tts_factory=TtsPlaybackClient,
        )
        self.bridge.audio_noise_gate = False  # the simulated unit sends a flat tone as speech
        self.service.audio_handler = self.bridge.on_audio
        self.service.turn_handler = self.bridge.listen
        self.server = await serve(self.service.handle, "127.0.0.1", 0)
        port = self.server.sockets[0].getsockname()[1]
        self.pairing.request(DEVICE_ID, CLIENT_ID)
        token = self.pairing.approve(DEVICE_ID, CLIENT_ID)
        self.device = StackChanFirmware(
            f"ws://127.0.0.1:{port}", token, device_id=DEVICE_ID, client_id=CLIENT_ID
        )
        await self.device.start()
        await self.device.wait_connected()
        self.lag: list[float] = []
        self._probe = asyncio.create_task(self._loop_lag_probe())

    async def asyncTearDown(self) -> None:
        self._probe.cancel()
        await self.device.stop()
        self.server.close()
        await self.server.wait_closed()
        self.bridge.close()
        await asyncio.to_thread(self.hub.stop)

    async def _loop_lag_probe(self) -> None:
        """How late does a 10 ms sleep wake? A blocked event loop shows up here."""
        while True:
            started = time.monotonic()
            await asyncio.sleep(0.01)
            self.lag.append(time.monotonic() - started - 0.01)

    async def wait_until(self, predicate, timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        self.assertTrue(predicate(), "condition did not become true before the deadline")

    async def speak_a_phrase(self, *, frames: int = 14, tap: bool = True) -> float:
        """A tap (or wake word), the tone hold, then a spoken phrase. Returns when speech ended."""
        await self.device.send_listen("start" if tap else "detect", "auto")
        await asyncio.sleep(turn_module.POPUP_HOLD_S + 0.05)
        await self.device.stream_opus(frames)
        return self.device.uplink_log[-1][0]


class CueMarkTests(VoiceEndToEnd):
    """Patch LG03: the unit says how long its cue tone still plays (cue_ms); the host drops exactly that, not a fixed first 0.3 s."""


if __name__ == "__main__":
    unittest.main()


class ConnectDoesNotFreezeTheLoopTests(VoiceEndToEnd):
    hub_options = {"stt_min_blocks": 2}

    async def test_a_slow_session_listener_does_not_block_the_event_loop(self):
        started = threading.Event()

        def slow_listener(_device_id: str) -> None:
            started.set()
            time.sleep(0.5)  # stands in for a device tool call that waits for an answer

        self.service.session_listeners.append(slow_listener)
        before = time.monotonic()
        self.service._notify_session_listeners(DEVICE_ID)
        self.assertLess(time.monotonic() - before, 0.05)
        await asyncio.to_thread(started.wait, 1.0)
        await asyncio.sleep(0.1)
        self.assertLess(max(self.lag), 0.1)

    async def test_a_device_call_on_the_event_loop_fails_at_once_instead_of_freezing_it(self):
        before = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "asyncio.to_thread"):
            self.service.call_device_tool("self.robot.get_head_angles", {})
        self.assertLess(time.monotonic() - before, 0.05)


class MultiSentenceReplyTests(VoiceEndToEnd):
    hub_options = {
        "stt_min_blocks": 2,
        "tts_seconds": 0.5,
        "reply_text": "First sentence is here. Second sentence follows it. Third one ends it.",
    }


class UnansweredToolCallsTests(VoiceEndToEnd):
    hub_options = {"stt_min_blocks": 2}

    async def test_unanswered_tool_calls_enter_the_watchdog_window_and_an_answer_is_noted(self):
        self.device.drop_tool_replies = frozenset({"self.robot.get_head_angles"})
        with self.assertRaises(TimeoutError):
            await asyncio.to_thread(
                self.service.call_device_tool, "self.robot.get_head_angles", {}, timeout=0.4
            )
        self.assertEqual([ok for _, ok in self.service.watchdog._outcomes], [False])
        self.device.drop_tool_replies = frozenset()
        await asyncio.to_thread(
            self.service.call_device_tool, "self.robot.get_head_angles", {}, timeout=2.0
        )
        self.assertEqual([ok for _, ok in self.service.watchdog._outcomes], [False, True])
        self.assertIsNotNone(self.service.watchdog._last_answer_at)
        self.assertIsNotNone(self.service.watchdog._last_message_at)


class StartupDoesNotBlockTheLoopTests(VoiceEndToEnd):
    hub_options = {"stt_min_blocks": 2}

    async def test_the_avatar_frame_and_notify_calls_fail_at_once_on_the_loop(self):

        client = XiaozhiDeviceClient(self.service)
        before = time.monotonic()
        with self.assertRaises(Exception) as caught:
            client.send_avatar_frame(control_avatar("neutral"))
        self.assertLess(time.monotonic() - before, 0.1)
        self.assertIn("event loop", str(caught.exception))
        before = time.monotonic()
        with self.assertRaises(Exception):
            client.notify("http://192.0.2.1/x.mp3")
        self.assertLess(time.monotonic() - before, 0.1)

    async def test_the_same_calls_work_from_a_worker_thread(self):

        client = XiaozhiDeviceClient(self.service)
        await asyncio.to_thread(client.send_avatar_frame, control_avatar("neutral"))


def test_the_presence_start_runs_off_the_event_loop():
    import inspect

    from maipai_body import app

    source = inspect.getsource(app._serve_stackchan_channels)
    assert "asyncio.to_thread(behavior.start_presence" in source
