"""Tests for provisioning access failure handling."""

import subprocess

import pytest

from homelab.provisioning.access_test import check_denial


@pytest.mark.parametrize(
    ('returncode', 'stderr'),
    [
        (0, ''),
        (255, 'ssh: connect to host 127.0.0.1 port 2222: Connection refused'),
        (255, 'Host key verification failed.'),
        (1, 'Permission denied (publickey).'),
    ],
)
def test_key_rejection_requires_an_authentication_denial(returncode: int, stderr: str) -> None:
    """Reject connection errors and successful logins as proof of key denial."""
    with pytest.raises(RuntimeError, match='Expected public-key authentication denial'):
        check_denial(subprocess.CompletedProcess([], returncode, '', stderr))


def test_key_rejection_accepts_public_key_denial() -> None:
    """Accept an explicit SSH public-key authentication denial."""
    check_denial(subprocess.CompletedProcess([], 255, '', 'Permission denied (publickey).'))
