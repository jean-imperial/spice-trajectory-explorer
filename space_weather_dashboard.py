#!/usr/bin/env python3
"""
Space Weather Prediction Dashboard using Solar Orbiter data

Usage:
  python space_weather_dashboard.py --start-date 20251201 --end-date 20261231
"""

import json
import numpy as np
import argparse
from datetime import datetime, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import re
from load_cdf import cdf_data_extraction

def extract_trajectory_data(input_file, start_date_str, end_date_str):
    """Extract and filter trajectory data from JSON file."""
    try:
        filter_start = datetime.strptime(start_date_str, '%Y%m%d')
        filter_end = datetime.strptime(end_date_str, '%Y%m%d')
    except ValueError as e:
        print(f"Error: Invalid date format. Please use YYYYMMDD format.")
        print(f"Details: {e}")
        exit(1)

    # Load the trajectory data
    with open(input_file, 'r') as f:
        all_data = json.load(f)

    print(f"Loaded {len(all_data)} data points from {input_file}")
    print(f"Data time range: {all_data[0]['utc']} to {all_data[-1]['utc']}")

    # Filter data based on date range
    data = []
    for point in all_data:
        try:
            point_date = datetime.strptime(point['utc'], '%Y %b %d %H:%M:%S')
            if filter_start <= point_date <= filter_end:
                data.append(point)
        except:
            print(f"Warning: Could not parse date '{point['utc']}'. Including point by default.")
            data.append(point)

    if len(data) == 0:
        print(f"\nError: No data points found in the specified date range.")
        print(f"  Requested: {start_date_str} to {end_date_str}")
        exit(1)

    print(f"\nFiltered to {len(data)} data points")
    print(f"Filtered time range: {data[0]['utc']} to {data[-1]['utc']}")

    # Get formatted date strings
    first_date_str = datetime.strptime(data[0]['utc'], '%Y %b %d %H:%M:%S').strftime("%d %b %Y")
    last_date_str = datetime.strptime(data[-1]['utc'], '%Y %b %d %H:%M:%S').strftime("%d %b %Y")

    return data, first_date_str, last_date_str


def load_mag_data(start_date, end_date, base_path, file_type='rtn-ll'):
    """Load magnetic field data from CDF files."""
    print("\n=== Loading Magnetic Field Data ===")

    try:
        import config
        base_path = config.BASE_SP_FLIGHT_PATH

        # Load RTN data
        result_rtn = cdf_data_extraction(
            start=start_date,
            end=end_date,
            base_path=base_path,
            product_level='L2',
            product_type='-internal',
            file_type='rtn-ll',
            return_z_vars=False
        )

        if result_rtn is None:
            print("Warning: No RTN magnetic field data found, generating demo data")
            return generate_demo_mag_data(start_date, end_date)

        data_rtn, mag_rtn, time_rtn = result_rtn

        # Try to load GSE data (if available)
        # For now, we'll use a coordinate transformation or placeholder
        print("Note: Using RTN data for demonstration. GSE transformation would be applied here.")
        data_gse = data_rtn.copy()  # Placeholder - would transform coordinates
        mag_gse = mag_rtn.copy()
        time_gse = time_rtn.copy()

        return data_rtn, mag_rtn, time_rtn, data_gse, mag_gse, time_gse

    except Exception as e:
        print(f"Error loading magnetic field data: {e}")
        print("Generating demo magnetic field data instead...")
        return generate_demo_mag_data(start_date, end_date)


def generate_demo_mag_data(start_date, end_date):
    """Generate demo magnetic field data for testing."""
    print("Generating demo magnetic field data...")

    # Generate time series at 1-minute intervals
    num_minutes = int((end_date - start_date).total_seconds() / 60)
    # Limit to reasonable amount for demo
    num_minutes = min(num_minutes, 10000)

    times = [start_date + timedelta(minutes=i) for i in range(num_minutes)]

    # Generate realistic-looking magnetic field data
    np.random.seed(42)
    t = np.linspace(0, num_minutes, num_minutes)

    # RTN components with some variation and events
    br = 5 + 3 * np.sin(t / 500) + np.random.randn(num_minutes) * 2
    bt = 2 + 2 * np.cos(t / 300) + np.random.randn(num_minutes) * 1.5
    bn = 1 + np.sin(t / 200) + np.random.randn(num_minutes) * 1

    # Add some high field events
    for i in range(5):
        event_center = np.random.randint(1000, num_minutes - 1000)
        event_width = np.random.randint(100, 300)
        event_strength = np.random.uniform(40, 80)
        event_profile = event_strength * np.exp(-((t - event_center) ** 2) / (2 * event_width ** 2))
        br += event_profile

    data_rtn = np.column_stack([br, bt, bn])
    mag_rtn = np.sqrt(br**2 + bt**2 + bn**2)
    time_rtn = np.array(times, dtype='datetime64[us]')

    # GSE is similar but rotated
    data_gse = data_rtn.copy()
    mag_gse = mag_rtn.copy()
    time_gse = time_rtn.copy()

    print(f"Generated {len(times)} data points from {times[0]} to {times[-1]}")

    return data_rtn, mag_rtn, time_rtn, data_gse, mag_gse, time_gse


