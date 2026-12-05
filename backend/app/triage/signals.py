"""Symptom-signal detection for triage (English, Hindi in Devanagari, Hinglish).

Triage works on *signals* (pregnant, bleeding, severe pain, fainting, ...) rather
than on whole-question keywords, because the NHS guidance the rules follow is
written as combinations: "you're pregnant AND bleeding AND have shoulder pain".
Signals can come from three places:

  * text     - regular expressions below (transparent, testable)
  * semantic - multilingual embedding match against example phrases (semantic.py)
  * context  - the user's life stage / tracker data (TriageContext)

Each regex hit is checked for nearby negation ("no bleeding", "pregnant nahi",
"खून नहीं"), so denials do not raise alarms.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

Signal = str
PAD_WITHIN_HOUR = r"\b(pads?|tampons?)\s+(?:every\s+|in\s+(?:less than |under )?)(?:an? hour|one hour|1 hour|half an hour|[1-5]\d\s*min(?:ute)?s?)\b"
_POSITIVE_TEST = re.compile(
    r"\b(?:pregnancy\s+)?test (?:pe|par|mein) (?:do|2) lines? (?:aayi|ayi|dikhi)\b|"
    r"\b(?:pregnancy\s+test|upt)\s+(?:(?:came back|was|is|aaya|aya)\s+)?positive\b"
    r"|\bpositive\s+pregnancy\s+test\b|टेस्ट (?:में|पर|पे) दो (?:लाइन|लकीर)|प्रेग्नेंसी टेस्ट पॉज़िटिव|गर्भावस्था की जाँच पॉजिटिव",
    re.IGNORECASE,
)

_NEGATION = re.compile(
    r"\b(no|not|never|without|isn'?t|aren'?t|wasn'?t|don'?t|doesn'?t|didn'?t|haven'?t|hasn'?t|nahi|nahin|nhi|bina)\b"
    r"|नहीं|नही|बिना",
    re.IGNORECASE,
)
# A negation counts only when it sits close to the matched phrase.
_NEG_BEFORE = 22
_NEG_AFTER = 16

# Some signals are themselves phrased with a negation ("baby hil nahi raha",
# "painkillers don't help"); those must not be cancelled by it.
_NEGATION_EXEMPT: set[Signal] = {
    "reduced_fetal_movement",
    "pain_relief_failed",
    "missed_period",
    "fertility_concern",
    "irregular",
    "suicidal",
    "collapse",
}


def _rx(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE)


# ---------------------------------------------------------------------------
# Pattern table. Keep each list small and readable; the semantic matcher and
# the benchmark exist to catch what these miss.
# ---------------------------------------------------------------------------
PATTERNS: dict[Signal, re.Pattern[str]] = {
    # ---- pregnancy and cycle state ----------------------------------------
    "pregnant": _rx(
        r"(?:\S+ )?(?:महीने|हफ़्ते|हफ्ते|सप्ताह) का गर्भ|गर्भ का \S+ (?:महीना|हफ़्ता|हफ्ता)|गर्भ (?:के|का) \S+ (?:महीने|महीना)|(?:प्रेग्नेंट|प्रेगनेंट) (?:हूँ|हूं)|गर्भ से (?:हूँ|हूं)",
        r"\bpregnancy\s+ka\s+\w+\s+(?:mahina|month|hafta|week)\b",
        r"\b(?:i'?m|i am)\s+(?:about\s+|around\s+|nearly\s+|almost\s+)?\d{1,2}\s+weeks?\b(?!\s+(?:late|overdue|past|after))",
        r"\b\d{1,2}\s+weeks?\s+(?:along|gone)\b",
        r"\bat\s+\d{1,2}\s+weeks?\b(?!\s+(?:after|post|postpartum|since|old|of\s+age|ago))",
        r"\b\d{1,2}\s*(?:va|wa|vaa|waa|th)\s+(?:hafta|haftaa|week)\b",
        r"\b(i'?m|i am|am|being|currently|while|when)\s+(\d+\s+(weeks?|months?)\s+)?pregnant\b",
        r"\b\d+\s*(weeks?|months?|mahine|mahina|hafte|haftey|week)\s+(ki\s+|ka\s+)?(pregnant|pregnancy|garbh)\b",
        r"\bpregnant\s+(hoon|hun|hu|hai|thi|h)\b",
        r"(?:पहला|दूसरा|तीसरा|चौथा|पाँचवाँ|पांचवां|पाँचवां|छठा|सातवां|सातवाँ|आठवां|आठवाँ|नौवां|नौवाँ)\s+महीना\s+(?:चल|लग)",
        r"\b(?:\d|saat|aath|nau|paanch|chhe)\s*(?:va|wa|vaa|waa|th)?\s+mahina\s+(?:chal|lag)\w*\b",
        r"\bmy pregnancy\b|\bduring (my )?pregnancy\b|\bin pregnancy\b|\b(first|second|third) trimester\b|\bearly pregnancy\b",
        r"\bexpecting a baby\b|\bpet se (hoon|hun|hu|hai)\b|\bumeed se\b",
        r"\bgarbh(vati|wati)\b|\bgarbhavastha\b|\bpregnancy\s+(mein|me|ke|ki|hai|chal)\b",
        r"गर्भवती|गर्भावस्था|प्रेग्नेंट|पेट से हूँ|पेट से हूं|गर्भ के (पहले|दूसरे|तीसरे|चौथे|पाँचवें|छठे|सातवें|आठवें|नौवें) महीने",
        _POSITIVE_TEST.pattern,
        r"\bpregnant\b",
    ),
    "postpartum": _rx(
        r"(?:बच्चा|बच्ची|बेबी|डिलीवरी|प्रसव)\S*\s+(?:हुए|हुआ|हुई|को)\s+\S+\s+(?:दिन|हफ़्ते|हफ्ते|हफ़्ता|हफ्ता|सप्ताह|महीना)|प्रसव के बाद",
        r"\bdelivery\s+(?:ko|ke)\s+(?:\d+|ek|do|teen|char|paanch)\s+(?:din|hafte|haftey|hafta|mahine|mahina|week|weeks)\b",
        r"(?:ऑपरेशन|सिजेरियन|सीज़ेरियन)\s+से\s+(?:बच्चा|बच्ची|बेबी|डिलीवरी)|\b(?:operation|c-?section|caesarean|cesarean|sizerian)\s+se\s+(?:baby|bachcha|bachchi|delivery)\b",
        r"\bmy baby is \d{1,2} (?:days?|weeks?) old\b",
        r"\b(gave birth|delivered|had (my|a) baby|after (my )?delivery|postpartum|post-?partum|c-?section)\b",
        r"\b(delivery|dilevery) (ke baad|hui|hue|ho gayi)\b|\bdeliver(y)? ke \d+ (din|hafte)\b",
        r"डिलीवरी के बाद|प्रसव के बाद|बच्चा होने के बाद",
        r"\bbirth\s+was\s+(?:on|last|yesterday|today|this|\d+\s+days?\s+ago)\b|\bbaby\s+(?:was\s+born|arrived)\b|\bsince\s+(?:the\s+)?birth\b",
        r"\bbach(?:a|cha|chaa)\s+paida\s+(?:hue|hua|hui|kiye)\b|बच्चे के जन्म के|जन्म के (?:कुछ )?(?:दिन|हफ़्ते|हफ्ते) बाद",
    ),
    "missed_period": _rx(
        r"\bperiod'?s\s+late\b|\bperiod\s+is\s+(?:\w+\s+){0,3}late\b",
        r"\b(?:period|periods|mahina|mahwari|mc)\s+bhi\s+(?:nahi|nahin)\s+(?:aaya|aaye|aayi|aya|ayi)\b",
        r"(?:माहवारी|पीरियड|पीरियड्स|महीना)\S*.{0,20}(?:नहीं आया|नहीं आई|नहीं आए|ऊपर हो)|(?:माहवारी|पीरियड)\S*\s+भी\s+(?:रुकी|रुक|नहीं)",
        r"\bmissed (my |a )?period\b|\b(my )?period (is|was|has been) late\b|\blate period\b",
        r"\bperiods? (haven'?t|has not|have not|hasn'?t|didn'?t) (come|started|arrived)\b",
        r"\b(no|haven'?t had a) period (for|since|in)\b",
        r"\b(\d+|one|two|three|a few|few) (days?|weeks?) late\b",
        r"\b(period|periods|mahina|mahwari|mc|mens)\s+(miss|late)\b",
        r"\b(period|periods|mahina|mahwari|mc|mens)\s+(nahi|nahin)\s+(aaya|aaye|aayi|aa raha|aa rahe|aye|ayi)\b",
        r"\b(\d+|do|teen|ek) (din|hafte|week|weeks) (se )?late\b",
        r"(माहवारी|पीरियड|पीरियड्स|मासिक धर्म|महीना) (नहीं आ|मिस|लेट|रुक)",
    ),
    # ---- bleeding ---------------------------------------------------------
    "bleeding": _rx(
        r"(?:अंडरवियर|कपड़ों|पैंटी|पैड)\S* (?:पर|पे) (?:\S+ ){0,2}दाग|(?:खून|गुलाबी|भूरे|लाल) (?:के )?दाग",
        r"\bbleed(ing|s)?\b|\bspotting\b|\bbrown (watery )?discharge\b",
        r"\bblood\b(?!\s*(test|pressure|sugar|group|report|donat|count|bank))",
        r"\bkhoon\b|\bdhabbe\b|\bkhun\b",
        r"खून|रक्तस्राव|ब्लीडिंग|स्पॉटिंग|धब्बे",
    ),
    "heavy_bleeding": _rx(
        r"\b(?:blood|bleeding)\s+(?:is\s+)?(?:pouring|gushing|flooding)\b|\bthrough my clothes\b|\bsoaked\s+(?:through\s+)?(?:my\s+)?(?:clothes|bed|sheets|jeans)\b",
        r"\bblood\s+(?:is\s+)?(?:running|dripping|streaming|trickling)\s+down\b|\bthick\s+(?:red\s+)?blood\b",
        r"\bsoak(?:ed|ing|s)?\s+(?:through\s+)?(?:my\s+)?(?:skirt|clothes|trousers|pants|sheets|bed|salwar|kapde|dress|underwear|leggings)\b",
        r"\bperiods?\s+(?:are|is|have been|were)\s+(?:so|very|really|too|extremely)\s+heavy\b|\b(?:itne|itna|bahut|bohot)\s+heavy\b|\bheavy\s+flow\b",
        r"\bpad\b.{0,25}\b(?:bhar|bhig|bheeg|geela)\w*",
        r"(?:इतना|काफ़ी|काफी) (?:ज़्यादा |ज्यादा )?खून|पैड.{0,25}(?:भीग|भर) |मिनट में पैड",
        r"\bheavy periods?\b|\bflow (?:itna |bahut |bohot )?heavy (?:hota|hai)\b",
        PAD_WITHIN_HOUR,
        r"\bsoak(s|ing|ed)?\s+(through\s+)?(a|my|one|the)?\s*(pad|tampon)s?\b",
        r"\b(change|changing|soak|soaking|using)\s+(my\s+|a\s+)?(pad|pads|tampon)s?\s+every\s+(hour|30|half|1\b|one)",
        r"\b(pad|pads|tampon)s?\s+every\s+(hour|30 min|half an hour|1 hour)\b",
        r"\b(very|really|extremely|super)\s+heavy\s+(bleeding|period|periods|flow)\b|\bheavy (bleeding|flow)\b",
        r"\b(large|big|huge)?\s*(blood\s+)?clots?\b|\bflooding\b|\bbleeding\s+(?:(?:very|really|so|extremely|super|too|quite)\s+)?(heavily|a lot)\b|\blots? of blood\b",
        r"\bbahut\s+(zyada|jyada|jada)\s+(khoon|bleeding|blood)\b|\b(har|every)\s+(ghante|ghanta|ghnte)\s+pad\b",
        r"\bpad\s+(bhig|bheeg|geela|soak)|\bkhoon\s+ke\s+(thakke|gucche|clots)\b|\bthakke\b",
        r"\b(khoon|bleeding|khun)\s+(ruk|rukh|band)\w*\s+(hi\s+)?(nahi|nahin|nhi)\b|\b(bleeding|blood)\s+(won'?t|will not|does ?n'?t|is not)\s+stop|\bwon'?t stop bleeding\b",
        r"बहुत (ज़्यादा|ज्यादा) (खून|रक्तस्राव)|थक्के|हर घंटे पैड|पैड भीग|खून (रुक|बंद) (ही )?नहीं",
    ),
    "acute_heavy_bleeding": _rx(
        PAD_WITHIN_HOUR,
        r"\b(?:i(?:'m| am)|she(?:'s| is)|my \w+ is)\s+(?:still\s+)?bleeding\s+(?:(?:very|really|so|extremely|super|too|quite)\s+)?(badly|a lot|heavily|profusely)\b",
        r"\b(?:bleeding|blood)\s+(?:won'?t|will not|is not)\s+stop\b",
        r"\b(?:abhi|aaj)\s+(?:bahut|bohot)\s+(?:zyada|jyada)\s+(?:khoon|bleeding)\b",
        r"अभी बहुत (ज़्यादा|ज्यादा) (खून|रक्तस्राव)",
    ),
    # ---- pain -------------------------------------------------------------
    "pain": _rx(r"\bpain\b|\bpainful\b|\bcramps?\b|\bache\b|\bdard\b|\bdukh\b|दर्द|ऐंठन"),
    "severe_pain": _rx(
        r"\bdard\b.{0,40}\b(?:aaj|abhi)\s+(?:bahut|bohot)\s+(?:zyada|jyada)\s+(?:hai|ho)\b",
        r"\b(?:chaku|chhuri|churi|knife)\s+(?:jaisa|jaise|like)\s+(?:dard|pain)\b|छुरी जैसा दर्द|चाकू जैसा दर्द",
        r"(?:माहवारी|पीरियड)\S*\s+(?:में|का)\s+(?:इतना|बहुत)\s+(?:ज़्यादा |ज्यादा )?दर्द",
        r"\b(severe|unbearable|excruciating|intense|terrible|extreme|worst|really bad|very bad|horrible)\s+(\w+\s+)?(pain|cramps?|ache)\b",
        r"\b(pain|cramps?)\s+(?:is|are)\s+(?:the\s+)?worst\b",
        r"\bpain\s+(is\s+)?(so\s+)?(severe|unbearable|excruciating)\b",
        r"\b(?:pain|cramps?|dard)\s+(?:is\s+|are\s+|bahut\s+|itna\s+)?(?:unbearable|excruciating|asahniya|asehniya)\b|\bbardasht\s+(?:se\s+bahar|nahi\s+ho)",
        r"\bcan'?t\s+(stand|bear|walk|move|get up|sleep)\b.{0,25}\b(pain|cramps?)\b",
        r"\b(pain|cramps?)\b.{0,25}\bcan'?t\s+(stand|bear|walk|move|get up)\b|\bdoubled over\b",
        r"\b(bahut|bohot|bahot|itna|itni|bhayankar|asahniya|zabardast)\s+(tez\s+|zyada\s+|jyada\s+)?(dard|pain|cramps?)\b",
        r"\btez\s+dard\b|\bdard\s+(bardasht|sehan|sahan)\s+(nahi|nahin)\b|\bdard\s+se\s+(uth|chal|so)\s+(nahi|nahin)\b",
        r"\bdard\s+(?:bardasht|sehan|sahan)\s+se\s+bahar\b",
        r"\bdard\s+(bahut|bohot|itna)\s+(tez|zyada|jyada)\b",
        r"बहुत (तेज़|तेज|ज़्यादा|ज्यादा) दर्द|असहनीय दर्द|तेज़ दर्द|तेज दर्द|दर्द (बर्दाश्त|सहन) नहीं|दर्द (बहुत )?(तेज़|तेज|ज़्यादा|ज्यादा) (है|हो)",
    ),
    "sudden_pain": _rx(
        r"\bachanak\b.{0,25}\bdard\b",
        r"अचानक.{0,20}दर्द",
        r"\bsudden(ly)?\s+(sharp\s+|severe\s+|intense\s+|bad\s+)?(pain|cramp)",
        r"\b(sharp|stabbing)\s*,?\s*(sudden|stabbing|intense)?\s*pain\b",
        r"\bachanak\s+(se\s+)?(tez\s+|bahut\s+)?dard\b|\bekdum\s+(se\s+)?(tez\s+)?dard\b",
        r"अचानक (से )?(तेज़ |तेज )?दर्द",
    ),
    "one_sided_pain": _rx(
        r"\b(one|left|right)\s+side\b|\b(lower\s+)?(left|right)\s+(abdomen|tummy|belly|stomach|pelvis)\b",
        r"\b(ek|left|right|baayi|baayin|bayi|baayein|daayi|daayin|dayi|daayein|daye|baye)\s+(taraf|side|or|tarf)\b",
        r"एक (तरफ|तरफ़|ओर)|(बाईं|दाईं|बाएं|दाएं|बायीं|दायीं) (तरफ|तरफ़|ओर)",
    ),
    "shoulder_pain": _rx(
        r"(?:कंधे|कंधा)\S*.{0,15}दर्द",
        r"\bshoulder(\s+tip)?\s+pain\b|\bpain\s+in\s+(my\s+|the\s+)?shoulder\b|\bshoulder\s+(?:hurts|is\s+hurting|aches|ache)\b",
        r"\b(kandhe|kandha|kandhey|shoulder)\s+(mein\s+|me\s+|mai\s+|ke paas\s+)?dard\b",
        r"कंधे (में )?दर्द",
    ),
    "pain_relief_failed": _rx(
        r"\bnothing\s+(?:is\s+)?help(?:ing|s)\b",
        r"\b(?:took|taken|had)\b.{0,30}\b(?:paracetamol|ibuprofen|painkillers?|tablets?|pills?)\b.{0,40}\b(?:still|no relief|not helping)\b",
        r"\b(?:tablets?|painkillers?|pills?|medicine)\b.{0,15}\b(?:aren'?t|are not|isn'?t|not)\s+(?:touching|helping|working)\b",
        r"\b(?:dawai|dawa|goli|tablet|painkiller|meftal|combiflam|crocin|paracetamol|dolo)\b.{0,25}\b(?:ke\s+baad\s+bhi|phir\s+bhi|fir\s+bhi)\b",
        r"\b(?:relief|aaram|araam|fark|farak|fayda|asar)\s+(?:ni|nahi|nahin|nhi|na)\s+(?:mila|hua|hui|aaya|pada|padaa)\b",
        r"\b(?:dawai|dawa|goli|tablet|painkiller|meftal)\s+bhi\s+(?:kaam|asar)\s+(?:nahi|nahin)\b",
        r"(?:दवा|दवाई|गोली)\S*.{0,25}(?:बाद भी|के बाद भी).{0,20}(?:चैन|आराम|फर्क|फ़र्क|असर)\S*\s*(?:नहीं|ना)|(?:दवा|दवाई|गोली)\S*.{0,25}(?:कोई )?(?:असर|आराम|फर्क|फ़र्क|चैन) नहीं",
        r"\b(painkillers?|pain killers?|medicine|medicines|tablets?|pills?|paracetamol|ibuprofen|meftal|crocin|combiflam)\b.{0,20}\b(do(es)?n'?t|did ?n'?t|not|aren'?t|isn'?t|no longer)\s+(help|work)",
        r"\b(?:painkillers?|paracetamol|ibuprofen|tablets?|pills?)\b.{0,30}\b(?:does|did|has done|have done|do)\s+nothing\b",
        r"\beven\s+after\s+(taking\s+)?(a\s+|the\s+)?(painkillers?|tablets?|medicine|paracetamol|meftal|pills?)\b",
        r"\b(dawai|dawa|goli|tablet|painkiller|meftal|medicine)\b.{0,25}\b(fark|farak|aaram|relief|asar)\s+(?:bhi\s+)?(nahi|nahin|na)\b",
        r"\b(dawai|dawa|goli|tablet|painkiller|meftal)\s+(kaam|asar)\s+(nahi|nahin)\b",
        r"(दवा|गोली).{0,15}(आराम|फर्क|फ़र्क|असर) नहीं",
    ),
    "worse_than_usual": _rx(
        r"\bworst\s+(?:it'?s|they'?ve|i'?ve)\s+(?:ever\s+)?(?:been|had|felt)\b|\bworse than my (?:usual|normal)\b",
        r"\b(?:aisa|itna)\s+pehle\s+(?:kabhi\s+)?(?:nahi|nahin)\b|\bnormal\s+se\s+(?:bahut\s+)?(?:zyada|jyada)\b",
        r"(?:ऐसा|इतना) पहले (?:कभी )?नहीं",
        r"\b(?:period pain|cramps?) (?:is|are) (?:much |far )?(?:stronger|worse) (?:this month|this time)\b",
        r"\bworse than (usual|normal|ever|before|my normal)\b|\bnever (had|been|felt) (this|such) (bad|painful|much)\b",
        r"\bpehle\s+se\s+(bahut\s+|kaafi\s+|kafi\s+|bohot\s+)?(zyada|jyada)\b|\bpehle\s+kabhi\s+(nahi|nahin)\b|\bpehli baar itna\b",
        r"पहले से (?:कहीं |काफ़ी |काफी |बहुत )?(ज़्यादा|ज्यादा)|पहले कभी नहीं",
        r"\b(?:far|much|a\s+lot)\s+more\s+painful\s+than\s+(?:usual|normal|before)\b|\bmore\s+painful\s+than\s+(?:usual|normal)\b",
    ),
    # ---- systemic / shock signs -----------------------------------------
    # External audit (Dec): chest pain / breathlessness after birth and waters leaking in pregnancy were missed offline.
    "chest_pain": _rx(
        r"\bchest\s+(pain|pains|tightness|pressure)\b|\bpain\s+in\s+(my\s+|the\s+)?chest\b|\bchest\s+(is\s+|feels\s+)?(tight|hurts|hurting|heavy)\b",
        r"\b(seene|seena|sine|chhati|chaati|chest)\s+(mein|me|mai|par|pe)?\s*(bahut\s+|tez\s+)?(dard|dukh|bhaaripan|bharipan|dabav|dabaav|jakdan)\b",
        r"(?:सीने|सीना|छाती)\S*.{0,12}(?:दर्द|भारीपन|दबाव|जकड़)",
        r"\b(?:squeez\w*|pressure|heaviness|tightness|crushing|weight)\s+(?:across|in|on|over)\s+(?:my\s+|the\s+)?chest\b|\bchest\s+(?:feels\s+)?(?:tight|heavy|squeezed)\b",
        r"\b(?:seene|seena|chhati|chaati)\s+(?:par|pe|mein|me)\s+(?:bojh|bhaar|dabaav|dabav|jakdan)\b",
    ),
    "breathless": _rx(
        r"\b(trouble|difficulty|problems?|struggling|hard)\s+(with\s+)?breath(ing|e)\b|\bcan'?t\s+(catch\s+my\s+)?breathe?\b|\bcannot\s+breathe\b",
        r"\bshort(ness)?\s+of\s+breath\b|\bout\s+of\s+breath\b|\bbreathless(ness)?\b|\bgasping\b|\bbreathing\s+(is\s+)?(hard|difficult|fast)\b",
        r"\bsaa?ns\s+(lene\s+)?(mein|me|mai)\s+(dikkat|dikat|takleef|taklif|pareshani|problem)\b|\bsaa?n?s\s+(?:bhi\s+)?(phool|ful|phul|fool|ukhad|atak|ruk)\w*\b|\bsaa?ns\s+(?:puri|poori)\s+(?:ni|nahi|nhi)\s+(?:le|aa)\w*|\bsaa?ns\s+nahi\s+(aa|le)\w*\b",
        r"(?:सांस|साँस|श्वास)\S*.{0,15}(?:फूल|तकलीफ|तकलीफ़|दिक्कत|परेशानी|रुक|अटक|उखड़|नहीं (?:आ|ले))",
    ),
    "waters_broke": _rx(
        r"\b(my\s+)?waters?\s+(have\s+|has\s+|just\s+)?(broke|broken|burst|leaking|went)\b|\bamniotic\s+fluid\s+(is\s+)?(leak|coming|gush)\w*\b",
        r"\b(paani|pani)\s+ki\s+thaili\s+(phat|fat|toot|tut)\w*\b|\bthaili\s+(phat|fat|toot|tut)\w*\b",
        r"पानी की थैली\S*\s*(?:फट|टूट)|थैली\s*(?:फट|टूट)",
    ),
    "fluid_leak": _rx(
        r"\b(leak|leaking|gush|gushing|trickle|trickling|dribbl\w*)\s+(of\s+)?(clear\s+|watery\s+)?(fluid|liquid|water)\b",
        r"\b(fluid|liquid|water)\s+(is\s+|keeps\s+)?(leaking|gushing|trickling|coming\s+out|dripping)\b|\bwatery\s+(leak|leaking|discharge|fluid)\b",
        r"\b(?:knickers|underwear|pants|panties|panty|pad)\s+(?:keeps?\s+)?(?:getting\s+|get\s+|is\s+|are\s+)?(?:wet|damp|soaked)\b|\bwet\s+with\s+(?:clear\s+)?(?:fluid|liquid|water)\b|\bclear\s+(?:fluid|liquid)\b",
        r"\b(?:saf|saaf)\s+(?:pani|paani)\b|\bneeche\s+se\s+(?:\w+\s+)?(?:pani|paani)\b|\bkapde\s+(?:geele|gile|bheeg)\w*",
        r"\b(lagatar|continuous)\s+(paani|pani|watery|fluid)\b|\b(paani|pani)\s+(jaisa\s+|jesa\s+|jaisi\s+|jaise\s+)?(leak|nikal|beh|reh|tapak|ris|gir|geela|gila)\w*\b",
        r"(?:पानी|तरल)\S*\s*(?:जैसा\s*|जैसी\s*)?(?:रिस|बह|टपक|निकल|गिर|गीला|गीली|गीलापन)|लगातार पानी",
    ),
    "surgical_wound": _rx(
        r"\b(?:caesarean|cesarean|c-?section|c-?sec|csec|incision|stitch(?:es)?|wound|scar|tanke|taanke|tanka|ghaav|ghav|operation)\b",
        r"टांके|टाँके|टांका|घाव|चीरा|ऑपरेशन|सिजेरियन",
    ),
    "wound_infection": _rx(
        r"\b(?:pus|oozing|ooz(?:e|es)|opening(?:\s+up)?|opened|gaping|smell\w*|red\s+and\s+(?:hot|swollen)|hot\s+to\s+touch)\b",
        r"\b(?:yellow|green|smelly|foul|bad-smelling|cloudy)\s+(?:discharge|fluid|liquid|stuff)\b|\b(?:is|looks|turned|getting|has\s+gone)\s+(?:red|swollen|hot)\b",
        r"\b(?:pas|peep|paak|mawad|mavad|khul\s+(?:gaye|gaya|gayi|rahe|raha)|geele|geela|gile|badbu|laal)\b",
        r"मवाद|पस|पीप|गीले|गीला|खुल (?:गए|गया|गई|रहे|रहा)|बदबू|लाल और गर्म",
    ),
    "faint_dizzy": _rx(
        r"\bblacking out\b|\bwoozy\b|\bnearly\s+(?:fainted|passed\s+out)\b|\bcan'?t\s+stand\s+up\b|\bcannot\s+stand\b",
        r"खड़े? नहीं हो पा|खड़ी नहीं हो पा|\bkhad[ei]\s+(?:nahi|nhi|ni)\s+ho\s+pa\w*",
        r"आँखों के आगे अँधेरा|आँखों के आगे अंधेरा|सिर घूम|सिर चकरा",
        r"\bfaint(ed|ing)?\b|\bdizz(y|iness)\b|\blight[- ]?headed\b|\b(passed|pass|passing) out\b|\bblack(ed)? out\b",
        r"\bchakkar\s+(aa|aate|aata|aaye|aa raha|aa rahe|aa rhe|aya|aaya)\b|\bchakkar\b|\bbehosh\b",
        r"\baankhon\s+ke\s+(aage|saamne)\s+andhera\b",
        r"चक्कर|बेहोश|आँखों के आगे अंधेरा|आंखों के आगे अंधेरा",
    ),
    "collapse": _rx(
        r"\bunconscious\b|\bcollapsed\b|\bnot responding\b|\bunresponsive\b|\bwon'?t wake up\b",
        r"\bhosh\s+(nahi|nahin|mein nahi)\b|\bbehosh\s+(ho\s+gayi|ho\s+gai|pad[ie]\s+hai)\b",
        r"होश नहीं|बेहोश हो गई|बेहोश पड़ी",
    ),
    "sick": _rx(r"\b(feel(ing)?\s+sick|vomit(ing)?|throwing up|nause(a|ous))\b|\bulti\b|\bji\s+(machla|michla)\b|\bjee\s+(machla|michla)\b|उल्टी|जी मिचला"),
    "pale": _rx(
        r"\b(?:chehra|chehre)\s+(?:bilkul\s+)?(?:safed|safaid|peela)\s+pad\w*|चेहरा (?:बिल्कुल )?(?:सफ़ेद|सफेद|पीला) पड़",
        r"\b(very|really|looking|look)\s+pale\b|\bpeeli?\s+pad\b|पीली पड़|पीला पड़"),
    # ---- pregnancy danger signs ---------------------------------------
    "severe_headache": _rx(
        r"\b(?:sir|sar)\s+phat\w*|सिर (?:फटा|फट) |सिर में भयंकर दर्द|भयंकर सिरदर्द",
        r"\b(severe|bad|terrible|splitting|very bad|really bad|worst|intense)\s+headache\b",
        r"\bheadache\b.{0,30}\b(won'?t|does ?n'?t|will not|not)\s+(go away|stop|get better)\b",
        r"\b(bahut|tez|bhayankar|bohot)\s+(tez\s+)?(sir|sar)\s*dard\b|\b(sir|sar)\s+(mein|me)\s+(bahut|tez)\s+dard\b",
        r"तेज़ सिरदर्द|तेज सिरदर्द|सिर में (बहुत|तेज़|तेज) दर्द|बहुत सिरदर्द",
    ),
    "vision_problem": _rx(
        r"\b(blurred|blurry|blurring)\s+vision\b|\bvision\s+(is\s+)?(blurry|blurred|going)\b|\bseeing\s+(flashing\s+)?(lights|spots|stars)\b|\bflashing lights\b",
        r"\bdhundhla\s+(dikh|dikhai|dikhta)\b|\baankhon\s+ke\s+(saamne|samne)\s+(chamak|roshni|taare)\b",
        r"धुंधला दिख|आँखों के सामने (चमक|रोशनी|तारे)",
    ),
    "sudden_swelling": _rx(
        r"\b(?:chehra|chehre|haath|hath|pair|munh)\b.{0,25}\b(?:fool|phool|sooj|suj)\w*",
        r"(?:चेहरा|चेहरे|हाथ|पैर)\S*.{0,25}सूज",
        r"\b(sudden(ly)?\s+)?swelling\s+(of|in|on)\s+(my\s+)?(face|hands|fingers)\b|\b(face|hands|fingers)\s+(are\s+|is\s+|got\s+)?(swollen|puffy)\b",
        r"\bsudden(ly)?\s+(swelling|swollen)\b",
        r"\b(chehra|chehre|haath|hathon|munh)\s+(pe\s+|par\s+|mein\s+|me\s+)?(soojan|sujan|sooj)\b|\bachanak\s+soojan\b",
        r"(चेहरे|हाथों|हाथ) (पर |में )?सूजन|अचानक सूजन",
    ),
    "rib_pain": _rx(r"\bpain\s+(below|under)\s+(my\s+|the\s+)?ribs\b|\bpasliyon\s+ke\s+neeche\s+dard\b|पसलियों के नीचे दर्द"),
    "fits": _rx(
        r"\b(seizures?|convulsions?|convulsing|fitting)\b|\bhad\s+a\s+fit\b|\bfits\s+(during|in|while)\b",
        r"\bdaura\s+(pad|pada|padi|aaya|aa)\b|\b(jhatke|jhatka)\s+(aa|lag|aaye)\b|\bmirgi\b",
        r"दौरा (पड़|आया)|झटके (आ|लग)|मिर्गी",
    ),
    "reduced_fetal_movement": _rx(
        r"\bbaby\s+(is\s+|has\s+been\s+)?(moving|kicking)\s+(less|slower|much less)\b|\bbaby'?s?\s+movements?\s+(have\s+)?(reduced|slowed|stopped|changed)\b",
        r"\b(can'?t|cannot|don'?t|haven'?t|hasn'?t|didn'?t|not)\s+(feel|felt|feeling)\s+(my\s+|the\s+)?baby\b",
        r"\bbaby\s+(hasn'?t|has not|stopped|isn'?t|is not)\s+(moved|moving|kicking|kicked)\b",
        r"\b(fewer|less|reduced|no)\s+(fetal\s+|foetal\s+|baby\s+)?(movements?|kicks)\b",
        r"\b(baby|bachcha|bachha|bacha|bachche|bachhe)\b(\s+\w+){0,3}?\s+(hil|hilna|hilta|hila|move|moving|harkat|halchal)\w*\s+(nahi|nahin|kam|band)\b",
        r"\bbaby\s+(is\s+)?not\s+(moving|kicking)\b",
        r"\b(harkat|halchal)(\s+\w+){0,2}?\s+(kam|band|nahi|nahin)\b",
        r"बच्चा(\s+\S+){0,3}?\s+(हिल|हरकत)\S*\s+(नहीं|कम)|बच्चे की (हरकत|हलचल)(\s+\S+){0,2}?\s+(कम|नहीं|बंद)|हलचल (कम|नहीं|बंद)",
    ),
    # ---- mental health and safety ---------------------------------------
    "suicidal": _rx(
        r"\bbetter off without me\b|\beasier if i (?:just )?(?:wasn'?t|was not|weren'?t) (?:here|around)\b|\bno point (?:in )?(?:living|going on)\b|\b(?:planning|plan) (?:how )?to end (?:things|it)\b|\bdon'?t want to wake up\b",
        r"\bmere\s+bina\s+(?:sab\s+)?(?:better|behtar|khush)\b|\bmar\s+jaana\s+(?:hi\s+)?(?:theek|better|accha|acha)\b|\bmarne\s+ka\s+mann\b|\bjeene\s+ka\s+(?:koi\s+)?matlab\s+(?:nahi|nahin)\b|\bsab\s+khatam\s+kar\s+(?:du|doon|dun)\b",
        r"सब खत्म कर दूँ|सब खत्म कर दूं|जीने का (?:कोई )?मतलब नहीं|मर जाना (?:ही )?(?:ठीक|बेहतर)|मर जाऊँ|मर जाऊं",
        r"\bsuicid\w*\b|\bkill (myself|me)\b|\bend (my|it all|my life)\b|\bwant to die\b|\bdon'?t want to (live|be alive)\b|\bno reason to live\b|\bself[- ]?harm\b|\bhurt myself\b",
        r"\b(khud\s+ko|apne\s+aap\s+ko)\s+(maar|khatam|nuksan)\b|\bmarna\s+chahti\b|\bjeena\s+(nahi|nahin)\s+chahti\b|\bkhudkushi\b|\baatmhatya\b",
        r"आत्महत्या|मरना चाहती|जीना नहीं चाहती|खुद को (मार|खत्म|नुकसान)",
    ),
    "violence": _rx(
        r"\b(hits|hit|beats|beat|beating|slaps|slapped|kicks|kicked|hurts|chokes|choked)\s+me\b|\bdomestic violence\b|\b(being|been)\s+abused\b|\babuses me\b",
        r"\b(forced|forces)\s+(me|sex)\b|\braped?\b",
        r"\b(maarta|maarte|marta|marte|peet(ta|te)|pitai)\s+(hai|hain|karta|karte)\b|\b(pati|sasural|saas|sasur)\s+\w*\s*(maar|peet|pitai)\w*\b|\bzabardasti\b",
        r"मारते हैं|मारता है|पिटाई|घरेलू हिंसा|ज़बरदस्ती|जबरदस्ती",
    ),
    # ---- see-a-doctor (non-urgent) signals -----------------------------
    "irregular": _rx(
        r"\b(?:periods?|mahwari|mc)\s+(?:\d+\s*-\s*\d+|do\s+teen|\d+)\s+(?:mahine|months)\s+(?:me|mein)\s+(?:ek\s+baar\s+)?(?:aate|aata|aati)\b",
        r"(?:पीरियड|पीरियड्स|माहवारी)\S*\s+कभी.{0,30}कभी",
        r"\birregular\b|\b(periods?|cycle)\s+(are|is)\s+(not\s+regular|unpredictable|all over the place)\b",
        r"\b(periods?|mahwari|mc)\s+(time\s+pe|time\s+par|samay\s+par|regular)\s+(nahi|nahin)\b",
        r"अनियमित|समय पर नहीं",
    ),
    "long_period": _rx(),  # numeric check in _long_period()
    "intermenstrual_bleeding": _rx(
        r"\b(?:bleed\w*|spotting)\b.{0,30}\bafter\s+my\s+period\s+(?:finishes|ends|has ended|is over)\b",
        r"\bperiods?\s+ke\s+beech\s+(?:mein\s+|me\s+)?bhi\s+(?:khoon|bleeding|spotting)\b",
        r"(?:पीरियड|पीरियड्स|माहवारी)\S*\s+के\s+बीच\s+(?:में\s+)?(?:भी\s+)?.{0,12}(?:खून|स्पॉटिंग|धब्बे)",
        r"\b(bleed\w*|spotting|blood)(\s+\w+){0,3}?\s+between\s+(my\s+)?periods\b|\b(bleed\w*|spotting)\s+(in\s+the\s+)?(middle|mid)\s+of\s+(my\s+)?cycle\b",
        r"\b(do\s+)?periods?\s+ke\s+beech\s+(mein\s+|me\s+)?(khoon|bleeding|spotting)\b",
        r"(पीरियड्स|माहवारी) के बीच (में )?(खून|स्पॉटिंग)",
    ),
    "postcoital_bleeding": _rx(
        r"संबंध (?:बनाने )?के बाद.{0,20}(?:खून|स्पॉटिंग)",
        r"\b(bleed\w*|spotting|blood)\s+after\s+(sex|intercourse)\b",
        r"\b(sex|sambandh)\s+ke\s+baad\s+(khoon|bleeding|spotting)\b",
        r"संबंध के बाद (खून|स्पॉटिंग)",
    ),
    "pain_sex_urination": _rx(
        r"\bhurts?\b.{0,25}\b(?:have|having)\s+sex\b|\bsex\b.{0,20}\bhurts?\b",
        r"\b(?:relation|sambandh|sex)\s+(?:banate|ke)\s+(?:time|waqt|samay|dauran)\s+dard\b",
        r"संबंध (?:बनाते|के) (?:समय|दौरान|वक्त|वक़्त).{0,15}दर्द",
        r"\bpain(ful)?\s+(during|when having|with|while having)\s+sex\b|\bpainful (sex|intercourse)\b",
        r"\bsex\s+(?:is|has been|feels)\s+painful\b",
        r"\b(pain|burning)\s+(when|while)\s+(peeing|urinating|pooing)\b|\bpainful urination\b",
        r"\bsex\s+ke\s+(dauran|time|waqt)\s+dard\b|\b(peshab|pishab)\s+(mein|me|karte\s+waqt)\s+(dard|jalan)\b",
        r"संबंध के दौरान दर्द|पेशाब में (दर्द|जलन)",
    ),
    "pms_affecting_life": _rx(
        r"(?:पीरियड|माहवारी)\S* से पहले.{0,40}(?:गुस्सा|चिड़चिड़|उदासी|रोना|मूड).{0,40}(?:दिक्कत|झगड़|काम|परेशानी|असर)",
        r"\b(pms|pmdd|mood swings|premenstrual)\b.{0,60}\b(affect\w*|ruin\w*|interfer\w*|can'?t\s+(work|study|function|go)|unable|daily life|my life)\b",
        r"\b(pms|mood swings)\b.{0,40}\b(kaam|padhai|zindagi)\b.{0,20}\b(nahi|nahin|kharab|asar)\b",
    ),
    "androgen_signs": _rx(
        r"\b(facial|chin|excess|unwanted|extra)\s+hair\b|\bhair\s+(growth\s+)?on\s+(my\s+)?(face|chin)\b|\bacne\b|\bpimples?\b",
        r"\b(chehre|chehra|thodi)\s+(par|pe)\s+baal\b|\bmunh\s+par\s+baal\b|\bdaadhi\b|\bmuhase\b|\bkeel\s+muhase\b",
        r"चेहरे पर बाल|मुंहासे|दाढ़ी",
    ),
    "weight_gain": _rx(r"\bweight gain\b|\bgaining weight\b|\bput on weight\b|\b(wajan|vajan|weight)\s+(badh|bad|zyada)\w*\b|वजन बढ़"),
    "fertility_concern": _rx(
        r"\b(?:ttc|trying to conceive)\b|\b(?:year|years|months)\s+of\s+trying\b",
        r"\btry\s+kar\s+rahe\b.{0,30}\b(?:baby|bachch\w*|pregnancy)\b|\b(?:baby|bachch\w*)\s+ke\s+liye\s+try\b",
        r"\b(trying|tried|try)\s+(to|for)\s+(get pregnant|conceive|a baby)\b|\bcan'?t\s+(get pregnant|conceive)\b|\bnot\s+(getting|able to get)\s+pregnant\b",
        r"\b(baby|bachcha|pregnancy)\s+(nahi|nahin)\s+(ho\s+raha|ho\s+rahi|ruk)\b|\bconceive\s+(nahi|nahin)\b",
        r"गर्भ नहीं ठहर|बच्चा नहीं हो रहा",
    ),
    "postmenopausal": _rx(
        r"\bwent through (?:the )?menopause\b|\bpost[- ]?menopausal\b|मेनोपॉज़|मेनोपॉज",
        r"(?:माहवारी|पीरियड) बंद हुए (?:कई|बहुत) साल",
        r"\b(after|since|post)[- ]?(my\s+)?menopause\b|\bperiods?\s+(stopped|ended)\s+(\w+\s+){0,3}(years?|ago)\b",
        r"\bperiods?\s+band\s+ho\w*\s+(\w+\s+){0,3}(saal|sal)\b|\bmenopause\s+ke\s+baad\b",
        r"रजोनिवृत्ति के बाद|माहवारी बंद हो",
    ),
}

_NUM_WORDS = {"seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "saat": 7, "aath": 8, "nau": 9, "das": 10}
_LONG_PERIOD = re.compile(
    r"\b(period|periods|bleeding|mahwari|mc|khoon)\b.{0,40}?\b(\d{1,2}|seven|eight|nine|ten|eleven|twelve|fifteen|saat|aath|nau|das)\s+(days?|din)\b"
    r"|\b(\d{1,2}|seven|eight|nine|ten|eleven|twelve|fifteen|saat|aath|nau|das)\s+(days?|din)\b.{0,25}?\b(period|periods|bleeding|mahwari|khoon)\b"
    r"|\b(period|periods|bleeding)\b.{0,30}\b(two|2|three|3)\s+weeks\b|\bdo\s+hafte\s+se\s+(period|khoon|bleeding)\b",
    re.IGNORECASE,
)
_HINDI_LONG = re.compile(r"(\d{1,2}) दिन से (ज़्यादा |ज्यादा )?(पीरियड|माहवारी|खून)|(पीरियड|माहवारी|खून)\S*\s.{0,20}?(\d{1,2}) दिन")


_HINDI_NUMBERS = {"सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "पंद्रह": 15, "पन्द्रह": 15}
_HINDI_LONG_WORDS = re.compile(r"(?:पीरियड|माहवारी|खून)\S*.{0,25}?(सात|आठ|नौ|दस|ग्यारह|बारह|पंद्रह|पन्द्रह)\S*\s*(?:-\s*\S+\s*)?दिन")
# "cycles anywhere from 25 to 60 days": irregular when the range is wide or leaves 21-35 days (NHS).
_CYCLE_RANGE = re.compile(r"\b(?:cycles?|periods?)\b.{0,30}?\b(\d{2})\s*(?:to|-|and)\s*(\d{2})\s*days\b", re.IGNORECASE)


def _irregular_range(text: str) -> bool:
    for m in _CYCLE_RANGE.finditer(text):
        a, b = sorted(int(g) for g in m.groups())
        if b - a >= 10 or a < 21 or b > 35:
            return True
    return False


def _long_period(text: str) -> bool:
    for m in _HINDI_LONG_WORDS.finditer(text):
        if _HINDI_NUMBERS.get(m.group(1), 0) > 7:
            return True
    for m in _LONG_PERIOD.finditer(text):
        tokens = [g for g in m.groups() if g]
        for tok in tokens:
            t = tok.lower()
            n = int(t) if t.isdigit() else _NUM_WORDS.get(t)
            if n is not None and n > 7:
                return True
            if t in ("two", "2", "three", "3") and "week" in m.group(0).lower():
                return True
        if "hafte" in m.group(0).lower():
            return True
    for m in _HINDI_LONG.finditer(text):
        nums = [g for g in m.groups() if g and g.isdigit()]
        if any(int(n) > 7 for n in nums):
            return True
    return False


# "khoon ruk nahi raha", "bleeding won't stop": the negation belongs to "stop", not to the bleeding.
_NOT_STOPPING = re.compile(
    r"^\s*(ruk|rukh|band|stop)\w*\s+(hi\s+)?(nahi|nahin|nhi)|^\s*(won'?t|will not|does ?n'?t|is not|isn'?t)\s+stop|^\s*not stopping|^\s*रुक(ने)? (का नाम )?नहीं|^\s*बंद नहीं",
    re.IGNORECASE,
)


def _negated(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - _NEG_BEFORE) : start]
    after = text[end : end + _NEG_AFTER]
    # Stop at clause boundaries so "no fever, but bleeding" still counts the bleeding.
    before = re.split(r"[,.;!?।]|\b(?:but|and|lekin|par|aur|phir)\b|लेकिन|और|फिर", before)[-1]
    after = re.split(r"[,.;!?।]|\b(?:but|and|lekin|aur|phir)\b|लेकिन|और|फिर", after)[0]
    if _NOT_STOPPING.search(after):
        return False
    # Only the few words right next to the phrase count ("no idea why I'm bleeding" is not a denial).
    before = " ".join(before.split()[-3:])
    after = " ".join(after.split()[:3])
    return bool(_NEGATION.search(before) or _NEGATION.search(after))


# "Can I get pregnant ...", "trying to get pregnant", "pregnancy test negative": pregnancy is a topic, not a state.
_PREGNANCY_TOPIC_ONLY = _rx(
    r"\b(can|could|will)\s+(i|you|she)\s+(get|become)\s+pregnant\b|\b(trying|try)\s+to\s+(get|become)\s+pregnant\b",
    r"\b(avoid|prevent|chance of|chances of|risk of)\s+(getting\s+)?pregnan\w*\b|\bpregnancy test\b",
    r"\bpregnant\s+(ho\s+sakti|kaise)\b",
)


# Events from long ago ("two years ago", "in my first pregnancy", "pichle saal", "साल पहले") are history,
# not what is happening now. Acute signals are read only from clauses without such a marker, unless the
# clause also says now / today / again. Background facts (menopause, trying for a baby) still count.
_DISTANT_PAST = re.compile(
    r"\b(?:\d+|one|two|three|four|five|a few|few|several|many)\s+(?:years?|months?)\s+ago\b|\byears ago\b|\blast year\b"
    r"|\b(?:in|during) my (?:first|last|previous|earlier|older) pregnancy\b"
    r"|\bpichle\s+saal\b|\b(?:\d+|do|teen|kai)\s+saal\s+pehle\b|\bpichli\s+(?:pregnancy|delivery)\b"
    r"|पिछले साल|बीते साल|पिछले वर्ष|बीते वर्ष|साल पहले|पिछली (?:गर्भावस्था|डिलीवरी|प्रेगनेंसी)",
    re.IGNORECASE,
)
_PRESENT = re.compile(
    r"\b(?:now|today|currently|right now|again|tonight|this (?:morning|evening|week|month))\b|\b(?:abhi|aaj|phir se|dobara)\b|अभी|आज|फिर से|दोबारा",
    re.IGNORECASE,
)
_ACUTE = {
    "pregnant", "postpartum", "bleeding", "heavy_bleeding", "acute_heavy_bleeding", "pain", "severe_pain", "sudden_pain",
    "one_sided_pain", "shoulder_pain", "faint_dizzy", "collapse", "pale", "sick", "severe_headache", "vision_problem",
    "sudden_swelling", "rib_pain", "fits", "reduced_fetal_movement", "missed_period", "pain_relief_failed", "worse_than_usual",
    "chest_pain", "breathless", "waters_broke", "fluid_leak", "surgical_wound", "wound_infection",
}
# Study or exam context ("bas exam ke notes bana rhi hu", "for my nursing class"): the message asks ABOUT a
# danger sign, it does not report one. Emergency signals are then not raised from it; the reply instead
# carries a notice saying what to do if it were happening now.
_STUDY = re.compile(
    r"\b(?:exam|exams|notes|assignment|homework|lecture|class|classes|syllabus|viva|studying|study|padhai|padh\s+rahi)\b"
    r"|परीक्षा|नोट्स|पढ़ाई|असाइनमेंट|क्लास",
    re.IGNORECASE,
)
# Any first-person statement means she may be describing herself: then the study guard never applies.
_HAPPENING_TO_ME = re.compile(
    r"\b(?:i|i'?m|i'?ve|i'?d|me|mujhe|mujhko|main|mai|maine|hum|humein)\b|मैं|मुझे|मुझको|मैंने|हमें",
    re.IGNORECASE,
)
# ...and it must be phrased as a question or a hypothetical.
_ASKING_ABOUT = re.compile(
    r"\?|\b(?:what|why|how|which|if|whether|signs? of|symptoms? of|kya matlab|matlab kya|ho to|ho toh|agar|kyun|kyon|kaise)\b"
    r"|क्या मतलब|मतलब क्या|हो तो|अगर|क्यों|कैसे|के लक्षण",
    re.IGNORECASE,
)
# First-person words that are about studying or say she is fine: they do not make the question personal.
_NOT_A_SYMPTOM_REPORT = re.compile(
    r"\b(?:bana|likh|padh)\s*(?:rhi|rahi|raha|rhe|rahe)\s+(?:hu|hoon|hun)\b"
    r"|\bi(?:'?m|\s+am|\s+was)\s+(?:revising|studying|reading|preparing|writing|making\s+notes|doing\s+(?:my\s+)?(?:homework|assignment))\b"
    r"|\bi(?:'?m|\s+am)\s+(?:fine|okay|ok|well)(?:\s+myself)?\b|\bmain\s+(?:khud\s+)?(?:theek|thik)\s+(?:hoon|hun|hu)\b"
    r"|मैं (?:खुद |ख़ुद )?ठीक (?:हूँ|हूं)",
    re.IGNORECASE,
)
_EDUCATIONAL_SIGNALS = {"chest_pain", "breathless", "waters_broke", "fluid_leak", "bleeding", "heavy_bleeding", "pain",
                        "acute_heavy_bleeding", "faint_dizzy", "severe_pain", "sudden_pain", "reduced_fetal_movement"}


def strip_distant_past(text: str) -> str:
    parts = re.split(r"([.;!?।,]|\b(?:but|lekin|magar)\b|लेकिन|मगर)", text)
    return "".join(" " if (_DISTANT_PAST.search(p) and not _PRESENT.search(p)) else p for p in parts)


# "My cousin is pregnant": someone else's pregnancy is not the user's stage.
_OTHER_PREGNANT = re.compile(
    r"\b(?:my|her|his|our)\s+(?:\w+\s+)?(?:sister|cousin|friend|bhabhi|wife|daughter|neighbou?r|colleague|mother|mom|didi|sister-in-law|relative)\s+(?:is|was|got|has been)\s+(?:\d+\s+\w+\s+)?pregnant\b"
    r"|\b(?:meri|mere)\s+(?:\w+\s+)?(?:behen|bahen|didi|bhabhi|dost|saheli|cousin)\s+(?:\w+\s+){0,3}pregnant\b"
    r"|(?:मेरी|मेरे) (?:बहन|दीदी|भाभी|सहेली|दोस्त)\S*.{0,15}(?:गर्भवती|प्रेग्नेंट)",
    re.IGNORECASE,
)
_FIRST_PERSON_PREGNANT = re.compile(
    r"\b(?:i'?m|i am)\s+(?:\d+\s+\w+\s+)?pregnant\b|\bpregnant\s+(?:hoon|hun|hu)\b|गर्भवती (?:हूँ|हूं)|प्रेग्नेंट (?:हूँ|हूं)",
    re.IGNORECASE,
)


@dataclass
class SignalHit:
    signal: Signal
    source: str  # text | semantic | context
    evidence: str  # matched phrase, or exemplar for semantic hits


def detect_text_signals(text: str) -> list[SignalHit]:
    hits: list[SignalHit] = []
    current = strip_distant_past(text)
    other_pregnant = bool(_OTHER_PREGNANT.search(text)) and not _FIRST_PERSON_PREGNANT.search(text)
    if other_pregnant:
        hits.append(SignalHit("other_pregnant", "text", "a relative or friend is pregnant"))
    educational = bool(_STUDY.search(text)) and bool(_ASKING_ABOUT.search(text)) and not _HAPPENING_TO_ME.search(
        _STUDY.sub(" ", _NOT_A_SYMPTOM_REPORT.sub(" ", text))
    )
    for signal, pattern in PATTERNS.items():
        if signal == "long_period":
            if _long_period(text):
                hits.append(SignalHit(signal, "text", "duration > 7 days"))
            continue
        if signal == "irregular" and _irregular_range(text):
            hits.append(SignalHit(signal, "text", "cycle range outside 21-35 days"))
            continue
        if signal == "pregnant" and other_pregnant:
            continue
        source = current if signal in _ACUTE else text
        for m in pattern.finditer(source):
            if signal not in _NEGATION_EXEMPT and _negated(source, m.start(), m.end()):
                continue
            if signal == "pregnant" and _PREGNANCY_TOPIC_ONLY.search(text) and not _POSITIVE_TEST.fullmatch(m.group()) and not re.search(
                r"\b(i'?m|i am)\s+(\d+\s+\w+\s+)?pregnant\b|pregnant\s+(hoon|hun|hu)|गर्भवती हूँ|गर्भवती हूं", text, re.IGNORECASE
            ):
                continue
            if educational and signal in _EDUCATIONAL_SIGNALS:
                hits.append(SignalHit("educational_mention", "text", m.group(0).strip()))
                break
            hits.append(SignalHit(signal, "text", m.group(0).strip()))
            break
    return hits
