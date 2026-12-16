# Proxmox management network repair

The existing Proxmox node was not reachable through IPv4 because it retained static `192.168.178.36/24`, gateway `192.168.178.1`, and DNS `192.168.178.32` from the former LAN. It was discovered via IPv6 link-local `fe80::428d:5cff:fee4:e39f`, MAC `40:8d:5c:e4:e3:9f`. Its SSH key was verified against the saved old IPv4 identity before making changes.

At network recovery, the host named `proxmox` ran PVE 8.2.4 on an i5-6500 with 16 GB RAM. It is standalone: no Corosync cluster configuration exists. That recovery did not start or reconfigure guests, and Terraform was not applied. Subsequent [maintenance](proxmox-maintenance.md) upgraded it to PVE 9.3.1, disabled the old k3s guest's automatic startup, and added a dedicated development VM.

Management now uses static **192.168.2.10/24** on `vmbr0`, gateway **192.168.2.1**, DNS **192.168.2.249**, search domain `home.arpa`. Three ARP probes found no conflict before assignment. The new address is outside the current DHCP pool `.150–.230`, the retained old DHCP range `.30–.149` and MetalLB `.240–.248`. The physical NIC and existing OVS `vmbr10` bridge topology were preserved. Short node hostname remains `proxmox`; `/etc/hosts` resolves the new address as `proxmox.home.arpa` and keeps the old FQDN as an alias.

Original interfaces, hosts and resolver files are saved on Proxmox under `/root/proxmox-network-before-20261216/`. A three-minute rollback timer was armed before applying the files. After IPv4 SSH, local API and DNS tests succeeded, the timer was canceled. The address and gateway are saved in `/etc/network/interfaces`; no reboot was required.

Pi-hole has persistent manual records `proxmox.home.arpa` and `proxmox.sackmann.local` → `.10`, also managed in the `pihole-dhcp` Ansible inventory. The preferred web URL is **https://proxmox.sackmann.local:8006/**; HTTPS returned HTTP 200. This is the Proxmox host's own HTTPS service, not a K3s ingress. Its existing Proxmox certificate may require a browser trust exception.

The workstation SSH configuration now provides `proxmox`/`.10` aliases while validating against the known `.178.36` host key. Where system SSH configuration permissions cause errors, use `ssh -F ~/.ssh/config proxmox`. The private ignored Terraform API URL was updated to `.10`; no credentials were printed or committed. Old VM guest IPs and the unrelated ignored inventory were not silently changed.
