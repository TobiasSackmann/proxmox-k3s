#!/bin/sh
# Run as root on the upgraded Proxmox node after verifying .11 is unused.
# Image must match the pinned official SHA-512 below; SSH key is public only.
set -eu
vmid=110
image=/var/lib/vz/template/iso/debian-13-genericcloud-amd64.qcow2
key=/root/pve9-preupgrade/test-vm-authorized-key.pub
expected=5edd7292735159fc16780bd3a4316e35a3efd1cfd0bf4f8696ebb59142c764d793a4b274bbae704c7cf63b8de8dc8bff03ac8ec2c4f6e1d5e7bd0d13607afb9b
if qm config "$vmid" >/dev/null 2>&1; then
    echo 'VM 110 already exists; refusing to overwrite it.' >&2
    exit 1
fi
[ -r "$key" ] || { echo 'Missing public SSH key.' >&2; exit 1; }
printf '%s  %s\n' "$expected" "$image" | sha512sum -c -
qm create "$vmid" --name hypervisor-test --memory 8192 --balloon 0 --cores 4 --cpu host --cpulimit 3 \
    --machine q35 --scsihw virtio-scsi-single --net0 virtio=BC:24:11:00:01:10,bridge=vmbr0 \
    --serial0 socket --vga serial0 --agent enabled=1 --ostype l26 --onboot 0 \
    --ciuser tobias --sshkeys "$key" --ipconfig0 ip=192.168.2.11/24,gw=192.168.2.1 \
    --nameserver 192.168.2.249 --searchdomain home.arpa
qm importdisk "$vmid" "$image" local-lvm
qm set "$vmid" --scsi0 local-lvm:vm-110-disk-0,discard=on,iothread=1 --ide2 local-lvm:cloudinit --boot order=scsi0
qm resize "$vmid" scsi0 80G
qm set "$vmid" --description 'Dedicated x86-64 nested-KVM test host for the Rust hypervisor project. Static IP .11. Development stays inside this guest.'
qm start "$vmid"
