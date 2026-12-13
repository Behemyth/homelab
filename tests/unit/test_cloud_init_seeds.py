"""Tests for generated cloud-init node seeds."""

import base64
import struct

import pytest
import yaml

from homelab.provisioning.seeds import ADMIN_USER, NODE_HOSTNAMES, render_all_seeds, render_seed


def _test_public_key() -> str:
    """Return a structurally valid synthetic Ed25519 public key."""
    key_type = b'ssh-ed25519'
    key_blob = struct.pack('!I', len(key_type)) + key_type + struct.pack('!I', 32) + bytes(range(32))
    return f'ssh-ed25519 {base64.b64encode(key_blob).decode("ascii")} test-key'


def test_render_all_seeds_have_unique_hostnames_and_dhcp() -> None:
    """Check all four rendered seeds have unique identities and expected access."""
    seeds = render_all_seeds(_test_public_key())

    assert tuple(seeds) == NODE_HOSTNAMES
    assert len({yaml.safe_load(seed.user_data)['hostname'] for seed in seeds.values()}) == len(NODE_HOSTNAMES)
    for hostname, seed in seeds.items():
        config = yaml.safe_load(seed.user_data)
        network = yaml.safe_load(seed.network_config)
        metadata = yaml.safe_load(seed.meta_data)
        assert config['hostname'] == hostname
        assert network['ethernets']['homelab']['dhcp4'] is True
        assert metadata['instance-id'] == f'homelab-{hostname}'
        assert metadata['local-hostname'] == hostname
        assert config['ssh_pwauth'] is False
        assert config['disable_root'] is True
        assert config['users'][0]['name'] == ADMIN_USER
        assert config['users'][0]['ssh_authorized_keys'] == [_test_public_key()]
        assert 'PRIVATE KEY' not in seed.user_data
        assert 'PRIVATE KEY' not in seed.network_config
        assert 'PRIVATE KEY' not in seed.meta_data


@pytest.mark.parametrize(
    'key',
    [
        pytest.param('-----BEGIN OPENSSH PRIVATE KEY-----', id='private-key'),
        pytest.param('ssh-ed25519 not-base64', id='invalid-base64'),
        pytest.param('ssh-ed25519 A=', id='invalid-base64-padding'),
        pytest.param('ssh-dss AAAA', id='unsupported-key-type'),
        pytest.param('ssh-ed25519', id='missing-key-data'),
        pytest.param('ssh-ed25519 AAAA\nssh-ed25519 AAAA', id='multiple-keys'),
    ],
)
def test_render_seed_rejects_invalid_or_private_keys(key: str) -> None:
    """Reject malformed, unsupported, or private-key input."""
    with pytest.raises(ValueError, match='key'):
        render_seed(NODE_HOSTNAMES[0], key)


def test_render_user_data_rejects_unknown_nodes() -> None:
    """Reject hostnames outside the configured node set."""
    with pytest.raises(ValueError, match='Unknown homelab node'):
        render_seed('unknown-node', _test_public_key())
