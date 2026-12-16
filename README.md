# Bare metal K3s homelab

The homelab runs directly on an Ubuntu bare metal server and is provisioned with
the pinned `k3s-ansible` submodule. Terraform and Proxmox are legacy optional code.

## Ansible

Run Ansible from the submodule directory so its configuration and roles resolve:

```sh
git submodule update --init --recursive
cd k3s-ansible
ansible-galaxy collection install -r collections/requirements.yml
ansible-playbook ./playbooks/site.yml -i ../setup/inventory.yml --ask-become-pass
```

`setup/inventory.yml` is ignored by Git because it contains local connection details
and the cluster token. Pin `k3s_version` explicitly. Set
`k3s_server_config_mode: "0600"` because the generated config contains the token.
Use Ansible Vault for inventory secrets when possible.

## Upgrades

Upgrade one Kubernetes minor at a time, checking compatibility, taking a checkpoint,
and verifying health between steps. From `k3s-ansible/`, run:

```sh
ansible-playbook ./playbooks/upgrade.yml -i ../setup/inventory.yml --ask-become-pass
```

The inventory target must be newer than the running version to upgrade the binary.
The current upstream role also reapplies configuration and restarts the service
when versions are equal. A successful playbook does not establish workload health.

Run `setup/check-upgrade.py` on the server with sudo or a suitable kubeconfig. It
checks pod readiness and reports volumes and ingress configuration, including
MLflow. Also verify application access and Argo CD sync.

## Backups

Run `setup/checkpoint-upgrade.py` as root on the server. It uses SQLite's online
backup API, verifies the copy with `PRAGMA integrity_check`, and archives the
snapshot, server token, configuration, systemd files and current binary under
`/var/backups/k3s/checkpoint-*`. Completed directories contain `COMPLETE` and
`SHA256SUMS`. Keep backups private and maintain off-server copies.

These checkpoints **do not contain application volume data**. Maintain a separate,
consistent backup of `/var/lib/rancher/k3s/storage` and any other application data.
The initial upgrade session created a full offline backup under
`/var/backups/k3s/20261216T111821Z`. Later interrupted full backup attempts are
incomplete and must not be used as recovery points.

A minor-version rollback requires the old binary and matching datastore checkpoint
and token. Preserve the corresponding GitOps revision too; reverting a version pin
alone does not restore cluster state. Stop K3s before restoring SQLite and restore
into a clean datastore directory; do not overlay a snapshot onto newer WAL files.
Follow the
[K3s rollback instructions](https://docs.k3s.io/upgrades/roll-back).

## GitOps and DNS

Controller and application versions are managed in
[argocd-app](https://github.com/TobiasSackmann/argocd-app). Keep their compatibility
with the Kubernetes target in view. The Argo CD Traefik v3 route is managed there
under `workloads/argocd-routing`; this repository's migration helper was used for
the initial live transition.

During the upgrade session the host DNS stub at `127.0.0.53` failed, while queries
to the router worked. `/etc/resolv.conf` now points to
`/run/systemd/resolve/resolv.conf`, bypassing the stub while retaining the upstream
DNS configuration managed by systemd-resolved. The old symlink is saved under
`/var/backups/k3s/resolv.conf.before-dns-fix`.

MetalLB owns LoadBalancer addresses. Disable K3s's built-in ServiceLB through
`server_config_yaml: {disable: [servicelb]}` in the inventory so the two controllers
do not compete. The inventory template includes this setting.

The current LAN is `192.168.2.0/24`. Pi-hole now assigns DHCP addresses
from `192.168.2.150` through `192.168.2.230`; Speedport IPv4 DHCP is disabled. MetalLB uses `192.168.2.240-248`,
with Traefik ingress on `192.168.2.240`. The dedicated Raspberry Pi 4 hosts
Pi-hole outside K3s at the static address `192.168.2.249`; its Ansible
provisioning is in `TobiasSackmann/pihole-dhcp`. Known server addresses are preserved with DHCP reservations. IPv6 DNS and
client lease renewal still require verification.
MetalLB, Traefik's HelmChartConfig, the HTTPS route to the external Pi and
ExternalDNS are managed in `argocd-app`. ExternalDNS automatically provisions
ingress DNS names in Pi-hole. The FRITZ!Box supplies WLAN and DECT.

Monitoring ingress hosts are `kubeprometheus.sackmann.local` (Grafana),
`prometheus.sackmann.local` and `alertmanager.sackmann.local`. Their certificates
are issued by the existing local CA through cert-manager.

## Legacy VM provisioning

`terraform/`, `setup/setup.sh` and inventory-generation helpers belong to the older
Proxmox workflow. Do not run that workflow against the bare metal setup: generated
inventory is separate from the manually maintained inventory used here.

## Verified upgrade endpoint

The December 2026 upgrade targets K3s `v1.36.7+k3s1`, k3s-ansible `1.3.0`,
Argo CD `v3.5.7` (chart `10.11.7`) and cert-manager `v1.21.3`.
The user chose to remain on Kubernetes 1.36 until cert-manager documents support
for 1.37. Argo CD retains label-based tracking; the MetalLB Application preserves
its controller-generated BGPPeer webhook CA bundle.

MLflow's PostgreSQL volume was subsequently recreated with permission to discard
its data. Its GitOps Application preserves the generated database Secret during
reconciliation to prevent password drift, and pins the PostgreSQL image. Database
access, authenticated tracking, metric logging, artifact upload/download and ingress
routing were verified after the repair. MLflow is included in the health gates.
