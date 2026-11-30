# CAPyLE
CAPyLE is a cross-platform teaching tool designed and built as part of a final year computer science project. It aims to aid the teaching of cellular automata and how they can be used to model natural systems.

It is written completely in python with minimal dependencies.

![CAPyLE Screenshot on macOS](http://pjworsley.github.io/capyle/sample.png)

## Installation
The installation guide can be found on the [CAPyLE webpages](http://pjworsley.github.io/capyle/installationguide.html)

## Usage
Detailed usage can be found on the [CAPyLE webpages](http://pjworsley.github.io/capyle/).

See below for a quickstart guide:

1. `git clone https://github.com/pjworsley/capyle.git [target-directory]`
2. `cd [target-directory]`
3. Execute main.py either by:
    * `run.bat` / `run.sh`
    * `python main.py`
2. Use the menu bar to select File -> Open. This will open in the folder `./ca_descriptions`.
3. Open one of the example files;
  - `wolframs_1d.py` is Wolfram's elementary 1D automata
  - `gol_2d.py` is Conway's 2D game of life
4. The main GUI elements will now load, feel free to customise the CA parameters on the left hand panel
5. Run the CA with your parameters by clicking the bottom left button 'Apply configuration & run CA'
6. The progress bar will appear as the CA is run
7. After the CA has been run, use the playback controls at the top and the slider at the bottom to run through the simulation.
8. You may save an image of the currently displayed output using the 'Take screenshot' button

## Acknowledgements
Special thanks to [Dr Dawn Walker](http://staffwww.dcs.shef.ac.uk/people/D.Walker/) for proposing and supervising this project.

Also thanks to the COM2005 2016/2017 cohort for being the guinea-pigs!

## Licence
CAPyLE is licensed under a BSD licence, the terms of which can be found in the LICENCE file.

Copyright 2017 Peter Worsley

## Requirements
- Python 3 with the CAPyLE dependencies (see installation guide above)
- pip install pytest (only required to run the tests)

## Wildfire Modelling Files
For the COM3524 Group Project, we are modelling wildfires using the aforementioned CAPyLE system.

To execute the project, follow the same instructions listed above, but after running 
`python main.py`, select `main.py` within ca_descriptions.

This file contains the modelling code. Select 'Apply configuration & run CA' without manually
adjusting any of the parameters, and use the playback controls as mentioned in Usage.

Note that `main.py` is different to `ca_descriptions/main.py`. The version in the root directory 
launches CAPyLE, whereas the version within ca_descriptions contains the code for our model,
which all other files curated by us use.

Additionally, a pytest file is accessible within ca_descriptions called `testing.py`. To execute
this file, run `python -m pytest testing.py -v` in the command line from within
`./team10/ca_descriptions`. This should then execute all the tests and display which ones have
passed and failed. All tests are intended to pass.

Additionally accessible is drop_search.py from within the root directory, adjacent to ca_descriptions.
To execute, run `python drop_search.py` from within the `./team10/` directory. This file compares and 
displays the result of the comparisons for the different water drop types. 

In the use of drop_search.py, it may be useful to change the wind and burn location to test different
scenarios. As this file does not open the CAPyLE simulation window, enter for example:
```
set CA_WIND=N
set CA_BURN_LOCATION=Incinerator
python drop_search.py
```
to set the wind to north, and the burn location to the incinerator (top-right) in the scenario.
On MacOS/Linux use `export` instead of `set`.

Using run_interventions.py tests a batch of simulations using various combinations of intervention 
methods returning a summary of the report in the terminal.
To execute, run `python run_interventions.py` from within the `./team10/` directory.

## Toggleable Settings
These are the values and settings that are able to be changed from within CAPyLE.
- Wind: NONE, N, NE, E, SE (default), S, SW, W, NW
  - Wind direction refers to the direction that the fire is pushed, not the origin of the wind.
  - For example, wind being selected as N is not suggesting the wind originates in the north,
    it is suggesting that it is heading north (from the south).
- Burn Location: NONE, Power Plant (default), Incinerator
- Grazing Animals: 0 (default), 5000, 10000, 25000, 50000
- Prescribed Burn: NONE (default), TOWN_PERIMETER, CORRIDOR_STRIP, FULL_NETWORK
- Marshland (tickbox): unticked (default) = no marshland, ticked = marshland
- Water Strategy: NONE, TOWN_SURROUND (default), SINGLE_BLOCK, TWO_LINES, ACTIVE_FRONT

## Team
This project was developed by:
- Jack Briggs (jebriggs1@sheffield.ac.uk)
- Clem Gibbs (cagibbs1@sheffield.ac.uk)
- Dylan Jones (djones13@sheffield.ac.uk)
- Matt Price (mprice6@sheffield.ac.uk)