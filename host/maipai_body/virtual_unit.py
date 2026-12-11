"""Lab-only simulated StackChan client for the browser playground."""

from __future__ import annotations

import asyncio
import base64
import json
import queue
import threading
import time
from typing import Any

DEFAULT_DEVICE_ID = "00:00:00:5a:5a:01"
_CLIENT_ID = "00000000-0000-4000-8000-0000000005a1"
_REFUSED_TOOLS = {"self.screen.show_symbol"}


def _tool_result(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "self.robot.get_head_angles":
        return {"yaw": 0, "pitch": 45}
    if name == "self.battery.get_status":
        return {"percent": 100, "charging": True}
    if name == "self.screen.get_ambient_light":
        return {"lux": 100.0, "ch0": 100, "ch1": 100}
    if name == "self.get_device_status":
        return {"speaker": True, "screen": True, "battery": 100, "network": "wifi"}
    if name == "self.robot.get_reminders":
        return {"reminders": []}
    if name == "self.privacy.get":
        return {"enabled": False}
    if name == "self.screen.show_symbol":
        return {"isError": True, "content": [{"type": "text", "text": "Unknown tool"}]}
    return {"ok": True}


class VirtualUnit:
    """Connect one throwaway unit to the host voice link in a private thread."""

    def __init__(self, device_id: str = DEFAULT_DEVICE_ID, host: str = "127.0.0.1", port: int = 18765, pairing: Any = None) -> None:
        self.device_id, self.host, self.port, self.pairing = device_id, host, int(port), pairing
        self.client_id = _CLIENT_ID
        self.events: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=256)
        self.shortcuts: dict[str, Any] = {"n": 0, "buttons": []}  # the Shortcuts page layout the host last sent (firmware patch SC01)
        self.device_events: list[dict[str, Any]] = []  # what self.robot.get_events hands the host next (a "shortcut" press from press_shortcut)
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ws: Any = None
        self._stop = threading.Event()
        self.connected = threading.Event()
        self._pcm = bytearray()
        self._uplink_lock = threading.Lock()
        self._encoder: Any = None
        self._decoder: Any = None
        self._turn_t0: float | None = None
        self._rate = 16000
        self._state = "idle"
        self._emit("state", state="idle")

    def _emit(self, kind: str, **values: Any) -> None:
        event = {"type": kind, **values}
        try:
            self.events.put_nowait(event)
        except queue.Full:
            try:
                self.events.get_nowait()
            except queue.Empty:
                pass
            self.events.put_nowait(event)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        if not self.device_id.lower().startswith("00:00:00:5a:5a:"):
            raise ValueError("Choose a throwaway id in the reserved 00:00:00:5a:5a:xx range. Do not use a robot Device-Id.")
        if self.pairing is None:
            raise RuntimeError("The host pairing store is unavailable. Restart the lab host and try again.")
        self._stop.clear()
        self.device_id = self.device_id.lower()
        self.pairing.revoke(self.device_id)  # remove only this reserved throwaway identity
        self._thread = threading.Thread(target=self._thread_main, name="virtual-stackchan", daemon=True)
        self._thread.start()

    def _thread_main(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._run())
        except Exception as exc:
            self._emit("error", message=f"The virtual unit link failed ({type(exc).__name__}). Check the host voice link, then restart the virtual unit.")
        finally:
            self.connected.clear()
            self._loop.close()
            self._loop = None

    async def _connect(self, token: str | None) -> Any:
        from websockets.asyncio.client import connect
        headers = {"Device-Id": self.device_id, "Client-Id": self.client_id, "Protocol-Version": "1"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return await connect(f"ws://{self.host}:{self.port}", additional_headers=headers, ping_interval=None, open_timeout=2, close_timeout=1)

    async def _run(self) -> None:
        from websockets.exceptions import ConnectionClosed
        try:
            try:
                async with await self._connect(None):
                    pass
            except (ConnectionClosed, OSError):
                pass
            self.pairing.request(self.device_id, self.client_id)
            token = self.pairing.approve(self.device_id, self.client_id)
            async with await self._connect(token) as ws:
                self._ws = ws
                await ws.send(json.dumps({"type": "hello", "version": 1, "features": {"mcp": True}, "transport": "websocket", "audio_params": {"format": "opus", "sample_rate": 16000, "channels": 1, "frame_duration": 60}}))
                hello = json.loads(await asyncio.wait_for(ws.recv(), 3))
                if hello.get("type") != "hello":
                    raise RuntimeError("The host did not accept the virtual unit hello. Restart the virtual unit.")
                self._rate = int((hello.get("audio_params") or {}).get("sample_rate") or 24000)
                self.connected.set()
                self._emit("state", state="idle")
                await self._receive(ws)
        finally:
            self.connected.clear()
            self._ws = None

    async def _receive(self, ws: Any) -> None:
        import av
        resampler = None
        while not self._stop.is_set():
            try:
                data = await asyncio.wait_for(ws.recv(), timeout=0.5)
            except TimeoutError:
                continue
            if isinstance(data, bytes):
                if self._decoder is None:
                    self._decoder = av.CodecContext.create("opus", "r")
                    resampler = av.AudioResampler(format="s16", layout="mono", rate=self._rate)
                try:
                    packets = self._decoder.decode(av.Packet(data))
                except av.FFmpegError:
                    continue
                for frame in packets:
                    for output in resampler.resample(frame):
                        pcm = output.to_ndarray().astype("int16").tobytes()
                        self._emit("tts_audio", pcm_b64=base64.b64encode(pcm).decode("ascii"), rate=self._rate)
                continue
            obj = json.loads(data)
            kind = obj.get("type")
            if kind == "mcp":
                await self._answer_tool(ws, obj.get("payload", {}))
            elif kind == "tts":
                state = obj.get("state", "")
                if state == "start":
                    self._state = "speaking"; self._emit("state", state="speaking")
                elif state == "sentence_start":
                    text = str(obj.get("text", "")); self._emit("caption", text=text)
                elif state == "stop":
                    self._state = "idle"; self._emit("tts_stop"); self._emit("state", state="idle")
                    if self._turn_t0 is not None:
                        self._emit("turn_done", ms=int((time.monotonic() - self._turn_t0) * 1000))
                        self._turn_t0 = None
            elif kind == "llm":
                self._emit("expression", **{k: v for k, v in obj.items() if k not in {"type", "session_id"}})
            elif kind == "listen":
                self._emit("listen", **{k: v for k, v in obj.items() if k not in {"type", "session_id"}})
                if obj.get("state") in {"start", "detect"}:
                    self._state = "listening"; self._emit("state", state="listening")
            elif kind == "system":
                self._emit("expression", cue=obj.get("command", "system"), data=obj)
                if obj.get("command") == "idle":
                    self._state = "idle"; self._emit("state", state="idle")

    async def _answer_tool(self, ws: Any, payload: dict[str, Any]) -> None:
        if payload.get("method") != "tools/call":
            return
        params = payload.get("params", {})
        name, args = str(params.get("name", "")), params.get("arguments", {})
        result = _tool_result(name, args if isinstance(args, dict) else {})
        if name == "self.privacy.set":
            self._emit("privacy", **(args if isinstance(args, dict) else {}))
        if name == "self.audio.listen":
            self._emit("listen", **(args if isinstance(args, dict) else {}))
            self._state = "listening"; self._emit("state", state="listening")
        if name == "self.audio_speaker.set_volume":
            self._emit("volume", volume=(args or {}).get("volume", 50))
        if name == "self.shortcuts.set" and isinstance(args, dict):
            buttons = args.get("buttons")
            if args.get("n") not in (0, 4, 6) or not isinstance(buttons, list) or len(buttons) > (args.get("n") or 0):
                result = {"ok": False, "error": "The Shortcuts page holds 4 or 6 buttons. Send n as 0, 4 or 6 with up to n buttons."}
            else:
                self.shortcuts = {"n": args["n"], "buttons": [dict(b) for b in buttons]}
                self._emit("shortcuts", **self.shortcuts)
        if name == "self.robot.get_events":
            result, self.device_events = list(self.device_events), []  # the unit answers with a JSON list of events
        response: dict[str, Any] = {"jsonrpc": "2.0", "id": payload.get("id")}
        response["result"] = {"content": [{"type": "text", "text": json.dumps(result)}]}
        await ws.send(json.dumps({"type": "mcp", "payload": response}))

    def press_shortcut(self, shortcut_id: str) -> bool:
        """A press on the Shortcuts page: the unit queues a "shortcut" device event with the button's id. A gray button (on 0) or an unknown id sends nothing."""
        button = next((b for b in self.shortcuts["buttons"] if b.get("id") == shortcut_id), None)
        if button is None or not button.get("on"):
            return False
        self.device_events.append({"kind": "shortcut", "at_ms": int(time.monotonic() * 1000), "id": shortcut_id})
        return True

    def wake(self, text: str = "Hi, Stack Chan") -> None:
        if not self.connected.is_set() or self._loop is None:
            raise RuntimeError("The virtual unit is not connected. Start it and wait for connected status.")
        self._state = "listening"
        self._turn_t0 = time.monotonic()
        self._emit("wake", text=text)
        self._emit("state", state="listening")
        asyncio.run_coroutine_threadsafe(self._send_json({"type": "listen", "state": "detect", "mode": "auto", "text": text}), self._loop).result(3)

    async def _send_json(self, value: dict[str, Any]) -> None:
        await self._ws.send(json.dumps(value))

    def uplink(self, pcm_int16_bytes: bytes, final: bool = False) -> None:
        if final and self._turn_t0 is None:
            self._turn_t0 = time.monotonic()  # a follow-up question: the clock starts when the person stops speaking
        with self._uplink_lock:
            self._uplink(pcm_int16_bytes, final)

    def _uplink(self, pcm_int16_bytes: bytes, final: bool) -> None:
        if len(pcm_int16_bytes) > 65536:
            raise ValueError("That audio chunk is too large. Send at most 64 KB per request.")
        if not self.connected.is_set() or self._loop is None:
            raise RuntimeError("The virtual unit is not connected. Start it and wait for connected status.")
        self._pcm.extend(pcm_int16_bytes[:len(pcm_int16_bytes) // 2 * 2])
        if final:
            self._state = "thinking"
            self._emit("state", state="thinking")
        async def send_frames() -> None:
            import av
            import numpy as np
            if self._encoder is None:
                self._encoder = av.CodecContext.create("libopus", "w")
                self._encoder.sample_rate = 16000; self._encoder.layout = "mono"; self._encoder.format = "s16"; self._encoder.bit_rate = 24000; self._encoder.open()
            while len(self._pcm) >= 1920:
                samples = np.frombuffer(self._pcm[:1920], dtype=np.int16).copy(); del self._pcm[:1920]
                frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="s16", layout="mono"); frame.sample_rate = 16000
                for packet in self._encoder.encode(frame): await self._ws.send(bytes(packet))
            if final:
                if self._pcm:
                    padded = bytes(self._pcm) + b"\0" * (1920 - len(self._pcm)); self._pcm.clear()
                    samples = np.frombuffer(padded, dtype=np.int16).copy()
                    frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1), format="s16", layout="mono"); frame.sample_rate = 16000
                    for packet in self._encoder.encode(frame): await self._ws.send(bytes(packet))
                for packet in self._encoder.encode(None): await self._ws.send(bytes(packet))
                self._encoder = None
                await self._send_json({"type": "listen", "state": "stop"})
        asyncio.run_coroutine_threadsafe(send_frames(), self._loop).result(10)

    def stop(self) -> None:
        self._stop.set()
        if self._loop is not None and self._ws is not None:
            try:
                asyncio.run_coroutine_threadsafe(self._ws.close(), self._loop).result(2)
            except TimeoutError:
                transport = getattr(self._ws, "transport", None)
                if transport is not None:
                    self._loop.call_soon_threadsafe(transport.abort)
        if self._thread is not None:
            self._thread.join(timeout=4)
        if self.pairing is not None:
            self.pairing.revoke(self.device_id)
        self._thread = None
