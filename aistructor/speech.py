"""What the instructor says out loud, in the Emirati dialect.

The written report and the page stay in Fusha; in the car the instructor talks
like a local instructor does: a greeting, short directions, quick corrections,
praise, and a goodbye at the end of the lesson. A male learner has a male
instructor and a female learner a female instructor, and each is spoken to as
Emiratis do (إنت / إنتي, حيّاك / حيّاج). Anything without a spoken version
here is read out as it is written.
"""
from __future__ import annotations

from typing import Optional

from .types import EventType, Severity

# every line: (to a male learner, to a female learner)
EVENTS = {
    (EventType.COLLISION_RISK, Severity.DANGER): ("هدّ هدّ! قرّبت وايد من السيارة اللي قدّامك",
                                                  "هدّي هدّي! قرّبتي وايد من السيارة اللي قدّامج"),
    (EventType.COLLISION_RISK, Severity.WARN): ("انتبه، اللي قدّامك قاعد يهدّي", "انتبهي، اللي قدّامج قاعد يهدّي"),
    (EventType.FOLLOWING_TOO_CLOSE, Severity.DANGER): ("بعّد شوي، إنت لاصق في اللي قدّامك",
                                                       "بعّدي شوي، إنتي لاصقة في اللي قدّامج"),
    (EventType.FOLLOWING_TOO_CLOSE, Severity.WARN): ("خلّ بينك وبين اللي قدّامك مسافة أكثر",
                                                     "خلّي بينج وبين اللي قدّامج مسافة أكثر"),
    (EventType.LANE_DEPARTURE, Severity.WARN): ("انتبه، قاعد تطلع من حارتك", "انتبهي، قاعدة تطلعين من حارتج"),
    (EventType.LANE_DEPARTURE, Severity.DANGER): ("رجّع حارتك! إنت على الخط", "رجّعي حارتج! إنتي على الخط"),
    (EventType.RED_LIGHT, Severity.DANGER): ("وقّف! الإشارة حمرا", "وقّفي! الإشارة حمرا"),
    (EventType.YELLOW_LIGHT, Severity.WARN): ("الإشارة صفرا، الأحسن توقّف", "الإشارة صفرا، الأحسن توقّفين"),
    (EventType.STOP_SIGN, Severity.DANGER): ("ما وقّفت وقفة كاملة عند إشارة قف", "ما وقّفتي وقفة كاملة عند إشارة قف"),
    (EventType.NO_MIRROR_CHECK, Severity.DANGER): ("ما شفت المراية ولا لفّيت راسك قبل لا تتحرّك",
                                                   "ما شفتي المراية ولا لفّيتي راسج قبل لا تتحرّكين"),
    (EventType.UNSAFE_LANE_CHANGE, Severity.DANGER): ("وقّف! في سيارة في النقطة العميا", "وقّفي! في سيارة في النقطة العميا"),
    (EventType.STOPPED_TOO_CLOSE, Severity.WARN): ("وقّفت قريب وايد، لازم تشوف تواير اللي قدّامك وشوي من الأرض",
                                                   "وقّفتي قريب وايد، لازم تشوفين تواير اللي قدّامج وشوي من الأرض"),
    (EventType.PEDESTRIAN_AHEAD, Severity.DANGER): ("انتبه، في ناس قدّامك", "انتبهي، في ناس قدّامج"),
    (EventType.SOLID_LINE, Severity.DANGER): ("لا تقطع الخط المتّصل، ممنوع تحوّل هني",
                                              "لا تقطعين الخط المتّصل، ممنوع تحوّلين هني"),
    (EventType.INSTRUCTION_NOT_FOLLOWED, Severity.WARN): ("ما سوّيت اللي قلت لك عليه", "ما سوّيتي اللي قلت لج عليه"),
}

PROMPTS = {
    "light_ahead": ("قدّامك إشارة، خفّف واستعد توقّف.", "قدّامج إشارة، خفّفي واستعدي توقّفين."),
    "stop_ahead": ("قدّامك إشارة قف، لازم توقّف وقفة كاملة.", "قدّامج إشارة قف، لازم توقّفين وقفة كاملة."),
    "praise_check": ("زين، شفت المراية ولفّيت راسك قبل لا تتحرّك.", "زين، شفتي المراية ولفّيتي راسج قبل لا تتحرّكين."),
    "praise_red": ("عفيه عليك، وقّفت عند الحمرا.", "عفيه عليج، وقّفتي عند الحمرا."),
    "praise_amber": ("زين، وقّفت عند الصفرا.", "زين، وقّفتي عند الصفرا."),
    "praise_stop": ("عفيه، وقفة كاملة عند إشارة قف.", "عفيه، وقفة كاملة عند إشارة قف."),
    "off_route": ("طلعت عن الطريق، تابعني وأنا برجّعك.", "طلعتي عن الطريق، تابعيني وأنا برجّعج."),
}

