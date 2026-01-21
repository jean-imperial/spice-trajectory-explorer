# Spacecraft Trajectory Extraction and Visualization

This repository contains tools for extracting / visualizing the trajectory of a Spacecraft in a SPICE kernel file like `somename_somedate_someversion.bsp`, along with space weather prediction dashboards that combine trajectory and magnetic field data.

## Features

- **Trajectory Extraction**: Extract spacecraft position data from SPICE kernels
- **Static Visualizations**: Create publication-quality PNG plots
- **Interactive HTML Dashboards**: Multi-tab interactive visualizations with time sliders
- **Space Weather Analysis**: Combine trajectory and magnetic field data for prediction assessment
- **Angular Separation Tracking**: Color-coded visualization for Earth space weather prediction usefulness
- **Multiple Coordinate Systems**: Support for heliocentric and geocentric views
- **3D Interactive Plots**: Full 3D trajectory exploration with camera controls

## Configuration

Create a `config.py` file in the repository root to specify the path to your magnetic field data:

```python
# config.py
WSL_SP_FLIGHT_DATA = "/path/to/your/magnetic/field/data/"
BASE_SP_FLIGHT_PATH = WSL_SP_FLIGHT_DATA
```

This is required for `space_weather_dashboard.py` to load magnetic field CDF files.

## Quick Start

