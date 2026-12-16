#!/usr/bin/env python3
"""Read-only health check and Traefik migration inventory; excludes MLflow."""
import json
import subprocess
import time


def get(resource):
    return json.loads(subprocess.check_output(
        ["k3s", "kubectl", "get", resource, "-A", "-o", "json", "--request-timeout=15s"],
        text=True,
    ))["items"]


deadline = time.monotonic() + 300
while True:
    unhealthy = []
    for pod in get("pods"):
        meta, status = pod["metadata"], pod.get("status", {})
        if meta["namespace"] == "mlflow":
            continue
        if status.get("phase") == "Succeeded" and any(
            owner["kind"] == "Job" for owner in meta.get("ownerReferences", [])
        ):
            continue
        if not any(c["type"] == "Ready" and c["status"] == "True"
                   for c in status.get("conditions", [])):
            unhealthy.append(f'{meta["namespace"]}/{meta["name"]}: {status.get("phase")}')
    if not unhealthy or time.monotonic() >= deadline:
        break
    time.sleep(5)

print("=== Nodes ===", flush=True)
subprocess.run(["k3s", "kubectl", "get", "nodes", "-o", "wide"], check=True)
print("=== Pods not Ready (MLflow excluded) ===", flush=True)
print("\n".join(unhealthy) if unhealthy else "None")
print("=== Persistent volume claims ===", flush=True)
subprocess.run(["k3s", "kubectl", "get", "pvc", "-A"], check=True)
unbound = [f'{p["metadata"]["namespace"]}/{p["metadata"]["name"]}'
           for p in get("pvc") if p.get("status", {}).get("phase") != "Bound"]
unready_nodes = [n["metadata"]["name"] for n in get("nodes")
                 if not any(c["type"] == "Ready" and c["status"] == "True"
                            for c in n.get("status", {}).get("conditions", []))]
print("=== Ingresses and ingress classes ===", flush=True)
subprocess.run(["k3s", "kubectl", "get", "ingress,ingressclass", "-A"], check=True)
print("=== Traefik HelmChartConfig names ===", flush=True)
subprocess.run(["k3s", "kubectl", "get", "helmchartconfigs.helm.cattle.io", "-A"], check=True)
print("=== Traefik custom resources (names and field names only) ===", flush=True)
for crd in get("crds"):
    spec = crd["spec"]
    if spec["group"] not in ("traefik.io", "traefik.containo.us"):
        continue
    for obj in get(crd["metadata"]["name"]):
        meta = obj["metadata"]
        print(obj["apiVersion"], obj["kind"], meta.get("namespace", ""), meta["name"],
              "spec fields:", ", ".join(obj.get("spec", {})))
if unhealthy:
    raise SystemExit("Some workloads are not ready; do not proceed to the next upgrade.")
if unbound or unready_nodes:
    raise SystemExit(f"Unbound PVCs: {unbound}; unready nodes: {unready_nodes}")
