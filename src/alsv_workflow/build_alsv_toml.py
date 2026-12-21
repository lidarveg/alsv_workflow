#!/usr/bin/env python

"""
example with minimum user required arguements:

alsv-build-toml \
    --project projname \
    --year 2025 \
    --epsg 7855 \
    --indir /path/to/projname/
    --outdr_proc /path/to/projname/indexed_tiles/ \
    --intilesize 1000. \
    --ii r8

"""

import sys
import os
import logging
from pathlib import Path
import numpy as np
import tomli
import tomli_w
import argparse
import laspy

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = {
    "project_details": {
        "ss": "ap",
        "ii": None,
        "pp": "dr",
        "project": None,
        "year": None,
        "epsg": None,
        "intilesize": None,
        "outtilesize": None,
        "laz_flist": None,
    },
    "directories": {
        "indir": None,
        "outdr_proc": None,
        "outdr_mos": None,
        "outdr_zips": None,
    },
    "resolutions": {
        "pixsize": 0.5,
        "pcntile_pixsize": 5.0,
        "fpc_pixsize": 10.0,
        "chm_pixsize": 0.2,
        "binmargin": 33,
        "binsize": 50.0,
    },
    "thresholds": {
        "minz": -20,
        "maxz": 2300,
        "minhag": 0.0,
        "maxhag": 120.0,
        "tilemargin": 200,
        "clumpborder": 10,
        "excludeclasses": [7,9,12,18]
    },
    "drivers": {
        "driver": "GTiff",
        "minlasversion": "1.4",
    },
    "processing": {
        "filesperjob": 30,
        "dummy": False,
        "prod_container": "",
        "flowacc_m": "D8",
        "degradefactor": 1,
        "chunk_s": 100,
        "save_as_zip": False,
    },
}


