"""Generate the GitHub Pages asset from the same crate as the native library."""
import gzip
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
target = "wasm32-unknown-unknown"
subprocess.run(["cargo","build","--release","--locked","--target",target],cwd=root,check=True)
binary=(root / "target" / target / "release" / "pasteark_core.wasm").read_bytes()
(root / "bindings" / "wasm" / "pasteark.wasm.gz").write_bytes(gzip.compress(binary,compresslevel=9,mtime=0))

