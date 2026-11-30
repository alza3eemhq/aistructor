"""UAE traffic signs the street lessons care about, with what the driver must do.

Signs are numbered by group: warning 1-54, prohibition 100-140, mandatory 200-222,
information 300-342, supplementary 400-410, roadworks 500-517, road markings 600-634.
The kit recognises the group of a sign by shape and colour today; telling the
exact sign needs a model trained on UAE sign photos (see docs/signs.md).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SignGroup:
    key: str
    ar: str
    en: str
    shape: str
    prompt_ar: str
    prompt_en: str


GROUPS = {g.key: g for g in [
    SignGroup("warning", "شاخصة تحذيرية", "Warning sign", "red triangle, point up",
              "شاخصة تحذيرية أمامك، خفّف السرعة وانتبه لما تحذّر منه.",
              "Warning sign ahead: ease off and look for what it warns about."),
    SignGroup("give_way", "افسح الطريق", "Give way", "red triangle, point down",
              "شاخصة أفسح الطريق، أعطِ الأولوية للقادمين.",
              "Give way sign: let the traffic with priority go first."),
    SignGroup("prohibition", "شاخصة منع", "Prohibition sign", "red circle",
              "شاخصة منع أمامك، تأكّد ممّا تمنعه قبل أن تتصرّف.",
              "Prohibition sign ahead: check what it forbids before you act."),
    SignGroup("mandatory", "شاخصة إلزامية", "Mandatory sign", "blue circle",
              "شاخصة إلزامية أمامك، اتبع الاتجاه الذي تحدّده.",
              "Mandatory sign ahead: follow the direction it gives."),
    SignGroup("stop", "قف", "Stop", "red octagon",
              "إشارة قف أمامك، يجب التوقّف التامّ.", "Stop sign ahead: you must stop completely."),
]}


@dataclass(frozen=True)
class Sign:
    code: int
    group: str
    ar: str
    en: str
    action_ar: str = ""
    action_en: str = ""


SIGNS = {s.code: s for s in [
    Sign(22, "warning", "مطبّ اصطناعي", "Speed bump", "خفّف السرعة قبل المطبّ.", "Slow down before the bump."),
    Sign(26, "warning", "تقاطع طرق", "Crossroads", "استعدّ لإفساح الطريق.", "Be ready to give way."),
    Sign(28, "give_way", "افسح الطريق", "Give way", "أفسح الطريق للقادمين.", "Give way to traffic with priority."),
    Sign(37, "warning", "أمامك دوّار", "Roundabout ahead",
         "أفسح الطريق للمركبات داخل الدوّار، واختر المسار حسب وجهتك.",
         "Give way to vehicles already in the roundabout and pick your lane by your exit."),
    Sign(38, "warning", "أمامك إشارة ضوئية", "Traffic lights ahead", "استعدّ للالتزام بالإشارة.",
         "Be ready to obey the lights."),
    Sign(48, "warning", "ممرّ مشاة", "Pedestrian crossing", "استعدّ للتوقّف للمشاة.", "Be ready to stop for pedestrians."),
    Sign(49, "warning", "أطفال", "Children", "خفّف السرعة وزد هامش الأمان.", "Slow down and leave more room."),
    Sign(101, "prohibition", "ممنوع الدخول", "No entry", "لا تدخل هذا الطريق.", "Do not enter this road."),
    Sign(124, "prohibition", "ممنوع الوقوف والتوقّف", "No stopping", "لا تتوقّف هنا.", "Do not stop here."),
    Sign(125, "stop", "قف وأفسح الطريق", "Stop and give way", "توقّف تمامًا ثم انظر قبل التحرّك.",
         "Stop completely, then look before moving."),
    Sign(128, "prohibition", "ممنوع الانعطاف يمينًا", "No right turn", "لا تنعطف يمينًا.", "Do not turn right."),
    Sign(129, "prohibition", "ممنوع الانعطاف يسارًا", "No left turn", "لا تنعطف يسارًا.", "Do not turn left."),
    Sign(130, "prohibition", "ممنوع الالتفاف للخلف", "No U-turn", "لا تلتفّ للخلف.", "Do not make a U-turn."),
    Sign(131, "prohibition", "ممنوع التجاوز", "No overtaking", "لا تتجاوز.", "Do not overtake."),
    Sign(135, "prohibition", "الحدّ الأقصى للسرعة", "Speed limit", "التزم بالسرعة المحدّدة.", "Keep to the limit."),
    Sign(202, "mandatory", "اتجاه إجباري للأمام", "Ahead only", "تابع للأمام فقط.", "Go straight on only."),
    Sign(208, "mandatory", "الزم اليمين", "Keep right", "مرّ عن يمين الشاخصة.", "Pass on the right of the sign."),
    Sign(212, "mandatory", "دوّار", "Roundabout", "اتبع اتجاه الدوّار.", "Follow the roundabout's direction."),
    Sign(306, "information", "طريق باتجاه واحد", "One-way road", "", ""),
    Sign(311, "information", "أمامك مطبّات اصطناعية", "Speed bumps ahead", "خفّف السرعة.", "Slow down."),
    Sign(342, "information", "عبور مشاة", "Pedestrian crossing", "استعدّ للتوقّف للمشاة.", "Be ready to stop for pedestrians."),
]}

# Road markings the kit reads from the road camera today.
MARKINGS = {
    606: ("خطوط المسارات", "Lane lines", "dashed: you may change lane when it is safe"),
    607: ("خط المنع", "Prohibition (solid) line", "solid: never cross it to change lane"),
}
