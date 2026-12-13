"""Assemble a generic private rank bundle from sealed portable CPU outputs."""
import argparse
import json
from pathlib import Path
from .common import canonical, read_pinned, read_sealed, strict_json, write_new
from .run import ids, sha, require


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cpu',type=Path,required=True);p.add_argument('--cpu-inventory-sha256',required=True)
    p.add_argument('--llm',type=Path,required=True);p.add_argument('--llm-sha256',required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args(argv)
    files=read_sealed(a.cpu,a.cpu_inventory_sha256)
    bundle=dict(users=strict_json(files['users.json']),eligible=strict_json(files['eligible.json']),
        pools=strict_json(files['pools.json']),cpu=[strict_json(l) for l in files['rankings.full50.jsonl'].splitlines()],
        llm=strict_json(read_pinned(a.llm,a.llm_sha256)))
    # Validate saved lists without performing an extra fusion or reading truth.
    users=bundle['users'];ids(users);universe=ids(bundle['eligible'])
    require(len(users)==len(bundle['pools'])==len(bundle['cpu'])==len(bundle['llm']), 'cohort coverage')
    for uid,pool,cpu,llm in zip(users,bundle['pools'],bundle['cpu'],bundle['llm']):
        require(uid==pool['user_id']==cpu['user_id']==llm['user_id'],'roster/order mismatch')
        assets=ids(pool['ordered_candidates'],50)
        require(assets<=universe and ids(cpu['ranking'],50)==assets,'CPU pool mismatch')
        require(ids(llm['ranking'],10)<=assets and llm['pool_sha256']==sha(canonical(pool['ordered_candidates'])), 'LLM pool mismatch')
    raw=canonical(bundle);write_new(a.output,raw)
    print(json.dumps({'bundle_sha256':sha(raw),'users':len(users),'native_acceptance_established_here':False}))


if __name__=='__main__':main()
