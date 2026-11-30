"""What the instructor says out loud, in the Emirati dialect.

The written report and the page stay in Fusha; in the car the instructor talks
like a local instructor does: a greeting, short directions, quick corrections,
praise, and a goodbye at the end of the lesson. Anything without a spoken
version here is read out as it is written.
"""
from __future__ import annotations

from typing import Optional

from .types import EventType, Severity

EVENTS = {
    (EventType.COLLISION_RISK, Severity.DANGER): "هدّ هدّ! قرّبت وايد من السيارة اللي قدّامك",
    (EventType.COLLISION_RISK, Severity.WARN): "انتبه، اللي قدّامك قاعد يهدّي",
    (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): "بعّد شوي، إنت لاصق في اللي قدّامك",
    (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): "خلّ بينك وبين اللي قدّامك مسافة أكثر",
    (EventType.LANE_DEPARTURE, Severity.WARN): "انتبه، قاعد تطلع من حارتك",
    (EventType.LANE_DEPARTURE, Severity.DANGER): "رجّع حارتك! إنت على الخط",
    (EventType.RED_LIGHT, Severity.DANGER): "وقّف! الإشارة حمرا",
    (EventType.YELLOW_LIGHT, Severity.WARN): "الإشارة صفرا، الأحسن توقّف",
    (EventType.STOP_SIGN, Severity.DANGER): "ما وقّفت وقفة كاملة عند إشارة قف",
    (EventType.NO_MIRROR_CHECK, Severity.DANGER): "ما شفت المراية ولا لفّيت راسك قبل لا تتحرّك",
    (EventType.UNSAFE_LANE_CHANGE, Severity.DANGER): "وقّف! في سيارة في النقطة العميا",
    (EventType.STOPPED_TOO_CLOSE, Severity.WARN): "وقّفت قريب وايد، لازم تشوف تواير اللي قدّامك وشوي من الأرض",
    (EventType.PEDESTRIAN_AHEAD, Severity.DANGER): "انتبه، في ناس قدّامك",
    (EventType.SOLID_LINE, Severity.DANGER): "لا تقطع الخط المتّصل، ممنوع تحوّل هني",
    (EventType.INSTRUCTION_NOT_FOLLOWED, Severity.WARN): "ما سوّيت اللي قلت لك عليه",
}

PROMPTS = {
    "light_ahead": "قدّامك إشارة، خفّف واستعد توقّف.",
    "stop_ahead": "قدّامك إشارة قف، لازم توقّف وقفة كاملة.",
    "praise_check": "زين، شفت المراية ولفّيت راسك قبل لا تتحرّك.",
    "praise_red": "عفيه عليك، وقّفت عند الحمرا.",
    "praise_amber": "زين، وقّفت عند الصفرا.",
    "praise_stop": "عفيه، وقفة كاملة عند إشارة قف.",
    "off_route": "طلعت عن الطريق، تابعني وأنا برجّعك.",
}

BRIEFS = {
    "assessment": "اليوم حصة تقييم. سوق مثل ما تسوق عادي، وأنا بشوف ثباتك في الحارة وسرعتك والمرايا والإشارات والمسافة.",
    "basics": "اليوم بنبدا في شوارع هادية. ركّز إن سرعتك ثابتة، وإنك في نص الحارة، وخلّ مسافة زينة بينك وبين اللي قدّامك.",
    "observation": "اليوم بنتدرّب على تغيير الحارة. الترتيب: إشارة، بعدين المراية، بعدين لفّ راسك على النقطة العميا، وبعدها حوّل. وأبد لا تحوّل على خط متّصل.",
    "junctions": "اليوم بنتدرّب على التقاطعات. قرّب من الإشارة على هونك، ولو صارت صفرا وتقدر توقّف بأمان وقّف ودوس البريك شوي شوي. وحتى لو خضرا، تأكّد بعينك إن التقاطع فاضي.",
    "roundabouts": "اليوم بنتدرّب على الدوّارات. الأولوية للي داخل الدوّار، فعطه الطريق. اختار الحارة على حسب المخرج والأسهم اللي في الأرض، وخلّك في نفس الحارة لين تطلع، وشغّل الإشارة اليمين وإنت طالع.",
    "test_route": "اليوم سواقة كاملة، كل اللي تعلّمته مع بعض. ما بتدخّل إلا إذا احتجت.",
    "mock_test": "هذا فحص تجريبي مثل الفحص الصدق: ناجح أو راسب. ما بعطيك أي تلميح وإنت تسوق.",
}

