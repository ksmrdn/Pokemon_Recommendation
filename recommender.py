"""Content-based Pokemon recommender (v2).

Shared by recommender_v2.ipynb (evaluation) and app_pokemon.py (Flask app).

Ranking, in order:
1. Primary match: how many of Type 1, Generation and Legendary status agree
   (the same three features v1 used; v1's cosine score is this count / 3).
2. Tie-break 1: the two Pokemon share at least one type across Type 1 and Type 2.
3. Tie-break 2: closest base stats (Euclidean distance on standardized
   HP, Attack, Defense, Sp. Atk, Sp. Def, Speed).
Rows in the query's evolution family (its own Mega and alternate forms, earlier and
later stages) are excluded, and at most one form per Pokedex number is returned.
The family is shown separately: Recommender.family() returns it stage by stage.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
STATS = ["HP", "Attack", "Defense", "Sp. Atk", "Sp. Def", "Speed"]
FORM_RE = re.compile(r"^([A-Z][^ ]*?[a-z])([A-Z].*)$")
ARTWORK = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"


def display_name(raw: str) -> tuple[str, str]:
    """'VenusaurMega Venusaur' -> ('Mega Venusaur', 'Venusaur').
    'DeoxysAttack Forme' -> ('Deoxys (Attack Forme)', 'Deoxys')."""
    m = FORM_RE.match(raw) or re.match(r"^([A-Z][a-z]+)(\d+% Forme)$", raw)
    if not m:
        return raw, raw
    species, form = m.group(1), m.group(2)
    if species in form:
        return form, species
    return f"{species} ({form})", species


def norm(text: str) -> str:
    """Lowercase and keep letters/digits only: 'Mr. Mime' -> 'mrmime'."""
    text = text.lower().replace("♀", "f").replace("♂", "m")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text)


DATA = BASE / "data" / "pokemon_gen1_9.csv"   # Gen 1 to 9, built by scripts/build_dataset.py
LEGACY = BASE / "Pokemon.csv"                  # original 800-row Gen 1 to 6 dataset (v1)


def load(csv_path: Path | None = None) -> pd.DataFrame:
    """Load the Gen 1-9 data (default) or the legacy Pokemon.csv, with the same columns:
    dex, Name, display, species, Type 1/2, stats, Generation, Legendary, sprite_id, artwork."""
    path = csv_path or DATA
    df = pd.read_csv(path, keep_default_na=False, na_values=[""])
    df = df.rename(columns={"#": "dex"})
    df["Type 2"] = df["Type 2"].fillna("")
    df["Legendary"] = df["Legendary"].astype(bool)
    if "pokeapi_id" in df.columns:
        df["display"] = df["Name"]
        df["sprite_id"] = df["pokeapi_id"].astype(int)
    else:
        parsed = df["Name"].map(display_name)
        df["display"] = parsed.str[0]
        df["species"] = parsed.str[1]
        sprites = pd.read_csv(BASE / "data" / "sprite_ids.csv")
        df["sprite_id"] = df["Name"].map(dict(zip(sprites["Name"], sprites["sprite_id"]))).fillna(df["dex"]).astype(int)
        evo = pd.read_csv(DATA).drop_duplicates("#").set_index("#")
        df["evolution_chain_id"] = df["dex"].map(evo["evolution_chain_id"])
        df["evolves_from"] = df["dex"].map(evo["evolves_from"])
    df["status"] = np.where(df["Legendary"], "Legendary", "Not legendary")
    df["artwork"] = df["sprite_id"].map(ARTWORK.format)
    return df


@dataclass
class Match:
    idx: int
    primary: int            # 0..3 features in common
    shared_type: bool
    stat_distance: float


class Recommender:
    def __init__(self, df: pd.DataFrame, exclude_family: bool = True):
        self.df = df.reset_index(drop=True)
        d = self.df
        self.exclude_family = exclude_family
        self.chain = d["evolution_chain_id"].to_numpy()
        self.base_row = {dx: i for i, dx in reversed(list(enumerate(d["dex"])))}   # first row per dex
        prev = {int(dx): int(f) for dx, f in zip(d["dex"], d["evolves_from"]) if pd.notna(f)}
        def stage(dx):
            n = 0
            while dx in prev:
                dx, n = prev[dx], n + 1
            return n
        self.stage = {int(dx): stage(int(dx)) for dx in d["dex"].unique()}
        self.t1 = d["Type 1"].to_numpy()
        self.gen = d["Generation"].to_numpy()
        self.leg = d["Legendary"].to_numpy()
        self.dex = d["dex"].to_numpy()
        self.types = [{a, b} - {""} for a, b in zip(d["Type 1"], d["Type 2"])]
        z = d[STATS].to_numpy(float)
        self.z = (z - z.mean(0)) / z.std(0)
        # search index: normalized key -> row. Display name wins over raw name;
        # a bare species name points at the first (base) row of that species.
        self.index: dict[str, int] = {}
        for col in ["display", "Name", "species"]:
            for i, v in enumerate(d[col]):
                self.index.setdefault(norm(v), i)
        self.keys = list(self.index)

    # -- search ---------------------------------------------------------
    def find(self, query: str) -> int | None:
        return self.index.get(norm(query or ""))

    def suggest(self, query: str, n: int = 6) -> list[int]:
        key = norm(query or "")
        if not key:
            return []
        hits = [self.index[k] for k in self.keys if k.startswith(key)]
        hits += [self.index[k] for k in difflib.get_close_matches(key, self.keys, n=n * 2, cutoff=0.6)]
        out = []
        for i in hits:
            if i not in out:
                out.append(i)
        return out[:n]

    # -- ranking --------------------------------------------------------
    def rank(self, i: int) -> list[Match]:
        primary = (self.t1 == self.t1[i]).astype(int) + (self.gen == self.gen[i]) + (self.leg == self.leg[i])
        dist = np.sqrt(((self.z - self.z[i]) ** 2).sum(1))
        shared = np.array([bool(self.types[i] & t) for t in self.types])
        order = np.lexsort((dist, -shared.astype(int), -primary))
        out, seen = [], {self.dex[i]}
        for j in order:
            if self.dex[j] in seen or (self.exclude_family and self.chain[j] == self.chain[i]):
                continue
            seen.add(self.dex[j])
            out.append(Match(int(j), int(primary[j]), bool(shared[j]), float(dist[j])))
        return out

    def recommend(self, i: int, k: int = 6) -> list[Match]:
        return self.rank(i)[:k]

    def family(self, i: int) -> list[list[int]]:
        """The query's evolution family as stages (base row of each species),
        e.g. Eevee -> [[Eevee], [Vaporeon, Jolteon, ... Sylveon]]. [[i's species]] if it does not evolve."""
        dexes = sorted({int(x) for x in self.dex[self.chain == self.chain[i]]})
        stages: dict[int, list[int]] = {}
        for dx in dexes:
            stages.setdefault(self.stage[dx], []).append(self.base_row[dx])
        return [stages[k] for k in sorted(stages)]


def recommend_v1(df: pd.DataFrame, k: int = 6) -> np.ndarray:
    """Reproduce the original app: cosine on 'Type 1,Generation,Legendary' tokens,
    stable sort by score (ties keep Pokedex order), skip the query row, take k."""
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    leg = df["Legendary"].map({True: "Legend", False: "Not Legend"})
    compare = df["Type 1"] + "," + df["Generation"].astype(str) + "," + leg
    cv = CountVectorizer(tokenizer=lambda a: a.split(","), token_pattern=None)
    cs = cosine_similarity(cv.fit_transform(compare))
    out = np.empty((len(df), k), dtype=int)
    for i in range(len(df)):
        ranked = sorted(enumerate(cs[i]), key=lambda x: x[1], reverse=True)
        out[i] = [j for j, _ in ranked if j != i][:k]
    return out