BRIEFS = {
    "assessment": ("اليوم حصة تقييم. سوق مثل ما تسوق عادي، وأنا بشوف ثباتك في الحارة وسرعتك والمرايا والإشارات والمسافة.",
                   "اليوم حصة تقييم. سوقي مثل ما تسوقين عادي، وأنا بشوف ثباتج في الحارة وسرعتج والمرايا والإشارات والمسافة."),
    "basics": ("اليوم بنبدا في شوارع هادية. ركّز إن سرعتك ثابتة، وإنك في نص الحارة، وخلّ مسافة زينة بينك وبين اللي قدّامك.",
               "اليوم بنبدا في شوارع هادية. ركّزي إن سرعتج ثابتة، وإنج في نص الحارة، وخلّي مسافة زينة بينج وبين اللي قدّامج."),
    "observation": ("اليوم بنتدرّب على تغيير الحارة. الترتيب: إشارة، بعدين المراية، بعدين لفّ راسك على النقطة العميا، وبعدها حوّل. وأبد لا تحوّل على خط متّصل.",
                    "اليوم بنتدرّب على تغيير الحارة. الترتيب: إشارة، بعدين المراية، بعدين لفّي راسج على النقطة العميا، وبعدها حوّلي. وأبد لا تحوّلين على خط متّصل."),
    "junctions": ("اليوم بنتدرّب على التقاطعات. قرّب من الإشارة على هونك، ولو صارت صفرا وتقدر توقّف بأمان وقّف ودوس البريك شوي شوي. وحتى لو خضرا، تأكّد بعينك إن التقاطع فاضي.",
                  "اليوم بنتدرّب على التقاطعات. قرّبي من الإشارة على هونج، ولو صارت صفرا وتقدرين توقّفين بأمان وقّفي ودوسي البريك شوي شوي. وحتى لو خضرا، تأكّدي بعينج إن التقاطع فاضي."),
    "roundabouts": ("اليوم بنتدرّب على الدوّارات. الأولوية للي داخل الدوّار، فعطه الطريق. اختار الحارة على حسب المخرج والأسهم اللي في الأرض، وخلّك في نفس الحارة لين تطلع، وشغّل الإشارة اليمين وإنت طالع.",
                    "اليوم بنتدرّب على الدوّارات. الأولوية للي داخل الدوّار، فعطيه الطريق. اختاري الحارة على حسب المخرج والأسهم اللي في الأرض، وخلّج في نفس الحارة لين تطلعين، وشغّلي الإشارة اليمين وإنتي طالعة."),
    "test_route": ("اليوم سواقة كاملة، كل اللي تعلّمته مع بعض. ما بتدخّل إلا إذا احتجت.",
                   "اليوم سواقة كاملة، كل اللي تعلّمتيه مع بعض. ما بتدخّل إلا إذا احتجت."),
    "mock_test": ("هذا فحص تجريبي مثل الفحص الصدق: ناجح أو راسب. ما بعطيك أي تلميح وإنت تسوق.",
                  "هذا فحص تجريبي مثل الفحص الصدق: ناجحة أو راسبة. ما بعطيج أي تلميح وإنتي تسوقين."),
}

REMINDERS = {
    "assessment": ("سوق على راحتك مثل ما تسوق عادي.", "سوقي على راحتج مثل ما تسوقين عادي."),
    "basics": ("خلّك في نص الحارة وسرعتك ثابتة.", "خلّج في نص الحارة وسرعتج ثابتة."),
    "observation": ("تذكّر: إشارة، مراية، لفّة راس، وبعدين حوّل.", "تذكّري: إشارة، مراية، لفّة راس، وبعدين حوّلي."),
    "junctions": ("إذا قرّبت من إشارة، خفّف واستعد توقّف.", "إذا قرّبتي من إشارة، خفّفي واستعدي توقّفين."),
    "roundabouts": ("في الدوّار: الحارة على حسب المخرج والأسهم، والإشارة على حسب المخرج.",
                    "في الدوّار: الحارة على حسب المخرج والأسهم، والإشارة على حسب المخرج."),
    "test_route": ("ركّز على كل شي مع بعض: المرايا والحارة والمسافة والإشارات.",
                   "ركّزي على كل شي مع بعض: المرايا والحارة والمسافة والإشارات."),
}

