#!/usr/bin/env python3

import sys
from pathlib import Path
import laspy
import struct

import numpy as np
import tomli
import argparse

STAGECODES = [
    "bb0",
    "bb1",
    "bb2",
    "bb3",
    "bb4",
    "bb5",
    "bb8",
    "bb9",
    "bba",
    "bbb",
    "bbc",
    "bbd",
    "bbe",
    "bbh",
    "bbi",
    "bbm",
    "bbn",
]

VLR_USERID_JRSRP = "JRSRP Aust"
# Records for our square bin index.
VLR_RECORDID_BINSIZE = 1            # (float64, uint64)
VLR_RECORDID_BINBOUNDS = 2          # All uint64

MEMORY_OPTIONS = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256]

FLIST_TEST = {
    "project_summary": False,
    "lidar_standardisation": True,
    "addhag": True,
    "tile_products": True,
    "dem_gapfill": False,
    "alsv_canopyheightmodel": True,
    "product_mosaic": False,
    "flowacc": False,
}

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
    cmd = build_cmd(" alsv_projectsummarystats", indir=config["directories"]["indir"])
    return cmd


def get_lidar_standardisation_cmd(config):
    """
    alsv_lidar_standardisation.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--skipexisting] --outdir OUTDIR
                                     [--minlasversion MINLASVERSION] [--noparallelread] --intilesize INTILESIZE
                                     [--outtilesize OUTTILESIZE] [--epsg EPSG] [--ss SS] --ii II [--pp PP] --project PROJECT --year
                                     YEAR [--excludeclasses EXCLUDECLASSES] [--minz MINZ] [--maxz MAXZ] [--binsize BINSIZE]
    """
    cmd = build_cmd(
        "alsv_lidar_standardisation",
        ##indir=config["directories"]["indir"],
        outdir=config["directories"]["outdr_proc"],
        minlasversion=f"{config['drivers']['minlasversion'][0]}.{config['drivers']['minlasversion'][1]}",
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
        binsize=config["resolutions"]["binsize"],
        excludeclasses= ','.join(map(str, config["thresholds"]["excludeclasses"])),
    )

    return cmd


def get_addhag_cmd(config):
    """
    alsv_addhag.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--tilesize TILESIZE] [--binmargin BINMARGIN]
                      [--noparallelread]
    """
    cmd = build_cmd(
        "alsv_addhag",
        ##indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        binmargin=config["resolutions"]["binmargin"],
    )
    return cmd


def get_tile_products_cmd(config):
    """
    alsv_tile_products.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--skipexisting] --tilesize TILESIZE
                             [--pixsize PIXSIZE] [--pcntile_pixsize PCNTILE_PIXSIZE] [--fpc_pixsize FPC_PIXSIZE]
                             [--binmargin BINMARGIN] [--noparallelread] [--driver DRIVER]
                             [--reporttimings]
    """
    cmd = build_cmd(
        "alsv_tile_products",
        ##indir=config["directories"]["outdr_proc"],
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
        "alsv_dem_gapfill",
        indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        pixsize=config["resolutions"]["pixsize"],
        clumpborder=config["thresholds"]["clumpborder"],
        tilemargin=config["thresholds"]["tilemargin"],
        driver=config["drivers"]["driver"],)
    return cmd


def get_canopyheightmodel_cmd(config):
    """
    alsv_canopyheightmodel.py [-h] [--indir INDIR] [--infile INFILE] [--groupMofN M N] [--tilesize TILESIZE] [--pixsize PIXSIZE]
                                 [--binmargin BINMARGIN] [--minhag MINHAG] [--maxhag MAXHAG] [--noparallelread] [--driver DRIVER]
                                 [--skipexisting]
    """
    cmd = build_cmd(
        "alsv_canopyheightmodel",
       ## indir=config["directories"]["outdr_proc"],
        tilesize=int(config["resolutions"]["outtilesize"]),
        pixsize=config["resolutions"]["chm_pixsize"],
        binmargin=config["resolutions"]["binmargin"],
        minhag=config["thresholds"]["minhag"],
        maxhag=config["thresholds"]["maxhag"],
        driver=config["drivers"]["driver"],
    )
    return cmd


def get_product_mosaic_cmd(config):
    """
    alsv_product_mosaic.py [-h] --indir INDIR [--outdir OUTDIR] [--skipexisting] [--pixsize PIXSIZE]
                              [--pcntile_pixsize PCNTILE_PIXSIZE] [--fpc_pixsize FPC_PIXSIZE] [--chm_pixsize CHM_PIXSIZE]
                              [--stagecode STAGECODE] [--driver DRIVER]
    """
    cmd = build_cmd(
        "alsv_product_mosaic",
        indir=config["directories"]["outdr_proc"],
        outdir=config["directories"]["outdr_mos"],
        pixsize=config["resolutions"]["pixsize"],
        pcntile_pixsize=config["resolutions"]["pcntile_pixsize"],
        fpc_pixsize=config["resolutions"]["fpc_pixsize"],
        chm_pixsize=config["resolutions"]["chm_pixsize"],
        driver=config["drivers"]["driver"],
    )
    return cmd


