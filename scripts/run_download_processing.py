import neonutilities
import os
import newgort as ng
import argparse
from tqdm import tqdm
from datetime import datetime
import logging
import time

"""
run_download_processing.py

This script automates downloading and processing NEON vegetation data using configuration
parameters defined in a YAML file. It generates a site-specific configuration file (in YAML)
based on runtime parameters such as date ranges, site ID, and directory paths.

----------------------------------------------------------------------------------------
Project Structure (simplified view):

newgort/                            # Root of the package (pip install -e . from here)
├── newgort/                        # Package subfolder (contains actual modules)
│   ├── __init__.py                 # Exposes selected functions via ng alias
│   ├── download_processing.py      # Core logic (e.g., gen_metadata)
│   ├── utils.py                    # Utility functions (e.g., load_config, generate_job_id)
│
├── configs/                        # Configuration directory
│   └── download_config.yaml        # Default config for a first-time vegetation product run
│
├── scripts/                        # Standalone command-line scripts
│   └── run_download_processing.py  # This script (should be run from here)
│
├── setup.py                        # Package installer script
----------------------------------------------------------------------------------------

Usage (from within the `scripts/` folder):

    python run_download_processing.py --config ../configs/download_config.yaml

    # Or run without arguments to use the default config file:
    python run_download_processing.py

Arguments:
    --config : (optional) Path to a YAML config file. If not provided, defaults to:
               ../configs/download_config.yaml

About the Default Config:
- The `configs/download_config.yaml` file is intended as a base template for a first-time run.
- It consolidates all relevant parameters needed to download and process NEON vegetation data.
- Users can modify this file for their use case; it is not meant to be one of many per-run configs.

Other Notes:
- This script assumes it is run from inside the `scripts/` directory.
- Requires PyYAML (`pip install pyyaml`).
- Output files and generated config metadata will be saved based on values in the YAML config.

"""


def main(config):

    print("\n=== Starting main() ===\n")

    vegprod = config["vegprod"]
    site_ids = config["site_ids"]
    start_date = config["start_date"]
    end_date = config["end_date"]
    vegprod_base_dir = config["vegprod_base_dir"]
    concat_dir = config["concat_dir"]
    logging_dir = config["logging_dir"]
    veg_prod_config_filename = config['vegprod_config_file']

    # Ensure logging directory exists
    os.makedirs(logging_dir, exist_ok=True)

    # Set up logging to file
    log_filename = os.path.join(
        logging_dir,
        f"download_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )

    logging.basicConfig(
        filename=log_filename,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    # logging.info("=== Download process started ===")
    # logging.info(f"Sites: {site_ids}, Date range: {start_date} to {end_date}")
    # logging.info(f"Output base directory: {vegprod_base_dir}")

    # Save config snapshot and log/print confirmation
    snapshot_path = ng.save_config_snapshot(config, logging_dir, veg_prod_config_filename)
    msg = f"Config snapshot saved at: {snapshot_path}"
    print(msg)
    logging.info(msg)

    # download_results = {}

    # for site_id in tqdm(site_ids, desc="Downloading site data", unit="site"):
    #     download_dir = os.path.join(vegprod_base_dir, site_id)
    #     os.makedirs(download_dir, exist_ok=True)

    #     try:
    #         message = f"[{datetime.now().strftime('%H:%M:%S')}] Downloading {site_id} → {download_dir}"
    #         tqdm.write(message)
    #         logging.info(message)

    #         neonutilities.api.download_data(vegprod, site_id, start_date, end_date, download_folder=download_dir)

    #         success_msg = f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Finished {site_id}"
    #         tqdm.write(success_msg)
    #         logging.info(success_msg)
    #         download_results[site_id] = "Success"

    #     except Exception as e:
    #         error_msg = f"[{datetime.now().strftime('%H:%M:%S')}] ❌ Error on {site_id}: {e}"
    #         tqdm.write(error_msg)
    #         logging.error(error_msg)
    #         download_results[site_id] = f"Failed: {e}"

    # logging.info("=== All downloads completed ===\n")
    # print("\n=== All downloads completed ===\n")

    # # Summary report
    # print("\n=== Download summary ===")
    # logging.info("=== Download summary ===")
    # for site, status in download_results.items():
    #     summary_msg = f"{site}: {status}"
    #     print(summary_msg)
    #     logging.info(summary_msg)

    # logging.info("=== All downloads completed ===\n")
    # print("\n=== All downloads completed ===\n")

    # === Call concat_vegprod_csvs after downloads ===
    concat_results, update_errors = ng.concat_vegprod_csvs(config)

    for site_id, (success, errors) in concat_results.items():
        if success:
            msg = f"CSV concatenation succeeded for site: {site_id}"
            print(msg)
            logging.info(msg)
        else:
            msg = f"CSV concatenation failed for site: {site_id} with errors: {errors}"
            print(msg)
            logging.error(msg)

    if update_errors:
        msg = f"Config update failed with errors: {update_errors}"
        print(msg)
        logging.error(msg)
    else:
        msg = "Config update succeeded."
        print(msg)
        logging.info(msg)

    filtered_subplots = {}

    for site in site_ids:
        filtered_subplots[site], errors = ng.get_subplot_locations(site)
        
        if errors:
            for err in errors:
                logging.error(f"Site {site}: {err}")
            msg = f"Finished getting filtered subplot locations for site {site} with errors"
            print(msg)
            logging.warning(msg)
        else:
            msg = f"Obtained filtered subplot data for site: {site}"
            print(msg)
            logging.info(msg)       

    subplot_locations = {}
    failed_urls = {}

    config_path = os.path.join(logging_dir, veg_prod_config_filename)

    for site in site_ids:
        try:
            subplots = filtered_subplots[site]

            subplot_df, failed, error_messages = ng.fetch_subplot_locations(
                start_date=start_date,
                end_date=end_date,
                filtered_subplots=subplots,
                config_path=config_path,
                output_dir=os.path.join(concat_dir, site),
                site_id=site
            )

            subplot_locations[site] = subplot_df
            failed_urls[site] = failed

            msg = f"Fetched subplot locations for {site} with {len(failed)} failures"
            print(msg)
            logging.info(msg)

            if error_messages:
                for err in error_messages:
                    print(f"Error for {site}: {err}")
                    logging.error(f"Error for {site}: {err}")

        except Exception as e:
            err_msg = f"Failed to fetch subplot locations for {site}: {e}"
            print(err_msg)
            logging.error(err_msg)
            subplot_locations[site] = None
            failed_urls[site] = None

    print("\n=== Finished all processing ===\n")
    logging.info("=== Finished all processing ===")

if __name__ == "__main__":
    # Default path assumes this script is in the 'scripts' folder and the default YAML is in '../configs/'
    default_config_path = os.path.join(os.path.dirname(__file__), "../configs/download_config.yaml")

    parser = argparse.ArgumentParser(description="Run download and processing")
    parser.add_argument("--config", default=default_config_path, help="Path to YAML config file (default: ../configs/download_config.yaml)")
    args = parser.parse_args()

    config = ng.load_config(args.config)
    main(config)