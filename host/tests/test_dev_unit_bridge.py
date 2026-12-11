from __future__ import annotations

import asyncio
import base64
import json
import time
import unittest

import av
import numpy as np
from websockets.asyncio.server import serve

from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.settings_page import SettingsBackend
from maipai_body.virtual_unit import VirtualUnit


class VirtualUnitBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.pairing = PairingStore()
        self.pairing.request("02:00:00:00:00:aa", "00000000-0000-4000-8000-0000000000aa")
        self.sentinel = self.pairing.approve("02:00:00:00:00:aa", "00000000-0000-4000-8000-0000000000aa")
        self.sentinel_material = self.pairing.link_material("02:00:00:00:00:aa")
        self.received_audio = asyncio.Event()
        self.connections = 0

        async def fake_host(ws):
            self.connections += 1
            if not ws.request.headers.get("Authorization"):
                await ws.close(code=1008, reason="not approved")
                return
            async for raw in ws:
                if isinstance(raw, bytes):
                    self.received_audio.set()
                    continue
                message = json.loads(raw)
                if message.get("type") == "hello":
                    await ws.send(json.dumps({"type": "hello", "session_id": "test-session", "audio_params": {"format": "opus", "sample_rate": 24000, "channels": 1}}))
                elif message.get("type") == "listen" and message.get("state") == "detect":
                    await ws.send(json.dumps({"type": "tts", "state": "start"}))
                    await ws.send(json.dumps({"type": "llm", "emotion": "curious"}))
                    await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "auto"}))
                elif message.get("type") == "listen" and message.get("state") == "stop":
                    await ws.send(json.dumps({"type": "tts", "state": "sentence_start", "text": "Hello from the host"}))
                    encoder = av.CodecContext.create("libopus", "w")
                    encoder.sample_rate = 24000; encoder.layout = "mono"; encoder.format = "s16"; encoder.open()
                    frame = av.AudioFrame.from_ndarray(np.ones((1, 1440), dtype=np.int16) * 1000, format="s16", layout="mono")
                    frame.sample_rate = 24000
                    for packet in encoder.encode(frame):
                        await ws.send(bytes(packet))
                    for packet in encoder.encode(None):
                        await ws.send(bytes(packet))
                    await ws.send(json.dumps({"type": "tts", "state": "stop"}))
        self.server = await serve(fake_host, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        self.unit = VirtualUnit(host="127.0.0.1", port=self.port, pairing=self.pairing)

    async def asyncTearDown(self) -> None:
        self.unit.stop()
        self.server.close()
        await self.server.wait_closed()

    async def _event(self, predicate, timeout=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                event = await asyncio.to_thread(self.unit.events.get, True, 0.1)
            except Exception:
                continue
            if predicate(event):
                return event
        self.fail("expected virtual unit event did not arrive")

    async def test_connection_uplink_and_host_events_decode_audio(self):
        self.unit.start()
        deadline = time.monotonic() + 3
        while not self.unit.connected.is_set() and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        self.assertTrue(self.unit.connected.is_set())
        self.assertGreaterEqual(self.connections, 2)
        self.assertNotEqual(self.pairing.link_material("02:00:00:00:00:aa"), None)
        self.unit.wake()
        self.assertEqual((await self._event(lambda e: e.get("type") == "state" and e.get("state") == "listening"))["state"], "listening")
        self.unit.uplink((np.sin(np.arange(4800) / 20) * 7000).astype(np.int16).tobytes(), final=True)
        await asyncio.wait_for(self.received_audio.wait(), 2)
        await self._event(lambda e: e.get("type") == "state" and e.get("state") == "speaking")
        await self._event(lambda e: e.get("type") == "caption")
        audio = await self._event(lambda e: e.get("type") == "tts_audio")
        self.assertEqual(audio["rate"], 24000)
        self.assertGreater(len(base64.b64decode(audio["pcm_b64"])), 0)
        await self._event(lambda e: e.get("type") == "tts_stop")
        self.unit.stop()
        self.assertIsNone(self.pairing.link_material(self.unit.device_id))
        self.assertEqual(self.pairing.link_material("02:00:00:00:00:aa"), self.sentinel_material)

    async def test_routes_require_lab_switch_and_local_admin_and_reject_large_audio(self):
        backend = SettingsBackend(devices=lambda: {})
        backend.pair_exchange = type("Voice", (), {"pairing": self.pairing})()
        import os
        old = os.environ.get("MAIPAI_DEV_VIRTUAL")
        try:
            os.environ.pop("MAIPAI_DEV_VIRTUAL", None)
            self.assertIsNone(backend.route_post("/api/stackchan/dev/virtual/unit/start", {}, True))
            os.environ["MAIPAI_DEV_VIRTUAL"] = "1"
            self.assertEqual(backend.route_post("/api/stackchan/dev/virtual/unit/start", {}, False)[0], 403)
            backend._virtual_unit = self.unit
            result = backend.route_post("/api/stackchan/dev/virtual/unit/uplink", {"pcm_b64": base64.b64encode(b"x" * 65538).decode()}, True)
            self.assertEqual(result[0], 413)
        finally:
            if old is None:
                os.environ.pop("MAIPAI_DEV_VIRTUAL", None)
            else:
                os.environ["MAIPAI_DEV_VIRTUAL"] = old


if __name__ == "__main__":
    unittest.main()
