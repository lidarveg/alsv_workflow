# alsv_workflow

Workflow for ALS lidar processing. A collection of scripts that build a project
configuration file, generate the processing commands for each stage, and submit
them as jobs to a batch scheduler. The processing itself is done by
[airborne-ls](https://github.com/lidarveg/airborne-ls), which the jobs call
through a container.

It is a [uv](https://docs.astral.sh/uv/) application. Installing it provides
three commands: `alsv-build-toml`, `alsv-run` and `alsv-build-archives`.

## Requirements

- Python 3.12 or later
- [uv](https://docs.astral.sh/uv/) 0.13 or later
- A batch scheduler to submit to. PBS and Slurm backends are included as examples
  (see [Schedulers](#schedulers)).
- A container command prefix for running airborne-ls (see [Configuration](#configuration))

## Installation

```bash
git clone git@github.com:lidarveg/alsv_workflow.git
cd alsv_workflow
uv run alsv-run --help
```

The first `uv run` creates `.venv` and installs the dependencies.

To install the commands on your `PATH` instead of running them through `uv run`:

```bash
uv tool install .
```

The job scripts that `alsv-run` writes call the Python interpreter that launched
it, so that interpreter must also be visible from the compute nodes (for example
a virtual environment on a shared filesystem).

## Installing on an HPC with environment modules

Administrators can install a release once into a shared location and expose it
with an environment module, so users only need:

```bash
module load alsv_workflow
alsv-run --help
```

### 1. Install into a versioned prefix

Run this on a login node (it needs internet access to fetch packages), from a
checkout of the release tag. The prefix must be the final location, because a
virtual environment cannot be moved after it is created.

```bash
VERSION=0.1.0
PREFIX=/path/to/apps/alsv_workflow/$VERSION

git clone --branch "v$VERSION" git@github.com:lidarveg/alsv_workflow.git
cd alsv_workflow

UV_PYTHON_INSTALL_DIR="$PREFIX/python" \
UV_PROJECT_ENVIRONMENT="$PREFIX/venv" \
    uv sync --frozen --no-editable --managed-python --python 3.12

chmod -R a+rX "$PREFIX"
```

- `--frozen` installs exactly the versions in `uv.lock`.
- `--no-editable` copies the package into the environment, so the checkout can
  be deleted afterwards.
- `--managed-python` with `UV_PYTHON_INSTALL_DIR` puts the Python interpreter
  inside the prefix. Without it the environment may point at a Python in someone's
  home directory that other users and the compute nodes cannot read.

Check it:

```bash
"$PREFIX/venv/bin/alsv-run" --help
```

### 2. Add a modulefile

Place the file where your module system looks for modulefiles, for example
`/path/to/modulefiles/alsv_workflow/0.1.0.lua` (Lmod):

```lua
help([[ALS lidar processing workflow]])
whatis("Name: alsv_workflow")
whatis("Version: 0.1.0")

local prefix = "/path/to/apps/alsv_workflow/0.1.0"
prepend_path("PATH", pathJoin(prefix, "venv/bin"))

-- Optional: set the site's container command prefix for all users.
-- setenv("ALS_PROD_IMAGE", "<container command prefix> ")
```

For Environment Modules (Tcl), save it as
`/path/to/modulefiles/alsv_workflow/0.1.0`:

```tcl
#%Module1.0
module-whatis "ALS lidar processing workflow 0.1.0"

set prefix /path/to/apps/alsv_workflow/0.1.0
prepend-path PATH $prefix/venv/bin

# Optional: set the site's container command prefix for all users.
# setenv ALS_PROD_IMAGE "<container command prefix> "
```

### 3. Upgrades

Install each release into its own prefix and add a matching modulefile. Users
choose a version with `module load alsv_workflow/0.2.0`, and you control the
default with a `.version` file (Tcl) or `default` symlink (Lmod). Keep old
versions installed so existing projects can finish on the version they started
with.

### Notes

- The archive jobs that `alsv-run` submits call the installed Python by its
  absolute path, so they do not depend on the module being loaded on the
  compute node. The prefix must be on a filesystem the compute nodes can read.
- Only the install step needs internet access. Running the workflow does not.

## Configuration

`alsv-build-toml` reads the command prefix used to run airborne-ls from the
environment variable `ALS_PROD_IMAGE`. The workflow appends each script name and
its arguments to this value, so it must end with a space or path separator.
Set it before building the project file:

```bash
export ALS_PROD_IMAGE="<container command prefix> "
```

Keep the value in your shell environment or a secrets store. Do not commit it.

## Usage

### 1. Build the project file

`alsv-build-toml` writes `<project>_<year>.toml` into the input directory.
These arguments are required: `--project`, `--year`, `--epsg`, `--indir`,
`--intilesize` and `--ii`.

```bash
uv run alsv-build-toml \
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
an option too. Run `uv run alsv-build-toml --help` to list them, or
pass `--config existing.toml` to start from an existing file.

### 2. Run the workflow

```bash
uv run alsv-run --toml /path/to/project/project_name_2026.toml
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
9. archive jobs (`alsv-build-archives`)

Job scripts are written to `sh_files/` and logs to `log/` under the project
directory. A stage that finishes successfully leaves `<stage>_success.txt` in
`log/`, and it is skipped on the next run unless you pass `--overwrite`. A
failed stage stops the workflow with an error that names the job and its log.

The archive jobs are submitted but not waited for.

## Container image

The processing jobs run [airborne-ls](https://github.com/lidarveg/airborne-ls)
from a container image. `docker/Dockerfile` builds it and
`.github/workflows/container.yml` publishes it to GitHub Container Registry as
`ghcr.io/lidarveg/airborne-ls`:

| Tag | Contents |
|---|---|
| `latest` | airborne-ls `main`. Rebuilt when `docker/` changes on `main`, and weekly. |
| `<tag>` (for example `0.9.0`) | The airborne-ls release with the same tag. Built once, by the first push to `main`, weekly run or manual run that finds no image for it. |

The image also installs [py-richdem](https://github.com/mcflugen/py-richdem),
which `alsv_flowacc` needs. Its version is the `RICHDEM_VERSION` build argument
in `docker/Dockerfile`. The `richdem` package on PyPI is unmaintained, so do not
install it in its place.

py-richdem is licensed GPL-3.0-only, while this repository is MIT. The code in this
repository does not use it. If you copy or redistribute the image, see
[THIRD-PARTY.md](THIRD-PARTY.md) for its licence, where to get its source, and how to
find the licences of everything else in the image. CI prints a licence summary for
every image build.

Pull requests that touch `docker/` build and scan the image but do not publish
it. Every image is scanned with Trivy before it is pushed, and the build fails on
fixable High or Critical findings.

To build a specific airborne-ls tag by hand, run the **Container image**
workflow from the Actions tab and enter the tag.

Each image records where it came from: OCI labels (revision, source, version,
licence, creation time) plus GitHub-specific ones (workflow run URL, commit URL,
branch or tag, airborne-ls ref). The same data is in the image as
`/etc/alsv/build_info.json`. It contains no email addresses.

```bash
docker inspect --format '{{json .Config.Labels}}' ghcr.io/lidarveg/airborne-ls:latest
apptainer inspect --labels airborne-ls_0.9.0.sif
```

On the HPC, pull the image with Apptainer:

```bash
apptainer pull airborne-ls_0.9.0.sif docker://ghcr.io/lidarveg/airborne-ls:0.9.0
```

## Schedulers

`src/alsv_workflow/schedulers.py` defines a `Scheduler` base class with `PBS` and `Slurm`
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
every pull request. See [CONTRIBUTING.md](.github/CONTRIBUTING.md) for the pull request
process and the sign-off requirement.

## Security

To report a vulnerability, see [SECURITY.md](.github/SECURITY.md).

## Licence

MIT. See [LICENSE](LICENSE).

## Authors

See [CONTRIBUTORS.md](CONTRIBUTORS.md).
