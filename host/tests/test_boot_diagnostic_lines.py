from pathlib import Path

PATCH = Path(__file__).resolve().parents[2] / "firmware" / "patches" / "SF182-boot-reset-and-websocket-lines.patch"


def test_boot_diagnostic_patch_adds_three_warning_lines_without_removals():
    patch = PATCH.read_text().splitlines()
    additions = [line[1:] for line in patch if line.startswith("+") and not line.startswith("+++")]
    expected = (
        'ESP_LOGW("MAIPAI-BOOT", "reset reason %s (%d) at %u ms",',
        'ESP_LOGW("MAIPAI-BOOT", "first websocket hello after %u ms",',
        'ESP_LOGW("MAIPAI-BOOT", "first websocket failure after %u ms",',
    )
    assert all(sum(expected_line in line for line in additions) == 1 for expected_line in expected)
    assert len([line for line in additions if 'ESP_LOGW("MAIPAI-BOOT"' in line]) == 3
    assert not any(line.startswith("-") and not line.startswith("---") for line in patch)

