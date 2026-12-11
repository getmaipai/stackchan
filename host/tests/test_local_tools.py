from datetime import datetime

from maipai_bot_host.brain.local_tools import LocalTools, _calculate


def test_time_and_day_tools_use_local_clock():
    tools = LocalTools(now=lambda: datetime(2026, 12, 6, 9, 5))
    assert "9:05 AM" in tools.handle("what time is it")
    assert "9:05 AM" in tools.handle("what's the time")
    assert "Sunday" in tools.handle("what day of the week is it")


def test_countdown_arithmetic_percent_and_conversion():
    tools = LocalTools(now=lambda: datetime(2026, 12, 6, 9, 5))
    assert "25 days" in tools.handle("days until 2026-12-31")
    assert "33" in tools.handle("calculate 12 + 7 * 3")
    assert "12" in tools.handle("calculate 12 plus 7 minus 7")
    assert "12" in tools.handle("calculate 12 times 2 divided by 2")
    assert "12" in tools.handle("15 percent of 80")
    assert "8.04672 kilometers" in tools.handle("5 miles in kilometers")


def test_safe_math_parser_does_not_evaluate_calls_or_names():
    assert _calculate("2 ^ 3 + 1") == 9
    for expression in ("__import__('os')", "2 ** 99", "open(1)"):
        try:
            _calculate(expression)
        except (SyntaxError, ValueError):
            pass
        else:
            raise AssertionError(f"unsafe expression accepted: {expression}")


def test_unknown_question_is_left_for_model():
    assert LocalTools().handle("tell me a story") is None


def test_built_in_model_gate_requires_host_managed_local_stack():
    from maipai_body.config import LocalStackConfig, LlmConfig, RobotConfig
    from maipai_bot_host.brain.local_tools import built_in_model_active

    active = RobotConfig(local_stack=LocalStackConfig(enabled=True),
                         llm=LlmConfig(url="http://127.0.0.1:8081", model="qwen2.5-1.5b-instruct"))
    assert built_in_model_active(active)
    for config in (
        RobotConfig(llm=LlmConfig(url="http://127.0.0.1:8081", model="local")),
        RobotConfig(local_stack=LocalStackConfig(enabled=True), llm=LlmConfig(url="http://127.0.0.1:8081", model="someone-elses-model")),
        RobotConfig(local_stack=LocalStackConfig(enabled=True), llm=LlmConfig(url="https://custom", model="x")),
        RobotConfig(brain="home", local_stack=LocalStackConfig(enabled=True),
                    llm=LlmConfig(url="http://127.0.0.1:8081", model="local")),
        RobotConfig(brain_route="stock", local_stack=LocalStackConfig(enabled=True),
                    llm=LlmConfig(url="http://127.0.0.1:8081", model="local")),
    ):
        assert not built_in_model_active(config)


def test_every_tier_and_the_legacy_model_count_as_the_built_in_model():
    from maipai_bot_host.brain_setup import catalog
    from maipai_bot_host.brain.local_tools import built_in_model_active
    from maipai_body.config import LlmConfig, LocalStackConfig, RobotConfig

    for choice, name in catalog.MODEL_NAMES.items():
        config = RobotConfig(local_stack=LocalStackConfig(enabled=True, choice=choice), llm=LlmConfig(url="http://127.0.0.1:8081", model=name))
        assert built_in_model_active(config), choice