def assess_space_weather_usefulness(data, mag_data, ang_sep, mag_data_rtn=None):
    """
    Assess if Solar Orbiter data is useful for space weather prediction.

    Returns:
        dict: Assessment results
    """
    assessment = {
        'is_useful': False,
        'angular_separation': 0,
        'high_field': False,
        'gse_z_significant': False,
        'max_field': 0,
        'avg_field': 0,
        'gse_z_max': 0,
        'southward_event': False,
        'min_bz': 0,
        'min_bn': 0
    }

    if ang_sep is not None and len(ang_sep) > 0:
        # Remove NaN values before calculation
        valid_ang_sep = ang_sep[~np.isnan(ang_sep)]
        if len(valid_ang_sep) > 0:
            min_sep = np.min(valid_ang_sep)
            assessment['angular_separation'] = min_sep
            # Solar Orbiter is useful if angular separation is < 20 degrees
            assessment['is_useful'] = min_sep < 20

    if mag_data is not None and len(mag_data) > 0:
        # Remove NaN values before calculation
        valid_mag_data = mag_data[~np.isnan(mag_data)]
        if len(valid_mag_data) > 0:
            assessment['max_field'] = np.max(valid_mag_data)
            assessment['avg_field'] = np.mean(valid_mag_data)
            assessment['high_field'] = assessment['max_field'] > 40  # nT

    # Check GSE Z component (assuming data is in format [Bx, By, Bz, ...])
    if data is not None and len(data) > 0 and data.shape[1] >= 3:
        # Remove NaN values before calculation
        bz = data[:, 2]
        valid_bz = bz[~np.isnan(bz)]
        if len(valid_bz) > 0:
            assessment['gse_z_max'] = np.max(np.abs(valid_bz))
            assessment['gse_z_significant'] = assessment['gse_z_max'] > 20  # nT
            assessment['min_bz'] = np.min(valid_bz)
            # Check for southward Bz < -20 nT
            if np.any(valid_bz < -20):
                assessment['southward_event'] = True

    # Check RTN Bn component for southward events
    if mag_data_rtn is not None and len(mag_data_rtn) > 0 and mag_data_rtn.shape[1] >= 3:
        bn = mag_data_rtn[:, 2]
        valid_bn = bn[~np.isnan(bn)]
        if len(valid_bn) > 0:
            assessment['min_bn'] = np.min(valid_bn)
            # Check for southward Bn < -20 nT
            if np.any(valid_bn < -20):
                assessment['southward_event'] = True

    return assessment


def create_space_weather_dashboard(trajectory_data, spacecraft_name, first_date_str, last_date_str,
                                   mag_data_rtn, mag_mag_rtn, time_rtn,
                                   mag_data_gse, mag_mag_gse, time_gse):
    """Create interactive space weather prediction dashboard."""

    # Convert to AU
    km_to_au = 1.0 / 149597870.7

