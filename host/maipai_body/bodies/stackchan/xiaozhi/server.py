"""Small xiaozhi WebSocket endpoint for the StackChan voice and tool channel."""

from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import contextvars
import inspect
import itertools
import json
import logging
import re
import ssl
import threading
import secrets
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol

from aiohttp import web
from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed, ConnectionClosedError, ConnectionClosedOK

from maipai_body.bodies.stackchan.avatar_frames import (
    AvatarCommand,
    decode_frame,
    unit_camera_frame,
)
from maipai_body.bodies.stackchan.xiaozhi.idle_opus import IdleOpusDecoder
from maipai_body.bodies.stackchan.xiaozhi.link_exchange import ExchangeError, ExchangeRegistry
from maipai_body.bodies.stackchan.self_heal import SelfHealState, WakeSelfTest
from maipai_body.bodies.stackchan.ws_logging import listener_logger
from maipai_bot_host.hal.errors import BodyLost, EstopEngaged, NotSupported, OutOfEnvelope
from maipai_body.remote_trust import new_host_id, stamp_call

from .link_security import PROOF_REFUSAL, PROOF_TIMEOUT_S, LinkSecurity, announces_proof
from .pairing import PairingStore
from .watchdog import DeviceWatchdog

LOG = logging.getLogger(__name__)


def hello_crash_line(hello: object) -> str:
    """The text for the host log when a unit's hello carries ``last_crash`` (firmware patch SF200), or "" when it carries none.

    The unit sends the crash summary (reason, task, pc, backtrace, build) once per boot in the hello; without this line the lab log kept only the
    boot event, so a watchdog crash left no backtrace there (build 12529, 2026-11-25)."""
    crash = hello.get("last_crash") if isinstance(hello, dict) else None
    if not isinstance(crash, dict) or not crash:
        return ""
    return " ".join(f"{key}={crash[key]}" for key in sorted(crash))[:600]
# Patch 016 opens the firmware's audio gate on the tts start message itself, so only the
# state-machine hop remains. No audio is sent before this passes.
SPEAK_SETTLE_S = 0.03
# Spacing between prebuffered frames. The robot has 9 Wi-Fi receive buffers and a 3-packet
# block-ack window; 30 frames sent back to back overflowed them, and the lost packet stalled
# the stream for a 1.5 s retransmit (gap heard mid-line on the 2026-10-20 bench).
PREBUFFER_GAP_S = 0.015
# Face names the StackChan display's SetEmotion accepts (stackchan_display.cc).
FIRMWARE_EMOTIONS = {
    "neutral": "neutral",
    "happy": "happy",
    "angry": "angry",
    "sad": "sad",
    "doubt": "doubtful",
    "sleepy": "sleepy",
    "sleeping": "sleeping",
    "surprised": "surprised",
    "wink": "winking",
    "listening": "listening",
    "thinking": "thinking",
    # Firmware 0.2.93 (patch 132): the seven new mint faces.
    "joy": "joy",
    "content": "content",
    "excited": "excited",
    "shocked": "shocked",
    "curious": "curious",
    "love": "love",
    "worried": "worried",
    "silly": "silly",  # firmware patch MD02
    "laughing": "laughing",
    "serene": "serene",
    "funny": "funny",
    "crying": "crying",
    "loving": "loving",
    "embarrassed": "embarrassed",
    "cool": "cool",
    "relaxed": "relaxed",
    "delicious": "delicious",
    "kissy": "kissy",
    "confident": "confident",
    "confused": "confused",
}
MAX_EARLY_DEVICE_REPLIES = 32
TOOLS_LIST_CALL = "__tools_list__"  # a pseudo tool name: call_device_tool sends the MCP method tools/list instead of tools/call (lab dev route)


if TYPE_CHECKING:
    from maipai_body.bodies.stackchan.companion import StackChanCompanion


# Tools that only read the unit; a failed call is retried once. get_head_angles is left out on
# purpose: stop recovery and the safe stop use it as the "does the unit answer" check, and a
# second 5 s wait behind a slow answer made one hold take 10 s.
_READ_ONLY_TOOLS = frozenset(
    {
        "self.battery.get_status",
        "self.screen.get_ambient_light",
        "self.robot.get_reminders",
        "self.privacy.get",
    }
)


# Settings the host's background services push to "the robot" for the whole household. With several units connected and no unit
# named, these reach every unit; any other call that names no unit goes to the longest-connected one.
_FAN_OUT_TOOLS = frozenset({"self.audio.set_sound_policy", "self.music.set", "self.robot.set_idle_motion"})

# The unit whose turn is running, for calls that name no unit (the services share one client).
ACTIVE_UNIT: contextvars.ContextVar[str | None] = contextvars.ContextVar("stackchan_active_unit", default=None)


class XiaozhiDeviceClient:
    """Synchronous Robot seam that sends MCP tool calls to the active device."""

    def __init__(self, server: XiaozhiServer, *, timeout: float = 5.0, device_id: str | None = None) -> None:
        self.server = server
        self.timeout = timeout
        self.device_id = device_id  # set: every call of this client goes to that unit
        self._failure_logged: dict[str, float] = {}
        self._no_face_background = False
        self._no_take_photo = False

    def get_head_angles(self) -> dict[str, int]:
        result = self._call("self.robot.get_head_angles", {})
        if (
            not isinstance(result, dict)
            or type(result.get("yaw")) is not int
            or type(result.get("pitch")) is not int
        ):
            raise BodyLost(
                "StackChan returned invalid head angles. Check firmware compatibility and "
                "reconnect."
            )
        return result

    def set_head_angles(self, yaw: int | None, pitch: int | None, speed: int) -> object:
        return self._call(
            "self.robot.set_head_angles",
            {
                "yaw": yaw if yaw is not None else -9999,
                "pitch": pitch if pitch is not None else -9999,
                "speed": speed,
            },
        )

    def set_led_color(self, red: int, green: int, blue: int) -> object:
        return self._call("self.robot.set_led_color", {"red": red, "green": green, "blue": blue})

    def set_led_colors(self, colors: list[tuple[int, int, int]]) -> object:
        """All 12 pixels in one call (firmware patch 012, ``self.robot.set_led_colors``)."""
        if len(colors) != 12:
            raise ValueError("StackChan LED tool needs exactly 12 colors")
        arguments: dict[str, object] = {}
        for index, (red, green, blue) in enumerate(colors):
            arguments[f"led_{index}_red"] = red
            arguments[f"led_{index}_green"] = green
            arguments[f"led_{index}_blue"] = blue
        return self._call("self.robot.set_led_colors", arguments)

    def set_volume(self, volume: int) -> object:
        return self._call("self.audio_speaker.set_volume", {"volume": volume})

    def set_brightness(self, brightness: int) -> object:
        # Upstream xiaozhi tool (mcp_server.cc), present because the board has a backlight.
        return self._call("self.screen.set_brightness", {"brightness": brightness})

    def set_face_background(self, palette: str, night: bool) -> object:
        # The face palette tool is a Home-preset extra the v1 firmware does not carry. A unit that
        # answers "unknown tool" is asked once; after that the call is skipped and counted as done,
        # so the night edge (brightness, lights) still applies.
        if self._no_face_background:
            return {"supported": False}
        try:
            return self._call(
                "self.screen.set_face_background", {"palette": palette, "night": night}
            )
        except NotSupported:
            self._no_face_background = True
            LOG.info("StackChan firmware has no set_face_background tool; the face color stays as flashed")
            return {"supported": False}

    def set_idle_motion(self, enabled: bool) -> object:
        return self._call("self.robot.set_idle_motion", {"enabled": enabled})

    def get_ambient_light(self) -> float | None:
        if time.monotonic() < getattr(self, "_light_missing_until", 0.0):
            return None  # the image has no light sensor tool: ask again in ten minutes, not every minute
        try:
            result = self._call("self.screen.get_ambient_light", {})
        except Exception as exc:
            if "unknown tool" in str(exc).lower():
                self._light_missing_until = time.monotonic() + 600.0
            return None
        if isinstance(result, dict) and isinstance(result.get("lux"), (int, float)):
            # The raw sensor counts (firmware patch 065), kept for the minute light log.
            self.last_light_raw = (result.get("ch0"), result.get("ch1"))
            self.last_lux = float(result["lux"])
            return float(result["lux"])
        return None

    def get_device_status(self) -> dict[str, object]:
        """The firmware's read-only device status: speaker, screen, battery and network class."""
        result = self._call("self.get_device_status", {})
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except ValueError:
                return {}
        return result if isinstance(result, dict) else {}

    def get_battery_status(self) -> dict[str, object]:
        """Read battery status using the firmware's read-only MCP tool."""
        result = self._call("self.battery.get_status", {})
        if (
            not isinstance(result, dict)
            or type(result.get("percent")) is not int
            or not 0 <= result["percent"] <= 100
            or type(result.get("charging")) is not bool
        ):
            raise BodyLost(
                "StackChan returned invalid battery status. Check firmware compatibility and "
                "reconnect."
            )
        return result

    def push_action(self, action: str, arguments: dict[str, object]) -> object:
        names = {
            "create_reminder": "self.robot.create_reminder",
            "get_reminders": "self.robot.get_reminders",
            "stop_reminder": "self.robot.stop_reminder",
            "listen_window": "self.audio.listen",
            "speak": "self.audio.notify",
            "alert": "self.audio.alert",
        }
        name = names.get(action)
        if name is None:
            raise NotSupported(f"Unknown StackChan push action '{action}'")
        return self._call(name, arguments)

    def device_supports(self, feature: str) -> bool:
        return self.server.device_supports(feature)

    def create_notification_audio(self, message: object, device_id: str | None = None) -> str:
        return self.server.create_notification_audio(message, device_id)

    def notify(self, audio_url: str) -> object:
        self.server.refuse_on_loop("notify", self.timeout)
        try:
            return asyncio.run_coroutine_threadsafe(
                self.server.send_notify(audio_url), self.server._loop
            ).result(timeout=self.timeout)
        except Exception as exc:
            if isinstance(exc, NotSupported):
                raise
            raise BodyLost("StackChan notify push failed; reconnect and retry.") from exc

    def take_photo(self, purpose: str | None = None) -> bytes | None:
        # The camera is a Home-preset feature the v1 firmware does not carry. A unit that answers
        # "unknown tool" is asked once; after that there is simply no photo (None), no error.
        if self._no_take_photo:
            return None
        try:
            args: dict[str, object] = {"question": "Describe what you see."}
            if purpose:
                args["purpose"] = purpose  # "detect": only looking for a face, so the unit shows no camera icon, flash or click (firmware HS07)
            return self._call("self.camera.take_photo", args)
        except NotSupported:
            self._no_take_photo = True
            LOG.info("StackChan firmware has no take_photo tool; no photos will be asked for")
            return None

    def send_avatar_frame(self, frame: bytes) -> object:
        self.server.refuse_on_loop("send_avatar_frame", self.timeout)
        token = ACTIVE_UNIT.set(self.device_id) if getattr(self, "device_id", None) else None  # a client bound to one unit never fans a face out to all
        try:
            return asyncio.run_coroutine_threadsafe(
                self.server.send_expression_frame(frame), self.server._loop
            ).result(timeout=self.timeout)
        except Exception as exc:
            raise BodyLost(
                "StackChan camera stream command failed. Reconnect it and retry."
            ) from exc
        finally:
            if token is not None:
                ACTIVE_UNIT.reset(token)

    def cancel_pending(self) -> None:
        self.server.cancel_device_calls("self.robot.set_head_angles")

    def companion(self) -> StackChanCompanion:
        """Dance, touch events and saved Wi-Fi: the firmware tools of patches 020, 021, 023."""
        from maipai_body.bodies.stackchan.companion import StackChanCompanion

        return StackChanCompanion(self._call)

    def _call(self, name: str, arguments: dict[str, object]) -> object:
        try:
            try:
                return self._call_raw(name, arguments)
            except BodyLost:
                if name not in _READ_ONLY_TOOLS:
                    raise
                # A read-only question is safe to ask twice; one slow reply is not a lost robot.
                time.sleep(0.5)
                return self._call_raw(name, arguments)
        except Exception as exc:
            self._log_call_failure(name, exc)
            raise

    def _fan_out(self, name: str, arguments: dict[str, object]) -> object:
        """Send a household setting to every connected unit. The first unit's answer is the result; a unit that fails is
        logged and does not stop the others."""
        first: object = None
        first_error: Exception | None = None
        for index, device_id in enumerate(list(self.server._sessions)):
            try:
                reply = self.server.call_device_tool(name, arguments, timeout=self.timeout, device_id=device_id)
            except Exception as exc:
                self._log_call_failure(name, exc)
                if index == 0:
                    first_error = exc
                continue
            if index == 0 or first is None:
                first = reply
        if first is None and first_error is not None:
            raise first_error
        return first

    def _log_call_failure(self, name: str, exc: Exception) -> None:
        """Say why a device tool call failed, once a minute per tool (the raised text is vague)."""
        now = time.monotonic()
        last = self._failure_logged.get(name, float("-inf"))
        if now - last < 60.0:
            return
        self._failure_logged[name] = now
        cause = exc.__cause__ or exc
        LOG.warning(
            "StackChan tool %s failed: %s: %s", name, type(cause).__name__, str(cause)[:200]
        )

    def for_unit(self, device_id: str) -> XiaozhiDeviceClient:
        """A client whose calls all go to one unit (the per-unit services use these)."""
        return XiaozhiDeviceClient(self.server, timeout=self.timeout, device_id=device_id)

    def _call_raw(self, name: str, arguments: dict[str, object]) -> object:
        try:
            if getattr(self, "device_id", None) is not None:
                return self.server.call_device_tool(name, arguments, timeout=self.timeout, device_id=self.device_id)
            if name in _FAN_OUT_TOOLS and ACTIVE_UNIT.get() is None and len(self.server._sessions) > 1:
                return self._fan_out(name, arguments)
            return self.server.call_device_tool(name, arguments, timeout=self.timeout)
        except (BodyLost, EstopEngaged, NotSupported, OutOfEnvelope):
            raise
        except concurrent.futures.CancelledError as exc:
            raise EstopEngaged(
                "Robot command was canceled by the software stop. Release it before retrying."
            ) from exc
        except RuntimeError as exc:
            message = str(exc)
            normalized = message.lower()
            if any(
                term in normalized for term in ("out of range", "outside the limit", "envelope")
            ):
                raise OutOfEnvelope(message) from exc
            # "explain url or token is not set": the unit has the camera tool but no vision service
            # behind it (the v1 firmware carries none), so a photo can never come back from it.
            if any(
                term in normalized
                for term in (
                    "not supported",
                    "unsupported",
                    "unknown tool",
                    "explain url or token is not set",
                )
            ):
                part, capability = self._tool_contract(name)
                raise NotSupported(
                    f"StackChan does not support {name}: {message}",
                    part=part,
                    capability=capability,
                    fix="Use a command supported by this StackChan profile.",
                ) from exc
            raise BodyLost(
                f"StackChan did not complete {name}. Check its connection and retry."
            ) from exc
        except (ConnectionError, TimeoutError, PermissionError, ValueError) as exc:
            raise BodyLost(f"StackChan did not complete {name}. Reconnect it and retry.") from exc
        except Exception as exc:
            raise BodyLost(
                f"StackChan did not complete {name}. Check its connection and retry."
            ) from exc

    @staticmethod
    def _tool_contract(name: str) -> tuple[str, str]:
        if name.startswith("self.robot.set_head_angles") or name.startswith(
            "self.robot.get_head_angles"
        ):
            return "head", "head_pan_tilt"
        if name.startswith("self.robot.set_led_color"):
            return "leds", "light_ring"
        if name.startswith("self.audio_speaker.set_volume"):
            return "audio", "speaker"
        return "", ""


