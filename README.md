# CrabXL benchmarks

Speed and peak memory of CrabXL compared **within the same language**.
Python libraries are compared only against other Python libraries, and Rust
crates (such as `hypaxel`) are compared directly against Rust `crabxl` in the
separate `rust` track (`headtohead`).

## Design

- **Fairness (no cross-language ranking)**: `hypaxel` is excluded from Python
  tables and measured in the separate Rust track against `crabxl` under the same
  compression level and single-threaded setting.
- **No hardcoded blacklists**: every library starts eligible on every scenario
  from `tiny` upward.
- **Automatic blow-up prediction (`predict_explosion`)**: before running the
  next size, the runner extrapolates runtime from the previous measured size(s)
  using the observed growth exponent (clamped to `[1.0, 2.5]` once two sizes
  are measured; linear `1.0` after one size). If the predicted time exceeds the
  tier timeout (`45s`, or `60s` on `large`/`nyc311`), or if the previous size
  timed out/failed, that case is skipped with the exact predicted reason.
- **Full coverage**: five sizes from tiny to real-world wide sheets:
  `tiny` (1k×10), `small` (10k×10), `medium` (100k×10), `large` (1M×10), and
  `nyc311` (1M×41, read-only).
- **Naturally fast (~10–15 min)**: cases slower than `3.0s` run once, and
  `large` / `nyc311` default to `1` run.

## Run

```sh
# Full Python suite (tiny -> nyc311)
uv run run.py

# Quick dev check (tiny, small, medium)
uv run run.py --profile quick

# Run both Python and Rust tracks (kept strictly separate in reports)
uv run run.py --tracks python rust

# Rebuild results.md and SVG charts from results.json
uv run run.py --report-only
```
