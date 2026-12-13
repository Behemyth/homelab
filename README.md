# Homelab
Home server management.
___

## Development Setup 

**Must be run through WSL**, and **not** on the shared mount.

**TODO: Bypass the vscode-ansible extension requiring absolute paths**

- Setup `pipx` and `pdm` if they are not already on the distribution
    - `sudo apt install pipx`
    - `pipx ensurepath`
    - `pipx install pdm`

- Install the python dependencies with the `pdm` tool
    - `pdm install`

- Install system dependencies with a `pdm` script
    - `pdm setup`

## Provisioning checks

From the repository root, run:

```shell
pdm run test-provisioning
```

Install PDM and Python 3.13 or newer. On Windows, install WSL 3 with `wslc`.
On macOS, install Apple `container` on an Apple silicon Mac running macOS 26 or
newer, then start its service with `container system start`. On Linux, install
Docker Engine. It does not need `pdm install`, Ansible, or a WSL distribution.
The PDM/Ansible development setup above remains separate.

The suite checks all four generated seeds and uses disposable Ubuntu 24.04
containers to verify cloud-init account setup, SSH key login, passwordless sudo,
and rejection of an unlisted key. Pull requests run it on native amd64 and
arm64 Linux runners. It uses temporary keys and no repository secrets.

These are not first-boot tests. They do not verify seed media discovery, DHCP,
Raspberry Pi firmware, physical Ethernet, or a flashed Pi image. See the
[commissioning guide](docs/setup.md#validate-provisioning-without-hardware).

## Directory Structure

### **/ansible**

#### **/inventory**

##### *hosts.yml*
List of the devices

#### **/roles**

### **/tests**
