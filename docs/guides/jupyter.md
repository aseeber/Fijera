# Jupyter & Interactive Notebook Workflows

Fijera's display-free API (`fijera.api`) runs natively in JupyterLab, VS Code Notebooks,
and headless CI workers without starting a Qt event loop or JVM.

See also the [Python API Guide](../python-api.md) and full [API Reference](../api-reference.md).

## Display-Free Setup & Inline Rendering

`api.from_numpy` wraps any 2D–5D array in an `ImagePlus`, and `api.show_notebook` returns a
rich HTML card embedding a calibrated base64 PNG (wrapped in `IPython.display.HTML` when
IPython is installed, or a plain HTML string in display-free environments).

```python
import numpy as np
from fijera import api

yy, xx = np.ogrid[:64, :64]
cell_a = np.exp(-((yy - 22) ** 2 + (xx - 20) ** 2) / 24.0)
cell_b = np.exp(-((yy - 42) ** 2 + (xx - 44) ** 2) / 30.0)
img_arr = np.clip((cell_a + cell_b) * 220.0 + 10.0, 0, 255).astype(np.uint8)

imp = api.from_numpy(img_arr, title="notebook_cells")
api.set_calibration(imp, pixel_width=0.325, pixel_height=0.325, unit="um")

labels = api.segment_nuclei(imp, min_distance=8, sigma=1.0, min_area=12)
api.show_overlay(imp, labels, color=(0, 255, 128), stroke_width=1.0)

view = api.show_notebook(imp, max_width=256)
html = view if isinstance(view, str) else view._repr_html_()
assert "data:image/png;base64," in html
```

## Provenance-Tracked Quantification & Reproducibility Report

Wrapping an analysis cell in `api.record_provenance(...)` automatically logs every
`fijera.api` call, parameters, input digests, and timing into a reproducible methods block
and QUAREP-LiMi JSON report.

```python
import json
import tempfile
from pathlib import Path
import numpy as np
from fijera import api

yy, xx = np.ogrid[:64, :64]
blob = ((yy - 32) ** 2 + (xx - 32) ** 2 <= 100).astype(np.uint8) * 180 + 10
imp = api.from_numpy(blob, title="provenance_demo")

with tempfile.TemporaryDirectory() as tmp:
    out_json = Path(tmp) / "metrics_report.json"
    with api.record_provenance("Nuclei Analysis") as rec:
        labels = api.segment_nuclei(imp, min_distance=6, sigma=1.0, min_area=10)
        rows = api.measure_objects(imp, labels)
        api.export_report(out_json, images=imp, extra={"objects": rows})

    assert out_json.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(payload["extra"]["objects"]) == 1
    assert len(rec.steps) == 2
```