REMINDERS = {
    "assessment": "سوق على راحتك مثل ما تسوق عادي.",
    "basics": "خلّك في نص الحارة وسرعتك ثابتة.",
    "observation": "تذكّر: إشارة، مراية، لفّة راس، وبعدين حوّل.",
    "junctions": "إذا قرّبت من إشارة، خفّف واستعد توقّف.",
    "roundabouts": "في الدوّار: الحارة على حسب المخرج والأسهم، والإشارة على حسب المخرج.",
    "test_route": "ركّز على كل شي مع بعض: المرايا والحارة والمسافة والإشارات.",
}

ORDINAL = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس"]
SIDE = {"right": "اليمين", "left": "اليسار"}


def greeting(stage_key: str, name: Optional[str] = None) -> str:
    who = f" يا {name}" if name else ""
    hello = f"هلا والله{who}، حيّاك الله. اربط الحزام وعدّل كرسيك ومراياك، وخلّنا نبدا."
    return f"{hello} {BRIEFS.get(stage_key, '')}".strip()


def goodbye(passed: bool, name: Optional[str] = None) -> str:
    who = f" يا {name}" if name else ""
    if passed:
        return f"يعطيك العافية{who}، خلصنا الحصة. شغلك اليوم زين، كمّل على نفس الشي."
    return f"يعطيك العافية{who}، خلصنا الحصة. في كم شغلة لازم نشتغل عليها، بتلقاها في التقرير."


def maneuver(m, metres: Optional[float] = None) -> str:
    pre = ""
    if metres and metres >= 60:
        pre = f"بعد {int(round(metres / 50.0) * 50)} متر، "
    if m.kind == "roundabout":
        s = f"{pre}عند الدوّار خذ المخرج {ORDINAL[min(m.exit_no, 6) - 1]}"
        return s + (f"، وخلّك في الحارة {SIDE[m.lane]}" if m.lane in SIDE else "") + "."
    if m.kind == "turn":
        if m.direction == "uturn":
            return f"{pre}سوّ يوترن من المكان المسموح."
        if m.direction == "straight":
            return f"{pre}كمّل سيده."
        return f"{pre}لفّ {SIDE[m.direction]}."
    if m.kind == "signals":
        return f"{pre}عند الإشارة كمّل سيده."
    if m.kind == "lane_change":
        return f"حوّل على الحارة {SIDE.get(m.direction, 'اليمين')}."
    if m.kind == "pull_over":
        return "وقّف على يمين الشارع على راحتك."
    if m.kind == "move_off":
        return "يلا تحرّك لمّا يكون الشارع فاضي."
    if m.kind == "arrive":
        if m.direction == "drop":
            return "وصلنا مكان النزول، وقّف على جنب."
        return "وصلنا المكان اللي بدينا منه، وقّف على جنب."
    return ""


def event_line(e) -> Optional[str]:
    return EVENTS.get((e.type, e.severity)) or EVENTS.get((e.type, Severity.WARN))


def all_sentences() -> list[str]:
    """Every fixed spoken line, to prepare the voice cache before going offline."""
    out = list(EVENTS.values()) + list(PROMPTS.values()) + list(REMINDERS.values())
    out += [greeting(k) for k in BRIEFS] + [goodbye(True), goodbye(False)]
    return list(dict.fromkeys(out))
