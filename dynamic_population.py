#!/usr/bin/env python3
"""Simulate cascade and COVID-style spread over a directed GML graph."""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

if "MPLCONFIGDIR" not in os.environ:
    os.environ["MPLCONFIGDIR"] = str(Path(tempfile.gettempdir()) / "matplotlib")

import matplotlib


if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx


from config import (
    CASCADE_COLORS,
    COVID_COLORS,
    IMMUNITY_DURATION,
    INTERACTIVE_FRAME_PAUSE,
    OUTPUT_DIR,
    PROBABILITY_OF_RECOVERY,
    RANDOM_SEED,
)

HEADLESS_BACKEND = matplotlib.get_backend().lower() == "agg"


@dataclass
class CascadeResult:
    active_nodes: set
    activation_counts: list[int]
    rounds: int
    complete_cascade: bool
    state_by_node: dict
    interactive_frame_paths: list[Path]


@dataclass
class CovidResult:
    state_by_node: dict
    daily_new_infections: list[int]
    state_counts: list[dict[str, int]]
    rounds_completed: int
    interactive_frame_paths: list[Path]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Simulate a cascade or COVID-style spread on a directed GML graph."
    )
    parser.add_argument("graph_path", help="Path to the input graph in GML format.")
    parser.add_argument(
        "--action",
        required=True,
        choices=("cascade", "covid"),
        help="Simulation to run.",
    )
    parser.add_argument(
        "--initiator",
        required=True,
        help="Comma-separated node labels that start the process.",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        help="Cascade threshold in the range [0, 1]. Required for --action cascade.",
    )
    parser.add_argument(
        "--probability_of_infection",
        type=float,
        help="Per-edge infection probability in the range [0, 1].",
    )
    parser.add_argument(
        "--probability_of_death",
        type=float,
        default=0.0,
        help="Per-round death probability for infectious nodes in the range [0, 1].",
    )
    parser.add_argument(
        "--lifespan",
        type=int,
        help="Number of simulation rounds to run for --action covid.",
    )
    parser.add_argument(
        "--shelter",
        default="0.0",
        help="Shelter fraction in [0, 1] or comma-separated node labels.",
    )
    parser.add_argument(
        "--vaccination",
        type=float,
        default=0.0,
        help="Fraction of nodes vaccinated at round 0 in the range [0, 1].",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Redraw the graph after every round.",
    )
    parser.add_argument(
        "--plot",
        action="store_true",
        help="Plot aggregate round-by-round counts at the end of the simulation.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=RANDOM_SEED,
        help="Random seed used for vaccination, shelter, and infection events.",
    )
    return parser


def parse_initiators(raw: str) -> list[str]:
    initiators = [item.strip() for item in raw.split(",") if item.strip()]
    if not initiators:
        raise ValueError("At least one initiator label must be provided.")
    return initiators


def require_probability(name: str, value: float | None) -> float:
    if value is None:
        raise ValueError(f"{name} is required for this action.")
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1.")
    return value


def parse_probability_or_labels(name: str, raw: str | None) -> float | list[str]:
    if raw is None:
        return 0.0

    try:
        value = float(raw)
    except ValueError:
        labels = [item.strip() for item in raw.split(",") if item.strip()]
        if not labels:
            raise ValueError(
                f"{name} must be a number between 0 and 1 or comma-separated node labels."
            )
        return labels

    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1.")
    return value


def validate_args(args: argparse.Namespace) -> None:
    if args.action == "cascade":
        require_probability("--threshold", args.threshold)
    elif args.threshold is not None:
        raise ValueError("--threshold is only valid for --action cascade.")

    if args.action == "covid":
        require_probability("--probability_of_infection", args.probability_of_infection)
        require_probability("--probability_of_death", args.probability_of_death)
        require_probability("--vaccination", args.vaccination)
        if args.lifespan is None:
            raise ValueError("--lifespan is required for --action covid.")
        if args.lifespan <= 0:
            raise ValueError("--lifespan must be a positive integer.")
    else:
        invalid_covid_args = [
            "--probability_of_infection",
            "--probability_of_death",
            "--lifespan",
            "--shelter",
            "--vaccination",
        ]
        shelter_is_default = args.shelter in (None, "", "0", "0.0")
        provided = [
            name
            for name, value in [
                ("--probability_of_infection", args.probability_of_infection),
                ("--probability_of_death", args.probability_of_death),
                ("--lifespan", args.lifespan),
                ("--shelter", args.shelter),
                ("--vaccination", args.vaccination),
            ]
            if name == "--lifespan" and value is not None
            or name == "--shelter" and not shelter_is_default
            or name not in ("--lifespan", "--shelter") and value not in (None, 0.0)
        ]
        if provided:
            raise ValueError(
                f"{', '.join(provided)} {'is' if len(provided) == 1 else 'are'} only valid for --action covid."
            )


