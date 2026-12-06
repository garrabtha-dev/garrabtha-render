"""Generate price cards from data.

Usage: python3 tools/cards_from_data.py episodes/<slug>

Reads episodes/<slug>/cards.json and writes build/<id>_16x9.png and
build/<id>_9x16.png. Every number on a card comes from that JSON, so when a
retailer moves a price the fix is one number and one recompile, never redrawn
art. Each card carries the read time in its footer, because a price is a
snapshot and the card should say so.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textcard import compose_chart  # noqa: E402

SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: cards_from_data.py episodes/<slug>")
    ep = Path(sys.argv[1])
    spec = json.loads((ep / "cards.json").read_text(encoding="utf-8"))
    build = ep / "build"
    build.mkdir(parents=True, exist_ok=True)
    footer = spec.get("footer")
    made = []
    for card in spec["cards"]:
        for shape_name in card.get("shapes", list(SHAPES)):
            size = SHAPES[shape_name]
            out = build / f"{card['id']}_{shape_name}.png"
            compose_chart(card["series"], out, size=size,
                          title=card.get("title"), unit=card.get("unit"),
                          footer=card.get("footer", footer),
                          floor=card.get("floor"),
                          card_path=card.get("card_path"))
            made.append(str(out))
    print("\n".join(made))


if __name__ == "__main__":
    main()
