# AIstructor

An AI street-driving instructor for the Abu Dhabi road test. It runs as a kit in the training car, built first for the current test car (Toyota Corolla 2026) and made to fit others. It watches the lesson, speaks up when something goes wrong, in Arabic or English, and at the end tells you what a real instructor would: **ready for the test, or not yet**, and what to fix.

The rules come from a street-driving instructor in Al Ain with more than 25 years of training learners for the Abu Dhabi test and on the UAE road rules, so it checks what the examiner checks, the way an instructor would.

![A 60-minute lesson planned by AIstructor on real Al Ain roads](docs/img/lesson-route.png)

> Status: early. Simulation and live modes run today, with road, cabin and blind-spot analysis; the in-car kit is designed, not built yet. OBD-II comes next.

## What it sees

| Situation | How it knows |
| --- | --- |
| Closing in on the car ahead | Time to collision from how fast the car ahead grows in the image |
| Following too close | Distance from a pinhole camera model, or time gap when your speed is known |
| Stopped too close | The instructor's rule: stopped behind a car, you must still see its tyres and a bit of the road |
| Drifting out of the lane | Lane lines from colour, edges and Hough lines, and where the camera sits between them. On the line counts as losing lane control |
| Pedestrian in your path | Person detected in front of the car |
| Unsafe lane change | Drifting toward a side while the rear-facing side camera sees a car in that blind spot |
| Crossing a solid line | Each lane line is read as solid or dashed; changing lane over a solid line fails |
| Road signs ahead | Sign group from shape and colour (warning, give way, prohibition, mandatory, stop), then the exact sign from reference pictures; the instructor names it and says what to do. See [docs/signs.md](docs/signs.md) |
| Red light, amber, stop sign | Lights and stop signs found by YOLO, the light's colour read from the lit lamp, and whether we are moving from the road's optical flow. Going on at red or rolling a stop sign fails; on amber, better to stop |
| No mirror and shoulder check | The cabin camera tracks the driver's head with a pose model; moving toward a side without a glance to that side in the 3 seconds before fails |

