import pandas as pd
import json
import os
from . import download_processing


######################################################################
### Precheck and Filtering ###########################################
######################################################################


def check_filter_params(app_indv):
    """
    Check the unique values for 'growthForm', 'stemDiameter', 'plantStatus', 
    and the unique years in 'date' for filtering options. Also outputs the count
    of each category, including NaN values as a separate category.
    
    Parameters:
        app_indv (pd.DataFrame): The dataframe containing tree data.
    
    Returns:
        dict: A dictionary containing unique values for growthForm, stemDiameter,
              plantStatus, and years.
    """
    # Unique values in 'growthForm' column
    growthForm_unique = app_indv['growthForm'].dropna().unique()
    growthForm_unique = [f'"{val}"' for val in growthForm_unique]

    # Count occurrences of each category in 'growthForm', including NaN
    growthForm_count = app_indv['growthForm'].value_counts(dropna=False)


    # Stem diameter range and NaN count
    min_stem_diameter = app_indv['stemDiameter'].min()
    max_stem_diameter = app_indv['stemDiameter'].max()

    # Separate NaN values before binning
    stem_diameter_valid = app_indv['stemDiameter'].dropna()
    stem_diameter_nan_count = app_indv['stemDiameter'].isna().sum()

    # Create readable bins (max 8)
    bins = pd.cut(stem_diameter_valid, bins=8)
    bin_counts = bins.value_counts(sort=False)

    # Format bin labels with one decimal place
    bin_labels = [f"{interval.left:.1f}–{interval.right:.1f} cm" for interval in bin_counts.index]
    labeled_counts = dict(zip(bin_labels, bin_counts.values))

    if stem_diameter_nan_count > 0:
        labeled_counts["NaN"] = stem_diameter_nan_count


    # Unique values in 'plantStatus' column, including NaN count
    plantStatus_unique = app_indv['plantStatus'].dropna().unique()
    plantStatus_unique = [f'"{val}"' for val in plantStatus_unique]
    plantStatus_count = app_indv['plantStatus'].value_counts(dropna=False)


    # Unique years in 'date' column
    app_indv['date'] = pd.to_datetime(app_indv['date'], errors='coerce')
    unique_dates = app_indv['date'].dropna().unique()

    # Get the date range (min and max date)
    min_date = app_indv['date'].min()
    max_date = app_indv['date'].max()

    # Group the dates by year
    grouped_dates = {}
    for date in unique_dates:
        year = date.year
        if year not in grouped_dates:
            grouped_dates[year] = []
        grouped_dates[year].append(date)


    # Print the results with counts for each category, including NaN values
    print(f"Unique values in 'growthForm': {', '.join(growthForm_unique)}")
    print(f"Counts in 'growthForm':\n{growthForm_count}\n")

    print(f"Stem diameter range: {min_stem_diameter} to {max_stem_diameter}")
    print("Grouped stem diameter counts:")
    for label, count in labeled_counts.items():
        print(f"  {label}: {count}")

    print(f"Unique values in 'plantStatus': {', '.join(plantStatus_unique)}")
    print(f"Counts in 'plantStatus':\n{plantStatus_count}\n")

    print(f"Date range: {min_date} to {max_date}\n")

    print("Unique dates in 'date':")
    for year, dates in grouped_dates.items():
        print(f"\nYear {year}:")
        # Break the dates into chunks of 10 and convert to string format
        for i in range(0, len(dates), 10):
            print(", ".join([str(date.date()) for date in dates[i:i+10]]))

def summarize_subplot_counts(df):
    # Initialize an empty list to store summary data
    summary_data = []

    # Count of records before dropping NaN values
    initial_count = len(df)
    print(f"Initial number of records: {initial_count}")

    # Drop rows with NaN values in 'subplotID'
    df_clean = df.dropna(subset=['subplotID'])
    
    # Count of records after dropping NaN values
    cleaned_count = len(df_clean)
    print(f"Number of records after dropping NaN values in 'subplotID': {cleaned_count}")

    # Loop over each unique plotID
    for plot_id in df_clean['plotID'].unique():
        # Filter the dataframe for each plotID
        subset = df_clean[df_clean['plotID'] == plot_id]

        # Count the number of '_100', '_400', and unclassified records
        count_100 = subset[subset['subplotID'].str.contains('_100')].shape[0]
        count_400 = subset[subset['subplotID'].str.contains('_400')].shape[0]
        count_unclassified = subset[~subset['subplotID'].str.contains('_100|_400')].shape[0]
        
        # Append the summary for the current plotID to the list
        summary_data.append({
            'plotID': plot_id,
            '_100_count': count_100,
            '_400_count': count_400,
            'unclassified_count': count_unclassified
        })

    # Convert the summary data list to a DataFrame
    summary_df = pd.DataFrame(summary_data)

    # Sort by plotID before returning
    summary_df = summary_df.sort_values(by='plotID').reset_index(drop=True)
    
    return summary_df

