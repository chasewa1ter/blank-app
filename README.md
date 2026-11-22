# Attack Angle from Side-View Video

Estimates a hitter's attack angle from an open-side video of one swing and suggests a swing-path change.

## Run

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## How it works

1. `swing.py` finds the bat in every frame and tracks the sweet spot.
2. Contact defaults to the frame where the barrel moves fastest; adjust it with the slider.
3. Attack angle is the up/down angle of the barrel path over the last ~12 ms before contact.
4. The angle is compared to the 5–20° ideal window.

## Calibrate with labeled swings

Create `labels.csv` with columns `video,attack_angle` (side-view clip path, measured attack angle), then:

```
python calibrate.py labels.csv
```

This writes `calibration.json`, which the app applies automatically, and prints the average error before and after.

## Filming

- Open side of the hitter, camera level and square to the plate line.
- 120 fps or higher. At 30 fps the result is rough.
