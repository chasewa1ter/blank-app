import json
import os

import cv2
import numpy as np
from ultralytics import YOLO

PERSON, BAT = 0, 34
CALIBRATION = "calibration.json"
IDEAL = (5, 20)
model = YOLO("yolo11s-seg.pt")


def sweet_spot(frame):
    r = model(frame, classes=[PERSON, BAT], conf=0.15, verbose=False)[0]
    if r.masks is None:
        return np.nan, np.nan
    cls = r.boxes.cls.cpu().numpy()
    conf = r.boxes.conf.cpu().numpy()
    centers = r.boxes.xywh.cpu().numpy()[:, :2]
    bats = np.where(cls == BAT)[0]
    people = np.where(cls == PERSON)[0]
    if not len(bats) or not len(people):
        return np.nan, np.nan
    bat = bats[conf[bats].argmax()]
    poly = r.masks.xy[bat]
    if len(poly) < 2:
        return np.nan, np.nan
    body = centers[people[np.linalg.norm(centers[people] - centers[bat], axis=1).argmin()]]
    tip = poly[np.linalg.norm(poly - body, axis=1).argmax()]
    knob = poly[np.linalg.norm(poly - tip, axis=1).argmax()]
    return tuple(tip + 0.2 * (knob - tip))


def track(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    pts = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        pts.append(sweet_spot(frame))
    return np.array(pts, float), fps


def contact_frame(pts):
    speed = np.linalg.norm(pts[1:] - pts[:-1], axis=1)
    return int(np.nanargmax(speed)) + 1


def raw_angle(pts, fps, contact):
    n = max(1, round(fps * 0.0125))
    dx, dy = pts[contact] - pts[contact - n]
    return float(np.degrees(np.arctan2(-dy, abs(dx))))


def calibrate(raw):
    if not os.path.exists(CALIBRATION):
        return raw
    c = json.load(open(CALIBRATION))
    return c["slope"] * raw + c["intercept"]


def advice(angle):
    lo, hi = IDEAL
    if np.isnan(angle):
        return "Bat not tracked at contact. Pick another contact frame or use higher frame-rate video."
    if angle < lo:
        return f"{lo - angle:.0f}° too flat/downward. Work the barrel up through contact to match the pitch plane."
    if angle > hi:
        return f"{angle - hi:.0f}° too steep. Flatten the barrel path through contact."
    return "Inside the ideal 5–20° window."
