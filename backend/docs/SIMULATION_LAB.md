# AgriVyaan Simulation & Evaluation Lab

## 1. Architecture
The Simulation & Evaluation Lab evaluates whether AgriVyaan's **Detect → Verify → Act** targeted inspection strategy can reduce drone energy and hypothetical spray mixture usage compared with uniform full-field baselines, and at what cost in missed affected area.

- **Generator** (`backend/app/services/simulation/generator.py`): Seeded (`seed=42` default) synthetic potato fields (`0.25–2.50 ha`), spatial patterns (`compact`, `scattered`, `field_edge`, `small_isolated`, `widespread`, `healthy_only`), environmental conditions (`normal_daylight`, `cool_humid`, `rainy_overcast`, `hot_dry`), and image quality conditions (`clear`, `shadowed`, `blurred`, `low_light`). Ground-truth masks are strictly isolated from the detector.
- **Detector** (`backend/app/services/simulation/detector.py`): Runs AgriVyaan's ExG, VARI, HSV, and z-score anomaly scoring (`app.services.vision`) on observed synthetic BGR images, clusters 8-connected AOIs, and ranks them.
- **Energy Model** (`backend/app/services/simulation/energy_spray.py`): Compares **Strategy A** (full-field close-range inspection) vs. **Strategy B** (initial high-altitude scan + ranked AOI visits + close-range dwell + RTH) using F450 3S 2200 mAh estimates (`Wh = V * mAh / 1000`, `Wh = W * s / 3600`).
- **Treatment Model** (`backend/app/services/simulation/energy_spray.py`): Compares uniform full-field spray (`area_ha * rate_L_per_ha`) vs. hypothetical targeted AOI treatment with buffers, overlap union, and simulated close-up verification error rates.

## 2. Reproducing the 1,000-Scenario Run
```powershell
cd backend
.\.venv\Scripts\python.exe -c "
import time
from app.services.simulation.models import SimulationConfig
from app.services.simulation.runner import get_simulation_manager
mgr = get_simulation_manager()
st = mgr.start_run(SimulationConfig(scenario_count=1000, seed=42))
while st.status in ('queued', 'running'):
    time.sleep(0.25)
print(st.run_id, st.completed, st.elapsed_s)
"
```

## 3. Actual Measured Results (Run `sim_20261226_083405_316584`, `seed=42`, `n=1000`)
- **Completed**: `1,000 / 1,000` (`0` failed, `43.25 s`)
- **Median estimated spray mixture savings**: `100.0%` (mean `93.83%`, p10 `81.08%`, p90 `100.0%`)
- **Median estimated inspection energy savings**: `93.24%` (mean `92.18%`, p10 `88.88%`, p90 `93.94%`)
- **Affected-area recall**: `94.68%` mean / `100.0%` median across `894` affected scenarios (`106` healthy-only scenarios excluded as `N/A`)
- **Mean missed affected area**: `520.25 m²` (`5,308.67 m²` on `widespread` fields)
- **Missions within single 3S 2200 mAh battery budget**: `38.6%` (`386 / 1,000`)

> "Across 1,000 synthetic field scenarios, AgriVyaan estimated 100.0% median (93.8% mean) spray mixture savings and 93.2% median inspection energy savings, while detecting 94.7% mean (100.0% median) of simulated affected area. These are simulation-based estimates, not field-trial results."

## 4. Limitations & What Requires Real Field Validation
- All drone power figures are uncalibrated estimates; real F450 flight logs are required to calibrate cruise/hover watts and wind penalties.
- Synthetic aerial RGB patches approximate vegetation/disease colour shifts; real field canopies exhibit occlusion, cultivar variation, and lighting extremes.
- Spray savings represent a hypothetical targeted-treatment scenario (the prototype has no spraying hardware).
