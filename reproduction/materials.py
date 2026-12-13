"""Byte-only material inventory. Never transfers files or decodes labels."""
import argparse
import json
from pathlib import Path
from .common import canonical, read_pinned, require, sha, strict_json, write_new


def inventory(manifest):
    require(manifest['schema'] == 'private-reproduction-materials-v1', "material schema")
    result = []
    for item in manifest['materials']:
        require(set(item) == {'name','path','sha256','owner','access','purpose'}, "material fields")
        path = Path(item['path'])
        raw = read_pinned(path, item['sha256'])
        result.append({k: item[k] for k in ('name','sha256','owner','access','purpose')} |
                      {'bytes': len(raw), 'verified': True})
    return dict(schema='reproduction-material-inventory-v1', materials=result,
                transfer_performed=False, labels_decoded=False, model_calls=0, evaluator_calls=0)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--manifest-sha256',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args(argv)
    result=inventory(strict_json(read_pinned(a.manifest,a.manifest_sha256)))
    write_new(a.output,canonical(result));print(json.dumps({'verified_materials':len(result['materials']),'transfer_performed':False}))


if __name__=='__main__':main()