def get_flowacc_cmd(config, demfile):
    """
    alsv_flowacc.py [-h] [--outfile OUTFILE] [--degradefactor DEGRADEFACTOR]
                       [--method {D8,D4,Rho8,Rho4,Quinn,Freeman,Holmgren,Dinf}] [--driver DRIVER]
                       infile
    """

    demfile = None

    cmd = build_cmd(
        "alsv_flowacc",
        demfile,
        method=config["processing"]["flowacc_m"],
        driver=config["drivers"]["driver"],
        degradefactor=config["processing"]["degradefactor"],
    )
    return cmd


############################################################################################################################
############################################################################################################################


def get_number_jobs(config):
    flist = Path(config["directories"]["indir"]).joinpath(
        config["project_details"]["laz_flist"]
    )
    with flist.open() as f:
        nfiles = sum(1 for _ in f)

    return int(np.ceil(nfiles / config["processing"]["filesperjob"]))


############################################################################################################################


def getCmdargs(inputargs):
    p = argparse.ArgumentParser()
    p.add_argument("--toml", help="alsv project toml file; fullpath+fname")
    cmdargs = p.parse_args(inputargs)

    required_args = ["toml"]
    for argname in required_args:
        arg = cmdargs.__dict__.get(argname)
        if arg is None:
            raise argparse.ArgumentError(None, f"argument '--{argname}' is mandatory")
    return cmdargs


def get_cmds(config):
    demfile = ""  ## temp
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

#################################################################################
## THREE OPTIONS FOR SUBMITTING JOBS
# 1.) SUBMIT SINGLE JOB
# 2.) JOBS OPTIMISED BY MEMORY AND VARY NUMBER of FILES
# 3.) M OF N OPTION

def batch_job(cmd, job_cmds,config,flists=None):

    
    N = get_number_jobs(config)
    job_cmd = {}

    if FLIST_TEST[cmd]:
        for sz in MEMORY_OPTIONS:
            if flists[f"{sz}"]:
                file_list = flists[f"{sz}"][0]
                if len(file_list)>=1:
                    batch_cmd = job_cmds[cmd]
                    batch_cmd += f" --flist {" ".join(map(str, file_list))}"                   
                    job_cmd[f"{sz}GB"] = batch_cmd
    else:
        job_cmd=[]
        if cmd == "dem_gapfill":
            for idx, nj in enumerate(range(1, N + 1, 1)):
                batch_cmd = job_cmds[cmd]
                batch_cmd += f" --groupMofN {nj} {N}"       
                job_cmd.append(batch_cmd)                
        if cmd == "product_mosaic":
            for s_code in STAGECODES:
                batch_cmd = job_cmds[cmd]
                batch_cmd += f" --stagecode {s_code}"     
                job_cmd.append(batch_cmd)                
        if cmd == "project_summary":            
            job_cmd.append(job_cmds[cmd])
        if cmd == "flowacc":            
            job_cmd.append(job_cmds[cmd])
            
    return job_cmd

##################################################################################

def get_mem_est(indir, tile_s):
    
    indir = Path(indir)
    infiles = list(Path(indir).glob("*.las")) or list(Path(indir).glob("*.laz"))
        
    raw_max_densities = {}
    file_mem_est = {}
    # Calculate maximum bin point count for each tile.
    for filename in infiles:
        name = Path(filename).name
        lazfile = indir / filename
        with laspy.open(lazfile) as reader:
            inVLRs = reader.header.vlrs
            npoints = reader.header.point_count
            bytes_per_point = reader.header.point_format.size                
            value = np.ceil(( npoints * bytes_per_point / 1024**3)*10 ) ## times four to account for laspy/recarray 
                                                                   ## and expansion
            max_file_mem = min(x for x in MEMORY_OPTIONS if x >= value)
            #print(f"Reading file memory estimate: {max_file_mem}GiB")
            file_mem_est[f"{name}"] = max_file_mem
            
    return file_mem_est
    
