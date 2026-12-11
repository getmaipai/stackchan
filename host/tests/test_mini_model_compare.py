"""The standalone CPU/GPU mini-model comparison harness stays platform-neutral."""

from pathlib import Path
from runpy import run_path


HARNESS = run_path(str(Path(__file__).resolve().parents[2] / "scripts" / "mini-model-compare.py"))


def test_harness_uses_the_host_persona_and_date_line():
    system = HARNESS["_system_prompt"]()
    assert "You are Cosmo" in system and "It is " in system
    assert "no markdown" in system


def test_harness_candidates_have_licensed_model_pages_and_files():
    models = HARNESS["MODELS"]
    assert models["qwen3-17"]["repo"] == "bartowski/Qwen_Qwen3-1.7B-GGUF"
    assert models["qwen3-17"]["file"] == "Qwen_Qwen3-1.7B-Q4_K_M.gguf"
    assert models["phi4-mini"]["license"] == "MIT"
    assert models["smollm3"]["license"] == "Apache-2.0"


def test_harness_starts_cpu_without_gpu_flags_and_keeps_reasoning_off(tmp_path):
    server = tmp_path / "llama-server"
    model = tmp_path / "model.gguf"
    server.touch()
    model.touch()
    cpu = HARNESS["_server_args"](server, model, 19876, cpu_only=True, has_gpu=True)
    assert cpu[cpu.index("-ngl") + 1] == "0"
    assert "--threads" in cpu and cpu[cpu.index("--reasoning") + 1] == "off"
    gpu = HARNESS["_server_args"](server, model, 19876, cpu_only=False, has_gpu=True)
    assert gpu[gpu.index("-ngl") + 1] == "all"
