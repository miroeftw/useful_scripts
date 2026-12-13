"""Every figure of the MDTT 2027 paper, from a rebuild folder's files (no database): LaTeX rows for Tables 1-3 and
the figures quoted in the text, each with the file it comes from.

Usage, from the TOM root: python paper_figures.py [data/rebuild/<RUN>]  (default: the newest rebuild)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

SOURCES = ["termium", "ols", "iate", "gdt", "agrovoc", "termdat", "franceterme", "eurovoc", "gemet"]  # Table 1 order
NAMES = {"termium": r"TERMIUM Plus \cite{termium}", "ols": r"OLS4 (221 ontologies) \cite{mclaughlin2025ols4}",
         "iate": r"IATE \cite{iate,zorrilla2019iate}", "gdt": r"Grand dictionnaire terminologique (GDT) \cite{gdt}",
         "agrovoc": r"AGROVOC \cite{caracciolo2013agrovoc}", "termdat": r"TERMDAT \cite{termdat}",
         "franceterme": r"FranceTerme \cite{franceterme}", "eurovoc": r"EuroVoc \cite{eurovoc}",
         "gemet": r"GEMET \cite{gemet}"}
# Table 2 rows: rule IDs recorded on edges (raw_type without the language) summed into one row
RULE_ROWS = {"R-I4": ["R-I4"], "R-I5a": ["R-I5a"], "R-I5b": ["R-I5b"], "R-I5c": ["R-I5c"],
             "R-I6": ["R-I6-agent", "R-I6-instrument", "R-I6-location", "R-I6-process"], "R-I7": ["R-I7"],
             "R-H1": ["R-H1"], "R-E1--4": ["R-E1", "R-E2", "R-E2s"]}
MIN_N = 50  # a sub-rule with fewer scored edges is left out of a range (R-I6-location: 28 on OLS, 7 on JDM)
SEMANTIC_ORDER = ["causal", "temporal", "instrument_function", "spatial", "material_product", "producer_product",
                  "agent_instrument", "action_agent", "sender_object", "partitive", "container_content"]
ANSI = re.compile(r"\x1b\[[0-9;]*m")


# (EN, FR) definition fields that hold no definition ("---", "No definition needed"): tom.model.quality.is_placeholder
PLACEHOLDERS = {"iate": (427, 167), "ols": (90, 2), "gemet": (3, 0)}


def n(x: int) -> str:
    return f"{x:,}".replace(",", r"\,")


def counters(path: Path) -> Counter:
    """The `  name   count` lines a tom command prints at the end."""
    c = Counter()
    for line in ANSI.sub("", path.read_text()).splitlines():
        if m := re.match(r"\s+(\S+)\s+(\d+)$", line):
            c[m[1]] += int(m[2])
    return c


def rules_run(run: Path, source: str) -> str:
    return re.search(r"rules-\d{8}T\d{6}Z", ANSI.sub("", (run / f"logs/relate-{source}.log").read_text())).group()


def table1(run: Path) -> None:
    live = json.loads((run / "figures/live_counts.json").read_text())
    print("% Table 1 (tab:sources, tab:sources-full): figures/live_counts.json")
    tot = Counter()
    for s in SOURCES:
        c = live[s]
        if s == "iate":
            c["concepts"] -= 2186  # no English or French term, only "la", "mul" or "zxx"
        en, fr = PLACEHOLDERS.get(s, (0, 0))
        c["defs_en"], c["defs_fr"] = c["defs_en"] - en, c["defs_fr"] - fr
        tot.update(concepts=c["concepts"], en=c["defs_en"], fr=c["defs_fr"])
        print(f"    {NAMES[s]} & {n(c['concepts'])} & {n(c['defs_en'])} & {n(c['defs_fr'])} \\\\")
    print(f"    Total & {n(tot['concepts'])} & {n(tot['en'])} & {n(tot['fr'])} \\\\\n")


def ols_scores(run: Path) -> dict[str, tuple[int, float, float]]:
    out = {}
    for line in (run / "figures/eval-rules-ols.log").read_text().splitlines():
        if m := re.match(r"\s+en:(\S+)\s+pred=(\d+).*\sprecision=([\d.]+)\s+ancestor_precision=([\d.]+)", line):
            out[m[1]] = (int(m[2]), float(m[3]), float(m[4]))
    return out


def jdm_scores(path: Path) -> dict[str, tuple[int, float]]:
    out = {}
    for line in path.read_text().splitlines():
        if (m := re.match(r"\s+(R-\S+)\s+(\d+)\s+\S+\s+([\d.]+)", line)):
            out[m[1]] = (int(m[2]), float(m[3]))
    return out


def span(vals: list[float]) -> str:
    lo, hi = min(vals), max(vals)
    return f"{lo:.2f}" if lo == hi else f"{lo:.2f}--{hi:.2f}"


def table2(run: Path) -> None:
    tom = Path.cwd()
    edges = Counter()
    for s in SOURCES:
        for line in open(tom / f"data/relations/{rules_run(run, s)}/edges.jsonl"):
            lang, rule = json.loads(line)["raw_type"].split(":", 1)
            edges[lang, rule] += 1
    ols, jdm, jdm_t = ols_scores(run), jdm_scores(run / "figures/eval-jdm-gdt.log"), \
        jdm_scores(run / "figures/eval-jdm-termium.log")
    print("% Table 2 (tab:rules): edges = data/relations/<rules run>/edges.jsonl of the nine sources;"
          f" OLS = figures/eval-rules-ols.log (EN, exact / ancestor); JDM = figures/eval-jdm-gdt.log (FR, supported;"
          f" R-E1 from eval-jdm-termium.log); ranges over sub-rules with >= {MIN_N} scored edges")
    for row, ids in RULE_ROWS.items():
        en, fr = sum(edges["EN", i] for i in ids), sum(edges["FR", i] for i in ids)
        o = [ols[i] for i in ids if i in ols and ols[i][0] >= MIN_N]
        o_txt = f"{span([x[1] for x in o])} / {span([x[2] for x in o])}" if o else "--"
        j = [(jdm.get(i) or jdm_t.get(i)) for i in ids]
        j = [x for x in j if x and x[0] >= MIN_N]
        j_txt = span([x[1] for x in j]) if j else "--"
        left_out = [i for i in ids if (i in ols and ols[i][0] < MIN_N) or (i in jdm and jdm[i][0] < MIN_N)]
        note = f"  % left out of the ranges: {', '.join(left_out)}" if left_out and len(ids) > 1 else ""
        print(f"    {row} & {n(en)} & {n(fr)} & {o_txt} & {j_txt}{note}")
    print()


def table3(run: Path) -> None:
    c = Counter()
    for s in SOURCES:
        c.update(counters(run / f"logs/semantic-{s}.log"))
    print("% Table 3 (tab:semantic): logs/semantic-<source>.log (S-A1 edges per relation)")
    te = tf = 0
    for t in SEMANTIC_ORDER:
        en, fr = c[f"en:S-A1:{t}"], c[f"fr:S-A1:{t}"]
        te, tf = te + en, tf + fr
        print(f"    {t} & {n(en)} & {n(fr)} \\\\")
    print(f"    Total & {n(te)} & {n(tf)} \\\\\n")
    return c


def text(run: Path, sem: Counter) -> None:
    r = Counter()
    for s in SOURCES:
        for k, v in counters(run / f"logs/relate-{s}.log").items():
            r[k.split(":", 1)[1] if k.startswith(f"{s}:") else k] += v
    print("% Text, rule-based extraction: logs/relate-<source>.log")
    r["concepts_with_definitions"] -= 780  # IATE concepts whose only definitions are labelled "mul" or "la"
    r["concepts_with_definitions"] -= 557  # concepts with placeholders only
    r["concepts_with_edge"] -= 200  # those whose only edges were read from a placeholder ("1" in "1.No definition")
    print(f"  concepts with a definition given a relation: {r['concepts_with_edge']:,} / "
          f"{r['concepts_with_definitions']:,} = {r['concepts_with_edge'] / r['concepts_with_definitions']:.1%}")
    print(f"  candidate concepts: {r['candidates']:,}")
    ols = (run / "figures/eval-rules-ols.log").read_text()
    print("  OLS (figures/eval-rules-ols.log):", re.search(r"\[en\].*", ols).group())
    print("\n% Text, syntactic analysis: logs/semantic-<source>.log, figures/eval-semantic-doid.log")
    for lg in ("en", "fr"):
        ch, ty = sem[f"{lg}:characteristics"], sem[f"{lg}:typed"]
        ag, dis = sem[f"{lg}:genus-agree"], sem[f"{lg}:genus-disagree"]
        print(f"  {lg}: characteristics {ch:,}, typed {ty:,} ({ty / ch:.1%}), S-G edges {sem[f'{lg}:S-G:generic']:,},"
              f" genus agrees {ag / (ag + dis):.1%}, plain associations (S-A2) {sem[f'{lg}:S-A2:associative']:,}")
    print(f"  candidate concepts (semantic): {sem['candidates']:,}")
    print("  DOID:", " | ".join(line.strip() for line in
                                (run / "figures/eval-semantic-doid.log").read_text().splitlines()[1:4]))


JDM_COLS = ["edges", "coverage", "supported", "confirmed", "ancestor", "reversed", "refuted", "sibling", "unrelated"]
OUTCOME_ORDER = ["R-H1", "R-I6-agent", "R-I6-process", "R-I6-instrument", "R-I8-top", "R-I5a", "R-I4", "R-I5b",
                 "R-I5c", "R-E1"]  # top to bottom


def jdm_outcomes(path: Path) -> dict[str, dict[str, float]]:
    out = {}
    for line in path.read_text().splitlines():
        if (m := re.match(r"\s+(R-\S+)\s+([\d.\s]+)$", line)) and len(m[2].split()) == len(JDM_COLS):
            out[m[1]] = dict(zip(JDM_COLS, map(float, m[2].split())))
    return out


def _axis(rows: list[tuple[str, int, list[float]]], series: list[tuple[str, str]], title: str) -> str:
    """One stacked horizontal bar per rule (shares in %), first row on top."""
    k = len(rows)
    labels = ",".join(f"{{{r} ({n(c)})}}" for r, c, _ in reversed(rows))
    lines = [r"  \begin{tikzpicture}", r"    \begin{axis}[",
             f"      xbar stacked, width=0.82\\linewidth, height={0.55 * k + 1.2:.1f}cm, bar width=7pt,",
             r"      xmin=0, xmax=100, xtick={0,20,40,60,80,100}, xlabel={share of the edges scored (\%)},",
             f"      ytick={{1,...,{k}}}, yticklabels={{{labels}}}, ymin=0.4, ymax={k + 0.6},",
             r"      axis x line*=bottom, axis y line*=left, tick label style={font=\footnotesize},",
             r"      label style={font=\footnotesize}, title style={font=\small}, title={" + title + "},",
             r"      legend style={at={(0.5,-0.32)}, anchor=north, legend columns=-1, draw=none, font=\footnotesize},",
             r"      every axis plot/.append style={draw=white, line width=0.5pt},", r"    ]"]
    for i, (colour, name) in enumerate(series):
        pts = " ".join(f"({v[i] * 100:.1f},{k - j})" for j, (_, _, v) in enumerate(rows))
        lines.append(f"    \\addplot[fill={colour}] coordinates {{{pts}}};")
    lines += [f"    \\legend{{{','.join(name for _, name in series)}}}", r"    \end{axis}", r"  \end{tikzpicture}"]
    return "\n".join(lines)


def figure_rules(run: Path) -> None:
    """Figure fig:rules: what each rule's edges turn out to be. (a) French, JeuxDeMots on the GDT (R-E1 on TERMIUM
    Plus, the GDT has none), shares of the covered edges; (b) English, OLS is_a, shares of the scored edges. A rule
    is shown when >= MIN_N of its edges are scored."""
    jdm, jdm_t = jdm_outcomes(run / "figures/eval-jdm-gdt.log"), jdm_outcomes(run / "figures/eval-jdm-termium.log")
    ols = {}
    for line in (run / "figures/eval-rules-ols.log").read_text().splitlines():
        if m := re.match(r"\s+en:(\S+)\s+pred=(\d+)\s+correct=(\d+)\s+ancestor_correct=(\d+)", line):
            ols[m[1]] = tuple(map(int, m.group(2, 3, 4)))
    fr = []
    for r in OUTCOME_ORDER:
        d = jdm.get(r) or (jdm_t.get(r) if r == "R-E1" else None)
        if d and round(d["edges"] * d["coverage"]) >= MIN_N:
            fr.append((r.replace("-top", ""), round(d["edges"] * d["coverage"]),
                       [d["confirmed"], d["ancestor"], d["sibling"], d["reversed"], d["unrelated"] + d["refuted"]]))
    en = []
    for r in OUTCOME_ORDER:
        if r in ols and ols[r][0] >= MIN_N:
            p, c, a = ols[r]
            en.append((r.replace("-top", ""), p, [c / p, (a - c) / p, 1 - a / p]))
    print("% Figure fig:rules: figures/eval-jdm-gdt.log (R-E1: eval-jdm-termium.log), eval-rules-ols.log;"
          " counts = edges scored")
    print(_axis(fr, [("okgenus", "confirmed"), ("okancestor", "ancestor"), ("sibling", "sibling"),
                     ("reversed", "reversed"), ("unrelated", "unrelated")],
                "(a) French: GDT edges against JeuxDeMots"))
    print(r"  \\[1ex]")
    print(_axis(en, [("okgenus", "stated parent"), ("okancestor", "ancestor"), ("wrong", "neither")],
                "(b) English: OLS edges against the ontologies' \\emph{is\\_a}"))
    print()


def main() -> None:
    runs = sorted(p for p in Path("data/rebuild").iterdir() if (p / "figures").is_dir())
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else runs[-1]
    print(f"% {run}\n")
    table1(run)
    table2(run)
    figure_rules(run)
    text(run, table3(run))


if __name__ == "__main__":
    main()
