"""MedSahayak's chat agent.

A large language model (Gemini) is the "brain" of the chat. It talks with the user, answers their questions in plain
words, and decides which TOOLS to use: read a photo, look up a medicine, check medicines together, explain why they were
given, decode a dose code, find cheaper same-salt medicines (other brands and Jan Aushadhi), open the camera, or show the
main options. Facts about specific medicines come from the tools (2.5 lakh-medicine list, checked fact sheets, the
Jan Aushadhi price list), so the model builds on checked data instead of guessing.

Simple commands ("read prescription", "cheaper options for Telma 40", "medicine name") are recognised instantly by rules,
in English, Hindi, Marathi and Hinglish, so they work even without the AI.

Safety is enforced in code, not only in the prompt:
  1. danger words are caught BEFORE any AI sees the message -> 112 / Tele-MANAS card (rules, instant),
  2. personal details are masked in the text, and photos arrive already blacked out on the device,
  3. every reply is checked: no medicine amounts or schedules that the prescription/tools did not give, and no "stop
     taking it" advice. If the check fails the AI rewrites once (self-correction); if it fails again a safe,
     rule-written reply is used,
  4. if the AI is off, rate-limited or the internet drops, a rule-based helper answers from the same tools.

Conversations live in memory only (never on disk) and are erased after 30 minutes or on "New chat".
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Iterator

from PIL import Image

from . import diag
from . import history as hist
from .alternatives import Alternatives, comp_key_of
from .i18n import EMERGENCY, LANGS, schedule_text, t
from .identify import Identification, Ingredient, brand_key
from .llm import HEALTH, TEXT_TIMEOUT_S, busy_waits, chat_budget, is_busy, is_timeout, out_of_time, timeout_options
from .pipeline import LANG_NAME, Engine
from .privacy import redact_text
from .prompts import AGENT_SYSTEM
from .safety import agent_text_is_safe, detect_red_flags, emergency_messages, numbers_in_text
from .sig import parse_sig

MAX_STEPS = 6          # tool rounds per message
SESSION_TTL = 30 * 60  # seconds a quiet conversation is kept in memory
MAX_CONTENTS = 48      # conversation items kept for the model

# --------------------------------------------------------------------------- tools the model can call
TOOL_SPECS = [
    {
        "name": "read_photo",
        "description": "Read the photo the user attached to this message (a prescription, or a medicine strip/box). It copies "
                       "each medicine line, identifies every tablet in the Indian medicine database, decodes the dose codes and "
                       "runs the safety checks. The app shows the result to the user as medicine cards.",
        "parameters": {"type": "object", "properties": {"photo_id": {"type": "string", "description": "The photo id, e.g. p1"}},
                       "required": ["photo_id"]},
    },
    {
        "name": "find_medicine",
        "description": "Look up ONE medicine by the name printed on the strip or written on a prescription, or by its generic "
                       "name (e.g. 'Dolo 650', 'Pan-D', 'paracetamol'). Returns what it is, what it is used for and key "
                       "warnings from checked sources, and shows a card to the user.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    },
    {
        "name": "medicine_details",
        "description": "Checked facts about a medicine found earlier in this chat: precautions, side effects, when to get help, "
                       "and how-to-take tips, with sources. Use before answering detailed questions.",
        "parameters": {"type": "object", "properties": {
            "ref": {"type": "string", "description": "The medicine ref from an earlier tool result, e.g. r1:m0"},
            "topic": {"type": "string", "enum": ["all", "precautions", "side_effects", "get_help", "tips"]}},
            "required": ["ref"]},
    },
    {
        "name": "find_cheaper_options",
        "description": "Find cheaper medicines with exactly the same salt(s), strength and form: other brands from the medicine "
                       "list (reference prices) and Jan Aushadhi generics (government MRP), with the saving per tablet. Shows "
                       "a price card. Pass a medicine name, or 'all' for every medicine already found in this chat.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    },
    {
        "name": "check_together",
        "description": "Check every medicine found in this chat together: same ingredient twice, two medicines of the same type, "
                       "total paracetamol per day, once-a-week medicines, known risky pairs, and medicines saved earlier.",
    },
    {
        "name": "explain_why_given",
        "description": "Explain why each medicine in a result was most likely given, using what is written on the prescription "
                       "and the checked facts. Shows a 'Why was it given?' card. Call after reading a prescription, and when "
                       "the user asks why a medicine was given.",
        "parameters": {"type": "object", "properties": {"ref": {"type": "string", "description": "Result ref, e.g. r1"}},
                       "required": ["ref"]},
    },
    {
        "name": "explain_dose",
        "description": "Decode a dose instruction such as '1-0-1', 'BD after food', 'TDS x 5 days', 'HS' or 'SOS' into a plain "
                       "sentence, using fixed rules.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    },
    {
        "name": "ask_for_photo",
        "description": "Open the camera / photo picker in the app so the user can add a photo. Use when the user wants a "
                       "prescription or a medicine strip read but has not attached a photo.",
        "parameters": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["prescription", "medicine_pack"]}},
                       "required": ["kind"]},
    },
    {
        "name": "show_options",
        "description": "Show the three main options as big buttons: read a prescription, look up a medicine by name, find "
                       "cheaper same-salt medicines (generic and Jan Aushadhi). Use when the user is unsure what to do.",
    },
    {
        "name": "my_saved_medicines",
        "description": "Medicines the user saved earlier on this device (only if they switched history on).",
    },
    {
        "name": "show_emergency_help",
        "description": "Show emergency help (112) or free mental-health support (Tele-MANAS 14416) when the user describes "
                       "danger signs or thoughts of self-harm.",
        "parameters": {"type": "object", "properties": {"category": {"type": "string", "enum": sorted(EMERGENCY)}},
                       "required": ["category"]},
    },
]

# --------------------------------------------------------------------------- fixed replies (rules helper)
FB = {
    "hello": {"en": "Tell me what you need: I can read a prescription, explain any medicine, or find cheaper options with the same salt.",
              "hi": "बताइए क्या चाहिए: मैं पर्ची पढ़ सकता हूँ, कोई भी दवा समझा सकता हूँ, या उसी साल्ट की सस्ती दवा ढूँढ सकता हूँ।",
              "mr": "सांगा काय हवे आहे: मी प्रिस्क्रिप्शन वाचू शकतो, कोणतेही औषध समजावू शकतो, किंवा त्याच सॉल्टचे स्वस्त पर्याय शोधू शकतो."},
    "first": {"en": "Thanks for telling me. Pick what you'd like to do first, or just type your question.",
              "hi": "बताने के लिए धन्यवाद। पहले क्या करना है, चुनें — या सीधे अपना सवाल लिखें।",
              "mr": "सांगितल्याबद्दल धन्यवाद. आधी काय करायचे ते निवडा — किंवा थेट तुमचा प्रश्न लिहा."},
    "options": {"en": "Here's what I can do. Pick one, or just ask me anything.",
                "hi": "मैं ये कर सकता हूँ। एक चुनें, या सीधे कुछ भी पूछें।",
                "mr": "मी हे करू शकतो. एक निवडा, किंवा थेट काहीही विचारा."},
    "ask_photo_rx": {"en": "Sure! Take a clear photo of the prescription from straight above, or pick one from your gallery. I'll hide names and phone numbers before reading it.",
                     "hi": "ज़रूर! पर्ची की साफ़ फ़ोटो ठीक ऊपर से लें, या गैलरी से चुनें। पढ़ने से पहले मैं नाम और फ़ोन नंबर छिपा दूँगा।",
                     "mr": "नक्की! प्रिस्क्रिप्शनचा स्पष्ट फोटो अगदी वरून घ्या, किंवा गॅलरीतून निवडा. वाचण्यापूर्वी मी नावे आणि फोन नंबर लपवेन."},
    "ask_photo_strip": {"en": "Sure! Take a photo of the back of the strip or the box, where the medicine name and strength are printed.",
                        "hi": "ज़रूर! पत्ते के पीछे या डिब्बे की फ़ोटो लें, जहाँ दवा का नाम और ताक़त छपी हो।",
                        "mr": "नक्की! स्ट्रिपच्या मागच्या बाजूचा किंवा बॉक्सचा फोटो घ्या, जिथे औषधाचे नाव आणि ताकद छापलेली असते."},
    "ask_name": {"en": "Type the medicine name as it's printed on the strip: a brand or a salt, for example Dolo 650 or paracetamol.",
                 "hi": "दवा का नाम वैसे ही लिखें जैसे पत्ते पर छपा है: ब्रांड या साल्ट, जैसे Dolo 650 या paracetamol।",
                 "mr": "स्ट्रिपवर छापल्याप्रमाणे औषधाचे नाव लिहा: ब्रँड किंवा सॉल्ट, उदा. Dolo 650 किंवा paracetamol."},
    "ask_cheaper": {"en": "Which medicine? Type its name (for example Telma 40) and I'll find the same salt from cheaper brands and Jan Aushadhi.",
                    "hi": "कौन-सी दवा? उसका नाम लिखें (जैसे Telma 40), मैं सस्ते ब्रांड और जन औषधि में वही साल्ट ढूँढ दूँगा।",
                    "mr": "कोणते औषध? त्याचे नाव लिहा (उदा. Telma 40), मी स्वस्त ब्रँड आणि जन औषधीमध्ये तेच सॉल्ट शोधेन."},
    "cheaper_all": {"en": "Here are cheaper options with the same salt for the medicines in this chat.",
                    "hi": "इस बातचीत की दवाओं के लिए उसी साल्ट वाले सस्ते विकल्प ये हैं।",
                    "mr": "या संवादातील औषधांसाठी त्याच सॉल्टचे स्वस्त पर्याय हे आहेत."},
    "saved_none": {"en": "I checked these medicines against the ones saved on this device: no problems found by the checks.",
                   "hi": "मैंने इन दवाओं को इस डिवाइस पर सहेजी दवाओं के साथ जाँचा: जाँच में कोई समस्या नहीं मिली।",
                   "mr": "मी ही औषधे या डिव्हाइसवर जतन केलेल्या औषधांसोबत तपासली: तपासणीत कोणतीही अडचण आढळली नाही."},
    "saved_found": {"en": "I checked these medicines against the ones saved on this device. Please read the warnings above and show them to your doctor or pharmacist.",
                    "hi": "मैंने इन दवाओं को इस डिवाइस पर सहेजी दवाओं के साथ जाँचा। कृपया ऊपर की चेतावनियाँ पढ़ें और डॉक्टर या फ़ार्मासिस्ट को दिखाएँ।",
                    "mr": "मी ही औषधे या डिव्हाइसवर जतन केलेल्या औषधांसोबत तपासली. कृपया वरच्या सूचना वाचा आणि डॉक्टर किंवा फार्मासिस्टला दाखवा."},
    "read_n": {"en": "I read {n} medicine(s) from your photo.", "hi": "आपकी फ़ोटो से मैंने {n} दवा/दवाएँ पढ़ीं।",
               "mr": "तुमच्या फोटोतून मी {n} औषध(े) वाचली."},
    "see_alert": {"en": "Please read the warning at the top first.", "hi": "कृपया पहले ऊपर दी गई चेतावनी पढ़ें।",
                  "mr": "कृपया आधी वरची सूचना वाचा."},
    "more_info": {"en": "Tap More info on any medicine for details. Only your doctor can confirm why each one was given.",
                  "hi": "पूरी जानकारी के लिए किसी भी दवा पर 'और जानकारी' दबाएँ। हर दवा क्यों दी गई, यह पक्का केवल आपके डॉक्टर बता सकते हैं।",
                  "mr": "तपशीलासाठी कोणत्याही औषधावर 'अधिक माहिती' दाबा. प्रत्येक औषध का दिले, हे नक्की फक्त तुमचे डॉक्टर सांगू शकतात."},
    "ai_busy": {"en": "Google's AI is very busy right now, so I couldn't read the photo. Your photo is fine: please try again in a minute, or type the medicine names.",
                "hi": "Google का AI अभी बहुत व्यस्त है, इसलिए मैं फ़ोटो नहीं पढ़ सका। आपकी फ़ोटो ठीक है: कृपया एक मिनट बाद फिर कोशिश करें, या दवा के नाम लिखें।",
                "mr": "Google चे AI सध्या खूप व्यस्त आहे, त्यामुळे मला फोटो वाचता आला नाही. तुमचा फोटो ठीक आहे: कृपया एका मिनिटाने पुन्हा प्रयत्न करा, किंवा औषधांची नावे लिहा."},
    "read_fail": {"en": "I couldn't read that photo. Please try a clearer photo taken from straight above in good light, or type the medicine names.",
                  "hi": "मैं वह फ़ोटो नहीं पढ़ सका। कृपया अच्छी रोशनी में ठीक ऊपर से ली गई साफ़ फ़ोटो भेजें, या दवा के नाम लिखें।",
                  "mr": "मला तो फोटो वाचता आला नाही. कृपया चांगल्या प्रकाशात अगदी वरून घेतलेला स्पष्ट फोटो पाठवा, किंवा औषधांची नावे लिहा."},
    "did_you_mean": {"en": "I couldn't find that name exactly. Did you mean one of these?",
                     "hi": "यह नाम ठीक-ठीक नहीं मिला। क्या आपका मतलब इनमें से कोई है?",
                     "mr": "हे नाव नेमके सापडले नाही. तुम्हाला यापैकी एखादे म्हणायचे आहे का?"},
    "not_found": {"en": "I couldn't find that medicine in the list of Indian medicines. Please check the spelling on the strip, or show it to your pharmacist.",
                  "hi": "यह दवा भारतीय दवाओं की सूची में नहीं मिली। पत्ते पर लिखी स्पेलिंग जाँचें, या फ़ार्मासिस्ट को दिखाएँ।",
                  "mr": "हे औषध भारतीय औषधांच्या यादीत सापडले नाही. स्ट्रिपवरील स्पेलिंग तपासा, किंवा फार्मासिस्टला दाखवा."},
    "offline_help": {"en": "The AI is switched off right now, so I can't answer general questions. I can still look up medicines, compare prices and read the sample prescriptions. Type a medicine name, for example Dolo 650.",
                     "hi": "अभी AI बंद है, इसलिए सामान्य सवालों के जवाब नहीं दे सकता। दवाएँ खोजना, क़ीमतें मिलाना और नमूना पर्चियाँ पढ़ना अब भी काम करता है। कोई दवा का नाम लिखें, जैसे Dolo 650।",
                     "mr": "सध्या AI बंद आहे, त्यामुळे सामान्य प्रश्नांची उत्तरे देऊ शकत नाही. औषधे शोधणे, किमती तुलना करणे आणि नमुना प्रिस्क्रिप्शन वाचणे अजूनही चालते. औषधाचे नाव लिहा, उदा. Dolo 650."},
    "ai_failed": {"en": "I couldn't reach the AI just now, so this answer comes from the checked data only.",
                  "hi": "अभी AI से जुड़ नहीं सका, इसलिए यह जवाब केवल जाँची हुई जानकारी से है।",
                  "mr": "सध्या AI शी जोडता आले नाही, त्यामुळे हे उत्तर फक्त तपासलेल्या माहितीवरून आहे."},
    "used_for": {"en": "Used for", "hi": "किस लिए", "mr": "कशासाठी"},
    "sos": {"en": "This could be serious. Please call 112 now and follow the steps above.",
            "hi": "यह गंभीर हो सकता है। कृपया अभी 112 पर कॉल करें और ऊपर दिए कदम अपनाएँ।",
            "mr": "हे गंभीर असू शकते. कृपया आत्ताच 112 वर कॉल करा आणि वरील सूचना पाळा."},
    "support": {"en": "You don't have to face this alone. Please talk to someone now: Tele-MANAS 14416 is free, 24×7, in your language.",
                "hi": "आपको यह अकेले नहीं झेलना है। कृपया अभी किसी से बात करें: टेली-मानस 14416 मुफ़्त है, 24×7, आपकी भाषा में।",
                "mr": "तुम्हाला हे एकट्याने सहन करायची गरज नाही. कृपया आत्ताच कोणाशी तरी बोला: टेली-मानस 14416 मोफत आहे, 24×7, तुमच्या भाषेत."},
}

STATUS_FOR_AI = {
    "brand": "identified", "generic": "identified (generic name)", "ambiguous": "this name is used for different medicines - check the strip",
    "not_found": "not found in the database", "unclear": "could not be read clearly",
}
WHY_WORDS = re.compile(r"\b(?:why|reason|kyu|kyun|kyon|kashasathi|kasathi)\b|क्यों|कारण|का दिल|कशासाठी", re.I)
STOP = {
    "what", "which", "this", "that", "tablet", "tablets", "medicine", "medicines", "about", "with", "given", "used", "take",
    "taking", "have", "does", "when", "where", "there", "doctor", "prescription", "please", "tell", "explain", "dose", "dawa",
    "dawai", "goli", "kya", "kyu", "kyun", "hai", "kaise", "liye", "mujhe", "mera", "meri", "should", "could", "would", "food",
    "after", "before", "night", "morning", "daily", "days", "pain", "fever", "also", "same", "time", "together", "safe",
    "for", "the", "and", "can", "you", "why", "how", "was", "are", "not", "cheap", "cheaper", "cheapest", "generic", "generics",
    "jan", "aushadhi", "aushadi", "janaushadhi", "price", "prices", "cost", "mrp", "option", "options", "alternative",
    "alternatives", "substitute", "substitutes", "sasta", "sasti", "saste", "find", "show", "give", "salt", "brand", "brands",
    "read", "scan", "photo", "strip", "name", "search", "look", "lookup", "low", "lower", "rate", "kam", "daam", "wali",
}

# --------------------------------------------------------------------------- simple commands (EN / HI / MR / Hinglish)
_RX = r"(?:prescriptions?|parchi|parcha|purchi|perchi|\brx\b|doctor'?s? (?:slip|note|paper)|पर्ची|पर्चा|प्रिस्क्रिप्शन|प्रिस्क्रीप्शन|चिठ्ठी|चिट्ठी)"
_SNAP = r"(?:read|scan|upload|photo|picture|pic|snap|camera|click|padho|padh|parho|पढ़|पढो|पढ़ो|स्कैन|फ़ोटो|फोटो|कैमरा|वाच|स्कॅन|कॅमेरा)"
_EXPLAIN = r"(?:explain|understand|check|samjhao|samjha|dekho|समझा|देख|समजाव|तपास)"
_STRIP = r"(?:strips?|box|pack|packet|wrapper|patta|patti|पत्ता|पत्ते|पत्ती|स्ट्रिप|डिब्बा|डिब्बे|पाकीट|पॅक)"
_CHEAP = re.compile(
    r"\b(?:cheap|cheaper|cheapest|generic|generics|jan\s*aushad?h[iy]|janaushad?h[iy]|substitutes?|alternatives?|"
    r"same\s+(?:salt|ingredient|composition)|low(?:er)?\s+(?:cost|price)|afford\w*|price|prices|cost|mrp|sasta|sasti|saste|"
    r"kam\s+(?:daam|dam|kimat|keemat))\b|सस्ता|सस्ती|सस्ते|जेनेरिक|जनऔषधि|जन\s*औषधि|जन\s*औषधी|दाम|कीमत|क़ीमत|स्वस्त|किंमत",
    re.I)
_NAME_CMD = re.compile(
    r"^(?:(?:look\s*up|search|find|check)(?:\s+a|\s+the)?\s+medicines?(?:\s+by\s+name)?|medicine\s+name|name\s+of\s+(?:the\s+|a\s+)?medicine|"
    r"type\s+(?:a\s+|the\s+)?(?:medicine\s+)?name|dawa\s+(?:ka\s+naam|dhundo|khojo)|दवा\s+(?:का\s+नाम|खोजें|खोजो|ढूंढो|ढूँढो)|"
    r"औषधाचे\s+नाव|औषध\s+शोधा)\s*[.?!]*$", re.I)
_OPTIONS_CMD = re.compile(r"^(?:options?|menu|help|show\s+options|what\s+can\s+you\s+do|main\s+menu|मदद|मेनू|विकल्प\s+दिखाओ|पर्याय\s+दाखवा|मदत)\s*[.?!]*$", re.I)
_SAVE = re.compile(r"save money|saving|expensive|costly|too much money|mehe?nga|mehe?ngi|mahanga|महंग|पैसे बचा|बचत|महाग|पैसे वाचव", re.I)
_QUESTIONY = re.compile(r"\?|\b(?:is|are|why|how|does|do|should|safe|good|better|same|kya|kyu|kaise)\b|क्या|क्यों|कैसे|का\b|आहे का", re.I)


_FILLER = re.compile(r"\b(?:options?|for|of|the|an?|me|please|show|find|give|ke|ka|ki|ko|chahiye|batao|dikhao)\b|के|का|की|चे|साठी|दिखाओ|बताओ|विकल्प|पर्याय", re.I)


def command_name(text: str) -> str:
    """'Cheaper options for Dolo 650 Tablet' -> 'Dolo 650 Tablet' (the medicine part of a command)."""
    return re.sub(r"\s+", " ", _FILLER.sub(" ", _CHEAP.sub(" ", text or ""))).strip(" ,.?!-:")


def _short(name: str, args: dict) -> str:
    return str(args.get("name") or args.get("text") or args.get("ref") or args.get("category") or args.get("kind") or "")[:60]


def which_option(text: str) -> str | None:
    """Which of the three options fits a user's first message best (to highlight that button)."""
    low = (text or "").lower()
    if re.search(_RX, low, re.I):
        return "rx"
    if _CHEAP.search(low) or _SAVE.search(low):
        return "cheaper"
    if re.search(_STRIP, low, re.I) or re.search(r"\b(?:tablets?|medicines?|dawa|dawai|goli|goliyan)\b|दवा|गोली|औषध|गोळी", low, re.I):
        return "name"
    return None


