import json
import sys

import numpy as np
import pandas as pd

import swing

labels = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "labels.csv")
raw = []
for video in labels["video"]:
    pts, fps = swing.track(video)
    raw.append(swing.raw_angle(pts, fps, swing.contact_frame(pts)))
raw = np.array(raw)
true = labels["attack_angle"].to_numpy()
ok = ~np.isnan(raw)
slope, intercept = np.polyfit(raw[ok], true[ok], 1)
json.dump({"slope": slope, "intercept": intercept}, open(swing.CALIBRATION, "w"))
print(f"swings used: {ok.sum()}/{len(raw)}")
print(f"error before: {np.abs(raw[ok] - true[ok]).mean():.1f}°")
print(f"error after: {np.abs(slope * raw[ok] + intercept - true[ok]).mean():.1f}°")
