import tempfile

import cv2
import numpy as np
import streamlit as st

import swing

st.title("Attack Angle from Side-View Video")
st.write("Upload an open-side view of one swing, camera level and square to the hitter.")

video = st.file_uploader("Swing video", type=["mp4", "mov", "avi"])
if not video:
    st.stop()


@st.cache_data
def run(data):
    f = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    f.write(data)
    f.close()
    pts, fps = swing.track(f.name)
    return f.name, pts, fps


path, pts, fps = run(video.getvalue())
if np.isnan(pts).all() or len(pts) < 2:
    st.error("No bat found in this video.")
    st.stop()

true_fps = st.number_input("Capture frame rate (change for slow-motion clips)", value=float(fps))
contact = st.slider("Contact frame", 1, len(pts) - 1, swing.contact_frame(pts))
angle = swing.calibrate(swing.raw_angle(pts, true_fps, contact))

st.metric("Attack angle", "n/a" if np.isnan(angle) else f"{angle:.1f}°")
st.write(swing.advice(angle))

cap = cv2.VideoCapture(path)
cap.set(cv2.CAP_PROP_POS_FRAMES, contact)
frame = cap.read()[1]
for p in pts[: contact + 1]:
    if not np.isnan(p).any():
        cv2.circle(frame, (int(p[0]), int(p[1])), 4, (0, 255, 255), -1)
st.image(frame, channels="BGR", caption="Tracked barrel path up to contact")
