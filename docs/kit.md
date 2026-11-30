# The AIstructor kit

AIstructor runs as a kit installed in a driving-school car. It is built first for the car used in the Abu Dhabi road test, currently the **Toyota Corolla 2026**, so learners practise in the same car they are tested in. The kit is designed to fit other cars too: each car gets a vehicle profile (`aistructor/vehicle.py`), not new code.

## What goes in the car

| Part | Where | What it gives the coach |
| --- | --- | --- |
| Road camera (`road`) | Rear-view mirror, facing forward | Lanes, roundabouts, the car ahead, following and stopping distance, pedestrians |
| Cabin camera (`cabin`) | Rear-view mirror, facing the driver | Mirror checks and the shoulder check for the blind spot, most of the instant-fail mistakes |
| Rear camera (`rear`) | Back of the car | The car behind |
| Left front / right front (`left_front`, `right_front`) | Under each side mirror, facing forward | Traffic from the sides at roundabouts and slip roads |
| Left rear / right rear (`left_rear`, `right_rear`) | Under each side mirror, facing back | Cars in the blind spot; drifting into an occupied side is a fail |
| GPS receiver (USB) | Dashboard | Where the car is on the planned route, and its speed |
| OBD-II / CAN reader | Diagnostic port | Real speed; brake and indicators where the car exposes them |
| Microphone | Headliner, above the driver | The learner talking to the instructor, hands on the wheel |
| On-board computer with an NVIDIA GPU | Under a seat or in the glovebox | Runs the models live in the car: vision, the Emirati voice, listening and the language model, all offline |
| Screen and speaker | Dashboard | Live Arabic or English feedback, and the end-of-lesson report |

## How it fits together

```
road + cabin ─────┐
4 side cameras ───┼─► on-board computer ─► AIstructor ─► screen + voice
rear camera ──────┤                              └──► lesson folder: report, video, clip per mistake
OBD / CAN ────────┤
microphone ───────┘
```

## Status

- Simulation mode: works today, upload the front camera video (`aistructor sim`)
- Official mode: works today with live cameras (`aistructor live`)
- Analysed today: road, cabin (head turns: mirror and shoulder checks), left and right rear (blind spots). Recorded and shown: rear, left and right front
- Vehicle profiles: `generic` and `corolla_2026` (7 cameras); the Corolla numbers still have to be measured on the car
- Hardware: designed, not built yet

## Before trusting results on a car

Measure and record in its profile: the road camera's field of view, its mounting height, and where the hood starts in the frame. Then confirm which signals (speed, brake, indicators) the car's OBD-II / CAN actually reports.
