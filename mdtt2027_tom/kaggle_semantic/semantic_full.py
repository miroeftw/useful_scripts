# TOM syntactic analysis of every source with the transformer spaCy models, on a Kaggle T4 (paper appendix
# "Choosing the parsing models"). Inputs: TOM's code (dataset tom-src-<date>) and the normalized JSONL, one dataset per
# source (tom-normalized-<source>; a source that changes gets a new version of its own dataset, upload.sh). Output: one semantic run per source, gzipped, plus runs.json (seconds and
# exit code per source). Push: kaggle kernels push -p <this folder> (kernel-metadata.json names the datasets).
import gzip
import json
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path

INP, WORK = Path("/kaggle/input"), Path("/kaggle/working")
TOM, OUT = WORK / "tom", WORK / "out"
SOURCES = ["gemet", "eurovoc", "franceterme", "agrovoc", "termdat", "gdt", "iate", "ols", "termium"]
MODELS = ["--model", "en=en_core_web_trf", "--model", "fr=fr_dep_news_trf"]


def sh(*cmd, cwd=None) -> int:
    print("$", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(list(map(str, cmd)), cwd=cwd).returncode


sh("nvidia-smi")
OUT.mkdir(parents=True, exist_ok=True)
src = next(p for p in INP.rglob("pyproject.toml") if (p.parent / "tom" / "relations" / "semantic.py").exists()).parent
shutil.copytree(src, TOM, dirs_exist_ok=True)
norm = TOM / "data" / "normalized"
for p in INP.rglob("normalized"):  # Kaggle unpacks tar archives
    if p.is_dir():
        shutil.copytree(p, norm, dirs_exist_ok=True)
for p in INP.rglob("tom-normalized-*.tar*"):
    if p.is_file():
        with tarfile.open(p) as t:
            t.extractall(TOM / "data", filter="data")
for s in SOURCES:
    files = sorted((norm / s).glob("*.jsonl"))
    print(s, [(f.name, f.stat().st_size) for f in files], flush=True)
    assert files, f"no normalized run for {s}"

PIP = [sys.executable, "-m", "pip", "install", "-q"]
sh(*PIP, "-e", TOM)
sh(*PIP, "spacy-transformers")  # Kaggle's own CuPy (cupy-cuda13x): a second one breaks it
for m in ("en_core_web_trf", "fr_dep_news_trf"):
    sh(sys.executable, "-m", "spacy", "download", m)
if sh(sys.executable, "-c", "import spacy; assert spacy.require_gpu()") != 0:
    raise SystemExit("no GPU for spaCy: stopping")
sh(sys.executable, "-c", "from tom.relations.semantic import SEMANTIC_VERSION as v; print('semantic', v)", cwd=TOM)
sh(sys.executable, "-m", "pip", "list")

runs = {}
for s in SOURCES:
    t = time.time()
    before = set((TOM / "data" / "relations").glob("semantic-*")) if (TOM / "data" / "relations").exists() else set()
    code = sh(sys.executable, "-c", "import spacy; assert spacy.require_gpu(); from tom.cli import main; main()",
              "semantic", s, *MODELS, "--gpu", cwd=TOM)
    new = sorted(set((TOM / "data" / "relations").glob("semantic-*")) - before)
    runs[s] = {"exit": code, "seconds": round(time.time() - t), "run": new[-1].name if new else None}
    for d in new:  # gzip the run into the output as soon as it is done
        dest = OUT / d.name
        dest.mkdir(exist_ok=True)
        for f in d.iterdir():
            with open(f, "rb") as a, gzip.open(dest / (f.name + ".gz"), "wb", compresslevel=6) as b:
                shutil.copyfileobj(a, b)
        shutil.rmtree(d)
    print(json.dumps(runs[s]), flush=True)
    (OUT / "runs.json").write_text(json.dumps(runs, indent=1))
shutil.rmtree(TOM, ignore_errors=True)
for f in WORK.iterdir():
    if f.name != "out":
        f.unlink() if f.is_file() else shutil.rmtree(f, ignore_errors=True)
