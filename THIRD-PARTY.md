# Third-party software

The `alsv_workflow` source code in this repository is MIT licensed (see `LICENSE`). It
does not contain or import the third-party code described here.

The container image built from `docker/Dockerfile` does include third-party software.
This file lists the components whose licence terms matter when you copy or
redistribute the image. It is not a full list. The image also holds Ubuntu packages,
GDAL, Python and the packages airborne-ls depends on, each under its own licence. CI
lists every licence in each image build: open the **Container image** workflow run and
read the **Licences in the image** section of its summary.

## py-richdem (GPL-3.0-only)

| | |
|---|---|
| Package | py-richdem 2.2.0rc3 (`RICHDEM_VERSION` in `docker/Dockerfile`) |
| Licence | GNU General Public License v3.0 only |
| Used by | `alsv_flowacc` in airborne-ls, which imports the `richdem` module. airborne-ls treats it as an optional dependency. |
| How it is installed | The unmodified `py-richdem` wheel from PyPI, in the image's Python environment |
| Licence text in the image | `/opt/alsenv/.venv/lib/python3.12/site-packages/py_richdem-2.2.0rc3.dist-info/licenses/LICENSE.txt` |

### Corresponding source

PyPI publishes only wheels for this release, so the source is on GitHub:

| Part | Repository | Commit |
|---|---|---|
| py-richdem, tag `v2.2.0rc3` | <https://github.com/mcflugen/py-richdem> | `a725da5e6fb32fc7c6dc9cbd7387237fd01398ac` |
| C++ library (submodule `vendor/richdem`) | <https://github.com/mcflugen/richdem> | `9a1c97bb2529e386451a7dd54768b8b74bb4d620` |

The submodule commit is the one the installed package reports as its version
(`richdem.richdem_version` is `2.3.1-103-g9a1c97b`).

GitHub's "Download source" archives leave out submodules. To get everything:

```bash
git clone --recurse-submodules --branch v2.2.0rc3 https://github.com/mcflugen/py-richdem
git -C py-richdem rev-parse HEAD   # should print the py-richdem commit above
```

We do not modify RichDEM. If that changes, the patched source must be published with
the image. If a link above stops working, open an issue on this repository and we will
provide the source.

### Updating

When you change `RICHDEM_VERSION`, update the version and both commits in this file.
CI checks that the version in this file matches the Dockerfile.

## airborne-ls (MIT)

<https://github.com/lidarveg/airborne-ls>. Installed from the git ref set by
`AIRBORNE_LS_REF`.