# --------------------------------------------------------------------------- conversation memory
@dataclass
class ChatSession:
    sid: str
    contents: list = field(default_factory=list)   # what the model has seen (incl. its tool calls)
    results: dict = field(default_factory=dict)    # rid -> {"analysis", "kind", "views"}
    photos: dict = field(default_factory=dict)     # photo_id -> (image, fingerprint, kind); dropped once read
    numbers: set = field(default_factory=set)      # numbers the tools gave: the only numbers a reply may use
    n_photos: int = 0
    n_rx: int = 0
    model: str | None = None
    llm_ms: int = 0                                # time spent waiting for the AI in the current message
    last_used: float = field(default_factory=time.time)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def add_result(self, analysis: dict, kind: str) -> str:
        rid = f"r{len(self.results) + 1}"
        self.results[rid] = {"analysis": analysis, "kind": kind}
        return rid

    def meds_except(self, rid: str) -> list[dict]:
        return [m for r, v in self.results.items() if r != rid for m in v["analysis"].get("meds", []) if not m.get("unclear")]


class Sessions:
    def __init__(self):
        self._d: dict[str, ChatSession] = {}
        self._lock = threading.Lock()

    def get(self, sid: str | None) -> ChatSession:
        sid = re.sub(r"[^A-Za-z0-9_-]", "", sid or "")[:64] or uuid.uuid4().hex
        now = time.time()
        with self._lock:
            for k in [k for k, v in self._d.items() if now - v.last_used > SESSION_TTL]:
                del self._d[k]
            if sid not in self._d:
                self._d[sid] = ChatSession(sid)
            return self._d[sid]

    def drop(self, sid: str) -> None:
        with self._lock:
            self._d.pop(sid, None)