ORDINAL = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس"]
SIDE = {"right": "اليمين", "left": "اليسار"}


def _g(pair, female: bool) -> str:
    return pair[1] if female else pair[0]


def prompt(key: str, female: bool = False) -> str:
    return _g(PROMPTS[key], female) if key in PROMPTS else ""


def reminder(stage_key: str, female: bool = False) -> str:
    return _g(REMINDERS[stage_key], female) if stage_key in REMINDERS else ""


def greeting(stage_key: str, name: Optional[str] = None, female: bool = False) -> str:
    who = f" يا {name}" if name else ""
    hello = (f"هلا والله{who}، حيّاج الله. اربطي الحزام وعدّلي كرسيج ومرايج، وخلّينا نبدا." if female else
             f"هلا والله{who}، حيّاك الله. اربط الحزام وعدّل كرسيك ومراياك، وخلّنا نبدا.")
    return f"{hello} {_g(BRIEFS[stage_key], female) if stage_key in BRIEFS else ''}".strip()


def goodbye(passed: bool, name: Optional[str] = None, female: bool = False) -> str:
    who = f" يا {name}" if name else ""
    if passed:
        return (f"يعطيج العافية{who}، خلصنا الحصة. شغلج اليوم زين، كمّلي على نفس الشي." if female else
                f"يعطيك العافية{who}، خلصنا الحصة. شغلك اليوم زين، كمّل على نفس الشي.")
    return (f"يعطيج العافية{who}، خلصنا الحصة. في كم شغلة لازم نشتغل عليها، بتلقينها في التقرير." if female else
            f"يعطيك العافية{who}، خلصنا الحصة. في كم شغلة لازم نشتغل عليها، بتلقاها في التقرير.")


def maneuver(m, metres: Optional[float] = None, female: bool = False) -> str:
    f = female
    pre = ""
    if metres and metres >= 60:
        pre = f"بعد {int(round(metres / 50.0) * 50)} متر، "
    if m.kind == "roundabout":
        s = f"{pre}عند الدوّار {'خذي' if f else 'خذ'} المخرج {ORDINAL[min(m.exit_no, 6) - 1]}"
        return s + (f"، {'وخلّج' if f else 'وخلّك'} في الحارة {SIDE[m.lane]}" if m.lane in SIDE else "") + "."
    if m.kind == "turn":
        if m.direction == "uturn":
            return f"{pre}{'سوّي' if f else 'سوّ'} يوترن من المكان المسموح."
        if m.direction == "straight":
            return f"{pre}{'كمّلي' if f else 'كمّل'} سيده."
        return f"{pre}{'لفّي' if f else 'لفّ'} {SIDE[m.direction]}."
    if m.kind == "signals":
        return f"{pre}عند الإشارة {'كمّلي' if f else 'كمّل'} سيده."
    if m.kind == "lane_change":
        return f"{'حوّلي' if f else 'حوّل'} على الحارة {SIDE.get(m.direction, 'اليمين')}."
    if m.kind == "pull_over":
        return "وقّفي على يمين الشارع على راحتج." if f else "وقّف على يمين الشارع على راحتك."
    if m.kind == "move_off":
        return "يلا تحرّكي لمّا يكون الشارع فاضي." if f else "يلا تحرّك لمّا يكون الشارع فاضي."
    if m.kind == "arrive":
        stop = "وقّفي على جنب." if f else "وقّف على جنب."
        if m.direction == "drop":
            return f"وصلنا مكان النزول، {stop}"
        return f"وصلنا المكان اللي بدينا منه، {stop}"
    return ""


def event_line(e, female: bool = False) -> Optional[str]:
    pair = EVENTS.get((e.type, e.severity)) or EVENTS.get((e.type, Severity.WARN))
    return _g(pair, female) if pair else None


def all_sentences(female: bool = False) -> list[str]:
    """Every fixed spoken line, to prepare the voice cache before going offline."""
    f = female
    out = [_g(p, f) for p in EVENTS.values()] + [_g(p, f) for p in PROMPTS.values()]
    out += [_g(p, f) for p in REMINDERS.values()]
    out += [greeting(k, female=f) for k in BRIEFS] + [goodbye(True, female=f), goodbye(False, female=f)]
    return list(dict.fromkeys(out))
