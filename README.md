# Dynamic Population Model

`dynamic_population.py` simulates either a cascade effect or a COVID-style SIRS process on a directed graph stored in GML format.

## Requirements

- Python 3.10+
- `networkx`
- `matplotlib`

Install the dependencies with:

```bash
pip install networkx matplotlib
```

## Usage

The script reads a directed graph from a `.gml` file and uses the node `label` values as the identifiers for `--initiator`.
The GML file must declare `directed 1`.

```bash
python ./dynamic_population.py graph.gml --action [cascade|covid] --initiator m [options]
```

### Cascade mode

```bash
python ./dynamic_population.py graph.gml \
  --action cascade \
  --initiator 1,2,5 \
  --threshold 0.33 \
  --plot
```

Parameters used in this mode:

- `--threshold`: activation threshold in the range `[0, 1]`
- `--interactive`: redraw the network after each round
- `--plot`: show activations per round after the simulation finishes

A node activates when the fraction of its incoming neighbors that are already active is greater than or equal to the threshold.

### COVID mode

```bash
python ./dynamic_population.py graph.gml \
  --action covid \
  --initiator 3,4 \
  --probability_of_infection 0.2 \
  --probability_of_death 0.05 \
  --lifespan 25 \
  --shelter 0.3 \
  --vaccination 0.24 \
  --plot
```

Parameters used in this mode:

- `--probability_of_infection`: infection chance for each outgoing edge from an infectious node
- `--probability_of_death`: death chance for each infectious node during a round
- `--lifespan`: maximum number of rounds to simulate
- `--shelter`: either a fraction of nodes protected from infection for the entire run, or a comma-separated list of node labels to shelter explicitly
- `--vaccination`: fraction of nodes permanently immune from the start
- `--interactive`: redraw the network after each round
- `--plot`: show new infections and population counts after the simulation finishes
- `--seed`: random seed for reproducible sampling and infection events

The COVID simulation uses these states:

- `susceptible`
- `infectious`
- `recovered`
- `dead`
- `vaccinated`
- `sheltered`

Recovered nodes stay immune for 2 rounds before returning to the susceptible state. Vaccinated nodes remain permanently immune. Sheltered nodes remain protected from infection throughout the simulation.
The simulation stops early if there are no infectious nodes left, so `--lifespan 100` means "run up to 100 rounds" rather than "always produce exactly 100 rounds".

## Output

The script prints a terminal summary and shows:

- a final graph colored by node state
- an optional aggregate plot when `--plot` is provided
- per-round graph updates when `--interactive` is provided

When a display server is available, `--interactive` opens the graph window and updates it round by round.
In headless environments, the same flag saves per-round PNG frames in `output/` instead.

## Error handling

The script validates:

- missing or unreadable graph files
- invalid GML input
- undirected graphs missing `directed 1`
- empty graphs
- unknown initiator labels
- invalid probabilities and thresholds
- missing action-specific required parameters

## Notes

- The input graph must already be directed in the GML file.
- Node labels from the GML file are the public identifiers expected by the CLI.
- `graph.gml` is included as a sample graph for testing.
