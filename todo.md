# Assignment Gap Checklist

- [x] Issue 1: Fix directed-graph handling so simulations use the intended edge direction instead of silently duplicating undirected edges.
- [x] Issue 2: Align bundled assets and documentation with the assignment and implementation details (`graph.gml`, `README.md`, parameter examples, immunity description).
- [x] Issue 3: Make `--interactive` satisfy the round-by-round visualization requirement in headless runs by saving per-round frames instead of only emitting a Matplotlib warning.
- [x] Issue 4: Extend `--shelter` so the CLI accepts either a proportion or an explicit comma-separated node list, matching the assignment wording.
