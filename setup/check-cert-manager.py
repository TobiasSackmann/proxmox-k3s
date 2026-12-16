#!/usr/bin/env python3
"""Wait for a specific GitOps-managed cert-manager version and verify certificates."""
import json
import subprocess
import sys
import time

version = sys.argv[1]
deployments = ["cert-manager", "cert-manager-cainjector", "cert-manager-webhook"]


def get(*args):
    return json.loads(subprocess.check_output(
        ["k3s", "kubectl", "get", *args, "-o", "json", "--request-timeout=15s"], text=True
    ))


subprocess.run(["k3s", "kubectl", "annotate", "application", "app-of-apps", "-n", "argocd",
                "argocd.argoproj.io/refresh=hard", "--overwrite"], check=True)
deadline = time.monotonic() + 600
print("Waiting for GitOps to deploy cert-manager", version, flush=True)
while True:
    objects = [get("deployment", name, "-n", "cert-manager") for name in deployments]
    if all(all(c["image"].endswith(":" + version) for c in obj["spec"]["template"]["spec"]["containers"])
           for obj in objects):
        break
    if time.monotonic() >= deadline:
        raise SystemExit("Expected images not deployed within 10 minutes; inspect Argo CD application status")
    time.sleep(5)
for name in deployments:
    subprocess.run(["k3s", "kubectl", "rollout", "status", "deployment/" + name,
                    "-n", "cert-manager", "--timeout=300s"], check=True)
for resource in ["certificates", "clusterissuers"]:
    subprocess.run(["k3s", "kubectl", "wait", resource, "-A", "--all",
                    "--for=condition=Ready", "--timeout=180s"], check=True)
subprocess.run(["k3s", "kubectl", "get", "deployments", "-n", "cert-manager", "-o", "wide"], check=True)
subprocess.run(["k3s", "kubectl", "get", "certificates", "-A"], check=True)