def count_by_plot_type(filtered_df, plotloc_df):
    """
    Counts subplot entries based on plotType:
    - For 'distributed' plots: counts '_100' subplotIDs.
    - For 'tower' plots: counts '_400' subplotIDs.

    Parameters:
        filtered_df (pd.DataFrame): DataFrame containing 'plotID' and 'subplotID'.
        plotloc_df (pd.DataFrame): DataFrame containing 'plotID' and 'plotType'.

    Returns:
        pd.DataFrame: DataFrame with columns 'plotID', 'plotType', and 'count'.
    """
    # Ensure 'plotID' is present in both DataFrames
    if 'plotID' not in filtered_df.columns or 'plotID' not in plotloc_df.columns:
        raise ValueError("Both DataFrames must contain 'plotID' column.")

    # Reduce plotloc_df to unique plotID and plotType pairs
    plot_types = plotloc_df[['plotID', 'plotType']].drop_duplicates()

    # Merge plotType into filtered_df
    merged_df = filtered_df.merge(plot_types, on='plotID', how='left')

    # Drop rows where 'subplotID' is NaN
    merged_df = merged_df.dropna(subset=['subplotID'])

    # Initialize summary list
    summary_data = []

    # Iterate through each unique plotID
    for plot_id, group in merged_df.groupby('plotID'):
        plot_type = group['plotType'].iloc[0]  # assume consistent type per plotID

        if plot_type == 'distributed':
            count = group['subplotID'].str.contains('_100', na=False).sum()
        elif plot_type == 'tower':
            count = group['subplotID'].str.contains('_400', na=False).sum()
        else:
            count = 0  # or handle unknown types explicitly

        summary_data.append({
            'plotID': plot_id,
            'plotType': plot_type,
            'count': count
        })

    return pd.DataFrame(summary_data)

def filter_data(app_indv, growthForm=None, plantStatus=None, date_range=None, stemDiameter_range=None, duplicates='yes'):
    """
    Filter the app_indv DataFrame based on provided parameters and log the number of records after each filter.
    
    Parameters:
        app_indv (pd.DataFrame): The dataframe containing tree data.
        growthForm (dict): Dictionary with 'include' and 'exclude' lists for filtering growth forms.
        plantStatus (dict): Dictionary with 'include' and 'exclude' lists for filtering plant statuses.
        date_range (tuple or int): Either a tuple for a date range or an integer for filtering by year.
        stemDiameter_range (tuple): Tuple with (min, max) values for filtering stem diameter.
    
    Returns:
        pd.DataFrame: The filtered DataFrame.
    """
    # Initial number of records
    print(f"Initial number of records: {len(app_indv)}")
    
    # Section 1: Growth Form Filtering
    if growthForm is not None:
        # Apply include filter for growthForm
        if 'include' in growthForm and growthForm['include']:
            growthForm_include = growthForm['include']
            growthForm_pattern = '|'.join(growthForm_include)
            app_indv = app_indv[app_indv['growthForm'].str.contains(growthForm_pattern, na=False)]
            print(f"After filtering 'growthForm' (include {growthForm_include}): {len(app_indv)} records remaining")
        
        # Apply exclude filter for growthForm
        if 'exclude' in growthForm and growthForm['exclude']:
            growthForm_exclude = growthForm['exclude']
            growthForm_pattern_exclude = '|'.join(growthForm_exclude)
            app_indv = app_indv[~app_indv['growthForm'].str.contains(growthForm_pattern_exclude, na=False)]
            print(f"After filtering 'growthForm' (excluding {growthForm_exclude}): {len(app_indv)} records remaining")
    
    # Section 2: Stem Diameter Filtering
    if stemDiameter_range is not None:
        if len(stemDiameter_range) == 1:
            min_diameter = stemDiameter_range[0]  # Use the single value as min
            max_diameter = float('inf')  # Default max to infinity
        elif len(stemDiameter_range) == 2:
            min_diameter, max_diameter = stemDiameter_range  # Keep order as provided
        else:
            raise ValueError("stemDiameter_range must contain at most two numeric values")
        app_indv = app_indv[(app_indv['stemDiameter'] >= min_diameter) & (app_indv['stemDiameter'] <= max_diameter)]
        # print(f"After filtering 'stemDiameter' ({min_diameter} to {max_diameter}): {len(app_indv)} records remaining")
    
    # Section 3: Plant Status Filtering
    if plantStatus is not None:
        if 'include' in plantStatus and plantStatus['include']:
            plantStatus_include = plantStatus['include']
            plantStatus_pattern = '|'.join(plantStatus_include)
            app_indv = app_indv[app_indv['plantStatus'].str.contains(plantStatus_pattern, na=False)]
            print(f"After filtering 'plantStatus' (include {plantStatus_include}): {len(app_indv)} records remaining")
        
        if 'exclude' in plantStatus and plantStatus['exclude']:
            plantStatus_exclude = plantStatus['exclude']
            plantStatus_pattern_exclude = '|'.join(plantStatus_exclude)
            app_indv = app_indv[~app_indv['plantStatus'].str.contains(plantStatus_pattern_exclude, na=False)]
            print(f"After filtering 'plantStatus' (excluding {plantStatus_exclude}): {len(app_indv)} records remaining")
    
    # Section 4: Date Range Filtering
    if date_range is not None:
        if isinstance(date_range, tuple):
            start_date, end_date = date_range
            app_indv = app_indv[(app_indv['date'] >= start_date) & (app_indv['date'] <= end_date)]
            print(f"After filtering 'date' (from {start_date} to {end_date}): {len(app_indv)} records remaining")
        elif isinstance(date_range, int):  # If it's a year, filter by that year and onward
            app_indv = app_indv[app_indv['date'].dt.year >= date_range]  # Filter all records from the given year onward
            print(f"After filtering 'date' (from year {date_range} onward): {len(app_indv)} records remaining")

    # Section 5: Filter Duplicates
    if duplicates == 'no':
        app_indv = app_indv.drop_duplicates(subset='individualID', keep='last')
        print(f"After filtering duplicates: {len(app_indv)} records remaining")
    
    # Final number of records
    print(f"Final number of records: {len(app_indv)}")
    
    return app_indv

