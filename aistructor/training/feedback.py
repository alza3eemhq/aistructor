"""After the lesson: what went well, every mistake with why it matters and how
to fix it, the skills, and the plan for the next lesson."""
from __future__ import annotations

from collections import Counter
from typing import Optional

from ..types import Severity
from .curriculum import SKILL_OF, SKILLS, STAGES, TIPS, Stage, stage as get_stage
from .student import Student

MASTERY_RATE = 0.4  # how much one lesson moves a skill's mastery


def observable_skills(cameras: list, instructor_marks: list) -> set:
    out = set()
    for k, s in SKILLS.items():
        if s.needs == "" or s.needs in cameras or (s.needs == "instructor" and k in instructor_marks):
            out.add(k)
    return out


def lesson_feedback(report, stage: Stage, cues: list, cameras: list, language: str = "ar",
                    student: Optional[Student] = None, instructor_marks: Optional[list] = None) -> dict:
    ar = language == "ar"
    marks = instructor_marks or []
    seen = observable_skills(cameras, marks)

    fails = Counter(SKILL_OF.get(e.type) for e in report.events if e.severity == Severity.DANGER)
    practice = Counter(SKILL_OF.get(e.type) for e in report.events if e.severity == Severity.WARN)

    # every mistake type once, with the instructor's explanation and fix
    corrections, done = [], set()
    for e in sorted(report.events, key=lambda e: -e.severity.rank):
        if e.type in done or e.type not in TIPS:
            continue
        done.add(e.type)
        why_ar, fix_ar, why_en, fix_en = TIPS[e.type]
        n = sum(1 for x in report.events if x.type == e.type)
        corrections.append({"type": e.type.value, "times": n, "fails_test": e.severity == Severity.DANGER,
                            "why": why_ar if ar else why_en, "fix": fix_ar if ar else fix_en})

    skills = {}
    for k in SKILLS:
        if k not in seen:
            continue
        f, pr = fails.get(k, 0), practice.get(k, 0)
        if k == "roundabouts":  # judged by the instructor until the kit can see roundabouts
            score = 1.0
        else:
            score = 0.0 if f else (0.6 if pr else 1.0)
        skills[k] = {"name": SKILLS[k].ar if ar else SKILLS[k].en, "fails": f, "practice": pr, "lesson_score": score}

    praise = [c.text for c in cues if c.kind == "praise"]

    # stage passed when its observable skills had no failing mistake and little to practise
    # a stage is passed only when every one of its skills was actually checked in this lesson
    unchecked = [k for k in stage.skills if k not in skills]
    stage_skills = [k for k in stage.skills if k in skills]
    stage_ok = not unchecked and all(skills[k]["fails"] == 0 and skills[k]["practice"] <= 2 for k in stage_skills)
    if stage.key == "mock_test":
        stage_ok = report.ready and not unchecked
    if stage.key == "assessment":
        stage_ok = True  # the assessment places the learner; there is nothing to fail

    if stage.key == "assessment":
        start = 3 if (student and student.kind == "licensed") else 2
        weak = [k for k in ("lane", "distance") if k in skills and skills[k]["lesson_score"] < 1]
        next_n = 2 if weak else start
    else:
        next_n = stage.number + 1 if stage_ok else stage.number
    next_stage = get_stage(min(next_n, len(STAGES)))

    focus = sorted((k for k in skills if skills[k]["lesson_score"] < 1),
                   key=lambda k: (-skills[k]["fails"], -skills[k]["practice"]))[:2]
    if not focus:
        focus = [k for k in next_stage.skills if k in SKILLS][:2]
    plan = {
        "stage": next_stage.number,
        "title": next_stage.ar if ar else next_stage.en,
        "focus": [SKILLS[k].ar if ar else SKILLS[k].en for k in focus],
        "briefing": next_stage.briefing_ar if ar else next_stage.briefing_en,
    }

    summary = _summary(ar, report.ready, stage_ok, stage, len(praise), corrections)
    if unchecked and stage.key != "assessment":
        names = ("، " if ar else ", ").join(SKILLS[k].ar if ar else SKILLS[k].en for k in unchecked)
        summary += (f" لا يمكن اجتياز المرحلة قبل فحص: {names}." if ar else f" The stage cannot be passed until these are checked: {names}.")
    return {
        "stage": {"number": stage.number, "title": stage.ar if ar else stage.en, "passed": stage_ok,
                  "unchecked": [SKILLS[k].ar if ar else SKILLS[k].en for k in unchecked]},
        "summary": summary,
        "praise": praise,
        "corrections": corrections,
        "skills": skills,
        "next_lesson": plan,
        "cues": [c.to_dict() for c in cues],
    }


def _summary(ar, ready, stage_ok, stage, n_praise, corrections) -> str:
    n_fail = sum(1 for c in corrections if c["fails_test"])
    if ar:
        parts = [f"أنهيت حصة «{stage.ar}»."]
        if n_praise:
            parts.append(f"قمت بأشياء صحيحة {n_praise} مرّة.")
        if n_fail:
            parts.append(f"هناك {n_fail} نوع من الأخطاء التي تؤدّي إلى الرسوب، ركّز عليها أولًا.")
        elif corrections:
            parts.append("لا أخطاء تؤدّي إلى الرسوب، وبقيت أمور تحتاج إلى تدريب.")
        else:
            parts.append("لم يظهر أي خطأ.")
        parts.append("اجتزت هذه المرحلة." if stage_ok else "سنعيد التدريب على هذه المرحلة.")
        return " ".join(parts)
    parts = [f"You finished the “{stage.en}” lesson."]
    if n_praise:
        parts.append(f"You did it right {n_praise} times.")
    if n_fail:
        parts.append(f"There are {n_fail} kinds of test-failing mistakes; work on those first.")
    elif corrections:
        parts.append("No test-failing mistakes; a few things to practise.")
    else:
        parts.append("No mistakes showed up.")
    parts.append("You passed this stage." if stage_ok else "We will practise this stage again.")
    return " ".join(parts)


def apply_to_student(student: Student, report, feedback: dict, cameras: list) -> Student:
    """Record the lesson and move the learner's skills and stage forward."""
    for k, s in feedback["skills"].items():
        old = student.mastery.get(k)
        if old is None:  # first time this skill is seen: the lesson itself is the starting level
            student.mastery[k] = round(s["lesson_score"], 3)
        else:
            student.mastery[k] = round(old + MASTERY_RATE * (s["lesson_score"] - old), 3)
    st = feedback["stage"]
    stage_key = STAGES[st["number"] - 1].key
    if st["passed"] and stage_key not in student.stages_passed:
        student.stages_passed.append(stage_key)
    student.stage = feedback["next_lesson"]["stage"]
    student.lessons.append({
        "n": len(student.lessons) + 1,
        "stage": st["number"],
        "duration_s": round(report.duration_s, 1),
        "ready": report.ready,
        "fails": len(report.fails),
        "practice": len(report.practice),
        "stage_passed": st["passed"],
        "cameras": cameras,
    })
    return student
