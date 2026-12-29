# Simple Particle Tracker (`particle_tracker`)

Cleanroom pure-NumPy 2D particle detection and tracking plugin for Fijera. Detects local-maxima spots with intensity-weighted subpixel centroids across every frame of a stack, links particles frame-to-frame via greedy nearest-neighbor matching, populates per-track metrics in the active `ResultsTable`, and attaches color-coded `POLYLINE` trajectory overlays.

## Metrics Computed

For each linked track meeting `Min_track_length`:

- `TrackID`: 1-based track identifier
- `N_Frames`: number of frames in the track
- `StartFrame` / `EndFrame`: 1-based start and end frame indices
- `TotalDistance`: cumulative path length in pixels
- `NetDisplacement`: straight-line Euclidean distance between start and end positions
- `MeanSpeed`: average per-frame speed (`TotalDistance / (N_Frames - 1)`) in px/frame
- `MSD_Lag1`: mean squared displacement at lag 1 frame ($\text{px}^2$)

## Installation

### 1. Drop-in `<imagej>/plugins/` directory (`pyfiji.config`)

Copy `examples/plugins/particle_tracker` into `<imagej>/plugins/particle_tracker`. On startup, Fijera reads `pyfiji.config` and installs:

- **Menu path:** `Plugins ▸ Fijera Examples ▸ Simple Particle Tracker...`

### 2. `pip`-installable package (`entry_points`)

Install into the active Python environment:

```bash
pip install -e examples/plugins/particle_tracker
```

`pyproject.toml` declares `[project.entry-points."fijera.plugins"]`, which `fijera.ext.entry_points` discovers automatically.

## Usage

### From the GUI

1. Open a 2D time-lapse stack (or multi-frame hyperstack).
2. Click **Plugins ▸ Fijera Examples ▸ Simple Particle Tracker...**.
3. Configure:
   - **Min_intensity (0=auto):** minimum peak intensity (`0` computes automatic Otsu / `mean + 3*std` threshold per frame)
   - **Spot_radius (px):** local-maximum neighborhood and centroid patch radius (default `3`)
   - **Max_displacement (px/frame):** maximum linking jump per frame (default `10.0`)
   - **Min_track_length (frames):** minimum frames required to keep a track (default `3`)
   - **Add_overlay:** attach color-coded `POLYLINE` track overlays to the image

### From a macro, Python script, or `--batch`

```python
from fijera import api

api.run(
    "Simple Particle Tracker...",
    "min_intensity=0 spot_radius=3 max_displacement=10.0 "
    "min_track_length=3 add_overlay",
)
```
