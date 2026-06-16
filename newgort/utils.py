from datetime import datetime
import yaml

#########################
###### Config file ######
#########################

def load_config(config_path):
    with open(config_path, "r") as f:
        return yaml.safe_load(f)
    
def print_yaml_file(filepath):
    """Load a YAML file and pretty-print its contents."""
    with open(filepath, 'r') as f:
        data = yaml.safe_load(f)
    print(yaml.dump(data, sort_keys=False, indent=4))

########################
########################
########################



########################
###### Gen Job ID ######
########################

def generate_job_id(prefix="job", description=None):
    """
    Generate a concise job ID string based on current date/time (including seconds)
    and optionally return a dictionary with job_id and description.

    Format example: job_20250523_153045  (YYYYMMDD_HHMMSS)

    Args:
        prefix (str): Prefix for job ID.
        description (str, optional): Optional description.

    Returns:
        dict: {
            "job_id": str,
            "description": str or None
        }
    """
    now = datetime.now()
    job_id = f"{prefix}_{now.strftime('%Y%m%d_%H%M%S')}"
    
    return {"job_id": job_id, "description": description}

########################
########################
########################