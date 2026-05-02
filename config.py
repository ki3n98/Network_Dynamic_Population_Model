"""Tunable configuration for dynamic_population.py."""

# Number of rounds a recovered node stays immune before becoming susceptible again.
IMMUNITY_DURATION = 2

# Per-round probability that an infectious node recovers (I -> R).
# Set to 0.0 for "never auto-recover" (only death removes infection).
# Expected infectious duration is roughly 1 / PROBABILITY_OF_RECOVERY rounds.
PROBABILITY_OF_RECOVERY = 0.2

# Default RNG seed for reproducible runs (overridable via --seed).
RANDOM_SEED = 427

# Pause between interactive frames, in seconds.
INTERACTIVE_FRAME_PAUSE = 0.8

# Directory where rendered figures are saved (relative to cwd or absolute).
OUTPUT_DIR = "output"

# Node colors for the cascade visualization.
CASCADE_COLORS = {
    "inactive": "#cbd5e1",
    "active": "#dc2626",
}

# Node colors for the COVID visualization.
COVID_COLORS = {
    "susceptible": "#cbd5e1",
    "infectious": "#dc2626",
    "recovered": "#16a34a",
    "dead": "#111827",
    "vaccinated": "#2563eb",
    "sheltered": "#f59e0b",
}
