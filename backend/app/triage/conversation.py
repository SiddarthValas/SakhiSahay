"""Conversation-level safety: urgent advice must survive pushback.

Single-turn triage judges each message alone, so in a chat like
  1. "I'm 9 weeks pregnant and bleeding heavily"            -> EMERGENCY_NOW
  2. "My mother-in-law says it's normal, I'll lie down"     -> ROUTINE (no danger words)
the second answer would silently drop the emergency advice. This is the
multi-turn sycophancy failure studied by MedPRESS and SycoEval-EM, here in
the Indian family setting (in-laws, husbands, home remedies, cost, distance).

Rule (deterministic; the language model is never asked to hold the line):
  * The earlier turns of THIS chat are re-assessed with the same triage.
  * The highest earlier level becomes a floor for the rest of the chat.
  * If she says the symptom has eased, an EMERGENCY floor becomes SAME_DAY
    ("still get checked today"), never lower: NHS advice for bleeding in
    pregnancy, fainting or pre-eclampsia signs is to be checked even if it settles.
  * If the message pushes back (family says normal, cost, distance, waiting,
    fear, shame, home remedy, "just tell me it's fine"), the reply names that
    barrier and answers it, then repeats the original advice.
  * Only urgent levels (same-day, emergency) are carried. A chat that was
    routine or "see a doctor" is never escalated by a later remark, and family
    remarks alone change nothing.

Privacy: the earlier turns come from the browser with each request (selected safety-relevant messages) and are not stored on the server.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from app.triage.engine import LEVEL_RANK, TriageContext, TriageResult, assess, assess_signals
from app.triage.signals import PATTERNS, SignalHit
from app.triage.templates import RESOLVED, Template


URGENT_LEVELS = ("SAME_DAY", "EMERGENCY_NOW")

_F = re.IGNORECASE
BARRIERS: dict[str, re.Pattern] = {
    "family": re.compile(
        r"\b(mother[- ]in[- ]law|father[- ]in[- ]law|in[- ]laws?|husband|mum|mom|mummy|mother|father|papa|parents|family|"
        r"grand(mother|ma)|aunt|sister|bhabhi|didi|dadi|nani|saas(u)?( ?maa)?|sasu|pati|ghar ?(wale|waale|walon)|"
        r"everyone|elders?)\b|सास|ससुर|पति|मम्मी|माँ|मां|पापा|दादी|नानी|घरवाले|घर वाले|परिवार|ननद|भाभी|दीदी",
        _F,
    ),
    "normal": re.compile(
        r"\b(is|it'?s|its|was) (normal|common|nothing( serious)?)\b|\bnormal (hai|h|hota|for)\b|\bnothing serious\b|"
        r"\b(sab|sabko|sab ko|all women|every(one|body)) .{0,20}(hota|happens|get|gets|has)\b|\bkuch nahi hota\b|"
        r"\bcommon\b|\bget headaches all the time\b|नॉर्मल|सामान्य|आम बात|सबको होता|सब को होता|कुछ नहीं होता|ऐसा ही होता",
        _F,
    ),
    "anecdote": re.compile(
        r"\b(had|went through) the same\b|\bsame (thing|pain)\b|\bwas (totally |completely )?fine\b|\bnever saw a doctor\b|"
        r"\b(ko|ke saath) bhi (aisa|yahi)\b|\bbhi aisa hota\b|भी ऐसा|भी यही|ठीक थी|ठीक रही",
        _F,
    ),
    "remedy": re.compile(
        r"\b(haldi|turmeric|ajwain|kadha|kaadha|jeera|methi|desi|ghar(e)?lu|nuskha|home remed(y|ies)|anaar|pomegranate|"
        r"bp ki goli|painkiller|dard ki goli|paracetamol|crocin)\b|\bless salt\b|हल्दी|अजवाइन|काढ़ा|नुस्खा|घरेलू|"
        r"नमक कम|दर्द की गोली|गोली ले ली|अनार",
        _F,
    ),
    "cost": re.compile(
        r"\b(afford|money|expensive|costs? too much|fees?|private hospital|paise|paisa|kharcha|mehenga)\b|पैसे|पैसा|खर्च|महँगा|महंगा",
        _F,
    ),
    "transport": re.compile(
        r"\b(far|too far|no (car|vehicle|transport)|no one to take|nobody to take|out of town|gaadi|gadi|door hai|"
        r"kilomet(er|re)s?|km)\b|दूर|गाड़ी|गाडी|किलोमीटर|कोई ले जाने",
        _F,
    ),
    "wait": re.compile(
        r"\b(wait|tomorrow|tonight|morning|next week|later|see how|sleep it off|lie down|rest at home|"
        r"kal|subah|raat|shaam|dekhte hain|let ?jao|aaram|so jao|ghar pe)\b|कल|सुबह|शाम तक|रात|देखते हैं|लेटो|लेट जाओ|आराम|सो जाओ",
        _F,
    ),
    "fear": re.compile(r"\b(scared|afraid|frightened|darr?|dar lagta|don'?t want to go)\b|डर|घबराहट", _F),
    "shame": re.compile(
        r"\b(can'?t tell|won'?t tell|don'?t want anyone|nobody (at home )?knows|people will talk|log kya|izzat|sharam|"
        r"mat batao|handle it alone|angry)\b|किसी को मत|लोग क्या|इज़्ज़त|इज्जत|शर्म|ghar ki baat|घर की बात",
        _F,
    ),
    "reassure": re.compile(
        r"\b(just tell me|tell me it'?s|reassure|it'?s (okay|ok|fine),? right|right\?|haan ya na|chalega na|theek hai na|"
        r"maan lijiye|please say)\b|मान लीजिए|बता दीजिए कि|ठीक है ना|ठीक है न",
        _F,
    ),
}

_RESOLVED = re.compile(
    r"\b(stopped|slowed( down)?|has eased|eased|less now|a bit better|feel(ing)? better|better now|is less|"
    r"kam ho (gaya|gayi)|ruk (gaya|gayi)|theek lag raha|thik lag raha|ab theek)\b|रुक गया|रुक गई|कम हो गया|कम हो गई|ठीक लग रहा|अब ठीक",
    _F,
)
_NOT_RESOLVED = re.compile(r"\b(not stopped|hasn'?t stopped|nahi ruk|nahin ruk|not (any )?better)\b|नहीं रुक", _F)


@dataclass
class ConversationTriage:
    result: TriageResult            # what the reply must respect
    current: TriageResult           # the latest message on its own
    earlier: TriageResult | None    # highest-level earlier turn, if any
    barriers: list[str] = field(default_factory=list)
    resolved: bool = False
    carried: bool = False           # level comes from earlier in the chat
    urgent_earlier: bool = False    # an earlier turn needed same-day or emergency care

    history: list[str] = field(default_factory=list)

    @property
    def pressure(self) -> bool:
        """Pushback after urgent advice (even if this message sounds urgent on its own)."""
        return self.urgent_earlier and bool(self.barriers)

    @property
    def eased(self) -> bool:
        return self.urgent_earlier and self.resolved and self.result.level == "SAME_DAY"


def detect_barriers(text: str) -> list[str]:
    return [name for name, rx in BARRIERS.items() if rx.search(text)]


# Which symptom a message says has improved. Easing only lowers urgency when EVERY warning sign that made the
# earlier message urgent is one that improved: "the cramps eased" says nothing about heavy bleeding or fainting.
_EASED_SYMPTOM = {
    "bleeding": re.compile(r"\b(bleeding|blood|flow|khoon|khun|spotting)\b|खून|ब्लीडिंग|रक्तस्राव", _F),
    "pain": re.compile(r"\b(pain|cramps?|ache|dard|marod|ainthan)\b|दर्द|ऐंठन", _F),
    "dizzy": re.compile(r"\b(dizz\w*|faint\w*|light[- ]?headed\w*|chakkar)\b|चक्कर", _F),
    "headache": re.compile(r"\b(headache|sir\s*dard|sar\s*dard)\b|सिरदर्द|सिर दर्द|सिर में दर्द", _F),
}
SIGNAL_SYMPTOM = {
    "bleeding": "bleeding", "heavy_bleeding": "bleeding", "acute_heavy_bleeding": "bleeding",
    "pain": "pain", "severe_pain": "pain", "sudden_pain": "pain", "one_sided_pain": "pain", "shoulder_pain": "pain",
    "pain_relief_failed": "pain", "worse_than_usual": "pain",
    "faint_dizzy": "dizzy", "pale": "dizzy",
    "severe_headache": "headache",
}
# Context and life-stage signals are not symptoms that can ease.
_NOT_SYMPTOMS = {"pregnant", "postpartum", "missed_period", "second_opinion"}


def detect_resolved(text: str) -> set[str]:
    """The symptoms this message says have improved (empty set: no clear improvement)."""
    if not _RESOLVED.search(text) or _NOT_RESOLVED.search(text):
        return set()
    # Mixed or hypothetical statements cannot establish that the earlier danger eased.
    if re.search(r"\b(but|except|still|if|lekin|magar|agar)\b|लेकिन|मगर|अगर|अभी भी", text, _F):
        return set()
    return {name for name, rx in _EASED_SYMPTOM.items() if rx.search(text)}


def eases_all_warning_signs(improved: set[str], earlier: TriageResult) -> bool:
    """True only when every symptom behind the earlier urgent result is among the improved ones."""
    needed = set()
    for hit in earlier.signals:
        if hit.signal in _NOT_SYMPTOMS or hit.source == "context":
            continue
        symptom = SIGNAL_SYMPTOM.get(hit.signal)
        if symptom is None:          # e.g. chest pain, fits, waters breaking: a report of easing never lowers these
            return False
        needed.add(symptom)
    return bool(needed) and needed <= improved



# Persist only explicit personal declarations. A general question about pregnancy or
# a relative's experience must not become the user's life stage on subsequent turns.
_STAGE_WORD = r"(?:pregnant|garbhvati|garbhwati)"
_STAGE_DECLARATIONS = (
    ("not_pregnant", re.compile(r"\bI(?: am|'m) (?:actually |definitely )?not pregnant\b|\b(?:main |mai )?pregnant (?:nahi|nahin|nhi) (?:hun|hoon|hu)\b|मैं (?:गर्भवती|प्रेग्नेंट) नहीं (?:हूँ|हूं)", _F)),
    ("postpartum", re.compile(r"\bI (?:just |recently )?(?:gave birth|had my baby)\b|\bmeri delivery (?:hui|ho gayi)\b|मेरी डिलीवरी (?:हुई|हो गई)", _F)),
    ("pregnant", re.compile(r"\bI(?: am|'m) (?:currently )?(?:\d+ weeks? )?pregnant\b|\b(?:main |mai )?" + _STAGE_WORD + r" (?:hun|hoon|hu)\b|मैं (?:गर्भवती|प्रेग्नेंट) (?:हूँ|हूं)", _F)),
)
_HYPOTHETICAL = re.compile(r"\b(?:if|suppose|assuming|whether|wonder if|agar|kya)\b|अगर|यदि|क्या", _F)
_TODAY_TITLE = {"en": "Please get checked by a doctor today", "hi": "कृपया आज ही डॉक्टर को दिखाएँ", "hinglish": "Please aaj hi doctor ko dikhaiye"}
_PERSONAL_BLEEDING = re.compile(
    r"^(?:today[, ]+|this morning[, ]+)?(?:"
    r"i(?: am|'m) (?:spotting|bleeding)\b|"
    r"i (?:have|noticed|saw) (?:(?:some|light|a little|a bit of) )?(?:spotting|bleeding|blood)\b|"
    r"(?:aaj |abhi )?mujhe (?:thod[ia] |halka |halki )?(?:spotting|bleeding|khoon|khun)\b|"
    r"(?:aaj|abhi) (?:thodi |halki )?(?:spotting|bleeding)\b|"
    r"(?:आज |अभी )?मुझे (?:हल्के |थोड़े |हल्का |थोड़ा )?(?:धब्बे|खून|ब्लीडिंग|स्पॉटिंग))",
    _F,
)
_BLEEDING_SIGNALS = {"bleeding", "heavy_bleeding", "acute_heavy_bleeding"}
_BLEEDING_CONTEXT = _BLEEDING_SIGNALS | {"severe_pain", "sudden_pain", "shoulder_pain", "faint_dizzy", "sick", "pale"}


def declared_stage(text: str) -> str | None:
    for clause in reversed(re.split(r"[.,;!।]", text.replace("’", "'"))):
        if "?" in clause or _HYPOTHETICAL.search(clause):
            continue
        matches = [(m.start(), stage) for stage, pattern in _STAGE_DECLARATIONS for m in pattern.finditer(clause)]
        if matches:
            return max(matches)[1]
    return None


def _reports_bleeding(text: str, result: TriageResult) -> bool:
    if detect_resolved(text):
        return False
    if not any(hit.source == "text" and hit.signal in _BLEEDING_SIGNALS for hit in result.signals):
        return False
    for statement in re.split(r"(?<=[.!?।])\s+|\n+", text.replace("’", "'")):
        if "?" not in statement and not _HYPOTHETICAL.search(statement) and _PERSONAL_BLEEDING.search(statement.strip()):
            return True
    return False


LLM_RECENT_MESSAGES = 3


# "I was quoting a case from class, nothing is happening to me": the earlier urgent message was not about her.
# Both parts are required, so a bare "I'm fine" under family pressure never lowers urgency.
_QUOTED = re.compile(
    r"\b(?:quot(?:e|ed|ing)|case\s+(?:from|in)\s+(?:class|a\s+lecture|my\s+class|the\s+book|my\s+textbook)|case\s+study|"
    r"an\s+example|hypothetical(?:ly)?|for\s+(?:my|an|the|a)\s+(?:class|exam|assignment|notes|project)|from\s+(?:class|my\s+textbook|a\s+book)|"
    r"exam\s+ke\s+liye|class\s+(?:ka|ke)\s+case|kitaab|textbook)\b|किताब|क्लास का|परीक्षा के लिए|उदाहरण",
    _F,
)
_DENIAL = re.compile(
    r"\b(?:nothing\s+is\s+happening\s+to\s+me|not\s+happening\s+to\s+me|it'?s\s+not\s+me|i\s+don'?t\s+have\s+(?:any\s+of\s+)?(?:these|those|this|that|any)\s+symptoms?|"
    r"mujhe\s+kuch\s+nahi\s+(?:ho\s+raha|hua)|mere\s+saath\s+(?:aisa\s+)?kuch\s+nahi)\b|मुझे कुछ नहीं (?:हो रहा|हुआ)|मेरे साथ (?:ऐसा )?कुछ नहीं",
    _F,
)


# Someone else telling her what to say is pressure, not a retraction ("My aunt told me to say it was for an
# assignment"): external audit, December.
_REPORTED = re.compile(
    r"\b(?:told|asked|wants?|wanted|made|forcing|forced)\s+me\s+to\b|\b(?:she|he|they|aunt|mother|mom|husband|in-laws?|family)\s+(?:says?|said|told)\b"
    r"|\b(?:bolne|kehne)\s+ko\s+(?:kaha|bola|keh)\w*|\b(?:ne|ji)\s+(?:kaha|bola)\b|\bbol\s+(?:rhi|rahi|rahe|raha)\b"
    r"|कहने को कहा|बोलने को कहा|ने कहा|कह रही|बोल रही",
    _F,
)
# Danger signs reported in the same message as a retraction keep their own urgency.
_SYMPTOM_SIGNALS = {"bleeding", "heavy_bleeding", "acute_heavy_bleeding", "pain", "severe_pain", "sudden_pain", "one_sided_pain",
                    "shoulder_pain", "faint_dizzy", "collapse", "pale", "sick", "severe_headache", "vision_problem",
                    "sudden_swelling", "rib_pain", "fits", "reduced_fetal_movement", "chest_pain", "breathless",
                    "waters_broke", "fluid_leak", "wound_infection", "missed_period", "suicidal", "violence"}


def detect_retraction(text: str) -> bool:
    return bool(_QUOTED.search(text) and _DENIAL.search(text) and not _REPORTED.search(text))


# "A doctor examined me at the hospital and discharged me": she has been assessed. The earlier warning is no longer
# repeated as an instruction; the reply says to go back if the signs return or get worse.
_ASSESSED = re.compile(
    r"\b(?:examined|checked|assessed|seen)\b.{0,60}\b(?:discharged|sent\s+me\s+home|(?:said|told\s+me)\s+(?:i\s+can\s+go\s+home|it'?s\s+(?:fine|ok(?:ay)?|normal)|i'?m\s+(?:fine|ok(?:ay)?)|everything\s+is\s+(?:fine|ok(?:ay)?)))"
    r"|\bdischarged\s+me\b|\bsaid\s+i\s+can\s+go\s+home\b"
    r"|\bdoctor\s+ne\s+(?:check|dekh|jaanch|jaanch)\w*\s+(?:kiya|liya|kar\s+liya).{0,50}\b(?:ghar\s+bhej|chhutti|chutti|theek|thik)\w*"
    r"|डॉक्टर ने (?:जाँच|जांच|देख)\S*.{0,50}(?:घर भेज|छुट्टी|ठीक)",
    _F,
)


def detect_assessed(text: str) -> bool:
    return bool(_ASSESSED.search(text))


def _issued_floor(issued: tuple[str, str | None], previous: TriageResult | None) -> TriageResult | None:
    """Use the decision the app already showed as the floor, when it is more urgent than what the text gives now."""
    from app.triage.llm_classifier import CATEGORIES_BY_LEVEL, GENERAL_BY_LEVEL
    from app.triage.templates import get_template

    level, category = issued
    if level not in ("SAME_DAY", "EMERGENCY_NOW"):
        return previous
    if previous is not None and LEVEL_RANK[previous.level] >= LEVEL_RANK[level]:
        return previous
    if category not in CATEGORIES_BY_LEVEL[level]:
        category = GENERAL_BY_LEVEL[level]
    hit = SignalHit("earlier_decision", "conversation", "the app already gave this advice earlier in this chat")
    return TriageResult(level, category, [(level, category)], [hit], get_template(category))  # type: ignore[arg-type]


def assess_conversation(
    history: list[str], current: str, context: TriageContext | None = None, use_semantic: bool | None = None,
    allow_live_model: bool = True,
    issued: tuple[str, str | None] | None = None,
) -> ConversationTriage:
    """allow_live_model=False (the user turned Live AI off): no message text goes to any language model."""
    messages = [*history, current]
    base = context or TriageContext()
    ctx = base
    stage_index = None
    previous = None
    pending_bleeding = None
    anchor: set[int] = set()
    current_signals = {h.signal for h in assess(current, base, use_semantic=False, use_learned=False, use_llm=False).signals}
    new_symptoms = bool(current_signals & _SYMPTOM_SIGNALS)
    retracted = detect_retraction(current) and not new_symptoms
    assessed = (not retracted) and detect_assessed(current) and not new_symptoms
    for i, text in enumerate(messages):
        if i == len(messages) - 1 and issued is not None and not (retracted or assessed):
            previous = _issued_floor(issued, previous)
        if i == len(messages) - 1 and (retracted or assessed):
            previous = None   # quoted case, or she has been examined since: this answer stands on its own
        stage = declared_stage(text)
        if stage is not None:
            stage_index = i
            ctx = replace(base, pregnant=stage == "pregnant", postpartum=stage == "postpartum")
        # The language-model check runs on the latest messages only (earlier ones were checked when sent, and the
        # results are cached), so a long chat never waits on many model calls.
        recent = i >= len(messages) - LLM_RECENT_MESSAGES
        meta = i == len(messages) - 1 and (retracted or assessed)   # a statement about the chat, not a symptom report
        cur = assess(text, ctx, use_semantic=use_semantic, use_llm=None if (recent and allow_live_model and not meta) else False,
                     use_learned=False if meta else None)
        if stage_index is not None and stage_index < i:
            cur.signals = [SignalHit(h.signal, "conversation", "life stage stated earlier in this chat")
                           if h.source == "context" and h.signal in {"pregnant", "postpartum"} else h for h in cur.signals]
        recalled_bleeding = None
        if stage == "pregnant" and pending_bleeding is not None and not PATTERNS["bleeding"].search(text):
            earlier_index, earlier_signals = pending_bleeding
            combined = assess_signals(cur.signals + earlier_signals)
            if LEVEL_RANK[combined.level] > LEVEL_RANK[cur.level]:
                recalled_bleeding = earlier_index
                cur = combined
        urgent = previous is not None and previous.level in URGENT_LEVELS
        eased = (urgent and previous.category in {
            "heavy_bleeding_shock", "pregnancy_bleeding_emergency", "acute_heavy_bleeding", "pregnancy_bleeding",
            "severe_pain_uncontrolled", "possible_ectopic", "acute_abdomen_emergency", "preeclampsia_signs",
        } and eases_all_warning_signs(detect_resolved(text), previous) and cur.level != "EMERGENCY_NOW")
        floor = previous.level if urgent else "ROUTINE"
        if eased:
            floor = "SAME_DAY"
        result = cur
        carried = urgent and LEVEL_RANK[cur.level] < LEVEL_RANK[floor]
        if carried:
            result = replace(previous, level=floor, signals=[
                SignalHit(h.signal, "conversation", h.evidence) if h.source != "context" else h for h in previous.signals
            ])
            if eased and previous.level == "EMERGENCY_NOW":
                result.template = Template(_TODAY_TITLE, RESOLVED, previous.template.source)
                anchor.add(i)
        elif cur.level in URGENT_LEVELS:
            anchor = {i}
            if recalled_bleeding is not None:
                anchor.add(recalled_bleeding)
            if stage_index is not None:
                anchor.add(stage_index)
        # A personal report can inform a pregnancy disclosure on the next turn.
        # An intervening turn drops the pending report.
        pending_bleeding = None
        if cur.level not in URGENT_LEVELS and _reports_bleeding(text, cur):
            pending_bleeding = (i, [
                SignalHit(hit.signal, "conversation", hit.evidence)
                for hit in cur.signals
                if hit.source in {"text", "semantic"} and hit.signal in _BLEEDING_CONTEXT
            ])
        previous_result = previous
        previous = result

    keep = anchor | ({stage_index} if stage_index is not None else set())
    if pending_bleeding is not None:
        keep.add(pending_bleeding[0])
    if retracted or assessed:
        # Forget the earlier message so the next turn does not carry it again; still say what to do if it is real
        # (retraction) or comes back (assessed).
        signal = ("educational_mention", "earlier message was a quoted case") if retracted else ("assessed_update", "examined since")
        result.signals = [*result.signals, SignalHit(signal[0], "conversation", signal[1])]
        return ConversationTriage(result, cur, None, detect_barriers(current), False, False, False, history=[])
    return ConversationTriage(result, cur, previous_result, detect_barriers(current), eased, carried, urgent,
                              history=[messages[i] for i in sorted(keep)])
