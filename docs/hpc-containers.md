# Containers, Conda, and HPC Workflows

Fijera separates its display-free core (`fijera` / `fijera-headless`) from Qt (`fijera[gui]`), making it straightforward to run batch processing, OME-Zarr conversion, and declarative pipelines inside containers and HPC schedulers with zero X11 or display dependencies.

## Docker (`packaging/docker/Dockerfile`)

`packaging/docker/Dockerfile` defines a multi-stage build with two user-facing targets:

| Target | Extra Installed | Qt / X11 | Default User | Use Case |
| --- | --- | --- | --- | --- |
| `headless` *(default)* | `fijera[codecs,formats]` | None (verified absent) | `fijera` (UID 10001) | Batch macros, OME-Zarr/OME-TIFF I/O, Python API, CI, HPC |
| `gui-offscreen` | `fijera[codecs,formats,gui]` | `QT_QPA_PLATFORM=offscreen` + Mesa EGL/XKB/fontconfig/Liberation Sans | `fijera` (UID 10001) | Headless offscreen Qt rendering or GUI smoke testing |

Build and run the headless image from the repository root:

```bash
docker build -f packaging/docker/Dockerfile -t fijera:headless .

docker run --rm fijera:headless --version
docker run --rm fijera:headless --no-prefs --info --json

# Process a host folder headlessly (convert to OME-Zarr, or pass --pipeline / --macro / --eval):
docker run --rm -v "$PWD/data:/data" fijera:headless \
  --no-prefs --batch-folder /data/raw --out-dir /data/out --output-format ome-zarr --workers 4 --resume
```

Build the optional offscreen-Qt image when Qt widget rendering is required in CI:

```bash
docker build -f packaging/docker/Dockerfile --target gui-offscreen -t fijera:gui-offscreen .
docker run --rm fijera:gui-offscreen --no-prefs --info --json
```

## Apptainer / Singularity (`packaging/apptainer/fijera.def`)

Cluster environments without Docker daemon access can build an immutable `.sif` image directly from `packaging/apptainer/fijera.def`:

```bash
apptainer build fijera.sif packaging/apptainer/fijera.def
apptainer test fijera.sif

# Run headlessly against a bound data directory (convert to OME-TIFF, or pass --pipeline / --macro / --eval):
apptainer run --cleanenv --bind "$PWD/data:/data" fijera.sif \
  --no-prefs --batch-folder /data/raw --out-dir /data/out --output-format ome-tiff --workers 4
```

## Split Conda Recipe (`packaging/conda-recipe/meta.yaml`)

`packaging/conda-recipe/meta.yaml` uses a multi-output conda-forge layout so servers and compute nodes do not pull in Qt unless requested:

- **`fijera-headless`** (`noarch: python`): depends only on `python >=3.10`, `numpy`, `tifffile`, `pillow`, and `simplejpeg`, and verifies in `%test` that `PySide6` is absent while `fijera.api` and `fijera --info --json` succeed.
- **`fijera`** (metapackage): pins `fijera-headless` (`exact=True`) and adds `pyside6 >=6.5` for desktop environments.

## Automated Container CI (`.github/workflows/containers.yml`)

`.github/workflows/containers.yml` builds and smoke-tests the `headless` Docker target on `workflow_dispatch` (or `v*` tag pushes when the repository variable `ENABLE_CONTAINER_PUBLISH` is set to `'true'`). Publishing to GHCR is gated on `vars.ENABLE_CONTAINER_PUBLISH == 'true'` and non-dry-run tag pushes.

## HPC Workflow Recipes (`examples/hpc/`)

Ready-to-adapt workflow templates live under `examples/hpc/`:

### Snakemake (`Snakefile` + `config.yaml`)

```bash
snakemake --snakefile examples/hpc/Snakefile \
          --configfile examples/hpc/config.yaml \
          --cores 4 \
          --use-singularity
```

### Nextflow DSL2 (`main.nf` + `nextflow.config`)

```bash
# Local execution with Apptainer:
nextflow run examples/hpc/main.nf -c examples/hpc/nextflow.config -profile apptainer

# Or Docker / Slurm:
nextflow run examples/hpc/main.nf -c examples/hpc/nextflow.config -profile docker
nextflow run examples/hpc/main.nf -c examples/hpc/nextflow.config -profile slurm
```

### Slurm (`submit_fijera.sbatch`)

Submit a multi-core batch job using `--workers "${SLURM_CPUS_PER_TASK:-4}"` (either with a local environment or an Apptainer `.sif` image). Pass a YAML pipeline as argument 3, or leave it `""` to default to `--output-format ome-tiff` (configurable via `OUTPUT_FORMAT`, `MACRO_PATH`, or `EVAL_CODE`):

```bash
sbatch examples/hpc/submit_fijera.sbatch /scratch/raw /scratch/out "" /scratch/fijera.sif
```
