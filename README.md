# alsv_workflow

Workflow for ALS lidar processing. A collection of scripts that build a project
configuration file, generate the processing commands for each stage, and submit
them as jobs to a batch scheduler. The processing itself is done by
[airborne-ls](https://github.com/lidarveg/airborne-ls), which the jobs call
through a container.

This is a set of scripts, not an installable package.

## Requirements

- Python 3.12 or later
- [uv](https://docs.astral.sh/uv/) for managing the Python environment
- A batch scheduler to submit to. PBS and Slurm backends are included as examples
  (see [Schedulers](#schedulers)).
- A container command prefix for running airborne-ls (see [Configuration](#configuration))

## Installation

The scripts import each other as the package `alsv_workflow`, so clone the
repository into a directory with that name and put its parent directory on
`PYTHONPATH`.

```bash
git clone git@github.com:lidarveg/alsv_workflow.git
cd alsv_workflow
uv sync
export PYTHONPATH="$(dirname "$PWD")${PYTHONPATH:+:$PYTHONPATH}"
```

Check that it works:

```bash
uv run python run_alsv_project.py --help
```

## Configuration

`build_alsv_toml.py` reads the command prefix used to run airborne-ls from the
environment variable `ALS_PROD_IMAGE`. The workflow appends each script name and
its arguments to this value, so it must end with a space or path separator.
Set it before building the project file:

```bash
export ALS_PROD_IMAGE="<container command prefix> "
```

Keep the value in your shell environment or a secrets store. Do not commit it.

## Usage

### 1. Build the project file

`build_alsv_toml.py` writes `<project>_<year>.toml` into the input directory.
These arguments are required: `--project`, `--year`, `--epsg`, `--indir`,
`--intilesize` and `--ii`.

```bash
uv run python build_alsv_toml.py \
    --indir /path/to/project/ \
    --outdr_proc /path/to/project/indexed_tiles/ \
    --project project_name \
    --year 2026 \
    --epsg 7855 \
    --intilesize 1000 \
    --ii r8 \
    --filesperjob 5
```

Every other setting (resolutions, thresholds, drivers, processing options) has
an option too. Run `uv run python build_alsv_toml.py --help` to list them, or
pass `--config existing.toml` to start from an existing file.

### 2. Run the workflow

```bash
uv run python run_alsv_project.py --toml /path/to/project/project_name_2026.toml
```

| Option | Meaning |
|---|---|
| `--toml` | Project file from step 1 (required) |
| `--job_sched` | Scheduler backend, `PBS` (default) or `SLURM` |
| `--dummy` | Write the job scripts but do not submit them |
| `--overwrite` | Rerun stages that have already completed |
| `--no_auto_chm` | Skip setting the CHM pixel size from pulse density |

Use `--dummy` first to inspect the generated scripts.

The workflow runs these stages in order. Each stage submits its jobs, waits for
them to finish, and records success:

1. `project_summary`
2. `lidar_standardisation`
3. `addhag`
4. `tile_products`
5. `dem_gapfill`
6. `alsv_canopyheightmodel`
7. `product_mosaic`
8. `flowacc`
9. archive jobs (`build_data_archives.py`)

Job scripts are written to `sh_files/` and logs to `log/` under the project
directory. A stage that finishes successfully leaves `<stage>_success.txt` in
`log/`, and it is skipped on the next run unless you pass `--overwrite`. A
failed stage stops the workflow with an error that names the job and its log.

The archive jobs are submitted but not waited for.

## Schedulers

`schedulers.py` defines a `Scheduler` base class with `PBS` and `Slurm`
backends. Select one with `--job_sched`. To add another, subclass `Scheduler`
and add it to `SCHEDULERS`. A backend writes the job script, submits it, and
reports whether a job has finished and whether it succeeded.

## Development

Install the pre-commit hooks once per clone. They run secret detection,
formatting and basic file checks.

```bash
uv tool install pre-commit
pre-commit install
```

Lint and format with Ruff:

```bash
uvx ruff check .
uvx ruff format .
```

CI runs secret detection, linting, static analysis and a dependency audit on
every pull request. See [CONTRIBUTING.md](CONTRIBUTING.md) for the pull request
process and the sign-off requirement.

## Security

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## Licence

MIT. See [LICENSE](LICENSE).

## Authors

See [CONTRIBUTORS.md](CONTRIBUTORS.md).
