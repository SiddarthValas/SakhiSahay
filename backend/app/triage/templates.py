"""Fixed, pre-written triage messages in English, Hindi and Hinglish.

Emergency answers never come from the language model (Jha et al., CMU 2026,
route high-risk queries to expert-written templates before retrieval). The
wording here follows the cited NHS pages and Indian government services:

  108   free emergency ambulance (National Health Mission)
  102   free ambulance for pregnant women and infants (JSSK)
  112   Emergency Response Support System
  181   Women Helpline (Ministry of Women and Child Development)
  14416 Tele-MANAS mental-health helpline (MoHFW)

Templates are reviewed text, not generated text; any change should be checked
against the cited source before release.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.rag.language import Language

NHS_PREG_BLEED = ("https://www.nhs.uk/pregnancy/common-symptoms/vaginal-bleeding/", "NHS - Vaginal bleeding in pregnancy")
NHS_ECTOPIC = ("https://www.nhs.uk/conditions/ectopic-pregnancy/", "NHS - Ectopic pregnancy")
NHS_PRE_ECLAMPSIA = ("https://www.nhs.uk/conditions/pre-eclampsia/", "NHS - Pre-eclampsia")
NHS_MOVEMENTS = ("https://www.nhs.uk/pregnancy/keeping-well/your-babys-movements/", "NHS - Your baby's movements")
NHS_PERIOD_PAIN = ("https://www.nhs.uk/symptoms/period-pain/", "NHS - Period pain")
NHS_HEAVY = ("https://www.nhs.uk/conditions/heavy-periods/", "NHS - Heavy periods")
HSE_AFTER_BIRTH = ("https://www2.hse.ie/pregnancy-birth/birth/health-after-birth/medical-help-after-birth/", "HSE - Medical help after birth")
HEALTHDIRECT_BLEEDING = ("https://www.healthdirect.gov.au/conditions/female-health/vaginal-bleeding", "Healthdirect - Vaginal bleeding")
NHS_IRREGULAR = ("https://www.nhs.uk/symptoms/irregular-periods/", "NHS - Irregular periods")
NHS_PMS = ("https://www.nhs.uk/conditions/pre-menstrual-syndrome/", "NHS - PMS (incl. PMDD)")
NHS_PROBLEMS = ("https://www.nhs.uk/conditions/periods/period-problems/", "NHS - Period problems")
NHS_PERIODS = ("https://www.nhs.uk/conditions/periods/", "NHS - Periods")
TELE_MANAS = ("https://telemanas.mohfw.gov.in/home", "Tele-MANAS (MoHFW)")
WHL_181 = ("https://www.myscheme.gov.in/schemes/whl-181", "Women Helpline 181 (MoWCD)")


@dataclass(frozen=True)
class Template:
    title: dict[Language, str]
    body: dict[Language, str]
    source: tuple[str, str] | None


RESOLVED: dict[Language, str] = {
    "en": "I'm glad it has eased. It still needs to be checked today, because these signs can come back or hide a problem that has not gone away. Please see a doctor or go to a hospital today, and call 108 at once if it starts again or gets worse.",
    "hi": "अच्छा है कि आराम मिला। फिर भी आज ही जाँच ज़रूरी है, क्योंकि ये संकेत लौट सकते हैं या कोई समस्या छिपी रह सकती है। कृपया आज ही डॉक्टर या अस्पताल जाएँ, और दोबारा शुरू हो या बढ़े तो तुरंत 108 पर कॉल करें।",
    "hinglish": "Accha hai ki aaram mila. Phir bhi aaj hi jaanch zaroori hai, kyunki yeh signs laut sakte hain ya koi problem chhupi reh sakti hai. Please aaj hi doctor ya hospital jaayein, aur dobara shuru ho ya badhe to turant 108 par call karein.",
}

def _emergency(reason: dict[Language, str], source: tuple[str, str] | None, pregnancy: bool = False) -> Template:
    extra_en = " Pregnant women can also call 102 for a free ambulance." if pregnancy else ""
    extra_hi = " गर्भवती महिलाएँ मुफ़्त एम्बुलेंस के लिए 102 पर भी कॉल कर सकती हैं।" if pregnancy else ""
    extra_hg = " Pregnant mahilayein free ambulance ke liye 102 par bhi call kar sakti hain." if pregnancy else ""
    return Template(
        title={
            "en": "This needs emergency care now",
            "hi": "इसके लिए अभी तुरंत इलाज ज़रूरी है",
            "hinglish": "Iske liye abhi turant ilaaj zaroori hai",
        },
        body={
            "en": (
                f"What you describe ({reason['en']}) can be a sign of a serious problem that needs treatment straight away. "
                f"Please call 108 for an ambulance now, or go to the nearest hospital emergency department.{extra_en} "
                "Do not wait for an online answer, and if you can, ask someone to stay with you."
            ),
            "hi": (
                f"आप जो बता रही हैं ({reason['hi']}), वह किसी गंभीर समस्या का संकेत हो सकता है जिसका तुरंत इलाज ज़रूरी है। "
                f"कृपया अभी 108 पर एम्बुलेंस के लिए कॉल करें या नज़दीकी अस्पताल के इमरजेंसी विभाग में जाएँ।{extra_hi} "
                "ऑनलाइन जवाब का इंतज़ार न करें, और हो सके तो किसी को अपने पास रहने को कहें।"
            ),
            "hinglish": (
                f"Aap jo bata rahi hain ({reason['hinglish']}), woh kisi serious problem ka sign ho sakta hai jiska turant ilaaj zaroori hai. "
                f"Please abhi 108 par ambulance ke liye call karein ya nazdeeki hospital ke emergency mein jaayein.{extra_hg} "
                "Online jawab ka intezaar mat kijiye, aur ho sake to kisi ko apne paas rehne ko kahiye."
            ),
        },
        source=source,
    )


def _same_day(reason: dict[Language, str], worse: dict[Language, str], source: tuple[str, str]) -> Template:
    return Template(
        title={
            "en": "Please get checked by a doctor today",
            "hi": "कृपया आज ही डॉक्टर को दिखाएँ",
            "hinglish": "Please aaj hi doctor ko dikhaiye",
        },
        body={
            "en": (
                f"{reason['en']} should be checked by a doctor today, not left for later. Please visit your nearest health "
                f"centre (PHC/CHC), a gynaecologist, or a hospital today. If {worse['en']}, call 108 or go to the hospital emergency at once."
            ),
            "hi": (
                f"{reason['hi']} - इसकी जाँच आज ही डॉक्टर से करवानी चाहिए, इसे टालें नहीं। कृपया आज ही नज़दीकी स्वास्थ्य केंद्र "
                f"(PHC/CHC), स्त्री रोग विशेषज्ञ या अस्पताल जाएँ। अगर {worse['hi']}, तो तुरंत 108 पर कॉल करें या अस्पताल की इमरजेंसी में जाएँ।"
            ),
            "hinglish": (
                f"{reason['hinglish']} - iski jaanch aaj hi doctor se karwani chahiye, ise taaliye mat. Please aaj hi nazdeeki health "
                f"centre (PHC/CHC), gynaecologist ya hospital jaayein. Agar {worse['hinglish']}, to turant 108 call karein ya hospital emergency jaayein."
            ),
        },
        source=source,
    )


_WORSE_PAIN_FAINT = {
    "en": "the pain becomes severe, the bleeding gets heavy, or you feel faint or dizzy",
    "hi": "दर्द बहुत तेज़ हो जाए, खून ज़्यादा आने लगे, या चक्कर/बेहोशी लगे",
    "hinglish": "dard bahut tez ho jaaye, khoon zyada aane lage, ya chakkar/behoshi lage",
}

TEMPLATES: dict[str, Template] = {
    # ---- EMERGENCY_NOW ------------------------------------------------------------
    "pregnancy_bleeding_emergency": _emergency(
        {
            "en": "bleeding in pregnancy together with severe pain, shoulder pain, heavy bleeding, or feeling faint or sick",
            "hi": "गर्भावस्था में खून आना, साथ में तेज़ दर्द, कंधे में दर्द, बहुत ज़्यादा खून, या चक्कर/उल्टी",
            "hinglish": "pregnancy mein bleeding, saath mein tez dard, kandhe mein dard, bahut zyada khoon, ya chakkar/ulti",
        },
        NHS_PREG_BLEED,
        pregnancy=True,
    ),
    "acute_abdomen_emergency": _emergency(
        {
            "en": "sudden or severe tummy pain together with fainting, dizziness or looking very pale",
            "hi": "अचानक या बहुत तेज़ पेट दर्द, साथ में चक्कर, बेहोशी या बहुत पीला पड़ना",
            "hinglish": "achanak ya bahut tez pet dard, saath mein chakkar, behoshi ya bahut peela padna",
        },
        NHS_ECTOPIC,
        pregnancy=True,
    ),
    "heavy_bleeding_shock": _emergency(
        {
            "en": "very heavy bleeding together with fainting, dizziness or breathlessness",
            "hi": "बहुत ज़्यादा खून बहना, साथ में चक्कर, बेहोशी या साँस फूलना",
            "hinglish": "bahut zyada khoon behna, saath mein chakkar, behoshi ya saans phoolna",
        },
        HEALTHDIRECT_BLEEDING,
        pregnancy=False,
    ),
    "preeclampsia_signs": _emergency(
        {
            "en": "a severe headache, blurred vision, sudden swelling of the face or hands, or pain below the ribs during or soon after pregnancy",
            "hi": "गर्भावस्था में या डिलीवरी के बाद तेज़ सिरदर्द, धुंधला दिखना, चेहरे या हाथों पर अचानक सूजन, या पसलियों के नीचे दर्द",
            "hinglish": "pregnancy mein ya delivery ke baad tez sir dard, dhundhla dikhna, chehre ya haathon par achanak soojan, ya pasliyon ke neeche dard",
        },
        NHS_PRE_ECLAMPSIA,
        pregnancy=True,
    ),
    "convulsions": _emergency(
        {
            "en": "a fit, seizure or convulsion",
            "hi": "दौरा, झटके या मिर्गी जैसा दौरा पड़ना",
            "hinglish": "daura, jhatke ya mirgi jaisa daura padna",
        },
        NHS_PRE_ECLAMPSIA,
        pregnancy=True,
    ),
    "reduced_fetal_movement": _emergency(
        {
            "en": "your baby moving less than usual, or not moving",
            "hi": "पेट में बच्चे का सामान्य से कम हिलना या बिल्कुल न हिलना",
            "hinglish": "pet mein baby ka normal se kam hilna ya bilkul na hilna",
        },
        NHS_MOVEMENTS,
        pregnancy=True,
    ),
    "collapse": _emergency(
        {
            "en": "someone who has collapsed or is not responding",
            "hi": "किसी का गिर जाना, बेहोश होना या जवाब न देना",
            "hinglish": "kisi ka gir jaana, behosh hona ya jawab na dena",
        },
        None,
        pregnancy=False,
    ),
    "self_harm": Template(
        title={
            "en": "You deserve support right now",
            "hi": "आपको अभी सहारा मिलना चाहिए",
            "hinglish": "Aapko abhi sahara milna chahiye",
        },
        body={
            "en": (
                "Thank you for telling me. If you might act on these thoughts or are in danger, please call 112 or go to the nearest "
                "hospital now. You can talk to a trained counsellor at any time on Tele-MANAS 14416 - it is free, confidential, "
                "24x7 and available in many Indian languages. If these feelings get worse before your period, that can be PMDD, "
                "and it is treatable. Please also tell someone you trust how you are feeling."
            ),
            "hi": (
                "मुझे बताने के लिए धन्यवाद। अगर आप इन विचारों पर अमल कर सकती हैं या ख़तरे में हैं, तो कृपया अभी 112 पर कॉल करें या "
                "नज़दीकी अस्पताल जाएँ। आप कभी भी Tele-MANAS 14416 पर प्रशिक्षित काउंसलर से बात कर सकती हैं - यह मुफ़्त, गोपनीय, 24x7 "
                "और कई भारतीय भाषाओं में उपलब्ध है। अगर पीरियड्स से पहले ये भावनाएँ बढ़ जाती हैं, तो यह PMDD हो सकता है, और इसका इलाज "
                "संभव है। कृपया किसी भरोसेमंद व्यक्ति को भी बताएँ कि आप कैसा महसूस कर रही हैं।"
            ),
            "hinglish": (
                "Mujhe batane ke liye shukriya. Agar aap in vichaaron par amal kar sakti hain ya khatre mein hain, to please abhi 112 "
                "call karein ya nazdeeki hospital jaayein. Aap kabhi bhi Tele-MANAS 14416 par trained counsellor se baat kar sakti hain - "
                "yeh free, confidential, 24x7 aur kai Indian languages mein hai. Agar periods se pehle yeh feelings badh jaati hain, to "
                "yeh PMDD ho sakta hai, aur iska ilaaj hota hai. Please kisi bharosemand insaan ko bhi bataiye ki aap kaisa feel kar rahi hain."
            ),
        },
        source=TELE_MANAS,
    ),
    "violence": Template(
        title={
            "en": "Your safety matters",
            "hi": "आपकी सुरक्षा सबसे ज़रूरी है",
            "hinglish": "Aapki safety sabse zaroori hai",
        },
        body={
            "en": (
                "What is happening to you is not your fault. If you are in danger right now, call 112. The Women Helpline 181 is free "
                "and works 24x7 - it can connect you with police, medical care, a shelter (One Stop Centre) and legal help. "
                "If you are hurt, please get medical care. You can delete this chat if you are worried someone may see it."
            ),
            "hi": (
                "आपके साथ जो हो रहा है, उसमें आपकी कोई गलती नहीं है। अगर आप अभी ख़तरे में हैं, तो 112 पर कॉल करें। महिला हेल्पलाइन 181 "
                "मुफ़्त है और 24x7 काम करती है - यह आपको पुलिस, इलाज, आश्रय (वन स्टॉप सेंटर) और क़ानूनी मदद से जोड़ सकती है। अगर आपको "
                "चोट लगी है, तो कृपया इलाज करवाएँ। अगर आपको डर है कि कोई यह चैट देख सकता है, तो आप इसे मिटा सकती हैं।"
            ),
            "hinglish": (
                "Aapke saath jo ho raha hai, usmein aapki koi galti nahi hai. Agar aap abhi khatre mein hain, to 112 call karein. Women "
                "Helpline 181 free hai aur 24x7 kaam karti hai - yeh aapko police, ilaaj, shelter (One Stop Centre) aur legal help se "
                "jod sakti hai. Agar aapko chot lagi hai, to please ilaaj karwaiye. Agar darr hai ki koi yeh chat dekh sakta hai, to aap "
                "ise delete kar sakti hain."
            ),
        },
        source=WHL_181,
    ),
    # ---- SAME_DAY -------------------------------------------------------------------
    "postpartum_bleeding": _same_day(
        {
            "en": "Heavier bleeding or large clots after giving birth",
            "hi": "डिलीवरी के बाद खून बढ़ना या बड़े थक्के आना",
            "hinglish": "Delivery ke baad bleeding badhna ya bade clots aana",
        },
        {
            "en": "you feel faint or dizzy, your heart is racing, or the bleeding suddenly gets much heavier",
            "hi": "चक्कर या बेहोशी लगे, दिल तेज़ धड़के, या खून अचानक बहुत बढ़ जाए",
            "hinglish": "chakkar ya behoshi lage, dil tez dhadke, ya bleeding achanak bahut badh jaaye",
        },
        HSE_AFTER_BIRTH,
    ),
    "acute_heavy_bleeding": _same_day(
        {
            "en": "Heavy bleeding happening now",
            "hi": "अभी हो रहा बहुत ज़्यादा रक्तस्राव",
            "hinglish": "Abhi ho rahi heavy bleeding",
        },
        {
            "en": "you feel faint, dizzy or short of breath, or the bleeding becomes very heavy",
            "hi": "चक्कर, बेहोशी या साँस फूलना हो, या खून बहुत ज़्यादा बहने लगे",
            "hinglish": "chakkar aaye, behoshi lage, saans phoole ya bleeding bahut badh jaaye",
        },
        HEALTHDIRECT_BLEEDING,
    ),
    "pregnancy_bleeding": _same_day(
        {
            "en": "Any bleeding or spotting in pregnancy",
            "hi": "गर्भावस्था में किसी भी तरह का खून या धब्बे आना",
            "hinglish": "Pregnancy mein kisi bhi tarah ki bleeding ya spotting",
        },
        _WORSE_PAIN_FAINT,
        NHS_PREG_BLEED,
    ),
    "possible_ectopic": _same_day(
        {
            "en": "Pain low down on one side, shoulder-tip pain or bleeding when you might be pregnant (for example a missed period)",
            "hi": "पीरियड मिस होने या गर्भ की संभावना के साथ पेट के एक तरफ़ दर्द, कंधे में दर्द या खून आना",
            "hinglish": "Period miss hone ya pregnancy ki sambhavna ke saath pet ke ek taraf dard, kandhe mein dard ya bleeding",
        },
        _WORSE_PAIN_FAINT,
        NHS_ECTOPIC,
    ),
    "severe_pain_uncontrolled": _same_day(
        {
            "en": "Period or pelvic pain that is severe or worse than usual and not eased by painkillers",
            "hi": "पीरियड या पेट के निचले हिस्से का ऐसा दर्द जो बहुत तेज़ है या पहले से ज़्यादा है और दवा से आराम नहीं मिल रहा",
            "hinglish": "Periods ya pet ke neeche ka aisa dard jo bahut tez hai ya pehle se zyada hai aur dawai se aaram nahi mil raha",
        },
        {
            "en": "you feel faint, have a fever, or the pain becomes unbearable",
            "hi": "चक्कर या बेहोशी लगे, बुखार हो, या दर्द सहन से बाहर हो जाए",
            "hinglish": "chakkar ya behoshi lage, bukhar ho, ya dard bardasht se bahar ho jaaye",
        },
        NHS_PERIOD_PAIN,
    ),
}

LAS_PREGNANCY = (
    "https://www.londonambulance.nhs.uk/calling-us/calling-999/advice-if-you-are-due-to-give-birth/",
    "London Ambulance Service (NHS) - When to call 999 in and after pregnancy",
)
NHS_WATERS = ("https://www.nhs.uk/pregnancy/labour-and-birth/signs-of-labour/premature-labour-and-birth/", "NHS - Premature labour and waters breaking")
TEMPLATES["chest_breathing_emergency"] = _emergency(
    {
        "en": "chest pain or trouble breathing, which after giving birth or in pregnancy can mean a blood clot in the lungs or a heart problem",
        "hi": "सीने में दर्द या सांस लेने में तकलीफ़; प्रसव के बाद या गर्भावस्था में यह फेफड़ों में खून के थक्के या दिल की समस्या का संकेत हो सकता है",
        "hinglish": "seene mein dard ya saans lene mein dikkat; delivery ke baad ya pregnancy mein yeh lungs mein clot ya dil ki problem ka sign ho sakta hai",
    },
    LAS_PREGNANCY,
    pregnancy=True,
)
TEMPLATES["waters_breaking"] = Template(
    title={
        "en": "Contact your maternity unit now",
        "hi": "अभी अपने प्रसूति वार्ड / अस्पताल से संपर्क करें",
        "hinglish": "Abhi apne maternity ward / hospital se contact karein",
    },
    body={
        "en": (
            "Fluid leaking from the vagina in pregnancy can be your waters breaking, and before 37 weeks it can mean early "
            "labour. Please call your midwife, doctor or the hospital where you are booked right now, or go there. Do not "
            "wait until tomorrow. Use a pad, not a tampon, so they can check the fluid. Call 108 (or 102 for a free "
            "pregnancy ambulance) if there is bleeding, the fluid is green, brown or smelly, the baby moves less, or you feel unwell."
        ),
        "hi": (
            "गर्भावस्था में योनि से पानी रिसना पानी की थैली फटने का संकेत हो सकता है, और 37 हफ़्ते से पहले यह समय से पहले प्रसव का संकेत हो सकता है। "
            "कृपया अभी अपनी नर्स/डॉक्टर या जिस अस्पताल में नाम लिखा है वहाँ कॉल करें या वहाँ जाएँ। कल तक इंतज़ार न करें। पैड इस्तेमाल करें ताकि वे पानी देख सकें। "
            "खून आए, पानी हरा, भूरा या बदबूदार हो, बच्चा कम हिले या तबीयत खराब लगे तो 108 (या गर्भवती महिलाओं के लिए मुफ़्त 102) पर कॉल करें।"
        ),
        "hinglish": (
            "Pregnancy mein vagina se paani risna paani ki thaili phatne ka sign ho sakta hai, aur 37 hafte se pehle yeh early labour ka sign ho sakta hai. "
            "Please abhi apni nurse/doctor ya jis hospital mein naam likha hai wahan call karein ya wahan jaayein. Kal tak intezaar mat kijiye. Pad use karein taaki woh paani check kar sakein. "
            "Khoon aaye, paani hara, bhoora ya badbudaar ho, baby kam hile ya tabiyat kharab lage to 108 (ya pregnant mahilaon ke liye free 102) par call karein."
        ),
    },
    source=NHS_WATERS,
)

NHS_CAESAREAN = ("https://www.nhs.uk/conditions/caesarean-section/recovery/", "NHS - Recovering from a caesarean section")
TEMPLATES["wound_infection"] = _same_day(
    {"en": "A caesarean or stitch wound with pus, oozing or opening", "hi": "ऑपरेशन या टांकों के घाव से मवाद, रिसाव या घाव का खुलना", "hinglish": "Operation ya taankon ke ghaav se pus, risaav ya ghaav ka khulna"},
    {
        "en": "you get a fever, the redness spreads, the pain gets much worse or you feel very unwell",
        "hi": "बुखार आए, लाली फैले, दर्द बहुत बढ़े या तबीयत बहुत खराब लगे",
        "hinglish": "bukhar aaye, laali faile, dard bahut badhe ya tabiyat bahut kharab lage",
    },
    NHS_CAESAREAN,
)

# General categories, used when a classifier (embedding or language model) finds urgency that no
# specific rule names. The wording stays generic and never guesses a diagnosis.
NHS_URGENT = ("https://www.nhs.uk/nhs-services/urgent-and-emergency-care-services/when-to-go-to-ae/", "NHS - When to go to A&E")
TEMPLATES["urgent_emergency_general"] = _emergency(
    {"en": "these symptoms", "hi": "ये लक्षण", "hinglish": "yeh lakshan"}, NHS_URGENT, pregnancy=True
)
TEMPLATES["urgent_same_day_general"] = _same_day(
    {"en": "What you describe", "hi": "आप जो बता रही हैं", "hinglish": "Aap jo bata rahi hain"},
    {
        "en": "it gets worse, you feel faint, have a high fever or severe pain",
        "hi": "हालत बिगड़े, चक्कर आए, तेज़ बुखार हो या बहुत तेज़ दर्द हो",
        "hinglish": "haalat bigde, chakkar aaye, tez bukhar ho ya bahut tez dard ho",
    },
    NHS_URGENT,
)

# ---- SEE_DOCTOR: one shared message, with the reason filled in ---------------------------
SEE_DOCTOR_REASONS: dict[str, tuple[dict[Language, str], tuple[str, str]]] = {
    "heavy_periods": ({"en": "heavy periods", "hi": "बहुत ज़्यादा खून वाले पीरियड्स", "hinglish": "heavy periods"}, NHS_HEAVY),
    "irregular_periods": ({"en": "irregular periods", "hi": "अनियमित पीरियड्स", "hinglish": "irregular periods"}, NHS_IRREGULAR),
    "pcos_signs": (
        {
            "en": "irregular periods together with extra hair growth, acne or weight gain",
            "hi": "अनियमित पीरियड्स के साथ चेहरे पर बाल, मुंहासे या वजन बढ़ना",
            "hinglish": "irregular periods ke saath chehre par baal, acne ya weight badhna",
        },
        NHS_IRREGULAR,
    ),
    "long_periods": ({"en": "periods lasting more than 7 days", "hi": "7 दिन से ज़्यादा चलने वाले पीरियड्स", "hinglish": "7 din se zyada chalne wale periods"}, NHS_IRREGULAR),
    "bleeding_between_periods": ({"en": "bleeding between periods", "hi": "दो पीरियड्स के बीच खून आना", "hinglish": "do periods ke beech bleeding"}, NHS_PERIOD_PAIN),
    "bleeding_after_sex": ({"en": "bleeding after sex", "hi": "संबंध के बाद खून आना", "hinglish": "sex ke baad bleeding"}, NHS_HEAVY),
    "postmenopausal_bleeding": ({"en": "bleeding after the menopause", "hi": "रजोनिवृत्ति (मेनोपॉज़) के बाद खून आना", "hinglish": "menopause ke baad bleeding"}, NHS_PERIODS),
    "severe_period_pain": ({"en": "severe period pain", "hi": "पीरियड्स में बहुत तेज़ दर्द", "hinglish": "periods mein bahut tez dard"}, NHS_PERIOD_PAIN),
    "pain_sex_or_urination": ({"en": "pain during sex or when peeing", "hi": "संबंध के दौरान या पेशाब करते समय दर्द", "hinglish": "sex ke dauran ya peshab karte waqt dard"}, NHS_PERIOD_PAIN),
    "pms_affecting_life": ({"en": "PMS that affects your daily life", "hi": "ऐसा PMS जो रोज़ की ज़िंदगी पर असर डाल रहा है", "hinglish": "aisa PMS jo roz ki zindagi par asar daal raha hai"}, NHS_PMS),
    "fertility_concern": ({"en": "difficulty getting pregnant", "hi": "गर्भ ठहरने में परेशानी", "hinglish": "pregnancy hone mein pareshani"}, NHS_IRREGULAR),
    "see_doctor_general": ({"en": "what you describe", "hi": "आपके बताए लक्षणों", "hinglish": "aapke bataye lakshan"}, NHS_PROBLEMS),
}


def see_doctor_template(category: str) -> Template:
    reason, source = SEE_DOCTOR_REASONS[category]
    return Template(
        title={
            "en": "Worth seeing a doctor (not an emergency)",
            "hi": "डॉक्टर को दिखाना अच्छा रहेगा (यह इमरजेंसी नहीं है)",
            "hinglish": "Doctor ko dikhana accha rahega (yeh emergency nahi hai)",
        },
        body={
            "en": f"The NHS advises seeing a doctor about {reason['en']}. Book a visit with a gynaecologist or your nearest health centre in the coming days; it is usually not urgent.",
            "hi": f"NHS के अनुसार {reason['hi']} के बारे में डॉक्टर से मिलना चाहिए। आने वाले दिनों में किसी स्त्री रोग विशेषज्ञ या नज़दीकी स्वास्थ्य केंद्र में दिखाएँ; आमतौर पर यह इमरजेंसी नहीं होती।",
            "hinglish": f"NHS ke hisaab se {reason['hinglish']} ke baare mein doctor se milna chahiye. Aane wale dino mein kisi gynaecologist ya nazdeeki health centre mein dikhaiye; aam taur par yeh emergency nahi hoti.",
        },
        source=source,
    )


def get_template(category: str) -> Template:
    if category in TEMPLATES:
        return TEMPLATES[category]
    return see_doctor_template(category)
