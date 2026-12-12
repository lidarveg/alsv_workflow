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

from rss_da import batchque

from alsv_workflow.alsv_build_jobs import build_cmd
from alsv_workflow import run_alsv_project

####################################################################################################
####################################################################################################
# submit 

def run_wkf_step(step_name, pref, config, job_cmds, log_dir, cmdargs,wait_time=150, sleep_time=150,timeperjob=20,memperjob=20):
    """
    """
    fn_status = Path(log_dir) / f"{step_name}_success.txt"

    if fn_status.exists() and not cmdargs.overwrite:
        print(f"{step_name} Already Successfully Run")
        return

    print(f"{step_name} is now running")
    
    job_ids = []
    logfiles = []

    for idx, cmd in enumerate(job_cmds[step_name]):
        jobid, logf = submit_job(
            cmd,
            config,
            idx,
            pref=pref,
            dummy=cmdargs.dummy,
        )
        job_ids.append(jobid)
        logfiles.append(logf)

    time.sleep(sleep_time)
    wait_for_jobs(job_ids, wait_time=wait_time)
    check_exit_status(logfiles, fn_status)


####################################################################################################
####################################################################################################

def submit_job(cmd,config,ct, pref="",memperjob=20, timeperjob=20,dummy=False):
    
    indir = Path(config["directories"]["indir"])
    os.chdir(indir)
    maincmd = run_alsv_project.get_proCmd(cmd,config)
    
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

    batchque.makeJobScript(
        allCmdStr,
        scriptfile,
        usetemp=False,
        jobname=jobname,
        logfile=logfile,
        ncpus=2, # limit over stacking of jobs on one node?
        memsize=memperjob,
        walltime=timeperjob,
    ) 
    
    if dummy:
        print(f"qsub {scriptfile}")
    else:
        jobid = batchque.submitJobScript(scriptfile)
        print(f"job: {jobid} submitted to batch queue")
        
    return jobid,logfile

####################################################################################################

def get_cmdl(indir, maincmd,config):
    cmdList = [
        "export GDAL_CACHE_MAX=1024",
        "export GDAL_MAX_DATASET_POOL_SIZE=500",
        "module load apptainer || true",     
        "cd {}".format(indir),
        maincmd,
    ]
    return cmdList

#######################################################
## MANAGEMENT OF BATCH JOBS (PBS example)
def check_job_status(job_id):
    process = subprocess.Popen(['qstat', '-J', job_id], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = process.communicate()
    if err:
        return "completed"
    else:
        return "running"
    
def wait_for_jobs(job_ids, wait_time=300):
    """
    check the status of running PBS jobs
    """
    running_jobs = list(job_ids)        
    while running_jobs:
        finished_jobs = []        
        for job_id in running_jobs:            
            status = check_job_status(job_id)            
            if status == "completed":
                finished_jobs.append(job_id)        
        for job_id in finished_jobs:
            running_jobs.remove(job_id)        
        if running_jobs:
            time.sleep(wait_time)
####################################################################################################

def check_exit_status(logfiles,fn_status):
    """
    once PBS jobs have finished - check their exit status
    """
    
    if fn_status.exists():
        fn_status.unlink()
        
    for fn in logfiles:
        for _ in range(20):  # files can take a while to appear; try for up to 200 seconds
            if Path(fn).exists():
                break
            time.sleep(10)
        else:
            raise FileNotFoundError(f"File not found after 10 attempts: {fn}")
            
        txtf = np.array([i.strip() for i in open(fn, "r").readlines()])
        check='ExitStatus:'
        for row in txtf:
            if row.startswith(check):
                exit_status = int(row.split(check)[1])
        try:
            assert exit_status==0, f"exit status err {fn}"
        except AssertionError as err:
            raise err
    
    fn_status.touch() 


####################################################################################################
# A BIT MESSY BUT NEED TO SUBMIT JOBS DIRECTLY FROM WORKFLOW
def submit_archive_jobs(config,cwd,memperjob=20,timeperjob=20,dummy=False):
    """
    submit a job for building the ba2 and ba2 archives
    """
    proc_dir = Path(config["directories"]["outdr_proc"])

    tif_file = next(
        (   f
            for f in proc_dir.iterdir()
            if f.is_file()
            and "bb0" in f.name.lower()
            and f.suffix.lower() == ".tif"
        ),
        None,)

    if tif_file is None:
        raise FileNotFoundError(
            f"No bb0 tif found in {proc_dir}")

    fn_basename = "_".join(tif_file.stem.split("_")[:4])

    archives = [
        ("ba2_run", fn_basename.replace("bb0", "ba2")),
        ("ba3_run", fn_basename.replace("bb0", "ba3")),]

    indir = Path(config["directories"]["indir"])

    if indir.name == "indexed_tiles":
        root_dir = indir.parent
    else:
        root_dir = indir

    sh_files_dir = root_dir / "sh_files"
    log_dir = root_dir / "log"

    sh_files_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    for prefix, archive_name in archives:

        maincmd = build_cmd(
            f" ################## NEEDS TO BE UPDATED / container ",
            f"{cwd}/build_data_archives.py",
            indir1=config["directories"]["indir"],
            indir2=config["directories"]["outdr_proc"],
            ba2_fname=archive_name,
            chunk_s=config["processing"]["chunk_s"],
        )

        if config["processing"]["save_as_zip"]:
            maincmd += " --save_as_zip"

        cmd_list = get_cmdl(indir, maincmd, config)
        all_cmd_str = "\n".join(cmd_list)

        jobname = f"{prefix}_0"

        scriptfile = sh_files_dir / f"{jobname}.sh"
        logfile = log_dir / f"{jobname}.log"

        batchque.makeJobScript(
            all_cmd_str,
            str(scriptfile),
            usetemp=False,
            jobname=jobname,
            logfile=str(logfile),
            ncpus=2,
            memsize=memperjob,
            walltime=timeperjob,)

        if dummy:
            print(f"qsub {scriptfile}")
        else:
            jobid = batchque.submitJobScript(str(scriptfile))
            print(f"job: {jobid} submitted to batch queue")

####################################################################################################
