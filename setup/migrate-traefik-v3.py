#!/usr/bin/env python3
"""Migrate the existing Argo CD route after bundled Traefik reaches v3."""
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time


def get(*args):
    return json.loads(subprocess.check_output(
        ["k3s", "kubectl", "get", *args, "-o", "json", "--request-timeout=15s"], text=True
    ))


if os.geteuid() != 0:
    raise SystemExit("Run with sudo python3")
deadline = time.monotonic() + 600
print("Waiting for the bundled Traefik v3 deployment...", flush=True)
while True:
    deployment = get("deployment", "traefik", "-n", "kube-system")
    images = [c["image"] for c in deployment["spec"]["template"]["spec"]["containers"]]
    if any(re.search(r":v?3\.", image) for image in images):
        break
    if time.monotonic() >= deadline:
        raise SystemExit("Traefik v3 was not deployed within 10 minutes; route unchanged")
    time.sleep(5)
subprocess.run(["k3s", "kubectl", "rollout", "status", "deployment/traefik", "-n",
                "kube-system", "--timeout=300s"], check=True)
route = get("ingressroute.traefik.io", "argocd-server", "-n", "argocd")
patch = []
for index, rule in enumerate(route["spec"]["routes"]):
    old = rule.get("match", "")
    new = old.replace("Headers(", "Header(").replace("HeadersRegexp(", "HeaderRegexp(")
    if old != new:
        path = f"/spec/routes/{index}/match"
        patch.extend([dict(op="test", path=path, value=old),
                      dict(op="replace", path=path, value=new)])
if patch:
    os.umask(0o077)
    backup = Path("/var/backups/k3s") / (
        "argocd-ingressroute-before-v3-" + datetime.datetime.now(
            datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json"
    )
    backup.write_text(json.dumps(route, indent=2) + "\n")
    subprocess.run(["k3s", "kubectl", "patch", "ingressroute.traefik.io", "argocd-server",
                    "-n", "argocd", "--type=json", "-p", json.dumps(patch)], check=True)
    print("Previous route saved:", backup)
else:
    print("Argo CD route already uses the migrated matcher syntax.")
print("Traefik images:", ", ".join(images))
print("Argo CD routes:")
for rule in get("ingressroute.traefik.io", "argocd-server", "-n", "argocd")["spec"]["routes"]:
    print(rule["match"])
