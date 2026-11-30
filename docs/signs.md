# Signs and road markings

The sign list and the driving rules follow the UAE road rules. Signs are numbered by group: warning signs 1-54, prohibition 100-140, mandatory 200-222, information 300-342, supplementary 400-410, roadworks 500-517 and road markings 600-634.

## What the kit reads today

| What | How | What the instructor does |
| --- | --- | --- |
| Traffic lights and their colour | YOLO + the lit lamp's colour | prompts before, fails a red light, coaches on amber |
| Stop sign | YOLO | prompts before, fails a rolling stop, praises a full stop |
| Sign group: warning, give way, prohibition, mandatory, stop | shape and colour (red triangle, inverted triangle, red ring, blue disc, red octagon) | prompts the learner to read the sign and act on it |
| The exact sign | the sign's symbol compared with reference pictures of every UAE sign, learned from many tilted, small, blurred and dim copies of each | names the sign and says what to do, e.g. "Roundabout ahead: give way to vehicles already in it" |
| Solid or dashed lane line | how much of the line is painted | fails a lane change over a solid line |

## Reference pictures

The exact-sign step needs a local folder `data/signs/<group>/<number>.png` with `index.json` (number, group, Arabic name). It is not part of the repository; without it the kit reports sign groups only.

On simulated road frames (reference signs placed in real road footage at 36-70 px) it spots and names 91% of the lesson signs correctly, with no wrong names and no false alarms on real road footage. Real UAE road photos are the next test.

## Next: a trained sign detector

Real roads add glare, dirt and odd angles. The plan:

1. Collect frames from real lessons in Al Ain and Abu Dhabi with the road camera.
2. Label each sign with its number (e.g. 135 speed limit, 131 no overtaking, 37 roundabout ahead).
3. Train a YOLO model on those labels, starting with the signs that change what the learner must do (`aistructor/training/signs.py`).
4. Replace the shape-and-colour spotter with the trained model behind the same interface.