def getCmdargs(inputargs):
    """
    Commandline arguments.
    Defaults are typically none, so we can get them first from the
    toml file if it is used. We then go back and set those that
    need a value
    """

    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--config")
    pre_args, remaining = pre_parser.parse_known_args(inputargs)

    config = load_config(pre_args.config)

    p = argparse.ArgumentParser(parents=[pre_parser])

    # project
    p.add_argument("--ss", default=get_nested(config, "project_details", "ss"))
    p.add_argument("--ii", default=get_nested(config, "project_details", "ii"))
    p.add_argument("--pp", default=get_nested(config, "project_details", "pp"))
    p.add_argument("--project", default=get_nested(config, "project_details", "proj"))
    p.add_argument(
        "--year", type=int, default=get_nested(config, "project_details", "year")
    )
    p.add_argument(
        "--epsg", type=int, default=get_nested(config, "project_details", "epsg")
    )
    p.add_argument(
        "--intilesize",
        type=float,
        default=get_nested(config, "project_details", "intilesize"),
    )
    p.add_argument(
        "--outtilesize",
        type=float,
        default=get_nested(config, "resolutions", "outtilesize"),
    )
    p.add_argument(
        "--laz_flist", default=get_nested(config, "project_details", "laz_flist")
    )

    # directories
    p.add_argument("--indir", default=get_nested(config, "directories", "indir"))
    p.add_argument(
        "--outdr_proc", default=get_nested(config, "directories", "outdr_proc")
    )
    p.add_argument(
        "--outdr_mos", default=get_nested(config, "directories", "outdr_mos")
    )
    p.add_argument(
        "--outdr_zips", default=get_nested(config, "directories", "outdr_zips")
    )

    # resolutions
    p.add_argument(
        "--pixsize", type=float, default=get_nested(config, "resolutions", "pixsize")
    )
    p.add_argument(
        "--pcntile_pixsize",
        type=float,
        default=get_nested(config, "resolutions", "pcntile_pixsize"),
    )
    p.add_argument(
        "--fpc_pixsize",
        type=float,
        default=get_nested(config, "resolutions", "fpc_pixsize"),
    )
    p.add_argument(
        "--chm_pixsize",
        type=float,
        default=get_nested(config, "resolutions", "chm_pixsize"),
    )
    p.add_argument(
        "--binmargin", type=int, default=get_nested(config, "resolutions", "binmargin")
    )
    p.add_argument(
        "--binsize", type=float, default=get_nested(config, "resolutions", "binsize")
    )

    # thresholds
    p.add_argument(
        "--minz", type=float, default=get_nested(config, "thresholds", "minz")
    )
    p.add_argument(
        "--maxz", type=float, default=get_nested(config, "thresholds", "maxz")
    )
    p.add_argument(
        "--minhag", type=float, default=get_nested(config, "thresholds", "minhag")
    )
    p.add_argument(
        "--maxhag", type=float, default=get_nested(config, "thresholds", "maxhag")
    )
    p.add_argument(
        "--tilemargin",
        type=float,
        default=get_nested(config, "thresholds", "tilemargin"),
    )
    p.add_argument(
        "--clumpborder",
        type=float,
        default=get_nested(config, "thresholds", "clumpborder"),
    )
    p.add_argument(
        "--excludeclasses", type=int,
        default=get_nested(config, "thresholds", "excludeclasses")        
    )

    # drivers
    p.add_argument("--driver", default=get_nested(config, "drivers", "driver"))
    p.add_argument(
        "--minlasversion", default=get_nested(config, "drivers", "minlasversion")
    )

    # processing
    p.add_argument(
        "--filesperjob",
        type=float,
        default=get_nested(config, "processing", "filesperjob"),
    )
    p.add_argument("--flowacc_m", default=get_nested(config, "processing", "flowacc_m"))
    p.add_argument(
        "--degradefactor", default=get_nested(config, "processing", "degradefactor")
    )
    p.add_argument(
        "--chunk_s", default=get_nested(config, "processing", "chunk_s")
    )  ## archive chunk size
    p.add_argument(
        "--save_as_zip",
        default=get_nested(config, "processing", "save_as_zip"),
        action="store_true",
    )
    p.add_argument(
        "--dummy",
        action="store_true",
        default=get_nested(config, "processing", "dummy"),
    )

    cmdargs = p.parse_args(remaining)

    ## ADD CHECKS TO CMD LINE INPUTS
    # required args
    required_args = ["project", "epsg", "indir", "year", "intilesize", "ii"]
    for argname in required_args:
        arg = cmdargs.__dict__.get(argname)
        if arg is None:
            raise argparse.ArgumentError(None, f"argument '--{argname}' is mandatory")

    try:
        assert Path(cmdargs.indir).exists()
    except AssertionError as err:
        logger.exception(f"input directory {cmdargs.indir} not found")
        raise err

    # Validate project name
    if len(cmdargs.project) != 6:
        raise ValueError("Project name must be exactly 6 characters.")

    if cmdargs.indir == cmdargs.outdr_proc:
        raise ValueError("--outdr_proc cannot be the same as --indir")

    if cmdargs.outtilesize is None:
        cmdargs.outtilesize = cmdargs.intilesize
        # if no outtilesize is set and 
        # tiles are greater than 1000 x 1000m, set to 1000m as default
        if cmdargs.intilesize>1000.:
            cmdargs.outtilesize = 1000.

    ## resized tiles need to be smaller than intilesize
    if (cmdargs.outtilesize <= 0
        or cmdargs.outtilesize > cmdargs.intilesize
        or cmdargs.intilesize % cmdargs.outtilesize != 0
    ):
        msg = (
            f"Input tile size {cmdargs.intilesize} not divisible by "
            + f"output tile size {cmdargs.outtilesize}")
        raise ValueError(msg)

    if (
        round(cmdargs.outtilesize / cmdargs.binsize) * cmdargs.binsize
        != cmdargs.outtilesize
    ):
        msg = f"Output tile size {cmdargs.outtilesize} not divisible by bin size {cmdargs.binsize}"
        raise ValueError(msg)

    lasVersNum = tuple([int(i) for i in cmdargs.minlasversion.split(".")])
    if len(lasVersNum) > 2:
        msg = f"LAS version {cmdargs.minlasversion} has too many components ({len(lasVersNum)})"
        raise ValueError(msg)
    cmdargs.minlasversion = laspy.header.Version(*lasVersNum)

    if cmdargs.outdr_proc is None:
        cmdargs.outdr_proc = Path(cmdargs.indir).joinpath(
            f"{cmdargs.indir}/indexed_tiles/"
        )
        if not Path(cmdargs.outdr_proc).exists():
            Path(cmdargs.outdr_proc).mkdir(parents=True, exist_ok=True)

    ## if not supplied set output to default directory
    if cmdargs.outdr_mos is None:
        cmdargs.outdr_mos = cmdargs.outdr_proc
    if cmdargs.outdr_zips is None:
        cmdargs.outdr_zips = cmdargs.outdr_proc

    ################
    ## if not supplied build a laz list of input files for the
    ## supplied directory
    if not cmdargs.laz_flist:
        laslist = list(Path(cmdargs.indir).glob("*.las"))
        lazlist = list(Path(cmdargs.indir).glob("*.laz"))

        if len(laslist) > 0:
            laslist = reorder_flist(laslist)
            cmdargs.laz_flist = "lazlist_auto"
            outfile = Path(cmdargs.indir).joinpath(cmdargs.laz_flist)
            fout = open(outfile, "w")
            for fn in laslist:
                fout.write("%s\n" % (str(Path(fn).name)))
            fout.close()

        if len(lazlist) > 0:
            lazlist = reorder_flist(lazlist)
            cmdargs.laz_flist = "lazlist_auto"
            outfile = Path(cmdargs.indir).joinpath(cmdargs.laz_flist)
            fout = open(outfile, "w")
            for fn in lazlist:
                fout.write("%s\n" % (str(Path(fn).name)))
            fout.close()

    # prod_container = os.getenv('ALS_PRODUCTION_CONTAINER')
    # if prod_container is None:
    #     raise EnvironmentError("you need to have the ALS_PRODUCTION_CONTAINER variable set")

    #####################################################################
    prod_container = os.getenv("ALS_PROD_IMAGE")

    return cmdargs, prod_container


