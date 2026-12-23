"""HUM-97: the television's words reach Home only while the setting is on, Home says listen and nothing gates it."""

from __future__ import annotations

import asyncio
import base64
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from maipai_body.bodies.stackchan.follow_reactions import FollowReactions
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.bodies.stackchan.xiaozhi.server import XiaozhiServer

MAC, CLIENT = "02:00:00:00:00:01", "00000000-0000-4000-8000-000000000001"
LOUD = (np.ones(3200, dtype=np.int16) * 4000).tobytes()  # 200 ms, as the unit sends it


class Rig:
    def __init__(self) -> None:
        self.now = 0.0
        self.home_listens = True
        self.status = 200
        self.blocked: str | None = None
        self.speaking = False
        self.units = ["unit-a"]
        self.asked = 0
        self.leases: list[tuple[str, int]] = []
        self.posted: list[bytes] = []
        self.feature = FollowReactions(
            ask=self._ask,
            post=self._post,
            lease=self._lease,
            unit=lambda: self.units[0] if self.units else None,
            blocked=lambda _unit: self.blocked,
            speaking=lambda _unit: self.speaking,
            clock=lambda: self.now,
        )

    def _ask(self) -> bool:
        self.asked += 1
        return self.home_listens

    def _post(self, wav: bytes) -> int:
        self.posted.append(wav)
        return self.status

    def _lease(self, unit: str, seconds: int) -> bool:
        self.leases.append((unit, seconds))
        return seconds > 0

    def on(self) -> None:
        self.feature.apply_settings({"robot.follow_reactions": True})

    def speak(self, chunks: int = 20, unit: str = "unit-a") -> None:
        for _ in range(chunks):
            self.feature.on_audio(unit, LOUD)
            self.now += 0.2
            self.feature.tick()
        self.feature.send_pending()


class FollowReactionsTests(unittest.TestCase):
    def test_off_by_default_asks_nothing_and_never_leases(self) -> None:
        rig = Rig()
        rig.feature.tick()
        rig.speak()
        self.assertEqual((rig.asked, rig.leases, rig.posted), (0, [], []))

    def test_on_and_home_listening_leases_and_posts_a_wav(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        self.assertEqual(rig.leases, [("unit-a", 15)])
        rig.speak()
        self.assertEqual(len(rig.posted), 1)
        self.assertEqual(rig.posted[0][:4], b"RIFF")

    def test_the_lease_is_renewed_and_clips_keep_coming_across_asks(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        for _ in range(5):
            rig.speak()
        self.assertEqual(len(rig.posted), 5)  # 20 s of speech, five 4 s clips, none lost when Home is asked again
        self.assertGreaterEqual(len(rig.leases), 3)

    def test_home_not_listening_never_leases(self) -> None:
        rig = Rig()
        rig.home_listens = False
        rig.on()
        rig.feature.tick()
        rig.speak()
        self.assertEqual((rig.leases, rig.posted), ([], []))

    def test_every_gate_stops_the_unit_at_once_and_drops_the_audio(self) -> None:
        for gate in ("muted", "full quiet", "night", "a conversation"):
            rig = Rig()
            rig.on()
            rig.feature.tick()
            rig.speak(10)
            rig.blocked = gate
            rig.speak(30)
            self.assertEqual(rig.leases[-1], ("unit-a", 0), gate)
            self.assertEqual(rig.posted, [], gate)

    def test_the_robot_speaking_sends_nothing(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        rig.speaking = True
        rig.speak()
        self.assertEqual(rig.posted, [])

    def test_the_setting_off_stops_the_unit(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        rig.feature.apply_settings({"robot.follow_reactions": False})
        rig.feature.tick()
        rig.speak()
        self.assertEqual(rig.leases[-1], ("unit-a", 0))
        self.assertEqual(rig.posted, [])

    def test_a_change_without_the_key_keeps_the_setting(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.apply_settings({"robot.idle.level": "still"})
        rig.feature.tick()
        self.assertEqual(rig.leases, [("unit-a", 15)])

    def test_a_refused_clip_stops_the_unit(self) -> None:
        for status in (403, 409):
            rig = Rig()
            rig.status = status
            rig.on()
            rig.feature.tick()
            rig.speak()
            self.assertEqual(rig.leases[-1], ("unit-a", 0), status)

    def test_audio_from_a_unit_that_was_not_asked_is_dropped(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        rig.speak(unit="unit-b")
        self.assertEqual(rig.posted, [])

    def test_a_disconnect_drops_the_held_audio(self) -> None:
        rig = Rig()
        rig.on()
        rig.feature.tick()
        rig.speak(10)
        rig.feature.reset()
        rig.feature.tick()
        rig.speak(15)
        self.assertEqual(rig.posted, [])


class IdleAudioFrameTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_idle_frame_reaches_only_its_own_handler(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pairing = PairingStore(Path(directory) / "pairing.json")
            pairing.request(MAC, CLIENT)
            token = pairing.approve(MAC, CLIENT)
            turns: list[bytes] = []
            idle: list[tuple[str, bytes]] = []

            async def turn_audio(_session: str, data: bytes) -> None:
                turns.append(data)

            server = XiaozhiServer(pairing, None, turn_audio)
            server.media_audio_handler = lambda device, pcm: idle.append((device, pcm))
            listener = await serve(server.handle, "127.0.0.1", 0)
            port = listener.sockets[0].getsockname()[1]
            try:
                headers = {"Device-Id": MAC, "Client-Id": CLIENT, "Authorization": f"Bearer {token}", "Protocol-Version": "1"}
                async with connect(f"ws://127.0.0.1:{port}", additional_headers=headers) as ws:
                    await ws.send(json.dumps({"type": "hello", "version": 1, "transport": "websocket", "audio_params": {}}))
                    session = json.loads(await ws.recv())["session_id"]
                    frame = {"session_id": session, "type": "maipai_media_audio", "rate": 16000, "data": base64.b64encode(LOUD).decode()}
                    await ws.send(json.dumps(frame))
                    await ws.send(json.dumps({**frame, "data": "not base64!"}))
                    await ws.send(json.dumps({**frame, "data": base64.b64encode(LOUD * 40).decode()}))
                    await ws.send(b"turn-audio")
                    for _ in range(100):
                        if turns:
                            break
                        await asyncio.sleep(0.01)
            finally:
                listener.close()
                await listener.wait_closed()
            self.assertEqual(idle, [(MAC, LOUD)])
            self.assertEqual(turns, [b"turn-audio"])
