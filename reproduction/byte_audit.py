"""Read-only diagnosis of inherited raw-byte/line-ending reproducibility gates."""
import argparse
import json
from pathlib import Path
from .common import sha, strict_json
from .llm import METHOD_PINS


def audit(root):
    root=Path(root);rows=[]
    for name,pin in METHOD_PINS.items():
        p=root/name;raw=p.read_bytes()
        rows.append(dict(path=name,expected_sha256=pin,raw_sha256=sha(raw),
            raw_match=sha(raw)==pin,lf_view_matches=sha(raw.replace(b'\r\n',b'\n'))==pin))
    directory=root/'docs/scoring-provenance/july200-20261209'
    inventory=strict_json((directory/'INVENTORY.json').read_bytes())
    for name,b in inventory.items():
        raw=(directory/name).read_bytes()
        rows.append(dict(path=(directory/name).relative_to(root).as_posix(),expected_sha256=b['sha256'],
            raw_sha256=sha(raw),raw_match=sha(raw)==b['sha256'] and len(raw)==b['bytes'],
            lf_view_matches=sha(raw.replace(b'\r\n',b'\n'))==b['sha256']))
    return dict(schema='read-only-reproduction-byte-audit-v1',checks=rows,
        raw_checks_pass=all(r['raw_match'] for r in rows),modified_files=0,
        note='LF view is diagnostic only; historical raw guards and originals are not changed.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a=p.parse_args(argv)
    r=audit(a.root);print(json.dumps(r,indent=2));return 0 if r['raw_checks_pass'] else 2


if __name__=='__main__':raise SystemExit(main())