#################################################################################


def write_config(cmdargs, prod_container, outfile):
    config = {
        "project_details": {
            "ss": cmdargs.ss,
            "ii": cmdargs.ii,
            "pp": cmdargs.pp,
            "project": cmdargs.project,
            "year": cmdargs.year,
            "epsg": cmdargs.epsg,
            "intilesize": cmdargs.intilesize,
            "laz_flist": cmdargs.laz_flist,
        },
        "directories": {
            "indir": str(cmdargs.indir),
            "outdr_proc": str(cmdargs.outdr_proc),
            "outdr_mos": str(cmdargs.outdr_mos),
            "outdr_zips": str(cmdargs.outdr_zips),
        },
        "resolutions": {
            "pixsize": cmdargs.pixsize,
            "pcntile_pixsize": cmdargs.pcntile_pixsize,
            "fpc_pixsize": cmdargs.fpc_pixsize,
            "chm_pixsize": cmdargs.chm_pixsize,
            "binmargin": cmdargs.binmargin,
            "binsize": cmdargs.binsize,
            "outtilesize": cmdargs.outtilesize,
        },
        "thresholds": {
            "minz": cmdargs.minz,
            "maxz": cmdargs.maxz,
            "minhag": cmdargs.minhag,
            "maxhag": cmdargs.maxhag,
            "tilemargin": cmdargs.tilemargin,
            "clumpborder": cmdargs.clumpborder,
            "excludeclasses": cmdargs.excludeclasses,
        },
        "drivers": {
            "driver": cmdargs.driver,
            "minlasversion": cmdargs.minlasversion,
        },
        "processing": {
            "filesperjob": cmdargs.filesperjob,
            "dummy": cmdargs.dummy,
            "prod_container": prod_container,
            "flowacc_m": cmdargs.flowacc_m,
            "degradefactor": cmdargs.degradefactor,
            "chunk_s": cmdargs.chunk_s,
            "save_as_zip": cmdargs.save_as_zip,
        },
    }

    with open(outfile, "wb") as f:
        tomli_w.dump(config, f)


#################################################################################


def load_config(config_file):
    if config_file is None:
        return DEFAULT_CONFIG.copy()

    with open(config_file, "rb") as f:
        return tomli.load(f)


def get_nested(config, *keys, default=None):
    d = config
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
        if d is None:
            return default
    return d


def reorder_flist(lazlistfull):
    """
    To have a more even processing time, distribute by mixed file size
    """
    # ff_sizes = []
    # for ff in lazlistfull:
    #     fsize = Path(ff).stat().st_size
    #     ff_sizes.append(fsize)
    # idx = np.argsort(-np.array(ff_sizes))  # descending order
    # return np.array(lazlistfull)[idx]
    files = sorted(lazlistfull, key=lambda f: Path(f).stat().st_size)
    mixed_flist = []
    for i in range(len(files) // 2):
        mixed_flist.extend([files[i], files[-(i + 1)]])

    if len(files) % 2:
        mixed_flist.append(files[len(files) // 2])

    return mixed_flist


#################################################################################
#################################################################################


def main(args=None):
    """Main entry point allowing external calls

    Args:
        args ([str]): command line parameter list
    """
    if args is None:
        args = sys.argv[1:]

    cmdargs, prod_container = getCmdargs(args)
    outfile = Path(cmdargs.indir).joinpath(f"{cmdargs.project}_{cmdargs.year}.toml")

    write_config(cmdargs, prod_container, outfile)


if __name__ == "__main__":
    main()
