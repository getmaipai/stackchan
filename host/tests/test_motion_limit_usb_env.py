from maipai_body.bodies.stackchan.motion_limit import MotionLimit


def _call_factory(log, limit="limited"):
    def call(tool, args):
        log.append((tool, dict(args)))
        if tool == "self.motion.set":
            call.limit = args["usb_limit"]
        return {"state": "free" if call.limit == "off" else "usb_limited", "usb_limit": call.limit}

    call.limit = limit
    return call


def test_env_off_lifts_the_usb_limit_once(monkeypatch):
    monkeypatch.setenv("MAIPAI_STACKCHAN_USB_LIMIT", "off")
    log = []
    m = MotionLimit(_call_factory(log))
    m.state(fresh=True)
    m.state(fresh=True)
    assert [c for c in log if c[0] == "self.motion.set"] == [("self.motion.set", {"usb_limit": "off"})]


def test_without_the_env_nothing_is_set(monkeypatch):
    monkeypatch.delenv("MAIPAI_STACKCHAN_USB_LIMIT", raising=False)
    log = []
    MotionLimit(_call_factory(log)).state(fresh=True)
    assert not [c for c in log if c[0] == "self.motion.set"]
