# SPICE Trajectory Explorer - Solar Orbiter Fork

Fork of [alastairtree/spice-trajectory-explorer](https://github.com/alastairtree/spice-trajectory-explorer) focused on Solar Orbiter trajectory visualization and space weather dashboard analysis.

## Main Features

### Interactive Trajectory Visualization
Create multi-tab interactive HTML dashboards showing spacecraft trajectories in heliocentric and geocentric views with angular separation analysis for space weather prediction assessment.

### Space Weather Dashboard
Comprehensive dashboard combining trajectory data with magnetic field measurements, featuring automatic event detection and real-time space weather prediction usefulness assessment.

## Quick Start

1. **Setup environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Download SPICE kernels** (one-time setup):
  Or get your kernels from your favourite source. I downloaded Solar Orbtiter kernels from https://s2e2.cosmos.esa.int/bitbucket/projects/SPICE_KERNELS/repos/solar-orbiter/browse. You can get NASA ones from here:

   ```bash
   # Leapseconds kernel
   wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls

   # Planetary constants kernel
   wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00010.tpc

   # Planetary ephemeris kernel (128 MB)
   wget https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de430.bsp
   ```

3. **Create interactive trajectory visualization:**
   ```bash
   python plot_trajectory.py --start-date 20251201 --end-date 20260301 --name "SOLAR ORBITER" --interactive
   ```

4. **Generate space weather dashboard:**
   ```bash
   python space_weather_dashboard.py --start-date 20260117 --end-date 20260120 --name "SOLAR ORBITER"
   ```

## Configuration

For `space_weather_dashboard.py`, create a `config.py` file:

```python
# config.py
WSL_SP_FLIGHT_DATA = "/path/to/your/magnetic/field/data/"
BASE_SP_FLIGHT_PATH = WSL_SP_FLIGHT_DATA
```

## Main Scripts

### `plot_trajectory.py --interactive`

Create interactive HTML visualization with multiple viewing perspectives and angular separation analysis.

**Usage:**
```bash
python plot_trajectory.py --start-date YYYYMMDD --end-date YYYYMMDD --name "SPACECRAFT" --interactive
```

**Examples:**
```bash
# Create interactive visualization for Solar Orbiter
python plot_trajectory.py --start-date 20251201 --end-date 20271231 --name "SOLAR ORBITER" --interactive

# View different spacecraft trajectories
python plot_trajectory.py --start-date 20250101 --end-date 20260101 --name "NASA IMAP" --interactive
```

**Output:** `trajectory_interactive.html` with three interactive tabs:
1. **Heliocentric View**: Sun-centered 4-panel view with color-coded trajectories by angular separation
2. **Geocentric View**: Earth-centered view showing spacecraft relative to Earth, Sun, and L1 point
3. **3D Interactive View**: Full 3D trajectory with rotation and camera controls



### `space_weather_dashboard.py`

Create comprehensive space weather prediction dashboard combining trajectory and magnetic field data.

**Usage:**
```bash
python space_weather_dashboard.py --start-date YYYYMMDD --end-date YYYYMMDD --name "SPACECRAFT"
```

**Examples:**
```bash
# Create dashboard for Solar Orbiter
python space_weather_dashboard.py --start-date 20260117 --end-date 20260120 --name "SOLAR ORBITER"
```

**Output:** `space_weather_dashboard.html`

**Features:**
- **Space Weather Prediction Assessment**: Spacecraft usefulness for Earth space weather prediction with event detection (southward Bz < -20 nT, high |B| > 40 nT)
- **Interactive Orbit Views**: XY, YZ, XZ plane views with color-coded trajectory by angular separation and time slider
- **Magnetic Field Plots**: RTN and GSE coordinate systems with component and magnitude displays
- **Event Highlighting**: Automatic detection and visualization of significant magnetic field events

**Requirements:**
- Magnetic field data in CDF format (path configured in `config.py`)
- Trajectory data from `extract_trajectory.py` or similar
- Python packages: `spacepy`, `plotly`, `numpy`

## Additional Tools

For trajectory extraction, kernel exploration, and other utilities, see the [original repository](https://github.com/alastairtree/spice-trajectory-explorer).

## Notes

- HTML outputs work best in modern browsers (Chrome, Firefox, Edge)
- SPICE kernels required: `naif0012.tls`, `pck00010.tpc`, `de430.bsp`
- For Solar Orbiter, magnetic field data should be in CDF format following standard naming conventions