Detection and tracking use [YOLO](https://github.com/ultralytics/ultralytics) with ByteTrack. Each frame's findings go through a small event engine that waits until a situation lasts long enough, keeps it open through brief gaps, and stays quiet for a few seconds after speaking, so the coach does not nag.

## The instructor is in charge

Like a real instructor or examiner, AIstructor makes every decision and the learner carries it out:

- **It plans the lesson**: the instructor sets the meeting point, the lesson length and where the learner gets out (the same place or another one). The route fits that time at a learner's pace, counting the wait at lights and roundabouts, and on the way collects what the stage needs (roundabouts for the roundabout stage, traffic lights for junctions, multi-lane roads for lane changes, quiet streets for the basics), from OpenStreetMap. No U-turns at junctions; a full lap of a roundabout is allowed.
- **It gives directions**: "In 300 metres, at the roundabout take the second exit", then again at the spot, with the lane to take.
- **It gives tasks**: move into the left lane, pull over on the right, move off.
- **It checks every instruction**: carried out or not, and carried out safely (mirror and shoulder check, no solid line). Leaving the route is noticed and the learner is guided back.

```bash
aistructor route --start 24.2075,55.7447 --stage 5 --minutes 60     # meet and finish at the same place
aistructor route --start 24.2075,55.7447 --end 24.2210,55.7620 --minutes 60   # drop the learner somewhere else
aistructor live --cam road=0 --cam cabin=1 --gps COM3 --route route.json
aistructor analyze front.mp4 --route route.json --gpx track.gpx    # simulation with a recorded GPS track
```

## An instructor, not just a camera

AIstructor teaches. It follows a curriculum built from an Al Ain street instructor's way of teaching, keeps a record for every learner, and talks during the lesson like an instructor would:

- **Before the lesson**: a briefing for the stage, e.g. *"Today we practise lane changes: signal, mirror, shoulder check, then move."*
- **During the lesson**: prompts before the hard moments (*"Traffic light ahead: ease off and be ready to stop"*), corrections when something goes wrong, and praise when it is done right (*"Well done: mirror and shoulder check before moving"*). In the mock test it stays quiet, like the examiner.
- **After the lesson**: every mistake with why it matters and how to fix it, what went well, the skills, and the plan for the next lesson.
- **Across lessons**: hours, skills and stages per learner, and whether they are ready for the real test (at least 6 street hours, mock test passed, every skill mastered).

| Stage | Lesson |
| --- | --- |
| 1 | Assessment lesson |
| 2 | Control and speed on quiet streets |
| 3 | Mirrors and lane changes |
| 4 | Traffic lights and junctions |
| 5 | Roundabouts |
| 6 | Full drive |
| 7 | Mock test |

New learners start at stage 2 after the assessment; learners who hold a licence from another country can start at stage 3.

In the car the instructor speaks the Emirati dialect, and the written report stays in Fusha. A male learner gets a male instructor and a female learner a female instructor, each spoken to the way Emiratis speak (إنت / إنتي).

The voice is made on the kit itself, with no internet: [Habibi-TTS](https://github.com/SWivid/Habibi-TTS) has a model trained for the Emirati dialect, so names, distances and any new sentence come out in the same voice. Without it, Microsoft's online UAE voices are used. `aistructor voice-prepare` makes every fixed sentence ahead of time.

```bash
pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128   # NVIDIA GPU
pip install -e ".[voice]"
aistructor voice-test --gender female --name مريم
```

### Talking with the instructor

The learner can talk to the instructor, hands on the wheel: it listens all the time and answers in a sentence or two, in the Emirati dialect. "Why was that a mistake?", "who goes first here?". Everything runs on the kit with no internet: the microphone and [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for listening, a small language model in [Ollama](https://ollama.com) that is told what is happening in the lesson, and the instructor's voice.

The language model only talks; it never decides anything about the driving. A correction always cuts the conversation off, and a question asked in a roundabout, at a junction or in the middle of a task waits until it is over ("one moment, let's finish here first").

```bash
ollama pull qwen3:4b                     # or any model: AISTRUCTOR_LLM=...
pip install -e ".[voice,talk]"
aistructor talk-test --name سالم          # at the desk: talk, and it answers
aistructor live --cam road=0 --cam cabin=1 --gps COM3 --route route.json --talk
```

## Pass or fail, like the real test

The Abu Dhabi road test has no points: you pass or you fail. So does the report.

- **Fail**: a mistake that fails the test, such as losing lane control or closing in on the car ahead
- **Practice**: something to work on before the test
- **Not checked**: what the cameras in use cannot see, listed instead of passed. With the cabin camera, mirror and shoulder checks are checked; indicators need the car's own signals (OBD-II, next).

Yard skills (reversing and parking) are taught inside the driving school, so AIstructor covers the street.

## The kit: 7 cameras

| Camera | Where | Role name |
| --- | --- | --- |
| Road | Rear-view mirror, facing forward | `road` (required) |
| Cabin | Rear-view mirror, facing the driver | `cabin` |
| Rear | Back of the car | `rear` |
| Left front / left rear | Under the left mirror, facing forward and back | `left_front`, `left_rear` |
| Right front / right rear | Under the right mirror, facing forward and back | `right_front`, `right_rear` |

Plus the car's speed from OBD-II, an on-board computer and a screen. Each car has a vehicle profile, so the same software fits a new car without new code. See [docs/kit.md](docs/kit.md).

## Two modes

**Simulation**: a recorded video from the front camera, uploaded from the computer. For testing, tuning and demos.

**Official**: live cameras in the car. The coach watches and speaks during the lesson, and gives the report when it ends.

Both write the same lesson folder: `lesson.mp4` (road view with what the coach sees and the other cameras as tiles), `clips/` (a short clip around every mistake) and `report.json`.

## Install

```bash
pip install -e .
```

## Use it

Simulation in the browser: pick the learner, upload the front camera video, and get the lesson feedback, the next lesson, the annotated lesson with the instructor's voice, and a clip per mistake.

```bash
aistructor sim
```

A lesson for a learner from the command line, and the learners' progress:

```bash
aistructor analyze front.mp4 --student "Ahmed Saeed" --type licensed --voice
aistructor students
```

Simulation from the command line:

```bash
aistructor analyze front.mp4 --out-dir lesson1
```

Official mode, live cameras (USB index or stream URL). Press q to finish the lesson:

```bash
aistructor live --cam road=0 --cam cabin=1 --cam right_rear=rtsp://192.168.1.20/stream
```

Try the cabin camera on a laptop webcam: turn your head and watch it count the glances.

```bash
aistructor cabin-test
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
  perception/   detector (YOLO + tracking), lanes and line type, lead vehicle, blind spots, driver's head, lights, signs, motion
  risk/         rules and the event engine
  messages.py   what the coach says, Arabic and English
  render.py     overlay drawing
  report.py     ready or not, fails, practice, JSON report
  vehicle.py    vehicle profiles: where the kit's cameras sit on each car
  rig.py        reads all cameras together, from files or live
  session.py    one lesson end to end: video, clips, report
  sim.py        simulation page in the browser
  training/     curriculum, learner records, the instructor's cues, lesson feedback
  speech.py     what the instructor says in the car, in the Emirati dialect
  voice.py      the instructor's voice
  tts_local.py  the Emirati voice made on the kit (Habibi-TTS)
  talk.py       talking with the instructor: listening, a local language model, waiting for a calm road
  navigation/   maps, route planning, directions and tasks, GPS
  coach.py      the pipeline
```

## Limits

Distance and time to collision come from one camera and are approximate. This is a training aid, not a safety system, and it does not replace an instructor or the official driving test.

## License

AIstructor is source-available, not open source. It is free for personal, educational and non-commercial research use. Any commercial use, including by companies and government entities, needs a written licence: contact [@alza3eemhq](https://github.com/alza3eemhq). See [LICENSE](LICENSE).

AIstructor uses [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), which is licensed under AGPL-3.0 and keeps its own terms.
