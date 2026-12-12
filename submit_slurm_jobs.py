#!/usr/bin/env python3

import sys
import time
import subprocess
from pathlib import Path


import numpy as np
import tomli_w
import argparse
import tomli
import os
import re
from tomlkit import parse, dumps


from alsv_workflow.alsv_build_jobs import build_cmd
from alsv_workflow import run_alsv_project

"""

Example Slurm backend. Command equivalents between PBS and Slurm:

PBS	SLURM
qsub job.pbs	sbatch job.slurm
qstat	squeue
qdel JOBID	scancel JOBID
#PBS -N name	#SBATCH --job-name=name
#PBS -l walltime=24:00:00	#SBATCH --time=24:00:00
#PBS -l mem=64gb	#SBATCH --mem=64G
#PBS -l ncpus=16	#SBATCH --cpus-per-task=16
#PBS -o stdout.log	#SBATCH --output=stdout.log
#PBS -e stderr.log	#SBATCH --error=stderr.log
-W depend=afterok:12345	--dependency=afterok:12345

"""

#############################################################################
#############################################################################

def run_wkf_step(step_name,pref,config,job_cmds,log_dir,cmdargs,wait_time=150,sleep_time=5,timeperjob=20,memperjob=20):

    fn_status = Path(log_dir) / f"{step_name}_success.txt"
    
    if fn_status.exists() and not cmdargs.overwrite:
        print(f"{step_name} already successfully run")
        return

    print(f"{step_name} is now running")

    job_ids = []
    logfiles = []

    for idx, cmd in enumerate(job_cmds[step_name]):

        jobid, logfile = submit_slurm_job(
            cmd,
            config,
            idx,
            pref=pref,
            memperjob=memperjob,
            timeperjob=timeperjob,
            dummy=cmdargs.dummy,
        )

        if jobid is not None:
            job_ids.append(jobid)
        logfiles.append(logfile)
        time.sleep(sleep_time)

    if cmdargs.dummy:
        return

    wait_for_slurm_jobs(job_ids, wait_time=wait_time)

    for jobid in job_ids:

        state = get_job_exit_status(jobid)

        if state != "COMPLETED":
            raise RuntimeError(
                f"Job {jobid} failed with state '{state}'")

    fn_status.touch()


#############################################################################

def get_cmdl(indir, maincmd,config):
    cmdList = [
        "export GDAL_CACHE_MAX=1024",
        "export GDAL_MAX_DATASET_POOL_SIZE=500",
        "module load apptainer || true",     
        "cd {}".format(indir),
        maincmd,
    ]
    return cmdList

#############################################################################

def wait_for_slurm_jobs(job_ids, wait_time=150):

    remaining = set(job_ids)
    while remaining:

        finished = set()

        for jobid in remaining:

            if check_job_status(jobid) == "completed":
                finished.add(jobid)

        remaining -= finished

        if remaining:
            time.sleep(wait_time)

#############################################################################

def check_job_status(jobid):

    result = subprocess.run(
        [
            "sacct",
            "-j",
            str(jobid),
            "--format=State",
            "--noheader",
        ],
        capture_output=True,
        text=True,
    )

    state = result.stdout.strip().upper()

    if any(
        s in state
        for s in (
            "PENDING",
            "RUNNING",
            "CONFIGURING",
            "COMPLETING",
        )
    ):
        return "running"

    return "completed"
    
#############################################################################    

def make_slurm_script(cmds,scriptfile,jobname,logfile,ncpus=2,memsize=20,walltime=20,):
        
    hours = int(walltime)    
    script = f"""#!/bin/bash
#SBATCH --job-name={jobname}
#SBATCH --cpus-per-task={ncpus}
#SBATCH --mem={memsize}G
#SBATCH --time={hours}:00:00
#SBATCH --output={logfile}
#SBATCH --error={logfile}

set -e    
    {cmds}
    """    
    Path(scriptfile).write_text(script)
    os.chmod(scriptfile, 0o755)
    print(scriptfile)
    print(script)
    
#############################################################################

def submit_slurm_job(cmd,config,ct, pref="",memperjob=20, timeperjob=20,add_container=True, dummy=False):
    
    indir = Path(config["directories"]["indir"])
    os.chdir(indir)
    if add_container:
        maincmd = run_alsv_project.get_proCmd(cmd,config)
    else:
        maincmd = cmd
    
    cmdList = get_cmdl(indir, maincmd,config)
    allCmdStr = "\n".join(cmdList)
    jobname = "%s_%s" % (pref, ct)

    if indir.name == 'indexed_tiles':
        root_dir = indir.parent
    else:
        root_dir = indir

    root_dir.mkdir(parents=True, exist_ok=True)
    sh_files_dir = root_dir / "sh_files"
    sh_files_dir.mkdir(exist_ok=True)
    log_dir = root_dir / "log"
    log_dir.mkdir(exist_ok=True)

    scriptfile = "{}/{}.sh".format(sh_files_dir, jobname) # DJ CHANGED TO CONTAIN SH FILES
    logfile = "{}/{}.log".format(log_dir, jobname) # DJ CHANGED TO CONTAIN LOG FILES
    
    make_slurm_script(
        allCmdStr,
        scriptfile,
        jobname=jobname,
        logfile=logfile,
        ncpus=2,
        memsize=memperjob,
        walltime=timeperjob,)

    if dummy:
        print(f"sbatch {scriptfile}")
        jobid = None
    else:
        result = subprocess.run(
            ["sbatch", "--parsable", scriptfile],
            capture_output=True,
            text=True,
            check=True,)
        jobid = result.stdout.strip()
        print(f"job: {jobid} submitted")

    return jobid, logfile
    
##############################################################################
def get_job_exit_status(jobid):

    result = subprocess.run(
        [
            "sacct",
            "-j",
            str(jobid),
            "--format=State",
            "--parsable2",
            "--noheader",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    states = [
        line.strip().split("|")[0]
        for line in result.stdout.splitlines()
        if line.strip()]

    if not states:
        return "UNKNOWN"

    return states[0]


#################################################################################
def submit_archive_jobs(config,cwd,memperjob=20,timeperjob=20,dummy=False):

    proc_dir = Path(config["directories"]["outdr_proc"])

    tif_file = next(
        (
            f
            for f in proc_dir.iterdir()
            if (
                f.is_file()
                and "bb0" in f.name.lower()
                and f.suffix.lower() == ".tif"
            )
        ),
        None,)

    if tif_file is None:
        raise FileNotFoundError(
            f"No bb0 tif found in {proc_dir}")

    fn_basename = "_".join(tif_file.stem.split("_")[:4])

    archives = [
        ("ba2_run", fn_basename.replace("bb0", "ba2")),
        ("ba3_run", fn_basename.replace("bb0", "ba3")),]
    
    for idx, (prefix, archive_name) in enumerate(archives):
    
        cmd = build_cmd(
            f"TODO change this "
            f"{cwd}/build_data_archives.py",
            indir1=config["directories"]["indir"],
            indir2=config["directories"]["outdr_proc"],
            ba2_fname=archive_name,
            chunk_s=config["processing"]["chunk_s"],
        )
    
        if config["processing"]["save_as_zip"]:
            cmd += " --save_as_zip"
    
        jobid, logfile = submit_slurm_job(
            cmd,
            config,
            idx,
            pref=prefix,
            memperjob=memperjob,
            timeperjob=timeperjob,
            add_container=False,
            dummy=dummy,
        )
    
        if jobid is not None:
            job_ids.append(jobid)

#############################################################################