# --------------------------------------------------------------------------- one message = one turn
class _Turn:
    """Runs the tools for one user message and collects what the page should show."""

    def __init__(self, agent: "Agent", session: ChatSession, lang: str, history: list, use_ai: bool):
        self.agent, self.s, self.lang, self.history, self.use_ai = agent, session, lang, history, use_ai
        self.engine: Engine = agent.engine
        self.out: list[dict] = []
        self.rids: list[str] = []
        self.did_you_mean: list[str] = []
        self.not_found: list[str] = []
        self.mentioned: list[tuple[str, str]] = []  # (rid, med_id) of medicines asked about again
        self.cheaper: list[dict] = []                # price cards shown in this turn
        self.actions: list[str] = []                 # app actions the AI asked for (open camera, show options)
        self.timings: list[dict] = []                # how long each tool took (shown in "How I worked this out")
        self.use_saved = False                       # check against saved medicines only when asked

    # ---------------------------------------------------------------- plumbing
    def flush(self) -> Iterator[dict]:
        while self.out:
            yield self.out.pop(0)

    def note_numbers(self, obj) -> None:
        self.s.numbers |= numbers_in_text(json.dumps(obj, ensure_ascii=False) if not isinstance(obj, str) else obj)

    def call(self, name: str, args: dict) -> dict:
        t0 = time.perf_counter()
        res = self._call(name, args)
        ev = {"type": "timing", "tool": name, "ms": int((time.perf_counter() - t0) * 1000)}
        meta = (self.s.results.get(res.get("ref", "")) or {}).get("analysis", {}).get("meta") if isinstance(res, dict) else None
        if name == "read_photo" and meta:
            ev.update(ai_read_ms=meta.get("read_ms"), match_ms=meta.get("match_ms"), reader=meta.get("provider"),
                      from_cache=bool(meta.get("from_cache")))
        self.timings.append(ev)
        self.out.append(ev)
        return res

    def _call(self, name: str, args: dict) -> dict:
        fn = getattr(self, "tool_" + name, None)
        if fn is None:
            return {"error": f"unknown tool {name}"}
        try:
            res = fn(**{k: v for k, v in (args or {}).items() if isinstance(k, str)})
        except TypeError as e:
            res = {"error": f"bad arguments: {e}"}
        except Exception as e:  # a tool must never crash the chat
            res = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
        self.note_numbers(res)
        return res

    @property
    def saved(self) -> list:
        """Medicines saved on the device from EARLIER chats: only used when the user asks to check against them."""
        return self.history if self.use_saved else []

    def _publish(self, analysis: dict, kind: str) -> str:
        rid = self.s.add_result(analysis, kind)
        views = self.engine.views(analysis, session_meds=self.s.meds_except(rid), history=self.saved)
        self.s.results[rid]["views"] = views
        entry = hist.make_entry({**analysis, "alerts": views["en"]["alerts"]}, views["en"]["cards"])
        self.out.append({"type": "result", "rid": rid, "kind": kind, "analysis": analysis, "views": views,
                         "meta": analysis.get("meta") or {}, "history_entry": entry})
        self.rids.append(rid)
        return rid

    def _med_for_ai(self, rid: str, c_en: dict, c_loc: dict) -> dict:
        return {
            "ref": f"{rid}:{c_en['med_id']}",
            "written_as": c_en.get("written_as"),
            "identified_as": c_en["title"] if c_en["status"] not in {"unclear", "not_found"} else None,
            "status": STATUS_FOR_AI.get(c_en["status"], c_en["status"]),
            "match": c_en["confidence"],
            "maker": c_en.get("manufacturer"),
            "contains": c_en["contains"],
            "what_it_is": [f"{n}: {cls}" for n, cls in c_en["what_it_is"]],
            "used_for": [f"{n}: {u}" for n, u in c_en["used_for"]],
            "key_warnings": c_en["key_warnings"],
            "how_to_take": c_loc.get("how_to_take") or None,
            "possible_reading": c_en.get("possible_reading"),
            "checked_facts": "yes" if c_en["facts"] else (
                "none in our fact sheets: the card shows a short AI summary labelled as such. You may describe in one "
                "sentence what kind of medicine it is and what it is commonly used for, as general information, and "
                "say the pharmacist can confirm. No doses."),
        }

    def _summary_for_ai(self, rid: str) -> dict:
        r = self.s.results[rid]
        a, v = r["analysis"], r["views"]
        loc = {c["med_id"]: c for c in v[self.lang]["cards"]}
        out = {
            "ref": rid,
            "source": {"prescription": "prescription photo", "medicine_pack": "strip/box photo", "typed": "typed name"}[r["kind"]],
            "medicines": [self._med_for_ai(rid, c, loc[c["med_id"]]) for c in v["en"]["cards"]],
            "alerts": [x["text"] for x in v[self.lang]["alerts"]],
            "database": "about 2.5 lakh Indian medicines (252,473 products)",
            "shown_to_user": "medicine cards with dose pictures and alerts",
        }
        if r["kind"] != "typed":
            out.update(written_complaint=a.get("diagnosis"), advice_written=a.get("advice"), image_quality=a.get("image_quality"))
        if (a.get("meta") or {}).get("from_cache"):
            out["note"] = "Demo mode: this is the saved reading of a made-up sample image."
        return out

    def _find_existing(self, title: str) -> tuple[str, str] | None:
        for rid, r in self.s.results.items():
            for c in r.get("views", {}).get("en", {}).get("cards", []):
                if c["title"] == title and c["status"] not in {"unclear", "not_found"}:
                    return rid, c["med_id"]
        return None

    # ---------------------------------------------------------------- tools
    def tool_read_photo(self, photo_id: str = "") -> dict:
        p = self.s.photos.pop(photo_id, None)
        if p is None and len(self.s.photos) == 1:  # the model mistyped the id; there is only one photo anyway
            p = self.s.photos.pop(next(iter(self.s.photos)))
        if p is None:
            return {"error": "No photo is attached to this message."}
        img, fingerprint, kind = p
        if kind == "prescription":
            self.s.n_rx += 1
        tag = f"Prescription {self.s.n_rx}" if kind == "prescription" else "Strip photo"
        analysis = self.engine.analyze_image(img, kind=kind, source_tag=tag, fingerprint=fingerprint)
        if not analysis.get("ok"):
            err = analysis.get("error") or "unknown problem"
            ai_down = is_busy(err) or is_timeout(err)
            key = "ai_busy" if ai_down else "read_fail"
            self.out.append({"type": "notice", "level": "err", "text": FB[key][self.lang], "detail": err})
            hint = ("The AI service is busy right now: suggest trying again in a minute, or typing the names." if ai_down
                    else "Suggest a clearer photo from straight above, or typing the names.")
            return {"error": f"The photo could not be read ({err}). {hint}", "fail_key": key}
        if not analysis.get("meds"):
            self.out.append({"type": "notice", "level": "warn", "text": t("nothing_found", self.lang)})
            return {"error": "No medicines could be read from this photo.", "document_type": analysis.get("document_type")}
        return self._summary_for_ai(self._publish(analysis, kind))

    def tool_find_medicine(self, name: str = "") -> dict:
        name = (name or "").strip()[:80]
        if not name:
            return {"error": "empty name"}
        analysis = self.engine.analyze_typed(name)
        status = analysis["meds"][0]["ident"]["status"]
        if status == "not_found":
            sugg = [x["label"] for x in self.engine.db.suggest(name)[:4]]
            if sugg:
                self.did_you_mean += [s for s in sugg if s not in self.did_you_mean]
                self.out.append({"type": "didyoumean", "query": name, "options": sugg})
            else:
                self.not_found.append(name)
            return {"found": False, "query": name, "did_you_mean": sugg,
                    "note": "Not in the Indian medicine database. Do not guess what it is."}
        title = analysis["meds"][0]["ident"].get("product_name")
        existing = self._find_existing(title) if title else None
        if existing:  # already on screen: don't show the same card twice
            rid, mid = existing
            if (rid, mid) not in self.mentioned:
                self.mentioned.append((rid, mid))
            r = self.s.results[rid]
            c_en = next(c for c in r["views"]["en"]["cards"] if c["med_id"] == mid)
            c_loc = next(c for c in r["views"][self.lang]["cards"] if c["med_id"] == mid)
            return {"already_shown": True, "medicine": self._med_for_ai(rid, c_en, c_loc)}
        return self._summary_for_ai(self._publish(analysis, "typed"))

    def tool_medicine_details(self, ref: str = "", topic: str = "all") -> dict:
        rid, _, mid = (ref or "").partition(":")
        r = self.s.results.get(rid)
        if r is None:
            return {"error": "unknown ref; use a ref from an earlier tool result, like r1:m0"}
        cards = self.engine.build_cards(r["analysis"], "en", use_ai=False, fetch_fda=True)["cards"]
        c = next((x for x in cards if x["med_id"] == mid), cards[0] if cards else None)
        if c is None:
            return {"error": "no medicine in that result"}
        keys = {"precautions": (".warn", ".class"), "side_effects": (".se",), "get_help": (".help",), "tips": (".tip",)}.get(topic)
        facts = [{"id": f"{rid}:{f['id']}", "text": f["text"]} for f in c["facts"] if not keys or any(k in f["id"] for k in keys)]
        out = {"ref": f"{rid}:{c['med_id']}", "name": c["title"], "key_warnings": c["key_warnings"], "facts": facts,
               "sources": [s.get("title") for s in c["sources"]]}
        if not c["facts"]:
            out["note"] = "No checked facts for this medicine: say you don't know and suggest the pharmacist."
        return out

    def tool_check_together(self) -> dict:
        analyses = [r["analysis"] for r in self.s.results.values()]
        names = [m["label"] for a in analyses for m in a.get("meds", []) if not m.get("unclear")]
        if len(names) < 2 and not self.saved:
            return {"note": "Fewer than two medicines so far, nothing to compare.", "medicines": names}
        per_lang = {lang: self.engine.alerts_all(analyses, lang, self.saved) for lang in LANGS}
        self.out.append({"type": "alerts", "alerts": per_lang, "checked": names})
        found = per_lang[self.lang]
        return {"medicines_checked": names, "alerts": [a["text"] for a in found],
                "result": "the rule checks found these problems" if found else "the rule checks found no problems"}

    def tool_explain_why_given(self, ref: str = "") -> dict:
        rid = (ref or "").split(":")[0]
        if rid not in self.s.results:
            rx = [k for k, v in self.s.results.items() if v["kind"] == "prescription"] or list(self.s.results)
            if not rx:
                return {"error": "Nothing has been read yet."}
            rid = rx[-1]
        analysis = self.s.results[rid]["analysis"]
        per_lang = {lg: self.engine.why_given(analysis, lg, rid, use_ai=False) for lg in LANGS}
        why = self.engine.why_given(analysis, self.lang, rid, use_ai=True) if self.use_ai else per_lang[self.lang]
        per_lang[self.lang] = why
        self.s.results[rid]["why"] = per_lang
        self.out.append({"type": "why", "rid": rid, "per_lang": per_lang})
        return {"ref": rid, "overall": why["overall"],
                "items": [{"name": i["title"], "reason": i["reason"], "basis": i["basis"]} for i in why["items"]],
                "shown_to_user": "a 'Why was it given?' card"}

    def tool_explain_dose(self, text: str = "") -> dict:
        text = (text or "").strip()[:80]
        if not text:
            return {"error": "empty"}
        s = parse_sig(text)
        return {"code": text, "meaning": schedule_text(s, self.lang), "not_understood": s.unparsed,
                "note": "Decoded by fixed rules. Quote the meaning exactly."}

    def tool_my_saved_medicines(self) -> dict:
        self.use_saved = True   # the user asked about them: later checks in this message may use them
        if not self.history:
            return {"saved": [], "note": "History is off or empty on this device."}
        return {"saved": [{"date": h.get("date"), "medicines": [m.get("label") for m in h.get("medicines", [])]}
                          for h in self.history[:10]]}

    def tool_show_emergency_help(self, category: str = "cardiac") -> dict:
        cat = category if category in EMERGENCY else "cardiac"
        self.out.append({"type": "emergency", "messages": {lang: emergency_messages([cat], lang) for lang in LANGS}})
        return {"shown": True, "category": cat}

    def tool_find_cheaper_options(self, name: str = "") -> dict:
        alts: Alternatives = self.agent.alts
        name = (name or "").strip()[:80]
        targets: list[tuple[str, Identification]] = []
        if not name or name.lower() in {"all", "every", "everything", "sab", "sabhi", "सब", "सभी", "सर्व"}:
            seen = set()
            for r in self.s.results.values():
                for m in r["analysis"].get("meds", []):
                    if m.get("unclear") or not m.get("ident"):
                        continue
                    ident = Identification.from_dict(m["ident"])
                    if not ident.found:
                        continue
                    k = (comp_key_of(ident.ingredients), ident.form)
                    if k not in seen:
                        seen.add(k)
                        targets.append((ident.product_name or m.get("label") or "", ident))
            if not targets:
                return {"error": "No medicines in this chat yet. Ask the user which medicine (name on the strip)."}
        else:
            db = self.engine.db
            key = brand_key(name)[0]
            if not re.search(r"\d", name) and key in db.salt_names:   # a salt without a strength: ask which strength
                ident = Identification(query=name, status="generic", ingredients=[Ingredient(key=key, name=db.salt_names[key])])
            else:
                ident = db.identify(name)
            if not ident.found:
                sugg = [x["label"] for x in self.engine.db.suggest(name)[:4]]
                if sugg:
                    self.out.append({"type": "didyoumean", "query": name, "options": sugg, "intent": "cheaper"})
                    self.did_you_mean += [s for s in sugg if s not in self.did_you_mean]
                else:
                    self.not_found.append(name)
                return {"found": False, "query": name, "did_you_mean": sugg,
                        "note": "Not in the Indian medicine database. Do not guess."}
            targets = [(name, ident)]
        items = [alts.find(ident, q) for q, ident in targets[:6]]
        self.out.append({"type": "alternatives", "items": items, "summary": {lg: [alts.summary(x, lg) for x in items] for lg in LANGS}})
        self.cheaper += items
        return {"price_cards": [alts.for_ai(x) for x in items]}

    def tool_ask_for_photo(self, kind: str = "prescription") -> dict:
        kind = kind if kind in {"prescription", "medicine_pack"} else "prescription"
        self.out.append({"type": "action", "action": "open_photo", "kind": kind})
        self.actions.append("open_photo")
        return {"shown": "The app opened the camera and gallery picker for the user. Say one short, friendly line."}

    def tool_show_options(self) -> dict:
        self.out.append({"type": "options", "highlight": None})
        self.actions.append("options")
        return {"shown": "Three buttons are on screen: read a prescription, look up a medicine, cheaper same-salt options."}

    # ---------------------------------------------------------------- a safe reply written by rules
    def _card_line(self, c: dict, lang: str | None = None) -> str:
        lang = lang or self.lang
        if not c["what_it_is"]:
            return f"**{c['title']}**: {t('no_kb', lang)}"
        what = "; ".join(cls if len(c["what_it_is"]) == 1 else f"{n}: {cls}" for n, cls in c["what_it_is"])
        used = " ".join(u for _, u in c["used_for"])
        return f"**{c['title']}**: {what}. {FB['used_for'][lang]}: {used}"

    def rules_answer(self) -> dict:
        texts = {lg: self.fallback_text(lg) or FB["hello"][lg] for lg in LANGS}
        return {"type": "answer", "text": texts[self.lang], "texts": texts, "by": "rules"}

    def fallback_text(self, lang: str | None = None) -> str:
        lang = lang or self.lang
        parts: list[str] = []
        for rid, mid in self.mentioned:
            c = next((x for x in self.s.results[rid]["views"][lang]["cards"] if x["med_id"] == mid), None)
            if c:
                parts.append(self._card_line(c, lang))
        for rid in self.rids:
            r = self.s.results[rid]
            v = r["views"][lang]
            if r["kind"] == "typed":
                parts.extend(self._card_line(c, lang) for c in v["cards"])
            else:
                n = len([c for c in v["cards"] if c["status"] in {"brand", "generic", "ambiguous"}])
                parts.append(FB["read_n"][lang].format(n=n))
            if any(a["level"] == "urgent" for a in v["alerts"]):
                parts.append(FB["see_alert"][lang])
        if len(self.cheaper) == 1:
            parts.append(self.agent.alts.summary(self.cheaper[0], lang))
        elif self.cheaper:
            parts.append(FB["cheaper_all"][lang])
        if self.rids or self.mentioned:
            parts.append(FB["more_info"][lang])
        elif self.did_you_mean and not self.cheaper:
            parts.append(FB["did_you_mean"][lang])
        elif self.not_found:
            parts.append(FB["not_found"][lang])
        return " ".join(parts)


