#!/usr/bin/env python3
"""Online SQLite/config/binary checkpoint; does not back up application volumes."""
import datetime
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import time

if os.geteuid() != 0:
    raise SystemExit("Run with sudo python3")
subprocess.run(["systemctl", "is-active", "--quiet", "k3s"], check=True)
os.umask(0o077)
directory = Path("/var/backups/k3s") / (
    "checkpoint-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
)
directory.mkdir(mode=0o700, parents=True)
db_path = "var/lib/rancher/k3s/server/db/state.db"
snapshot = directory / "snapshot" / db_path
snapshot.parent.mkdir(parents=True)
deadline = time.monotonic() + 180


def progress(status, remaining, total):
    if time.monotonic() > deadline:
        raise RuntimeError("Online SQLite backup exceeded 180 seconds")


with sqlite3.connect("file:/" + db_path + "?mode=ro", uri=True) as source:
    with sqlite3.connect(snapshot) as destination:
        source.backup(destination, pages=256, progress=progress, sleep=0.1)
        if destination.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("SQLite integrity check failed")
version = subprocess.check_output(["k3s", "--version"], text=True)
(directory / "version.txt").write_text(version)
sources = ["var/lib/rancher/k3s/server", "etc/rancher/k3s", "etc/resolv.conf", "usr/local/bin/k3s"]
sources += [str(p).lstrip("/") for p in Path("/etc/systemd/system").glob("k3s.service*")]
archive = directory / "checkpoint.tar"
subprocess.run(["tar", "--acls", "--xattrs", "--numeric-owner", "-cpf", str(archive),
                "--exclude=var/lib/rancher/k3s/server/db", "-C", "/", *sources], check=True)
subprocess.run(["tar", "-rpf", str(archive), "-C", str(directory / "snapshot"), db_path], check=True)
subprocess.run(["tar", "-tf", str(archive)], check=True, stdout=subprocess.DEVNULL)
digest = hashlib.sha256()
with archive.open("rb") as source:
    for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
        digest.update(chunk)
(directory / "SHA256SUMS").write_text(f"{digest.hexdigest()}  checkpoint.tar\n")
(directory / "COMPLETE").write_text(
    "Online SQLite backup passed integrity_check; includes configuration, token and binary.\n"
    "Application volumes are in the earlier full backup, not this checkpoint.\n"
)
print(version.strip())
print("CHECKPOINT COMPLETE:", directory)
print("No workloads were stopped. Keep this checkpoint private.")