def load_graph(path_str: str) -> tuple[nx.DiGraph, dict[str, object]]:
    path = Path(path_str)
    if not path.exists():
        raise FileNotFoundError(f"Graph file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Graph path is not a file: {path}")

    try:
        graph = nx.read_gml(path)
    except Exception as exc:
        raise ValueError(f"Failed to parse GML file '{path}': {exc}") from exc

    if not graph.is_directed():
        raise ValueError(
            "The input graph must be directed. Add 'directed 1' to the GML graph header."
        )

    if graph.number_of_nodes() == 0:
        raise ValueError("The input graph is empty.")

    digraph = graph.copy()
    label_to_node: dict[str, object] = {}
    for node, data in digraph.nodes(data=True):
        label = str(data.get("label", node))
        if label in label_to_node:
            raise ValueError(f"Duplicate node label found in graph: {label}")
        digraph.nodes[node]["label"] = label
        label_to_node[label] = node

    return digraph, label_to_node


def resolve_initiators(graph: nx.DiGraph, labels: Iterable[str], label_to_node: dict[str, object]) -> list[object]:
    unknown = [label for label in labels if label not in label_to_node]
    if unknown:
        raise ValueError(f"Unknown initiator label(s): {', '.join(unknown)}")

    nodes = [label_to_node[label] for label in labels]
    if len(set(nodes)) != len(nodes):
        raise ValueError("Initiator labels must be unique.")
    if len(nodes) > graph.number_of_nodes():
        raise ValueError("Initiator count exceeds graph size.")
    return nodes


def resolve_node_labels(
    name: str,
    labels: Iterable[str],
    label_to_node: dict[str, object],
) -> list[object]:
    unknown = [label for label in labels if label not in label_to_node]
    if unknown:
        raise ValueError(f"Unknown {name} label(s): {', '.join(unknown)}")

    nodes = [label_to_node[label] for label in labels]
    if len(set(nodes)) != len(nodes):
        raise ValueError(f"{name.capitalize()} labels must be unique.")
    return nodes


def compute_layout(graph: nx.DiGraph) -> dict:
    if nx.is_directed_acyclic_graph(graph):
        positions: dict[object, tuple[float, float]] = {}
        layers = list(nx.topological_generations(graph))
        horizontal_spacing = 2.6
        vertical_spacing = 1.8

        for layer_index, layer_nodes in enumerate(layers):
            offset = (len(layer_nodes) - 1) / 2
            for node_index, node in enumerate(layer_nodes):
                positions[node] = (
                    layer_index * horizontal_spacing,
                    (offset - node_index) * vertical_spacing,
                )
        return positions

    return nx.spring_layout(graph, seed=RANDOM_SEED)


def node_labels(graph: nx.DiGraph) -> dict:
    return {node: data.get("label", str(node)) for node, data in graph.nodes(data=True)}


def draw_graph(
    graph: nx.DiGraph,
    state_by_node: dict,
    color_map: dict[str, str],
    title: str,
    layout: dict,
    labels: dict,
) -> None:
    colors = [color_map[state_by_node[node]] for node in graph.nodes()]
    plt.clf()
    nx.draw_networkx(
        graph,
        pos=layout,
        labels=labels,
        node_color=colors,
        arrows=True,
        with_labels=True,
        font_size=9,
        node_size=700,
        edgecolors="#334155",
        linewidths=0.8,
    )
    plt.title(title)
    plt.axis("off")


