"""@Author: Jean Morris
@Date: 15/02/2023
@Location: Imperial College London
@Description: Script for plotting magnetic field data
"""

import datetime
import os
import re
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cdflib
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np


#####################################################
@lru_cache(maxsize=128)
def filter_latest_versions(search_paths_tuple):
    """Cached version of filter_latest_versions"""
    files = []
    for path in search_paths_tuple:
        path_obj = Path(path)
        if path_obj.exists():
            # Use pathlib for faster file operations
            cdf_files = list(path_obj.glob("*.cdf"))
            files.extend([str(f) for f in cdf_files])

    if not files:
        print("No CDF Files found")
        return []

    answer = set()
    for fname in files:
        name, version = fname.rsplit(".", 1)[0].rsplit("_", 1)
        if version.startswith("V"):  # this is a versioned file
            answer.add(
                max(
                    (
                        fname
                        for fname in files
                        if fname.startswith(name)
                        and not fname.rsplit(".", 1)[0].endswith("d")
                    ),
                    key=lambda fname: int(
                        fname.rsplit(".", 1)[0].rsplit("_", 1)[1].strip("V")
                    ),
                )
            )
        else:
            answer.add(fname)
    return sorted(answer)


def _get_search_paths(base_path, start, end, product_level, product_type, file_type):
    """Generate search paths for CDF files."""
    years = range(start.year, end.year + 1)
    search_paths = []
    for year in years:
        path = os.path.join(
            base_path,
            f"solo_{product_level}_mag-{file_type}{product_type}",
            str(year),
        )
        search_paths.append(path)
    return search_paths


def _validate_product_level(product_level):
    """Validate product level and return Z variables keys."""
    accepted_product_levels = ["L0", "L1", "L2"]
    if product_level not in accepted_product_levels:
        raise ValueError("File type not recognised")

    if product_level == "L2":
        return [
            "VECTOR_TIME_RESOLUTION",
            "VECTOR_RANGE",
            "QUALITY_BITMASK",
            "QUALITY_FLAG",
        ]
    elif product_level == "L1":
        return ["VECTOR_TIME_RESOLUTION"]
    else:
        return []


@lru_cache(maxsize=256)
def _parse_file_date(file_path, file_type):
    """Extract date from file path - cached version."""
    date_regex = re.compile(r"\d+")
    try:
        date_match = date_regex.findall(os.path.basename(file_path))
        date_str = (
            date_match[2] if file_type == "rtn-normal-1-minute" else date_match[1]
        )
        return datetime.datetime.strptime(date_str, "%Y%m%d")
    except (IndexError, ValueError):
        return None


def _process_cdf_file_worker(args):
    """Worker function for parallel processing of CDF files."""
    file_path, file_type, product_level, z_vars_keys, return_z_vars, start, end = args

    # Parse and validate file date first (lightweight operation)
    file_date = _parse_file_date(file_path, file_type)
    if file_date is None or not (start <= file_date <= end):
        return None

    try:
        cdf_data_object = cdflib.CDF(file_path)
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
        return None

    try:
        # Extract time data
        cdf_data_epoch = cdf_data_object.varget("EPOCH")
        time_data = cdflib.epochs.CDFepoch().to_datetime(cdf_data_epoch)

        # Extract magnetic field data
        variable_name = (
            f"B_{file_type[:3].upper()}_URF"
            if product_level == "L1"
            else f"B_{file_type[:3].upper()}"
        )
        magnetic_data = cdf_data_object.varget(variable_name)

        # Extract Z variables if requested
        z_vars_data = {}
        if return_z_vars and z_vars_keys:
            for var in z_vars_keys:
                z_vars_data[var] = cdf_data_object.varget(var)

        # Log file info
        date_md = datetime.datetime.utcfromtimestamp(
            os.path.getmtime(file_path)
        ).strftime("%Y-%m-%d %H:%M:%S")
        print(
            f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} Processed file: "
            f"{os.path.basename(file_path)} - Date file last modified: {date_md}"
        )

        return {
            "time_data": time_data,
            "magnetic_data": magnetic_data,
            "z_vars_data": z_vars_data,
            "file_path": file_path,
        }

    except KeyError as e:
        print(f"Missing variable in file {file_path}: {e}")
        return None


