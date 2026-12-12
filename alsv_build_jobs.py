#!/usr/bin/env python3

import sys
import subprocess
from pathlib import Path

import numpy as np
import tomli_w
import tomli
import argparse
import os
import time

STAGECODES = ['bb0', 'bb1', 'bb2', 'bb3', 'bb4', 'bb5', 'bb8', 
              'bb9', 'bba', 'bbb', 'bbc', 'bbd', 'bbe', 'bbh',
              'bbi','bbm','bbn']

############################################################################################################################
# populate the command for each processing step
# these are written in current order

def build_cmd(script, *args, **kwargs):
    cmd = [script]

    for arg in args:
        cmd.append(str(arg))

    for key, value in kwargs.items():
        if value is not None:
            cmd.extend([f"--{key}", str(value)])

    return " ".join(cmd)

def get_projectsummarystats_cmd(config):
    """
    alsv_projectsummarystats.py [-h] [--indir INDIR]
    """
    cmd = build_cmd(
        "alsv_projectsummarystats.py",
        indir=config["directories"]["indir"])    
    return cmd

def get_lidar_standardisation_cmd(config):
    """
    alsv_lidar_standardisation.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--skipexisting] --outdir OUTDIR
                                     [--minlasversion MINLASVERSION] [--noparallelread] --intilesize INTILESIZE
                                     [--outtilesize OUTTILESIZE] [--epsg EPSG] [--ss SS] --ii II [--pp PP] --project PROJECT --year
                                     YEAR [--excludeclasses EXCLUDECLASSES] [--minz MINZ] [--maxz MAXZ] [--binsize BINSIZE]
    """
    cmd = build_cmd(
            "alsv_lidar_standardisation.py",
            indir=config["directories"]["indir"],
            outdir=config["directories"]["outdr_proc"],
            minlasversion=f"{config["drivers"]["minlasversion"][0]}.{config["drivers"]["minlasversion"][1]}",
            intilesize=int(config["project_details"]["intilesize"]),
            outtilesize=int(config["resolutions"]["outtilesize"]),
            epsg=config["project_details"]["epsg"],
            ss=config["project_details"]["ss"],
            ii=config["project_details"]["ii"],
            pp=config["project_details"]["pp"],
            project=config["project_details"]["project"],
            year=config["project_details"]["year"],
            minz=config["thresholds"]["minz"],
            maxz=config["thresholds"]["maxz"],
            binsize=config["resolutions"]["binsize"],)
    return cmd
    

def get_addhag_cmd(config):
    """
    alsv_addhag.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--tilesize TILESIZE] [--binmargin BINMARGIN]
                      [--noparallelread]
    """
    cmd = build_cmd(
        "alsv_addhag.py",
        indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        binmargin=config["resolutions"]["binmargin"],)
    return cmd
     
def get_tile_products_cmd(config):
    """
    alsv_tile_products.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--skipexisting] --tilesize TILESIZE
                             [--pixsize PIXSIZE] [--pcntile_pixsize PCNTILE_PIXSIZE] [--fpc_pixsize FPC_PIXSIZE]
                             [--split_fpc | --no-split_fpc] [--binmargin BINMARGIN] [--noparallelread] [--driver DRIVER]
                             [--reporttimings]
    """
    cmd = build_cmd(
        "alsv_tile_products.py",
        indir=config["directories"]["outdr_proc"],        
        tilesize=int(config["resolutions"]["outtilesize"]),
        pixsize=config["resolutions"]["pixsize"],
        pcntile_pixsize=config["resolutions"]["pcntile_pixsize"],
        fpc_pixsize=config["resolutions"]["fpc_pixsize"],
        binmargin=config["resolutions"]["binmargin"],
        driver=config["drivers"]["driver"],
    ) 
    return cmd

def get_dem_gapfill_cmd(config):

    """
     alsv_dem_gapfill.py [-h] [--tilesize TILESIZE] [--skipexisting] [--tilemargin TILEMARGIN] [--clumpborder CLUMPBORDER]
                           [--demfile DEMFILE] [--indir INDIR] [--groupMofN M N] [--pixsize PIXSIZE] [--driver DRIVER]
    """
    cmd = build_cmd(
        "alsv_dem_gapfill.py",
        indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        pixsize=config["resolutions"]["pixsize"],
        clumpborder=config["thresholds"]["clumpborder"],
        tilemargin=config["thresholds"]["tilemargin"],
        driver=config["drivers"]["driver"],
    )
    return cmd
  

def get_canopyheightmodel_cmd(config):
    """
    alsv_canopyheightmodel.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--tilesize TILESIZE] [--pixsize PIXSIZE]
                                 [--binmargin BINMARGIN] [--minhag MINHAG] [--maxhag MAXHAG] [--noparallelread] [--driver DRIVER]
                                 [--skipexisting]
    """
    cmd = build_cmd(
        "alsv_canopyheightmodel.py",
        indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        pixsize=config["resolutions"]["chm_pixsize"],
        binmargin=config["resolutions"]["binmargin"],
        minhag=config["thresholds"]["minhag"],
        maxhag=config["thresholds"]["maxhag"],
        driver=config["drivers"]["driver"],)
    return cmd
   
    