# Parse trajectory dates - use all data (no filtering to 3 days)
    trajectory_dates = []
    for p in trajectory_data:
        try:
            trajectory_dates.append(datetime.strptime(p['utc'], '%Y %b %d %H:%M:%S'))
        except:
            trajectory_dates.append(datetime.now())

    # Extract trajectory arrays (all data for extended orbit view)
    sc_x = np.array([p['sc_x'] * km_to_au for p in trajectory_data])
    sc_y = np.array([p['sc_y'] * km_to_au for p in trajectory_data])
    sc_z = np.array([p['sc_z'] * km_to_au for p in trajectory_data])
    earth_x = np.array([p['earth_x'] * km_to_au for p in trajectory_data])
    earth_y = np.array([p['earth_y'] * km_to_au for p in trajectory_data])
    earth_z = np.array([p['earth_z'] * km_to_au for p in trajectory_data])

    # Find today's index (January 20, 2026)
    today = datetime(2026, 1, 20)
    today_idx = min(range(len(trajectory_dates)),
                    key=lambda i: abs((trajectory_dates[i] - today).total_seconds()))

    print(f"Today's date in trajectory: {trajectory_dates[today_idx]}")
    print(f"Today's index: {today_idx}")

    # Calculate angular separation
    earth_sun_vec = np.column_stack([earth_x, earth_y, earth_z])
    sc_sun_vec = np.column_stack([sc_x, sc_y, sc_z])
    earth_sun_norm = np.linalg.norm(earth_sun_vec, axis=1)
    sc_sun_norm = np.linalg.norm(sc_sun_vec, axis=1)
    earth_sun_unit = earth_sun_vec / earth_sun_norm[:, np.newaxis]
    sc_sun_unit = sc_sun_vec / sc_sun_norm[:, np.newaxis]
    dot_product = np.sum(earth_sun_unit * sc_sun_unit, axis=1)
    dot_product = np.clip(dot_product, -1.0, 1.0)
    ang_sep = np.degrees(np.arccos(dot_product))

    # Calculate longitude and latitude separations for boresight view
    # Convert to spherical coordinates
    # Earth's view: looking from Earth towards Sun (Sun at origin)
    # Spacecraft position relative to Sun-Earth line
    earth_dist = np.linalg.norm(earth_sun_vec, axis=1)
    sc_dist = np.linalg.norm(sc_sun_vec, axis=1)

    # Calculate angular separations in longitude and latitude
    # Using spherical coordinates from Earth's perspective
    # Longitude: angle in XY plane
    long_sep = np.degrees(np.arctan2(sc_sun_vec[:, 1] - earth_sun_vec[:, 1],
                                      sc_sun_vec[:, 0] - earth_sun_vec[:, 0]))
    # Latitude: angle from XY plane
    sc_z_from_earth = sc_sun_vec[:, 2] - earth_sun_vec[:, 2]
    sc_xy_dist = np.sqrt((sc_sun_vec[:, 0] - earth_sun_vec[:, 0])**2 +
                         (sc_sun_vec[:, 1] - earth_sun_vec[:, 1])**2)
    lat_sep = np.degrees(np.arctan2(sc_z_from_earth, sc_xy_dist))

    # Assess space weather usefulness
    assessment = assess_space_weather_usefulness(mag_data_gse, mag_mag_gse, ang_sep, mag_data_rtn)

    # Color mapping based on angular separation
    def get_color_array(angles):
        colors = []
        for angle in angles:
            if angle > 30:
                colors.append('rgb(204, 51, 51)')    # RED - Not useful
            elif angle > 20:
                colors.append('rgb(255, 128, 0)')    # ORANGE - Poor
            elif angle > 10:
                colors.append('rgb(51, 204, 51)')    # GREEN - Useful
            elif angle > 5:
                colors.append('rgb(51, 204, 51)')    # GREEN - Good
            else:
                colors.append('rgb(51, 51, 255)')    # BLUE - Excellent
        return colors

    trajectory_colors = get_color_array(ang_sep)

    # Prepare magnetic field colors (green if > 40 nT)
    def get_mag_colors(mag_array):
        return ['rgb(51, 204, 51)' if m > 40 else 'rgb(100, 100, 100)' for m in mag_array]

    # Prepare date strings for JavaScript
    trajectory_date_strs = [d.strftime('%Y-%m-%d') for d in trajectory_dates]

    # Replace NaN values with None (will become null in JSON) to prevent JavaScript errors
    def replace_nan_with_none(arr):
        """Replace NaN values in numpy array with None for JSON serialization."""
        arr_list = arr.tolist()
        if isinstance(arr_list, list):
            if isinstance(arr_list[0], list):  # 2D array
                return [[None if (isinstance(x, float) and np.isnan(x)) else x for x in row] for row in arr_list]
            else:  # 1D array
                return [None if (isinstance(x, float) and np.isnan(x)) else x for x in arr_list]
        return arr_list

    # HTML template
    html_template = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Solar Orbiter Space Weather Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .header {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .summary-box {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 15px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }}
        .summary-title {{
            font-size: 28px;
            font-weight: bold;
            margin-bottom: 20px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }}
        .summary-content {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            font-size: 16px;
        }}
        .summary-item {{
            background: rgba(255, 255, 255, 0.1);
            padding: 15px;
            border-radius: 10px;
            backdrop-filter: blur(10px);
        }}
        .summary-label {{
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .status-yes {{
            color: #00ff88;
            font-weight: bold;
            font-size: 20px;
        }}
        .status-no {{
            color: #ff6b6b;
            font-weight: bold;
            font-size: 20px;
        }}
        .container {{
            display: grid;
            grid-template-columns: 1fr 400px;
            gap: 20px;
            margin-bottom: 30px;
        }}
        .plot-container {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .model-container {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
        }}
        .full-width-plot {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }}

        .model-label {{
            margin-top: 15px;
            font-size: 18px;
            font-weight: bold;
            color: #333;
        }}
        .weather-map {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            text-align: center;
        }}
        .time-slider-container {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }}
        .slider-label {{
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 10px;
            color: #333;
        }}
        #time-slider {{
            width: 100%;
        }}
        #current-date {{
            text-align: center;
            font-size: 20px;
            color: #667eea;
            font-weight: bold;
            margin-top: 10px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1> Solar Orbiter MAG - Space Weather Prediction Dashboard</h1>
        <p style="font-size: 20px; color: #667eea; font-weight: bold; margin: 10px 0;">{datetime(2026, 1, 20).strftime('%B %d, %Y')}</p>
        <p style="font-size: 14px; color: #999; margin: 5px 0;">Orbit trajectory shows extended period | Magnetic field data: {first_date_str} to {last_date_str}</p>
    </div>

    <div class="summary-box">
        <div class="summary-title"> Space Weather Prediction Summary</div>
        <div class="summary-content">
            <div class="summary-item">
                <div class="summary-label">Solar Orbiter Usefulness for Earth Space Weather Prediction:</div>
                <div class="{'status-yes' if assessment['is_useful'] else 'status-no'}">
                    {'✓ YES - USEFUL' if assessment['is_useful'] else '✗ NOT OPTIMAL'}
                </div>
                <div style="margin-top: 5px; font-size: 14px;">
                    Angular separation: {assessment['angular_separation']:.1f}°
                </div>
            </div>
            <div class="summary-item">
                <div class="summary-label">Southward Field Event:</div>
                <div class="{'status-yes' if assessment['southward_event'] else 'status-no'}">
                    {'✓ SOUTHWARD >20 nT' if assessment['southward_event'] else '○ No Strong Southward'}
                </div>
                <div style="margin-top: 5px; font-size: 14px;">
                    Min Bz: {assessment['min_bz']:.1f} nT | Min Bn: {assessment['min_bn']:.1f} nT
                </div>
            </div>
            <div class="summary-item">
                <div class="summary-label">Magnetic Field Strength:</div>
                <div class="{'status-yes' if assessment['high_field'] else 'status-no'}">
                    {'✓ HIGH FIELD DETECTED' if assessment['high_field'] else '○ Normal Field'}
                </div>
                <div style="margin-top: 5px; font-size: 14px;">
                    Max: {assessment['max_field']:.1f} nT | Avg: {assessment['avg_field']:.1f} nT
                </div>
            </div>
            <div class="summary-item">
                <div class="summary-label">GSE Z-Component:</div>
                <div class="{'status-yes' if assessment['gse_z_significant'] else 'status-no'}">
                    {'✓ SIGNIFICANT' if assessment['gse_z_significant'] else '○ Moderate'}
                </div>
                <div style="margin-top: 5px; font-size: 14px;">
                    Max |Bz|: {assessment['gse_z_max']:.1f} nT
                </div>
            </div>
        </div>
    </div>

    <div class="container" style="grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 15px;">
        <div class="plot-container">
            <div style="margin-bottom: 10px; text-align: center;">
                <button id="btn-xy" onclick="switchPlane('xy')" style="padding: 8px 16px; margin: 0 5px; background: #667eea; color: white; border: none; border-radius: 5px; cursor: pointer; font-weight: bold;">XY Plane</button>
                <button id="btn-yz" onclick="switchPlane('yz')" style="padding: 8px 16px; margin: 0 5px; background: #ccc; color: #333; border: none; border-radius: 5px; cursor: pointer;">YZ Plane</button>
                <button id="btn-xz" onclick="switchPlane('xz')" style="padding: 8px 16px; margin: 0 5px; background: #ccc; color: #333; border: none; border-radius: 5px; cursor: pointer;">XZ Plane</button>
            </div>
            <div style="display: grid; grid-template-columns: 1fr 160px; gap: 15px;">
                <div id="orbit-plot"></div>
                <div style="padding: 15px; background: #f9f9f9; border-radius: 8px; height: fit-content;">
                    <div style="font-weight: bold; margin-bottom: 10px; font-size: 13px; color: #333;">🎨 Legend</div>
                    <div style="font-size: 11px; color: #666; margin-bottom: 12px; line-height: 1.4; font-style: italic;">
                        Angular separation for Earth space weather prediction usefulness
                    </div>
                    <div style="display: flex; flex-direction: column; gap: 8px; font-size: 12px;">
                        <div style="display: flex; align-items: center; gap: 6px;">
                            <div style="width: 16px; height: 16px; background: rgb(0, 102, 255); border-radius: 2px; flex-shrink: 0;"></div>
                            <span>&lt;5° Excellent</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 6px;">
                            <div style="width: 16px; height: 16px; background: rgb(51, 204, 51); border-radius: 2px; flex-shrink: 0;"></div>
                            <span>5-10° Very Good</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 6px;">
                            <div style="width: 16px; height: 16px; background: rgb(255, 140, 0); border-radius: 2px; flex-shrink: 0;"></div>
                            <span>10-20° Good</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 6px;">
                            <div style="width: 16px; height: 16px; background: rgb(255, 0, 0); border-radius: 2px; flex-shrink: 0;"></div>
                            <span>&gt;30° Poor</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        <div class="plot-container">
            <div id="boresight-plot"></div>
            <div style="margin-top: 15px; padding: 15px; background: #f0f8ff; border-radius: 8px; border-left: 4px solid #667eea;">
                <div style="font-size: 13px; color: #555; line-height: 1.6;">
                    <strong>📐 Boresight View Explanation:</strong><br>
                    This shows Solar Orbiter's position as seen from Earth, looking towards the Sun (yellow dot at center).
                    The colored square shows the spacecraft's current angular position (color indicates usefulness).
                    Circles represent 20° and 40° angular separation.
                    The blue line shows the predicted path over the next 7 days.
                </div>
            </div>
        </div>
    </div>

    <div class="time-slider-container" style="max-width: 100%; margin: 0 auto 30px; padding: 20px; background: #f9f9f9; border-radius: 10px;">
        <div class="slider-label" style="text-align: center; margin-bottom: 15px;">📅 Orbit Time Selection</div>
        <div style="display: flex; justify-content: space-between; font-size: 12px; color: #999; margin-bottom: 5px;">
            <span>{trajectory_dates[0].strftime('%d %b %Y')}</span>
            <span>{trajectory_dates[-1].strftime('%d %b %Y')}</span>
        </div>
        <input type="range" id="time-slider" min="0" max="{len(trajectory_dates)-1}" value="{today_idx}" step="1">
        <div id="current-date" style="text-align: center; font-weight: bold;">{trajectory_dates[today_idx].strftime('%B %d, %Y')}</div>
    </div>

    <div class="full-width-plot">
        <div id="rtn-plot"></div>
    </div>

    <div class="full-width-plot">
        <div id="gse-plot"></div>
    </div>

    <div class="full-width-plot" style="background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); text-align: center;">
        <h2 style="color: #333; margin-bottom: 15px;">🌊 Solar Orbiter Solar Wind Plasma Data</h2>
        <p style="color: #666; font-size: 16px; line-height: 1.8;">
            View the latest Solar Orbiter SWA (Solar Wind Analyser) quicklook plots including plasma measurements:<br>
            <a href="https://www.mssl.ucl.ac.uk/missions/solo_swa_quicklooks/swa_stream_today.html" target="_blank"
               style="color: #667eea; text-decoration: none; font-weight: bold; font-size: 18px; display: inline-block; margin-top: 10px;">
                📊 MSSL UCL Solar Orbiter SWA Daily Quicklook (Updates Daily)
            </a>
        </p>
    </div>

    <div class="weather-map">
        <h2>🌤️ UK & Ireland Aurora Viewing Conditions</h2>
        <div id="weather-info" style="padding: 30px;">
            <p style="font-size: 24px; color: #00cc66; font-weight: bold;">Clear Sky Probability: 75%</p>
            <p style="font-size: 14px; color: #999; margin-top: 15px; font-style: italic;">⚠️ DEMO PURPOSES ONLY - Not actual weather data</p>
        </div>
    </div>

    <script>
        // Orbit plot data
        var orbitData = {{
            sc_x: {json.dumps(replace_nan_with_none(sc_x))},
            sc_y: {json.dumps(replace_nan_with_none(sc_y))},
            sc_z: {json.dumps(replace_nan_with_none(sc_z))},
            earth_x: {json.dumps(replace_nan_with_none(earth_x))},
            earth_y: {json.dumps(replace_nan_with_none(earth_y))},
            earth_z: {json.dumps(replace_nan_with_none(earth_z))},
            colors: {trajectory_colors},
            ang_sep: {json.dumps(replace_nan_with_none(ang_sep))},
            dates: {json.dumps(trajectory_date_strs)},
            today_idx: {today_idx},
            long_sep: {json.dumps(replace_nan_with_none(long_sep))},
            lat_sep: {json.dumps(replace_nan_with_none(lat_sep))}
        }};

        var currentPlane = 'xy';

        var currentIdx = orbitData.today_idx;

        // Create orbit XY plot
        var orbitTrace1 = {{
            x: [0],
            y: [0],
            mode: 'markers',
            type: 'scatter',
            marker: {{
                size: 20,
                color: 'orange',
                symbol: 'circle',
                line: {{width: 2, color: 'darkorange'}}
            }},
            name: 'Sun',
            hovertemplate: 'Sun<extra></extra>'
        }};

        var orbitTrace2 = {{
            x: orbitData.earth_x,
            y: orbitData.earth_y,
            mode: 'lines',
            type: 'scatter',
            line: {{color: 'blue', width: 2, dash: 'dash'}},
            opacity: 0.4,
            name: 'Earth Orbit',
            hoverinfo: 'skip'
        }};

        var orbitTrace3 = {{
            x: orbitData.sc_x,
            y: orbitData.sc_y,
            mode: 'lines+markers',
            type: 'scatter',
            line: {{color: 'gray', width: 2}},
            marker: {{
                size: 4,
                color: orbitData.colors,
                opacity: 0.8
            }},
            name: '{spacecraft_name}',
            text: orbitData.ang_sep.map(a => a.toFixed(1) + '°'),
            hovertemplate: 'Angular Sep: %{{text}}<extra></extra>'
        }};

        var orbitTrace4 = {{
            x: [orbitData.earth_x[currentIdx]],
            y: [orbitData.earth_y[currentIdx]],
            mode: 'markers',
            type: 'scatter',
            marker: {{
                size: 15,
                color: 'lightblue',
                symbol: 'circle',
                line: {{width: 3, color: 'darkblue'}}
            }},
            name: 'Earth (current)',
            hovertemplate: 'Earth<extra></extra>'
        }};

        var orbitTrace5 = {{
            x: [orbitData.sc_x[currentIdx]],
            y: [orbitData.sc_y[currentIdx]],
            mode: 'markers',
            type: 'scatter',
            marker: {{
                size: 18,
                color: orbitData.colors[currentIdx],
                symbol: 'square',
                line: {{width: 3, color: 'black'}}
            }},
            name: '{spacecraft_name} (current)',
            hovertemplate: 'Solar Orbiter<br>Ang Sep: ' + orbitData.ang_sep[currentIdx].toFixed(1) + '°<extra></extra>'
        }};

        var orbitLayout = {{
            title: 'XY Plane View (Heliocentric)',
            xaxis: {{
                title: 'X (AU)',
                scaleanchor: 'y',
                scaleratio: 1
            }},
            yaxis: {{
                title: 'Y (AU)'
            }},
            hovermode: 'closest',
            showlegend: true,
            height: 500
        }};

        Plotly.newPlot('orbit-plot', [orbitTrace1, orbitTrace2, orbitTrace3, orbitTrace4, orbitTrace5], orbitLayout);

        // Function to switch between plane views
        function switchPlane(plane) {{
            currentPlane = plane;

            // Update button styles
            document.getElementById('btn-xy').style.background = plane === 'xy' ? '#667eea' : '#ccc';
            document.getElementById('btn-xy').style.color = plane === 'xy' ? 'white' : '#333';
            document.getElementById('btn-xy').style.fontWeight = plane === 'xy' ? 'bold' : 'normal';

            document.getElementById('btn-yz').style.background = plane === 'yz' ? '#667eea' : '#ccc';
            document.getElementById('btn-yz').style.color = plane === 'yz' ? 'white' : '#333';
            document.getElementById('btn-yz').style.fontWeight = plane === 'yz' ? 'bold' : 'normal';

            document.getElementById('btn-xz').style.background = plane === 'xz' ? '#667eea' : '#ccc';
            document.getElementById('btn-xz').style.color = plane === 'xz' ? 'white' : '#333';
            document.getElementById('btn-xz').style.fontWeight = plane === 'xz' ? 'bold' : 'normal';

            var update = {{}};
            var layoutUpdate = {{}};

            if (plane === 'xy') {{
                update = {{
                    x: [
                        [0],
                        orbitData.earth_x,
                        orbitData.sc_x,
                        [orbitData.earth_x[currentIdx]],
                        [orbitData.sc_x[currentIdx]]
                    ],
                    y: [
                        [0],
                        orbitData.earth_y,
                        orbitData.sc_y,
                        [orbitData.earth_y[currentIdx]],
                        [orbitData.sc_y[currentIdx]]
                    ]
                }};
                layoutUpdate = {{
                    title: 'XY Plane View (Heliocentric)',
                    'xaxis.title': 'X (AU)',
                    'yaxis.title': 'Y (AU)'
                }};
            }} else if (plane === 'yz') {{
                update = {{
                    x: [
                        [0],
                        orbitData.earth_y,
                        orbitData.sc_y,
                        [orbitData.earth_y[currentIdx]],
                        [orbitData.sc_y[currentIdx]]
                    ],
                    y: [
                        [0],
                        orbitData.earth_z,
                        orbitData.sc_z,
                        [orbitData.earth_z[currentIdx]],
                        [orbitData.sc_z[currentIdx]]
                    ]
                }};
                layoutUpdate = {{
                    title: 'YZ Plane View (Heliocentric)',
                    'xaxis.title': 'Y (AU)',
                    'yaxis.title': 'Z (AU)'
                }};
            }} else if (plane === 'xz') {{
                update = {{
                    x: [
                        [0],
                        orbitData.earth_x,
                        orbitData.sc_x,
                        [orbitData.earth_x[currentIdx]],
                        [orbitData.sc_x[currentIdx]]
                    ],
                    y: [
                        [0],
                        orbitData.earth_z,
                        orbitData.sc_z,
                        [orbitData.earth_z[currentIdx]],
                        [orbitData.sc_z[currentIdx]]
                    ]
                }};
                layoutUpdate = {{
                    title: 'XZ Plane View (Heliocentric)',
                    'xaxis.title': 'X (AU)',
                    'yaxis.title': 'Z (AU)'
                }};
            }}

            Plotly.restyle('orbit-plot', update, [0, 1, 2, 3, 4]);
            Plotly.relayout('orbit-plot', layoutUpdate);
        }}

        // Create boresight view plot
        // Circle at 20 degrees
        var circle20 = {{
            type: 'scatter',
            x: Array.from({{length: 100}}, (_, i) => 20 * Math.cos(2 * Math.PI * i / 100)),
            y: Array.from({{length: 100}}, (_, i) => 20 * Math.sin(2 * Math.PI * i / 100)),
            mode: 'lines',
            line: {{color: 'gray', width: 1, dash: 'dot'}},
            showlegend: false,
            hoverinfo: 'skip'
        }};

        // Circle at 40 degrees
        var circle40 = {{
            type: 'scatter',
            x: Array.from({{length: 100}}, (_, i) => 40 * Math.cos(2 * Math.PI * i / 100)),
            y: Array.from({{length: 100}}, (_, i) => 40 * Math.sin(2 * Math.PI * i / 100)),
            mode: 'lines',
            line: {{color: 'gray', width: 1, dash: 'dot'}},
            showlegend: false,
            hoverinfo: 'skip'
        }};

        // Sun at center
        var boresightSun = {{
            x: [0],
            y: [0],
            mode: 'markers',
            marker: {{size: 25, color: '#F0E442', symbol: 'circle', line: {{width: 2, color: 'orange'}}}},
            name: 'Sun',
            hovertemplate: 'Sun<extra></extra>'
        }};

        // Current spacecraft position
        var boresightSC = {{
            x: [orbitData.long_sep[currentIdx]],
            y: [orbitData.lat_sep[currentIdx]],
            mode: 'markers',
            marker: {{size: 20, color: orbitData.colors[currentIdx], symbol: 'square', line: {{width: 3, color: 'black'}}}},
            name: 'Solar Orbiter',
            hovertemplate: 'Long: %{{x:.1f}}°<br>Lat: %{{y:.1f}}°<extra></extra>'
        }};

        // Next 7 days trajectory
        var next7days = Math.min(currentIdx + 7, orbitData.long_sep.length - 1);
        var futureLong = orbitData.long_sep.slice(currentIdx, next7days);
        var futureLat = orbitData.lat_sep.slice(currentIdx, next7days);

        var boresightFuture = {{
            x: futureLong,
            y: futureLat,
            mode: 'lines',
            line: {{color: '#0072B2', width: 2}},
            name: 'Next 7 days',
            hoverinfo: 'skip'
        }};

        var boresightLayout = {{
            title: 'Earth-Sun-Spacecraft Angle (Boresight View)',
            xaxis: {{
                title: 'Longitude Separation (°)',
                range: [-45, 45],
                zeroline: true,
                scaleanchor: 'y',
                scaleratio: 1
            }},
            yaxis: {{
                title: 'Latitude Separation (°)',
                range: [-45, 45],
                zeroline: true
            }},
            hovermode: 'closest',
            showlegend: true,
            height: 500,
            paper_bgcolor: 'white',
            plot_bgcolor: '#fafafa'
        }};

        Plotly.newPlot('boresight-plot', [circle20, circle40, boresightSun, boresightFuture, boresightSC], boresightLayout);

        // Time slider interactivity
        document.getElementById('time-slider').addEventListener('input', function(e) {{
            currentIdx = parseInt(e.target.value);

            // Update date display
            var dateStr = orbitData.dates[currentIdx];
            var date = new Date(dateStr);
            var options = {{ year: 'numeric', month: 'long', day: 'numeric' }};
            document.getElementById('current-date').textContent = date.toLocaleDateString('en-US', options);

            // Get angular separation for current index
            var angSep = orbitData.ang_sep[currentIdx];

            // Update usefulness display
            var usefulnessDiv = document.querySelector('.summary-item:first-child .status-yes, .summary-item:first-child .status-no');
            var usefulnessText = document.querySelector('.summary-item:first-child .summary-label + div + div');

            if (angSep < 20) {{
                usefulnessDiv.className = 'status-yes';
                usefulnessDiv.textContent = '✓ YES - USEFUL';
            }} else {{
                usefulnessDiv.className = 'status-no';
                usefulnessDiv.textContent = '✗ NOT OPTIMAL';
            }}
            usefulnessText.innerHTML = 'Angular separation: ' + angSep.toFixed(1) + '°';

            // Update Earth and Spacecraft positions based on current plane view
            var earthX, earthY, scX, scY;

            if (currentPlane === 'xy') {{
                earthX = orbitData.earth_x[currentIdx];
                earthY = orbitData.earth_y[currentIdx];
                scX = orbitData.sc_x[currentIdx];
                scY = orbitData.sc_y[currentIdx];
            }} else if (currentPlane === 'yz') {{
                earthX = orbitData.earth_y[currentIdx];
                earthY = orbitData.earth_z[currentIdx];
                scX = orbitData.sc_y[currentIdx];
                scY = orbitData.sc_z[currentIdx];
            }} else if (currentPlane === 'xz') {{
                earthX = orbitData.earth_x[currentIdx];
                earthY = orbitData.earth_z[currentIdx];
                scX = orbitData.sc_x[currentIdx];
                scY = orbitData.sc_z[currentIdx];
            }}

            // Update Earth position
            Plotly.restyle('orbit-plot', {{
                x: [[earthX]],
                y: [[earthY]]
            }}, [3]);

            // Update Solar Orbiter position with color based on usefulness
            Plotly.restyle('orbit-plot', {{
                x: [[scX]],
                y: [[scY]],
                'marker.color': [orbitData.colors[currentIdx]],
                'hovertemplate': ['Solar Orbiter<br>Ang Sep: ' + angSep.toFixed(1) + '°<extra></extra>']
            }}, [4]);

            // Update boresight plot
            // Update current spacecraft position
            Plotly.restyle('boresight-plot', {{
                x: [[orbitData.long_sep[currentIdx]]],
                y: [[orbitData.lat_sep[currentIdx]]],
                'marker.color': [orbitData.colors[currentIdx]]
            }}, [4]);

            // Update next 7 days trajectory
            var next7days = Math.min(currentIdx + 7, orbitData.long_sep.length - 1);
            var futureLong = orbitData.long_sep.slice(currentIdx, next7days);
            var futureLat = orbitData.lat_sep.slice(currentIdx, next7days);
            Plotly.restyle('boresight-plot', {{
                x: [futureLong],
                y: [futureLat]
            }}, [3]);
        }});
