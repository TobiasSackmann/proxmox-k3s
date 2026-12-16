#!/usr/bin/env python3
"""Unseal the homelab OpenBao using an off-cluster recovery file; never print keys."""
import argparse
import json
from pathlib import Path
import shlex
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--ssh-host', default='tobias@192.168.2.139')
parser.add_argument('--recovery-file', type=Path, default=Path(__file__).resolve().parents[1] / 'private-recovery/openbao/initialization.json')
args = parser.parse_args()
keys = json.loads(args.recovery_file.read_text())['unseal_keys_b64']
prefix = 'export K3S_CONFIG_FILE=/dev/null KUBECONFIG=/home/tobias/.kube/config; k3s kubectl exec -i -n openbao openbao-0 -- '
command = shlex.join(['sh', '-c', 'IFS= read -r key; bao operator unseal "$key" >/dev/null'])
for key in keys:
    result = subprocess.run(['ssh', '-F', '/dev/null', args.ssh_host, prefix + command], input=key + '\n', text=True, capture_output=True)
    if result.returncode:
        raise SystemExit('Unseal failed. Check pod state and the recovery file; no key was displayed.')
print('OpenBao unseal request completed. Check the pod readiness and ExternalSecret status.')
