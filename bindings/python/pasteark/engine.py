"""PasteArk native ONNX binding. Downloads only on explicit install."""
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen
from functools import lru_cache
from .native import invoke

DEFAULT = "astrlink-guard"
HOME = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")/"PasteArk"/"models"


def catalog():
    return {m["id"]: m for m in invoke(op="models")}


def directory(key):
    if key == DEFAULT and getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)/"astrlink-guard"
    if key == DEFAULT and os.getenv("PASTEARK_GUARD_DIR"):
        return Path(os.environ["PASTEARK_GUARD_DIR"])
    return HOME/key


def verify(path, digest):
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != digest:
            raise ValueError("Model checksum mismatch")


def install(key, dest=None, source=None):
    m = catalog()[key]
    folder = Path(dest) if dest else HOME/key
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for name, digest in m["files"].items():
            prefix = "onnx/" if key == "privacy-filter" and ".onnx" in name else m["prefix"]
            url = f'https://huggingface.co/{m["repo"]}/resolve/{m["revision"]}/{prefix}{name}'
            target = Path(tmp)/name
            if source:
                local = Path(source)/name
                if not local.exists():
                    local = Path(source)/prefix/name
                shutil.copyfile(local, target)
            else:
                with urlopen(url, timeout=120) as response, target.open("wb") as out:
                    shutil.copyfileobj(response, out, 1024*1024)
            verify(target, digest)
        for name in m["files"]:
            (Path(tmp)/name).replace(folder/name)
    runtime.cache_clear()


def remove(key):
    m = catalog()[key]
    runtime.cache_clear()
    for name in m["files"]:
        (HOME/key/name).unlink(missing_ok=True)


@lru_cache(maxsize=1)
def runtime(key):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    model = catalog()[key]
    root = directory(key)
    for name, digest in model["files"].items():
        verify(root/name, digest)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = min(4, os.cpu_count() or 1)
    opts.log_severity_level = 3
    tokenizer = Tokenizer.from_file(str(root/"tokenizer.json"))
    tokenizer.no_truncation()
    session = ort.InferenceSession(str(root/model["graph"]), sess_options=opts,
                                   providers=["CPUExecutionProvider"])
    return model, tokenizer, session


def detect(text, key=DEFAULT):
    import numpy as np
    m, tokenizer, session = runtime(key)
    enc = tokenizer.encode(text, add_special_tokens=False)
    ids, offsets = enc.ids, enc.offsets
    units = [0]
    for ch in text:
        units.append(units[-1]+(2 if ord(ch)>65535 else 1))
    spans = []
    pad = int(key == DEFAULT)
    for start in range(0, len(ids), m["stride"]):
        chunk = ids[start:start+m["window"]]
        batch = np.array([[0,*chunk,2] if pad else chunk],dtype=np.int64)
        feeds = {"input_ids":batch,"attention_mask":np.ones_like(batch),
                 "token_type_ids":np.zeros_like(batch)}
        logits = session.run(None,{i.name:feeds[i.name] for i in session.get_inputs()})[0]
        if logits.shape != (1,batch.size,len(m["labels"])) or not np.isfinite(logits).all():
            raise ValueError("Invalid model output")
        positions = [[units[a],units[b]] for a,b in offsets[start:start+len(chunk)]]
        spans.extend(invoke(op="decode",model=key,offsets=positions,
                            logits=logits[0,pad:pad+len(chunk)].flatten().tolist()))
        if start+len(chunk)>=len(ids):
            break
    return invoke(op="validate",text=text,spans=spans)


def process(text, key=DEFAULT, **opts):
    if key is not None:
        opts["modelHits"] = detect(text,key)
    return invoke(text=text, opts=opts)
