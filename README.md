# Dead Reckoning — Random Loadout Roller

One-click random loadout generator for **[Dead Reckoning: The Long Drift](https://store.steampowered.com/app/4557340/)**.

It rolls a legal outfitting loadout (charter, research, crew, ship, optional burdens, livery), spends the full endowment point budget, respects cross-exclusions and research prerequisites, and appends a preset to the game’s saved loadouts file so you can **LOAD** it in-game.

Not affiliated with Selenodrome. You need your own copy of the game.

## Requirements

- Windows
- Python 3.10+ on `PATH`
- Dead Reckoning installed (for playing the loadout; the roller writes to Godot user data)

## Use

1. Double-click `Launch-Roller.cmd`
2. Tick or untick **Include burdens (random)**
3. Click **Generate loadout**
4. In-game: **SAVED LOADOUTS →** select the new `random_…` preset **→ LOAD**

If the list looks empty or stale, leave outfitting (or restart the game) and open **SAVED LOADOUTS** again.

### CLI

```bat
python roll_loadout.py --cli --quiet
python roll_loadout.py --cli --quiet --no-burdens
```

## Where it writes

```
%APPDATA%\Godot\app_userdata\Dead Reckoning\loadout_presets.json
```

A `.bak` copy is made before each write. The game rejects the whole file if two presets share the same name; this tool keeps names unique.

## Data

The `data/` folder holds the launch pools (charters, research, crew, ship, burdens, liveries, exclusions, endowment, research prerequisites) used for rolling. Refresh those files from your game install after a major content update if rolls start looking wrong.

## Licence

MIT — see [LICENSE](LICENSE). Game content and trademarks remain with their owners.
