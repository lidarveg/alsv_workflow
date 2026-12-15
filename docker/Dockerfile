# syntax=docker/dockerfile:1

# Image with airborne-ls installed, built by .github/workflows/container.yml.
# Adapted from https://github.com/lidarveg/airborne-ls/blob/main/examples/Dockerfile
# Local changes: UV_VERSION is pinned, GDAL is newer than the example (CVE-2026-49014 is
# fixed from 3.13.1), OS packages are upgraded, the unused pebble test server and bundled pip are
# removed, build metadata is added, RichDEM is installed (needed by alsv_flowacc), and the image
# runs as a non-root user.

# ---- Versions (override with --build-arg) ----------------------------------
ARG GDAL_VERSION=3.13.3
# Pin this to a specific uv release (e.g. 0.9.x) for reproducible builds
ARG UV_VERSION=0.13.12

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv
FROM ghcr.io/osgeo/gdal:ubuntu-full-${GDAL_VERSION}

ARG PYTHON_VERSION=3.12
ARG AIRBORNE_LS_REF=main
# RichDEM is an optional airborne-ls dependency that alsv_flowacc needs. The PyPI package
# "richdem" was last released in 2018 and has no Python 3.12 wheel, so use py-richdem
# (https://github.com/mcflugen/py-richdem), which provides the same "richdem" module.
# 2.2.0rc3 is a release candidate; it is the newest release on PyPI. Pin it exactly.
ARG RICHDEM_VERSION=2.2.0rc3

# ---- System build tools ----------------------------------------------------
# No python3-dev: uv-managed Python ships its own headers.
# "upgrade" applies Ubuntu security fixes released since the base image was built.
# pebble (an ACME test server) ships in the base image, is built with a Go runtime that has
# known vulnerabilities, and has no fixed Ubuntu package. Nothing here uses it, so remove it.
RUN  apt-get update \
 && apt-get upgrade -y \
 && if dpkg -s pebble >/dev/null 2>&1; then apt-get purge -y pebble; fi \
 && rm -f /usr/bin/pebble \
 && apt-get install -y --no-install-recommends build-essential git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# ---- uv --------------------------------------------------------------------
COPY --from=uv /uv /uvx /usr/local/bin/

ENV UV_PYTHON_PREFERENCE=only-managed \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    UV_LINK_MODE=copy

# ---- Project environment ---------------------------------------------------
WORKDIR /opt/alsenv

RUN --mount=type=cache,target=/root/.cache/uv \
    uv python install "${PYTHON_VERSION}" \
 && uv init --bare --name alsenv --python "${PYTHON_VERSION}" \
 && printf '\n[tool.uv]\npython-preference = "only-managed"\nconstraint-dependencies = ["gdal==%s"]\n' \
        "$(gdal-config --version)" >> pyproject.toml \
 && cat pyproject.toml \
 && uv add "git+https://github.com/lidarveg/airborne-ls@${AIRBORNE_LS_REF}" \
            "py-richdem==${RICHDEM_VERSION}" \
 && uv run python -c "from osgeo import gdal, gdal_array; print('GDAL bindings', gdal.__version__)" \
 && uv run python -c "import richdem; print('RichDEM', richdem.richdem_version())" \
 && uv run alsv_tile_products --help > /dev/null \
 && uv run alsv_flowacc --help > /dev/null

# The uv-managed Python bundles pip, which vendors pkg_resources from setuptools 70.3.0.
# Scanners report that version as CVE-2025-47273 (setuptools.package_index), which pip does not
# ship. Nothing here uses pip (uv manages the environment), so remove it.
RUN rm -rf /opt/uv-python/*/lib/python3*/site-packages/pip \
           /opt/uv-python/*/lib/python3*/site-packages/pip-*.dist-info \
           /opt/uv-python/*/bin/pip*

# Make the venv's commands available without activation
ENV VIRTUAL_ENV=/opt/alsenv/.venv \
    PATH="/opt/alsenv/.venv/bin:${PATH}"

WORKDIR /work

# ---- Build metadata -------------------------------------------------------
# CI passes a base64-encoded JSON document (see .github/workflows/container.yml).
# Local builds get an empty object.
ARG BUILD_INFO_B64=e30=
RUN mkdir -p /etc/alsv \
 && printf '%s' "${BUILD_INFO_B64}" | base64 -d > /etc/alsv/build_info.json

# Run as a non-root user. Apptainer ignores this and runs as the invoking user.
RUN useradd --create-home --uid 10001 --shell /bin/bash alsv \
 && chown alsv:alsv /work
USER alsv

CMD ["bash"]