'''

    # Add GSE magnetic field plots if data available
    if mag_data_gse is not None and len(mag_data_gse) > 0:
        # Convert time to string for JSON serialization
        time_gse_str = [t.strftime('%Y-%m-%d %H:%M:%S') if hasattr(t, 'strftime') else str(t) for t in time_gse]
        mag_colors_gse = get_mag_colors(mag_mag_gse)

        html_template += f'''
        // GSE Magnetic Field Data
        var gseData = {{
            time: {json.dumps(time_gse_str)},
            bx: {json.dumps(replace_nan_with_none(mag_data_gse[:, 0]))},
            by: {json.dumps(replace_nan_with_none(mag_data_gse[:, 1]))},
            bz: {json.dumps(replace_nan_with_none(mag_data_gse[:, 2]))},
            mag: {json.dumps(replace_nan_with_none(mag_mag_gse))},
            colors: {mag_colors_gse}
        }};

        // Create GSE plots
        var gseTrace1 = {{
            x: gseData.time,
            y: gseData.bx,
            mode: 'lines',
            name: 'Bx',
            line: {{color: 'rgba(255, 0, 0, 0.3)', width: 1.5}}
        }};

        var gseTrace2 = {{
            x: gseData.time,
            y: gseData.by,
            mode: 'lines',
            name: 'By',
            line: {{color: 'rgba(0, 150, 0, 0.3)', width: 1.5}}
        }};

        // Color Bz based on southward threshold - use markers mode to show colors
        var bzColors = gseData.bz.map(function(val) {{
            return val < -20 ? 'rgb(255, 140, 0)' : 'rgb(0, 0, 255)';
        }});

        var gseTrace3 = {{
            x: gseData.time,
            y: gseData.bz,
            mode: 'lines+markers',
            name: 'Bz',
            line: {{color: 'blue', width: 0.5}},
            marker: {{color: bzColors, size: 3}}
        }};

        var gseTrace4 = {{
            x: gseData.time,
            y: gseData.mag,
            mode: 'markers',
            name: '|B|',
            marker: {{
                size: 3,
                color: gseData.colors
            }}
        }};

        var gseSubplot = {{
            grid: {{rows: 1, columns: 2, pattern: 'independent'}},
            annotations: [
                {{text: 'GSE Components', x: 0.2, y: 1.1, xref: 'paper', yref: 'paper', showarrow: false, font: {{size: 16, bold: true}}}},
                {{text: 'Magnitude', x: 0.8, y: 1.1, xref: 'paper', yref: 'paper', showarrow: false, font: {{size: 16, bold: true}}}}
            ]
        }};

        var gseLayout = {{
            title: 'Magnetic Field - GSE Coordinates (DEMO: Not rotated to GSE frame)',
            xaxis: {{title: 'Time', domain: [0, 0.48]}},
            yaxis: {{title: 'B (nT)'}},
            xaxis2: {{title: 'Time', domain: [0.52, 1]}},
            yaxis2: {{title: '|B| (nT)', anchor: 'x2'}},
            hovermode: 'x unified',
            showlegend: true,
            height: 400,
            annotations: [
                {{'text': 'Components (Bz orange when < -20 nT)', 'x': 0.24, 'y': 1.08, 'xref': 'paper', 'yref': 'paper', 'showarrow': false, 'font': {{'size': 14, 'color': '#666'}}}},
                {{'text': 'Magnitude (green = >40 nT)', 'x': 0.76, 'y': 1.08, 'xref': 'paper', 'yref': 'paper', 'showarrow': false, 'font': {{'size': 14, 'color': '#666'}}}}
            ]
        }};

        Plotly.newPlot('gse-plot', [
            Object.assign({{}}, gseTrace1, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, gseTrace2, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, gseTrace3, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, gseTrace4, {{xaxis: 'x2', yaxis: 'y2'}})
        ], gseLayout);
