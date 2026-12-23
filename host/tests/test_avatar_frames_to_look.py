"""A unit's avatar-socket frames are asked for, received, and reach the host look line."""

from __future__ import annotations

import asyncio
import time
import unittest
from fractions import Fraction
from types import SimpleNamespace

import av
import numpy as np
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.avatar.codec import decode_frame
from maipai_body.bodies.stackchan.avatar.server import AvatarServer
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_body.bodies.stackchan.presence_watch import CameraStats
from maipai_body.bodies.stackchan.vision_bridge import StackChanVisionBridge
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.vision.jpeg import decode_jpeg
from tests.stackchan_sim.avatar_peer import AvatarPeer

CAMERA_START_ASK = 0x05
FRAME_GAP_S = 0.35


def _jpeg(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """A real encoded JPEG of one flat bright color, the way the unit's camera sends one."""
    encoder = av.CodecContext.create("mjpeg", "w")
    encoder.width, encoder.height = width, height
    encoder.pix_fmt = "yuvj420p"
    encoder.time_base = Fraction(1, 25)
    encoder.options = {"qscale": "2"}
    encoder.open()
    image = np.zeros((height, width, 3), dtype=np.uint8)
    image[:] = rgb
    frame = av.VideoFrame.from_ndarray(image, format="rgb24").reformat(format="yuvj420p")
    frame.pts = 0
    return b"".join(bytes(packet) for packet in encoder.encode(frame) + encoder.encode(None))


def _face_when_320x240() -> SimpleNamespace:
    """A detector that reports one face only for a frame of the size the unit streams."""

    def detect(frame: np.ndarray) -> list[SimpleNamespace]:
        if frame.shape == (240, 320, 3):
            return [SimpleNamespace(bbox=(120, 80, 80, 80))]
        return []

    return SimpleNamespace(detect=detect)


class AvatarFramesToLookTests(unittest.IsolatedAsyncioTestCase):
    async def _pair(self) -> tuple[PairingStore, str, str, str]:
        pairing = PairingStore()
        device_id = "02:00:00:00:00:16"
        client_id = "00000000-0000-4000-8000-000000000016"
        pairing.request(device_id, client_id)
        return pairing, device_id, client_id, pairing.approve(device_id, client_id)

    async def _connect_unit(
        self, avatar: AvatarServer, port: int, device_id: str, client_id: str, token: str
    ) -> AvatarPeer:
        peer = self._peer(port, device_id, client_id, token)
        await peer.connect()
        return peer

    def _peer(self, port: int, device_id: str, client_id: str, token: str) -> AvatarPeer:
        return AvatarPeer(
            f"ws://127.0.0.1:{port}/stackChan/ws?deviceType=StackChan",
            device_id,
            client_id,
            token,
        )

    async def _await_frames_seen(self, avatar: AvatarServer, wanted: int) -> None:
        for _ in range(200):
            if avatar.camera_frames_received >= wanted:
                return
            await asyncio.sleep(0.01)
        raise AssertionError(
            f"the unit sent {wanted} frames; the host saw {avatar.camera_frames_received}"
        )

    async def test_a_unit_connection_is_asked_for_frames_and_its_frames_reach_the_look_line(self):
        pairing, device_id, client_id, token = await self._pair()
        avatar = AvatarServer(pairing)
        avatar.start_camera_on_connect = lambda: True
        server = await serve(avatar.handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        adapter = StackChanRobotAdapter(FakeStackChanDeviceClient())
        adapter.bind_avatar_camera(avatar, device_id)
        bridge = StackChanVisionBridge(
            adapter.robot,
            detector=_face_when_320x240(),
            embedder=None,
            gallery=None,
            decode=decode_jpeg,
        )
        stats = CameraStats(
            lambda: (avatar.camera_frames_received, avatar.camera_bytes_received), every_s=0.0
        )
        self.assertIsNone(stats.report(0.0))  # opens the minute; nothing has arrived yet
        colors = ((250, 240, 230), (245, 235, 225), (240, 230, 220))
        pictures = [_jpeg(320, 240, color) for color in colors]
        peer = await self._connect_unit(avatar, port, device_id, client_id, token)
        try:
            ask = decode_frame(await asyncio.wait_for(peer.recv_frame(), 2.0))
            self.assertEqual(ask.kind, CAMERA_START_ASK)
            self.assertEqual(ask.payload, b"")
            for index, jpeg in enumerate(pictures, start=1):
                await peer.send_camera_frame(jpeg)
                await self._await_frames_seen(avatar, index)
                started = time.monotonic()
                target = await asyncio.to_thread(bridge.track_stream_frame)
                stats.looked(time.monotonic() - started, target.detected)
                self.assertTrue(target.detected)
                if index < len(pictures):
                    await asyncio.sleep(FRAME_GAP_S)
            self.assertEqual(avatar.camera_frames_received, 3)
            self.assertGreater(avatar.camera_bytes_received, 0)
            line = stats.report(1.0)
            self.assertIsNotNone(line)
            self.assertIn("3 frames", line)
            self.assertIn("looked at 3 (a face in 3)", line)
        finally:
            await peer.close()
            await avatar.wait_for_camera_disconnect(device_id)
            await asyncio.to_thread(adapter.camera_disconnected)
            server.close()
            await server.wait_closed()

    async def test_a_second_reader_gets_the_newest_frame_only_while_it_asked_for_it(self):
        """HUM-95: the hand gesture feed reads the frame the face watch already took; off, nothing extra is held."""
        pairing, device_id, client_id, token = await self._pair()
        avatar = AvatarServer(pairing)
        avatar.start_camera_on_connect = lambda: True
        server = await serve(avatar.handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        picture = _jpeg(320, 240, (250, 240, 230))
        peer = await self._connect_unit(avatar, port, device_id, client_id, token)
        try:
            await asyncio.wait_for(peer.recv_frame(), 2.0)
            await peer.send_camera_frame(picture)
            await self._await_frames_seen(avatar, 1)
            self.assertIsNone(avatar.newest_camera_frame(device_id))  # nobody asked: nothing kept
            avatar.set_keep_newest_frame(True)
            await peer.send_camera_frame(picture)
            await self._await_frames_seen(avatar, 2)
            self.assertEqual(avatar.pop_camera_frame(device_id), picture)  # the face watch takes its frame
            kept = avatar.newest_camera_frame(device_id)
            self.assertIsNotNone(kept)
            self.assertEqual(kept[0], picture)
            avatar.set_keep_newest_frame(False)
            self.assertIsNone(avatar.newest_camera_frame(device_id))
            avatar.set_keep_newest_frame(True)
            await peer.send_camera_frame(picture)
            await self._await_frames_seen(avatar, 3)
            avatar.clear_camera_frame(device_id)  # as at disconnect
            self.assertIsNone(avatar.newest_camera_frame(device_id))
        finally:
            await peer.close()
            await avatar.wait_for_camera_disconnect(device_id)
            server.close()
            await server.wait_closed()

    async def test_without_any_frame_the_look_line_says_a_face_in_0(self):
        pairing, device_id, client_id, token = await self._pair()
        avatar = AvatarServer(pairing)
        avatar.start_camera_on_connect = lambda: True
        server = await serve(avatar.handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        adapter = StackChanRobotAdapter(FakeStackChanDeviceClient())
        adapter.bind_avatar_camera(avatar, device_id)
        bridge = StackChanVisionBridge(
            adapter.robot,
            detector=_face_when_320x240(),
            embedder=None,
            gallery=None,
            decode=decode_jpeg,
        )
        stats = CameraStats(
            lambda: (avatar.camera_frames_received, avatar.camera_bytes_received), every_s=0.0
        )
        stats.report(0.0)
        peer = await self._connect_unit(avatar, port, device_id, client_id, token)
        try:
            self.assertEqual(decode_frame(await peer.recv_frame()).kind, CAMERA_START_ASK)
            started = time.monotonic()
            target = await asyncio.to_thread(bridge.track_stream_frame, deadline_s=0.1)
            stats.looked(time.monotonic() - started, target.detected)
            self.assertFalse(target.detected)
            self.assertEqual(avatar.camera_frames_received, 0)
            line = stats.report(1.0)
            self.assertIsNotNone(line)
            self.assertIn("0 frames", line)
            self.assertIn("a face in 0", line)
        finally:
            await peer.close()
            await avatar.wait_for_camera_disconnect(device_id)
            await asyncio.to_thread(adapter.camera_disconnected)
            server.close()
            await server.wait_closed()

    async def test_a_frame_from_an_unpaired_unit_is_refused(self):
        pairing, device_id, client_id, _token = await self._pair()
        avatar = AvatarServer(pairing)
        avatar.start_camera_on_connect = lambda: True
        server = await serve(avatar.handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        peer = self._peer(port, device_id, client_id, "not-the-token")
        refused = False
        try:
            await peer.connect()
            await peer.send_camera_frame(_jpeg(320, 240, (250, 240, 230)))
            await asyncio.wait_for(peer.recv_frame(), 1.0)
        except ConnectionClosed:
            refused = True  # refused at the hello or at the first frame: both keep the count at 0
        finally:
            await peer.close()
            server.close()
            await server.wait_closed()
        self.assertTrue(refused, "an unpaired unit's avatar socket stayed open")
        self.assertEqual(avatar.camera_frames_received, 0)
        self.assertEqual(avatar.camera_bytes_received, 0)


if __name__ == "__main__":
    unittest.main()
