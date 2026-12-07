# Pokémon Sticker Match

A content-based recommender for every Pokémon from Gen 1 to Gen 9 (1,025 species plus 220 Mega, regional and other forms), served as a small Flask app. Type a Pokémon you like and see its evolution family, then six similar Pokémon from other families, each with a short reason for the match.

<p align="center">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/7.png" width="120" alt="Squirtle">
  &nbsp;→&nbsp;
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/86.png" width="80" alt="Seel">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/54.png" width="80" alt="Psyduck">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/118.png" width="80" alt="Goldeen">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/120.png" width="80" alt="Staryu">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/116.png" width="80" alt="Horsea">
  <img src="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/72.png" width="80" alt="Tentacool">
</p>
<p align="center"><sub>Squirtle's six matches in v2: all Water type, Gen 1, non-legendary, ordered by how close their base stats are. Wartortle and Blastoise appear in the family row instead.</sub></p>

**Headline:** on the same 1,245 Pokémon, v2 recommends 93.2% of the catalogue at least once (v1 ranking: 72.8%), never spends a match on the Pokémon's own evolutions, Megas or forms (v1: 746 pages), and finds every name however it is typed (v1: 991 of 1,245).

![home](./images/app_home.png)

## How it works

Each Pokémon is described by three features: main type (`Type 1`), generation and legendary status. Two Pokémon that agree on all three are a full match.

The catch: three features give only four possible similarity scores (0, 1/3, 2/3, 1). A typical Pokémon has 8 full matches (median; range 0 to 31), so v1's "top 6" was mostly decided by row order in the data file. v2 keeps the same three features and adds two tie-breaks:

1. Number of matching features (type, generation, legendary), 0 to 3.
2. Shares any type, counting the second type too.
3. Closest base stats (HP, Attack, Defense, Sp. Atk, Sp. Def, Speed, standardized).

The Pokémon's evolution family (earlier and later stages, its Megas and forms) is left out of the six, and each species appears at most once. The family is shown in its own "Stage Evolution" row, stage by stage, so Eevee's page lists all eight evolutions.

Why a separate row: without it, whether a family member made the six depended on type. Dragonite got Dragonair and Dratini (two of six slots), Eevee got none of its eight evolutions because they all have other types. Most fans already know a Pokémon's evolutions, so the six slots go to Pokémon they may not have thought of; that is an assumption, not something measured, since there is no usage data.

![match page](./images/app_match.png)

## v1 vs v2

There are no user ratings in this dataset, so there is no ground truth for an accuracy score. The comparison uses what a user would notice. Both rankings run on the same 1,245 Pokémon, each one used as a query, from `recommender_v2.ipynb` (run 2026-12-07).

| | v1 | v2 |
|---|---:|---:|
| Names found when typed as shown | 991 / 1,245 | **1,245 / 1,245** |
| Pages with the query's own Mega or form in the six | 241 | **0** |
| Pages with two forms of the same species | 648 | **0** |
| Pages with the query's own evolution family in the six | 746 (1,401 slots) | **0** |
| Catalogue coverage (recommended at least once) | 906 (72.8%) | **1,160 (93.2%)** |
| Most times one Pokémon is recommended | 43 (Ekans) | **18** (Rainy Castform) |
| Pages where data-file order picks the 6th result | 1,168 | **8** |
| Mean stat distance to the query (lower = closer) | 2.80 | **2.17** |
| Share of results matching all 3 features | **81.6%** | 69.1% |

The last row is the trade-off. A Pokémon's own forms and evolutions usually match on all three features, so leaving them out means v2 falls back to 2-of-3 matches more often. Of the 12.5-point drop, 7.0 points come from the family rule: with only the own-forms rule, v2 scored 76.1% and 93.6% coverage. The notebook keeps that variant as a column so the cost stays visible.

The first version of this project used an 800-row dataset (Gen 1 to 6). On that data the result is the same: coverage 70.2% → 93.9%, own-form pages 104 → 0, own-family pages 475 → 0, searchable names 702 → 800. The notebook reruns both.

Example, Squirtle:

| v1 | Wartortle, Blastoise, Mega Blastoise, Psyduck, Golduck, Poliwag |
|---|---|
| **v2** | **Seel, Psyduck, Goldeen, Staryu, Horsea, Tentacool** (family row: Squirtle → Wartortle → Blastoise) |

