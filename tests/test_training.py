from aistructor.report import TripReport
from aistructor.training import STAGES, StudentStore, Trainer, apply_to_student, lesson_feedback, stage
from aistructor.types import Event, EventType, FrameResult, Perception, LaneEstimate, Severity, SignalState


def _report(*events):
    return TripReport(600, list(events), language="ar")


def test_curriculum_order_starts_with_assessment_and_ends_with_mock_test():
    assert STAGES[0].key == "assessment" and STAGES[-1].key == "mock_test"
    assert "إشارة، ثم مرآة، ثم التفات" in stage("observation").briefing_ar  # the instructor's order


def test_feedback_explains_mistakes_and_plans_next_lesson():
    r = _report(Event(EventType.NO_MIRROR_CHECK, Severity.DANGER, 10, 11),
                Event(EventType.NO_MIRROR_CHECK, Severity.DANGER, 50, 51),
                Event(EventType.STOPPED_TOO_CLOSE, Severity.WARN, 80, 82))
    fb = lesson_feedback(r, stage("observation"), [], ["road", "cabin"], "ar")
    assert not fb["stage"]["passed"] and fb["next_lesson"]["stage"] == 3     # repeat the stage
    first = fb["corrections"][0]
    assert first["type"] == "no_mirror_check" and first["times"] == 2 and first["fails_test"]
    assert "إشارة، ثم مرآة" in first["fix"]
    assert any("عجلات" in c["fix"] for c in fb["corrections"])                # the instructor's stopping rule


def test_clean_lesson_moves_to_next_stage_and_updates_student(tmp_path):
    store = StudentStore(str(tmp_path))
    s = store.create("Ahmed Saeed", "licensed")
    fb = lesson_feedback(_report(), stage("assessment"), [], ["road", "cabin"], "ar", s)
    assert fb["next_lesson"]["stage"] == 3                    # licensed abroad: straight to lane changes
    apply_to_student(s, _report(), fb, ["road", "cabin"])
    store.save(s)
    s2 = store.get(s.id)
    assert s2.stage == 3 and s2.hours == round(600 / 3600, 2) and s2.mastery["mirrors"] > 0
    assert not s2.readiness("ar")["ready"]                    # far from 6 hours and no mock test


def test_mirrors_not_judged_without_cabin_camera():
    fb = lesson_feedback(_report(), stage("observation"), [], ["road"], "en")
    assert "mirrors" not in fb["skills"]


def _frame(t, **kw):
    p = Perception(t=t, frame_size=(1280, 720), detections=[], lanes=LaneEstimate(), **kw)
    return FrameResult(p, [], [])


def test_trainer_briefs_prompts_and_praises():
    tr = Trainer(stage("junctions"), "ar")
    assert tr.start().kind == "brief"
    cues = tr.update(_frame(5, signals=SignalState("red", 0.04), moving=True))
    assert cues and cues[0].key == "light_ahead"
    tr.update(_frame(8, signals=SignalState("red", 0.08), moving=False))
    cues = tr.update(_frame(20, signals=SignalState("green", 0.08), moving=True))
    assert cues and cues[0].kind == "praise"
    cues = tr.update(_frame(30, checked_move="right"))
    assert cues and cues[0].key == "praise_check"


def test_mock_test_is_quiet():
    tr = Trainer(stage("mock_test"), "ar")
    assert tr.start() is not None
    assert tr.update(_frame(5, signals=SignalState("red", 0.04), moving=True)) == []


def test_trainer_prompts_before_a_sign():
    from aistructor.perception.signspot import SignSighting
    tr = Trainer(stage("junctions"), "ar")
    cues = tr.update(_frame(3, signs=[SignSighting("warning", (0, 0, 10, 10), 0.05)]))
    assert cues and cues[0].key == "sign_warning" and "تحذيرية" in cues[0].text
    assert tr.update(_frame(5, signs=[SignSighting("warning", (0, 0, 10, 10), 0.05)])) == []  # not again so soon


def test_stage_needs_every_skill_checked():
    fb = lesson_feedback(_report(), stage("observation"), [], ["road"], "ar")      # no cabin camera
    assert not fb["stage"]["passed"] and fb["next_lesson"]["stage"] == 3
    fb = lesson_feedback(_report(), stage("observation"), [], ["road", "cabin"], "ar")
    assert fb["stage"]["passed"] and fb["next_lesson"]["stage"] == 4


def test_trainer_names_the_exact_sign():
    from aistructor.perception.signspot import SignSighting
    tr = Trainer(stage("roundabouts"), "ar")
    cues = tr.update(_frame(3, signs=[SignSighting("warning", (0, 0, 10, 10), 0.05, code=37)]))
    assert cues and cues[0].key == "sign_37" and "دوّار" in cues[0].text and "أفسح" in cues[0].text


def test_first_lesson_sets_the_level_and_speech_is_emirati():
    from aistructor import speech
    from aistructor.navigation.planner import Maneuver
    from aistructor.training.feedback import apply_to_student
    from aistructor.training.student import Student

    class R:
        duration_s, ready, fails, practice = 600, True, [], []
    st = Student("x", "x")
    fb = {"skills": {"lane": {"lesson_score": 1.0}}, "stage": {"number": 1, "passed": True},
          "next_lesson": {"stage": 2}}
    apply_to_student(st, R(), fb, ["road"])
    assert st.mastery["lane"] == 1.0  # a clean first lesson is not shown as 40%
    assert speech.greeting("basics", "سالم").startswith("هلا والله يا سالم")
    assert "المخرج الثاني" in speech.maneuver(Maneuver(0, 0, 0, "roundabout", exit_no=2, lane="right"), 300)
    assert speech.maneuver(Maneuver(0, 0, 0, "lane_change", "left")) == "حوّل على الحارة اليسار."


def test_a_female_learner_is_spoken_to_as_one():
    from aistructor import speech
    from aistructor.navigation.planner import Maneuver
    from aistructor.types import Event, EventType, Severity

    assert "حيّاج" in speech.greeting("basics", "مريم", female=True)
    assert "حيّاك" in speech.greeting("basics", "سالم")
    e = Event(EventType.LANE_DEPARTURE, Severity.DANGER, 1.0, 1.5, {})
    assert speech.event_line(e, True) == "رجّعي حارتج! إنتي على الخط"
    assert speech.maneuver(Maneuver(0, 0, 0, "turn", "right"), 300, female=True) == "بعد 300 متر، لفّي اليمين."
    assert len(speech.all_sentences(True)) == len(speech.all_sentences(False))
