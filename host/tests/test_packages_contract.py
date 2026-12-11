"""Every optional package follows the shared package contract (maipai_bot_host.packages_contract)."""

from pathlib import Path

from maipai_bot_host.packages import PackageRegistry
from maipai_bot_host.packages_contract import assert_contract, check_package

from maipai_packages.specs import SPECS, config_lookup, register_all

HOST_DIR = Path(__file__).resolve().parents[1]
NOT_YET_FOLLOWING: dict[str, str] = {}  # package name -> why it cannot pass yet (none now)


def test_all_packages_follow_the_contract():
    following = [s for s in SPECS if s.name not in NOT_YET_FOLLOWING]
    assert_contract(following, source_root=HOST_DIR)


def test_not_yet_following_packages_still_fail():
    for spec in SPECS:
        if spec.name in NOT_YET_FOLLOWING:
            assert check_package(spec, source_root=HOST_DIR), (
                f"{spec.name} now passes. Remove it from NOT_YET_FOLLOWING."
            )


def test_specs_cover_every_package_folder():
    folders = {
        p.name for p in (HOST_DIR / "maipai_packages").iterdir() if (p / "__init__.py").is_file()
    }
    assert folders == {s.name for s in SPECS}


def test_registry_and_config_defaults_agree():
    from maipai_body.config import PackagesConfig

    reg = PackageRegistry()
    register_all(reg)
    lookup = config_lookup(type("C", (), {"packages": PackagesConfig()})())
    for spec in SPECS:
        assert reg.is_enabled(spec.name, lookup) == spec.default_enabled, spec.name
