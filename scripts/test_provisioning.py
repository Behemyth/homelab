"""Build and run the cross-platform provisioning checks."""

import shutil
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
IMAGE = 'homelab-provisioning-test:local'


def main() -> None:
    """Run the provisioning suite using the selected container runtime."""
    candidates = {'win32': ('wslc',), 'darwin': ('container',), 'linux': ('docker',)}.get(sys.platform, ())
    if not candidates:
        raise SystemExit(f'Unsupported platform: {sys.platform}')

    runtime = next((path for name in candidates if (path := shutil.which(name))), None)
    if runtime is None:
        raise SystemExit(f'No container runtime found. Install {" or ".join(candidates)} and try again.')

    print(f'Using container runtime: {runtime}', flush=True)
    subprocess.run(
        [
            runtime,
            'build',
            '--file',
            str(REPOSITORY / 'containers' / 'provisioning-test' / 'Containerfile'),
            '--tag',
            IMAGE,
            str(REPOSITORY),
        ],
        check=True,
    )
    run = [runtime, 'run', '--rm', '--workdir', '/workspace', IMAGE]
    subprocess.run(
        [
            *run,
            'sh',
            '-lc',
            'ruff check homelab scripts tests/unit/test_cloud_init_seeds.py '
            'tests/unit/test_provisioning_access.py tests/unit/test_provisioning_launcher.py && '
            'pyrefly check --python-interpreter-path /usr/local/bin/python && '
            'python -m pytest tests/unit/test_cloud_init_seeds.py '
            'tests/unit/test_provisioning_access.py tests/unit/test_provisioning_launcher.py && '
            'python -m homelab.provisioning.validate',
        ],
        check=True,
    )
    nodes = subprocess.run(
        [*run, 'python', '-m', 'homelab.provisioning.access_test', '--list'],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    if not nodes or len(set(nodes)) != len(nodes):
        raise RuntimeError('The test image returned an empty or duplicate node list.')
    for node in nodes:
        subprocess.run([*run, 'python', '-m', 'homelab.provisioning.access_test', node], check=True)


if __name__ == '__main__':
    main()
