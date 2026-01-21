#!/usr/bin/env python3
"""
Create plots of trajectory data for multiple missions using SPICE kernels

Usage:
  python plot_trajectory_different_missions.py [--start-date YYYYMMDD] [--end-date YYYYMMDD]

Examples:
  python plot_trajectory_different_missions.py --start-date 20250901 --end-date 20260228
  python plot_trajectory_different_missions.py  # Uses default date range
"""
import json
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import argparse
from matplotlib.lines import Line2D
import spiceypy as spice
import os
from pathlib import Path
import urllib.request
import urllib.error

# Base directory for downloaded kernels
KERNEL_DIR = Path.home() / "spice_kernels_auto"

# Mission configurations with downloadable kernel URLs
MISSIONS = {
    'Solar Orbiter': {
        'spice_id': -144,  # Solar Orbiter NAIF ID
        'color': 'orange',
        'linestyle': '-',
        'marker': 's',
        'kernels': [
            {
                'name': 'solo_orbit.bsp',
                'url': 'https://naif.jpl.nasa.gov/pub/naif/pds/data/solo-j-spice-6-v1.0/sosp_1000/data/spk/solo_ANC_soc-orbit_20200210-20301120_V1_00288_V01.bsp',
                'type': 'spk'
            }
        ]
    },
    'ACE': {
        'spice_id': -92,  # ACE NAIF ID
        'color': 'blue',
        'linestyle': '-',
        'marker': '^',
        'kernels': [
            {
                'name': 'ace_orbit.bsp',
                'url': 'https://naif.jpl.nasa.gov/pub/naif/pds/data/ace-j-spice-6-v1.0/acesp_1000/data/spk/ace_1997_2006.bsp',
                'type': 'spk'
            }
        ]
    },
    'Wind': {
        'spice_id': -8,  # Wind NAIF ID
        'color': 'green',
        'linestyle': '-',
        'marker': 'v',
        'kernels': [
            {
                'name': 'wind_orbit.bsp',
                'url': 'https://naif.jpl.nasa.gov/pub/naif/pds/data/wind-j-spice-6-v1.0/windsp_1000/data/spk/wind_1994_2018.bsp',
                'type': 'spk'
            }
        ]
    }
}

# Standard kernels that are always needed
STANDARD_KERNELS = [
    {
        'name': 'naif0012.tls',
        'url': 'https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls',
        'type': 'lsk'
    },
    {
        'name': 'de440.bsp',
        'url': 'https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440.bsp',
        'type': 'spk'
    },
    {
        'name': 'pck00010.tpc',
        'url': 'https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00010.tpc',
        'type': 'pck'
    }
]

