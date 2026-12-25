"""The unit dials the avatar socket on a fixed port (8766) of its voice host; Home leases other ports.

Field finding 2026-12-24: the release firmware (0.3.1) builds the avatar address as the voice host plus port 8766, so a hosted
program that serves the avatar only on its leased port never gets the unit's avatar and camera link ("connect to the paired host
failed"). The program therefore also listens on the fixed port while it is free."""

from __future__ import annotations

import socket
import unittest
from unittest import mock

from maipai_body.bodies.stackchan.avatar import server as avatar_server
from maipai_body.bodies.stackchan.avatar.server import AvatarServer
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _listening(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


class LegacyAvatarPortTests(unittest.IsolatedAsyncioTestCase):
    async def test_leased_port_also_serves_the_fixed_port(self):
        leased, fixed = _free_port(), _free_port()
        with mock.patch.dict("os.environ", {avatar_server.LEGACY_AVATAR_PORT_ENV: str(fixed)}):
            app = AvatarServer(PairingStore())
            await app.start("127.0.0.1", leased)
            try:
                self.assertTrue(_listening(leased))
                self.assertTrue(_listening(fixed))
            finally:
                await app.close()
        self.assertFalse(_listening(fixed))

    async def test_a_taken_fixed_port_is_skipped_and_the_leased_port_still_works(self):
        leased = _free_port()
        with socket.socket() as holder:
            holder.bind(("127.0.0.1", 0))
            holder.listen()
            fixed = holder.getsockname()[1]
            with mock.patch.dict("os.environ", {avatar_server.LEGACY_AVATAR_PORT_ENV: str(fixed)}):
                app = AvatarServer(PairingStore())
                await app.start("127.0.0.1", leased)
                try:
                    self.assertTrue(_listening(leased))
                finally:
                    await app.close()

    async def test_without_the_setting_nothing_extra_is_opened(self):
        leased = _free_port()
        env = {k: v for k, v in __import__("os").environ.items() if k != avatar_server.LEGACY_AVATAR_PORT_ENV}
        with mock.patch.dict("os.environ", env, clear=True):
            app = AvatarServer(PairingStore())
            await app.start("127.0.0.1", leased)
            try:
                self.assertEqual(len(app._legacy_server.sockets) if app._legacy_server else 0, 0)
            finally:
                await app.close()

    async def test_the_fixed_port_itself_is_opened_once(self):
        fixed = _free_port()
        with mock.patch.dict("os.environ", {avatar_server.LEGACY_AVATAR_PORT_ENV: str(fixed)}):
            app = AvatarServer(PairingStore())
            await app.start("127.0.0.1", fixed)
            try:
                self.assertTrue(_listening(fixed))
            finally:
                await app.close()


if __name__ == "__main__":
    unittest.main()
