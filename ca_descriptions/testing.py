import importlib.util
from pathlib import Path

import numpy as np

#python -m pytest testing.py -v
#load ca_descriptions/main.py
here = Path(__file__).resolve().parent
path = next(p / "ca_descriptions" / "main.py" for p in [here, *here.parents]
            if (p / "ca_descriptions" / "main.py").exists())
spec = importlib.util.spec_from_file_location("file", path)
file = importlib.util.module_from_spec(spec)
spec.loader.exec_module(file)


def test_fire_spreads_to_neighbours_but_no_wraparound(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 0] = file.BURNING
    file.BURN_LEFT[2, 0] = file.BURN_TIME[file.CHAPARRAL]

    file.transition_func(grid, None, None)

    assert (grid[1:4, 1] == file.BURNING).all()      # spread to real neighbours
    assert (grid[:, 4] == file.CHAPARRAL).all()      # nothing on the opposite edge

def test_burning_cells_burn_out_after_burn_time(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    for _ in range(file.BURN_TIME[file.CHAPARRAL]):
        file.transition_func(grid, None, None)

    assert (grid[2, 2] == file.BURNT)

def test_town_burning_and_burnt_generations(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]
    file.TOWN = (slice(1, 4), slice(1, 4)) #index 1/2/3 by 1/2/3 (center 9 tiles)
    #define town in center of grid for testing.
    #not necessarily accurate as town is not usually 9/25 tiles.

    #reset town generations
    file.TOWN_BURNING_GENERATION = None
    file.TOWN_BURNT_GENERATION = None

    for _ in range(10):
        file.transition_func(grid, None, None)

    assert file.TOWN_BURNING_GENERATION is not None
    assert file.TOWN_BURNT_GENERATION is not None

def test_burn_left_decrements(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[2, 2]

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[2, 2] == initial_burn_left - 1

def test_burn_left_does_not_decrement_for_non_burning_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[1, 1]  #non-burning cell

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[1, 1] == initial_burn_left

def test_burn_left_does_not_decrement_for_burnt_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16)) #updated for new states

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    #cell becomes BURNT
    for _ in range(file.BURN_TIME[file.CHAPARRAL]):
        file.transition_func(grid, None, None)

    initial_burn_left = file.BURN_LEFT[2, 2]  #burnt cell

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[2, 2] == initial_burn_left

def test_burn_left_does_not_decrement_for_lake_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[1, 1]  #lake cell
    grid[1, 1] = file.LAKE

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[1, 1] == initial_burn_left

def test_burn_left_does_not_decrement_for_town_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[1, 1]  #town cell
    grid[1, 1] = file.TOWN_STATE

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[1, 1] == file.BURN_TIME[file.TOWN_STATE]

def test_burn_left_does_not_decrement_for_grass_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[1, 1]  #grass cell
    grid[1, 1] = file.GRASS

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[1, 1] == file.BURN_TIME[file.GRASS]

def test_burn_left_does_not_decrement_for_forest_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[1, 1]  #forest cell
    grid[1, 1] = file.FOREST

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[1, 1] == file.BURN_TIME[file.FOREST]

def test_burn_left_does_not_decrement_for_burning_cells(monkeypatch):
    #ignition chances guaranteed (when appropriate)[cha, lak, gra, for, bng, bnt]
    monkeypatch.setattr(file, "P_SPREAD", np.ones(16))

    #5x5 chap with one fire on left edge
    grid = np.full((5, 5), file.CHAPARRAL)
    file.build_terrain(grid)
    grid[2, 2] = file.BURNING
    file.BURN_LEFT[2, 2] = file.BURN_TIME[file.CHAPARRAL]

    initial_burn_left = file.BURN_LEFT[2, 2]  #burning cell

    file.transition_func(grid, None, None)

    assert file.BURN_LEFT[2, 2] == initial_burn_left - 1

def test_setup_names_match_state_numbers(monkeypatch):
    class FakeConfig:       #standin for capyle config file
        pass
    monkeypatch.setattr(file.utils, "load", lambda config_path: FakeConfig())
    names = file.setup(["unused"]).state_names

    assert names[file.LAKE] == "Lake"
    assert names[file.BURNING] == "Burning"
    assert names[file.BURNT] == "Burnt"
    assert names[file.TOWN_STATE] == "Town"
    assert all(("Moist" in names[s]) == (s in file.MOIST_STATES) for s in range(16))

def test_lake_burning_and_burnt_cannot_spread_fire():
    assert file.P_SPREAD[file.LAKE] == 0
    assert file.P_SPREAD[file.BURNING] == 0
    assert file.P_SPREAD[file.BURNT] == 0

def test_only_fuel_cells_can_catch_fire():
    assert len(file.UNBURNT_STATES) == 16 - len([file.LAKE, file.BURNING, file.BURNT])

def test_wet_cells_spread_less_than_dry():
    for drycell in file.DRY_SOAKABLE_STATES:
        assert file.TO_MOIST[drycell] in file.MOIST_STATES
        assert file.P_SPREAD[file.TO_MOIST[drycell]] < file.P_SPREAD[drycell] 

def test_preburn_none_setting_does_nothing():
    grid = np.full((100,100), file.CHAPARRAL) #doesnt really have to be chap
    file.apply_preburn(grid, "NONE")
    assert (grid == file.CHAPARRAL).all()

def test_preburn_does_not_burn_forest():
    grid = np.full((100,100), file.FOREST)
    file.apply_preburn(grid, "TOWN_PERIMETER") #used all three even though they overlap because none should affect a full forest map
    file.apply_preburn(grid, "FULL_NETWORK")
    file.apply_preburn(grid, "CORRIDOR_STRIP")
    assert (grid == file.FOREST).all()

def test_preburn_does_not_burn_marsh():
    grid = np.full((100,100), file.MARSH)
    file.apply_preburn(grid, "TOWN_PERIMETER") #same as previous
    file.apply_preburn(grid, "FULL_NETWORK")
    file.apply_preburn(grid, "CORRIDOR_STRIP")
    assert (grid == file.MARSH).all()

def test_preburn_does_not_burn_lake():
    grid = np.full((100,100), file.LAKE)
    file.apply_preburn(grid, "TOWN_PERIMETER") #same as previous
    file.apply_preburn(grid, "FULL_NETWORK")
    file.apply_preburn(grid, "CORRIDOR_STRIP")
    assert (grid == file.LAKE).all()

def test_preburn_does_not_burn_town():
    grid = np.full((100, 100), file.CHAPARRAL)
    grid[72:74, 30:34] = file.TOWN_STATE
    file.apply_preburn(grid, "CORRIDOR_STRIP") #no point in using town perim because it wont burn the town
    assert (grid[72:74, 30:34] == file.TOWN_STATE).all()    

#test_preburn_does_not_burn_town could also be relevant as preburn 

