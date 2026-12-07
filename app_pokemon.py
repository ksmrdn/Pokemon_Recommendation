"""Pokemon Sticker Match: type a Pokemon you like, get six similar ones.

Ranking lives in recommender.py; evaluation in recommender_v2.ipynb.
Run:  python app_pokemon.py   then open http://127.0.0.1:4400
"""
import json
import random
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for

from recommender import STATS, Recommender, load

BASE = Path(__file__).resolve().parent
DF = load()
REC = Recommender(DF)
RESULTS = json.loads((BASE / "analysis" / "results_v2.json").read_text())
STAT_MAX = {s: int(DF[s].max()) for s in STATS}

app = Flask(__name__)
NAMES = sorted(DF["display"])


@app.context_processor
def all_names():
    return {"names": NAMES}


def card(i):
    r = DF.iloc[i]
    return {
        "idx": int(i),
        "name": r["display"],
        "dex": int(r["dex"]),
        "types": [t for t in (r["Type 1"], r["Type 2"]) if t],
        "gen": int(r["Generation"]),
        "legendary": bool(r["Legendary"]),
        "mythical": bool(r.get("Mythical", False)),
        "artwork": r["artwork"],
        "total": int(r["Total"]),
        "stats": [{"label": s, "value": int(r[s]), "pct": round(100 * r[s] / STAT_MAX[s])} for s in STATS],
    }


def explain(q, m):
    a, b = DF.iloc[q], DF.iloc[m.idx]
    dots = [
        {"on": a["Type 1"] == b["Type 1"], "label": f"{b['Type 1']} type" if a["Type 1"] == b["Type 1"] else "different main type"},
        {"on": a["Generation"] == b["Generation"], "label": f"Gen {b['Generation']}" if a["Generation"] == b["Generation"] else "different generation"},
        {"on": a["Legendary"] == b["Legendary"], "label": "both legendary or mythical" if b["Legendary"] and a["Legendary"] else ("both non-legendary" if a["Legendary"] == b["Legendary"] else "legendary status differs")},
    ]
    return {**card(m.idx), "dots": dots, "score": m.primary, "shared_type": m.shared_type,
            "stat_close": m.stat_distance < 1.5}


@app.route("/")
def home():
    pick = random.randrange(len(DF))
    return render_template("home.html", pick=card(pick), results=RESULTS)


@app.route("/match")
def match():
    name = (request.args.get("name") or "").strip()
    if not name:
        return redirect(url_for("home"))
    i = REC.find(name)
    if i is None:
        sugg = [card(j) for j in REC.suggest(name)]
        return render_template("notfound.html", query=name, suggestions=sugg), 404
    recs = [explain(i, m) for m in REC.recommend(i)]
    family = [[card(j) for j in stage] for stage in REC.family(i)]
    return render_template("match.html", fav=card(i), recs=recs, family=family)


@app.route("/random")
def surprise():
    return redirect(url_for("match", name=DF["display"].iloc[random.randrange(len(DF))]))


@app.route("/hasil", methods=["GET", "POST"])
def legacy():
    """v1 URL: keep old links working."""
    return redirect(url_for("match", name=request.values.get("name", "")))


@app.errorhandler(404)
def not_found(_):
    return render_template("notfound.html", query="", suggestions=[]), 404


if __name__ == "__main__":
    app.run(debug=False, port=4400)