def get_max_densities(indir, tile_s):
    """
    ## reading in and uncompressing laz files is possibly the most mem intensive 
    operation. However - a highly uneven distribution of points could also result
    in higher memory requirements while processing. 
    
    Calculate the maximum bin point count for each LAZ tile, including
    its eight neighbouring tiles.

    Args:
        indir (str | Path): Directory containing the LAZ files.        
        tile_s (int): Tile size in coordinate units.

    Returns:
        dict[str, int]: Maximum point densitiy for each tile,
                        includes its 3x3 neighbourhood.
    """
        
    indir = Path(indir)
    infiles = list(Path(indir).glob("*.las")) or list(Path(indir).glob("*.laz"))
        
    raw_max_densities = {}    
    # Calculate maximum bin point count for each tile.
    for filename in infiles:
        name = Path(filename).name
        lazfile = indir / filename
        with laspy.open(lazfile) as reader:
            inVLRs = reader.header.vlrs
            npoints = reader.header.point_count
            bytes_per_point = reader.header.point_format.size                
                   
        bin_info_vlr_list = inVLRs.get_by_id(user_id=VLR_USERID_JRSRP,
                                         record_ids=[VLR_RECORDID_BINSIZE])
        if len(bin_info_vlr_list) > 0:
            # These are the newer, standard-conformant VLRs for the index
            bin_info_vlr = bin_info_vlr_list[0]
            bin_index_vlr_list = inVLRs.get_by_id(user_id=VLR_USERID_JRSRP,
                                                  record_ids=[VLR_RECORDID_BINBOUNDS])
            bin_index_vlr = bin_index_vlr_list[0]
            bin_info_format = "<dQ"
            binSize, nbins = struct.unpack(bin_info_format, bin_info_vlr.record_data)
            if nbins > 1:
                n_elements = int(nbins + 1)
                bin_index_format = f"<{n_elements}Q"
                newIdx = struct.unpack(bin_index_format, bin_index_vlr.record_data)
                newIdx = np.array(newIdx, dtype=np.int32)
        max_pts = (np.diff(newIdx).max() / binSize**2) if nbins > 0 else 0
        raw_max_densities[lazfile.name] = int(max_pts)

    # Calculate maximum density across each tile's 3x3 neighbourhood.
    file_max_densities = {}

    for filename in infiles:
        name = Path(filename).name
        parts = name.split("_")

        x_str, y_str = parts[1].split("ys")
        x = int(x_str.removeprefix("x"))
        y = int(y_str.split("z")[0])

        max_density = raw_max_densities[name]

        for dx in (-tile_s, 0, tile_s):
            for dy in (-tile_s, 0, tile_s):
                neighbour_xy = f"x{x + dx}ys{y + dy}"
                neighbour_name = "_".join(
                    [parts[0], neighbour_xy, *parts[2:]])
                max_density = max(max_density, raw_max_densities.get(neighbour_name, 0),)
        
        file_max_densities[f"{name}"] = max_density

    return file_max_densities

def split_list(files, n):
    return [files[i:i + n] for i in range(0, len(files), n)]

def jobs_by_memory(file_memory,dr):
    [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256]
        
    n_jobs={"4GB": 5,
            "8GB": 30,
            "12GB":	10,
            "16GB":	10,
            "24GB":	5,
            "32GB":	5,
            "48GB":	2,
            "64GB":	1,
            "96GB":	1,
            "128GB":1,
            "192GB":1,
            "256GB":1}
    jobs={}
    for memory, files_per_job in n_jobs.items():        
        filenames = [str(Path(dr).joinpath(name)) for name, mem in file_memory.items() if mem == int(memory.split("GB")[0])]
        job_lists = split_list(filenames,files_per_job)        
        jobs[f"{int(memory.split("GB")[0])}"]=job_lists

    return jobs
    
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
    
    file_mem_est = get_mem_est(config["directories"]["indir"], config["project_details"]["intilesize"])
    indir_flist = jobs_by_memory(file_mem_est,config["directories"]["outdr_proc"])
        
    file_mem_est = get_max_densities(config["directories"]["outdr_proc"], config["resolutions"]["outtilesize"])
    indexed_flist = jobs_by_memory(file_mem_est,config["directories"]["outdr_proc"])

    jobs2submit = {
        "project_summary": batch_job(
            "project_summary", job_cmds,  config),
        "lidar_standardisation": batch_job(
            "lidar_standardisation", job_cmds, config,flists=indir_flist),
        "addhag": batch_job("addhag", job_cmds, config,flists=indexed_flist),
        "tile_products": batch_job("tile_products", job_cmds, config,flists=indexed_flist),
        "dem_gapfill": batch_job("dem_gapfill", job_cmds, config),
        "alsv_canopyheightmodel": batch_job(
            "alsv_canopyheightmodel", job_cmds, config,flists=indexed_flist),
        "product_mosaic": batch_job("product_mosaic", job_cmds, config),
        "flowacc": batch_job("flowacc", job_cmds, config),}
   
    return jobs2submit


if __name__ == "__main__":
    generate_cmd2submit()

