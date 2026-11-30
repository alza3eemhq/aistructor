"""The street-training curriculum, from an Al Ain street-driving instructor's way of teaching,
in line with the UAE road rules (signs, markings, priority).

The lesson plan starts with an assessment lesson, then goes stage by stage, at
the learner's level. The school asks for at least 6 hours of street lessons
(the instructor may make an exception). The test itself is pass or fail.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..types import EventType

MIN_HOURS = 6.0  # the school's minimum street hours before the test


@dataclass(frozen=True)
class Skill:
    key: str
    ar: str
    en: str
    needs: str = ""  # camera role this skill needs to be judged by the kit ("" = road camera)


SKILLS = {s.key: s for s in [
    Skill("lane", "الثبات في المسار", "Lane keeping"),
    Skill("distance", "مسافة الأمان والتوقّف خلف السيارات", "Following and stopping distance"),
    Skill("mirrors", "المرايا والالتفات للنقطة العمياء", "Mirrors and blind-spot checks", needs="cabin"),
    Skill("signals", "الإشارات الضوئية وإشارة قف", "Traffic lights and stop signs"),
    Skill("hazards", "المشاة والمخاطر", "Pedestrians and hazards"),
    Skill("roundabouts", "الدوّارات", "Roundabouts", needs="instructor"),
    Skill("instructions", "تنفيذ تعليمات المدرّب", "Following the instructor"),
]}

SKILL_OF = {
    EventType.LANE_DEPARTURE: "lane",
    EventType.COLLISION_RISK: "distance",
    EventType.FOLLOWING_TOO_CLOSE: "distance",
    EventType.STOPPED_TOO_CLOSE: "distance",
    EventType.NO_MIRROR_CHECK: "mirrors",
    EventType.UNSAFE_LANE_CHANGE: "mirrors",
    EventType.RED_LIGHT: "signals",
    EventType.YELLOW_LIGHT: "signals",
    EventType.STOP_SIGN: "signals",
    EventType.SOLID_LINE: "lane",
    EventType.INSTRUCTION_NOT_FOLLOWED: "instructions",
    EventType.PEDESTRIAN_AHEAD: "hazards",
}


@dataclass(frozen=True)
class Stage:
    number: int
    key: str
    ar: str
    en: str
    skills: tuple
    briefing_ar: str
    briefing_en: str
    reminder_ar: str
    reminder_en: str


STAGES = [
    Stage(1, "assessment", "حصة التقييم", "Assessment lesson",
          ("lane", "distance", "mirrors", "signals", "hazards"),
          "هذه حصة تقييم. قُد كما تقود عادةً، وسأراقب التحكّم والمسار والسرعة والمرايا والإشارات ومسافة الأمان.",
          "This is an assessment lesson. Drive as you normally do; I will watch control, lane, speed, mirrors, lights and distance.",
          "قُد بهدوء كما تقود عادةً.", "Keep driving as you normally do."),
    Stage(2, "basics", "التحكّم والسرعة في الشوارع الهادئة", "Control and speed on quiet streets",
          ("lane", "distance"),
          "سنبدأ بشوارع هادئة. ركّز على سرعة ثابتة، والبقاء في منتصف المسار، ومسافة أمان كافية.",
          "We start on quiet streets. Focus on a steady speed, staying in the middle of the lane, and a safe gap.",
          "حافظ على منتصف المسار وسرعة ثابتة.", "Keep to the middle of the lane at a steady speed."),
    Stage(3, "observation", "المرايا وتغيير المسار", "Mirrors and lane changes",
          ("mirrors", "lane", "distance"),
          "اليوم نتدرّب على تغيير المسار. الترتيب الصحيح: إشارة، ثم مرآة، ثم التفات إلى النقطة العمياء، ثم تحرّك. ولا تغيّر مسارك أبدًا فوق خط متّصل.",
          "Today we practise lane changes. The order is: signal, mirror, shoulder check, then move. Never change lane over a solid line.",
          "تذكّر: إشارة، مرآة، التفات، ثم تحرّك.", "Remember: signal, mirror, shoulder check, then move."),
    Stage(4, "junctions", "الإشارات الضوئية والتقاطعات", "Traffic lights and junctions",
          ("signals", "hazards", "distance", "mirrors"),
          "اليوم نتدرّب على التقاطعات. اقترب من الإشارة بسرعة مناسبة، وإذا أصبحت صفراء فتوقّف إن استطعت ذلك بأمان واضغط الفرامل برفق. وحتى مع الأخضر تأكّد بنفسك أن التقاطع خالٍ.",
          "Today we practise junctions. Approach the lights at a sensible speed; on amber stop if you safely can and brake gently. Even on green, check the junction is clear yourself.",
          "عند الاقتراب من إشارة: خفّف السرعة واستعدّ للتوقّف.", "Approaching lights: ease off and be ready to stop."),
    Stage(5, "roundabouts", "الدوّارات", "Roundabouts",
          ("roundabouts", "mirrors", "lane"),
          "اليوم نتدرّب على الدوّارات. الأولوية للمركبات داخل الدوّار، فأفسح لها الطريق. اختر المسار حسب المخرج والأسهم على الأرض، وابقَ في المسار نفسه من الدخول حتى الخروج، وشغّل الإشارة اليمنى عند الخروج.",
          "Today we practise roundabouts. Vehicles already inside have priority, so give way. Pick the lane by your exit and the arrows, keep the same lane from entry to exit, and use the right indicator to leave.",
          "في الدوّار: المسار حسب المخرج والأسهم، والإشارة حسب المخرج.",
          "At roundabouts: lane by exit and arrows, signal by exit."),
    Stage(6, "test_route", "القيادة الكاملة", "Full drive",
          ("lane", "distance", "mirrors", "signals", "hazards", "roundabouts"),
          "اليوم قيادة كاملة تجمع كل ما تعلّمته. سأتدخّل فقط عند الحاجة.",
          "Today is a full drive that brings everything together. I will only step in when needed.",
          "ركّز على كل شيء معًا: المرايا والمسار والمسافة والإشارات.",
          "Bring it all together: mirrors, lane, distance, lights."),
    Stage(7, "mock_test", "الفحص التجريبي", "Mock test",
          ("lane", "distance", "mirrors", "signals", "hazards", "roundabouts"),
          "هذا فحص تجريبي مثل الفحص الحقيقي: نجاح أو رسوب. لن أعطيك تلميحات أثناء القيادة.",
          "This is a mock test, like the real one: pass or fail. No hints while you drive.",
          "", ""),
]
STAGE_BY_KEY = {s.key: s for s in STAGES}

# What the instructor says about each mistake: why it matters and how to fix it.
TIPS = {
    EventType.LANE_DEPARTURE: (
        "خرجت السيارة نحو حدّ المسار. فقدان السيطرة على المسار يؤدّي إلى الرسوب.",
        "انظر بعيدًا إلى منتصف المسار أمامك لا إلى مقدّمة السيارة، وأمسك المقود بيدين ثابتتين.",
        "The car drifted to the edge of the lane. Losing lane control fails the test.",
        "Look far ahead to the middle of your lane, not at the bonnet, and keep both hands steady on the wheel."),
    EventType.COLLISION_RISK: (
        "اقتربت بسرعة من السيارة الأمامية، وكان التصادم ممكنًا.",
        "خفّف السرعة مبكرًا، وراقب أضواء الفرامل في السيارات الأمامية.",
        "You closed in fast on the car ahead; a collision was possible.",
        "Ease off earlier and watch the brake lights of the cars ahead."),
    EventType.FOLLOWING_TOO_CLOSE: (
        "كانت المسافة مع السيارة الأمامية قصيرة.",
        "اترك ثانيتين على الأقل: عندما تعبر السيارة الأمامية علامة، عُدّ ثانيتين قبل أن تصلها أنت.",
        "The gap to the car ahead was short.",
        "Keep at least two seconds: when the car ahead passes a mark, count two seconds before you reach it."),
    EventType.STOPPED_TOO_CLOSE: (
        "توقّفت قريبًا جدًّا من السيارة الأمامية.",
        "عند التوقّف يجب أن ترى عجلات السيارة الأمامية وجزءًا من الأرض تحتها.",
        "You stopped too close to the car ahead.",
        "When stopped, you must still see the tyres of the car ahead and some road beneath them."),
    EventType.NO_MIRROR_CHECK: (
        "تحرّكت نحو مسار آخر دون أن تنظر في المرآة وتلتفت. هذا خطأ يؤدّي إلى الرسوب.",
        "التزم بالترتيب في كل مرة: إشارة، ثم مرآة، ثم التفات إلى النقطة العمياء، ثم تحرّك.",
        "You moved toward another lane without a mirror and shoulder check. This fails the test.",
        "Every time, in order: signal, mirror, shoulder check, then move."),
    EventType.UNSAFE_LANE_CHANGE: (
        "تحرّكت نحو جهة توجد فيها سيارة في النقطة العمياء.",
        "الالتفات قبل التحرّك هو ما يكشف هذه السيارة؛ إذا رأيتها فانتظر حتى تمرّ.",
        "You moved toward a side with a car in the blind spot.",
        "The shoulder check is what finds that car; if you see one, wait for it to pass."),
    EventType.SOLID_LINE: (
        "عبرت خطًّا متّصلًا بين مسارين. تغيير المسار فوق الخط المتّصل ممنوع تمامًا ويؤدّي إلى الرسوب.",
        "خطّط مسبقًا واختر مسارك قبل أن يبدأ الخط المتّصل؛ لا تغيّر المسار إلا حيث يكون الخط متقطّعًا.",
        "You crossed a solid line between lanes. Changing lane over a solid line is prohibited and fails the test.",
        "Plan ahead and pick your lane before the solid line starts; change lane only where the line is dashed."),
    EventType.INSTRUCTION_NOT_FOLLOWED: (
        "لم تنفّذ تعليمة المدرّب في وقتها.",
        "استمع للتعليمة جيدًا، وابدأ بالتحضير لها فور سماعها: المرآة ثم الإشارة ثم التنفيذ في المكان المناسب.",
        "You did not carry out the instructor's instruction in time.",
        "Listen for the instruction and start preparing as soon as you hear it: mirror, signal, then carry it out at the right place."),
    EventType.RED_LIGHT: (
        "تقدّمت والإشارة حمراء. هذا خطأ يؤدّي إلى الرسوب.",
        "خفّف السرعة عند الاقتراب من كل إشارة، وكن مستعدًّا للتوقّف قبل الخط.",
        "You went on at a red light. This fails the test.",
        "Ease off as you approach every light and be ready to stop before the line."),
    EventType.YELLOW_LIGHT: (
        "تابعت والإشارة صفراء.",
        "الإشارة الصفراء تعني أنها على وشك أن تصبح حمراء: توقّف إن استطعت بأمان، واضغط الفرامل برفق.",
        "You carried on through an amber light.",
        "Amber means red is next: stop if you safely can, braking gently."),
    EventType.STOP_SIGN: (
        "لم تتوقّف توقّفًا تامًّا عند إشارة قف.",
        "عند إشارة قف يجب أن تتوقّف تمامًا، ثم تنظر يمينًا ويسارًا قبل أن تتحرّك.",
        "You did not come to a full stop at the stop sign.",
        "At a stop sign stop completely, then look both ways before moving."),
    EventType.PEDESTRIAN_AHEAD: (
        "كان هناك مشاة أمامك في مسارك.",
        "راقب الأرصفة ومعابر المشاة مبكرًا، واستعدّ للتوقّف.",
        "There was a pedestrian in your path.",
        "Watch pavements and crossings early and be ready to stop."),
}


def stage(n_or_key) -> Stage:
    if isinstance(n_or_key, int):
        return STAGES[max(1, min(n_or_key, len(STAGES))) - 1]
    return STAGE_BY_KEY[n_or_key]