def fb(key: str, lang: str, by: str = "rules") -> dict:
    """A fixed reply in the user's language, with all three languages for the language buttons."""
    return {"type": "answer", "text": FB[key][lang], "texts": {lg: FB[key][lg] for lg in LANGS}, "by": by}


# --------------------------------------------------------------------------- the agent
class Agent:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.settings = engine.settings
        self.alts = Alternatives(engine.db)
        self.models = list(self.settings.gemini_models)
        self._no_tools = False      # set if a model rejects our tool list: then it still chats, without tools
        self._client = None
        self._types = None
        if self.settings.gemini_api_key and self.settings.llm_provider in ("auto", "gemini"):
            try:
                from google import genai
                from google.genai import types

                self._types = types
                self._client = genai.Client(api_key=self.settings.gemini_api_key,
                                            http_options=types.HttpOptions(timeout=int(self.settings.request_timeout * 1000)))
            except Exception as e:  # pragma: no cover - missing package
                print(f"[MedSahayak] chat agent unavailable: {e}")
        self._decls = None

    @property
    def ai_ready(self) -> bool:
        return self._client is not None

    # ---------------------------------------------------------------- commands
    def detect(self, text: str, session: ChatSession) -> tuple[str | None, list[str]]:
        """Recognise simple commands. Returns (command, medicine names) or (None, [])."""
        low = re.sub(r"\s+", " ", (text or "").lower()).strip(" .!")
        if not low:
            return None, []
        words = len(low.split())
        if _OPTIONS_CMD.match(low):
            return "options", []
        if _NAME_CMD.match(low):
            return "ask_name", []
        has_rx = any(v["kind"] == "prescription" for v in session.results.values())
        if words <= 7 and re.search(_RX, low, re.I) and not _CHEAP.search(low) and not WHY_WORDS.search(low):
            if re.search(_SNAP, low, re.I) or words <= 2 or (re.search(_EXPLAIN, low, re.I) and not has_rx):
                return "photo_rx", []
        if words <= 7 and re.search(_STRIP, low, re.I) and re.search(_SNAP, low, re.I) and not _CHEAP.search(low):
            return "photo_strip", []
        if _CHEAP.search(low):
            whole = command_name(text)
            names = self.names_in(_CHEAP.sub(" ", low))
            if names and 0 < len(whole.split()) <= 4:
                return "cheaper", [whole]          # keep the strength: "Paracetamol 650mg", not just "paracetamol"
            if names:
                return "cheaper", names[:4]
            if words <= 5 and not _QUESTIONY.search(re.sub(r"jan\s*aushad?h[iy]", "", low)):
                return ("cheaper_all" if any(r["analysis"].get("meds") for r in session.results.values()) else "ask_cheaper"), []
        return None, []

    # ---------------------------------------------------------------- entry point
    def run(self, session: ChatSession, text: str, lang: str = "en", photo: Image.Image | None = None,
            photo_kind: str = "prescription", fingerprint: str | None = None, history: list | None = None,
            intent: str = "", first: bool = False) -> Iterator[dict]:
        lang = lang if lang in LANGS else "en"
        text = (text or "").strip()[:1000]
        info: dict = {"path": None, "tools": [], "error": ""}
        t0 = time.perf_counter()
        with session.lock:
            session.last_used = time.time()
            # 1) danger words are answered by rules, before any AI sees the message
            flags = detect_red_flags(text)
            if flags:
                yield {"type": "step", "key": "safety"}
                yield {"type": "emergency", "messages": {lg: emergency_messages(flags, lg) for lg in LANGS}}
                yield fb("support" if "suicide" in flags else "sos", lang)
                diag.run(path="safety", ms=int((time.perf_counter() - t0) * 1000))
                return
            pid = None
            if photo is not None:
                session.n_photos += 1
                pid = f"p{session.n_photos}"
                session.photos[pid] = (photo, fingerprint, photo_kind if photo_kind in {"prescription", "medicine_pack"} else "prescription")
            session.llm_ms = 0
            try:
                yield from self._dispatch(session, text, lang, pid, history or [], intent, first, info)
                yield {"type": "timing", "key": "total", "ms": int((time.perf_counter() - t0) * 1000), "ai_ms": session.llm_ms}
            finally:
                session.photos.clear()  # photos are never kept after the message that brought them
                diag.run(path=info["path"], intent=info.get("intent") or "", first=bool(first), photo=bool(pid),
                         model=session.model if info["path"] in ("ai", "ai+tool") else None, tools=info["tools"][:8],
                         timings=[{k: v for k, v in t.items() if k != "type"} for t in info.get("timings", [])][:10],
                         agent_ai_ms=session.llm_ms, error=info["error"], ms=int((time.perf_counter() - t0) * 1000))

    def _dispatch(self, s: ChatSession, text: str, lang: str, pid: str | None, history: list, intent: str, first: bool,
                  info: dict) -> Iterator[dict]:
        turn = _Turn(self, s, lang, history, use_ai=self.ai_ready)
        info["timings"] = turn.timings
        cmd, names = (None, [])
        if not pid:
            if intent in {"lookup", "cheaper"} and text:
                cmd, names = intent, [command_name(text) or text]
            elif intent in {"photo_rx", "photo_strip", "options", "ask_name", "ask_cheaper", "cheaper_all", "check_saved"}:
                cmd = intent
            else:
                cmd, names = self.detect(text, s)
        info["intent"] = cmd or ""

        # 2) instant commands: no AI needed, nothing to wait for
        if cmd in {"photo_rx", "photo_strip"}:
            info["path"] = "command"
            kind = "prescription" if cmd == "photo_rx" else "medicine_pack"
            yield {"type": "action", "action": "open_photo", "kind": kind}
            yield fb("ask_photo_rx" if cmd == "photo_rx" else "ask_photo_strip", lang)
            return
        if cmd == "options":
            info["path"] = "command"
            yield {"type": "options", "highlight": None}
            yield fb("options", lang)
            return
        if cmd in {"ask_name", "ask_cheaper"}:
            info["path"] = "command"
            yield {"type": "action", "action": "await", "mode": "lookup" if cmd == "ask_name" else "cheaper"}
            yield fb(cmd, lang)
            return

        if cmd == "check_saved":
            info["path"] = "command"
            turn.use_saved = True
            yield {"type": "step", "key": "tool", "tool": "check_together", "arg": ""}
            res = turn.call("check_together", {})
            info["tools"].append("check_together")
            yield from turn.flush()
            key = "saved_none" if not res.get("alerts") else "saved_found"
            yield fb(key, lang)
            return

        # 3) commands with a medicine: run the tool at once (the card appears immediately), then let the AI comment
        if cmd in {"lookup", "cheaper", "cheaper_all"}:
            tool = "find_medicine" if cmd == "lookup" else "find_cheaper_options"
            results = []
            for name in (names or ["all"])[:4]:
                yield {"type": "step", "key": "tool", "tool": tool, "arg": name}
                results.append(turn.call(tool, {"name": name}))
                info["tools"].append(tool)
                yield from turn.flush()
            if not results:
                return
            yield from self._comment(turn, text, tool, results, first, info)
            if first:
                yield {"type": "options", "highlight": None}
            return

        # 4) a photo: no need to ask the AI what to do first. Read it at once (cards appear as soon as the photo is read),
        #    run the checks, then one AI call writes the reply while another explains "why" in parallel.
        if pid and self.ai_ready:
            try:
                info["path"] = "ai+photo"
                yield from self._photo_turn(turn, text, pid, info)
            except Exception as e:
                info["path"], info["error"] = "rules_fallback", f"{type(e).__name__}: {str(e)[:200]}"
                yield from turn.flush()
                yield {"type": "step", "key": "fallback", "detail": diag.scrub(info["error"], 160)}
                turn.use_ai = False
                yield from self._rules(turn, text, pid if pid in s.photos else None, offline=False)
            return

        # 5) everything else: the AI agent decides (or the rules helper if the AI is off)
        if not self.ai_ready:
            info["path"] = "rules"
            yield from self._rules(turn, text, pid, offline=True, first=first)
            return
        pre: list[dict] = []
        for name in self.names_in(text)[:3]:   # medicine names in the question: look them up now, not after an AI round
            yield {"type": "step", "key": "tool", "tool": "find_medicine", "arg": name}
            pre.append(turn.call("find_medicine", {"name": name}))
            info["tools"].append("find_medicine")
            yield from turn.flush()
        try:
            info["path"] = "ai"
            yield from self._agent(turn, text, pid, first, info, prefetched=pre)
        except Exception as e:  # AI unreachable mid-way: finish with the rules helper, keep what was already shown
            info["path"], info["error"] = "rules_fallback", f"{type(e).__name__}: {str(e)[:200]}"
            yield from turn.flush()
            yield {"type": "step", "key": "fallback", "detail": diag.scrub(info["error"], 160)}
            turn.use_ai = False
            yield from self._rules(turn, text, pid if pid in s.photos else None, offline=False, first=first)
            return
        if first and not turn.actions:
            yield {"type": "options", "highlight": which_option(text)}

    # ---------------------------------------------------------------- AI path
    def _schema(self, js: dict):
        """Our small JSON schemas -> the classic Gemini Schema type (accepted by every Gemini model)."""
        types = self._types
        kind = {"object": "OBJECT", "string": "STRING", "array": "ARRAY", "integer": "INTEGER", "number": "NUMBER",
                "boolean": "BOOLEAN"}[js.get("type", "string")]
        kw = {"type": kind}
        if js.get("description"):
            kw["description"] = js["description"]
        if js.get("enum"):
            kw["enum"] = list(js["enum"])
        if kind == "OBJECT":
            kw["properties"] = {k: self._schema(v) for k, v in js.get("properties", {}).items()}
            if js.get("required"):
                kw["required"] = list(js["required"])
        return types.Schema(**kw)

    def _tools(self):
        types = self._types
        if self._decls is None:
            decls = []
            for spec in TOOL_SPECS:
                kw = {"name": spec["name"], "description": spec["description"]}
                if "parameters" in spec:
                    kw["parameters"] = self._schema(spec["parameters"])
                decls.append(types.FunctionDeclaration(**kw))
            self._decls = [types.Tool(function_declarations=decls)]
        return self._decls

    def _config(self, model: str, lang: str, allow_tools: bool, thinking: bool = True, timeout: float | None = None):
        types = self._types
        kw = dict(system_instruction=AGENT_SYSTEM.replace("{language_name}", LANG_NAME[lang]),
                  http_options=timeout_options(types, timeout or TEXT_TIMEOUT_S))
        if not self._no_tools:
            kw.update(tools=self._tools(),
                      tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO" if allow_tools else "NONE")),
                      automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        level = (self.settings.gemini_thinking or "").lower()
        if thinking and level and level != "default":
            if model.startswith(("gemini-3", "gemini-4")):
                kw["thinking_config"] = types.ThinkingConfig(thinking_level=level)
            elif model.startswith("gemini-2.5-flash"):
                kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        return types.GenerateContentConfig(**kw)

    def _generate(self, s: ChatSession, lang: str, allow_tools: bool = True):
        healthy = HEALTH.order(self.models)
        order = ([s.model] if s.model in healthy else []) + [m for m in healthy if m != s.model]
        last: Exception | None = None
        waits, budget = busy_waits(), chat_budget()
        while True:
            busy: list[str] = []
            for model in order:
                thinking = True
                for _attempt in range(3):
                    if not budget.allows():
                        break                     # out of time: the rules helper answers instead
                    t0 = time.perf_counter()
                    try:
                        cfg = self._config(model, lang, allow_tools, thinking, timeout=min(TEXT_TIMEOUT_S, budget.left()))
                        resp = self._client.models.generate_content(model=model, contents=s.contents, config=cfg)
                        cand = (resp.candidates or [None])[0]
                        if cand is None or cand.content is None:
                            raise RuntimeError(f"empty reply (finish reason: {getattr(cand, 'finish_reason', None)})")
                        s.model = model
                        s.llm_ms += int((time.perf_counter() - t0) * 1000)
                        HEALTH.ok(model, time.perf_counter() - t0)
                        if not cand.content.role:
                            cand.content.role = "model"
                        return cand.content
                    except Exception as e:
                        last = e
                        msg = str(e)
                        bad_request = "400" in msg or "INVALID_ARGUMENT" in msg
                        if thinking and "thinking" in msg.lower() and bad_request:
                            thinking = False
                            continue
                        if bad_request and not self._no_tools and any(w in msg.lower() for w in ("function", "tool", "schema")):
                            self._no_tools = True   # this model can't take our tool list: keep chatting without tools
                            diag.check("agent_tools", state="disabled", detail=msg)
                            continue
                        kind = HEALTH.failed(model, e)
                        if s.model == model and kind in ("dead", "slow"):
                            s.model = None
                        if is_busy(e):
                            busy.append(model)
                        break                     # missing, overloaded or too slow: ask the next model at once
            if not busy or not waits or not budget.allows(waits[0]):
                break
            time.sleep(waits.pop(0))              # every model was busy or missing: wait a moment, then retry the busy ones
            order = busy
        if not budget.allows():
            raise RuntimeError(f"AI unavailable: {diag.scrub(out_of_time(last), 200)}")
        raise RuntimeError(f"AI unavailable: {type(last).__name__}: {diag.scrub(str(last), 200)}")

    def ping(self) -> dict:
        """One tiny request with the real chat settings (tools included), run once at start-up."""
        if not self.ai_ready:
            return {"state": "off"}
        s = ChatSession("ping")
        s.contents = [self._types.Content(role="user", parts=[self._types.Part.from_text(text="Reply with one word: ok")])]
        t0 = time.perf_counter()
        try:
            content = self._generate(s, "en", allow_tools=True)
            out = {"state": "ok", "model": s.model, "seconds": round(time.perf_counter() - t0, 1),
                   "tools": "off" if self._no_tools else "on", "reply": self._text_of(content)[:20]}
        except Exception as e:
            out = {"state": "error", "detail": diag.scrub(str(e), 300)}
        out["models"] = HEALTH.report()
        diag.check("agent", **out)
        return out

    @staticmethod
    def _text_of(content) -> str:
        return "".join(p.text for p in (content.parts or []) if getattr(p, "text", None) and not getattr(p, "thought", False)).strip()

    def _trim(self, s: ChatSession) -> None:
        """Keep the model's memory short, cutting only at the start of a user's own message."""
        if len(s.contents) <= MAX_CONTENTS:
            return
        cut = len(s.contents) - MAX_CONTENTS
        while cut < len(s.contents):
            c = s.contents[cut]
            if c.role == "user" and c.parts and all(getattr(p, "text", None) for p in c.parts):
                break
            cut += 1
        s.contents = s.contents[cut:]

    def _checked(self, turn: _Turn, final: str) -> Iterator[dict]:
        """Run the safety check on a reply; one rewrite if it fails; else a rule-written reply. Yields steps, then
        returns the final text through StopIteration.value."""
        types = self._types
        s = turn.s
        ok, why = agent_text_is_safe(final, s.numbers)
        if ok:
            return final
        yield {"type": "step", "key": "guard_retry", "detail": why}
        s.contents.append(types.Content(role="user", parts=[types.Part.from_text(
            text=f"[App safety check: your last reply was blocked ({why}). Rewrite it without medicine amounts or schedules "
                 "that are not on the prescription, and without telling anyone to stop, skip or change a medicine.]")]))
        retry = ""
        try:
            content = self._generate(s, turn.lang, allow_tools=False)
            if content.parts:
                s.contents.append(content)
                retry = self._text_of(content)
        except RuntimeError:
            pass
        ok, why = agent_text_is_safe(retry, s.numbers)
        if ok and retry:
            return retry
        yield {"type": "step", "key": "guard_replaced", "detail": why}
        return turn.fallback_text() or FB["hello"][turn.lang]

    def _user_content(self, turn: _Turn, text: str, note: str = ""):
        masked = redact_text(text)[0] if text else ""
        turn.s.numbers |= numbers_in_text(text)
        return self._types.Content(role="user", parts=[self._types.Part.from_text(text=(note + (masked or "(photo only)")).strip())])

    def _agent(self, turn: _Turn, text: str, pid: str | None, first: bool, info: dict,
               prefetched: list | None = None) -> Iterator[dict]:
        types = self._types
        s = turn.s
        note = ""
        if pid:
            kind = s.photos[pid][2]
            what = "prescription" if kind == "prescription" else "medicine strip or box"
            note = f"[A photo of a {what} is attached: photo_id={pid}. Personal details were blacked out on the device.]\n"
        elif first:
            note = ("[This is the user's first message: they are telling you what they need. Reply warmly in 1-3 short "
                    "sentences that acknowledge it, answer briefly if they asked something, and say which of the three "
                    "options fits best. Do not call ask_for_photo or show_options now: the app shows the three option "
                    "buttons under your reply.]\n")
        if prefetched:
            note += ("[The app already looked up the medicines named in this message and showed their cards. Results: "
                     + json.dumps(prefetched, ensure_ascii=False, default=str)[:9000]
                     + "\nUse these facts; call another tool only if the question needs more (details, prices, doses).]\n")
        s.contents.append(self._user_content(turn, text, note))
        self._trim(s)

        final = ""
        for step in range(MAX_STEPS):
            yield {"type": "step", "key": "thinking" if step == 0 else "next"}
            content = self._generate(s, turn.lang)
            if not content.parts:
                break
            s.contents.append(content)
            calls = [p.function_call for p in content.parts if getattr(p, "function_call", None)]
            if not calls:
                final = self._text_of(content)
                break
            responses = []
            for fc in calls:
                args = dict(fc.args or {})
                info["tools"].append(fc.name)
                yield {"type": "step", "key": "tool", "tool": fc.name, "arg": _short(fc.name, args)}
                result = turn.call(fc.name, args)
                yield from turn.flush()
                responses.append(types.Part.from_function_response(name=fc.name, response={"result": result}, id=fc.id))
            s.contents.append(types.Content(role="user", parts=responses))

        if not final:
            final = turn.fallback_text() or FB["hello"][turn.lang]
            yield {"type": "step", "key": "rules_text"}
        final = yield from self._checked(turn, final)
        yield {"type": "answer", "text": final, "by": "ai", "model": s.model}

    def _photo_turn(self, turn: _Turn, text: str, pid: str, info: dict) -> Iterator[dict]:
        s = turn.s
        yield {"type": "step", "key": "tool", "tool": "read_photo", "arg": ""}
        res = turn.call("read_photo", {"photo_id": pid})
        info["tools"].append("read_photo")
        yield from turn.flush()
        if "error" in res:
            yield fb(res.get("fail_key", "read_fail"), turn.lang)
            return
        rid = res["ref"]
        box: dict = {}
        worker = None
        if s.results[rid]["kind"] == "prescription":
            yield {"type": "step", "key": "tool", "tool": "explain_why_given", "arg": rid}
            turn.use_ai = False                      # the instant, rule-based card first...
            why = turn.call("explain_why_given", {"ref": rid})
            turn.use_ai = True
            info["tools"].append("explain_why_given")
            yield from turn.flush()
            res["why_given"] = {k: why.get(k) for k in ("overall", "items")}
            if self.engine.ai_ready:                 # ...and the AI's reasoning in parallel with the reply below
                analysis, lang = s.results[rid]["analysis"], turn.lang

                def work():
                    t0 = time.perf_counter()
                    try:
                        box["why"] = self.engine.why_given(analysis, lang, rid, use_ai=True)
                    except Exception as e:  # the rule-based card stays
                        box["error"] = e
                    box["ms"] = int((time.perf_counter() - t0) * 1000)

                worker = threading.Thread(target=work, daemon=True)
                worker.start()
        if len(s.results) > 1:
            yield {"type": "step", "key": "tool", "tool": "check_together", "arg": ""}
            res["checked_together"] = turn.call("check_together", {})
            info["tools"].append("check_together")
            yield from turn.flush()
        brief = {"medicines": [{k: m.get(k) for k in ("ref", "identified_as", "written_as", "status", "contains", "what_it_is",
                                                       "used_for", "how_to_take")} for m in res.get("medicines", [])],
                 "alerts": res.get("alerts"), "written_complaint": res.get("written_complaint"),
                 "why_given": res.get("why_given"), "checked_together": res.get("checked_together"), "note": res.get("note")}
        yield from self._comment(turn, text, "read_photo", [brief], False, info)
        if worker is not None:
            worker.join(timeout=25)
            why = box.get("why")
            if why and why.get("ai"):
                per_lang = s.results[rid].get("why") or {}
                per_lang[turn.lang] = why
                s.results[rid]["why"] = per_lang
                yield {"type": "why", "rid": rid, "per_lang": per_lang}
            ev = {"type": "timing", "tool": "explain_why_given", "ms": box.get("ms"), "ai": bool(why and why.get("ai"))}
            turn.timings.append(ev)
            yield ev

    def _comment(self, turn: _Turn, text: str, tool: str, results: list, first: bool, info: dict) -> Iterator[dict]:
        """The app already ran a tool for a command; the AI adds a short, friendly comment (rules text if AI is off)."""
        if not self.ai_ready:
            info["path"] = "rules"
            yield turn.rules_answer()
            return
        info["path"] = info.get("path") if info.get("path") == "ai+photo" else "ai+tool"
        s = turn.s
        facts = json.dumps(results, ensure_ascii=False, default=str)[:12000]
        what = {"find_cheaper_options": "the price comparison card",
                "read_photo": "the medicine cards, safety alerts and the 'Why was it given?' card"}.get(tool, "the medicine card")
        note = (f"[The app already ran {tool} for this message and showed {what}. Tool results: {facts}\n"
                "Write a short, friendly reply: 2-3 short sentences, under 60 words, with the key point (an urgent alert "
                "first, if any) and one next step. Do not repeat the cards.]\nUser: ")
        s.contents.append(self._user_content(turn, text, note))
        self._trim(s)
        yield {"type": "step", "key": "thinking"}
        try:
            content = self._generate(s, turn.lang, allow_tools=False)
            s.contents.append(content)
            final = self._text_of(content)
        except Exception as e:
            info["path"], info["error"] = "rules_fallback", f"{type(e).__name__}: {str(e)[:200]}"
            yield turn.rules_answer()
            return
        if not final:
            final = turn.fallback_text() or FB["hello"][turn.lang]
        final = yield from self._checked(turn, final)
        yield {"type": "answer", "text": final, "by": "ai", "model": s.model}

    # ---------------------------------------------------------------- rules path (AI off or failed)
    def names_in(self, text: str) -> list[str]:
        """Medicine names inside a sentence: 'why was pantocid given' -> ['pantocid']."""
        db = self.engine.db
        tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", (text or "").lower())
        used = [False] * len(tokens)
        found: list[str] = []
        for n in (3, 2, 1):
            for i in range(len(tokens) - n + 1):
                chunk = tokens[i:i + n]
                if any(used[i:i + n]) or chunk[0] in STOP or chunk[0].isdigit():
                    continue
                if n == 1 and len(chunk[0]) < 4:
                    continue
                key = brand_key(" ".join(chunk))[0]
                if key and (key in db.key_rows or key in db.salt_names):
                    found.append(" ".join(chunk))
                    used[i:i + n] = [True] * n
        return found

    def _rules(self, turn: _Turn, text: str, pid: str | None, offline: bool, first: bool = False) -> Iterator[dict]:
        lang = turn.lang
        if offline:
            yield {"type": "step", "key": "rules"}
        if pid:
            yield {"type": "step", "key": "tool", "tool": "read_photo", "arg": ""}
            res = turn.call("read_photo", {"photo_id": pid})
            yield from turn.flush()
            if "error" in res:
                yield fb(res.get("fail_key", "read_fail"), lang)
                return
            if turn.s.results[res["ref"]]["kind"] == "prescription":
                yield {"type": "step", "key": "tool", "tool": "explain_why_given", "arg": res["ref"]}
                turn.call("explain_why_given", {"ref": res["ref"]})
                yield from turn.flush()
            if len(turn.s.results) > 1:
                yield {"type": "step", "key": "tool", "tool": "check_together", "arg": ""}
                turn.call("check_together", {})
                yield from turn.flush()
        elif text:
            names = self.names_in(text)
            refs: list[str] = []
            for name in names[:3]:
                yield {"type": "step", "key": "tool", "tool": "find_medicine", "arg": name}
                res = turn.call("find_medicine", {"name": name})
                yield from turn.flush()
                if res.get("already_shown"):
                    refs.append(res["medicine"]["ref"])
                elif res.get("medicines"):
                    refs.append(res["medicines"][0]["ref"])
            if refs and WHY_WORDS.search(text):
                rx = [r.split(":")[0] for r in refs if turn.s.results.get(r.split(":")[0], {}).get("kind") == "prescription"]
                if rx:
                    yield {"type": "step", "key": "tool", "tool": "explain_why_given", "arg": rx[0]}
                    turn.call("explain_why_given", {"ref": rx[0]})
                    yield from turn.flush()
            if not names and len(text) <= 40 and not first:
                yield {"type": "step", "key": "tool", "tool": "find_medicine", "arg": text}
                turn.call("find_medicine", {"name": text})
                yield from turn.flush()
        def reply_in(lg: str) -> str:
            text = turn.fallback_text(lg)
            if not text:
                return FB["offline_help" if offline else "ai_failed"][lg] if text_in or pid else FB["hello"][lg]
            return text if offline else FB["ai_failed"][lg] + " " + text

        text_in = text
        reply = turn.fallback_text()
        if first and not pid and not reply:
            yield fb("first", lang)
            yield {"type": "options", "highlight": which_option(text)}
            return
        yield {"type": "answer", "text": reply_in(lang), "texts": {lg: reply_in(lg) for lg in LANGS}, "by": "rules"}
        if first and not pid:
            yield {"type": "options", "highlight": which_option(text)}
