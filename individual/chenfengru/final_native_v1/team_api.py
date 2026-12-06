"""Load only the two exact reviewed Track A source files; never fetch anything."""
import hashlib
from pathlib import Path
import sys
import types
import uuid

TEAM_REVISION = '4f24637ab9ce45d14526eb31a39869bea795aa67'
SOURCE_PINS = {
    'input_bridge.py': 'bc7b0de4f2f8ce02516c35055029656be70b0227ed8067b0598d376c4dcb5b04',
    'matched_scoring.py': '985aa9d24cc2bb02954c92798227a9e1dc22bd78884bc2458f035dff9bf6b4ad',
}


def load_reviewed_team(directory):
    """Explicit source-only dependency, not an installed package or network import.

    Both bytes are checked before either module executes. No source modification,
    truth reader, evaluator main, inference entrypoint or import from another
    checkout is invoked. Returned modules retain their real __file__ for receipts.
    """
    root = Path(directory)
    sources = {}
    for name, pin in SOURCE_PINS.items():
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('reviewed dependency file required')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError('reviewed dependency source pin mismatch')
        sources[name] = (path, raw)
    namespace = '_final_reviewed_' + uuid.uuid4().hex
    package = types.ModuleType(namespace)
    package.__path__ = []
    names = [namespace]
    sys.modules[namespace] = package
    try:
        for name in SOURCE_PINS:
            path, raw = sources[name]
            short = path.stem
            module = types.ModuleType(namespace + '.' + short)
            module.__package__ = namespace
            module.__file__ = str(path)
            names.append(module.__name__)
            sys.modules[module.__name__] = module
            setattr(package, short, module)
            exec(compile(raw, str(path), 'exec'), module.__dict__)
        return package
    finally:
        for name in names:
            sys.modules.pop(name, None)