'''
    else:
        html_template += '''
        document.getElementById('gse-plot').innerHTML = '<p style="text-align:center; padding:50px; color:#999;">No GSE magnetic field data available for this time period</p>';
'''

    # Add RTN magnetic field plots if data available
    if mag_data_rtn is not None and len(mag_data_rtn) > 0:
        time_rtn_str = [t.strftime('%Y-%m-%d %H:%M:%S') if hasattr(t, 'strftime') else str(t) for t in time_rtn]
        mag_colors_rtn = get_mag_colors(mag_mag_rtn)

        html_template += f'''
        // RTN Magnetic Field Data
        var rtnData = {{
            time: {json.dumps(time_rtn_str)},
            br: {json.dumps(replace_nan_with_none(mag_data_rtn[:, 0]))},
            bt: {json.dumps(replace_nan_with_none(mag_data_rtn[:, 1]))},
            bn: {json.dumps(replace_nan_with_none(mag_data_rtn[:, 2]))},
            mag: {json.dumps(replace_nan_with_none(mag_mag_rtn))},
            colors: {mag_colors_rtn}
        }};

        // Create RTN plots
        var rtnTrace1 = {{
            x: rtnData.time,
            y: rtnData.br,
            mode: 'lines',
            name: 'Br (Radial)',
            line: {{color: 'rgba(255, 0, 0, 0.3)', width: 1.5}}
        }};

        var rtnTrace2 = {{
            x: rtnData.time,
            y: rtnData.bt,
            mode: 'lines',
            name: 'Bt (Tangential)',
            line: {{color: 'rgba(0, 150, 0, 0.3)', width: 1.5}}
        }};

        // Color Bn based on southward threshold - use markers mode to show colors
        var bnColors = rtnData.bn.map(function(val) {{
            return val < -20 ? 'rgb(255, 140, 0)' : 'rgb(0, 0, 255)';
        }});

        var rtnTrace3 = {{
            x: rtnData.time,
            y: rtnData.bn,
            mode: 'lines+markers',
            name: 'Bn (Normal)',
            line: {{color: 'blue', width: 0.5}},
            marker: {{color: bnColors, size: 3}}
        }};

        var rtnTrace4 = {{
            x: rtnData.time,
            y: rtnData.mag,
            mode: 'markers',
            name: '|B|',
            marker: {{
                size: 3,
                color: rtnData.colors
            }}
        }};

        var rtnLayout = {{
            title: 'Magnetic Field - RTN Coordinates',
            xaxis: {{title: 'Time', domain: [0, 0.48]}},
            yaxis: {{title: 'B (nT)'}},
            xaxis2: {{title: 'Time', domain: [0.52, 1]}},
            yaxis2: {{title: '|B| (nT)', anchor: 'x2'}},
            hovermode: 'x unified',
            showlegend: true,
            height: 400,
            annotations: [
                {{'text': 'Components (Bn orange when < -20 nT)', 'x': 0.24, 'y': 1.08, 'xref': 'paper', 'yref': 'paper', 'showarrow': false, 'font': {{'size': 14, 'color': '#666'}}}},
                {{'text': 'Magnitude (green = >40 nT)', 'x': 0.76, 'y': 1.08, 'xref': 'paper', 'yref': 'paper', 'showarrow': false, 'font': {{'size': 14, 'color': '#666'}}}}
            ]
        }};

        Plotly.newPlot('rtn-plot', [
            Object.assign({{}}, rtnTrace1, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, rtnTrace2, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, rtnTrace3, {{xaxis: 'x', yaxis: 'y'}}),
            Object.assign({{}}, rtnTrace4, {{xaxis: 'x2', yaxis: 'y2'}})
        ], rtnLayout);
