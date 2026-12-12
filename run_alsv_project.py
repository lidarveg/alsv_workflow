#!/usr/bin/env python3

"""
./build_alsv_toml.py --indir /scratch/path_to_project/project_name/ --ii  r8 --project project_name --year 2026 --epsg 7855 --intilesize  1000 --filesperjob 5
./run_alsv_project.py --toml /scratch/path_to_project/project_name/project_name_2026.toml

"""

import argparse
import re
import sys
import time
from pathlib import Path

import tomli
import tomli_w

from alsv_workflow import submit_jobs

## run script compiling list of jobs to submit
from alsv_workflow.alsv_build_jobs import generate_cmd2submit
from alsv_workflow.schedulers import SCHEDULERS, get_scheduler

# from airborne_ls import qvf?


WORKFLOW = {
    "project_summary",
    "lidar_standardisation",
    "addhag",
    "tile_products",
    "dem_gapfill",
    "product_mosaic",
    "flowacc",
}


##############################################################################
def getCmdargs(inputargs):
    p = argparse.ArgumentParser()
    p.add_argument("--toml", help="alsv project toml file; fullpath+fname")
    p.add_argument(
        "--job_sched",
        default="PBS",
        choices=sorted(SCHEDULERS),
        help="Batch scheduler backend; PBS and SLURM are provided as examples (default=%(default)s)",
    )
    p.add_argument(
        "--overwrite",
        default=False,
        action="store_true",
        help="Do not check for completed stages; rerun all steps",
    )
    p.add_argument(
        "--no_auto_chm",
        default=False,
        action="store_true",
        help="Do Not Run Define CHM psize using pulse density (default=%(default)s)",
    )
    p.add_argument(
        "--dummy",
        default=False,
        action="store_true",
        help="Don't submit jobs, just create them.",
    )
    cmdargs = p.parse_args()

    required_args = ["toml"]
    for argname in required_args:
        arg = cmdargs.__dict__.get(argname)
        if arg is None:
            raise argparse.ArgumentError(None, f"argument '--{argname}' is mandatory")
    return cmdargs


##############################################################################
def get_proCmd(script, config):
    """
    add container to command
    """
    # processingCommandName = (
    #     f"apptainer exec --env PYTHONPATH='' {config["processing"]["prod_container"]} {script}"
    #     )
    ##testing!!!
    processingCommandName = f"{config['processing']['prod_container']}{script}"
    ####
    return processingCommandName


##############################################################################


def get_pd_update_chm(log_dir, toml_file):
    """
    function to define the chm resolution based on pulse density
    """
    infile = Path(log_dir) / "prj_summary_0.log"
    text = infile.read_text()
    ## extract mean point density from output log
    match = re.search(r"Mean point density:\s*([\d.]+)\s*pts/sq-m", text)
    if match:
        mean_density = float(match.group(1))

    if mean_density > 40:
        new_chm = 0.1
    elif mean_density >= 4:
        new_chm = 0.2
    else:
        new_chm = 0.5

    with open(toml_file, "rb") as f:
        toml_contents = tomli.load(f)

    toml_contents["resolutions"]["chm_pixsize"] = new_chm
    with open(toml_file, "wb") as f:
        tomli_w.dump(toml_contents, f)

    print(
        f"Updated TOML: For Mean Pulse Density of {mean_density} CHM psize now = {new_chm}"
    )


def get_demf(directory):
    """
    can take a while for the dem to become visible
    """

    demfile = None
    max_attempts = 20
    sleep_seconds = 10

    for attempt in range(max_attempts):
        for file in directory.iterdir():
            if (
                file.is_file()
                and "bb0" in file.name.lower()
                and file.suffix.lower() == ".tif"
            ):
                demfile = file
                break
        if demfile:
            break
        print(
            f"DEM file not found (attempt {attempt + 1}/{max_attempts}). "
            f"Waiting {sleep_seconds}s..."
        )
        time.sleep(sleep_seconds)

    if demfile is None:
        raise FileNotFoundError(f"No *.tif file containing 'bb0' found in {directory}")
    print(f"Found DEM: {demfile}")

    return demfile


##############################################################################
def run_workflow(job_cmds, config, cmdargs, cwd):
    """
    NEED TO ADD A CHECK FOR COMPLETED STAGES?
    """

    log_dir = Path(config["directories"]["indir"]).joinpath("log")
    print(cmdargs.job_sched)

    scheduler = get_scheduler(cmdargs.job_sched)

    wait_time, sleep_time = 10, 10
    submit_jobs.run_wkf_step(
        scheduler,
        "project_summary",
        "prj_summary",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    ## get pulse density and update toml
    if not cmdargs.no_auto_chm:
        get_pd_update_chm(log_dir, cmdargs.toml)

    submit_jobs.run_wkf_step(
        scheduler,
        "lidar_standardisation",
        "stz_laz",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    submit_jobs.run_wkf_step(
        scheduler,
        "addhag",
        "addhag",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    submit_jobs.run_wkf_step(
        scheduler,
        "tile_products",
        "tps",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    submit_jobs.run_wkf_step(
        scheduler,
        "dem_gapfill",
        "demGP",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    submit_jobs.run_wkf_step(
        scheduler,
        "alsv_canopyheightmodel",
        "chm",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )
    submit_jobs.run_wkf_step(
        scheduler,
        "product_mosaic",
        "prd_mos",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
    )

    ## memory requirements for flowacc will depend on BB0 size and resolution + flow_acc degradation factor
    ## update demfile name
    demfile = get_demf(Path(config["directories"]["outdr_proc"]))
    job_cmds["flowacc"] = [c.replace("None", str(demfile)) for c in job_cmds["flowacc"]]
    submit_jobs.run_wkf_step(
        scheduler,
        "flowacc",
        "flowacc",
        config,
        job_cmds,
        log_dir,
        cmdargs,
        wait_time,
        sleep_time,
        timeperjob=20,
        memperjob=48,
    )

    ### create ba2 and ba3 archive
    ## might need to increase times/mem for extra large projects??
    submit_jobs.submit_archive_jobs(
        scheduler, config, cwd, memperjob=20, timeperjob=20, dummy=cmdargs.dummy
    )


##############################################################################


def main(args=None):
    if args is None:
        args = sys.argv[1:]
    cwd = Path.cwd()  ## probably not good practice
    cmdargs = getCmdargs(args)
    with open(cmdargs.toml, "rb") as f:
        config = tomli.load(f)

    outdr = config["directories"]["outdr_proc"]
    if not Path(outdr).exists():
        Path(outdr).mkdir(parents=True, exist_ok=True)

    job_cmds = generate_cmd2submit(["--toml", cmdargs.toml])
    run_workflow(job_cmds, config, cmdargs, cwd)


if __name__ == "__main__":
    main()
