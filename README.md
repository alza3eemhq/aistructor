# AIstructor

An AI street-driving instructor for the Abu Dhabi road test. It runs as a kit in the training car, built first for the current test car (Toyota Corolla 2026) and made to fit others. It watches the lesson, speaks up when something goes wrong, in Arabic or English, and at the end tells you what a real instructor would: **ready for the test, or not yet**, and what to fix.

The rules come from a street-driving instructor in Al Ain with more than 25 years of training learners for the Abu Dhabi test, so it checks what the examiner checks, the way an instructor would.

> Status: early. The software runs on recorded video; the in-car kit is designed, not built yet.

## What it sees

| Situation | How it knows |
| --- | --- |
| Closing in on the car ahead | Time to collision from how fast the car ahead grows in the image |
| Following too close | Distance from a pinhole camera model, or time gap when your speed is known |
| Stopped too close | The instructor's rule: stopped behind a car, you must still see its tyres and a bit of the road |
| Drifting out of the lane | Lane lines from colour, edges and Hough lines, and where the camera sits between them. On the line counts as losing lane control |
| Pedestrian in your path | Person detected in front of the car |

Detection and tracking use [YOLO](https://github.com/ultralytics/ultralytics) with ByteTrack. Each frame's findings go through a small event engine that waits until a situation lasts long enough, keeps it open through brief gaps, and stays quiet for a few seconds after speaking, so the coach does not nag.

## Pass or fail, like the real test

The Abu Dhabi road test has no points: you pass or you fail. So does the report.

- **Fail**: a mistake that fails the test, such as losing lane control or closing in on the car ahead
- **Practice**: something to work on before the test
- **Not checked**: mirror checks, the shoulder check for the blind spot and indicators. Most instant fails are about where you look, and a road camera cannot see that, so the report says so instead of passing them. A second camera on the driver comes next.

Yard skills (reversing and parking) are taught inside the driving school, so AIstructor covers the street.

## The kit

Road camera, driver camera, the car's own speed from OBD-II, an on-board computer and a screen. Each car has a vehicle profile, so the same software fits a new car without new code. See [docs/kit.md](docs/kit.md).

Today the software runs on recorded video from a road camera; the hardware is designed, not built yet.

## Install

```bash
pip install -e .
```

## Use it

Command line:

```bash
aistructor analyze drive.mp4 --vehicle corolla_2026 --out drive_annotated.mp4 --report trip.json --lang ar
```

From Python:

```python
from aistructor import Coach, CoachConfig, read_video

coach = Coach(CoachConfig(language="en"))
for frame, t in read_video("drive.mp4"):
    result = coach.process(frame, t)
    for event in result.started:
        print(f"{t:.1f}s  {event.message}")

report = coach.report()
print(report.verdict, len(report.fails), "fail", len(report.practice), "practice")
```

Every threshold lives in `CoachConfig`, and every rule is a plain function, so you can tune or add rules without touching the rest.

## Layout

```
aistructor/
  perception/   detector (YOLO + tracking), lanes, lead vehicle
  risk/         rules and the event engine
  messages.py   what the coach says, Arabic and English
  render.py     overlay drawing
  report.py     ready or not, fails, practice, JSON report
  vehicle.py    vehicle profiles: where the kit's cameras sit on each car
  coach.py      the pipeline
```

## Limits

Distance and time to collision come from one camera and are approximate. This is a training aid, not a safety system, and it does not replace an instructor or the official driving test.

## License

AIstructor is source-available, not open source. It is free for personal, educational and non-commercial research use. Any commercial use, including by companies and government entities, needs a written licence: contact [@alza3eemhq](https://github.com/alza3eemhq). See [LICENSE](LICENSE).

AIstructor uses [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), which is licensed under AGPL-3.0 and keeps its own terms.
