"""Batch scheduler backends.

Each backend knows how to write a job script, submit it, and report whether a
job has finished and succeeded. PBS and Slurm are provided as examples. To add
another scheduler, subclass ``Scheduler`` and register it in ``SCHEDULERS``.

Units follow the workflow: ``memsize`` is in GB and ``walltime`` is in whole
hours.
"""

import os
import re
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path

# Conservative whitelist: job names end up in a script header and on a command line.
_JOBNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class Scheduler(ABC):
    """Interface used by ``submit_jobs.py``."""

    name = ""
    submit_command = ""  # shown in dummy runs

    @abstractmethod
    def _directives(self, jobname, logfile, ncpus, memsize, hours):
        """Return the scheduler-specific script header lines."""

    def _preamble(self):
        """Lines written between the header and the user's commands."""
        return ["set -e"]

    @abstractmethod
    def submit(self, scriptfile):
        """Submit ``scriptfile`` and return the job ID string."""

    @abstractmethod
    def is_finished(self, jobid):
        """Return True once the job is no longer queued or running."""

    @abstractmethod
    def succeeded(self, jobid, logfile):
        """Return True if the finished job completed successfully."""

    def make_script(
        self, cmds, scriptfile, jobname, logfile=None, ncpus=1, memsize=20, walltime=20
    ):
        """Write an executable job script to ``scriptfile`` and return its path."""
        if not _JOBNAME_RE.match(str(jobname)):
            raise ValueError(f"invalid job name: {jobname!r}")
        ncpus, memsize, hours = int(ncpus), int(memsize), int(walltime)
        if min(ncpus, memsize, hours) < 1:
            raise ValueError("ncpus, memsize and walltime must be positive")

        lines = ["#!/bin/bash"]
        lines += self._directives(jobname, logfile, ncpus, memsize, hours)
        lines += [""] + self._preamble() + [cmds, ""]

        path = Path(scriptfile)
        # Owner and group only; the file is created with these permissions.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o750)
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(lines))
        return str(path)


class PBS(Scheduler):
    """PBS backend (``qsub`` / ``qstat``)."""

    name = "PBS"
    submit_command = "qsub"

    def __init__(self, log_wait_attempts=20, log_wait_seconds=10):
        # Log files can take a while to appear after a job ends.
        self.log_wait_attempts = log_wait_attempts
        self.log_wait_seconds = log_wait_seconds

    def _directives(self, jobname, logfile, ncpus, memsize, hours):
        lines = [
            f"#PBS -N {jobname}",
            f"#PBS -l ncpus={ncpus}",
            f"#PBS -l mem={memsize}gb",
            f"#PBS -l walltime={hours}:00:00",
        ]
        if logfile is not None:
            # stdout and stderr go to the same file
            lines += [f"#PBS -o {logfile}", "#PBS -j oe"]
        return lines

    def _preamble(self):
        # The EXIT trap writes the job's exit status to the log; succeeded()
        # reads the "ExitStatus:" line.
        return ["trap 'echo \"ExitStatus: $?\"' EXIT", "set -e"]

    def submit(self, scriptfile):
        result = subprocess.run(
            ["qsub", str(scriptfile)], capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    def is_finished(self, jobid):
        # qstat exits non-zero and writes to stderr when it no longer knows the
        # job, so a failure here is expected and check=False is deliberate.
        result = subprocess.run(
            ["qstat", "-J", str(jobid)], check=False, capture_output=True, text=True
        )
        return bool(result.stderr)

    def succeeded(self, jobid, logfile):
        for _ in range(self.log_wait_attempts):
            if Path(logfile).exists():
                break
            time.sleep(self.log_wait_seconds)
        else:
            raise FileNotFoundError(f"log file not found: {logfile}")

        marker = "ExitStatus:"
        status = None
        with open(logfile, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith(marker):
                    status = int(line[len(marker) :])
        if status is None:
            raise RuntimeError(f"no '{marker}' line in {logfile}")
        return status == 0


class Slurm(Scheduler):
    """Slurm backend (``sbatch`` / ``sacct``)."""

    name = "SLURM"
    submit_command = "sbatch"

    _ACTIVE_STATES = ("PENDING", "RUNNING", "CONFIGURING", "COMPLETING")

    def _directives(self, jobname, logfile, ncpus, memsize, hours):
        lines = [
            f"#SBATCH --job-name={jobname}",
            f"#SBATCH --cpus-per-task={ncpus}",
            f"#SBATCH --mem={memsize}G",
            f"#SBATCH --time={hours}:00:00",
        ]        
        if logfile is not None:
            lines += [  f"#SBATCH --output={logfile}",
                        f"#SBATCH --error={logfile.with_suffix('.err')}",]
        return lines

    def submit(self, scriptfile):
        result = subprocess.run(
            ["sbatch", "--parsable", str(scriptfile)],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()

    def _state(self, jobid):
        result = subprocess.run(
            ["sacct", "-j", str(jobid), "--format=State", "--parsable2", "--noheader"],
            capture_output=True,
            text=True,
            check=True,
        )
        states = [line.strip().split("|")[0] for line in result.stdout.splitlines()]
        states = [s for s in states if s]
        return states[0].upper() if states else "UNKNOWN"

    def is_finished(self, jobid):
        return not any(s in self._state(jobid) for s in self._ACTIVE_STATES)

    def succeeded(self, jobid, logfile):
        return self._state(jobid) == "COMPLETED"


SCHEDULERS = {"PBS": PBS, "SLURM": Slurm}


def get_scheduler(name):
    """Return a scheduler instance for ``name`` (case-insensitive)."""
    try:
        return SCHEDULERS[str(name).upper()]()
    except KeyError:
        raise ValueError(
            f"Unknown scheduler {name!r}; choose from {sorted(SCHEDULERS)}"
        ) from None
