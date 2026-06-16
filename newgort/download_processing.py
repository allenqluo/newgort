import os
import pandas as pd
from glob import glob
import requests
import re
import time
import yaml
from tqdm import tqdm

###### This section is for parsing the downloaded data from neonutilities and then concatenating the csvs from different months into one single file for ############
###### the apparent individuals, mapping and tagging, plot locations files ##########################################################################################

# === Static File Patterns ===
FILE_PATTERNS = [
    "*vst_apparentindividual*.csv",
    "*vst_perplotperyear*.csv",
    "*vst_mappingandtagging*.csv"
]

def save_config_snapshot(config, logging_dir, filename):
    """
    Save the full config dictionary as a YAML file in logging_dir with the given filename.

    Parameters:
    - config: dict, the entire config data to save
    - logging_dir: str, folder path to save the config snapshot
    - filename: str, filename for the saved YAML (e.g. "vegprod_config.yaml")
    """
    os.makedirs(logging_dir, exist_ok=True)
    config_path = os.path.join(logging_dir, filename)

    with open(config_path, 'w') as f:
        yaml.safe_dump(config, f, sort_keys=False)

    return config_path

# === Main Function ===
def concat_vegprod_csvs(config):
    vegprod_base_dir = config["vegprod_base_dir"]
    concat_dir = config["concat_dir"]
    start_date = config["start_date"]
    end_date = config["end_date"]
    site_ids = config["site_ids"]
    logging_dir = config["logging_dir"]
    veg_prod_config_filename = config['vegprod_config_file']

    results = {}
    full_csvs = {}

    for site_id in site_ids:
        input_dir = os.path.join(vegprod_base_dir, site_id)
        save_dir = os.path.join(concat_dir, site_id)
        os.makedirs(save_dir, exist_ok=True)

        errors = []
        generated_files = {}

        # Filename bases and drop_dupes flags for each pattern
        filename_bases = ["appindv", "plotloc", "maptag"]
        drop_dupes_flags = [False, True, True]

        for pattern, filename_base, drop_dupes in zip(FILE_PATTERNS, filename_bases, drop_dupes_flags):
            df, err = process_csv_files(input_dir, pattern, drop_dupes=drop_dupes)
            if err:
                errors.append(err)
            elif df is not None:
                try:
                    filename = f"{site_id}_{filename_base}_{start_date}-{end_date}.csv"
                    file_path = os.path.join(save_dir, filename)
                    df.to_csv(file_path, index=False)
                    generated_files[f"{filename_base}_csv"] = file_path
                except Exception as e:
                    errors.append(f"Failed saving {filename_base} CSV: {e}")

        full_csvs[site_id] = generated_files
        results[site_id] = (len(errors) == 0, errors)

    # Use the helper to update and save config
    config_file = os.path.join(logging_dir, veg_prod_config_filename)
    success_update, update_error = update_config_with_generated_files(full_csvs, config_file)

    if not success_update:
        update_errors = [update_error]
    else:
        update_errors = []

    return results, update_errors 

def process_csv_files(input_dir, file_pattern, drop_dupes=False):
    """
    Generalized function to process CSV files matching a given pattern.

    Args:
        input_dir (str): Directory to search for CSV files.
        file_pattern (str): Glob pattern to match filenames.
        drop_dupes (bool): Whether to drop duplicate rows.

    Returns:
        pd.DataFrame or None: Combined DataFrame or None if no files found.
    """
    files = glob(os.path.join(input_dir, '**', file_pattern), recursive=True)
    if not files:
        return None, f"No files found for pattern '{file_pattern}'."

    dfs = []
    for file in files:
        try:
            dfs.append(pd.read_csv(file))
        except Exception as e:
            return None, f"Failed reading {file}: {e}"

    all_data = pd.concat(dfs, ignore_index=True)
    if drop_dupes:
        all_data = all_data.drop_duplicates()

    return all_data, None

def update_config_with_generated_files(full_csvs, config_path=None):
    """
    Update the config dictionary with generated CSV file paths under 'full_csvs'
    and optionally save the updated config to disk by merging with existing YAML content.

    If config_path is provided and the file exists, this function:
      - Loads the existing YAML config,
      - Merges the 'full_csvs' section with the provided data,
      - Preserves other existing config entries,
      - Writes back the updated config to the YAML file.

    If config_path is None or the file does not exist, it creates a new config structure
    containing 'full_csvs' and writes it to the specified path.

    Parameters:
    - config (dict): Original configuration dictionary (not directly saved, only used for potential merging).
    - full_csvs (dict): Dictionary mapping site IDs to their generated CSV file paths.
    - config_path (str or None): File path to the YAML configuration file to update/save.

    Returns:
    - tuple (bool, str or None): (success flag, error message or None if success)
        True and None if update and save were successful.
        False and error message string if an exception occurred.
    """
    try:
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r') as f:
                existing_config = yaml.safe_load(f) or {}
        else:
            existing_config = {}

        existing_config['full_csvs'] = {}

        for site_id, csv_files in full_csvs.items():
            existing_config['full_csvs'][site_id] = csv_files

        if config_path:
            with open(config_path, 'w') as f:
                yaml.safe_dump(existing_config, f, sort_keys=False)

        return True, None
    except Exception as e:
        return False, str(e)

########################################################################################################################################################################

###### This section reads the subplot locations obtained from NEON API and saves to csv ################################################################################

