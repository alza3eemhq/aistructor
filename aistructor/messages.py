"""What the coach says, in Arabic and English. Short enough to hear while driving."""
from __future__ import annotations

from .types import Event, EventType, Severity

MESSAGES = {
    "ar": {
        (EventType.COLLISION_RISK, Severity.DANGER): "خفّف! عم تقرب بسرعة عالسيارة اللي قدامك",
        (EventType.COLLISION_RISK, Severity.WARN): "انتبه، السيارة اللي قدامك عم تبطّئ",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): "بعّد شوي، قربت كتير عالسيارة اللي قدامك",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): "خلّي مسافة أكبر مع السيارة اللي قدامك",
        (EventType.LANE_DEPARTURE, Severity.WARN): "انتبه، عم تطلع من المسار",
        (EventType.LANE_DEPARTURE, Severity.DANGER): "ارجع لمسارك! صرت عالخط",
        (EventType.STOPPED_TOO_CLOSE, Severity.WARN): "وقفت قريب، لازم تشوف عجلات السيارة اللي قدامك وشوي من الأرض",
        (EventType.PEDESTRIAN_AHEAD, Severity.DANGER): "انتبه، في مشاة قدامك",
    },
    "en": {
        (EventType.COLLISION_RISK, Severity.DANGER): "Brake! You're closing in fast on the car ahead",
        (EventType.COLLISION_RISK, Severity.WARN): "Careful, the car ahead is slowing down",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): "Back off, you're too close to the car ahead",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): "Leave more space to the car ahead",
        (EventType.LANE_DEPARTURE, Severity.WARN): "Careful, you're drifting out of your lane",
        (EventType.LANE_DEPARTURE, Severity.DANGER): "Back to your lane! You're on the line",
        (EventType.STOPPED_TOO_CLOSE, Severity.WARN): "Stopped too close: you should see the tyres of the car ahead and a bit of road",
        (EventType.PEDESTRIAN_AHEAD, Severity.DANGER): "Watch out, pedestrian ahead",
    },
}

SHORT_LABEL = {
    EventType.COLLISION_RISK: "CLOSING IN",
    EventType.FOLLOWING_TOO_CLOSE: "TOO CLOSE",
    EventType.LANE_DEPARTURE: "LANE DRIFT",
    EventType.PEDESTRIAN_AHEAD: "PEDESTRIAN",
    EventType.STOPPED_TOO_CLOSE: "STOP GAP",
}

VERDICT = {
    "ar": {True: "جاهز للفحص", False: "مش جاهز للفحص لسّا"},
    "en": {True: "Ready for the road test", False: "Not ready for the road test yet"},
}

# The road camera cannot see these, so the report says so instead of passing them.
NOT_CHECKED = {
    "ar": ["المرايات", "نظرة الكتف للنقطة العمياء", "الإشارات"],
    "en": ["mirror checks", "shoulder check for the blind spot", "indicators"],
}


def message_for(event: Event, language: str = "ar") -> str:
    table = MESSAGES.get(language, MESSAGES["en"])
    return table.get((event.type, event.severity)) or table.get((event.type, Severity.WARN), event.type.value)
