"""Build data/pokemon_gen1_9.csv (every Pokemon and form, Gen 1 to 9) from the
CSV tables PokeAPI itself is built from (github.com/PokeAPI/pokeapi, data/v2/csv).

Run: python scripts/build_dataset.py [folder with the downloaded tables]
Without a folder it downloads the tables into data/pokeapi_raw/ first.

Rules
- One row per PokeAPI "pokemon" entry: base Pokemon, Megas, regional and other forms.
- Rows that repeat another row of the same species with identical types and
  base stats (Gigantamax, Pikachu caps, totems, cosmetic patterns) are dropped:
  to this recommender they are the same Pokemon twice.
- Legendary = PokeAPI is_legendary or is_mythical. Pokemon.csv was inconsistent here
  (Deoxys and Jirachi marked legendary, Mew, Celebi, Manaphy and 5 others not);
  PokeAPI's two flags give one rule for all nine generations.
- Generation = the species' generation, so Mega Venusaur and Alolan Raichu are Gen 1,
  as in Pokemon.csv.
- evolution_chain_id and evolves_from (Pokedex number of the previous stage, empty for
  the first stage) come from pokemon_species; every form shares its species' values.
"""
import sys
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/{}.csv"
TABLES = ["pokemon", "pokemon_stats", "pokemon_types", "pokemon_species", "pokemon_forms",
          "pokemon_form_names", "pokemon_species_names", "types"]
ENGLISH = 9
STAT_COLS = {1: "HP", 2: "Attack", 3: "Defense", 4: "Sp. Atk", 5: "Sp. Def", 6: "Speed"}


def tables(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        f = folder / f"{t}.csv"
        if not f.exists():
            req = urllib.request.Request(SRC.format(t), headers={"User-Agent": "portfolio-recommender/1.0"})
            f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return {t: pd.read_csv(folder / f"{t}.csv", keep_default_na=False, na_values=[""]) for t in TABLES}


def build(T):
    pk, sp = T["pokemon"], T["pokemon_species"].set_index("id")
    stats = T["pokemon_stats"].pivot(index="pokemon_id", columns="stat_id", values="base_stat").rename(columns=STAT_COLS)
    tname = T["types"].set_index("id")["identifier"].str.capitalize()
    ty = T["pokemon_types"].assign(t=lambda d: d.type_id.map(tname)).pivot(index="pokemon_id", columns="slot", values="t")
    sname = T["pokemon_species_names"].query("local_language_id == @ENGLISH").set_index("pokemon_species_id")["name"]
    fo = T["pokemon_forms"].query("is_default == 1").set_index("pokemon_id")["id"]
    fn = T["pokemon_form_names"].query("local_language_id == @ENGLISH").set_index("pokemon_form_id")

    rows = []
    for _, p in pk.iterrows():
        species = sname[p.species_id]
        name = species
        if not p.is_default:
            fid = fo.get(p.id)
            if fid in fn.index:
                r = fn.loc[fid]
                if isinstance(r.pokemon_name, str) and r.pokemon_name:
                    name = r.pokemon_name
                elif isinstance(r.form_name, str) and r.form_name:
                    name = f"{species} ({r.form_name})"
            if name == species:
                name = f"{species} ({p.identifier.split('-', 1)[-1].replace('-', ' ').title()})"
        s = sp.loc[p.species_id]
        rows.append({
            "#": p.species_id, "Name": name, "species": species,
            "Type 1": ty.loc[p.id, 1], "Type 2": ty.loc[p.id].get(2) if 2 in ty.columns else None,
            **{c: int(stats.loc[p.id, c]) for c in STAT_COLS.values()},
            "Generation": int(s.generation_id), "Legendary": bool(s.is_legendary or s.is_mythical),
            "Mythical": bool(s.is_mythical),
            "evolution_chain_id": int(s.evolution_chain_id),
            "evolves_from": int(s.evolves_from_species_id) if pd.notna(s.evolves_from_species_id) else None,
            "is_default": bool(p.is_default), "pokeapi_id": int(p.id),
        })
    df = pd.DataFrame(rows)
    df["Type 2"] = df["Type 2"].where(df["Type 2"].notna(), "")
    df["Total"] = df[list(STAT_COLS.values())].sum(1)
    key = ["#", "Type 1", "Type 2", *STAT_COLS.values()]
    dup = df.sort_values(["#", "is_default"], ascending=[True, False]).duplicated(key)
    dropped = df.loc[dup.sort_index()]
    df = df.loc[~dup.sort_index()].sort_values(["#", "is_default", "pokeapi_id"], ascending=[True, False, True])
    cols = ["#", "Name", "species", "Type 1", "Type 2", "Total", *STAT_COLS.values(),
            "Generation", "Legendary", "Mythical", "evolution_chain_id", "evolves_from", "pokeapi_id"]
    df["evolves_from"] = df["evolves_from"].astype("Int64")
    return df[cols].reset_index(drop=True), dropped


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "pokeapi_raw"
    df, dropped = build(tables(folder))
    out = ROOT / "data" / "pokemon_gen1_9.csv"
    df.to_csv(out, index=False)
    print(f"{len(df)} rows ({df['#'].nunique()} species) -> {out}; dropped {len(dropped)} duplicates")
