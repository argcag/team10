import importlib.util
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np

# Configuration
RUNS = 5  
WIND_DIRECTIONS = ["NONE", "N", "NE", "E", "SE", "S", "SW", "W", "NW"]
BURN_LOCATIONS = ["Power Plant", "Incinerator"]

FOREST_EXTENSIONS = ["0", "1", "2"]
PREBURN_STRATEGIES = ["NONE", "TOWN_PERIMETER", "CORRIDOR_STRIP", "FULL_NETWORK"]
WATER_STRATEGIES = ["NONE", "TOWN_SURROUND", "SINGLE_BLOCK", "TWO_LINES", "ACTIVE_FRONT"]
GRAZING_LEVELS = [0, 25000, 50000]
MARSH_OPTIONS = [False, True]
BATCH_SIZE = 256  
path = Path(__file__).resolve().parent / "ca_descriptions" / "main.py"
spec = importlib.util.spec_from_file_location("ca", path)
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)
ca.utils.load = lambda config_path: SimpleNamespace()

UNBURNT_LUT = np.zeros(16, dtype=bool)
UNBURNT_LUT[list(ca.UNBURNT_STATES)] = True

SOAKABLE_LUT = np.zeros(16, dtype=bool)
SOAKABLE_LUT[list(ca.DRY_SOAKABLE_STATES + ca.MOIST_STATES)] = True

MOIST_LUT = np.zeros(16, dtype=bool)
MOIST_LUT[list(ca.MOIST_STATES)] = True

TO_MOIST = np.asarray(ca.TO_MOIST, dtype=np.int32)
P_SPREAD = np.asarray(ca.P_SPREAD, dtype=np.float32).copy()

P_SPREAD[list(ca.MOIST_STATES)] = 0.0

BURN_TIME = np.asarray(ca.BURN_TIME, dtype=np.int32)
WIND_KERNELS = {k: np.asarray(v, dtype=np.float32) for k, v in ca.WIND_KERNELS.items()}
PREBURNABLE_STATES = tuple(ca.PREBURNABLE_STATES)


