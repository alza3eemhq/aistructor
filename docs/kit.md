# The AIstructor kit

AIstructor runs as a kit installed in a driving-school car. It is built first for the car used in the Abu Dhabi road test, currently the **Toyota Corolla 2026**, so learners practise in the same car they are tested in. The kit is designed to fit other cars too: each car gets a vehicle profile (`aistructor/vehicle.py`), not new code.

## What goes in the car

| Part | Where | What it gives the coach |
| --- | --- | --- |
| Road camera | Behind the rear-view mirror, facing forward | Lanes, roundabouts, the car ahead, following and stopping distance, pedestrians |
| Driver camera | On the dashboard, facing the driver | Mirror checks and the shoulder check for the blind spot, most of the instant-fail mistakes |
| Side and rear cameras (later) | Mirrors and rear | Cars in the blind spot during lane changes |
| OBD-II / CAN reader | Diagnostic port | Real speed; brake and indicators where the car exposes them |
| On-board computer | Under a seat or in the glovebox | Runs the models live in the car |
| Screen and speaker | Dashboard | Live Arabic or English feedback, and the end-of-lesson report |

## How it fits together

```
road camera ─┐
driver camera ├─► on-board computer ─► AIstructor ─► screen + voice
OBD / CAN ────┘                              └──► lesson report: ready for the test or not
```

## Status

- Software: works on recorded road-camera video today
- Vehicle profiles: `generic` and `corolla_2026`; the Corolla numbers still have to be measured on the car
- Hardware: designed, not built yet

## Before trusting results on a car

Measure and record in its profile: the road camera's field of view, its mounting height, and where the hood starts in the frame. Then confirm which signals (speed, brake, indicators) the car's OBD-II / CAN actually reports.
