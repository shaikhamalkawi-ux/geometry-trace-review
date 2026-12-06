# Public model-generated simulation reproduction kit

This separate extension contains all 24 sampled source traces (12 conditions at each of two paired solver steps), model XMLs, primary diagnostic records and half-step states, 192 exact GTR archives, complete registers and frozen code. No raw third-party recording or third-party executable is distributed in this extension. The original R75 study remains unchanged. The model is generic and uncalibrated, not a manufacturer model or a real-data validation. No new licence is asserted.

Clone or download the repository. From this directory run:

```sh
python prepare.py /path/to/new/simulation-reproduction
python /path/to/new/simulation-reproduction/verify_public.py
```

The first command concatenates six verified binary parts and validates all 310 payload hashes. The second uses a temporary copy: reconstitutes deterministic omitted CSV exports and individual reports with the frozen decoder; checks all 192 saved products with independent exact arithmetic; rebuilds 96 primary products with the same runtime; and recalculates the paired step and tip diagnostics. Tested Python 3.13.5, NumPy 2.3.5 and Node 22.16.0. No fresh physics execution is performed by the replay script. For a fresh model run, see the extracted README and primary/run_simulation.py (MuJoCo 3.3.7). The original Colab environment is documented separately. The paired steps use the same sampled grid and are not independent physical trials.

[Interactive sampled-trajectory replay](https://shaikhamalkawi-ux.github.io/geometry-trace-review/simulation/r76-replay.html) and [GTR Review Studio](https://shaikhamalkawi-ux.github.io/geometry-trace-review/app.html). The replay visualizes saved simulated states, not a browser physics solver. The joint-position certificate does not certify tip dynamics, collisions, torque, physical accuracy, or safety.

Reference: E. Todorov, T. Erez, Y. Tassa, MuJoCo: A physics engine for model-based control, IROS 2012, pp. 5026–5033, https://doi.org/10.1109/IROS.2012.6386109 .

Full reproduction ZIP SHA-256: `80e71006dfcd02f9254a4bfc7c9c056e59460cd54446cf53127acaf44b72778b` (6,822,888 bytes). See [parts manifest](parts.json).