def cdf_data_extraction(
    start,
    end,
    base_path,
    product_level,
    product_type,
    file_type,
    return_z_vars=False,
    max_workers=None,
    use_threading=True,
):
    """
    Extracts magnetic field data from CDF files within a specified date range.
    Optimized version with parallel processing.

    Args:
        start (datetime): Start date for data extraction.
        end (datetime): End date for data extraction.
        base_path (str): Base path where CDF files are located.
        product_level (str): Product level of the data (e.g., "L0", "L1", "L2").
        product_type (str): Type of product, e.g., "internal" or "archive".
        file_type (str): Type of file to search for, e.g., "rtn-normal-1-minute".
        return_z_vars (bool): Whether to return additional Z variables.
        max_workers (int): Maximum number of parallel workers. If None, uses CPU count.
        use_threading (bool): Use ThreadPoolExecutor if True, ProcessPoolExecutor if False.

    Returns:
        tuple: A tuple containing:
            - data_BB (np.ndarray): Magnetic field data in the specified format.
            - mag_BB (np.ndarray): Magnitude of the magnetic field.
            - cdf_data_time (np.ndarray): Timestamps corresponding to the data.
            - z_vars_dict (dict, optional): Dictionary of Z variables if requested.
    """
    print("Searching for mag files in: " + base_path)

    # Validate product level and get Z variables keys
    try:
        z_vars_keys = _validate_product_level(product_level)
    except ValueError as e:
        print(str(e))
        return None

    # Get search paths and files
    search_paths = _get_search_paths(
        base_path, start, end, product_level, product_type, file_type
    )

    # Convert to tuple for caching
    search_paths_tuple = tuple(search_paths)
    files = filter_latest_versions(search_paths_tuple)

    if not files:
        print("No files found.")
        return None

    print(
        f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} Reading magnetic data from {len(files)} files in parallel"
    )

    # Prepare arguments for parallel processing
    args_list = [
        (file_path, file_type, product_level, z_vars_keys, return_z_vars, start, end)
        for file_path in files
    ]

    # Initialize data containers
    cdf_data_time = []
    data_BB = []
    z_vars_dict = {var: [] for var in z_vars_keys} if return_z_vars else None

    # Process files in parallel
    executor_class = ThreadPoolExecutor if use_threading else ProcessPoolExecutor
    with executor_class(max_workers=max_workers) as executor:
        results = executor.map(_process_cdf_file_worker, args_list)

        for result in results:
            if result is not None:
                cdf_data_time.extend(result["time_data"])
                data_BB.append(result["magnetic_data"])

                if return_z_vars and result["z_vars_data"]:
                    for var in z_vars_keys:
                        if var in result["z_vars_data"]:
                            z_vars_dict[var].append(result["z_vars_data"][var])

    # Check if any data was found
    if not cdf_data_time:
        print("No data found for given date range - check dates and file type")
        return None

    print(
        f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} Processing complete, combining data arrays"
    )

    # Convert to numpy arrays - use more efficient array operations
    cdf_data_time = np.array(cdf_data_time, dtype="datetime64")

    # Pre-allocate array for better performance
    if data_BB:
        total_rows = sum(arr.shape[0] for arr in data_BB)
        num_cols = data_BB[0].shape[1]
        combined_data = np.empty((total_rows, num_cols), dtype=data_BB[0].dtype)

        current_idx = 0
        for arr in data_BB:
            next_idx = current_idx + arr.shape[0]
            combined_data[current_idx:next_idx] = arr
            current_idx = next_idx

        data_BB = combined_data

    # Vectorized magnitude calculation
    mag_BB = np.sqrt(np.sum(data_BB[:, :3] ** 2, axis=1))

    # Concatenate Z variables if requested
    if return_z_vars and z_vars_dict:
        for var in z_vars_dict:
            if z_vars_dict[var]:  # Check if list is not empty
                z_vars_dict[var] = np.concatenate(z_vars_dict[var])
        return data_BB, mag_BB, cdf_data_time, z_vars_dict
    else:
        return data_BB, mag_BB, cdf_data_time


def Brtn_magnitude(vector):
    """Optimized magnitude calculation using vectorized operations."""
    return np.sqrt(np.sum(vector[:, :3] ** 2, axis=1))
