# Commissioning and relocation

This guide describes the intended operator experience for the portable homelab.
The automation commands named below define the target interface and are not all
implemented yet. See the [architecture and implementation status](architecture.md)
before using the current playbooks on physical hosts.

## Required topology

The MikroTik must sit between the location-specific upstream network and the
four Raspberry Pis. At home, the shared switch remains on the upstream side and
also connects the desktop:

```mermaid
flowchart TB
   upstream["Xfinity gateway<br/>or another Ethernet upstream"] --> upstream_switch["Shared upstream switch at home"]
   upstream_switch --> desktop["Desktop<br/>Upstream DHCP client"]
   upstream_switch -->|"DHCP to ether1"| mikrotik["MikroTik hEX S 2025<br/>10.203.17.1/24 on LAN"]
   desktop -->|"USB-C Ethernet to ether2: LAN SSH"| mikrotik
   mikrotik -->|"ether3 through ether5 and sfp1"| pis["Four Raspberry Pis"]
```

The upstream switch must connect only to MikroTik `ether1`. Do not connect the
same unmanaged switch to a LAN port. That would join the WAN and
LAN broadcast domains and place two DHCP servers on the same network.

### Cable the network

1. At home, connect an Xfinity LAN port to the shared upstream switch.
2. Connect the desktop and MikroTik `ether1` to that switch.
3. Keep the desktop's USB-C Ethernet adapter connected to MikroTik `ether2`.
4. Connect the Pis to `ether3` through `ether5` and `sfp1`. Verify that `sfp1`
   is on the LAN bridge before using it with the S-RJ01 module.
5. Power the upstream equipment and MikroTik before powering the nodes.

At another location, MikroTik `ether1` may connect directly to the Ethernet
upstream when no upstream switch is needed. The four Pi connections do not
change.

At home, the Xfinity gateway remains in normal router mode. Do not configure a
DMZ, port forward, UPnP mapping, static lease, or bridge mode for Pangolin.
Newt initiates its connections outbound and can use Pangolin Cloud relays when
direct NAT traversal is unavailable.

Back to Home also works while the MikroTik is behind the Xfinity gateway. It
uses direct NAT traversal when possible and an end-to-end encrypted MikroTik
relay otherwise, so it does not require an inbound Xfinity rule.

## First RouterOS access

Before the router automation exists, use this one-time access procedure:

1. Confirm that the desktop's USB-C Ethernet adapter on `ether2` has an address
   on the router's LAN. The factory configuration uses `192.168.88.0/24`.
2. Connect with `ssh admin@192.168.88.1` and verify the host key before accepting
   it. Enter the factory password from the underside label at the SSH prompt.
   If prompted about the default configuration, press Enter to keep it.
3. Create a dedicated SSH key on the desktop. Upload only its public key and
   import it with `/user ssh-keys import public-key-file=<file> user=admin`.
   This does not change the router password. If `always-allow-password-login`
   is `no`, future `admin` SSH logins require the key after import.
4. Keep the original session open while testing a second login with the key
   and strict host-key checking. Run `/system identity print`. After it works,
   remove the temporary public-key upload if it remains, not the imported key.
   Keep the private key local and recovery credentials in the restricted
   recovery vault, never in this repository.

Before ending this local session, enable and externally test the Back to Home
bootstrap path described in [remote management](remote-management.md). Do not
start unattended RouterOS automation until a configuration export, encrypted
backup, and tested remote profile all exist.

Do not reset a configured router merely because `192.168.88.1` is unavailable.
First verify the desktop's direct `ether2` connection and the router's current
LAN address. Do not switch to the WAN interface for management.

## Target address plan

RouterOS will provide the stable addresses used by automation:

| Device | Address |
| --- | --- |
| MikroTik LAN | `10.203.17.1` |
| `mini-wumpus` | `10.203.17.10` |
| `mini-mush` | `10.203.17.11` |
| `mini-mouse` | `10.203.17.12` |
| `mini-sota` | `10.203.17.13` |
| Temporary clients | `10.203.17.100-199` |

The nodes use DHCP reservations. Their operating-system images should not
contain static location-specific network configuration.

