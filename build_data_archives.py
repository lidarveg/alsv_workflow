#!/usr/bin/env python3

import sys
from pathlib import Path

import argparse
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
import tarfile

"""
Script for building ba2 and ba2 archives of las/laz tiles

Note: compressing las files is impractical.
"""


def getCmdargs(inputargs):
    p = argparse.ArgumentParser()
    p.add_argument("--indir1", help="directory containing raw als files")
    p.add_argument("--indir2", help="directory containing newly indexed files")
    p.add_argument(
        "--ba2_fname", help="ba2: fname prefix (e.g. apr8dr_projname_2026_ba2d5) "
    )
    p.add_argument(
        "--chunk_s",
        default=100,
        type=float,
        help="Size of archive chunk in GBs (default=%(default)s)",
    )
    p.add_argument(
        "--save_as_zip",
        default=False,
        action="store_true",
        help="Save as .zip rather than default tar.gz (default=%(default)s)",
    )

    cmdargs = p.parse_args()

    required_args = ["indir1", "indir2", "ba2_fname", "chunk_s"]
    for argname in required_args:
        arg = cmdargs.__dict__.get(argname)
        if arg is None:
            raise argparse.ArgumentError(None, f"argument '--{argname}' is mandatory")
    return cmdargs


def zip_in_chunks(files, outdir, prefix, max_size_gb=100, compress=True):
    max_size = max_size_gb * 1024**3
    outdir = Path(outdir)

    chunks = []
    current_chunk = []
    current_size = 0

    # Partition files into chunks
    for file in files:
        size = file.stat().st_size

        if current_chunk and current_size + size > max_size:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0

        current_chunk.append(file)
        current_size += size

    if current_chunk:
        chunks.append(current_chunk)

    total_zips = len(chunks)

    # Create zip archives
    for zip_num, chunk in enumerate(chunks, start=1):
        zip_path = outdir / f"{prefix}_{zip_num:03d}_of_{total_zips:03d}.zip"
        if compress:
            with ZipFile(
                zip_path,
                "w",
                compression=ZIP_DEFLATED,
                compresslevel=1,
            ) as zf:
                for file in chunk:
                    zf.write(file, arcname=file.name)
        else:
            with ZipFile(
                zip_path,
                "w",
                compression=ZIP_STORED,
            ) as zf:
                for file in chunk:
                    zf.write(file, arcname=file.name)


###################################################################################
def tar_in_chunks(files, outdir, prefix, max_size_gb=100):
    max_size = max_size_gb * 1024**3
    outdir = Path(outdir)

    chunks = []
    current_chunk = []
    current_size = 0

    # Partition files into chunks
    for file in files:
        size = file.stat().st_size

        if current_chunk and current_size + size > max_size:
            chunks.append(current_chunk)
            current_chunk = []
            current_size = 0

        current_chunk.append(file)
        current_size += size

    if current_chunk:
        chunks.append(current_chunk)

    total_archives = len(chunks)

    # Create TAR archives
    for archive_num, chunk in enumerate(chunks, start=1):
        archive_path = (
            outdir / f"{prefix}_{archive_num:03d}_of_{total_archives:03d}.tar"
        )

        with tarfile.open(archive_path, "w") as tf:
            for file in chunk:
                tf.add(file, arcname=file.name)

    return total_archives


###################################################################################
def build_archive(cmdargs):
    if "ba2" in cmdargs.ba2_fname:
        dr = cmdargs.indir1
    else:
        dr = cmdargs.indir2

    prefix = cmdargs.ba2_fname
    laslist = list(Path(dr).glob("*.las"))
    lazlist = list(Path(dr).glob("*.laz"))

    if cmdargs.save_as_zip:
        print("saving as zips")
        if len(laslist) > 0:
            zip_in_chunks(
                laslist,
                cmdargs.indir1,
                prefix,
                compress=False,
                max_size_gb=cmdargs.chunk_s,
            )
        else:
            zip_in_chunks(
                lazlist,
                cmdargs.indir1,
                prefix,
                compress=False,
                max_size_gb=cmdargs.chunk_s,
            )
    else:
        print("saving as tar")
        if len(laslist) > 0:
            tar_in_chunks(laslist, cmdargs.indir1, prefix, max_size_gb=cmdargs.chunk_s)
        else:
            tar_in_chunks(lazlist, cmdargs.indir1, prefix, max_size_gb=cmdargs.chunk_s)


def main(args=None):
    """Main entry point allowing external calls
    Args:
        args ([str]): command line parameter list
    """
    if args is None:
        args = sys.argv[1:]
    cmdargs = getCmdargs(args)

    build_archive(cmdargs)


if __name__ == "__main__":
    main()


###################################################################################
## too computationally slow
# def targz_in_chunks(files, outdir, prefix,max_size_gb=100):
#     max_size = max_size_gb * 1024**3
#     outdir = Path(outdir)

#     chunks = []
#     current_chunk = []
#     current_size = 0

#     # Partition files into chunks
#     for file in files:
#         size = file.stat().st_size

#         if current_chunk and current_size + size > max_size:
#             chunks.append(current_chunk)
#             current_chunk = []
#             current_size = 0

#         current_chunk.append(file)
#         current_size += size

#     if current_chunk:
#         chunks.append(current_chunk)

#     total_archives = len(chunks)

#     # Create TAR.GZ archives
#     for archive_num, chunk in enumerate(chunks, start=1):
#         archive_path = (
#             outdir
#             / f"{prefix}_{archive_num:03d}_of_{total_archives:03d}.tar.gz")

#         with tarfile.open(archive_path, "w:gz") as tf:
#             for file in chunk:
#                 tf.add(file, arcname=file.name)