def get_subplot_locations(site, base_url='https://data.neonscience.org/api/v0/locations/'):
    errors = []
    filtered = []

    def fetch_json(url):
        try:
            response = requests.get(url)
            response.raise_for_status()
            return response.json(), None
        except requests.exceptions.RequestException as e:
            return None, f"Request error for {url}: {e}"

    def get_plot_urls(site_json):
        try:
            return [url for url in site_json['data']['locationChildrenUrls'] if re.search(r'\.vst.*', url)]
        except (KeyError, TypeError) as e:
            errors.append(f"Error extracting plot URLs from site JSON: {e}")
            return []

    def get_subplot_urls(plot_urls):
        subplot_urls = []
        for plot_url in plot_urls:
            plot_json, err = fetch_json(plot_url)
            if err:
                errors.append(f"Failed to fetch plot URL {plot_url}: {err}")
                continue
            try:
                children = plot_json['data']['locationChildrenUrls']
                subplot_urls.extend(children)
            except (KeyError, TypeError) as e:
                errors.append(f"Missing expected data in plot JSON for {plot_url}: {e}")
        return subplot_urls

    def filter_subplots(subplot_urls):
        return [url for url in subplot_urls if not re.search(r'_\d+$', url)]

    # Step 1: Fetch site JSON
    site_json, err = fetch_json(base_url + site)
    if err:
        errors.append(f"Failed to fetch site URL {base_url + site}: {err}")
    else:
        plot_urls = get_plot_urls(site_json)
        subplot_urls = get_subplot_urls(plot_urls)
        filtered = filter_subplots(subplot_urls)

        if not plot_urls:
            errors.append(f"No valid plot URLs found for site {site}")
        if not subplot_urls:
            errors.append(f"No subplot URLs retrieved for site {site}")
        if not filtered:
            errors.append(f"No filtered subplot URLs found for site {site}")

    return filtered, errors

def fetch_subplot_locations(start_date, end_date, filtered_subplots, config_path, output_dir, site_id, delay=5, max_retries=3):
    """
    Fetches subplot location data from NEON API and updates the YAML config with the output CSV path.

    Args:
        start_date (str): Start date string, e.g., '2019-01'.
        end_date (str): End date string, e.g., '2023-12'.
        filtered_subplots (list): List of NEON API URLs for subplot locations.
        config_path (str): Path to the YAML configuration file.
        output_dir (str): Directory to save the output CSV.
        site_id (str): NEON site ID.
        delay (int): Delay (in seconds) between retry attempts.
        max_retries (int): Max number of retries per URL.

    Returns:
        subplot_locations_df (pd.DataFrame): DataFrame of subplot location info.
        failed_urls (list): URLs that failed to fetch data.
        error_messages (list): List of error messages encountered during fetching or config updating.
    """

    os.makedirs(output_dir, exist_ok=True)

    subplot_locations_df = pd.DataFrame(columns=[
        'locationName', 'easting', 'northing',
        'locationDecimalLatitude', 'locationDecimalLongitude'
    ], dtype='object')

    failed_urls = []
    error_messages = []

    start_time = time.time()  # Start the timer

    for i, url in enumerate(tqdm(filtered_subplots, desc=f"Fetching subplots for {site_id}")):
        retries = 0
        success = False

        while retries <= max_retries and not success:
            try:
                response = requests.get(url)
                response.raise_for_status()
                site_json = response.json()

                if 'data' in site_json and site_json['data']:
                    data = site_json['data']
                    subplot_locations_df.loc[i] = {
                        'locationName': data.get('locationName'),
                        'easting': data.get('locationUtmEasting'),
                        'northing': data.get('locationUtmNorthing'),
                        'locationDecimalLatitude': data.get('locationDecimalLatitude'),
                        'locationDecimalLongitude': data.get('locationDecimalLongitude'),
                    }
                    success = True
                else:
                    err_msg = f"No 'data' found in response from {url}"
                    error_messages.append(err_msg)
                    raise ValueError(err_msg)

            except Exception as e:
                retries += 1
                if retries > max_retries:
                    subplot_locations_df.loc[i] = {'locationName': f"Failed: {url}"}
                    failed_urls.append(url)
                    error_msg = f"Failed to fetch data from {url} after {max_retries} retries: {e}"
                    error_messages.append(error_msg)
                else:
                    retry_msg = f"Retry {retries}/{max_retries} for {url} due to error: {e}"
                    error_messages.append(retry_msg)
                    time.sleep(delay)

    end_time = time.time()  # End the timer
    elapsed_time = end_time - start_time
    print(f"\nTotal runtime: {elapsed_time:.2f} seconds")

    output_file = os.path.join(output_dir, f"{site_id}_subplotloc_{start_date}-{end_date}.csv")
    subplot_locations_df.to_csv(output_file, index=False)

    # Attempt to update the YAML config file
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f) or {}

        if 'full_csvs' not in config:
            config['full_csvs'] = {}

        if site_id not in config['full_csvs']:
            config['full_csvs'][site_id] = {}

        config['full_csvs'][site_id]['subplotloc_csv'] = output_file

        with open(config_path, 'w') as f:
            yaml.safe_dump(config, f, sort_keys=False)

    except Exception as e:
        error_messages.append(f"Failed to update config file {config_path}: {e}")

    return subplot_locations_df, failed_urls, error_messages