def _build_initial_state(
    burn_location, preburn_strategy, grazing_animals, marsh_enabled, forest_ext, seed
):
    """Build initial 100x100 grid, base terrain, and flammable land cell count."""
    rng = np.random.default_rng(seed)
    grid = np.full((100, 100), ca.CHAPARRAL, dtype=np.int32)

    grid[10:14, 0:50] = ca.FOREST
    grid[14:60, 10:25] = ca.FOREST
    grid[60:70, 10:50] = ca.FOREST
    grid[20:30, 64:90] = ca.FOREST

    if forest_ext == "1":
        grid[14:30, 0:10] = ca.FOREST
        grid[10:18, 0:50] = ca.FOREST
        grid[20:30, 64:100] = ca.FOREST
    elif forest_ext == "2":
        grid[14:20, 0:10] = ca.FOREST
        grid[20:25, 45:100] = ca.FOREST
        grid[60:65, 50:65] = ca.FOREST

    grid[88:92, 38:42] = ca.TOWN_STATE
    grid[45:50, 50:90] = ca.GRASS

    if marsh_enabled:
        grid[22:47, 33:47] = ca.MARSH
        grid[53:82, 73:82] = ca.MARSH

    grid[24:45, 35:45] = ca.LAKE
    grid[55:80, 75:80] = ca.LAKE

    if grazing_animals > 0:
        cells_to_graze = grazing_animals // ca.ANIMALS_PER_CELL
        block_size = 5
        num_herds = max(1, cells_to_graze // (block_size * block_size))
        for _ in range(num_herds):
            r = int(rng.integers(0, 100 - block_size))
            c = int(rng.integers(0, 100 - block_size))
            patch = grid[r:r + block_size, c:c + block_size]
            patch[patch == ca.CHAPARRAL] = ca.GRAZED_CHAPARRAL
            patch[patch == ca.GRASS] = ca.GRAZED_GRASS

    if preburn_strategy != "NONE":
        mask = np.zeros((100, 100), dtype=bool)
        if preburn_strategy in ("TOWN_PERIMETER", "FULL_NETWORK"):
            mask[86:94, 36:44] = True
            mask[88:92, 38:42] = False
        if preburn_strategy in ("CORRIDOR_STRIP", "FULL_NETWORK"):
            mask[72:74, 15:65] = True
            for i in range(12):
                mask[60 + i, 25 + i:27 + i] = True
        if preburn_strategy == "FULL_NETWORK":
            mask[32:34, 46:74] = True

        valid_firebreak = mask & np.isin(grid, PREBURNABLE_STATES)
        grid[valid_firebreak] = ca.BURNT

    initial_flammable = int(UNBURNT_LUT[grid].sum())
    terrain = grid.copy()

    if burn_location == "Power Plant":
        grid[0:2, 0:2] = ca.BURNING
    elif burn_location == "Incinerator":
        grid[0:2, 98:100] = ca.BURNING

    return grid, terrain, initial_flammable


def _get_drop_schedule(wind, burn_location, water_strategy):
    if water_strategy == "NONE":
        return {}

    if wind == "NONE":
        exp_arr = sum(ca.ARRIVAL_INCINERATOR.values()) / len(ca.ARRIVAL_INCINERATOR)
    elif burn_location == "Power Plant":
        exp_arr = ca.ARRIVAL_INCINERATOR[ca.FLIP[wind]]
    else:
        exp_arr = ca.ARRIVAL_INCINERATOR[wind]

    shift = int(round(exp_arr - ca.DROP_LEAD - ca.LAST_DROP[water_strategy]))

    if water_strategy == "TOWN_SURROUND":
        mask = np.zeros((100, 100), dtype=bool)
        mask[86:94, 36:44] = True
        mask[88:92, 38:42] = False
        mask[85, 36:38] = True
        rows, cols = np.where(mask)
        return {max(1, 60 + shift): ("COORDS", (rows, cols))}

    if water_strategy == "SINGLE_BLOCK":
        rows, cols = np.meshgrid(np.arange(82, 89), np.arange(32, 39), indexing="ij")
        return {max(1, 90 + shift): ("COORDS", (rows.ravel(), cols.ravel()))}

    if water_strategy == "TWO_LINES":
        return {
            max(1, 45 + shift): ("COORDS", (np.full(25, 52), np.arange(25, 50))),
            max(1, 80 + shift): ("COORDS", (np.full(25, 84), np.arange(28, 53))),
        }

    if water_strategy == "ACTIVE_FRONT":
        return {
            max(1, 65 + shift): ("FRONT", 25),
            max(1, 95 + shift): ("FRONT", 25),
        }

    return {}


def _simulate_batch(batch_tasks):
   
    B = len(batch_tasks)
  
    task_rngs = [np.random.default_rng(task["seed"] + 104729) for task in batch_tasks]

    grid = np.empty((B, 100, 100), dtype=np.int32)
    terrain = np.empty((B, 100, 100), dtype=np.int32)
    w = np.empty((B, 3, 3), dtype=np.float32)
    init_flammable = np.empty(B, dtype=np.int32)

    coord_drops_by_gen = {}
    front_drops_by_gen = {}

    for i, task in enumerate(batch_tasks):
        g, t, init_f = _build_initial_state(
            task["burn_location"],
            task["preburn"],
            task["animals"],
            task["marsh"],
            task["forest_ext"],
            task["seed"],
        )
        grid[i] = g
        terrain[i] = t
        init_flammable[i] = init_f
        w[i] = WIND_KERNELS[task["wind"]]

        sched = _get_drop_schedule(task["wind"], task["burn_location"], task["water"])
        for gen, (kind, payload) in sched.items():
            if kind == "COORDS":
                coord_drops_by_gen.setdefault(gen, []).append((i, payload[0], payload[1]))
            elif kind == "FRONT":
                front_drops_by_gen.setdefault(gen, []).append((i, payload))

    burn_left = BURN_TIME[terrain].copy()
    wetness = np.zeros((B, 100, 100), dtype=np.int32)
    water_used = np.zeros(B, dtype=np.int32)
    hit_gen = np.full(B, -1, dtype=np.int32)

    wind_strength = np.array(
        [r.integers(75, 125) / 100.0 for r in task_rngs], dtype=np.float32
    )
    wind_change = np.full(B, 0.005, dtype=np.float32)

    w00, w01, w02 = w[:, 0, 0][:, None, None], w[:, 0, 1][:, None, None], w[:, 0, 2][:, None, None]
    w10,      w12 = w[:, 1, 0][:, None, None],                             w[:, 1, 2][:, None, None]
    w20, w21, w22 = w[:, 2, 0][:, None, None], w[:, 2, 1][:, None, None], w[:, 2, 2][:, None, None]

    for generation in range(1, 301):
   
        if generation in coord_drops_by_gen:
            for i, rows, cols in coord_drops_by_gen[generation]:
                rem = ca.MAX_DROP_CELLS - water_used[i]
                if rem > 0:
                    take = min(rem, len(rows))
                    water_used[i] += take
                    ri, ci = rows[:take], cols[:take]
                    cur = grid[i, ri, ci]
                    is_burn = cur == ca.BURNING
                    is_soak = SOAKABLE_LUT[cur]
                    grid[i, ri[is_burn], ci[is_burn]] = ca.BURNT
                    grid[i, ri[is_soak], ci[is_soak]] = TO_MOIST[terrain[i, ri[is_soak], ci[is_soak]]]
                    wetness[i, ri[is_soak], ci[is_soak]] = ca.WET_TIME

        if generation in front_drops_by_gen:
            for i, max_cells in front_drops_by_gen[generation]:
                rem = ca.MAX_DROP_CELLS - water_used[i]
                if rem <= 0:
                    continue
                b_rows, b_cols = np.where(grid[i] == ca.BURNING)
                if len(b_rows) > 0:
                    k = min(max_cells, rem, len(b_rows))
                    dists = (b_rows - 90) ** 2 + (b_cols - 40) ** 2
                    nearest = np.argpartition(dists, k - 1)[:k]
                    grid[i, b_rows[nearest], b_cols[nearest]] = ca.BURNT
                    water_used[i] += k

        burning = grid == ca.BURNING
        if not burning.any():
            break

        b = np.pad(burning, ((0, 0), (1, 1), (1, 1))).astype(np.float32)
        burning_neighbours = (
            w00 * b[:, :-2, :-2] + w01 * b[:, :-2, 1:-1] + w02 * b[:, :-2, 2:] +
            w10 * b[:, 1:-1, :-2]                        + w12 * b[:, 1:-1, 2:] +
            w20 * b[:, 2:, :-2]  + w21 * b[:, 2:, 1:-1]  + w22 * b[:, 2:, 2:]
        )


        rand_grid = np.stack([r.random((100, 100), dtype=np.float32) for r in task_rngs])

        candidates = (burning_neighbours > 0) & UNBURNT_LUT[grid]
        on_fire = np.zeros_like(candidates)
        if candidates.any():
            p_cand = P_SPREAD[grid[candidates]]
            bn_cand = burning_neighbours[candidates]
            catch_prob = 1.0 - np.power(1.0 - p_cand, bn_cand)
            on_fire[candidates] = rand_grid[candidates] < catch_prob
            burn_left[on_fire] = BURN_TIME[grid[on_fire]]

        wet_mask = wetness > 0
        if wet_mask.any():
            wetness[wet_mask] -= 1
            dried = MOIST_LUT[grid] & (wetness == 0)
            grid[dried] = terrain[dried]

        burn_left[burning] -= 1
        burn_out = burning & (burn_left <= 0)

        grid[on_fire] = ca.BURNING
        grid[burn_out] = ca.BURNT

        next_ws = wind_strength + wind_change
        in_bounds = (next_ws > 0.65) & (next_ws < 1.35)
        wind_strength = np.where(in_bounds, next_ws, wind_strength)
        flip_draws = np.array([r.integers(0, 101) for r in task_rngs], dtype=np.int32)
        flip_mask = flip_draws <= ca.CHANCE_OF_CHANGE_REVERSE
        wind_change = np.where(flip_mask, -wind_change, wind_change)

        town_slice = grid[:, 88:92, 38:42]
        town_hit = ((town_slice == ca.BURNING) | (town_slice == ca.BURNT)).any(axis=(1, 2))
        newly_hit = (hit_gen == -1) & town_hit
        hit_gen[newly_hit] = generation

    surviving_cells = UNBURNT_LUT[grid].sum(axis=(1, 2))
    surviving_pct = (surviving_cells / np.maximum(1, init_flammable)) * 100.0

    out = []
    for i, task in enumerate(batch_tasks):
        out.append({
            "burn_location": task["burn_location"],
            "wind": task["wind"],
            "forest_ext": task["forest_ext"],
            "preburn": task["preburn"],
            "water": task["water"],
            "animals": task["animals"],
            "marsh": task["marsh"],
            "hit_gen": None if hit_gen[i] == -1 else int(hit_gen[i]),
            "surviving_pct": float(surviving_pct[i]),
        })
    return out


def _format_row(label, sub):
    hits = [r["hit_gen"] for r in sub if r["hit_gen"] is not None]
    avg_time = f"gen {np.mean(hits):.1f}" if hits else "never"
    avg_surv = f"{np.mean([r['surviving_pct'] for r in sub]):.1f}%"
    burn_str = f"{len(hits)}/{len(sub)} ({len(hits)/len(sub)*100:.0f}%)"
    return f"{str(label):<24} | {burn_str:<14} | {avg_time:<18} | {avg_surv:<18}"


def _print_standalone_section(records, group_key, title):
    values = list(dict.fromkeys(r[group_key] for r in records))
    print(f"\n--- {title} ---")
    print(f"{group_key:<24} | {'Town Burns':<14} | {'Avg Time to Town':<18} | {'Avg Surviving Area':<18}")
    print("-" * 82)
    for val in values:
        sub = [r for r in records if r[group_key] == val]
        print(_format_row(val, sub))


def _best_standalone_option(records, group_key, baseline_val, filter_fn):
    sub_all = [r for r in records if filter_fn(r)]
    active_vals = [
        v for v in dict.fromkeys(r[group_key] for r in sub_all)
        if v != baseline_val
    ]
    ranked = []
    for val in active_vals:
        sub = [r for r in sub_all if r[group_key] == val]
        hits = [r["hit_gen"] for r in sub if r["hit_gen"] is not None]
        burn_rate = len(hits) / len(sub)
        avg_surv = float(np.mean([r["surviving_pct"] for r in sub]))
        avg_time = float(np.mean(hits)) if hits else float("inf")
        ranked.append((burn_rate, -avg_surv, -avg_time, val))
    ranked.sort()
    return ranked[0][3]


def main():
    t0 = time.time()

    tasks = []
    for burn_loc in BURN_LOCATIONS:
        for wind in WIND_DIRECTIONS:
            for forest_ext in FOREST_EXTENSIONS:
                for preburn in PREBURN_STRATEGIES:
                    for water in WATER_STRATEGIES:
                        for animals in GRAZING_LEVELS:
                            for marsh in MARSH_OPTIONS:
                                for seed in range(RUNS):
                                    tasks.append({
                                        "burn_location": burn_loc,
                                        "wind": wind,
                                        "forest_ext": forest_ext,
                                        "preburn": preburn,
                                        "water": water,
                                        "animals": animals,
                                        "marsh": marsh,
                                        "seed": seed,
                                    })

    batches = [tasks[i:i + BATCH_SIZE] for i in range(0, len(tasks), BATCH_SIZE)]
    print(
        f"Running {len(tasks):,} simulations across {os.cpu_count()} CPU workers "
        f"(NumPy batch size: {BATCH_SIZE})..."
    )

    records = []
    with ProcessPoolExecutor() as pool:
        for batch_out in pool.map(_simulate_batch, batches):
            records.extend(batch_out)

    elapsed = time.time() - t0
    print(f"Completed {len(records):,} simulations in {elapsed:.1f}s.")

    print("\n==================================================================================")
    print("STAGE 1: EACH INTERVENTION TESTED ALONE (All Other Interventions Turned Off)")
    print("==================================================================================")

    only_fe = [r for r in records if r["preburn"] == "NONE" and r["water"] == "NONE" and r["animals"] == 0 and not r["marsh"]]
    only_pb = [r for r in records if r["forest_ext"] == "0" and r["water"] == "NONE" and r["animals"] == 0 and not r["marsh"]]
    only_wt = [r for r in records if r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["animals"] == 0 and not r["marsh"]]
    only_gr = [r for r in records if r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["water"] == "NONE" and not r["marsh"]]
    only_ms = [r for r in records if r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["water"] == "NONE" and r["animals"] == 0]

    _print_standalone_section(only_fe, "forest_ext", "FOREST EXTENSION ALONE")
    _print_standalone_section(only_pb, "preburn", "PRESCRIBED BURN ALONE")
    _print_standalone_section(only_wt, "water", "WATER DROPS ALONE")
    _print_standalone_section(only_gr, "animals", "GRAZING ANIMALS ALONE")
    _print_standalone_section(only_ms, "marsh", "MARSH BUFFER ALONE")


    print("\n==================================================================================")
    print("STAGE 2: EVERY 5-INTERVENTION COMBINATION (Across Both Ignition Sites & All 9 Winds)")
    print("==================================================================================")

    combo_keys = ["forest_ext", "preburn", "water", "animals", "marsh"]
    combos = list(dict.fromkeys(tuple(r[k] for k in combo_keys) for r in records))
    combo_stats = []
    for c in combos:
        sub = [r for r in records if tuple(r[k] for k in combo_keys) == c]
        hits = [r["hit_gen"] for r in sub if r["hit_gen"] is not None]
        burn_rate = len(hits) / len(sub)
        avg_time = float(np.mean(hits)) if hits else float("inf")
        avg_surv = float(np.mean([r["surviving_pct"] for r in sub]))
        combo_stats.append((burn_rate, -avg_surv, -avg_time, c, len(hits), len(sub), avg_time, avg_surv))

    combo_stats.sort()
    print(f"Evaluated {len(combo_stats)} unique intervention combinations ({len(combo_stats[0][3])} variables each).\n")
    print("--- TOP 15 COMBINATIONS ---")
    for _, _, _, c, n_hit, n_tot, avg_time, avg_surv in combo_stats[:15]:
        time_str = "never" if avg_time == float("inf") else f"gen {avg_time:.1f}"
        print(
            f"ForestExt={c[0]} | Preburn={c[1]} | Water={c[2]} | Animals={c[3]} | Marsh={c[4]} "
            f"-> Town burns: {n_hit}/{n_tot} ({n_hit/n_tot*100:.0f}%), "
            f"Avg arrival: {time_str}, Surviving area: {avg_surv:.1f}%"
        )

    print("\n--- BOTTOM 5 COMBINATIONS ---")
    for _, _, _, c, n_hit, n_tot, avg_time, avg_surv in combo_stats[-5:]:
        time_str = "never" if avg_time == float("inf") else f"gen {avg_time:.1f}"
        print(
            f"ForestExt={c[0]} | Preburn={c[1]} | Water={c[2]} | Animals={c[3]} | Marsh={c[4]} "
            f"-> Town burns: {n_hit}/{n_tot} ({n_hit/n_tot*100:.0f}%), "
            f"Avg arrival: {time_str}, Surviving area: {avg_surv:.1f}%"
        )


    print("\n==================================================================================")
    print("STAGE 3: ALL INTERVENTIONS VS. NONE")
    print("==================================================================================")

    best_fe = _best_standalone_option(
        records, "forest_ext", "0",
        lambda r: r["preburn"] == "NONE" and r["water"] == "NONE" and r["animals"] == 0 and not r["marsh"]
    )
    best_pb = _best_standalone_option(
        records, "preburn", "NONE",
        lambda r: r["forest_ext"] == "0" and r["water"] == "NONE" and r["animals"] == 0 and not r["marsh"]
    )
    best_wt = _best_standalone_option(
        records, "water", "NONE",
        lambda r: r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["animals"] == 0 and not r["marsh"]
    )
    best_gr = _best_standalone_option(
        records, "animals", 0,
        lambda r: r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["water"] == "NONE" and not r["marsh"]
    )
    best_ms = _best_standalone_option(
        records, "marsh", False,
        lambda r: r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["water"] == "NONE" and r["animals"] == 0
    )

    print(
        f"Best individual option per method: "
        f"ForestExt={best_fe}, Preburn={best_pb}, Water={best_wt}, Animals={best_gr}, Marsh={best_ms}\n"
    )

    none_sub = [
        r for r in records
        if r["forest_ext"] == "0" and r["preburn"] == "NONE" and r["water"] == "NONE"
        and r["animals"] == 0 and not r["marsh"]
    ]
    all_sub = [
        r for r in records
        if r["forest_ext"] == best_fe and r["preburn"] == best_pb and r["water"] == best_wt
        and r["animals"] == best_gr and r["marsh"] == best_ms
    ]

    print(f"{'Scenario':<24} | {'Town Burns':<14} | {'Avg Time to Town':<18} | {'Avg Surviving Area':<18}")
    print("-" * 82)
    print(_format_row("NONE", none_sub))
    print(_format_row("ALL", all_sub))


if __name__ == "__main__":
    main()