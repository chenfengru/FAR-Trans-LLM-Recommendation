"""Fake-process entrypoint only; no model backend or authorization CLI flag."""
import argparse
import json
from pathlib import Path
from .storage import Store,read,write_json
from .producer import FakeEngine,produce
from individual.chenfengru.final_native_v1 import native as base


def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--request',type=Path,required=True)
    args=parser.parse_args(argv);request=json.loads(read(args.request))
    base.require(request['backend']=='fake','model execution gate closed')
    store=Store(request['root'])
    base.require(base.sha(read(store.root/'RUN.json'))==request['run_sha256'],'worker run manifest mismatch')
    store.context()  # Independently validate authenticated context/config in child.
    directory=store.root/'workers'/request['worker']
    try:
        response=produce(store,request['worker'],FakeEngine(request['faults']));code=0
    except Exception as exc:response=dict(status='error',reason=type(exc).__name__);code=1
    write_json(directory/'response.json',response)
    return code


if __name__=='__main__':raise SystemExit(main())
