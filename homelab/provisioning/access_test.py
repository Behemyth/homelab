"""Verify cloud-init account configuration in a disposable container."""

import argparse
import subprocess
import tempfile
import time
from pathlib import Path

from homelab.provisioning.seeds import ADMIN_USER, NODE_HOSTNAMES, render_seed

SSH_PORT = 2222
SSH_FAILURE = 255


def _ssh(private_key: Path, known_hosts: Path, command: str) -> subprocess.CompletedProcess[str]:
    """Run an SSH command against the local test server."""
    return subprocess.run(
        [
            'ssh',
            '-F',
            '/dev/null',
            '-i',
            str(private_key),
            '-p',
            str(SSH_PORT),
            '-o',
            'BatchMode=yes',
            '-o',
            'ConnectTimeout=2',
            '-o',
            'IdentitiesOnly=yes',
            '-o',
            'IdentityAgent=none',
            '-o',
            'PreferredAuthentications=publickey',
            '-o',
            'StrictHostKeyChecking=yes',
            '-o',
            f'UserKnownHostsFile={known_hosts}',
            '-o',
            'GlobalKnownHostsFile=/dev/null',
            f'{ADMIN_USER}@127.0.0.1',
            command,
        ],
        capture_output=True,
        text=True,
        timeout=8,
        check=False,
    )


def check_denial(attempt: subprocess.CompletedProcess[str]) -> None:
    """Require an explicit public-key authentication denial."""
    if attempt.returncode != SSH_FAILURE or 'Permission denied (publickey' not in attempt.stderr:
        raise RuntimeError(f'Expected public-key authentication denial: {attempt.stdout}\n{attempt.stderr}')


def _wait_for_login(
    server: subprocess.Popen[bytes], private_key: Path, known_hosts: Path
) -> subprocess.CompletedProcess[str]:
    """Wait for the local server and verify the configured account."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f'SSH server exited with status {server.returncode}.')
        try:
            result = _ssh(private_key, known_hosts, 'id -un && sudo -n id -u')
        except subprocess.TimeoutExpired:
            time.sleep(0.5)
            continue
        if result.returncode == 0:
            if result.stdout.splitlines() != [ADMIN_USER, '0']:
                raise RuntimeError(f'Unexpected SSH identity or sudo output: {result.stdout}')
            return result
        if 'Connection refused' not in result.stderr:
            raise RuntimeError(f'Authorized SSH login failed: {result.stderr}')
        time.sleep(0.5)
    raise RuntimeError('SSH server did not become ready within 30 seconds.')


def check_access(hostname: str) -> None:
    """Apply one seed and verify SSH access and passwordless sudo."""
    with tempfile.TemporaryDirectory(prefix='homelab-access-') as directory:
        work = Path(directory)
        authorized = work / 'authorized'
        unauthorized = work / 'unauthorized'
        for key in (authorized, unauthorized):
            subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True)

        seed = render_seed(hostname, authorized.with_suffix('.pub').read_text(encoding='ascii'))
        user_data = work / 'user-data'
        user_data.write_text(seed.user_data, encoding='utf-8')
        for module in ('users-groups', 'ssh', 'set-passwords'):
            subprocess.run(
                ['cloud-init', 'single', '--name', module, '--frequency', 'always', '--file', str(user_data)],
                check=True,
            )

        host_key = Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text(encoding='ascii').strip()
        known_hosts = work / 'known_hosts'
        known_hosts.write_text(f'[127.0.0.1]:{SSH_PORT} {host_key}\n', encoding='ascii')
        Path('/run/sshd').mkdir(parents=True, exist_ok=True)
        with (work / 'sshd.log').open('w+', encoding='utf-8') as log:
            server = subprocess.Popen(
                ['/usr/sbin/sshd', '-D', '-e', '-p', str(SSH_PORT), '-o', 'ListenAddress=127.0.0.1'],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                _wait_for_login(server, authorized, known_hosts)
                check_denial(_ssh(unauthorized, known_hosts, 'true'))
                _wait_for_login(server, authorized, known_hosts)
            except (RuntimeError, subprocess.TimeoutExpired):
                log.flush()
                log.seek(0)
                print(f'SSH server log for {hostname}:\n{log.read()}')
                raise
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
        print(f'{hostname}: SSH key login, passwordless sudo, and unlisted key denial passed.')


def main() -> None:
    """List configured nodes or test one node."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--list', action='store_true', dest='list_nodes')
    parser.add_argument('hostname', nargs='?', choices=NODE_HOSTNAMES)
    args = parser.parse_args()
    if args.list_nodes and args.hostname is None:
        print('\n'.join(NODE_HOSTNAMES))
    elif not args.list_nodes and args.hostname:
        check_access(args.hostname)
    else:
        parser.error('Choose --list or one hostname.')


if __name__ == '__main__':
    main()