1. **Setup environment and download SPICE kernels** (see [Setup](#setup))
2. **Extract trajectory data:**
   ```bash
   python extract_trajectory.py your_spacecraft.bsp --start-date 20250101 --end-date 20260101
   ```
3. **Create interactive visualization:**
   ```bash
   python plot_trajectory.py --start-date 20250101 --end-date 20260101 --name "Your Spacecraft" --interactive
   ```
4. **Generate space weather dashboard** (requires magnetic field data):
   ```bash
   python space_weather_dashboard.py --start-date 20251201 --end-date 20251231
   ```

## Setup

### 1. Install Dependencies

```bash
# You should probably do this in a venv!
python -m venv .venv
source .venv/bin/activate

# Upgrade pip if required
pip install --upgrade pip

# Now fetch the python libraries we need
pip install -r requirements.txt
```

And get the SPICE from NASA (one time only)
```bash
# Leapseconds kernel (time conversions)
wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls

# Planetary constants kernel
wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00010.tpc

# Planetary ephemeris kernel (Sun, Earth, etc. positions). Watch out thats 128mb +
wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de430.bsp
```

## 2. Run Scripts

### `explore_kernel.py`

Explore the SPICE kernel to see what trajectory data is available.

```bash
python explore_kernel.py <name_of_kernel.bsp>
```

Output includes:
- Spacecraft ID (NAIF ID)
- Time coverage intervals
- Duration of available data

### `extract_trajectory.py`

Extract spacecraft trajectory data from the SPICE kernel in J2000 frame with the SUN as observer at [0,0,0].

**Usage:**
```bash
python extract_trajectory.py <kernel.bsp> [--start-date YYYYMMDD] [--end-date YYYYMMDD] [--interval SECONDS]
```

**Parameters:**
- `<kernel.bsp>`: Path to the SPICE kernel file containing trajectory information
- `--start-date`: Start date in YYYYMMDD format (default: 20250101)
- `--end-date`: End date in YYYYMMDD format (default: 20500101)
- `--interval`: Time interval in seconds (default: 86400 for daily)
  - Daily: 86400
  - Hourly: 3600
  - 10-day: 864000 etc.

**Examples:**
```bash
# Extract full available trajectory with daily data points
python extract_trajectory.py somename_somedate_someversion.bsp

# Extract specific date range in J2000 frame
python extract_trajectory.py somename_somedate_someversion.bsp --start-date 20251112 --end-date 20260228

# Extract with hourly data points
python extract_trajectory.py somename_somedate_someversion.bsp --interval 3600

```

**Output:**
- `trajectory_data.json`: Position data for Sun, Earth, and the spacecraft in question


### `plot_trajectory.py`

Create png plots from extracted spacecraft trajectory data.

**Usage:**
```bash
python plot_trajectory.py [--start-date YYYYMMDD] [--end-date YYYYMMDD]
```

**Parameters:**
- `--start-date`: Start date in YYYYMMDD format (default: 20250101)
- `--end-date`: End date in YYYYMMDD format (default: 20500101)

**Examples:**
```bash
# Plot all data from trajectory_data.json
python plot_trajectory.py

# Plot specific date range and plots show the name of the spacecraft
python plot_trajectory.py --start-date 20251201 --end-date 20260301 --name "NASA IMAP"

# Create interactive HTML visualization with angular separation color-coding
python plot_trajectory.py --start-date 20251201 --end-date 20271231 --name "SOLAR ORBITER" --interactive
```

**Output:**
- `trajectory_details.png`: 4-panel analysis (XY, XZ, YZ planes + distance-time graph)
- `trajectory_simple.png`: Plot with centered Sun (orange), Earth (blue), Spacecraft (black)
- `trajectory_interactive.html`: Multi-tab interactive visualization (when using `--interactive` flag)

### `plot_trajectory.py --interactive`

Create advanced interactive HTML visualization with multiple viewing perspectives.

**Usage:**
```bash
python plot_trajectory.py [--start-date YYYYMMDD] [--end-date YYYYMMDD] [--name "SPACECRAFT"] --interactive
```

**Parameters:**
- `--interactive`: Enable interactive HTML generation (required)
- `--start-date`: Start date in YYYYMMDD format
- `--end-date`: End date in YYYYMMDD format
- `--name`: Spacecraft name for display

**Examples:**
```bash
# Create interactive visualization for Solar Orbiter
python plot_trajectory.py --start-date 20251201 --end-date 20271231 --name "SOLAR ORBITER" --interactive

# View different spacecraft trajectories interactively
python plot_trajectory.py --start-date 20250101 --end-date 20260101 --name "NASA IMAP" --interactive
```

**Output:** `trajectory_interactive.html` with three interactive tabs:
1. **Heliocentric View**: Sun-centered 4-panel view (XY, XZ, YZ planes + distance plot) with color-coded trajectories
2. **Geocentric View**: Earth-centered view showing spacecraft relative to Earth, Sun, and L1 point
3. **3D Interactive View**: Full 3D trajectory with rotation and camera controls


### `space_weather_dashboard.py`

Create a comprehensive space weather prediction dashboard combining trajectory and magnetic field data.

**Usage:**
```bash
python space_weather_dashboard.py [--start-date YYYYMMDD] [--end-date YYYYMMDD]
```

**Parameters:**
- `--start-date`: Start date for magnetic field data in YYYYMMDD format (default: 3 days ago)
- `--end-date`: End date for magnetic field data in YYYYMMDD format (default: today)
- `--input-file`: Path to trajectory JSON file (default: trajectory_data.json)
- `--name`: Spacecraft name (default: Solar Orbiter)
- `--mag-data-path`: Base path to magnetic field CDF files

**Examples:**
```bash
# Create dashboard for last 3 days (default)
python space_weather_dashboard.py

# Specific date range
python space_weather_dashboard.py --start-date 20251201 --end-date 20251231
```

**Output:** `space_weather_dashboard.html`

**Features:**
- **Space Weather Prediction Summary**:
  - Spacecraft usefulness assessment for Earth space weather prediction
  - Southward magnetic field event detection (Bz < -20 nT)
  - High magnetic field strength detection (|B| > 40 nT)
  - GSE Z-component significance assessment
- **Interactive Orbit Visualization**:
  - Switch between XY, YZ, and XZ plane views
  - Color-coded trajectory by angular separation
  - Boresight view showing spacecraft position relative to Earth-Sun line
  - Time slider to explore different orbit positions
- **Magnetic Field Plots**:
  - RTN (Radial-Tangential-Normal) coordinate system
  - GSE (Geocentric Solar Ecliptic) coordinate system
  - Component and magnitude displays
  - Automatic highlighting of significant events
- **Additional Information**:
  - Link to Solar Orbiter SWA (Solar Wind Analyser) quicklook data
  - UK & Ireland aurora viewing conditions (demo visualization)

**Requirements:**
- Magnetic field data in CDF format (configurable path)
- Trajectory data from `extract_trajectory.py`
- Python packages: `spacepy` (for CDF file reading), `plotly`, `numpy`

### `orbit_visualizer.html`

Interactive 3D web-based visualization of the spacecraft trajectory file `trajectory_data.json` you have created above.

**Usage:**
1. Ensure `trajectory_data.json` is in the same directory as `orbit_visualizer.html`
2. Run a local web server, e.g., using Python:
   ```bash
   python -m http.server 8000
   ```
3. Open `orbit_visualizer.html` in a browser at `http://localhost:8000/orbit_visualizer.html`

**Features:**
- **3D Orbit View**: Interactive 3D visualization of Sun, Earth, and spacecraft orbits
- **Time Navigation**: Slider to navigate through mission timeline
- **Playback Controls**: Play/pause animation with adjustable speed
- **Camera Controls**:
  - Mouse drag to rotate view
  - Mouse wheel to zoom in/out
  - Reset button to return to default view

**Controls:**
- **Drag**: Rotate the view
- **Scroll**: Zoom in/out

## HTML Templates

HTML template files are provided in the `templates/` directory for reference:
- `templates/space_weather_dashboard_template.html`: Base template for space weather dashboard
- `templates/trajectory_interactive_template.html`: Base template for interactive trajectory plots

These templates show the structure and styling used by the Python scripts. The actual HTML files are generated dynamically with data embedded from the trajectory and magnetic field files.

## Additional Utilities

### `plot_trajectory_different_missions.py`

Compare trajectories from multiple spacecraft missions using SPICE kernels.

**Usage:**
```bash
python plot_trajectory_different_missions.py [--start-date YYYYMMDD] [--end-date YYYYMMDD]
```

**Features:**
- Automatic kernel download from NASA SPICE repositories
- Multi-mission trajectory comparison
- Side-by-side plots for different spacecraft

### `load_cdf.py`

Utility module for loading and processing magnetic field data from CDF files.

**Features:**
- Efficient CDF file reading with caching
- Version filtering to select latest data files
- Parallel processing for faster data loading
- Used by `space_weather_dashboard.py` for magnetic field data

**Requirements:**
- `cdflib` package for reading CDF files
- `spacepy` (optional, for additional functionality)

## Project Structure

```
spice-trajectory-explorer/
├── README.md                          # This file
├── requirements.txt                   # Python dependencies
├── config.py                          # Configuration for data paths
├── extract_trajectory.py              # Extract trajectory from SPICE kernels
├── explore_kernel.py                  # Inspect SPICE kernel contents
├── plot_trajectory.py                 # Create static and interactive plots
├── space_weather_dashboard.py         # Space weather prediction dashboard
├── load_cdf.py                        # Magnetic field CDF file utilities
├── plot_trajectory_different_missions.py  # Multi-mission comparisons
├── orbit_visualizer.html              # 3D orbit visualization (standalone)
├── templates/                         # HTML templates (reference)
│   ├── space_weather_dashboard_template.html
│   └── trajectory_interactive_template.html
├── examples/                          # Example scripts and outputs
├── naif0012.tls                       # SPICE leapseconds kernel
├── pck00010.tpc                       # SPICE planetary constants
├── de430.bsp                          # SPICE planetary ephemeris
└── *.bsp                              # Spacecraft SPICE kernels
```

- **File outputs**: Check the generated HTML files work best in modern browsers (Chrome, Firefox, Edge)