def show_interactive_frame(
    graph: nx.DiGraph,
    state_by_node: dict,
    color_map: dict[str, str],
    title: str,
    layout: dict,
    labels: dict,
) -> None:
    draw_graph(graph, state_by_node, color_map, title, layout, labels)
    if not HEADLESS_BACKEND:
        plt.pause(INTERACTIVE_FRAME_PAUSE)


def save_interactive_frame(action: str, round_index: int) -> Path:
    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{action}_interactive_round_{round_index:03d}.png"
    plt.gcf().savefig(output_path, dpi=200, bbox_inches="tight")
    return output_path


def run_cascade(
    graph: nx.DiGraph,
    initiators: list[object],
    threshold: float,
    interactive: bool,
) -> CascadeResult:
    active_nodes = set(initiators)
    activation_counts = [len(initiators)]
    interactive_frame_paths: list[Path] = []
    state_by_node = {
        node: ("active" if node in active_nodes else "inactive") for node in graph.nodes()
    }
    labels = node_labels(graph)
    layout = compute_layout(graph)

    if interactive:
        plt.figure(figsize=(8, 6))
        show_interactive_frame(
            graph,
            state_by_node,
            CASCADE_COLORS,
            "Cascade Round 0",
            layout,
            labels,
        )
        if HEADLESS_BACKEND:
            interactive_frame_paths.append(save_interactive_frame("cascade", 0))

    rounds = 0
    while True:
        newly_active = set()
        for node in graph.nodes():
            if node in active_nodes:
                continue
            predecessors = list(graph.predecessors(node))
            if not predecessors:
                continue
            active_predecessors = sum(1 for neighbor in predecessors if neighbor in active_nodes)
            if active_predecessors / len(predecessors) >= threshold:
                newly_active.add(node)

        if not newly_active:
            break

        rounds += 1
        active_nodes.update(newly_active)
        activation_counts.append(len(newly_active))
        for node in newly_active:
            state_by_node[node] = "active"

        if interactive:
            show_interactive_frame(
                graph,
                state_by_node,
                CASCADE_COLORS,
                f"Cascade Round {rounds}",
                layout,
                labels,
            )
            if HEADLESS_BACKEND:
                interactive_frame_paths.append(save_interactive_frame("cascade", rounds))

    complete_cascade = len(active_nodes) == graph.number_of_nodes()
    return CascadeResult(
        active_nodes=active_nodes,
        activation_counts=activation_counts,
        rounds=rounds,
        complete_cascade=complete_cascade,
        state_by_node=state_by_node,
        interactive_frame_paths=interactive_frame_paths,
    )


def select_random_fraction(
    population: list[object], fraction: float, rng: random.Random
) -> set[object]:
    if not population or fraction <= 0.0:
        return set()
    count = min(len(population), math.floor(fraction * len(population)))
    return set(rng.sample(population, count))


def summarize_states(state_by_node: dict) -> dict[str, int]:
    counts = Counter(state_by_node.values())
    summary = {
        "susceptible": counts.get("susceptible", 0),
        "infectious": counts.get("infectious", 0),
        "recovered": counts.get("recovered", 0),
        "dead": counts.get("dead", 0),
        "vaccinated": counts.get("vaccinated", 0),
        "sheltered": counts.get("sheltered", 0),
    }
    return summary


