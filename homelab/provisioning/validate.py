"""Validate generated cloud-init seed files."""

import subprocess
import tempfile
from pathlib import Path

from homelab.provisioning.seeds import NODE_HOSTNAMES, render_all_seeds


def main() -> None:
    """Run cloud-init's schema validator against every node's user-data."""
    with tempfile.TemporaryDirectory(prefix='homelab-seed-check-') as temporary_directory:
        temporary_path = Path(temporary_directory)
        key_path = temporary_path / 'test-key'
        subprocess.run(
            ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key_path)],
            check=True,
        )
        public_key = key_path.with_suffix('.pub').read_text(encoding='ascii').strip()

        seeds = render_all_seeds(public_key)
        if tuple(seeds) != NODE_HOSTNAMES:
            raise RuntimeError('Seed generator did not return the configured four nodes in order.')

        for hostname, seed in seeds.items():
            seed_path = temporary_path / f'{hostname}-user-data'
            seed_path.write_text(seed.user_data, encoding='utf-8')
            subprocess.run(
                ['cloud-init', 'schema', '--config-file', str(seed_path)],
                check=True,
            )
            print(f'Validated cloud-init user-data for {hostname}.')


if __name__ == '__main__':
    main()
