import base64
import io
import json
import wave
from types import SimpleNamespace

import numpy as np
import pytest

from maipai_body.virtual_robot import VirtualRobot


def make_wav(rate=16000, channels=1, seconds=0.1):
    samples = np.zeros((int(rate * seconds), channels), dtype="<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(channels); wav.setsampwidth(2); wav.setframerate(rate); wav.writeframes(samples.tobytes())
    return out.getvalue()


class Brain:
    def __init__(self, events=None, error=None): self.events, self.error = events or [SimpleNamespace(reply_text="Hello.")], error
    def stream_turn(self, request):
        if self.error: raise self.error
        self.request = request
        return iter(self.events)


class Stt:
    def __init__(self, error=None, result="final"): self.error, self.samples, self.result, self.patience = error, None, result, None
    def run(self, capture, *, patience_s=None, stats=None):
        if self.error: raise self.error
        self.patience = patience_s
        blocks = capture.poll_blocks()
        self.samples = np.concatenate(blocks) if blocks else np.zeros(0, dtype=np.float32)
        if stats is not None: stats.update(speech_found=self.result == "final", voiced_s=.5, floor=.01, threshold=.03, start_offset_s=.1, windows=0, audio_s=.8)
        return SimpleNamespace(kind=self.result, text="heard this" if self.result == "final" else "")


class Response:
    content = make_wav()
    def raise_for_status(self): pass


class Session:
    def __init__(self, error=None): self.error, self.payload = error, None
    def post(self, url, **kwargs):
        self.payload = kwargs["json"]
        if self.error: raise self.error
        return Response()


def service(brain=None, stt=None, session=None):
    llm = SimpleNamespace(stt_url="http://localhost:1", tts_url="http://localhost:2", tts_model="")
    return VirtualRobot(SimpleNamespace(llm=llm), brain=brain or Brain(), stt=stt or Stt(), session=session or Session())


def test_typed_turn_skips_stt_and_returns_audio():
    stt, s = Stt(), Session()
    result = service(stt=stt, session=s).turn(text="hi")
    assert result["reply"] == "Hello."
    assert base64.b64decode(result["audio_wav_b64"]) == Response.content
    assert stt.samples is None
    assert s.payload == {"model": "", "input": "Hello.", "response_format": "wav"}


def test_wav_turn_resamples_44100_stereo_to_mono_16k():
    stt = Stt()
    service(stt=stt).turn(wav=make_wav(44100, 2, .1))
    assert stt.samples.dtype == np.float32 and len(stt.samples) == 1600


def test_wav_turn_uses_gate_and_followup_patience():
    stt = Stt()
    result = service(stt=stt).turn(wav=make_wav(seconds=.5), followup=True)
    assert stt.patience == 8.0 and result["speech_found"] is True and result["vad"]["floor"] == .01


def test_silence_drops_without_model_call():
    brain = Brain()
    stt = Stt(result="no_speech")
    result = service(brain=brain, stt=stt).turn(wav=make_wav())
    assert result["dropped"] is True and result["reply"] == "I didn't catch that. Try again after Hi, Stack Chan."
    assert not hasattr(brain, "request")


def test_final_reply_is_used_once():
    brain = Brain([SimpleNamespace(reply_text="First."), SimpleNamespace(reply_text="First. Second.")])
    assert service(brain=brain).turn(text="x")["reply"] == "First. Second."


@pytest.mark.parametrize("which", ["stt", "model", "tts"])
def test_each_leg_has_plain_error(which):
    kwargs = {"stt": Stt(RuntimeError("no"))} if which == "stt" else {}
    kwargs["brain"] = Brain(error=RuntimeError("no")) if which == "model" else Brain()
    kwargs["session"] = Session(RuntimeError("no")) if which == "tts" else Session()
    with pytest.raises(RuntimeError, match={"stt": "Speech recognition failed", "model": "The model did not answer", "tts": "Speech synthesis failed"}[which]):
        service(**kwargs).turn(wav=make_wav()) if which == "stt" else service(**kwargs).turn(text="x")


def test_limits_are_refused():
    with pytest.raises(ValueError, match="500 characters"):
        service().turn(text="x" * 501)
    with pytest.raises(ValueError, match="20 seconds"):
        service().turn(wav=make_wav(seconds=21))
