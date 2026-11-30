"""Try the cabin camera on any webcam: sit in front of it and turn your head.

    aistructor cabin-test            (laptop camera)
    aistructor cabin-test --cam 1    (another camera)

Shows where the head points and counts glances to each side. q to quit.
"""
from __future__ import annotations

import time

GREEN = (94, 211, 63)
AMBER = (0, 176, 255)
WHITE = (245, 245, 245)


def run(source=0, threshold: float = 0.25, mirror: bool = True) -> None:
    import cv2

    from .perception import HeadTracker

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise SystemExit(f"cannot open camera {source}")
    head = HeadTracker(glance_threshold=threshold)
    counts = {"left": 0, "right": 0}
    prev = None
    t0 = time.monotonic()
    print("look ahead for 3 seconds so it learns your normal pose, then turn your head. q to quit.")
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = time.monotonic() - t0
        gaze = head.update(frame, t)
        if gaze in counts and gaze != prev:
            counts[gaze] += 1
            print(f"[{t:5.1f}s] glance {gaze}")
        prev = gaze
        view = frame.copy()
        kp = head.keypoints
        if kp is not None:
            for x, y, c in kp[:5]:
                if c > 0.4:
                    cv2.circle(view, (int(x), int(y)), 4, GREEN, -1)
        if mirror:  # show it like a mirror; the camera faces the driver
            view = cv2.flip(view, 1)
        label = {"left": "LOOKING LEFT", "right": "LOOKING RIGHT", "forward": "LOOKING AHEAD",
                 None: "NO FACE"}[gaze]
        color = AMBER if gaze in counts else (GREEN if gaze else WHITE)
        cv2.putText(view, label, (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2, cv2.LINE_AA)
        yaw = "--" if head.yaw is None else f"{head.yaw:+.2f}"
        cv2.putText(view, f"yaw {yaw}   left {counts['left']}   right {counts['right']}   (q to quit)",
                    (16, view.shape[0] - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 1, cv2.LINE_AA)
        if t < 3:
            cv2.putText(view, "look ahead...", (16, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, WHITE, 2, cv2.LINE_AA)
        cv2.imshow("AIstructor cabin test", view)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
    cap.release()
    cv2.destroyAllWindows()
    print(f"glances: left {counts['left']}, right {counts['right']}")
