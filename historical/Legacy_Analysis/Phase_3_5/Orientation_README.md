# VisionX Phase 3 — offline orientation prototype
Add-on for Checkpoint 02 Final; does not overwrite or replace the existing checkpoint. No Pi changes.

## Run on Windows
Extract ZIP. Open PowerShell in this folder.
```
python -m pip install -r requirements.txt
python test_orientation.py
python -m notebook
```
Open `VisionX_Orientation_Analysis.ipynb` and run all cells. Alternatively:
```
python orientation_analysis.py example_journey/imu.csv --output analysis_output --window 9 16 --window 9 18 --window 9 15
```
Example CSV, calibration and recording summary are copied unchanged from the Checkpoint 02 dynamic journey. Original calibrated data are not modified; calibration is not applied twice. Example results are generated separately.

## Fixed prototype assumptions
Known initial 3 s rest, 0.5 s centered RMS window, gyro RMS <0.015 rad/s, acceleration variation RMS <0.04 m/s², acceleration mean norm within 0.1 m/s² of initial gravity reference, quiet intervals >=1 s. Thresholds are engineering defaults, not validated on held-out data. Gyro bias from initial rest; world +Z up, arbitrary heading. Offline interpolation of minimum tilt corrections at quiet block centers. Measured initial gravity magnitude used as reference. No guaranteed zero velocity from quiet detection, no heading reference, no hardware timestamp correction. Distance windows use assumed zero endpoint velocities and linearly remove final velocity drift. Never choose a window based on closeness to ground truth.

## Results and limitations
104/104 original checkpoint hashes matched. Real recording: 3000 measurements; quiet candidates 0–9.60 and 17.49–29.29 s. RMS gravity-compensated acceleration in quiet candidate periods: 0.09290 before and 0.04899 m/s² after offline tilt correction (in-sample residual, not independent validation). Maximum relative rotation 21.96 degrees. Exploratory distances: 9–16 s 81.99 cm, 9–18 s 121.28 cm, 9–15 s 54.87 cm. Approximate user measurement 51 cm, earlier unsaved 48.2 cm estimate and checkpoint's saved 81.48 cm result remain historical. Do not claim navigation accuracy. Synthetic tests cover static tilt, known rotation, ideal translation, missing IDs and antiparallel gravity alignment. No physical tests run here.

Next: record a known tilt/rotation test (e.g., 90-degree turn around a marked axis with rigid mount and rest periods), then multiple short measured translations with actual start/end annotations. A single recorded trial is insufficient for validation. Keep original Checkpoint 02 untouched. 
