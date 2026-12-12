# Deterministic figure reproduction

These are the original EP9 plotting inputs and scripts. They generate the six vector research illustrations (schematics and recorded-ledger plots). No source measurements are embedded. From the `r94-evidence` directory:

```sh
python figures/prepare_visual_data.py . figure_data_replayed.json
```

The resulting JSON must be byte-identical to `figures/figure_data.json`. To regenerate the vector figures, install NumPy and Matplotlib (the original plotting version was Matplotlib 3.10.8), then run:

```sh
cd figures
python generate_visuals.py
```

The immutable original plotting scripts refer to the earlier private capsule in their documentation; the public evidence tree supplies the required registered numerical inputs. The published manuscript and its LaTeX source are not included. This is numerical plot reproduction, not a new experiment.
