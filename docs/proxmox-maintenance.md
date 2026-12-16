# Proxmox maintenance and development guest

This is a standalone host, not a redundant cluster. Its i5-6500 has four cores and 16 GB RAM. Management remains `192.168.2.10`, with the UI at `https://proxmox.sackmann.local:8006/`.

## Major upgrade

The December 2026 maintenance upgraded PVE 8.4 / Debian 12 to **PVE 9.3.1 / Debian 13**, using the official Debian and Proxmox **no-subscription** repositories. After reboot, kernel **7.0.14-34-pve**, both storage pools, SSH, the web UI, nested virtualization, and a clean package audit were verified. No system services were failed. A major release requires changing the Debian release as well as Proxmox repositories; ordinary updates within PVE 8 do not perform that migration.

Before migration, `pve8to9 --full` passed with zero warnings and failures. The inactive LVM thin pool was checked and reactivated without deleting guest disks. Unused Ceph monitor configuration was archived; there were no OSDs or Ceph-backed guest storage. The actual UEFI GRUB installation was repaired, Intel microcode installed, and a reboot into the updated PVE 8 kernel verified before the major upgrade.

Host configuration backups and upgrade logs live in `/root/pve9-preupgrade/`. A private off-host configuration archive is under the ignored `setup/private-recovery/proxmox-20261216/`. This archive is **not a guest disk backup**. VM 100 and template 9000 are retained; the old k3s VM's automatic startup is disabled to avoid consuming 14.5 GB RAM. It is separate from the active bare-metal K3s server at `.139`.

## Subscription notice

`setup/proxmox-ui/hide-subscription-notice.py` is an unofficial cosmetic patch for the requested login notice. It backs up the original JavaScript in `/var/backups/proxmox-ui/`, changes only the modal condition, and refuses unknown source layouts. Subscription status, backend authorization and repository access stay as provided by Proxmox.

Install the script as `/usr/local/sbin/hide-subscription-notice.py` and the accompanying `99-homelab-ui` as `/etc/apt/apt.conf.d/99-homelab-ui`. The APT hook reapplies the patch after package updates. A hard browser refresh may be required. To undo, remove the hook and reinstall `proxmox-widget-toolkit`, or restore the matching original backup.

## Hypervisor test VM

`setup/proxmox-test-vm/create.sh` creates VM 110 from a checksum-pinned official Debian 13 cloud image. It refuses to overwrite an existing VM. Check that `.11` is free before running it.

The guest uses static `192.168.2.11/24`, gateway `.1`, DNS `.249`, user `tobias` with the workstation's **public** SSH key, four virtual CPUs, an 8 GB fixed RAM allocation and an 80 GB thin disk. CPU type `host` exposes Intel VMX; a three-core CPU limit leaves host capacity available. Automatic startup is disabled. Never run the old 14.5 GB VM concurrently without revisiting memory allocation.

Keep Rust, QEMU, source code and experiments inside the guest. Nested KVM can validate the project's native x86-64 control path and guest execution. It does not validate AArch64 hardware, bare-metal performance, or cluster availability. Take a guest snapshot before invasive test changes, and arrange an off-host backup before storing important data.

Connect with `ssh -F /dev/null tobias@192.168.2.11`. The reproducible guest tool setup is `setup/proxmox-test-vm/prepare-guest.sh`, run as the guest's development user. It installs QEMU and the stable Rust toolchain through the official rustup installer. Reconnect after setup for membership in the `kvm` group. A development copy of the project can live at `~/Projects/hypervisor`; keep the workstation Git checkout as the source of truth.

Validation on the created VM: Rust 1.100.1, QEMU 10.0.13, all nine project tests passed, and the direct-KVM guest printed `Hello from nested KVM` before the expected HLT exit. The QEMU backend also successfully started the reference Alpine ISO using KVM, queried running status, paused, resumed, and force-stopped/reaped the process through QMP. The guest has no failed system services and its QEMU guest agent is active. The `development-baseline` disk snapshot provides a local rollback point; it is not an off-host backup.