def get_product_mosaic_cmd(config):
    """
    alsv_product_mosaic.py [-h] --indir INDIR [--outdir OUTDIR] [--skipexisting] [--pixsize PIXSIZE]
                              [--pcntile_pixsize PCNTILE_PIXSIZE] [--fpc_pixsize FPC_PIXSIZE] [--chm_pixsize CHM_PIXSIZE]
                              [--stagecode STAGECODE] [--driver DRIVER]
    """
    cmd = build_cmd(
        "alsv_product_mosaic.py",
        indir=config["directories"]["outdr_proc"],
        outdir=config["directories"]["outdr_mos"],
        pixsize=config["resolutions"]["pixsize"],
        pcntile_pixsize=config["resolutions"]["pcntile_pixsize"],
        fpc_pixsize=config["resolutions"]["fpc_pixsize"],
        chm_pixsize=config["resolutions"]["chm_pixsize"],
        driver=config["drivers"]["driver"],)    
    return cmd

def get_flowacc_cmd(config, demfile):
    """
    alsv_flowacc.py [-h] [--outfile OUTFILE] [--degradefactor DEGRADEFACTOR]
                       [--method {D8,D4,Rho8,Rho4,Quinn,Freeman,Holmgren,Dinf}] [--driver DRIVER]
                       infile
    """

    directory = Path(config["directories"]["outdr_proc"])
    demfile = None    
                    
    cmd = build_cmd(
        "alsv_flowacc.py",
        demfile,
        method=config["processing"]["flowacc_m"],
        driver=config["drivers"]["driver"],
        degradefactor=config["processing"]["degradefactor"],
    )
    return cmd

############################################################################################################################
############################################################################################################################

def get_number_jobs(config):

    flist = Path(config["directories"]["indir"]).joinpath(config["project_details"]["laz_flist"])
    with flist.open() as f:
        nfiles = sum(1 for _ in f)

    return int(np.ceil(nfiles / config["processing"]["filesperjob"]))
############################################################################################################################

def getCmdargs(inputargs):

    p = argparse.ArgumentParser()
    p.add_argument("--toml", help="alsv project toml file; fullpath+fname")
    cmdargs = p.parse_args()
    
    required_args = ['toml']
    for argname in required_args:
        arg = cmdargs.__dict__.get(argname)
        if arg is None:
            raise argparse.ArgumentError(None, f"argument '--{argname}' is mandatory")
    return cmdargs


def get_cmds(config):
    
    demfile = "" ## temp
    cmds = {
        "project_summary": get_projectsummarystats_cmd(config),
        "lidar_standardisation": get_lidar_standardisation_cmd(config),
        "addhag": get_addhag_cmd(config),
        "tile_products": get_tile_products_cmd(config),
        "dem_gapfill": get_dem_gapfill_cmd(config),
        "alsv_canopyheightmodel": get_canopyheightmodel_cmd(config),
        "product_mosaic": get_product_mosaic_cmd(config),
        "flowacc": get_flowacc_cmd(config, demfile),
    }
    return cmds

def get_groupMofN_option():
    """
    return dict indicating whether to create a series of batch jobs
    using "groupMofN" option
    """
    groupMofN_op = {
        "project_summary": False,
        "lidar_standardisation": True,
        "addhag": True,
        "tile_products":True,
        "dem_gapfill": True,
        "alsv_canopyheightmodel": True,
        "product_mosaic": False,
        "flowacc": False,
    }
    return groupMofN_op


#################################################################################
## CREATE LOOP FOR DEFINING BATACH JOBS
def batch_job(cmd,job_cmds,groupMofN_test,config):

    N = get_number_jobs(config)
    job_cmd =[]
    
    if groupMofN_test[cmd]:
        for idx, nj in enumerate(range(1,N+1,1)):
            batch_cmd = job_cmds[cmd]
            batch_cmd += f" --groupMofN {nj} {N}"           
            job_cmd.append(batch_cmd)
    else:
        if cmd=="product_mosaic":
            for s_code in STAGECODES:
                batch_cmd = job_cmds[cmd]
                batch_cmd += f" --stagecode {s_code}"                
                job_cmd.append(batch_cmd)
        else:           
            job_cmd.append(job_cmds[cmd])

    return job_cmd
#################################################################################
#################################################################################
def generate_cmd2submit(args=None):
    """Main entry point allowing external calls

    Args:
        args ([str]): command line parameter list
    """
    if args is None:
        args = sys.argv[1:]
    cmdargs = getCmdargs(args) 
    with open(cmdargs.toml, "rb") as f:
        config = tomli.load(f)
    job_cmds = get_cmds(config)
    groupMofN_test = get_groupMofN_option()
    
    jobs2submit = {
        "project_summary": batch_job("project_summary",job_cmds,groupMofN_test,config),
        "lidar_standardisation": batch_job("lidar_standardisation",job_cmds,groupMofN_test,config),
        "addhag": batch_job("addhag",job_cmds,groupMofN_test,config),
        "tile_products":batch_job("tile_products",job_cmds,groupMofN_test,config),
        "dem_gapfill": batch_job("dem_gapfill",job_cmds,groupMofN_test,config),
        "alsv_canopyheightmodel": batch_job("alsv_canopyheightmodel",job_cmds,groupMofN_test,config),
        "product_mosaic": batch_job("product_mosaic",job_cmds,groupMofN_test,config),
        "flowacc": batch_job("flowacc",job_cmds,groupMofN_test,config),
    }

    return jobs2submit
    
if __name__ == "__main__":
    generate_cmd2submit()