v1 search used `name.capitalize()`, which lowercases everything after the first letter: "Mega Venusaur" becomes "Mega venusaur" and is not found. 254 names failed this way, including all 95 Mega and Primal forms, 56 regional forms (Alolan, Galarian, Hisuian, Paldean), Mr. Mime and Ho-Oh. v2 ignores case, accents and punctuation ("mr mime", "flabebe", "MEGA gengar") and suggests close names on a typo.

## The app

- Home: search with autocomplete, a random "sticker" to start from.
- Match page: the favourite's artwork and base stats, its evolution family stage by stage (or a note that it does not evolve), then six stickers with dots for each matching feature and a one-line reason. Every sticker links to its own page.
- Not-found page: up to six suggestions for misspelled names.
- Works on phones (single column, two stickers per row).

<p>
  <img src="./images/app_notfound.png" width="62%" alt="not found page">
  <img src="./images/app_mobile.png" width="30%" alt="mobile layout, Sprigatito from Gen 9">
</p>

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app_pokemon.py        # http://127.0.0.1:4400
```

Artwork loads from PokeAPI's GitHub sprite repository, so the app needs internet access to show images.

## Data

`data/pokemon_gen1_9.csv`: 1,245 rows, 1,025 species plus 220 form rows (95 of them Mega or Primal), 141 legendary or mythical rows. Built by `scripts/build_dataset.py` from the CSV tables PokeAPI itself is generated from ([PokeAPI/pokeapi](https://github.com/PokeAPI/pokeapi), `data/v2/csv`).

| Generation | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Species | 151 | 100 | 135 | 107 | 156 | 72 | 88 | 96 | 120 |
| Rows incl. forms | 210 | 115 | 167 | 129 | 181 | 99 | 104 | 108 | 132 |
| Legendary or mythical rows | 10 | 6 | 18 | 20 | 19 | 11 | 21 | 19 | 17 |

Build rules:
- Forms take their species' generation (Alolan Raichu and Mega Venusaur are Gen 1).
- 106 entries that repeat another row of the same species with identical types and base stats (Gigantamax, Pikachu caps, totems, cosmetic patterns) are dropped.
- `evolution_chain_id` and `evolves_from` come from `pokemon_species`: 540 families, 826 species that evolve or evolve from another, 199 that do not evolve. The largest family is Eevee's (9 species).
- Legendary = PokeAPI's `is_legendary` or `is_mythical`. The original `Pokemon.csv` marked Deoxys and Jirachi as legendary but not Mew, Celebi, Cresselia, Phione, Manaphy, Keldeo, Meloetta or Genesect; the PokeAPI flags apply one rule to all nine generations.
- Base stats follow current games: 27 Gen 1 to 6 species have a different stat total than in `Pokemon.csv` (e.g. Arbok 438 → 448).

Legendary and mythical Pokémon average a base-stat total of 618 vs 428 for the rest.

`Pokemon.csv` (800 rows, Gen 1 to 6) is the original dataset, kept so v1 can be reproduced as it shipped; `data/sprite_ids.csv` maps its form rows to artwork.

## Files

| Path | What |
|---|---|
| `recommender.py` | search, ranking, and a reproduction of v1 |
| `recommender_v2.ipynb` | data overview and v1 vs v2 comparison (Gen 1 to 9, and the original 800 rows) |
| `analysis/results_v2.json` | every number quoted above |
| `app_pokemon.py`, `templates/`, `static/` | Flask app |
| `data/pokemon_gen1_9.csv` | the dataset |
| `scripts/build_dataset.py` | rebuilds it from PokeAPI's source tables |
| `Pokemon.csv`, `data/sprite_ids.csv`, `scripts/build_sprite_ids.py` | original 800-row dataset and its artwork map |

## Limitations

- Similarity is from type, generation, legendary status and stats only. Two Pokémon a fan would call similar for design, lore or evolution line may not match, and there is no usage data to learn preferences from.
- Small pools fall back to 2-of-3 matches: Koraidon (Fighting, Gen 9, legendary) has no full match at all, so all six results share only two features.
- 85 Pokémon are never recommended, 74 of them Mega or other forms with extreme stats.
- Fewer full matches: 69.1% of results match on all three features, against 81.6% in v1. This is the cost of leaving out each Pokémon's own family.
- Branching families are shown by stage only: Wurmple's row puts Silcoon and Cascoon side by side at stage 2 without saying which one becomes Beautifly.
- The dataset is a snapshot of PokeAPI; new games need `scripts/build_dataset.py` to be run again.

---

Pokémon and Pokémon character names are trademarks of Nintendo, Creatures Inc. and Game Freak. Data and artwork from [PokeAPI](https://pokeapi.co/). Personal fan project, not affiliated with or endorsed by them.