def filter_by_plot_type(filtered_df, plotloc_df, site_id, metadata, metadata_path):
    """
    Filters the input DataFrame to include only rows where:
    - 'plotType' is 'distributed' and 'subplotID' contains '_100'
    - 'plotType' is 'tower' and 'subplotID' contains '_400'

    Parameters:
        filtered_df (pd.DataFrame): The main dataframe with subplot data.
        plotloc_df (pd.DataFrame): DataFrame with plotID and plotType mapping.

    Returns:
        pd.DataFrame: Filtered DataFrame with appropriate rows based on plotType.
    """
    # Drop rows with missing subplotID
    filtered_df = filtered_df.dropna(subset=['subplotID'])

    # Get unique plotID to plotType mapping
    plot_type_map = plotloc_df.drop_duplicates(subset='plotID')[['plotID', 'plotType']]

    # Merge the plotType into the main dataframe
    merged_df = filtered_df.merge(plot_type_map, on='plotID', how='left')

    # Apply filtering logic
    distributed_filter = (merged_df['plotType'] == 'distributed') & merged_df['subplotID'].str.contains('_100')
    tower_filter = (merged_df['plotType'] == 'tower') & merged_df['subplotID'].str.contains('_400')

    result_df = merged_df[distributed_filter | tower_filter]

    output_dir = metadata[site_id]['output_csv_dir']
    start_date, end_date = metadata[site_id]['start_date'], metadata[site_id]['end_date']

    # --- Save file ---
    output_file = os.path.join(output_dir, f"{site_id}_appindv_{start_date}-{end_date}_filtered.csv")
    result_df.to_csv(output_file, index=False)
    print(f"Subplot locations saved to: {output_file}")

    # --- Update metadata file ---
    metadata[site_id]['generated']["appindv_csv_filtered"] = output_file
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=4)

    return result_df

def load_dataframes_from_metadata(metadata_path, site_id):
    """
    Loads CSV file paths and DataFrames from metadata for a given site.

    Parameters:
        metadata_path (str): Path to the JSON metadata file.
        site_id (str): Site identifier (e.g., "TEAK").

    Returns:
        dict: Dictionary with paths and loaded DataFrames:
            {
                'app_indv': (path, DataFrame),
                'plotloc': (path, DataFrame),
                'maptag': (path, DataFrame),
                'subplotloc': (path, DataFrame)
            }
    """
    with open(metadata_path, 'r') as f:
        metadata = json.load(f)

    site_meta = metadata[site_id]['generated']

    data = {}

    # Define the expected CSV keys
    csv_keys = {
        'app_indv': 'appindv_csv',
        'plotloc': 'plotloc_csv',
        'maptag': 'maptag_csv',
        'subplotloc': 'subplotloc_csv'
    }

    for key, meta_key in csv_keys.items():
        csv_path = site_meta[meta_key]
        df = pd.read_csv(csv_path)
        data[key] = (csv_path, df)

    return data, metadata