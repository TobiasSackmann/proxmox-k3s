#!/usr/bin/python3

import csv
import os
from jinja2 import Environment, FileSystemLoader, StrictUndefined

k3s_token = os.environ.get("K3S_TOKEN", "")
if not k3s_token:
    raise SystemExit("Set K3S_TOKEN from your private secret source before generating inventory.")
hosts = {}
with open('host_ip.csv', newline='') as csvfile:
    hostreader = csv.reader(csvfile, delimiter=',')
    for row in hostreader:
        hosts[row[0]] = row[1]

environment = Environment(loader=FileSystemLoader('.'), undefined=StrictUndefined)
template = environment.get_template('inventory_template.j2')

fd = os.open("inventory.yml", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.fchmod(fd, 0o600)
with os.fdopen(fd, "w") as inventory:
    inventory.write(template.render(hosts=hosts, k3s_token=k3s_token))
