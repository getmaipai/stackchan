"""SF233: a failing I2C register write retries three times and never aborts the unit."""
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware/patches/SF233-i2c-write-retries.patch").read_text()
ADDED = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("+") and not l.startswith("+++"))
REMOVED = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("-") and not l.startswith("---"))


def test_writes_retry_three_times_with_a_bus_reset_and_no_abort():
    assert "attempt <= 3" in ADDED and "i2c_master_bus_reset(bus)" in ADDED
    assert "ESP_ERROR_CHECK(i2c_master_transmit" not in ADDED
    assert REMOVED.count("ESP_ERROR_CHECK(i2c_master_transmit") == 2   # WriteReg and WriteRegs