class RobotAdapter(Protocol):
    """Minimal body seam. A later StackChan profile adapts the shared robot object."""

    async def set_head_angles(
        self, yaw: int | None, pitch: int | None, speed: int = 150
    ) -> object: ...

    async def get_head_angles(self) -> object: ...

    async def set_led_color(self, red: int, green: int, blue: int) -> object: ...

    async def set_volume(self, volume: int) -> object: ...


AudioHandler = Callable[[str, bytes], Awaitable[None]]


MAX_MEDIA_PCM = 32_000  # one second of 16 kHz mono; the unit sends 200 ms


def media_pcm(value: object) -> bytes | None:
    """The samples of one idle audio frame, or None when it is not a sane one. Never logged."""
    if not isinstance(value, str) or len(value) > MAX_MEDIA_PCM * 4 // 3 + 4:
        return None
    try:
        return base64.b64decode(value, validate=True)
    except ValueError:
        return None


class XiaozhiServer:
    def __init__(
        self,
        pairing: PairingStore,
        robot: RobotAdapter | None,
        audio_handler: AudioHandler | None = None,
        *,
        version: str = "1",
        server_name: str = "MaiPai Bot",
        idle_timeout: float = 30.0,
        vision_host: str = "127.0.0.1",
        vision_port: int = 8767,
        max_photo_bytes: int = 2 * 1024 * 1024,
        advertised_vision_url: str | None = None,
        notification_audio_handler: Callable[[str], Awaitable[str]] | None = None,
    ) -> None:
        self.pairing = pairing
        self.robot = robot
        self.audio_handler = audio_handler
        #: Idle audio (firmware patch MT01), by unit: a text frame of its own, so it never reaches ``audio_handler``.
        self.media_audio_handler: Callable[[str, bytes], None] | None = None
        self.turn_handler: Callable[[str, str, str], Awaitable[None]] | None = None
        self.version = version
        self.server_name = server_name
        self.idle_timeout = idle_timeout
        self.proof_timeout = PROOF_TIMEOUT_S  # decision 39: how long a key-only unit has after the hello answer to send its proof
        self.vision_host = vision_host
        self.vision_port = vision_port
        self.max_photo_bytes = max_photo_bytes
        # BOT-SELF-TEST-01: set by the app; both are None until a robot is attached.
        self.session_listeners: list[Callable[[str], None]] = []
        # Warns, and later restarts the unit, when it stays connected but stops answering tools.
        self.watchdog = DeviceWatchdog(reboot=self._request_unit_restart)
        # What the unit reports of its own restart guard and microphone, and the wake engine
        # self-test schedule (design note stackchan-self-healing-2026-11-13).
        self.heal = SelfHealState()
        self.exchange = ExchangeRegistry()  # link key exchanges waiting for the owner's six digits
        self._turns_running = 0
        self.wake_tester = WakeSelfTest(
            self.heal,
            is_idle=lambda: not self._speaking and self._turns_running == 0,
            is_connected=lambda: bool(self._sessions),
        )
        # Every unit after the first has its own restart guard facts and wake self-test (docs/plan/per-unit-behavior.md, step 5): the first unit keeps
        # `self.heal` and `self.wake_tester`. `primary_unit` is set by the app; until then every unit is the first one.
        self.primary_unit: Callable[[], str | None] = lambda: None
        self.unit_hold_listeners: list[Callable[[str, bool], object]] = []
        self._unit_heals: dict[str, tuple[SelfHealState, WakeSelfTest]] = {}
        self._heal_task: asyncio.Task[None] | None = None
        self.selftest_checks: Callable[[], list[dict[str, str]]] | None = None
        self.selftest_runner: Callable[[list[str] | None], list[dict[str, object]]] | None = None
        self.advertised_vision_url = advertised_vision_url
        self.notification_audio_handler = notification_audio_handler
        self._vision_runner: web.AppRunner | None = None
        self._vision_site: web.TCPSite | None = None
        self._photos: dict[str, bytes] = {}
        self._photo_waiters: dict[str, asyncio.Future[bytes]] = {}
        self._camera_streaming: set[str] = set()
        self._avatar_frame_sender: Callable[[str, bytes], Awaitable[None]] | None = None
        self._server: Any = None
        # Encrypted link (link_security.py): set by the app. None means every connection is plain.
        self.link: LinkSecurity | None = None
        self.assets = None  # assets.AssetService: signed, ranged pack delivery to a unit on request (set by the host)
        self._tls_server: Any = None
        self._tls_site: web.TCPSite | None = None
        self.tls_port = 0
        self.tls_http_port = 0
        self._sessions: dict[str, ServerConnection] = {}
        self._session_ids: dict[str, str] = {}
        self._session_features: dict[str, dict[str, Any]] = {}
        self._hello_ready: set[str] = set()
        self._pending_stop_uplink: dict[str, bool] = {}
        self._session_credentials: dict[str, tuple[str, str]] = {}
        self._tickets: dict[str, tuple[str, float]] = {}  # web-port ticket -> (device id, expiry)
        self._session_info: dict[str, tuple[str | None, float]] = {}
        self._pending_device_calls: dict[str, tuple[asyncio.Future[object], str, str]] = {}
        self._early_device_replies: dict[str, dict[str, Any]] = {}
        self._device_call_deadlines: dict[str, float] = {}
        self._next_device_request_id = itertools.count(1)
        # Patch FM03: this host's id for the unit's second remote floor (see maipai_body/remote_trust.py).
        self.remote_host_id = new_host_id()
        self._speaking: set[str] = set()
        self._source_requests: dict[str, list[float]] = {}
        self._notification_audio: dict[tuple[str, str], bytes] = {}
        self._firmware_files: dict[tuple[str, str], tuple[bytes, float]] = {}
        self.firmware_update_status: tuple[bool | None, int | None] = (None, None)
        self._session_ready = asyncio.Event()
        self._loop: asyncio.AbstractEventLoop | None = None

    async def start(
        self,
        host: str = "127.0.0.1",
        port: int = 8765,
        ssl: ssl.SSLContext | None = None,
    ) -> None:
        self._loop = asyncio.get_running_loop()
        # Every turn spends threads on blocking work (speech to text listens for the whole utterance, the model stream, text to speech). The
        # default pool (CPU count plus four, at most 32) let about twenty turns work and starved the rest, so the pool is sized for a fleet.
        import os
        from concurrent.futures import ThreadPoolExecutor

        try:
            workers = max(32, int(os.environ.get("MAIPAI_WORKERS", "256")))
        except ValueError:
            workers = 256
        self._loop.set_default_executor(ThreadPoolExecutor(max_workers=workers, thread_name_prefix="stackchan-work"))
        LOG.info("StackChan link worker pool: at most %d threads (they are kept once started)", workers)
        self._heal_task = asyncio.create_task(self._heal_loop())
        self._server = await serve(
            self.handle,
            host,
            port,
            max_size=2**20,
            ping_interval=20,
            ping_timeout=20,
            ssl=ssl,
            logger=listener_logger(),
        )
        app = web.Application(
            client_max_size=self.max_photo_bytes, middlewares=[self._link_middleware]
        )
        self._http_app = app
        app.router.add_post("/vision/{device_id}", self._receive_photo)
        app.router.add_get("/notify/{device_id}/{audio_id}.ogg", self._serve_notify_audio)
        app.router.add_get("/firmware/{device_id}/{token}", self._serve_firmware_file)
        app.router.add_get("/assets/{device_id}/{asset_id}/manifest", self._serve_asset_manifest)
        app.router.add_get("/assets/{device_id}/{asset_id}/data", self._serve_asset_data)
        app.router.add_get("/selftest/checks", self._selftest_list)
        app.router.add_post("/selftest/run", self._selftest_run)
        app.router.add_post("/robot/updating", self._robot_updating)
        app.router.add_post("/robot/updated", self._robot_updated)
        self._vision_runner = web.AppRunner(app)
        await self._vision_runner.setup()
        self._vision_site = web.TCPSite(self._vision_runner, self.vision_host, self.vision_port)
        await self._vision_site.start()
        if self.vision_port == 0 and self._vision_site._server is not None:
            sockets = self._vision_site._server.sockets
            if sockets:
                self.vision_port = int(sockets[0].getsockname()[1])

    async def start_encrypted(self, host: str, port: int, http_port: int) -> None:
        """Open the encrypted voice WebSocket and the encrypted HTTP route (TLS 1.2 with a PSK).

        Call after start(), which builds the HTTP routes the encrypted route shares. Any address works:
        there is no hostname or certificate check in a PSK link."""
        if self.link is None:
            raise RuntimeError("Set voice.link before opening the encrypted listeners.")

        async def handle_encrypted(websocket: ServerConnection) -> None:
            await self.handle(websocket, encrypted=True)

        self._tls_server = await serve(
            handle_encrypted,
            host,
            port,
            max_size=2**20,
            ping_interval=20,
            ping_timeout=20,
            ssl=self.link.ssl_context(),
            logger=listener_logger(),
        )
        self.tls_port = int(self._tls_server.sockets[0].getsockname()[1])
        if self._vision_runner is not None:
            self._tls_site = web.TCPSite(
                self._vision_runner, host, http_port, ssl_context=self.link.ssl_context()
            )
            await self._tls_site.start()
            if http_port == 0 and self._tls_site._server is not None:
                sockets = self._tls_site._server.sockets
                if sockets:
                    self.tls_http_port = int(sockets[0].getsockname()[1])
                    return
        self.tls_http_port = http_port

    async def close(self) -> None:
        if self._tls_server is not None:
            self._tls_server.close()
            await self._tls_server.wait_closed()
            self._tls_server = None
        if self._tls_site is not None:
            await self._tls_site.stop()
            self._tls_site = None
        if self._heal_task is not None:
            self._heal_task.cancel()
            self._heal_task = None
        for device_id in tuple(self._camera_streaming):
            await self._stop_camera(device_id)
        if self._vision_runner is not None:
            await self._vision_runner.cleanup()
            self._vision_runner = None
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    EXCHANGE_STEP_TIMEOUT_S = 10.0

    async def _pair_exchange(self, websocket: ServerConnection, device_id: str, client_id: str) -> None:
        """The unit pairs with the key exchange (docs/plan/link-key-exchange.md): pair_start, nonce, then the owner types the six
        digits on the host page. Messages are JSON text frames; nothing secret is logged."""
        import base64

        def b64(value: bytes) -> str:
            return base64.b64encode(value).decode("ascii")

        async def say(payload: dict) -> None:
            await websocket.send(json.dumps(payload))

        async def step(expected: str) -> dict:
            raw = await asyncio.wait_for(websocket.recv(), timeout=self.EXCHANGE_STEP_TIMEOUT_S)
            message = json.loads(raw)
            if not isinstance(message, dict) or message.get("type") != expected:
                raise ExchangeError("The pairing messages arrived in the wrong order. Restart pairing on the robot.")
            return message

        try:
            source = websocket.remote_address[0] if websocket.remote_address else "unknown"
            if not self._allow_pairing_request(source):
                await websocket.close(code=1013, reason="Too many pairing requests from this address. Wait 10 minutes and retry.")
                return
            if not (self.pairing._valid_id(device_id) and self.pairing._valid_client_id(client_id)):
                await websocket.close(code=1008, reason="Missing valid Device-Id or Client-Id. Set both headers and reconnect.")
                return
            start = await step("pair_start")
            reply = self.exchange.begin(device_id, base64.b64decode(str(start.get("pk_u", "")), validate=True), client_id)
            await say({"type": "pair_host", "pk_h": b64(reply.start_reply["pk_h"]), "c": b64(reply.start_reply["c"])})
            nonce = await step("pair_nonce")
            await say({"type": "pair_reveal", **{"n_h": b64(self.exchange.reveal(device_id, base64.b64decode(str(nonce.get("n_u", "")), validate=True))["n_h"])}})
            LOG.info("StackChan pairing exchange: unit ...%s shows six digits; waiting for the owner to type them on the host page", device_id[-5:])
            deadline = time.monotonic() + 300.0
            while time.monotonic() < deadline:
                result = self.exchange.results.get(device_id.lower())
                if result == "paired":
                    await say({"type": "paired"})
                    await websocket.close(code=1000, reason="Paired.")
                    return
                if result == "failed":
                    await say({"type": "pair_failed", "reason": "The code did not match. Nothing was paired."})
                    await websocket.close(code=1008, reason="Pairing failed.")
                    return
                await asyncio.sleep(0.25)
            await say({"type": "pair_failed", "reason": "The code was not typed in time."})
            await websocket.close(code=1008, reason="Pairing timed out.")
        except (ExchangeError, ValueError, TimeoutError, asyncio.TimeoutError) as error:
            try:
                await say({"type": "pair_failed", "reason": str(error) if isinstance(error, ExchangeError) else "The pairing message was not valid."})
                await websocket.close(code=1008, reason="Pairing failed.")
            except Exception:
                pass
        except (ConnectionClosed, OSError):
            LOG.info("StackChan pairing exchange ended: the unit closed its connection")
        except Exception:
            LOG.warning("StackChan pairing exchange stopped", exc_info=True)

    def approve_exchange(self, device_id: str, code: str, source: str = "", reserved: bool = True) -> None:
        """The owner typed the six digits for a unit: finish the exchange and keep the link key. Raises ExchangeError in plain words.
        ``source`` is the address the code came from (wrong codes are counted per source); ``reserved`` is the owner's own side."""
        key = self.exchange.approve(device_id, code, source, reserved)
        self.pairing.store_link_key(device_id, self.exchange.client_ids.get(device_id.lower(), ""), key)

    def waiting_exchanges(self) -> list[str]:
        return self.exchange.pending_devices()

    @staticmethod
    def _is_hello(message: object) -> bool:
        """True for a text frame that is a JSON object of type hello (the only frame a key-only plain connection may open with)."""
        if not isinstance(message, str):
            return False
        try:
            data = json.loads(message)
        except (ValueError, RecursionError):
            return False
        return isinstance(data, dict) and data.get("type") == "hello"

    async def _send_proof_rejected(self, websocket: ServerConnection, reason: str) -> None:
        """One text frame so the unit can say why (its socket layer shows no close code): {"type":"proof_rejected","reason":"<one short word>"}.

        The reason is one of wrong, missing, malformed, repeated, downgrade: never a secret, never the expected value."""
        try:
            await websocket.send(json.dumps({"type": "proof_rejected", "reason": reason}))
        except Exception:  # noqa: BLE001 - the close below still ends the connection
            pass

    async def _refuse_proof(self, websocket: ServerConnection, device_id: str, why: str, reason: str = "wrong") -> None:
        """Close a key-only plain connection that did not prove it holds K. The log names the unit by five characters and holds no key material."""
        LOG.warning("StackChan link: unit ...%s did not prove its pairing key (%s); connection closed", device_id[-5:], why)
        if self.link is not None and self.pairing.link_proven(device_id):
            self.link.note_downgrade(device_id, True)  # it proved itself before: the dashboard says why it is refused now
        await self._send_proof_rejected(websocket, reason)
        await websocket.close(code=1008, reason=PROOF_REFUSAL)

    @staticmethod
    def _proof_reason(message: object) -> str:
        """malformed for anything that is not a JSON proof frame of the right shape; wrong for a well formed proof that did not verify."""
        if not isinstance(message, str):
            return "malformed"
        try:
            data = json.loads(message)
        except (ValueError, RecursionError):
            return "malformed"
        ok = isinstance(data, dict) and data.get("type") == "proof" and all(isinstance(data.get(k), str) for k in ("session_id", "device_id", "mac"))
        return "wrong" if ok else "malformed"

    def _plain_link_allowed(self, device_id: str) -> bool:
        """True when this unit's link policy lets a plain connection in (anything but "required")."""
        link = self.link
        return link is not None and link.mode(device_id) != "required"

    async def handle(self, websocket: ServerConnection, *, encrypted: bool = False) -> None:
        self._loop = asyncio.get_running_loop()
        device_id = websocket.request.headers.get("Device-Id", "")
        client_id = websocket.request.headers.get("Client-Id", "")
        protocol_version = websocket.request.headers.get("Protocol-Version", "1")
        if protocol_version != "1":
            await websocket.close(
                code=1002,
                reason="Protocol-Version is unsupported. Set it to 1 in NVS and reconnect.",
            )
            return
        auth = websocket.request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else None
        enrollment_token = None
        authorized = self.pairing.authorize(device_id, client_id, token)
        key_only = False  # True for a unit on the plain port that is authorized by its key record alone (decision 39)
        wants_exchange = not encrypted and websocket.request.headers.get("Pair-Exchange") == "1"
        if not authorized and (encrypted or (self._plain_link_allowed(device_id) and not wants_exchange)):  # a unit that asks to pair again is not a plain session
            # Paired with the key exchange: the encrypted link plus the Client-Id are the credential. Decision 39: while the policy is
            # "allowed" the plain port accepts the same record by Device-Id and Client-Id alone (as strong as the old token on a plain
            # link); "required" never does. A unit that announces the first-frame proof, or any such unit once PLAIN_LINK_PROOF is on,
            # is not a session until its proof (keyed with K) has been verified below.
            authorized = self.pairing.authorize_link(device_id, client_id)
            key_only = authorized and not encrypted
        if not authorized:
            enrollment_token = self.pairing.redeem_enrollment(device_id, client_id, token)
        else:
            self.pairing.spend_enrollment(device_id)
        if not authorized and enrollment_token is None and not encrypted and websocket.request.headers.get("Pair-Exchange") == "1":
            await self._pair_exchange(websocket, device_id, client_id)
            return
        if not authorized and enrollment_token is None:
            try:
                source = websocket.remote_address[0] if websocket.remote_address else "unknown"
                LOG.info("StackChan connection refused: Device-Id %s from %s: %s", device_id, source, self.pairing.reject_reason(device_id, client_id, token))
                if not self.pairing.recognizes_device(device_id, client_id) and not (
                    self._allow_pairing_request(source)
                ):
                    await websocket.close(
                        code=1013,
                        reason=(
                            "Too many pairing requests from this address. Wait 10 minutes "
                            "and retry."
                        ),
                    )
                    return
                self.pairing.request(device_id, client_id)
                # The ids an admin needs to approve this unit; the token is never logged.
                LOG.info(
                    "StackChan pairing request: Device-Id %s Client-Id %s is not approved yet",
                    device_id,
                    client_id,
                )
            except ValueError:
                await websocket.close(
                    code=1008,
                    reason="Missing valid Device-Id or Client-Id. Set both headers and reconnect.",
                )
                return
            await websocket.close(
                code=1008,
                reason=(
                    "Device is not approved. Ask a Bot admin to "
                    "approve this Device-Id in the dashboard, then "
                    "provision its token file."
                ),
            )
            return

        if self.link is not None:
            refusal = self.link.refusal(device_id, encrypted)
            if refusal is not None:
                LOG.warning(
                    "StackChan link: refused a %s connection from unit ...%s (%s)",
                    "encrypted" if encrypted else "plain",
                    device_id[-5:],
                    self.link.mode(device_id),
                )
                await websocket.close(code=1008, reason=refusal)
                return
        session_id = uuid.uuid4().hex  # 32 hex characters: inside the 16 to 64 character rule of the proof
        # A key-only plain connection is not a session until it is past the hello and, when a proof is due, past the proof. Until then it takes no
        # place in the session table, no tool call, no audio and no setting, and it cannot displace the live session of the same unit.
        registered = False
        stage = "hello" if key_only else "active"  # key-only: hello, then (proof), then active
        proof_verified = False
        pending_features: Any = {}

        def register(proof: str | None) -> None:
            nonlocal registered
            if self.link is not None:
                self.link.replay.issue(device_id, session_id)
                self.link.note_connected(device_id, encrypted)
                self.link.note_proof(device_id, proof)
            stale = self._sessions.get(device_id)
            if stale is not None:
                asyncio.create_task(self._close_stale_session(stale))
            self._sessions[device_id] = websocket
            self._session_ids[device_id] = session_id
            self._hello_ready.discard(device_id)
            self._session_credentials[device_id] = (client_id, enrollment_token or token or "")
            remote = websocket.remote_address
            self._session_info[device_id] = (remote[0] if remote else None, time.time())
            bind_camera = getattr(self.robot, "bind_avatar_camera", None)
            if callable(bind_camera) and self._avatar_frame_sender is not None:
                avatar_server = getattr(self._avatar_frame_sender, "__self__", None)
                if avatar_server is not None:
                    bind_camera(avatar_server, device_id)
            self._session_ready.set()
            registered = True
            self._notify_session_listeners(device_id)

        def adopt_features() -> None:
            self._session_features[device_id] = dict(pending_features) if isinstance(pending_features, dict) else {}
            if self.link is not None:
                self.link.note_features(device_id, pending_features)

        if stage == "active":
            register(None)
        hello_received = False
        idle_opus: IdleOpusDecoder | None = None  # firmware patch IS01
        try:
            while True:
                try:
                    if stage == "proof":
                        message = await asyncio.wait_for(websocket.recv(), timeout=self.proof_timeout)
                    elif hello_received:
                        message = await websocket.recv()
                    else:
                        message = await asyncio.wait_for(
                            websocket.recv(), timeout=self.idle_timeout
                        )
                except TimeoutError:
                    if stage == "proof":
                        await self._refuse_proof(websocket, device_id, "no proof arrived in time", "downgrade" if self.pairing.link_proven(device_id) and not announces_proof(pending_features) else "missing")
                        break
                    await websocket.close(
                        code=1001,
                        reason=(
                            "No xiaozhi frame arrived before the idle timeout. Send a hello "
                            "frame, then reconnect."
                        ),
                    )
                    break
                if not (
                    self._session_authorized(device_id)
                    if registered
                    else self.pairing.authorize_link(device_id, client_id)
                ):
                    await websocket.close(
                        code=1008,
                        reason=(
                            "This pairing was revoked. Ask an admin to approve it again, "
                            "then provision a new token."
                        ),
                    )
                    break
                if stage == "proof":
                    # The proof must be the first frame after the hello answer: any other frame, a wrong proof or a malformed one ends the connection.
                    if self.link is not None and self.link.verify_proof(device_id, session_id, message):
                        stage, proof_verified = "active", True
                        self.pairing.mark_link_proven(device_id)  # decision 39: from now on this unit must always prove itself
                        self.link.note_downgrade(device_id, False)
                        register("verified")
                        adopt_features()
                        continue
                    await self._refuse_proof(websocket, device_id, "the first frame after the hello was not a valid proof", self._proof_reason(message))
                    break
                if stage == "hello" and not self._is_hello(message):
                    await self._refuse_proof(websocket, device_id, "a frame came before the hello", "malformed")
                    break
                if registered:
                    self.watchdog.note_message(audio=isinstance(message, bytes))
                if isinstance(message, bytes):
                    if device_id in self._camera_streaming:
                        self._photos[device_id] = message
                    elif self.audio_handler:
                        await self.audio_handler(session_id, message)
                    continue
                try:
                    data = json.loads(message)
                except json.JSONDecodeError:
                    await self._send_error(
                        websocket,
                        session_id,
                        -32700,
                        "Invalid JSON. Send a xiaozhi JSON text frame.",
                    )
                    continue
                kind = data.get("type")
                if (
                    self.link is not None
                    and registered
                    and isinstance(data, dict)
                    and not self.link.replay.accepts(device_id, data.get("session_id"))
                ):
                    # The frame is dropped, not answered with a closed socket: a unit that reconnects can still send a
                    # few frames of its old session, and closing the socket for that made it reconnect in a loop (2026-11-17).
                    LOG.debug(
                        "StackChan link: dropped a frame with a stale or unknown session id from unit ...%s",
                        device_id[-5:],
                    )
                    continue
                if kind == "maipai_media_audio":
                    if registered and self.media_audio_handler is not None:
                        if data.get("codec") == "opus":  # firmware patch IS01: the idle stream as Opus packets
                            if idle_opus is None:
                                idle_opus = IdleOpusDecoder()
                            pcm = idle_opus.pcm(data.get("data"))
                        else:
                            pcm = media_pcm(data.get("data"))
                        if pcm is not None:
                            self.media_audio_handler(device_id, pcm)
                    continue
                if kind == "hello":
                    if hello_received:
                        await self._send_error(
                            websocket,
                            session_id,
                            -32600,
                            "Repeated hello frame for this session. Continue using the active "
                            "session, or reconnect the device to start a new one.",
                        )
                        continue
                    hello_received = True
                    crash_line = hello_crash_line(data)
                    if crash_line:
                        LOG.warning("StackChan hello carries the last crash: %s", crash_line)
                    features = data.get("features", {})
                    pending_features = features
                    if registered:
                        adopt_features()
                    feature_listener = getattr(
                        getattr(self.turn_handler, "__self__", None), "session_features", None
                    )
                    if callable(feature_listener):
                        feature_listener(session_id, pending_features)
                    hello_reply = {
                        "type": "hello",
                        "version": 1,
                        "transport": "websocket",
                        "session_id": session_id,
                        "audio_params": {
                            "format": "opus",
                            "sample_rate": 24000,
                            "channels": 1,
                            "frame_duration": 60,
                        },
                    }
                    if enrollment_token is not None:
                        hello_reply["maipai_token"] = enrollment_token
                    await websocket.send(json.dumps(hello_reply))
                    self._hello_ready.add(device_id)
                    pending_stop_uplink = self._pending_stop_uplink.pop(device_id, None)
                    if pending_stop_uplink is not None:
                        await self._json(
                            websocket,
                            session_id,
                            "tts",
                            {"state": "stop_uplink", "enabled": pending_stop_uplink},
                        )
                    if stage == "hello":
                        # Key-only plain connection: a unit that announces the proof (or any, once PLAIN_LINK_PROOF is on) must send it next.
                        if self.link is not None and self.link.proof_required(announces_proof(features), device_id):
                            stage = "proof"
                        else:
                            stage = "active"  # older firmware while the flag is off: the Device-Id and Client-Id path, shown on the dashboard
                            register("missing")
                            adopt_features()
                elif kind == "proof" and key_only:
                    if proof_verified:
                        LOG.warning("StackChan link: unit ...%s sent its proof a second time; connection closed", device_id[-5:])
                        await self._send_proof_rejected(websocket, "repeated")
                        await websocket.close(code=1008, reason="The robot sent its proof a second time. Reconnect it.")
                        break
                    # This connection was not asked for a proof (older firmware, or require_proof is off): the frame is ignored.
                elif kind == "listen":
                    state = data.get("state")
                    if state in {"start", "detect", "stop"} and self.turn_handler is not None:
                        await self._call_turn_handler(
                            session_id, device_id, state, data.get("mode"), data.get("aec"), data.get("turn_id"),
                            data.get("cue_ms"),
                        )
                    if state in {"start", "detect"}:
                        if data.get("mode") == "realtime":
                            await self._json(websocket, session_id, "tts", {"state": "start"})
                    elif state == "stop":
                        await self._json(websocket, session_id, "tts", {"state": "stop"})
                elif kind == "abort":
                    self._speaking.discard(device_id)
                    if self.turn_handler is not None:
                        await self.turn_handler(session_id, device_id, "abort")
                    await self._json(websocket, session_id, "tts", {"state": "stop"})
                elif kind == "mcp":
                    await self._mcp(websocket, session_id, data.get("payload", {}))
                else:
                    await self._send_error(
                        websocket,
                        session_id,
                        -32600,
                        "Unsupported message type. Send hello, listen, abort, or mcp.",
                    )
        except ConnectionClosedError as exc:
            if any(close is not None and close.code == 1009 for close in (exc.rcvd, exc.sent)):
                LOG.warning(
                    "StackChan sent a frame larger than 1 MiB. Send smaller frames and reconnect."
                )
            else:
                LOG.info(
                    "StackChan connection closed during a session. Reconnect the device and "
                    "retry the turn."
                )
        except ConnectionClosedOK:
            LOG.info("StackChan session closed. Reconnect the device to start another turn.")
        except Exception as exc:
            LOG.info("StackChan session ended: %s", type(exc).__name__)
        finally:
            if registered:  # a connection that never became a session touched no shared state, so it cleans up none
                await self._end_session(websocket, device_id, session_id)

    async def _end_session(self, websocket: ServerConnection, device_id: str, session_id: str) -> None:
        if self.turn_handler is not None:
            try:
                await self.turn_handler(session_id, device_id, "abort")
            except Exception:
                LOG.warning("Could not cancel the StackChan voice turn on disconnect")
        if device_id in self._camera_streaming:
            await self._stop_camera(device_id)
        camera_disconnected = getattr(self.robot, "camera_disconnected", None)
        if callable(camera_disconnected):
            try:
                await asyncio.to_thread(camera_disconnected)
            except Exception:
                LOG.warning("Could not clear StackChan camera indicator on disconnect")
        if self.link is not None:
            self.link.replay.release(device_id, session_id)
        if self._sessions.get(device_id) is websocket:
            if self.link is not None:
                self.link.note_disconnected(device_id)
            self._sessions.pop(device_id, None)
            self._session_credentials.pop(device_id, None)
            self.end_tickets(device_id)
            self._session_info.pop(device_id, None)
            self._session_features.pop(device_id, None)
            self._session_ids.pop(device_id, None)
            self._early_device_replies.clear()
        if not self._sessions:
            self._session_ready.clear()
        self._speaking.discard(device_id)
        for request_id, (future, _name, pending_device_id) in list(
            self._pending_device_calls.items()
        ):
            if pending_device_id != device_id:
                continue
            if not future.done():
                future.set_exception(
                    ConnectionError(
                        "StackChan disconnected during a command. Reconnect and retry."
                    )
                )
                future.exception()  # read it here, so a caller that already gave up does not leave an unretrieved error in the log
            self._pending_device_calls.pop(request_id, None)

    async def _mcp(self, ws: ServerConnection, session_id: str, payload: dict[str, Any]) -> None:
        request_id = payload.get("id")
        if "result" in payload or "error" in payload:
            if type(request_id) is not int:
                LOG.warning("StackChan sent an MCP reply without a numeric id; ignoring it.")
                return
            request_key = str(request_id)
            # The waiter in _await_device_reply removes the entry; popping it here
            # loses a reply that lands before the waiter looks it up.
            call = self._pending_device_calls.get(request_key)
            pending = call[0] if call is not None else None
            if pending is None:
                self._prune_early_device_replies()
                deadline = self._device_call_deadlines.get(request_key)
                if deadline is None or deadline <= time.monotonic():
                    return
                self._early_device_replies[request_key] = payload
                while len(self._early_device_replies) > MAX_EARLY_DEVICE_REPLIES:
                    self._early_device_replies.pop(next(iter(self._early_device_replies)))
                return
            if pending is not None:
                self._resolve_device_reply(pending, payload)
            return
        if payload.get("method") == "ping" and "id" in payload:
            await self._json(
                ws,
                session_id,
                "mcp",
                {"payload": {"jsonrpc": "2.0", "id": request_id, "result": {}}},
            )

        elif payload.get("method") == "initialize" and "id" in payload:
            device_id = next((key for key, active in self._sessions.items() if active is ws), None)
            if device_id is None:
                return
            token = self.issue_ticket(device_id)  # never the long-lived pairing token
            url = self._vision_url(device_id)
            await self._json(
                ws,
                session_id,
                "mcp",
                {
                    "payload": {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "result": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {
                                "tools": {"listChanged": False},
                                "vision": {"url": url, "token": token},
                            },
                            "serverInfo": {"name": self.server_name, "version": self.version},
                        },
                    }
                },
            )

    TICKET_TTL_S = 12 * 3600.0

    def issue_ticket(self, device_id: str) -> str:
        """A random token for the unit's web-port calls (photos, notify audio, firmware). It is
        not the pairing token, works for this unit only and ends with the session."""
        now = time.monotonic()
        self._tickets = {k: v for k, v in self._tickets.items() if v[1] > now}
        ticket = secrets.token_urlsafe(24)
        self._tickets[ticket] = (device_id, now + self.TICKET_TTL_S)
        return ticket

    def ticket_ok(self, device_id: str, ticket: str | None) -> bool:
        entry = self._tickets.get(ticket or "")
        return bool(entry and entry[0] == device_id and entry[1] > time.monotonic())

    def end_tickets(self, device_id: str) -> None:
        self._tickets = {k: v for k, v in self._tickets.items() if v[0] != device_id}

    def _http_root(self, device_id: str) -> str:
        """The web address root told to a unit: the encrypted port when the unit is on the
        encrypted link (its token never travels in clear), else the plain port."""
        host = self.vision_host if self.vision_host not in {"0.0.0.0", "::"} else "127.0.0.1"
        if self.link is not None and self.link._current.get(device_id) and self.tls_http_port:
            return f"https://{host}:{self.tls_http_port}"
        return f"http://{host}:{self.vision_port}"

    def _vision_url(self, device_id: str) -> str:
        if self.advertised_vision_url:
            base = self.advertised_vision_url.rstrip("/")
            return base if "/vision/" in base else f"{base}/vision/{device_id}"
        return f"{self._http_root(device_id)}/vision/{device_id}"

    @web.middleware
    async def _link_middleware(self, request: web.Request, handler):
        """A unit set to `required` is refused on the plain web port (the link policy applies here too)."""
        device_id = request.match_info.get("device_id")
        if device_id and self.link is not None and not request.secure:
            reason = self.link.refusal(device_id, False)
            if reason:
                return web.json_response({"error": reason}, status=403)
        return await handler(request)

    @staticmethod
    def _selftest_refusal(request: web.Request) -> web.Response | None:
        """Self-test is a local administrator action, never a LAN API."""
        if request.remote not in {"127.0.0.1", "::1"}:
            return web.json_response(
                {
                    "error": "The self-test runs only from this computer. "
                    "Run python -m maipai_body.selftest on the Bot host."
                },
                status=403,
            )
        return None

    def heal_for(self, device_id: str | None) -> tuple[SelfHealState, WakeSelfTest]:
        """The restart guard facts and the wake self-test of one unit: the first unit's are `self.heal` and `self.wake_tester`."""
        primary = self.primary_unit()
        if device_id is None or primary is None or device_id == primary:
            return self.heal, self.wake_tester
        pair = self._unit_heals.get(device_id)
        if pair is None:
            state = SelfHealState(on_hold=lambda hold, d=device_id: [fn(d, hold) for fn in self.unit_hold_listeners])
            tester = WakeSelfTest(
                state,
                is_idle=lambda d=device_id: d not in self._speaking and self._turns_running == 0,
                is_connected=lambda d=device_id: d in self._sessions,
            )
            pair = self._unit_heals[device_id] = (state, tester)
        return pair

    async def _heal_loop(self) -> None:
        """Run the wake engine self-test schedule: its commands go to the unit as system frames."""
        while True:
            await asyncio.sleep(2.0)
            try:
                for command in self.wake_tester.tick():
                    if command == "reboot" and self.heal.hold:
                        continue  # the unit holds: three self-restarts this hour already
                    await self.send_system(command)
                for device_id, (state, tester) in list(self._unit_heals.items()):
                    if device_id not in self._sessions:
                        del self._unit_heals[device_id]  # a unit that left starts fresh when it comes back
                        continue
                    for command in tester.tick():
                        if command == "reboot" and state.hold:
                            continue  # this unit holds: three self-restarts this hour already
                        await self.send_system(command, device_id=device_id)
            except asyncio.CancelledError:
                raise
            except ConnectionError:
                pass  # no unit now; the test stays due
            except Exception:
                LOG.debug("StackChan self-heal tick failed", exc_info=True)

    def _request_unit_restart(self) -> None:
        """Ask the connected unit to restart itself (called from a tool-call thread). The unit
        refuses a fourth restart in an hour and says so (heal_hold); the host then stops asking."""
        if self._loop is None:
            return
        if self.heal.hold:
            LOG.info(
                "StackChan self-heal: not asking for a restart, the unit holds (three "
                "self-restarts this hour already)"
            )
            return
        asyncio.run_coroutine_threadsafe(self.send_system("reboot"), self._loop).result(timeout=5)

    async def send_system(self, command: str, *, device_id: str | None = None, **fields: object) -> None:
        """Send ``{"type": "system", "command": ...}`` to one device: the one named, else the unit whose turn is running,
        else the unit connected the longest (so self-heal keeps working with several units)."""
        if not self._sessions:
            raise ConnectionError(
                "No StackChan is connected. Wait for the robot to join, then retry."
            )
        chosen = device_id or ACTIVE_UNIT.get()
        if chosen not in self._sessions:
            chosen = next(iter(self._sessions))
        websocket = self._sessions[chosen]
        payload = {"command": command, **{k: v for k, v in fields.items() if v is not None}}
        await self._json(websocket, self._session_ids[chosen], "system", payload)

    async def _robot_command_guard(self, request: web.Request) -> web.Response | None:
        """Loopback only, JSON only, same origin: Home's backend is the only caller."""
        refused = self._selftest_refusal(request)
        if refused is not None:
            return refused
        origin = request.headers.get("Origin")
        if origin is not None and origin.split("://", 1)[-1] != request.host:
            return web.json_response({"error": "cross-origin request refused"}, status=403)
        if request.content_type != "application/json":
            return web.json_response({"error": "send application/json"}, status=415)
        return None

    async def _robot_updating(self, request: web.Request) -> web.Response:
        refused = await self._robot_command_guard(request)
        if refused is not None:
            return refused
        try:
            body = await request.json() if request.can_read_body else {}
        except ValueError:
            return web.json_response({"error": "the body must be a JSON object"}, status=400)
        if not isinstance(body, dict):
            return web.json_response({"error": "the body must be a JSON object"}, status=400)
        version = body.get("version")
        progress = body.get("progress")
        if version is not None and not (
            isinstance(version, str) and re.fullmatch(r"[0-9A-Za-z.+\-]{1,32}", version)
        ):
            return web.json_response(
                {"error": "version must be a short text such as 0.2.7, or null"}, status=400
            )
        if progress is not None and not (
            isinstance(progress, int) and not isinstance(progress, bool) and 0 <= progress <= 100
        ):
            return web.json_response(
                {"error": "progress must be a whole number from 0 to 100, or null"}, status=400
            )
        try:
            await self.send_system("updating", version=version, progress=progress)
        except ConnectionError as exc:
            return web.json_response({"error": str(exc)}, status=503)
        return web.json_response({"ok": True})

    async def _robot_updated(self, request: web.Request) -> web.Response:
        refused = await self._robot_command_guard(request)
        if refused is not None:
            return refused
        try:
            await self.send_system("updated")
        except ConnectionError as exc:
            return web.json_response({"error": str(exc)}, status=503)
        return web.json_response({"ok": True})

    async def _selftest_list(self, request: web.Request) -> web.Response:
        refused = self._selftest_refusal(request)
        if refused is not None:
            return refused
        if self.selftest_checks is None:
            return web.json_response(
                {"error": "No robot is attached yet. Wait for the StackChan to connect."},
                status=503,
            )
        return web.json_response({"checks": self.selftest_checks()})

    async def _selftest_run(self, request: web.Request) -> web.Response:
        refused = self._selftest_refusal(request)
        if refused is not None:
            return refused
        origin = request.headers.get("Origin")
        if origin is not None and origin.split("://", 1)[-1] != request.host:
            return web.json_response({"error": "cross-origin request refused"}, status=403)
        if request.content_type != "application/json":
            return web.json_response({"error": "send application/json"}, status=415)
        if self.selftest_runner is None:
            return web.json_response(
                {"error": "No robot is attached yet. Wait for the StackChan to connect."},
                status=503,
            )
        try:
            body = await request.json() if request.can_read_body else {}
        except ValueError:
            return web.json_response({"error": "the body must be a JSON object"}, status=400)
        only = body.get("only") if isinstance(body, dict) else None
        if only is not None and not (
            isinstance(only, list) and all(isinstance(item, str) for item in only)
        ):
            return web.json_response({"error": "only must be a list of check names"}, status=400)
        try:
            results = await asyncio.to_thread(self.selftest_runner, only)
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        return web.json_response({"results": results})

    async def _receive_photo(self, request: web.Request) -> web.Response:
        device_id = request.match_info["device_id"]
        credentials = self._session_credentials.get(device_id)
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else request.query.get("token")
        if credentials is None or not self.pairing.authorize(device_id, *credentials):
            raise web.HTTPUnauthorized()
        if token is None or not self.ticket_ok(device_id, token):  # the session ticket only, never the pairing token
            raise web.HTTPForbidden()
        if request.content_length is not None and request.content_length > self.max_photo_bytes:
            raise web.HTTPRequestEntityTooLarge(
                max_size=self.max_photo_bytes, actual_size=request.content_length
            )
        if not request.content_type.startswith("multipart/"):
            raise web.HTTPUnsupportedMediaType(text="Expected multipart JPEG upload")
        reader = await request.multipart()
        photo: bytes | None = None
        total = 0
        async for field in reader:
            if field.name not in {"image", "file", "photo"}:
                await field.release()
                continue
            chunks: list[bytes] = []
            while chunk := await field.read_chunk(64 * 1024):
                total += len(chunk)
                if total > self.max_photo_bytes:
                    raise web.HTTPRequestEntityTooLarge(
                        max_size=self.max_photo_bytes, actual_size=total
                    )
                chunks.append(chunk)
            photo = b"".join(chunks)
        if photo is None or not photo.startswith(b"\xff\xd8"):
            raise web.HTTPBadRequest(text="Multipart request must include a JPEG image field")
        self._photos[device_id] = photo
        waiter = self._photo_waiters.get(device_id)
        if waiter is not None and not waiter.done():
            waiter.set_result(photo)
        return web.json_response({"accepted": True, "size": len(photo)})

    async def take_photo(self, device_id: str | None = None) -> bytes | None:
        if device_id is None:
            device_id, _ = self._resolve_unit(None)  # this turn's unit, else the one connected the longest
        self._photos.pop(device_id, None)
        future = asyncio.get_running_loop().create_future()
        self._photo_waiters[device_id] = future
        try:
            await asyncio.to_thread(
                self.call_device_tool,
                "self.camera.take_photo",
                {"question": "Describe what you see."},
            )
            return await asyncio.wait_for(future, timeout=10)
        finally:
            self._photo_waiters.pop(device_id, None)
            if not future.done():
                future.cancel()

    async def stream_camera(self, enabled: bool = True) -> object:
        device_id, _ = self._resolve_unit(None)
        if enabled:
            if getattr(getattr(self.robot, "robot", None), "estop_engaged", False):
                raise EstopEngaged("camera stream refused while the emergency stop is engaged")
            self._camera_streaming.add(device_id)
            return True
        self._camera_streaming.discard(device_id)
        return True

    async def send_avatar_frame(self, frame: bytes) -> None:
        decoded = decode_frame(frame)
        if decoded.command != AvatarCommand.START_CAMERA_STREAM:
            raise ValueError("unsupported avatar frame command")
        enabled = decoded.payload != b"\x00"
        await self.stream_camera(enabled)

    def _notify_session_listeners(self, device_id: str) -> None:
        """Tell the registered listeners that a device (re)connected; a listener never raises.

        Listeners may call the device (a tool call waits for the loop), so they run on their own
        thread: run inline on the loop, one call froze it for the whole 5 s timeout on every
        connect (no hello reply, no audio)."""
        listeners = tuple(self.session_listeners)
        if not listeners:
            return

        def run() -> None:
            for listener in listeners:
                try:
                    listener(device_id)
                except (BodyLost, ConnectionError) as exc:  # the unit left again while a listener was calling it
                    LOG.info("StackChan session listener skipped, the unit disconnected: %s", str(exc)[:120])
                except Exception:
                    LOG.warning("StackChan session listener failed", exc_info=True)

        threading.Thread(target=run, name="stackchan-session-listeners", daemon=True).start()

    async def _call_turn_handler(
        self, session_id: str, device_id: str, state: str, mode: object, aec: object, turn_id: object = None, cue_ms: object = None
    ) -> None:
        """Pass the device's listen mode and echo-cancel flag on when the handler takes them."""
        handler = self.turn_handler
        assert handler is not None
        try:
            parameters = inspect.signature(handler).parameters
        except (TypeError, ValueError):
            parameters = {}
        self._turns_running += 1
        try:
            if "cue_ms" in parameters and "turn_id" in parameters:
                await handler(
                    session_id,
                    device_id,
                    state,
                    mode=mode if isinstance(mode, str) else "auto",
                    aec=aec if isinstance(aec, bool) else None,
                    turn_id=turn_id if isinstance(turn_id, (int, str)) and not isinstance(turn_id, bool) else None,
                    cue_ms=cue_ms,
                )
            elif "mode" in parameters and "aec" in parameters and "turn_id" in parameters:
                await handler(
                    session_id,
                    device_id,
                    state,
                    mode=mode if isinstance(mode, str) else "auto",
                    aec=aec if isinstance(aec, bool) else None,
                    turn_id=turn_id if isinstance(turn_id, (int, str)) and not isinstance(turn_id, bool) else None,
                )
            elif "mode" in parameters and "aec" in parameters:
                await handler(
                    session_id,
                    device_id,
                    state,
                    mode=mode if isinstance(mode, str) else "auto",
                    aec=aec if isinstance(aec, bool) else None,
                )
            else:
                await handler(session_id, device_id, state)
        finally:
            self._turns_running -= 1
            self.wake_tester.note_turn_end()

    async def send_expression_frame(self, frame: bytes) -> None:
        expression = getattr(frame, "expression", None)
        if expression is not None and expression in FIRMWARE_EMOTIONS:
            # The face is always set over the voice socket: it works in AI-agent mode, where the
            # unit has no handler for expression frames on the avatar socket. That socket carries
            # the camera only.
            await self.send_emotion(expression)
            return
        try:
            await self._send_expression_over_avatar(frame)
        except ConnectionError:
            # The avatar channel is not connected (AI-agent mode never starts it): set the face
            # over the voice socket instead, quietly, when the frame names an expression.
            if expression is None or expression not in FIRMWARE_EMOTIONS:
                raise
            await self.send_emotion(expression)

    async def _send_expression_over_avatar(self, frame: bytes) -> None:
        if self._avatar_frame_sender is None:
            raise ConnectionError(
                "StackChan avatar channel is unavailable. Connect the avatar service and retry."
            )
        for device_id in self._face_targets():
            await self._avatar_frame_sender(device_id, unit_camera_frame(frame))

    async def _stop_camera(self, device_id: str) -> None:
        self._camera_streaming.discard(device_id)
        camera_disconnected = getattr(self.robot, "camera_disconnected", None)
        if callable(camera_disconnected):
            try:
                result = camera_disconnected()
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                LOG.warning("Could not clear StackChan camera indicator")

    def _prune_early_device_replies(self) -> None:
        now = time.monotonic()
        for request_key in list(self._early_device_replies):
            deadline = self._device_call_deadlines.get(request_key)
            if deadline is None or deadline <= now:
                self._early_device_replies.pop(request_key, None)

    def _allow_pairing_request(self, source: str) -> bool:
        now = time.monotonic()
        recent = [stamp for stamp in self._source_requests.get(source, []) if now - stamp < 600]
        self._source_requests[source] = recent
        if len(recent) >= 8:
            self._source_requests[source] = recent
            return False
        recent.append(now)
        self._source_requests[source] = recent
        return True

    @staticmethod
    async def _close_stale_session(stale: ServerConnection) -> None:
        try:
            await asyncio.wait_for(
                stale.close(
                    code=1012,
                    reason="Superseded by a reconnect from this Device-Id.",
                ),
                timeout=0.1,
            )
        except TimeoutError:
            transport = getattr(stale, "transport", None)
            if transport is not None:
                transport.abort()
        except Exception as exc:
            LOG.debug("Could not close superseded StackChan session: %s", type(exc).__name__)

    async def _json(
        self,
        ws: ServerConnection,
        session_id: str,
        kind: str,
        payload: dict[str, Any],
        extra: dict[str, Any] | None = None,
    ) -> None:
        obj = {"session_id": session_id, "type": kind, **payload}
        if extra:
            obj.update(extra)
        await ws.send(json.dumps(obj))

    async def _send_error(
        self, ws: ServerConnection, session_id: str, code: int, message: str
    ) -> None:
        """A protocol mistake from the unit is written to the host log, not sent back: the unit's software has no handler for a message of type "error" (it logs an unknown
        message type for every one), and nothing it could do with the answer would help. The link stays up."""
        LOG.warning("StackChan link: %s (code %s)", message, code)

    async def send_audio(
        self,
        device_id: str,
        frames: list[bytes],
        *,
        sentence_start: bool = False,
        start: bool = True,
        stop: bool = True,
        prebuffer: int = 3,
        caption: str | None = None,
        no_barge_ms: int | None = None,
    ) -> None:
        """Send encoded 24 kHz Opus frames; the first `prebuffer` go fast, the rest paced.

        `caption` is the exact words of the sentence about to play; the unit's subtitle strip reads the `text` field
        of `tts sentence_start` (firmware patches N01 and N04)."""
        websocket = self._sessions.get(device_id)
        if self._sessions.get(device_id) is not websocket or not self._session_authorized(
            device_id
        ):
            raise PermissionError(
                "No authenticated active session exists for this Device-Id. Pair it and "
                "reconnect before sending audio."
            )
        if start:
            self._speaking.add(device_id)
            await self._json(websocket, self._session_ids[device_id], "tts", {"state": "start"})
            # The firmware drops audio until it has switched from listening to speaking;
            # frames sent right behind tts start were lost (stutter heard on 2026-10-19).
            await asyncio.sleep(SPEAK_SETTLE_S)
        if sentence_start:
            sentence = {"state": "sentence_start"}
            if caption:
                sentence["text"] = caption
            if no_barge_ms:  # patch SF29: this sentence says the wake phrase, so the unit must not stop for it
                sentence["no_barge"] = True
                sentence["duration_ms"] = int(no_barge_ms)
            await self._json(websocket, self._session_ids[device_id], "tts", sentence)
        interval = 0.06
        deadline = time.monotonic()
        try:
            for index, frame in enumerate(frames):
                if device_id not in self._speaking:
                    break
                if index >= prebuffer:
                    deadline = (
                        time.monotonic() + interval if index == prebuffer else deadline + interval
                    )
                    await asyncio.sleep(max(0.0, deadline - time.monotonic()))
                    if device_id not in self._speaking:
                        break
                elif index > 0:
                    await asyncio.sleep(PREBUFFER_GAP_S)
                await websocket.send(frame)
        finally:
            if stop:
                self._speaking.discard(device_id)
                await self._neutral_face(websocket, device_id)
                await self._json(websocket, self._session_ids[device_id], "tts", {"state": "stop"})

    async def send_mumble(self, device_id: str, text: str) -> bool:
        """Say a line with no voice audio (decision 24): `tts start`, one `tts sentence_start` with the words and `"mumble": true`, then `tts stop`.

        The unit shows the caption and makes its own wordless voice from the text (docs/plan/offline-mumble-firmware.md). Sent only to a unit whose hello
        announced the `mumble` feature, so an older unit is never sent a message it does not know; False then, and nothing is sent."""
        websocket = self._sessions.get(device_id)
        if websocket is None or not self._session_authorized(device_id) or not isinstance(text, str) or not text.strip():
            return False
        if self._session_features.get(device_id, {}).get("mumble") is not True:
            return False
        session = self._session_ids[device_id]
        await self._json(websocket, session, "tts", {"state": "start"})
        await self._json(websocket, session, "tts", {"state": "sentence_start", "text": text.strip(), "mumble": True})
        await self._json(websocket, session, "tts", {"state": "stop"})
        return True

    def send_stop_uplink(self, device_id: str, enabled: bool) -> bool:
        """Set the unit's ephemeral speaking-time microphone uplink gate."""
        websocket = self._sessions.get(device_id)
        if (
            websocket is None
            or not self._session_authorized(device_id)
            or type(enabled) is not bool
            or self._loop is None
        ):
            return False
        if device_id not in self._hello_ready:
            self._pending_stop_uplink[device_id] = enabled
            return True
        send = self._json(
            websocket,
            self._session_ids[device_id],
            "tts",
            {"state": "stop_uplink", "enabled": enabled},
        )
        try:
            if asyncio.get_running_loop() is self._loop:
                self._loop.create_task(send)
                return True
        except RuntimeError:
            pass
        future = asyncio.run_coroutine_threadsafe(send, self._loop)
        try:
            future.result(timeout=2.0)
        except Exception:
            return False
        return True

    async def send_idle(self, device_id: str) -> None:
        """Ask the device to leave Listening and go idle (firmware patch 034 understands it)."""
        websocket = self._sessions.get(device_id)
        if websocket is not None and self._session_authorized(device_id):
            await self._json(websocket, self._session_ids[device_id], "system", {"command": "idle"})

    async def stop_audio(self, device_id: str) -> None:
        """Stop a current reply promptly; the sender observes this before its next frame."""
        self._speaking.discard(device_id)
        websocket = self._sessions.get(device_id)
        if websocket is not None and self._session_authorized(device_id):
            await self._neutral_face(websocket, device_id)
            await self._json(websocket, self._session_ids[device_id], "tts", {"state": "stop"})

    async def _neutral_face(self, websocket: ServerConnection, device_id: str) -> None:
        """Reset the face in order with speech: a late happy frame must not outlive the reply."""
        try:
            await self._json(websocket, self._session_ids[device_id], "llm", {"emotion": "neutral"})
        except Exception:
            LOG.debug("StackChan neutral face before tts stop failed", exc_info=True)

    def refuse_on_loop(self, name: str, timeout: float) -> None:
        """A blocking device call made on the event loop can only time out (it waits for the loop
        to answer itself), so it fails at once with a plain message instead of freezing the loop."""
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            return
        if running is self._loop:
            raise RuntimeError(
                f"{name} was called on the StackChan event loop, which would freeze it for "
                f"{timeout:g} seconds. Run the call with asyncio.to_thread."
            )

    def _resolve_unit(self, device_id: str | None, *, strict: bool = False):
        """The unit a call goes to. A tool call that names no unit goes to the unit connected the
        longest, so a second robot never breaks the loops that do not name one. A one-shot that
        moves data or firmware (strict) must name the unit when more than one is connected."""
        if not self._sessions:
            raise ConnectionError(
                "No StackChan is connected. Connect and pair the robot, then retry."
            )
        if device_id is not None:
            websocket = self._sessions.get(device_id)
            if websocket is None:
                raise ConnectionError(
                    f"StackChan {device_id[-5:]} is not connected. Check that unit's power and "
                    "Wi-Fi, then retry."
                )
            return device_id, websocket
        if strict and len(self._sessions) != 1:
            raise ConnectionError(
                "More than one StackChan is connected. Name the unit by its Device-Id."
            )
        active = ACTIVE_UNIT.get()
        if active is not None and active in self._sessions:
            return active, self._sessions[active]  # a call made during this unit's turn goes to this unit
        device_id, websocket = next(iter(self._sessions.items()))
        if len(self._sessions) > 1 and not getattr(self, "_multi_unit_logged", False):
            self._multi_unit_logged = True
            LOG.info(
                "More than one StackChan is connected: calls that name no unit go to %s. "
                "Name the unit by its Device-Id to reach another.",
                device_id[-5:],
            )
        return device_id, websocket

    def call_device_tool(
        self,
        name: str,
        arguments: dict[str, object],
        *,
        timeout: float = 5.0,
        device_id: str | None = None,
    ) -> object:
        self.refuse_on_loop(name, timeout)
        device_id, websocket = self._resolve_unit(device_id)
        if not self._session_authorized(device_id):
            raise PermissionError("StackChan pairing is revoked. Approve and provision it again.")
        arguments = stamp_call(name, arguments, self.remote_host_id)  # patch FM03: the unit's second remote floor
        # StackChan firmware parses MCP request ids as numeric JSON-RPC ids.
        request_id = next(self._next_device_request_id)
        request_key = str(request_id)
        if self._loop is None:
            raise ConnectionError(
                "StackChan service is not running. Start the Bot body service and retry."
            )
        deadline = time.monotonic() + timeout
        try:
            asyncio.run_coroutine_threadsafe(
                self._register_device_reply(request_key, device_id, name, deadline), self._loop
            ).result(timeout=max(0, deadline - time.monotonic()))
            asyncio.run_coroutine_threadsafe(
                self._send_device_tool(device_id, websocket, request_id, name, arguments),
                self._loop,
            ).result(timeout=max(0, deadline - time.monotonic()))
            reply = asyncio.run_coroutine_threadsafe(
                self._await_device_reply(request_key, device_id, name, timeout), self._loop
            ).result(timeout=max(0, deadline - time.monotonic()))
            self.watchdog.note_tool(True)
            return reply
        except concurrent.futures.CancelledError as exc:
            raise EstopEngaged(
                "head move was canceled by the software stop; release it before moving again"
            ) from exc
        except ConnectionClosed as exc:  # the unit left between the lookup and the send: a robot that left, not a program error
            raise ConnectionError(
                f"StackChan disconnected before it answered {name}. Wait for it to reconnect and retry."
            ) from exc
        except concurrent.futures.TimeoutError as exc:
            self.watchdog.note_tool(False, socket_open=device_id in self._sessions)
            raise TimeoutError(
                f"StackChan did not answer {name} within {timeout:g} seconds. "
                "Check its connection and retry."
            ) from exc
        finally:
            try:
                asyncio.run_coroutine_threadsafe(
                    self._discard_pending(request_key), self._loop
                ).result(timeout=1)
            except (concurrent.futures.TimeoutError, RuntimeError):
                pass

    def device_supports(self, feature: str, device_id: str | None = None) -> bool:
        if not self._sessions:
            return False
        if device_id is None or device_id not in self._sessions:
            device_id, _ = self._resolve_unit(None)
        return self._session_features.get(device_id, {}).get(feature) is True

    def create_notification_audio(self, message: object, device_id: str | None = None) -> str:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("notification message must be non-empty text")
        if self.notification_audio_handler is None:
            raise NotSupported(
                "Host notification audio is not configured",
                part="audio",
                capability="speaker",
                fix="Configure the host TTS audio provider, then retry.",
            )
        device_id, _websocket = self._resolve_unit(device_id, strict=True)
        token = uuid.uuid4().hex
        audio = asyncio.run_coroutine_threadsafe(
            self.notification_audio_handler(message), self._loop
        ).result(timeout=10)
        if not isinstance(audio, bytes) or not audio:
            raise BodyLost("Host notification audio provider returned no audio")
        self._notification_audio[(device_id, token)] = audio
        return self._notify_audio_url(device_id, token)

    def _notify_audio_url(self, device_id: str, audio_id: str) -> str:
        base = self.advertised_vision_url
        root = base.split("/vision/", 1)[0].rstrip("/") if base else self._http_root(device_id)
        return f"{root}/notify/{device_id}/{audio_id}.ogg"

    def connected_devices(self) -> list[str]:
        """Device-Ids with an open voice session right now."""
        return list(self._sessions)

    def serve_firmware_once(
        self, path: Any, device_id: str | None = None, signature: bytes | None = None
    ) -> str:
        """Publish a local image under an unguessable, one-read URL for ten minutes.

        The image is a public release file, so the random one-time path is the only guard; the
        pairing token is never put in the URL (a URL ends up in logs).
        """
        device_id, _websocket = self._resolve_unit(device_id, strict=True)
        token = uuid.uuid4().hex
        # Read now: the caller deletes its temp file as soon as the unit tool has been called.
        expires = time.monotonic() + 600
        self._firmware_files[(device_id, token)] = (path.read_bytes(), expires)
        if signature is not None:
            # A signed header package (120 bytes: header 56 + signature 64) is published as two files, the header at the image address
            # plus ".hdr" and its signature at ".hdr.sig"; an older detached signature over the whole image goes at ".sig".
            if len(signature) == 120:
                self._firmware_files[(device_id, token + ".hdr")] = (bytes(signature[:56]), expires)
                self._firmware_files[(device_id, token + ".hdr.sig")] = (bytes(signature[56:]), expires)
            else:
                self._firmware_files[(device_id, token + ".sig")] = (bytes(signature), expires)
        return (
            self._notify_audio_url(device_id, token)
            .replace("/notify/", "/firmware/")
            .replace(f"/{token}.ogg", f"/{token}")
        )

    async def _serve_firmware_file(self, request: web.Request) -> web.StreamResponse:
        device_id, token = request.match_info["device_id"], request.match_info["token"]
        entry = self._firmware_files.pop((device_id, token), None)
        if entry is None or time.monotonic() > entry[1]:
            raise web.HTTPNotFound()
        body = entry[0]  # the image bytes, read when it was published
        return web.Response(
            body=body,
            headers={"Cache-Control": "no-store"},
            content_type="application/octet-stream",
        )

    async def send_notify(self, audio_url: str) -> None:
        if not self.device_supports("notify"):
            raise NotSupported("StackChan did not advertise notify in hello features")
        device_id, websocket = self._resolve_unit(None)
        session_id = self._session_ids[device_id]
        # xiaozhi-esp32 v2.3.0 main/protocols/websocket_protocol.cc at
        # 1b48ebd7863695bf80d384c6c09af6299a6d7d0e documents hello features;
        # its source has no notify handler, so the notify frame is gated by hello.
        await self._json(websocket, session_id, "notify", {"audio_url": audio_url})

    def _face_targets(self) -> list[str]:
        """The units a face goes to: this turn's unit, else every connected unit (the resting face is each unit's own)."""
        if not self._sessions:
            raise ConnectionError("No StackChan is connected. Connect and pair the robot, then retry.")
        active = ACTIVE_UNIT.get()
        if active is not None and active in self._sessions:
            return [active]
        return list(self._sessions)

    async def send_emotion(self, expression: str) -> str:
        """Set the face over the voice channel, which works in AI Agent mode.

        xiaozhi-esp32 application.cc hands an `llm` frame's emotion to the
        display; the StackChan display maps it onto the avatar.
        """
        emotion = FIRMWARE_EMOTIONS.get(expression)
        if emotion is None:
            raise ValueError(f"Pick one of: {', '.join(FIRMWARE_EMOTIONS)}.")
        for device_id in self._face_targets():
            websocket = self._sessions.get(device_id)
            if websocket is not None:
                await self._json(websocket, self._session_ids[device_id], "llm", {"emotion": emotion})
        return emotion

    def _asset_authorized(self, request: web.Request) -> str:
        """The unit's own session ticket (never the pairing token) is the key to its assets, like the notify audio route."""
        device_id = request.match_info["device_id"]
        credentials = self._session_credentials.get(device_id)
        auth = request.headers.get("Authorization", "")
        if credentials is None or not self.pairing.authorize(device_id, *credentials):
            raise web.HTTPUnauthorized()
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not self.ticket_ok(device_id, token):
            raise web.HTTPForbidden()
        if getattr(self, "assets", None) is None:
            raise web.HTTPNotFound()
        return device_id

    async def _serve_asset_manifest(self, request: web.Request) -> web.Response:
        device_id = self._asset_authorized(request)
        result = await asyncio.to_thread(self.assets.manifest, device_id, request.match_info["asset_id"])
        if result is None:
            raise web.HTTPNotFound()
        body, signature = result
        return web.Response(body=body, content_type="application/json", headers={"X-Asset-Signature": signature, "Cache-Control": "private, max-age=31536000, immutable"})

    async def _serve_asset_data(self, request: web.Request) -> web.Response:
        device_id = self._asset_authorized(request)
        result = await asyncio.to_thread(self.assets.data, device_id, request.match_info["asset_id"], request.headers.get("Range"))
        if result is None:
            raise web.HTTPNotFound()
        status, body, headers = result
        content_type = headers.pop("Content-Type", "application/octet-stream")
        return web.Response(status=status, body=body, content_type=content_type, headers=headers)

    async def _serve_notify_audio(self, request: web.Request) -> web.Response:
        device_id = request.match_info["device_id"]
        audio_id = request.match_info["audio_id"]
        credentials = self._session_credentials.get(device_id)
        auth = request.headers.get("Authorization", "")
        if credentials is None or not self.pairing.authorize(device_id, *credentials):
            raise web.HTTPUnauthorized()
        token = auth[7:] if auth.startswith("Bearer ") else ""
        if not self.ticket_ok(device_id, token):  # the session ticket only, never the pairing token
            raise web.HTTPForbidden()
        audio = self._notification_audio.pop((device_id, audio_id), None)
        if audio is None:
            raise web.HTTPNotFound()
        return web.Response(
            body=audio, content_type="audio/ogg", headers={"Cache-Control": "no-store"}
        )

    def cancel_device_calls(self, name: str) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._cancel_device_calls, name)

    async def _await_device_reply(
        self, request_key: str, device_id: str, name: str, timeout: float
    ) -> object:
        future = self._pending_device_calls[request_key][0]
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        finally:
            self._pending_device_calls.pop(request_key, None)
            self._device_call_deadlines.pop(request_key, None)
            self._early_device_replies.pop(request_key, None)

    async def _discard_pending(self, request_key: str) -> None:
        self._pending_device_calls.pop(request_key, None)
        self._device_call_deadlines.pop(request_key, None)
        self._early_device_replies.pop(request_key, None)

    async def _register_device_reply(
        self, request_key: str, device_id: str, name: str, deadline: float
    ) -> None:
        self._device_call_deadlines[request_key] = deadline
        future = asyncio.get_running_loop().create_future()
        self._pending_device_calls[request_key] = (future, name, device_id)
        early = self._early_device_replies.pop(request_key, None)
        deadline = self._device_call_deadlines.get(request_key)
        if early is not None and deadline is not None and deadline > time.monotonic():
            self._resolve_device_reply(future, early)

    @staticmethod
    def _resolve_device_reply(future: asyncio.Future[object], payload: dict[str, Any]) -> None:
        if future.done():
            return
        if "error" in payload:
            error = payload.get("error") or {}
            future.set_exception(
                RuntimeError(str(error.get("message", "device returned an error")))
            )
            return
        try:
            future.set_result(XiaozhiServer._device_result(payload.get("result")))
        except RuntimeError as exc:
            future.set_exception(exc)

    @staticmethod
    def _device_result(result: object) -> object:
        if isinstance(result, dict) and isinstance(result.get("tools"), list):
            return result  # a tools/list answer: the tool descriptions themselves, not a tool's text
        if isinstance(result, dict) and result.get("isError"):
            content = result.get("content", [])
            details = [
                item.get("text")
                for item in content
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            ]
            message = "; ".join(details) or "StackChan reported a tool error."
            raise RuntimeError(message)
        content = result.get("content", []) if isinstance(result, dict) else []
        if content and isinstance(content[0], dict):
            try:
                return json.loads(content[0].get("text", "true"))
            except (TypeError, json.JSONDecodeError):
                return content[0].get("text")
        return True

    def _cancel_device_calls(self, name: str) -> None:
        for future, pending_name, _device_id in self._pending_device_calls.values():
            if pending_name == name and not future.done():
                future.cancel()

    async def _send_device_tool(
        self,
        device_id: str,
        websocket: ServerConnection,
        request_id: int,
        name: str,
        arguments: dict[str, object],
    ) -> None:
        if websocket not in self._sessions.values():
            raise ConnectionError(
                "StackChan disconnected before the command was sent. Reconnect and retry."
            )
        if not self._session_authorized(device_id):
            raise PermissionError(
                "StackChan pairing is no longer approved. Reapprove and reconnect."
            )
        await websocket.send(
            json.dumps(
                {
                    "type": "mcp",
                    "payload": {
                        "jsonrpc": "2.0",
                        **(
                            {"method": "tools/list", "params": {"cursor": str(arguments.get("cursor", ""))}}
                            if name == TOOLS_LIST_CALL
                            else {"method": "tools/call", "params": {"name": name, "arguments": arguments}}
                        ),
                        "id": request_id,
                    },
                }
            )
        )

    def _session_authorized(self, device_id: str) -> bool:
        credentials = self._session_credentials.get(device_id)
        if credentials is None:
            return False
        client_id, token = credentials
        if self.pairing.authorize(device_id, client_id, token):
            return True
        # A key-only record (paired with the key exchange) has no token: it stays authorized while the record exists and the Client-Id matches.
        return self.pairing.authorize_link(device_id, client_id)
