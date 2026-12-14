"""Table tab:parsing: the syntactic analysis of DOID (EN) and the GDT (FR) with spaCy's small, large and transformer
models. Small and large are run here; the transformer figures come from the paper's own runs. The comparison runs are
moved out of data/relations, where they would pass for the newest ones. From the TOM repository: python parser_models.py
"""
import json
import shutil

from tom.config import load_config
from tom.relations import semantic
from tom.relations.evaluate import evaluate_semantic
from tom.relations.extract import latest_relations, live_entries, normalized_runs

MODELS = {"small": {"en": "en_core_web_sm", "fr": "fr_core_news_sm"},
          "large": {"en": "en_core_web_lg", "fr": "fr_core_news_lg"}}
cfg = load_config()
out = cfg.data_dir_path / "parser-compare"
out.mkdir(exist_ok=True)
runs = {("transformer", "doid"): latest_relations(cfg, "semantic", source="ols"),
        ("transformer", "gdt"): latest_relations(cfg, "semantic", source="gdt")}
for size, models in MODELS.items():
    for name, source, scope, lang in (("doid", "ols", "doid", "en"), ("gdt", "gdt", None, "fr")):
        dest = out / f"{semantic.SEMANTIC_VERSION}-{name}-{size}"
        if not dest.exists():
            shutil.move(semantic.run(cfg, source, [lang], scope=scope, models=models), dest)
        runs[(size, name)] = dest

raw = sorted((cfg.raw_dir / "ols").glob("*/doid/en"))[-1]
doid = [e for e in live_entries(normalized_runs(cfg, ["ols"])["ols"]) if e.scope == "doid"]
table = {}
for (size, name), d in runs.items():
    m = json.loads((d / "summary.json").read_text())
    row = {"run": d.name, "version": m["params"]["semantic_version"], "models": m["params"]["models"]}
    if name == "doid":
        r = evaluate_semantic(sorted(raw.glob("classes-*.json")), doid, d)
        c = r["counts"]
        row |= {"written": c["written"], "found": r["recall"], "symptoms": r["by_property"]["RO_0002452"],
                "type_right": [c["type_right"], c["typed_found"], r["type_accuracy"]]}
    else:
        s = m["stats"]
        agree, disagree = s["fr:genus-agree"], s["fr:genus-disagree"]
        row |= {"definitions": s["fr:definitions"], "no_genus": [s["fr:no-genus"], s["fr:no-genus"] / s["fr:definitions"]],
                "genus_agrees": agree / (agree + disagree), "typed": s["fr:typed"]}
    table[f"{name}:{size}"] = row
    print(name, size, json.dumps(row))
(out / "table.json").write_text(json.dumps(table, indent=1))