def run_covid(
    graph: nx.DiGraph,
    initiators: list[object],
    probability_of_infection: float,
    probability_of_death: float,
    lifespan: int,
    shelter: float | set[object],
    vaccination: float,
    interactive: bool,
    rng: random.Random,
) -> CovidResult:
    state_by_node = {node: "susceptible" for node in graph.nodes()}
    interactive_frame_paths: list[Path] = []
    labels = node_labels(graph)
    layout = compute_layout(graph)

    explicit_sheltered_nodes = shelter if isinstance(shelter, set) else set()
    shelter_fraction = 0.0 if explicit_sheltered_nodes else shelter

    non_initiators = [node for node in graph.nodes() if node not in initiators]
    vaccination_pool = [
        node for node in non_initiators if node not in explicit_sheltered_nodes
    ]
    vaccinated_nodes = select_random_fraction(vaccination_pool, vaccination, rng)
    remaining = [
        node
        for node in non_initiators
        if node not in vaccinated_nodes and node not in explicit_sheltered_nodes
    ]
    sheltered_nodes = (
        explicit_sheltered_nodes
        if explicit_sheltered_nodes
        else select_random_fraction(remaining, shelter_fraction, rng)
    )

    for node in vaccinated_nodes:
        state_by_node[node] = "vaccinated"
    for node in sheltered_nodes:
        state_by_node[node] = "sheltered"

    for node in initiators:
        state_by_node[node] = "infectious"

    recovery_age: dict[object, int] = {}
    infected_age: dict[object, int] = {node: 0 for node in initiators}
    daily_new_infections = [len(initiators)]
    state_counts = [summarize_states(state_by_node)]

    if interactive:
        plt.figure(figsize=(8, 6))
        show_interactive_frame(
            graph,
            state_by_node,
            COVID_COLORS,
            "COVID Round 0",
            layout,
            labels,
        )
        if HEADLESS_BACKEND:
            interactive_frame_paths.append(save_interactive_frame("covid", 0))

    rounds_completed = 0
    for round_index in range(1, lifespan + 1):
        infectious_nodes = [node for node, state in state_by_node.items() if state == "infectious"]
        if not infectious_nodes:
            break

        new_infections: set[object] = set()
        for node in infectious_nodes:
            for neighbor in graph.successors(node):
                if state_by_node[neighbor] != "susceptible":
                    continue
                if rng.random() <= probability_of_infection:
                    new_infections.add(neighbor)

        next_state = dict(state_by_node)
        next_recovery_age = {}
        next_infected_age: dict[object, int] = {}

        for node in infectious_nodes:
            if rng.random() <= probability_of_death:
                next_state[node] = "dead"
                continue
            if PROBABILITY_OF_RECOVERY > 0.0 and rng.random() <= PROBABILITY_OF_RECOVERY:
                next_state[node] = "recovered"
                next_recovery_age[node] = 0
            else:
                next_infected_age[node] = infected_age.get(node, 0) + 1

        for node in new_infections:
            next_state[node] = "infectious"
            next_infected_age[node] = 0

        for node, age in recovery_age.items():
            if next_state.get(node) != "recovered":
                continue
            next_age = age + 1
            if next_age >= IMMUNITY_DURATION:
                next_state[node] = "susceptible"
            else:
                next_recovery_age[node] = next_age

        state_by_node = next_state
        recovery_age = next_recovery_age
        infected_age = next_infected_age
        rounds_completed = round_index
        daily_new_infections.append(len(new_infections))
        state_counts.append(summarize_states(state_by_node))

        if interactive:
            show_interactive_frame(
                graph,
                state_by_node,
                COVID_COLORS,
                f"COVID Round {round_index}",
                layout,
                labels,
            )
            if HEADLESS_BACKEND:
                interactive_frame_paths.append(save_interactive_frame("covid", round_index))

    return CovidResult(
        state_by_node=state_by_node,
        daily_new_infections=daily_new_infections,
        state_counts=state_counts,
        rounds_completed=rounds_completed,
        interactive_frame_paths=interactive_frame_paths,
    )


def plot_cascade(result: CascadeResult) -> None:
    plt.figure(figsize=(8, 4.5))
    rounds = list(range(len(result.activation_counts)))
    plt.plot(rounds, result.activation_counts, marker="o", color="#dc2626")
    plt.xlabel("Round")
    plt.ylabel("New Activations")
    plt.title("Cascade Activations Per Round")
    plt.grid(True, linestyle="--", alpha=0.3)
    plt.tight_layout()


def plot_covid(result: CovidResult) -> None:
    plt.figure(figsize=(10, 5))
    days = list(range(len(result.daily_new_infections)))
    plt.plot(days, result.daily_new_infections, marker="o", label="New infections", color="#dc2626")

    susceptible = [counts["susceptible"] for counts in result.state_counts]
    infectious = [counts["infectious"] for counts in result.state_counts]
    recovered = [counts["recovered"] for counts in result.state_counts]
    dead = [counts["dead"] for counts in result.state_counts]
    vaccinated = [counts["vaccinated"] for counts in result.state_counts]
    sheltered = [counts["sheltered"] for counts in result.state_counts]

    plt.plot(days, susceptible, label="Susceptible", color="#94a3b8")
    plt.plot(days, infectious, label="Infectious", color="#b91c1c")
    plt.plot(days, recovered, label="Recovered", color="#15803d")
    plt.plot(days, dead, label="Dead", color="#111827")
    plt.plot(days, vaccinated, label="Vaccinated", color="#1d4ed8")
    plt.plot(days, sheltered, label="Sheltered", color="#d97706")

    plt.xlabel("Round")
    plt.ylabel("Nodes")
    plt.title("COVID Simulation Summary")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.3)
    plt.tight_layout()


