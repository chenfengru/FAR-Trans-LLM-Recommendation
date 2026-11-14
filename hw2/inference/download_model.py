import hashlib
import json
import os
from pathlib import Path
import shutil
import urllib.request

root = Path.cwd()
revision = "c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed"
repo = "mlx-community/Qwen2.5-7B-Instruct-4bit"
target = root / ".local/models/qwen25-7b-instruct-4bit" / revision
out = root / "outputs/hw2/llm_phase1_environment"
out.mkdir(parents=True, exist_ok=True)
with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true") as response:
    metadata = json.load(response)
assert metadata["sha"] == revision
files = [f for f in metadata["siblings"] if
         f["rfilename"].endswith((".json", ".safetensors", ".txt", ".md"))]
size = sum(f.get("size", 0) for f in files)
assert shutil.disk_usage(root).free > size + 5 * 1024**3, "Insufficient five-GiB reserve"
from huggingface_hub import snapshot_download
path = snapshot_download(repo_id=repo, revision=revision, local_dir=target,
                         allow_patterns=[f["rfilename"] for f in files], max_workers=1)
inventory = {}
for item in files:
    p = target / item["rfilename"]
    length = p.stat().st_size
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1(f"blob {length}\0".encode())
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            sha256.update(block)
            git_blob.update(block)
    sha = sha256.hexdigest()
    if item.get("lfs"):
        assert sha == item["lfs"]["sha256"], item["rfilename"]
    else:
        blob = git_blob.hexdigest()
        assert blob == item["blobId"], item["rfilename"]
    inventory[item["rfilename"]] = dict(sha256=sha, bytes=length)
assert inventory["model.safetensors"]["sha256"] == "86110f368236b53cf4c2336f991a85703b17bcc60bb75f292b4002ec0219f071"
(out / "model-inventory.json").write_text(json.dumps(dict(repo=repo, revision=revision, files=inventory), indent=2)+"\n")
print(json.dumps(dict(snapshot=str(target), total_bytes=size, files=len(files),
                     free_disk_bytes=shutil.disk_usage(root).free), indent=2))
