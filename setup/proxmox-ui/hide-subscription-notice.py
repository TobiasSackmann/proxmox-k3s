#!/usr/bin/env python3
"""Hide only the requested browser notice; leave subscription API/status unchanged.

Unofficial cosmetic patch. Original version is backed up; unknown UI versions
are left unchanged. This provides no subscription or enterprise-repository access.
"""
from pathlib import Path
import hashlib
import re
import shutil

path = Path('/usr/share/javascript/proxmox-widget-toolkit/proxmoxlib.js')
source = path.read_text()
marker = '/* homelab: hide subscription modal only */'
if marker in source:
    print('Subscription modal patch already present.')
    raise SystemExit(0)
pattern = re.compile(r"if \(\s*res === null \|\|\s*res === undefined \|\|\s*!res \|\|\s*res\.data\.status\.toLowerCase\(\) !== 'active'\s*\) \{(?=\s*Ext\.Msg\.show\(\{\s*title: gettext\('No valid subscription'\))")
if len(pattern.findall(source)) != 1:
    raise SystemExit('UI pattern changed; no patch applied. Inspect the new version manually.')
backup = Path('/var/backups/proxmox-ui')
backup.mkdir(mode=0o700, parents=True, exist_ok=True)
digest = hashlib.sha256(source.encode()).hexdigest()
shutil.copy2(path, backup / ('proxmoxlib.' + digest + '.js'))
updated = pattern.sub('if (false) { ' + marker, source, count=1)
path.write_text(updated)
print('Cosmetic modal patch applied; original saved in /var/backups/proxmox-ui/.')
