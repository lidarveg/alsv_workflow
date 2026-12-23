"""Submit and monitor workflow jobs on any scheduler from ``schedulers.py``."""

import os
import shlex
import sys
import time
from pathlib import Path

from alsv_workflow.alsv_build_jobs import build_cmd

# Archive jobs run this package with the interpreter that launched the workflow.
# It must be visible from the compute nodes (for example on a shared filesystem).
ARCHIVE_CMD = f"{shlex.quote(sys.executable)} -m alsv_workflow.build_data_archives"

####################################################################################################


def get_cmdl(indir, maincmd, config):
    return [
        "export GDAL_CACHE_MAX=1024",
        "export GDAL_MAX_DATASET_POOL_SIZE=500",
        "module load apptainer || true",
        f"cd {indir}",
        maincmd,
    ]


def submit_job(
    scheduler,
    cmd,
    config,
    ct,
    pref="",
    memperjob=20,
    timeperjob=20,
    add_container=True,
    dummy=False,
):
    """Write a job script for ``cmd`` and submit it. Returns (jobid, logfile).

    ``jobid`` is None for dummy runs.
    """
    from alsv_workflow import run_alsv_project  # deferred: avoids a circular import

    indir = Path(config["directories"]["indir"])
    os.chdir(indir)
    maincmd = run_alsv_project.get_proCmd(cmd, config) if add_container else cmd

    all_cmds = "\n".join(get_cmdl(indir, maincmd, config))
    jobname = f"{pref}_{ct}"

    root_dir = indir.parent if indir.name == "indexed_tiles" else indir
    root_dir.mkdir(parents=True, exist_ok=True)
    sh_files_dir = root_dir / "sh_files"
    sh_files_dir.mkdir(exist_ok=True)
    log_dir = root_dir / "log"
    log_dir.mkdir(exist_ok=True)

    scriptfile = sh_files_dir / f"{jobname}.sh"
    logfile = log_dir / f"{jobname}.log"

    scheduler.make_script(
        all_cmds,
        scriptfile,
        jobname=jobname,
        logfile=logfile,
        ncpus=2,  # limit over stacking of jobs on one node?
        memsize=memperjob,
        walltime=timeperjob,
    )

    if dummy:
        print(f"{scheduler.submit_command} {scriptfile}")
        return None, str(logfile)
    
    jobid = scheduler.submit(scriptfile)
    print(f"job: {jobid} submitted to batch queue")
    return jobid, str(logfile)


def wait_for_jobs(scheduler, job_ids, wait_time=300):
    """Block until every job in ``job_ids`` has finished."""
    running = list(job_ids)
    while running:
        running = [j for j in running if not scheduler.is_finished(j)]
        if running:
            time.sleep(wait_time)


def run_wkf_step(
    scheduler,
    step_name,
    pref,
    config,
    job_cmds,
    log_dir,
    cmdargs,
    wait_time=150,
    sleep_time=150,
    timeperjob=20,
    memperjob=20,
):
    """Submit every job for one workflow step, wait, and record success."""
    fn_status = Path(log_dir) / f"{step_name}_success.txt"

    if fn_status.exists() and not cmdargs.overwrite:
        print(f"{step_name} already successfully run")
        return

    print(f"{step_name} is now running")
    if fn_status.exists():
        fn_status.unlink()

    job_ids, logfiles = [], []

    for idx, cmd in enumerate(job_cmds[step_name]):
        jobid, logfile = submit_job(
            scheduler,
            cmd,
            config,
            idx,
            pref=pref,
            memperjob=memperjob[idx],#memperjob,
            timeperjob=timeperjob,
            dummy=cmdargs.dummy,
        )
        if jobid is not None:
            job_ids.append(jobid)
        logfiles.append(logfile)

    if cmdargs.dummy:
        return

    # Give the scheduler time to register the jobs before polling.
    time.sleep(sleep_time)
    wait_for_jobs(scheduler, job_ids, wait_time=wait_time)

    for jobid, logfile in zip(job_ids, logfiles):
        if not scheduler.succeeded(jobid, logfile):
            raise RuntimeError(f"Job {jobid} failed; see {logfile}")

    fn_status.touch()


def submit_archive_jobs(scheduler, config, memperjob=20, timeperjob=20, dummy=False):
    """Submit jobs that build the ba2 and ba3 archives. Does not wait for them."""
    proc_dir = Path(config["directories"]["outdr_proc"])

    tif_file = next(
        (
            f
            for f in proc_dir.iterdir()
            if f.is_file() and "bb0" in f.name.lower() and f.suffix.lower() == ".tif"
        ),
        None,
    )
    if tif_file is None:
        raise FileNotFoundError(f"No bb0 tif found in {proc_dir}")

    fn_basename = "_".join(tif_file.stem.split("_")[:4])
    archives = [
        ("ba2_run", fn_basename.replace("bb0", "ba2")),
        ("ba3_run", fn_basename.replace("bb0", "ba3")),
    ]

    job_ids = []
    for idx, (prefix, archive_name) in enumerate(archives):
        cmd = build_cmd(
            ARCHIVE_CMD,
            indir1=config["directories"]["indir"],
            indir2=config["directories"]["outdr_proc"],
            ba2_fname=archive_name,
            chunk_s=config["processing"]["chunk_s"],
        )
        if config["processing"]["save_as_zip"]:
            cmd += " --save_as_zip"

        jobid, _ = submit_job(
            scheduler,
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
    return job_ids
