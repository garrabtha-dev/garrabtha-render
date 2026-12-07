#!/usr/bin/env python3
"""Write the ten machine workflows from one template, so they cannot drift apart.

Ten machines is Marwan's number (2026-12-07: "اعمل مثلا ١٠ ماكينات يشتغلوا في توقيت
واحد"). Each file here is a real workflow: it can be dispatched on its own, it takes
every tenth topic of the day, and it runs the same gates before it renders anything.
Generated rather than hand-copied because ten copies of a gate chain is nine chances
for one of them to be missing a gate.

Usage:
  python3 tools/gen_machines.py
"""
import pathlib

MACHINES = 10
OUT = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows"

TEMPLATE = """name: machine-{n:02d}

# Machine {n:02d} of {total}: one of the ten parallel render lanes.
#
# Marwan's instruction, 2026-12-07: ten machines running at the same time, each
# taking a piece of the work. This lane takes the topics of the day whose global
# index % {total} == {idx}, so the ten lanes cover the day between them and no two
# render the same idea. The gates are identical in all ten: validate_repo,
# check_facts (amazon.eg and its tag), check_religious for سكينة, and check_distinct
# per channel. A lane that skips a gate is worse than a lane that does not exist.
#
# mode=plan runs the gates and prints the slice (cheap, no render).
# mode=render also dispatches render-episode for its packages, upload private with
# publish_at at the channel's own slot - never public from here.
on:
  workflow_dispatch:
    inputs:
      date:
        description: "Day to work (YYYY-MM-DD). Empty = today in Cairo."
        required: false
        default: ""
      mode:
        description: "plan = gates only, render = gates then dispatch the renders"
        type: choice
        options: [plan, render]
        default: plan

permissions:
  contents: read
  actions: write

concurrency:
  # One run per machine at a time. Different machines never share a group, which is
  # the whole point: {total} lanes, {total} concurrent runs.
  group: machine-{n:02d}
  cancel-in-progress: false

jobs:
  machine-{n:02d}:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Resolve the day
        id: day
        run: |
          set -euo pipefail
          d="${{{{ github.event.inputs.date }}}}"
          if [ -z "$d" ]; then d=$(TZ=Africa/Cairo date +%F); fi
          echo "date=$d" >> "$GITHUB_OUTPUT"
          echo "machine {n:02d} working $d in mode ${{{{ github.event.inputs.mode }}}}"

      - name: Take this machine's slice and run its gates
        env:
          GITHUB_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
          DATE: ${{{{ steps.day.outputs.date }}}}
          MODE: ${{{{ github.event.inputs.mode }}}}
        run: python3 tools/machine_slice.py --machine {n} --date "$DATE" --mode "$MODE"
"""


def main():
    for n in range(1, MACHINES + 1):
        text = TEMPLATE.format(n=n, idx=n - 1, total=MACHINES)
        (OUT / ("machine-%02d.yml" % n)).write_text(text, encoding="utf-8")
    print("wrote %d machine workflows into %s" % (MACHINES, OUT))


if __name__ == "__main__":
    main()
