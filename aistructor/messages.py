"""What the coach says, in Arabic and English. Short enough to hear while driving."""
from __future__ import annotations

from .types import Event, EventType, Severity

MESSAGES = {
    "ar": {
        (EventType.COLLISION_RISK, Severity.DANGER): "خفّف السرعة! أنت تقترب بسرعة من السيارة الأمامية",
        (EventType.COLLISION_RISK, Severity.WARN): "انتبه، السيارة الأمامية تخفّف سرعتها",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): "ابتعد قليلًا، أنت قريب جدًّا من السيارة الأمامية",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): "اترك مسافة أكبر بينك وبين السيارة الأمامية",
        (EventType.LANE_DEPARTURE, Severity.WARN): "انتبه، أنت تخرج من المسار",
        (EventType.LANE_DEPARTURE, Severity.DANGER): "عد إلى مسارك! أنت على خط المسار",
        (EventType.RED_LIGHT, Severity.DANGER): "توقّف! الإشارة حمراء",
        (EventType.INSTRUCTION_NOT_FOLLOWED, Severity.WARN): "لم تنفّذ تعليمة المدرّب",
        (EventType.SOLID_LINE, Severity.DANGER): "لا تعبر الخط المتّصل، تغيير المسار هنا ممنوع",
        (EventType.YELLOW_LIGHT, Severity.WARN): "الإشارة صفراء، الأفضل أن تتوقّف",
        (EventType.STOP_SIGN, Severity.DANGER): "لم تتوقّف توقّفًا تامًّا عند إشارة قف",
        (EventType.NO_MIRROR_CHECK, Severity.DANGER): "لم تنظر في المرآة وتلتفت إلى النقطة العمياء قبل التحرّك",
        (EventType.UNSAFE_LANE_CHANGE, Severity.DANGER): "توقّف! توجد سيارة في النقطة العمياء",
        (EventType.STOPPED_TOO_CLOSE, Severity.WARN): "توقّفت قريبًا جدًّا، يجب أن ترى عجلات السيارة الأمامية وجزءًا من الأرض",
        (EventType.PEDESTRIAN_AHEAD, Severity.DANGER): "انتبه، يوجد مشاة أمامك",
    },
    "en": {
        (EventType.COLLISION_RISK, Severity.DANGER): "Brake! You're closing in fast on the car ahead",
        (EventType.COLLISION_RISK, Severity.WARN): "Careful, the car ahead is slowing down",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): "Back off, you're too close to the car ahead",
        (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): "Leave more space to the car ahead",
        (EventType.LANE_DEPARTURE, Severity.WARN): "Careful, you're drifting out of your lane",
        (EventType.LANE_DEPARTURE, Severity.DANGER): "Back to your lane! You're on the line",
        (EventType.RED_LIGHT, Severity.DANGER): "Stop! The light is red",
        (EventType.INSTRUCTION_NOT_FOLLOWED, Severity.WARN): "You did not follow the instructor's instruction",
        (EventType.SOLID_LINE, Severity.DANGER): "Do not cross the solid line, no lane change here",
        (EventType.YELLOW_LIGHT, Severity.WARN): "The light is amber, better to stop",
        (EventType.STOP_SIGN, Severity.DANGER): "You did not come to a full stop at the stop sign",
        (EventType.NO_MIRROR_CHECK, Severity.DANGER): "You moved without checking your mirror and blind spot",
        (EventType.UNSAFE_LANE_CHANGE, Severity.DANGER): "Stop! There's a car in your blind spot",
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
    EventType.UNSAFE_LANE_CHANGE: "BLIND SPOT",
    EventType.NO_MIRROR_CHECK: "NO CHECK",
    EventType.RED_LIGHT: "RED LIGHT",
    EventType.SOLID_LINE: "SOLID LINE",
    EventType.INSTRUCTION_NOT_FOLLOWED: "NOT FOLLOWED",
    EventType.YELLOW_LIGHT: "AMBER",
    EventType.STOP_SIGN: "STOP SIGN",
}

VERDICT = {
    "ar": {True: "هذه الحصة: ناجح", False: "هذه الحصة: راسب"},
    "en": {True: "This lesson: pass", False: "This lesson: fail"},
}

# The road camera cannot see these, so the report says so instead of passing them.
NOT_CHECKED = {
    "ar": ["النظر في المرايا", "الالتفات للنقطة العمياء", "إشارات الانعطاف"],
    "en": ["mirror checks", "shoulder check for the blind spot", "indicators"],
}


def message_for(event: Event, language: str = "ar") -> str:
    table = MESSAGES.get(language, MESSAGES["en"])
    return table.get((event.type, event.severity)) or table.get((event.type, Severity.WARN), event.type.value)