'''
    else:
        html_template += '''
        document.getElementById('rtn-plot').innerHTML = '<p style="text-align:center; padding:50px; color:#999;">No RTN magnetic field data available for this time period</p>';
'''

    # Add UK cloud cover map
    html_template += '''
        // Generate UK cloud cover map
        function generateCloudMap() {
            var canvas = document.getElementById('cloud-map');
            var ctx = canvas.getContext('2d');

            // Draw UK/Ireland outline (simplified)
            ctx.fillStyle = '#e0f0ff';  // Light blue background (clear sky)
            ctx.fillRect(0, 0, 800, 600);

            // Draw land (simplified UK shape)
            ctx.fillStyle = '#90ee90';
            ctx.beginPath();
            // England
            ctx.moveTo(450, 500);
            ctx.lineTo(480, 450);
            ctx.lineTo(490, 400);
            ctx.lineTo(480, 350);
            ctx.lineTo(460, 300);
            ctx.lineTo(440, 250);
            ctx.lineTo(420, 200);
            // Scotland
            ctx.lineTo(400, 150);
            ctx.lineTo(380, 120);
            ctx.lineTo(360, 100);
            ctx.lineTo(340, 90);
            ctx.lineTo(320, 100);
            ctx.lineTo(340, 130);
            ctx.lineTo(360, 160);
            ctx.lineTo(370, 190);
            // Wales
            ctx.lineTo(350, 220);
            ctx.lineTo(330, 250);
            ctx.lineTo(340, 280);
            ctx.lineTo(360, 300);
            ctx.lineTo(380, 330);
            ctx.lineTo(400, 360);
            ctx.lineTo(420, 400);
            ctx.lineTo(430, 450);
            ctx.lineTo(440, 490);
            ctx.closePath();
            ctx.fill();

            // Ireland
            ctx.beginPath();
            ctx.ellipse(250, 300, 80, 120, 0, 0, 2 * Math.PI);
            ctx.fill();

            // Add randomized cloud patches
            var numClouds = Math.floor(Math.random() * 10) + 5;
            var clearPercentage = 100;

            ctx.fillStyle = 'rgba(200, 200, 200, 0.7)';
            for (var i = 0; i < numClouds; i++) {
                var x = Math.random() * 800;
                var y = Math.random() * 600;
                var width = Math.random() * 150 + 50;
                var height = Math.random() * 100 + 40;

                ctx.beginPath();
                ctx.ellipse(x, y, width, height, Math.random() * Math.PI, 0, 2 * Math.PI);
                ctx.fill();

                clearPercentage -= (width * height) / (800 * 600) * 20;
            }

            clearPercentage = Math.max(20, Math.min(100, clearPercentage));

            // Add grid labels
            ctx.fillStyle = '#333';
            ctx.font = 'bold 14px Arial';
            ctx.fillText('Scotland', 320, 130);
            ctx.fillText('England', 420, 350);
            ctx.fillText('Wales', 310, 280);
            ctx.fillText('Ireland', 220, 310);

            // Update weather info
            var weatherInfo = document.getElementById('weather-info');
            var isGood = clearPercentage > 60;

            weatherInfo.innerHTML = '<p style=\"font-size: 24px; color: ' + (isGood ? '#00cc66' : '#ff9933') + '; font-weight: bold;\">' +
                (isGood ? '\\u2713 MOSTLY CLEAR SKIES' : '\\u26a0 PARTLY CLOUDY') +
                '</p><p style=\"font-size: 16px; color: #666;\">Clear Sky Coverage: ' + clearPercentage.toFixed(0) + '%</p>' +
                '<p style=\"font-size: 14px; color: #999;\">' +
                (isGood ? 'Good conditions for aurora observation!' : 'Aurora viewing may be limited by clouds') +
                '</p>';
        }

        generateCloudMap();
    </script>
