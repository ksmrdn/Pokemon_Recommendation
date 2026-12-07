"""Map every row of Pokemon.csv to a PokeAPI pokemon id, so Mega and alternate
forms get their own artwork. Base rows use their Pokedex number; form rows are
looked up once on PokeAPI and cached in data/sprite_ids.csv.

Run: python scripts/build_sprite_ids.py
"""
import csv, json, re, time, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORM_RE = re.compile(r"^([A-Z][^ ]*?[a-z])([A-Z].*)$")
DROP = {"forme", "cloak", "mode", "size"}


def lookup(slug):
    req = urllib.request.Request(f"https://pokeapi.co/api/v2/pokemon/{slug}",
                                 headers={"User-Agent": "portfolio-recommender/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)["id"]
    except urllib.error.HTTPError:
        return None


def main():
    rows = list(csv.DictReader(open(ROOT / "Pokemon.csv", encoding="utf-8")))
    seen, out = set(), []
    for r in rows:
        num, name = int(r["#"]), r["Name"]
        m = FORM_RE.match(name)
        if num not in seen and not m:
            out.append((name, num, "base")); seen.add(num); continue
        seen.add(num)
        if not m:
            out.append((name, num, "base")); continue
        species, form = m.group(1), m.group(2)
        words = [w for w in form.lower().replace(".", "").split() if w not in DROP and w != species.lower()]
        sp = species.lower()
        sid, how = None, "fallback"
        for slug in [f"{sp}-{'-'.join(words)}", sp]:
            sid = lookup(slug)
            time.sleep(0.7)  # stay well under PokeAPI's 100 requests/minute
            if sid:
                how = slug; break
        out.append((name, sid or num, how))
        print(f"{name:32s} -> {sid or num} ({how})")
    with open(ROOT / "data" / "sprite_ids.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["Name", "sprite_id", "source"]); w.writerows(out)


if __name__ == "__main__":
    main()
