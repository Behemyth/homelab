"""Tests for provisioning container runtime selection."""

import subprocess

import pytest

from scripts import test_provisioning


@pytest.mark.parametrize(
    ('platform', 'available', 'expected'),
    [
        ('win32', {'wslc', 'docker', 'podman'}, 'wslc'),
        ('linux', {'docker', 'podman'}, 'docker'),
        ('darwin', {'container', 'podman'}, 'container'),
    ],
)
def test_launcher_uses_selected_runtime(
    monkeypatch: pytest.MonkeyPatch, platform: str, available: set[str], expected: str
) -> None:
    """Choose the platform runtime and fail if its build fails."""
    monkeypatch.setattr(test_provisioning.sys, 'platform', platform)
    monkeypatch.setattr(test_provisioning.shutil, 'which', lambda name: name if name in available else None)
    calls: list[list[str]] = []

    def fail_build(command: list[str], *, check: bool) -> None:
        calls.append(command)
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(test_provisioning.subprocess, 'run', fail_build)
    with pytest.raises(subprocess.CalledProcessError):
        test_provisioning.main()
    assert len(calls) == 1
    assert calls[0][0] == expected


def test_launcher_reports_missing_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """Report a missing runtime instead of silently skipping the suite."""
    monkeypatch.setattr(test_provisioning.sys, 'platform', 'linux')
    monkeypatch.setattr(test_provisioning.shutil, 'which', lambda name: None)
    with pytest.raises(SystemExit, match='No container runtime found'):
        test_provisioning.main()


def test_launcher_does_not_use_podman(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not fall back to Podman on supported platforms."""
    monkeypatch.setattr(test_provisioning.sys, 'platform', 'linux')
    monkeypatch.setattr(test_provisioning.shutil, 'which', lambda name: name if name == 'podman' else None)
    with pytest.raises(SystemExit, match='No container runtime found.*docker'):
        test_provisioning.main()
