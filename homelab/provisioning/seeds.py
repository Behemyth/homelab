"""Render cloud-init user-data for homelab nodes."""

import base64
import re
import struct
from dataclasses import dataclass

import yaml

NODE_HOSTNAMES = ('mini-wumpus', 'mini-mush', 'mini-mouse', 'mini-sota')
ADMIN_USER = 'synodic'
_SUPPORTED_KEY_TYPES = {
    'ecdsa-sha2-nistp256',
    'ecdsa-sha2-nistp384',
    'ecdsa-sha2-nistp521',
    'sk-ecdsa-sha2-nistp256@openssh.com',
    'sk-ssh-ed25519@openssh.com',
    'ssh-ed25519',
    'ssh-rsa',
}
_BASE64 = re.compile(r'^[A-Za-z0-9+/]+={0,2}$')
_OPENSSH_KEY_FIELDS = 2
_SSH_STRING_LENGTH_BYTES = 4


@dataclass(frozen=True)
class NodeSeed:
    """Cloud-init files for one homelab node."""

    user_data: str
    network_config: str
    meta_data: str


def validate_public_key(public_key: str) -> str:
    """Validate and normalize one OpenSSH public key line."""
    if 'PRIVATE KEY' in public_key.upper():
        raise ValueError('Private SSH key material is not accepted.')
    normalized_key = public_key.strip()
    if len(normalized_key.splitlines()) != 1:
        raise ValueError('Provide exactly one OpenSSH public key line.')
    parts = normalized_key.split()
    if len(parts) < _OPENSSH_KEY_FIELDS or parts[0] not in _SUPPORTED_KEY_TYPES or not _BASE64.fullmatch(parts[1]):
        raise ValueError('Provide one supported OpenSSH public key, not a private key or key file path.')

    try:
        key_blob = base64.b64decode(parts[1], validate=True)
    except ValueError as error:
        raise ValueError('The SSH public key has invalid base64 data.') from error

    if len(key_blob) < _SSH_STRING_LENGTH_BYTES:
        raise ValueError('The SSH public key data is truncated.')
    key_type_length = struct.unpack('!I', key_blob[:_SSH_STRING_LENGTH_BYTES])[0]
    key_type_end = _SSH_STRING_LENGTH_BYTES + key_type_length
    try:
        embedded_key_type = key_blob[_SSH_STRING_LENGTH_BYTES:key_type_end].decode('ascii')
    except UnicodeDecodeError as error:
        raise ValueError('The SSH public key has an invalid key type.') from error

    if key_type_end > len(key_blob) or embedded_key_type != parts[0]:
        raise ValueError('The SSH public key type does not match its encoded data.')

    return ' '.join(parts)


def render_seed(hostname: str, public_key: str) -> NodeSeed:
    """Render cloud-init files for one configured node."""
    if hostname not in NODE_HOSTNAMES:
        raise ValueError(f'Unknown homelab node: {hostname}')
    normalized_key = validate_public_key(public_key)

    config = {
        'hostname': hostname,
        'manage_etc_hosts': True,
        'users': [
            {
                'name': ADMIN_USER,
                'groups': ['adm', 'sudo'],
                'shell': '/bin/bash',
                'sudo': 'ALL=(ALL) NOPASSWD:ALL',
                'lock_passwd': True,
                'ssh_authorized_keys': [normalized_key],
            }
        ],
        'ssh_pwauth': False,
        'disable_root': True,
    }
    network_config = {
        'version': 2,
        'ethernets': {
            'homelab': {
                'match': {'name': 'en*'},
                'dhcp4': True,
            }
        },
    }
    return NodeSeed(
        user_data='#cloud-config\n' + yaml.safe_dump(config, sort_keys=False),
        network_config=yaml.safe_dump(network_config, sort_keys=False),
        meta_data=yaml.safe_dump(
            {'instance-id': f'homelab-{hostname}', 'local-hostname': hostname},
            sort_keys=False,
        ),
    )


def render_all_seeds(public_key: str) -> dict[str, NodeSeed]:
    """Render cloud-init files for every configured node."""
    return {hostname: render_seed(hostname, public_key) for hostname in NODE_HOSTNAMES}
