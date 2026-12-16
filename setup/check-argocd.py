#!/usr/bin/env python3
"""Wait for a specific Argo CD image version and verify GitOps recovery."""
import json
import subprocess
import sys
import time

version = sys.argv[1]


def get(*args):
    return json.loads(subprocess.check_output(
        ["k3s", "kubectl", "get", *args, "-o", "json", "--request-timeout=15s"], text=True
    ))


subprocess.run(["k3s", "kubectl", "annotate", "application", "app-of-apps", "-n", "argocd",
                "argocd.argoproj.io/refresh=hard", "--overwrite"], check=True)
print("Waiting for Argo CD", version, flush=True)
deadline = time.monotonic() + 600
expected = {"argocd-applicationset-controller", "argocd-notifications-controller",
            "argocd-repo-server", "argocd-server", "argocd-application-controller"}
while True:
    objects = get("deployments,statefulsets", "-n", "argocd")["items"]
    seen = set()
    for obj in objects:
        images = [c["image"] for c in obj["spec"]["template"]["spec"]["containers"]]
        if any(image == "quay.io/argoproj/argocd:" + version for image in images):
            seen.add(obj["metadata"]["name"])
    if expected <= seen:
        break
    if time.monotonic() >= deadline:
        raise SystemExit("Expected Argo CD images not deployed within 10 minutes")
    time.sleep(5)
for obj in objects:
    subprocess.run(["k3s", "kubectl", "rollout", "status",
                    obj["kind"].lower() + "/" + obj["metadata"]["name"],
                    "-n", "argocd", "--timeout=300s"], check=True)
deadline = time.monotonic() + 300
while True:
    unhealthy = []
    for app in get("applications", "-n", "argocd")["items"]:
        name, status = app["metadata"]["name"], app.get("status", {})
        if name == "mlflow":
            continue
        sync = status.get("sync", {}).get("status")
        health = status.get("health", {}).get("status")
        if sync != "Synced" or health != "Healthy":
            unhealthy.append(f"{name}: {sync}, {health}")
    if not unhealthy or time.monotonic() >= deadline:
        break
    time.sleep(5)
subprocess.run(["k3s", "kubectl", "get", "applications", "-n", "argocd"], check=True)
subprocess.run(["k3s", "kubectl", "get", "pods", "-n", "argocd"], check=True)
print("Resource tracking:", get("configmap", "argocd-cm", "-n", "argocd").get("data", {}).get(
    "application.resourceTrackingMethod", "<default>"))
if unhealthy:
    raise SystemExit("GitOps recovery incomplete: " + "; ".join(unhealthy))
print("Argo CD", version, "and all applications except MLflow are healthy and synced.")