The previous `10.42.0.0/24` physical LAN is not reusable because it overlaps
K3s's default `10.42.0.0/16` pod network. Bootstrap must also stop if the
upstream DHCP lease overlaps `10.203.17.0/24`.

## Prepare the nodes

The target image workflow creates one Ubuntu Server ARM64 image per node. Each
image contains only the node-specific first-boot data needed to establish a
management connection:

- a unique hostname;
- the administrator's SSH public key;
- DHCP networking;
- required K3s host prerequisites; and
- unique SSH host keys generated on first boot.

Private SSH keys, RouterOS credentials, Pangolin credentials, and cluster join
tokens must not be embedded in an image or committed to Git.

The current `config/autoinstall.yml` models the retired multi-NIC manager and
Subiquity installer flow. It is not the source for the target Raspberry Pi
images.

### Validate provisioning without hardware

From the repository root, run:

```shell
pdm run test-provisioning
```

The command requires PDM and Python 3.13 or newer. Windows uses WSL 3 `wslc`.
macOS uses Apple `container` on an Apple silicon Mac running macOS 26 or newer.
Install it and start its service with `container system start` before running
the command. Linux uses Docker Engine. No project dependency install, Ansible
installation, or WSL distribution is needed.

The suite validates the generated identities, DHCP declarations, and cloud-init
user-data schema for all four nodes. It applies the account-related cloud-init
modules in a fresh Ubuntu 24.04 container for each node. It checks SSH login as
`synodic`, passwordless `sudo`, and rejection of an unlisted key. The test
creates temporary SSH keys and does not use production keys or repository
secrets. Pull requests run the same suite on native amd64 and arm64 Linux
runners.

This does not test first boot, NoCloud seed media discovery, interface matching,
DHCP leases, Raspberry Pi 5 firmware, EEPROM boot order, physical Ethernet, or
a finished Pi image. Verify those separately during physical commissioning.

## Planned command interface

The completed repository should expose the following small operator interface:

| Command | Responsibility |
| --- | --- |
| `pdm run image` | Guide creation and validation of the four boot devices |
| `pdm run doctor` | Check cabling, RouterOS, WAN DHCP, nodes, secrets, and Pangolin reachability |
| `pdm run bootstrap` | Converge RouterOS, install K3s, and bootstrap Flux |
| `pdm run status` | Summarize node, K3s, Flux, Newt, and workload health |
| `pdm run backup` | Trigger and verify an off-cluster backup |

These commands are a design contract, not a claim about the current
`pyproject.toml`. Until they are implemented, do not substitute the existing
`install.yml` or `autoinstall.yml` playbooks without reviewing their
implementation status.

After the one-time local commissioning, connect through Back to Home and SSH to
`mini-wumpus` to invoke these commands while away. Pangolin private resources
become the routine management path after host-level Newt is running there.

## Normal relocation

Once commissioning is complete, moving the homelab should require no
configuration-management command:

1. connect the new upstream Ethernet network directly or through an upstream
   switch to MikroTik `ether1`;
2. connect the four Pis to MikroTik `ether3` through `ether5` and `sfp1`;
3. power the network equipment and nodes;
4. wait for the nodes to receive their reservations and start K3s;
5. let Flux reconcile the declared workloads; and
6. verify the Newt site and service health in Pangolin Cloud.

Changing public IP addresses and upstream private subnets do not change service
URLs. RouterOS obtains a new WAN lease, and Newt reconnects outbound to Pangolin
Cloud.

## Troubleshooting signals

| Symptom | Likely cause |
| --- | --- |
| Desktop receives `10.0.0.x` at home | Expected while it remains on the upstream switch |
| `192.168.88.1` is unreachable from the desktop | Check the USB-C Ethernet link to `ether2`, the adapter's LAN address, and whether the router still uses the factory LAN address |
| Competing gateways or unstable DHCP | The upstream switch is also connected to a Pi-facing MikroTik LAN port |
| MikroTik has no default route | `ether1` did not receive an upstream DHCP lease |
| Newt is offline but internet works | Check DNS, `app.pangolin.net`, Cloud PoPs, and the Newt secret |
| Bootstrap reports an overlapping WAN subnet | Use a non-overlapping LAN profile before installing K3s |

The diagnostic command should report these conditions without making
destructive changes.