def save_open_figures(action: str) -> list[Path]:
    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []
    for index, figure_number in enumerate(plt.get_fignums(), start=1):
        figure = plt.figure(figure_number)
        output_path = output_dir / f"{action}_figure_{index}.png"
        figure.savefig(output_path, dpi=200, bbox_inches="tight")
        saved_paths.append(output_path)
    return saved_paths


def print_cascade_summary(graph: nx.DiGraph, result: CascadeResult) -> None:
    print("Action: cascade")
    print(f"Rounds completed: {result.rounds}")
    print(f"Activated nodes: {len(result.active_nodes)}/{graph.number_of_nodes()}")
    print(f"Complete cascade: {'yes' if result.complete_cascade else 'no'}")
    print(f"New activations by round: {result.activation_counts}")


def print_covid_summary(result: CovidResult) -> None:
    final_counts = result.state_counts[-1]
    print("Action: covid")
    print(f"Rounds completed: {result.rounds_completed}")
    print(f"New infections by round: {result.daily_new_infections}")
    print(
        "Final counts: "
        f"susceptible={final_counts['susceptible']}, "
        f"infectious={final_counts['infectious']}, "
        f"recovered={final_counts['recovered']}, "
        f"dead={final_counts['dead']}, "
        f"vaccinated={final_counts['vaccinated']}, "
        f"sheltered={final_counts['sheltered']}"
    )


def render_final_graph(
    graph: nx.DiGraph,
    state_by_node: dict,
    color_map: dict[str, str],
    title: str,
) -> None:
    plt.figure(figsize=(8, 6))
    draw_graph(graph, state_by_node, color_map, title, compute_layout(graph), node_labels(graph))
    plt.tight_layout()


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        validate_args(args)
        graph, label_to_node = load_graph(args.graph_path)
        initiator_labels = parse_initiators(args.initiator)
        initiators = resolve_initiators(graph, initiator_labels, label_to_node)
        shelter_selection = parse_probability_or_labels("--shelter", args.shelter)
        if isinstance(shelter_selection, list):
            sheltered_nodes = set(
                resolve_node_labels("--shelter", shelter_selection, label_to_node)
            )
            if sheltered_nodes & set(initiators):
                raise ValueError("Sheltered nodes cannot also be initiators.")
            shelter_selection = sheltered_nodes
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))

    rng = random.Random(args.seed)

    if args.action == "cascade":
        result = run_cascade(
            graph=graph,
            initiators=initiators,
            threshold=args.threshold,
            interactive=args.interactive,
        )
        print_cascade_summary(graph, result)
        render_final_graph(graph, result.state_by_node, CASCADE_COLORS, "Final Cascade State")
        if args.plot:
            plot_cascade(result)
    else:
        result = run_covid(
            graph=graph,
            initiators=initiators,
            probability_of_infection=args.probability_of_infection,
            probability_of_death=args.probability_of_death,
            lifespan=args.lifespan,
            shelter=shelter_selection,
            vaccination=args.vaccination,
            interactive=args.interactive,
            rng=rng,
        )
        print_covid_summary(result)
        render_final_graph(graph, result.state_by_node, COVID_COLORS, "Final COVID State")
        if args.plot:
            plot_covid(result)

    if HEADLESS_BACKEND:
        interactive_frame_paths = (
            result.interactive_frame_paths if args.interactive else []
        )
        if interactive_frame_paths:
            print("Saved interactive frames:")
            for path in interactive_frame_paths:
                print(path)
        saved_paths = save_open_figures(args.action)
        if saved_paths:
            print("Saved graph output:")
            for path in saved_paths:
                print(path)
    else:
        plt.show()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
