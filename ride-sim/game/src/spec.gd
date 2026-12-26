class_name Spec
## What each machine can do. Masses in kg, forces in N, power in W at the wheel, lengths in m.
const LIST := ["surron", "g2m", "g4"]
const D := {
	"surron": {"title": "Sur-Ron Light Bee X", "sub": "72 V 35 Ah  ·  10 kW peak  ·  59 kg", "mass": 59.0, "rider": 76.0, "force": 960.0, "power": 8600.0, "vmax": 22.4, "drive_f": 0.0, "regen": 55.0, "wh": 2520.0,
		"base": 1.254, "rf": 0.311, "rr": 0.311, "mu_f": 9.0, "mu_r": 11.0, "h": 0.84, "cg": -0.055, "inertia": 13.5, "trav_f": 0.200, "trav_r": 0.200, "sag_f": 0.058, "sag_r": 0.056, "zc": 0.32, "zr": 0.62, "kt": 95000.0, "rider_hz": 2.6, "rider_z": 0.35, "hr": 0.30,
		"brake_f": 1250.0, "brake_r": 760.0, "road": 0.90, "off": 1.26, "lock": 0.78, "lean": 0.86, "roll": 5.2, "a_hi": 7.6, "a_lo": 5.6, "cda": 0.62, "crr": 1.25, "shift": 0.15, "poles": 4, "gear": 7.6, "wheel_i": 5.2, "modes": [["ECO", 0.46, 0.60], ["SPORT", 1.0, 1.0]], "radius": 0.40},
	"g2m": {"title": "KuKirin G2 Master", "sub": "52 V 20.8 Ah  ·  2 × 1000 W  ·  33 kg", "mass": 33.0, "rider": 76.0, "force": 500.0, "power": 2950.0, "vmax": 16.9, "drive_f": 0.5, "regen": 62.0, "wh": 1082.0,
		"base": 1.022, "rf": 0.1275, "rr": 0.1275, "mu_f": 5.6, "mu_r": 5.6, "h": 0.93, "cg": 0.03, "inertia": 8.8, "trav_f": 0.055, "trav_r": 0.050, "sag_f": 0.016, "sag_r": 0.017, "zc": 0.42, "zr": 0.85, "kt": 105000.0, "rider_hz": 2.1, "rider_z": 0.10, "hr": 0.42,
		"brake_f": 520.0, "brake_r": 420.0, "road": 0.88, "off": 1.06, "lock": 0.72, "lean": 0.62, "roll": 6.2, "a_hi": 5.0, "a_lo": 3.7, "cda": 0.74, "crr": 1.15, "shift": 0.15, "poles": 15, "gear": 1.0, "wheel_i": 3.4, "modes": [["1", 0.40, 0.42], ["2", 0.70, 0.72], ["3", 1.0, 1.0]], "radius": 0.36},
	"g4": {"title": "KuKirin G4", "sub": "60 V 20 Ah  ·  2000 W  ·  37 kg", "mass": 37.0, "rider": 76.0, "force": 400.0, "power": 3900.0, "vmax": 19.6, "drive_f": 0.0, "regen": 48.0, "wh": 1200.0,
		"base": 1.050, "rf": 0.140, "rr": 0.140, "mu_f": 4.6, "mu_r": 7.4, "h": 0.94, "cg": 0.03, "inertia": 9.4, "trav_f": 0.060, "trav_r": 0.055, "sag_f": 0.018, "sag_r": 0.019, "zc": 0.45, "zr": 0.85, "kt": 98000.0, "rider_hz": 2.1, "rider_z": 0.10, "hr": 0.42,
		"brake_f": 520.0, "brake_r": 440.0, "road": 0.95, "off": 0.88, "lock": 0.70, "lean": 0.64, "roll": 5.7, "a_hi": 5.2, "a_lo": 3.8, "cda": 0.74, "crr": 1.0, "shift": 0.15, "poles": 15, "gear": 1.0, "wheel_i": 4.0, "modes": [["1", 0.42, 0.38], ["2", 0.70, 0.68], ["3", 1.0, 1.0]], "radius": 0.36},
}
# per surface: grip dry, grip wet, rolling resistance, small roughness in metres and its length
#            asphalt        old asphalt    gravel         dirt           grass          forest         soil           paving
const MU := [0.98, 0.92, 0.60, 0.68, 0.56, 0.55, 0.52, 0.88]
const MUW := [0.68, 0.62, 0.52, 0.43, 0.36, 0.40, 0.34, 0.54]
const CRR := [0.014, 0.017, 0.030, 0.028, 0.050, 0.052, 0.070, 0.018]
const ROUGH := [0.0006, 0.0016, 0.0050, 0.0055, 0.0085, 0.0100, 0.0120, 0.0018]
const NAMES := ["asphalt", "worn asphalt", "gravel", "dirt track", "grass", "forest floor", "ploughed soil", "paving"]
