"""Check FlyPix access: tenant, projects, storage and official models.

uv run scripts/flypix_check.py            # summary
uv run scripts/flypix_check.py --save     # also writes data/flypix_models.json
"""

import argparse
import json

from cassini.config import DATA_DIR
from cassini.flypix_client import client, tenant_id

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--save", action="store_true")
args = parser.parse_args()


def dump(obj):
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj


with client() as c:
    tid = tenant_id(c)
    print(f"tenant: {tid}")
    projects = c.projects.get_projects_for_tenant(tenant_id=tid)
    print(f"projects: {json.dumps(dump(projects), default=str)[:800]}")
    print(f"storage: {json.dumps(dump(c.files.get_storage_usage(tenant_id=tid)), default=str)}")
    official = dump(c.models.get_official_models())
    print(f"official models: {json.dumps(official, default=str)[:1500]}")
    if args.save:
        DATA_DIR.mkdir(exist_ok=True)
        out = DATA_DIR / "flypix_models.json"
        out.write_text(json.dumps(official, indent=2, default=str))
        print(f"saved {out}")
