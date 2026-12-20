#!/usr/bin/env python3
"""A computed number needs its model, and the model has to recompute to it.

Main, 2026-12-20, after ez-149 shipped: the voice said the middle brackets were
1.47 and 1.94 while the description, the cards and the total (504.48) were built
on 1.73 and 2.14. Both rate facts carried a url, a read date and a quote - the
quote was just the wrong arithmetic - so check_sources passed. A URL and a quote
prove where a number was read; they do not prove it was computed right.

So every computed fact now declares its model: an expression over the episode's
own quoted facts. This tool evaluates it and compares. Two failures:

  * a computed-looking fact with no model      -> no way to check it, refuse
  * a model that does not recompute the value  -> the number is wrong, refuse

  python3 tools/check_derived.py --episode ez-149

A fact is "computed-looking" when its name starts with rate, bill, season or
monthly, or ends with _bill/_rate/_total/_season. Everything else is read
straight off a page and check_sources already covers it.
"""
import argparse
import ast
import json
import operator
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COMPUTED = re.compile(r"^(rate|bill|season|monthly|total)", re.I)
COMPUTED_TAIL = re.compile(r"_(bill|rate|total|season)$", re.I)

# arithmetic only: no names, no calls, no attributes
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def looks_computed(name):
    return bool(COMPUTED.match(name) or COMPUTED_TAIL.search(name))


def num(v):
    if isinstance(v, bool):
        raise ValueError("bool is not a number")
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    return float(s)


def evaluate(expr, facts):
    """Evaluate a derivation over the episode's facts, arithmetic only."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)):
                raise ValueError("only numbers are allowed")
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in facts:
                raise ValueError("unknown fact %r" % node.id)
            return num(facts[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in ("round", "abs") and len(node.args) == 1 and not node.keywords:
            return float(round(ev(node.args[0]))) if node.func.id == "round" else abs(ev(node.args[0]))
        raise ValueError("only + - * / over fact names are allowed")
    return ev(ast.parse(expr, mode="eval"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--tolerance", type=float, default=0.01,
                    help="absolute tolerance; it has to be smaller than the smallest gap that matters")
    a = ap.parse_args()

    pkg = ROOT / "episodes" / a.episode
    nar_p = pkg / "narration.json"
    if not nar_p.exists():
        print("no narration.json for %s: nothing computed to check" % a.episode)
        return 0

    nar = json.loads(nar_p.read_text(encoding="utf-8"))
    facts = nar.get("facts") or {}
    derived = nar.get("derivations") or {}

    used = set()
    for line in (nar.get("lines") or {}).values():
        used |= set(re.findall(r"fact\.(\w+)", line))

    problems = []
    for name in sorted(used):
        if name not in facts:
            problems.append("%s is spoken but has no value in facts" % name)
            continue
        if looks_computed(name) and name not in derived:
            problems.append("%s is a computed number with no model in derivations" % name)

    checked = 0
    for name, expr in sorted(derived.items()):
        if name not in facts:
            problems.append("derivation %r has no matching fact" % name)
            continue
        try:
            want = evaluate(expr, facts)
        except Exception as e:  # noqa: BLE001 - any bad expression is a refusal
            problems.append("%s: cannot evaluate %r (%s)" % (name, expr, e))
            continue
        try:
            got = num(facts[name])
        except Exception:
            problems.append("%s: value %r is not a number" % (name, facts[name]))
            continue
        checked += 1
        if abs(want - got) > a.tolerance:
            problems.append("%s says %s but %s recomputes to %s (off by %.2f)"
                            % (name, facts[name], expr, round(want, 2), abs(want - got)))

    if problems:
        for p in problems:
            print("FAIL %s: %s" % (a.episode, p))
        print("%d computed number(s) checked, %d problem(s)" % (checked, len(problems)))
        return 1

    print("ok %s: %d computed number(s), every model recomputes to its value" % (a.episode, checked))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