</body>
</html>
'''

    return html_template


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description='Create Space Weather Prediction Dashboard',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    # Default to last 3 days
    today = datetime.now()
    three_days_ago = today - timedelta(days=3)
    default_start = three_days_ago.strftime('%Y%m%d')
    default_end = today.strftime('%Y%m%d')

    parser.add_argument('--start-date', type=str, default=default_start,
                        help='Start date in YYYYMMDD format (default: last 3 days)')
    parser.add_argument('--end-date', type=str, default=default_end,
                        help='End date in YYYYMMDD format (default: today)')
    parser.add_argument('--input-file', type=str, default='trajectory_data.json',
                        help='Path to trajectory data JSON file')
    parser.add_argument('--name', type=str, default='Solar Orbiter',
                        help='Name of the spacecraft')
    parser.add_argument('--mag-data-path', type=str, default='/data/solo/mag',
                        help='Base path to magnetic field CDF files')

    args = parser.parse_args()

    # Extract trajectory data with extended range for orbit plot (add 3 months either side)
    print("\n=== Loading Trajectory Data ===")
    start_date = datetime.strptime(args.start_date, '%Y%m%d')
    end_date = datetime.strptime(args.end_date, '%Y%m%d')

    # Add 3 months padding for orbit visualization
    orbit_start = start_date - timedelta(days=90)
    orbit_end = end_date + timedelta(days=90)

    data, first_date_str, last_date_str = extract_trajectory_data(
        args.input_file, orbit_start.strftime('%Y%m%d'), orbit_end.strftime('%Y%m%d')
    )

    # Load magnetic field data (only for the requested 3-day period)

    mag_data_rtn, mag_mag_rtn, time_rtn, mag_data_gse, mag_mag_gse, time_gse = load_mag_data(
        start_date, end_date, args.mag_data_path
    )

    # Create dashboard
    print("\n=== Creating Dashboard ===")
    # Use actual mag field date range for display
    mag_first_date_str = start_date.strftime("%d %b %Y")
    mag_last_date_str = end_date.strftime("%d %b %Y")

    html_content = create_space_weather_dashboard(
        data, args.name, mag_first_date_str, mag_last_date_str,
        mag_data_rtn, mag_mag_rtn, time_rtn,
        mag_data_gse, mag_mag_gse, time_gse
    )

    # Save to file
    output_file = 'space_weather_dashboard.html'
    with open(output_file, 'w') as f:
        f.write(html_content)

    print(f"\n✓ Dashboard created: {output_file}")
    print(f"  Open this file in a web browser to view the interactive dashboard")


if __name__ == '__main__':
    main()