def download_kernel(kernel_info, kernel_dir):
    """
    Download a SPICE kernel if it doesn't exist locally

    Args:
        kernel_info (dict): Dictionary with 'name', 'url', and 'type'
        kernel_dir (Path): Directory to save the kernel

    Returns:
        Path: Path to the downloaded kernel file, None if failed
    """
    kernel_path = kernel_dir / kernel_info['name']

    # If kernel already exists, return the path
    if kernel_path.exists():
        print(f"  ✓ Found existing: {kernel_info['name']}")
        return kernel_path

    # Create directory if it doesn't exist
    kernel_dir.mkdir(parents=True, exist_ok=True)

    print(f"  ⬇ Downloading: {kernel_info['name']}")

    try:
        # Download with progress indication for large files
        def show_progress(block_num, block_size, total_size):
            if total_size > 0:
                percent = min(100, (block_num * block_size * 100) // total_size)
                if block_num % 100 == 0:  # Show progress every 100 blocks
                    print(f"    {percent}% downloaded", end='\r')

        urllib.request.urlretrieve(
            kernel_info['url'],
            kernel_path,
            reporthook=show_progress
        )
        print(f"    100% downloaded ✓")
        return kernel_path

    except urllib.error.URLError as e:
        print(f"    ✗ Download failed: {e}")
        return None
    except Exception as e:
        print(f"    ✗ Unexpected error: {e}")
        return None

def load_standard_kernels():
    """Download and load standard SPICE kernels"""
    print("Loading standard SPICE kernels...")

    loaded_count = 0
    for kernel_info in STANDARD_KERNELS:
        kernel_path = download_kernel(kernel_info, KERNEL_DIR / 'generic')

        if kernel_path and kernel_path.exists():
            try:
                spice.furnsh(str(kernel_path))
                print(f"  ✓ Loaded: {kernel_info['name']}")
                loaded_count += 1
            except Exception as e:
                print(f"  ✗ Failed to load {kernel_info['name']}: {e}")
        else:
            print(f"  ✗ Could not download {kernel_info['name']}")

    if loaded_count == 0:
        print("⚠️  WARNING: No standard kernels loaded!")
        return False

    return True

def load_mission_kernels(mission_name, mission_config):
    """Download and load SPICE kernels for a specific mission"""
    print(f"\nLoading kernels for {mission_name}...")

    loaded_kernels = []
    mission_dir = KERNEL_DIR / mission_name.lower().replace(' ', '_')

    for kernel_info in mission_config['kernels']:
        kernel_path = download_kernel(kernel_info, mission_dir)

        if kernel_path and kernel_path.exists():
            try:
                spice.furnsh(str(kernel_path))
                loaded_kernels.append(kernel_info['name'])
                print(f"  ✓ Loaded: {kernel_info['name']}")
            except Exception as e:
                print(f"  ✗ Failed to load {kernel_info['name']}: {e}")
        else:
            print(f"  ✗ Could not download {kernel_info['name']}")

    return loaded_kernels

def compute_trajectory_data(mission_name, mission_config, start_time, end_time, time_step_hours=24):
    """
    Compute trajectory data for a mission using SPICE

    Args:
        mission_name (str): Name of the mission
        mission_config (dict): Mission configuration
        start_time (datetime): Start time
        end_time (datetime): End time
        time_step_hours (float): Time step in hours

    Returns:
        list: Trajectory data points
    """
    print(f"\nComputing trajectory for {mission_name}...")

    try:
        # Convert datetime to ET (ephemeris time)
        start_et = spice.datetime2et(start_time)
        end_et = spice.datetime2et(end_time)
    except Exception as e:
        print(f"  ✗ Error converting times: {e}")
        return []

    # Create time array
    time_step_seconds = time_step_hours * 3600
    et_times = np.arange(start_et, end_et, time_step_seconds)

    trajectory_data = []
    spice_id = mission_config['spice_id']

    success_count = 0
    for i, et in enumerate(et_times):
        try:
            # Get spacecraft position relative to Sun
            sc_pos, _ = spice.spkpos(str(spice_id), et, 'ECLIPJ2000', 'NONE', 'SUN')

            # Get Earth position relative to Sun
            earth_pos, _ = spice.spkpos('399', et, 'ECLIPJ2000', 'NONE', 'SUN')

            # Convert ET back to UTC string
            utc_str = spice.et2utc(et, 'C', 0)

            data_point = {
                'utc': utc_str,
                'sc_x': sc_pos[0],
                'sc_y': sc_pos[1],
                'sc_z': sc_pos[2],
                'earth_x': earth_pos[0],
                'earth_y': earth_pos[1],
                'earth_z': earth_pos[2]
            }
            trajectory_data.append(data_point)
            success_count += 1

        except Exception as e:
            if success_count == 0 and i < 5:  # Only show first few errors
                print(f"  Warning: Position computation failed: {e}")
            continue

    print(f"  ✓ Computed {len(trajectory_data)} trajectory points")
    return trajectory_data

def load_all_mission_data(start_date_str, end_date_str):
    """
    Load trajectory data for all missions

    Args:
        start_date_str (str): Start date in YYYYMMDD format
        end_date_str (str): End date in YYYYMMDD format

    Returns:
        tuple: (mission_trajectories, start_date, end_date)
    """
    # Parse dates
    try:
        start_date = datetime.strptime(start_date_str, '%Y%m%d')
        end_date = datetime.strptime(end_date_str, '%Y%m%d')
    except ValueError as e:
        print(f"Error: Invalid date format. Please use YYYYMMDD format.")
        print(f"Details: {e}")
        exit(1)

    print(f"Loading trajectory data from {start_date_str} to {end_date_str}")
    print(f"Kernels will be downloaded to: {KERNEL_DIR}")

    # Clear any existing kernels
    spice.kclear()

    # Load standard kernels
    if not load_standard_kernels():
        print("Failed to load standard kernels. Exiting.")
        return {}, start_date, end_date

    mission_trajectories = {}

    for mission_name, mission_config in MISSIONS.items():
        try:
            # Load mission-specific kernels
            loaded_kernels = load_mission_kernels(mission_name, mission_config)

            if loaded_kernels:
                # Compute trajectory data
                trajectory_data = compute_trajectory_data(
                    mission_name, mission_config, start_date, end_date
                )

                if trajectory_data:
                    mission_trajectories[mission_name] = {
                        'data': trajectory_data,
                        'config': mission_config,
                        'loaded_kernels': loaded_kernels
                    }
                    print(f"  ✓ {mission_name} trajectory loaded successfully")
                else:
                    print(f"  ✗ No trajectory data computed for {mission_name}")
            else:
                print(f"  ✗ No kernels loaded for {mission_name}, skipping...")

        except Exception as e:
            print(f"  ✗ Error processing {mission_name}: {e}")
            continue

    return mission_trajectories, start_date, end_date

# ...existing code for plot_multi_mission_trajectory function stays the same...

def plot_multi_mission_trajectory(mission_trajectories, start_date, end_date):
    """
    Create trajectory plots for multiple missions

    Args:
        mission_trajectories (dict): Dictionary with mission trajectory data
        start_date (datetime): Start date
        end_date (datetime): End date

    Returns:
        tuple: (output_file1, output_file2) - names of created plot files
    """
    if not mission_trajectories:
        print("No mission data available for plotting")
        return None, None

    # Convert to AU
    km_to_au = 1.0 / 149597870.7

    # Plot styling constants
    sun_plot_size = 600
    sun_legend_size = 12
    legend_label_spacing = 1.11

    first_date_str = start_date.strftime("%d %b %Y")
    last_date_str = end_date.strftime("%d %b %Y")

    # Create detailed trajectory plot (4 subplots)
    fig = plt.figure(figsize=(20, 14))

    # Main XY plane view
    ax1 = plt.subplot(2, 2, 1)
    ax1.scatter(0, 0, s=sun_plot_size, c='orange', marker='o', zorder=5,
                edgecolors='darkorange', linewidths=3)

    # Plot each mission
    for mission_name, mission_info in mission_trajectories.items():
        data = mission_info['data']
        config = mission_info['config']

        # Extract arrays and convert to AU
        sc_x = np.array([p['sc_x'] for p in data]) * km_to_au
        sc_y = np.array([p['sc_y'] for p in data]) * km_to_au
        sc_z = np.array([p['sc_z'] for p in data]) * km_to_au
        earth_x = np.array([p['earth_x'] for p in data]) * km_to_au
        earth_y = np.array([p['earth_y'] for p in data]) * km_to_au
        earth_z = np.array([p['earth_z'] for p in data]) * km_to_au

        # Plot trajectory
        ax1.plot(sc_x, sc_y, color=config['color'], linewidth=2.5,
                label=f'{mission_name} trajectory', zorder=3, linestyle=config['linestyle'])

        # Mark start and end points
        ax1.scatter(sc_x[0], sc_y[0], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='black', linewidths=2, alpha=0.7, zorder=6)
        ax1.scatter(sc_x[-1], sc_y[-1], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='red', linewidths=2, zorder=6)

    # Plot Earth orbit (using data from first mission)
    first_mission = list(mission_trajectories.values())[0]
    earth_data = first_mission['data']
    earth_x_plot = np.array([p['earth_x'] for p in earth_data]) * km_to_au
    earth_y_plot = np.array([p['earth_y'] for p in earth_data]) * km_to_au
    earth_z_plot = np.array([p['earth_z'] for p in earth_data]) * km_to_au

    ax1.plot(earth_x_plot, earth_y_plot, 'b--', linewidth=1.5, alpha=0.4, label='Earth orbit')
    ax1.scatter(earth_x_plot[0], earth_y_plot[0], s=120, c='blue', marker='o',
                edgecolors='darkblue', linewidths=2, label='Earth (start)', zorder=4)
    ax1.scatter(earth_x_plot[-1], earth_y_plot[-1], s=120, c='cyan', marker='o',
                edgecolors='darkblue', linewidths=2, label='Earth (end)', zorder=4)

    # Add sun to legend
    sun_legend1 = Line2D([0], [0], marker='o', color='w', markerfacecolor='orange',
                         markersize=sun_legend_size, markeredgecolor='darkorange',
                         markeredgewidth=1, label='Sun')
    ax1.legend(handles=ax1.get_legend_handles_labels()[0] + [sun_legend1],
               loc='best', fontsize=9, labelspacing=legend_label_spacing)
    ax1.set_xlabel('X (AU)', fontsize=11, fontweight='bold')
    ax1.set_ylabel('Y (AU)', fontsize=11, fontweight='bold')
    ax1.set_title('XY Plane View (Heliocentric)', fontsize=13, fontweight='bold')
    ax1.grid(True, alpha=0.3, linestyle='--')
    ax1.axis('equal')

    # XZ plane view
    ax2 = plt.subplot(2, 2, 2)
    ax2.scatter(0, 0, s=sun_plot_size, c='orange', marker='o', zorder=5,
                edgecolors='darkorange', linewidths=3)

    for mission_name, mission_info in mission_trajectories.items():
        data = mission_info['data']
        config = mission_info['config']
        sc_x = np.array([p['sc_x'] for p in data]) * km_to_au
        sc_z = np.array([p['sc_z'] for p in data]) * km_to_au

        ax2.plot(sc_x, sc_z, color=config['color'], linewidth=2.5,
                label=f'{mission_name}', zorder=3, linestyle=config['linestyle'])
        ax2.scatter(sc_x[0], sc_z[0], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='black', linewidths=2, alpha=0.7, zorder=6)
        ax2.scatter(sc_x[-1], sc_z[-1], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='red', linewidths=2, zorder=6)

    ax2.plot(earth_x_plot, earth_z_plot, 'b--', linewidth=1.5, alpha=0.4, label='Earth orbit')
    sun_legend2 = Line2D([0], [0], marker='o', color='w', markerfacecolor='orange',
                         markersize=sun_legend_size, markeredgecolor='darkorange',
                         markeredgewidth=1, label='Sun')
    ax2.legend(handles=ax2.get_legend_handles_labels()[0] + [sun_legend2],
               loc='lower right', fontsize=9, labelspacing=legend_label_spacing)
    ax2.set_xlabel('X (AU)', fontsize=11, fontweight='bold')
    ax2.set_ylabel('Z (AU)', fontsize=11, fontweight='bold')
    ax2.set_title('XZ Plane View (Heliocentric)', fontsize=13, fontweight='bold')
    ax2.grid(True, alpha=0.3, linestyle='--')
    ax2.axis('equal')

    # YZ plane view
    ax3 = plt.subplot(2, 2, 3)
    ax3.scatter(0, 0, s=sun_plot_size, c='orange', marker='o', zorder=5,
                edgecolors='darkorange', linewidths=3)

    for mission_name, mission_info in mission_trajectories.items():
        data = mission_info['data']
        config = mission_info['config']
        sc_y = np.array([p['sc_y'] for p in data]) * km_to_au
        sc_z = np.array([p['sc_z'] for p in data]) * km_to_au

        ax3.plot(sc_y, sc_z, color=config['color'], linewidth=2.5,
                label=f'{mission_name}', zorder=3, linestyle=config['linestyle'])
        ax3.scatter(sc_y[0], sc_z[0], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='black', linewidths=2, alpha=0.7, zorder=6)
        ax3.scatter(sc_y[-1], sc_z[-1], s=100, c=config['color'], marker=config['marker'],
                    edgecolors='red', linewidths=2, zorder=6)

    ax3.plot(earth_y_plot, earth_z_plot, 'b--', linewidth=1.5, alpha=0.4, label='Earth orbit')
    sun_legend3 = Line2D([0], [0], marker='o', color='w', markerfacecolor='orange',
                         markersize=sun_legend_size, markeredgecolor='darkorange',
                         markeredgewidth=1, label='Sun')
    ax3.legend(handles=ax3.get_legend_handles_labels()[0] + [sun_legend3],
               loc='best', fontsize=9, labelspacing=legend_label_spacing)
    ax3.set_xlabel('Y (AU)', fontsize=11, fontweight='bold')
    ax3.set_ylabel('Z (AU)', fontsize=11, fontweight='bold')
    ax3.set_title('YZ Plane View (Heliocentric)', fontsize=13, fontweight='bold')
    ax3.grid(True, alpha=0.3, linestyle='--')
    ax3.axis('equal')

    # Distance vs time plot
    ax4 = plt.subplot(2, 2, 4)

    for mission_name, mission_info in mission_trajectories.items():
        data = mission_info['data']
        config = mission_info['config']

        sc_x = np.array([p['sc_x'] for p in data]) * km_to_au
        sc_y = np.array([p['sc_y'] for p in data]) * km_to_au
        sc_z = np.array([p['sc_z'] for p in data]) * km_to_au

        days = np.arange(len(data))
        sc_dist = np.sqrt(sc_x**2 + sc_y**2 + sc_z**2)

        ax4.plot(days, sc_dist, color=config['color'], linewidth=2,
                label=f'{mission_name} distance from Sun', linestyle=config['linestyle'])

    # Plot Earth distance
    earth_dist = np.sqrt(earth_x_plot**2 + earth_y_plot**2 + earth_z_plot**2)
    days_earth = np.arange(len(earth_dist))
    ax4.plot(days_earth, earth_dist, 'b--', linewidth=1.5, alpha=0.7, label='Earth distance from Sun')

    ax4.set_xlabel('Days from Start', fontsize=11, fontweight='bold')
    ax4.set_ylabel('Distance (AU)', fontsize=11, fontweight='bold')
    ax4.set_title('Distance from Sun vs Time', fontsize=13, fontweight='bold')
    ax4.grid(True, alpha=0.3, linestyle='--')
    ax4.legend(loc='best', fontsize=9)

    plt.suptitle(f'Multi-Mission Trajectories \n{first_date_str} to {last_date_str}',
                 fontsize=16, fontweight='bold', y=0.995)
    plt.tight_layout()

    output_file1 = 'multi_mission_trajectory_details.png'
    plt.savefig(output_file1, dpi=300, bbox_inches='tight')
    print(f"\n✓ Created {output_file1}")

    # Create simple trajectory plot
    fig2, ax = plt.subplots(1, 1, figsize=(16, 16))

    # Sun (orange circle)
    ax.scatter(0, 0, s=1000, c='orange', marker='o', zorder=5,
               edgecolors='darkorange', linewidths=4)

    # Plot each mission
    for mission_name, mission_info in mission_trajectories.items():
        data = mission_info['data']
        config = mission_info['config']

        sc_x = np.array([p['sc_x'] for p in data]) * km_to_au
        sc_y = np.array([p['sc_y'] for p in data]) * km_to_au

        # Spacecraft trajectory
        ax.plot(sc_x, sc_y, color=config['color'], linewidth=3,
               label=f'{mission_name} trajectory', zorder=3, linestyle=config['linestyle'])

        # Mark start and end
        ax.scatter(sc_x[0], sc_y[0], s=150, c=config['color'], marker=config['marker'],
                   edgecolors='darkgreen', linewidths=2, alpha=0.8, zorder=6)
        ax.scatter(sc_x[-1], sc_y[-1], s=150, c=config['color'], marker=config['marker'],
                   edgecolors='darkred', linewidths=2, zorder=6)

    # Earth orbit and position
    ax.plot(earth_x_plot, earth_y_plot, 'b--', linewidth=1, alpha=0.3, label='Earth orbit')
    ax.scatter(earth_x_plot[-1], earth_y_plot[-1], s=300, c='blue', marker='o',
               label='Earth', zorder=4, edgecolors='darkblue', linewidths=3)

    # Add sun to legend
    sun_legend_large = Line2D([0], [0], marker='o', color='w', markerfacecolor='orange',
                              markersize=sun_legend_size, markeredgecolor='darkorange',
                              markeredgewidth=1.5, label='Sun')
    ax.legend(handles=ax.get_legend_handles_labels()[0] + [sun_legend_large],
              loc='best', fontsize=12, labelspacing=legend_label_spacing)

    # Formatting
    ax.set_xlabel('X (AU)', fontsize=14, fontweight='bold')
    ax.set_ylabel('Y (AU)', fontsize=14, fontweight='bold')
    ax.set_title(f'Multi-Mission Trajectories\n{first_date_str} to {last_date_str}',
                 fontsize=16, fontweight='bold')
    ax.grid(True, alpha=0.3, linestyle='--', linewidth=1)
    ax.axis('equal')

    # Add annotations
    ax.annotate('', xy=(0.5, 0), xytext=(0, 0),
                arrowprops=dict(arrowstyle='->', lw=1.5, color='gray', alpha=0.5))
    ax.text(0.25, -0.05, '0.5 AU', fontsize=10, color='gray', ha='center')

    plt.tight_layout()
    output_file2 = 'multi_mission_trajectory_simple.png'
    plt.savefig(output_file2, dpi=300, bbox_inches='tight')
    print(f"✓ Created {output_file2}")

    plt.close('all')

    return output_file1, output_file2

def main():
    """Main function to parse arguments and run the multi-mission trajectory plotting."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Plot multi-mission spacecraft trajectory data using SPICE kernels',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --start-date 20200901 --end-date 20201231
  %(prog)s  # Uses default date range

Note: SPICE kernels will be automatically downloaded to ~/spice_kernels_auto/
        """
    )
    parser.add_argument('--start-date', type=str, default='20200101',
                        help='Start date in YYYYMMDD format (default: 20200101)')
    parser.add_argument('--end-date', type=str, default='20200331',
                        help='End date in YYYYMMDD format (default: 20200331)')

    args = parser.parse_args()

    try:
        # Load trajectory data for all missions
        mission_trajectories, start_date, end_date = load_all_mission_data(
            args.start_date, args.end_date
        )

        if mission_trajectories:
            # Create plots
            plot_multi_mission_trajectory(mission_trajectories, start_date, end_date)

            # Print summary
            print(f"\n" + "="*60)
            print("MISSION SUMMARY")
            print("="*60)
            for mission_name, mission_info in mission_trajectories.items():
                data_points = len(mission_info['data'])
                kernels_loaded = len(mission_info['loaded_kernels'])
                print(f"{mission_name:15}: {data_points:4d} points, {kernels_loaded} kernels loaded")
            print("="*60)
            print(f"Kernel cache location: {KERNEL_DIR}")
            print("="*60)
        else:
            print("No mission data could be loaded.")
            print("This may be due to:")
            print("- Network connectivity issues")
            print("- Kernel availability for the requested date range")
            print("- SPICE kernel compatibility issues")

    except Exception as e:
        print(f"Error in main execution: {e}")

    finally:
        # Clean up SPICE kernels
        spice.kclear()

if __name__ == '__main__':
    main()