"""English / हिंदी / मराठी text, and fixed templates that turn a decoded
schedule into a sentence.

Doses are written by these templates, never by the AI, so translation
can never change a number. Please have a native speaker on the team
review the Hindi and Marathi wording before the demo.
"""
from __future__ import annotations

from .sig import Schedule

LANGS = {"en": "English", "hi": "हिंदी", "mr": "मराठी"}
LANG_BY_LABEL = {v: k for k, v in LANGS.items()}

S: dict[str, dict[str, str]] = {
    "tagline": {
        "en": "Understand your prescription — what each tablet is and what it is used for.",
        "hi": "अपनी पर्ची समझें — हर गोली क्या है और किस लिए है।",
        "mr": "तुमचे प्रिस्क्रिप्शन समजून घ्या — प्रत्येक गोळी काय आहे आणि कशासाठी आहे.",
    },
    "disclaimer": {
        "en": "For understanding only — not a diagnosis or medical advice. Always follow your doctor and pharmacist. Do not start, stop or change any medicine because of this app.",
        "hi": "यह केवल समझने के लिए है — यह निदान या चिकित्सा सलाह नहीं है। हमेशा अपने डॉक्टर और फ़ार्मासिस्ट की बात मानें। इस ऐप के कारण कोई दवा शुरू, बंद या बदलें नहीं।",
        "mr": "हे फक्त समजून घेण्यासाठी आहे — हे निदान किंवा वैद्यकीय सल्ला नाही. नेहमी तुमच्या डॉक्टर आणि फार्मासिस्टचे ऐका. या ॲपमुळे कोणतेही औषध सुरू, बंद किंवा बदलू नका.",
    },
    "what_it_is": {"en": "What it is", "hi": "यह क्या है", "mr": "हे काय आहे"},
    "used_for": {"en": "Generally used for", "hi": "आम तौर पर किस लिए", "mr": "साधारणपणे कशासाठी"},
    "contains": {"en": "Contains", "hi": "इसमें है", "mr": "यात आहे"},
    "made_by": {"en": "Made by", "hi": "निर्माता", "mr": "उत्पादक"},
    "how_to_take": {"en": "How to take it (as written on your prescription)", "hi": "कैसे लें (आपकी पर्ची के अनुसार)", "mr": "कसे घ्यावे (तुमच्या प्रिस्क्रिप्शननुसार)"},
    "why": {"en": "Why it may have been prescribed", "hi": "यह क्यों दी गई हो सकती है", "mr": "हे का दिले असावे"},
    "precautions": {"en": "Precautions", "hi": "सावधानियाँ", "mr": "काळजी घ्या"},
    "side_effects": {"en": "Common side effects", "hi": "आम दुष्प्रभाव", "mr": "सामान्य दुष्परिणाम"},
    "get_help": {"en": "Get medical help immediately if", "hi": "तुरंत डॉक्टर के पास जाएँ अगर", "mr": "लगेच वैद्यकीय मदत घ्या जर"},
    "about": {"en": "In simple words", "hi": "आसान शब्दों में", "mr": "सोप्या शब्दांत"},
    "sources": {"en": "Sources", "hi": "स्रोत", "mr": "स्रोत"},
    "as_written": {"en": "Written on prescription", "hi": "पर्ची पर लिखा है", "mr": "प्रिस्क्रिप्शनवर लिहिले आहे"},
    "unclear": {"en": "Could not read clearly — please ask your pharmacist", "hi": "साफ़ पढ़ा नहीं जा सका — कृपया अपने फ़ार्मासिस्ट से पूछें", "mr": "स्पष्ट वाचता आले नाही — कृपया तुमच्या फार्मासिस्टला विचारा"},
    "possible_reading": {"en": "Possible reading (not confirmed)", "hi": "संभावित नाम (पक्का नहीं)", "mr": "संभाव्य नाव (खात्री नाही)"},
    "not_found": {"en": "We could not verify this name in our Indian medicine database. Please show the strip to your pharmacist.", "hi": "हम इस नाम को अपनी भारतीय दवा सूची में सत्यापित नहीं कर सके। कृपया पत्ता अपने फ़ार्मासिस्ट को दिखाएँ।", "mr": "आम्ही हे नाव आमच्या भारतीय औषध यादीत पडताळू शकलो नाही. कृपया स्ट्रिप तुमच्या फार्मासिस्टला दाखवा."},
    "no_kb": {"en": "We don't have checked information about this ingredient yet, so we won't guess. Please ask your pharmacist or doctor what it is for.", "hi": "इस घटक के बारे में हमारे पास अभी जाँची हुई जानकारी नहीं है, इसलिए हम अनुमान नहीं लगाएँगे। कृपया अपने फ़ार्मासिस्ट या डॉक्टर से पूछें कि यह किस लिए है।", "mr": "या घटकाबद्दल आमच्याकडे अजून तपासलेली माहिती नाही, म्हणून आम्ही अंदाज लावणार नाही. हे कशासाठी आहे ते तुमच्या फार्मासिस्ट किंवा डॉक्टरांना विचारा."},
    "why_unknown": {"en": "The reason is not written on your prescription. Only your doctor knows exactly why it was prescribed for you.", "hi": "पर्ची पर कारण नहीं लिखा है। यह आपको क्यों दी गई, यह ठीक-ठीक केवल आपके डॉक्टर बता सकते हैं।", "mr": "प्रिस्क्रिप्शनवर कारण लिहिलेले नाही. हे तुम्हाला का दिले, हे नक्की फक्त तुमचे डॉक्टर सांगू शकतात."},
    "why_written": {"en": "Your prescription mentions", "hi": "आपकी पर्ची पर लिखा है", "mr": "तुमच्या प्रिस्क्रिप्शनवर लिहिले आहे"},
    "confidence": {"en": "Match", "hi": "मिलान", "mr": "जुळणी"},
    "conf_high": {"en": "verified", "hi": "पक्का", "mr": "खात्रीशीर"},
    "conf_med": {"en": "likely — please confirm", "hi": "संभावित — कृपया पुष्टि करें", "mr": "बहुधा — कृपया खात्री करा"},
    "conf_low": {"en": "not verified", "hi": "पक्का नहीं", "mr": "खात्री नाही"},
    "did_you_mean": {"en": "Did you mean", "hi": "क्या आपका मतलब", "mr": "तुम्हाला हे म्हणायचे आहे का"},
    "summary": {"en": "Summary", "hi": "सारांश", "mr": "सारांश"},
    "alerts": {"en": "Please check these", "hi": "कृपया इन्हें जाँचें", "mr": "कृपया हे तपासा"},
    "details_en": {"en": "", "hi": "(विस्तृत जानकारी अंग्रेज़ी में)", "mr": "(सविस्तर माहिती इंग्रजीत)"},
    "listen": {"en": "Listen", "hi": "सुनें", "mr": "ऐका"},
    "offline_note": {"en": "AI explanation unavailable right now — showing checked facts only.", "hi": "अभी AI व्याख्या उपलब्ध नहीं है — केवल जाँची हुई जानकारी दिखा रहे हैं।", "mr": "सध्या AI स्पष्टीकरण उपलब्ध नाही — फक्त तपासलेली माहिती दाखवत आहोत."},
    "demo_cache_note": {"en": "Demo mode: showing the saved reading of this synthetic sample image.", "hi": "डेमो मोड: इस नमूना तस्वीर की सहेजी हुई रीडिंग दिखा रहे हैं।", "mr": "डेमो मोड: या नमुना चित्राचे जतन केलेले वाचन दाखवत आहोत."},
    "combo_note": {"en": "Combination medicines can contain more ingredients than our database lists — check the strip label.", "hi": "मिश्रित दवाओं में हमारी सूची से ज़्यादा घटक हो सकते हैं — पत्ते पर लिखा लेबल देखें।", "mr": "मिश्र औषधांमध्ये आमच्या यादीपेक्षा जास्त घटक असू शकतात — स्ट्रिपवरील लेबल तपासा."},
    "nothing_found": {"en": "No medicines could be read from this image. Try a clearer, well-lit photo taken from straight above.", "hi": "इस फ़ोटो से कोई दवा नहीं पढ़ी जा सकी। साफ़, अच्छी रोशनी वाली और ऊपर से सीधी ली गई फ़ोटो आज़माएँ।", "mr": "या फोटोतून कोणतेही औषध वाचता आले नाही. स्पष्ट, चांगल्या प्रकाशातील आणि वरून सरळ काढलेला फोटो वापरून पाहा."},
    "history_saved": {"en": "Saved to history on this device only.", "hi": "केवल इस डिवाइस पर इतिहास में सहेजा गया।", "mr": "फक्त या डिव्हाइसवर इतिहासात जतन केले."},
}

# Alerts shown at the top of the results
A: dict[str, dict[str, str]] = {
    "dup_salt": {
        "en": "Same ingredient twice: {salt} is in {meds}. Taking both can mean a double dose. Ask your doctor or pharmacist before the next dose.",
        "hi": "एक ही घटक दो बार: {salt} इनमें है — {meds}। दोनों लेने से दोगुनी खुराक हो सकती है। अगली खुराक से पहले डॉक्टर या फ़ार्मासिस्ट से पूछें।",
        "mr": "एकच घटक दोनदा: {salt} यांच्यात आहे — {meds}. दोन्ही घेतल्यास दुप्पट डोस होऊ शकतो. पुढच्या डोसपूर्वी डॉक्टर किंवा फार्मासिस्टला विचारा.",
    },
    "dup_history": {
        "en": "{salt} was also in a medicine you saved earlier ({meds}). If you are still taking that one, ask your pharmacist whether you should take both.",
        "hi": "{salt} आपकी पहले सहेजी गई दवा में भी था ({meds})। अगर आप वह अभी भी ले रहे हैं, तो फ़ार्मासिस्ट से पूछें कि क्या दोनों लेनी हैं।",
        "mr": "{salt} तुम्ही आधी जतन केलेल्या औषधातही होते ({meds}). ते अजून घेत असाल तर दोन्ही घ्यायचे का ते फार्मासिस्टला विचारा.",
    },
    "dup_class": {
        "en": "Two medicines of the same type ({cls}): {meds}. This is sometimes intended, but please confirm with your doctor.",
        "hi": "एक ही प्रकार की दो दवाएँ ({cls}): {meds}। कभी-कभी यह जानबूझकर होता है, फिर भी डॉक्टर से पुष्टि करें।",
        "mr": "एकाच प्रकारची दोन औषधे ({cls}): {meds}. कधी कधी हे मुद्दाम असते, तरीही डॉक्टरांकडून खात्री करा.",
    },
    "max_daily": {
        "en": "Total {salt} from all your medicines could be about {total} mg a day, which is above the usual adult maximum of {limit} mg. Do not take more until you have checked with a doctor or pharmacist.",
        "hi": "आपकी सभी दवाओं से कुल {salt} लगभग {total} mg प्रतिदिन हो सकता है, जो वयस्कों की सामान्य अधिकतम सीमा {limit} mg से ज़्यादा है। डॉक्टर या फ़ार्मासिस्ट से पूछे बिना और न लें।",
        "mr": "तुमच्या सर्व औषधांमधून एकूण {salt} दिवसाला सुमारे {total} mg होऊ शकते, जे प्रौढांच्या नेहमीच्या कमाल {limit} mg पेक्षा जास्त आहे. डॉक्टर किंवा फार्मासिस्टला विचारल्याशिवाय आणखी घेऊ नका.",
    },
    "total_daily": {
        "en": "Together these give about {total} mg of {salt} a day (usual adult maximum {limit} mg). Avoid any other medicine that also contains {salt}, such as many cold and flu tablets.",
        "hi": "इन सबसे मिलाकर प्रतिदिन लगभग {total} mg {salt} होता है (वयस्कों की सामान्य अधिकतम सीमा {limit} mg)। ऐसी कोई और दवा न लें जिसमें {salt} हो, जैसे कई सर्दी-ज़ुकाम की गोलियाँ।",
        "mr": "हे सर्व मिळून दिवसाला सुमारे {total} mg {salt} होते (प्रौढांची नेहमीची कमाल {limit} mg). {salt} असलेले दुसरे कोणतेही औषध घेऊ नका, उदा. अनेक सर्दी-तापाच्या गोळ्या.",
    },
    "weekly_daily": {
        "en": "{med} is normally taken ONCE A WEEK, but this looks like a daily schedule. Taking it daily can be very dangerous. Confirm with your doctor or pharmacist before taking it.",
        "hi": "{med} आम तौर पर हफ़्ते में केवल एक बार ली जाती है, लेकिन यहाँ रोज़ लेने जैसा लग रहा है। रोज़ लेना बहुत ख़तरनाक हो सकता है। लेने से पहले डॉक्टर या फ़ार्मासिस्ट से पुष्टि करें।",
        "mr": "{med} साधारणपणे आठवड्यातून फक्त एकदा घेतले जाते, पण इथे रोज घेण्यासारखे दिसते. रोज घेणे खूप धोकादायक असू शकते. घेण्यापूर्वी डॉक्टर किंवा फार्मासिस्टकडून खात्री करा.",
    },
    "high_alert": {
        "en": "{med} is a high-risk medicine: small dosing mistakes can cause serious harm. Double-check the dose with your pharmacist.",
        "hi": "{med} एक उच्च-जोखिम वाली दवा है: खुराक में छोटी गलती भी गंभीर नुकसान कर सकती है। फ़ार्मासिस्ट से खुराक दोबारा जाँच लें।",
        "mr": "{med} हे उच्च-जोखमीचे औषध आहे: डोसमधील लहान चूकही गंभीर नुकसान करू शकते. फार्मासिस्टकडून डोस पुन्हा तपासून घ्या.",
    },
    "conflict": {
        "en": "{med}: the instructions don't match ({detail}). Ask your pharmacist which is correct.",
        "hi": "{med}: निर्देश आपस में मेल नहीं खाते ({detail})। फ़ार्मासिस्ट से पूछें कि कौन-सा सही है।",
        "mr": "{med}: सूचना जुळत नाहीत ({detail}). यापैकी योग्य कोणते ते फार्मासिस्टला विचारा.",
    },
    "space_apart": {
        "en": "Keep {a} and {b} at least 4 hours apart — calcium stops thyroid medicine from working well.",
        "hi": "{a} और {b} के बीच कम से कम 4 घंटे का अंतर रखें — कैल्शियम थायरॉइड की दवा को ठीक से काम नहीं करने देता।",
        "mr": "{a} आणि {b} यांच्यात किमान 4 तासांचे अंतर ठेवा — कॅल्शियममुळे थायरॉइडचे औषध नीट काम करत नाही.",
    },
    "nsaid_aspirin": {
        "en": "{a} (painkiller) with {b} (aspirin) can raise the risk of bleeding. Ask your doctor if you should take both.",
        "hi": "{a} (दर्द-निवारक) को {b} (एस्पिरिन) के साथ लेने से ख़ून बहने का ख़तरा बढ़ सकता है। डॉक्टर से पूछें कि क्या दोनों लेनी हैं।",
        "mr": "{a} (वेदनाशामक) {b} (ॲस्पिरिन) सोबत घेतल्यास रक्तस्रावाचा धोका वाढू शकतो. दोन्ही घ्यायची का ते डॉक्टरांना विचारा.",
    },
    "nsaid_arb": {
        "en": "Painkillers like {a} can interact with {b} (blood pressure medicine). Tell your doctor you take both.",
        "hi": "{a} जैसी दर्द-निवारक दवाएँ {b} (ब्लड प्रेशर की दवा) के साथ असर डाल सकती हैं। डॉक्टर को बताएँ कि आप दोनों ले रहे हैं।",
        "mr": "{a} सारखी वेदनाशामके {b} (रक्तदाबाचे औषध) सोबत परिणाम करू शकतात. तुम्ही दोन्ही घेत आहात हे डॉक्टरांना सांगा.",
    },
    "ppi_clopidogrel": {
        "en": "{a} can interact with {b}. Tell your doctor you take both.",
        "hi": "{a} का {b} के साथ असर हो सकता है। डॉक्टर को बताएँ कि आप दोनों ले रहे हैं।",
        "mr": "{a} चा {b} सोबत परिणाम होऊ शकतो. तुम्ही दोन्ही घेत आहात हे डॉक्टरांना सांगा.",
    },
    "unclear_med": {
        "en": "One medicine line could not be read clearly. We have not guessed it — please ask your pharmacist.",
        "hi": "दवा की एक पंक्ति साफ़ नहीं पढ़ी जा सकी। हमने अनुमान नहीं लगाया — कृपया फ़ार्मासिस्ट से पूछें।",
        "mr": "औषधाची एक ओळ स्पष्ट वाचता आली नाही. आम्ही अंदाज लावलेला नाही — कृपया फार्मासिस्टला विचारा.",
    },
    "poor_image": {
        "en": "The photo is blurry or partly cut off, so some details may be missing. A clearer photo will give better results.",
        "hi": "फ़ोटो धुंधली है या कुछ हिस्सा कटा है, इसलिए कुछ जानकारी छूट सकती है। साफ़ फ़ोटो से बेहतर नतीजे मिलेंगे।",
        "mr": "फोटो अस्पष्ट आहे किंवा काही भाग कापला गेला आहे, त्यामुळे काही माहिती सुटू शकते. स्पष्ट फोटोने चांगले परिणाम मिळतील.",
    },
    "child": {
        "en": "Doses for children depend on age and weight. Always use the dose your child's doctor wrote and the measuring device that comes with the medicine.",
        "hi": "बच्चों की खुराक उम्र और वज़न पर निर्भर करती है। हमेशा बच्चे के डॉक्टर द्वारा लिखी खुराक और दवा के साथ आने वाले माप-कप/सिरिंज का ही इस्तेमाल करें।",
        "mr": "मुलांचा डोस वय आणि वजनावर अवलंबून असतो. नेहमी मुलाच्या डॉक्टरांनी लिहिलेला डोस आणि औषधासोबत येणारे मापाचे साधनच वापरा.",
    },
}

# ------------------------------------------------------------------ red flags
EMERGENCY = {
    "cardiac": {
        "en": "Chest pain or pressure can be a heart attack. Call 112 now or go to the nearest emergency department. Do not wait and do not drive yourself.",
        "hi": "सीने में दर्द या दबाव दिल के दौरे का संकेत हो सकता है। अभी 112 पर कॉल करें या नज़दीकी इमरजेंसी में जाएँ। इंतज़ार न करें और ख़ुद गाड़ी न चलाएँ।",
        "mr": "छातीत दुखणे किंवा दाब हे हृदयविकाराच्या झटक्याचे लक्षण असू शकते. आत्ताच 112 वर कॉल करा किंवा जवळच्या आपत्कालीन विभागात जा. वाट पाहू नका आणि स्वतः गाडी चालवू नका.",
    },
    "stroke": {
        "en": "A drooping face, weak arm or slurred speech can be a stroke. Call 112 immediately — every minute matters. Note the time the symptoms started.",
        "hi": "चेहरा टेढ़ा होना, हाथ में कमज़ोरी या बोलने में दिक़्क़त स्ट्रोक (लकवा) का संकेत हो सकता है। तुरंत 112 पर कॉल करें — हर मिनट क़ीमती है। लक्षण शुरू होने का समय नोट करें।",
        "mr": "चेहरा वाकडा होणे, हातात अशक्तपणा किंवा बोलण्यात अडचण हे स्ट्रोक (पक्षाघात) चे लक्षण असू शकते. ताबडतोब 112 वर कॉल करा — प्रत्येक मिनिट महत्त्वाचा आहे. लक्षणे सुरू झाल्याची वेळ लिहून ठेवा.",
    },
    "breathing": {
        "en": "Severe difficulty breathing is an emergency. Call 112 now.",
        "hi": "साँस लेने में गंभीर तकलीफ़ इमरजेंसी है। अभी 112 पर कॉल करें।",
        "mr": "श्वास घेण्यास तीव्र त्रास होणे ही आपत्कालीन स्थिती आहे. आत्ताच 112 वर कॉल करा.",
    },
    "allergy": {
        "en": "Swelling of the face, lips, tongue or throat, or a rash with breathing trouble, can be a severe allergic reaction. Call 112 now and do not take another dose.",
        "hi": "चेहरे, होंठ, जीभ या गले में सूजन, या साँस की तकलीफ़ के साथ चकत्ते गंभीर एलर्जी हो सकती है। अभी 112 पर कॉल करें और अगली खुराक न लें।",
        "mr": "चेहरा, ओठ, जीभ किंवा घसा सुजणे, किंवा श्वासाच्या त्रासासह पुरळ येणे ही गंभीर ॲलर्जी असू शकते. आत्ताच 112 वर कॉल करा आणि पुढचा डोस घेऊ नका.",
    },
    "overdose": {
        "en": "If someone has taken too much medicine or swallowed medicine by mistake, call 112 now or go to the nearest hospital, even if they feel fine. Take the medicine strip with you.",
        "hi": "अगर किसी ने ज़्यादा दवा ले ली है या गलती से दवा निगल ली है, तो अभी 112 पर कॉल करें या नज़दीकी अस्पताल जाएँ, भले ही वे ठीक महसूस कर रहे हों। दवा का पत्ता साथ ले जाएँ।",
        "mr": "जर कोणी जास्त औषध घेतले असेल किंवा चुकून औषध गिळले असेल, तर बरे वाटत असले तरीही आत्ताच 112 वर कॉल करा किंवा जवळच्या रुग्णालयात जा. औषधाची स्ट्रिप सोबत घ्या.",
    },
    "bleeding": {
        "en": "Vomiting blood, black tar-like stools or heavy bleeding that won't stop needs urgent care. Call 112 or go to the emergency department now.",
        "hi": "ख़ून की उल्टी, काला चिपचिपा मल या न रुकने वाला ज़्यादा ख़ून बहना — तुरंत इलाज ज़रूरी है। 112 पर कॉल करें या अभी इमरजेंसी में जाएँ।",
        "mr": "रक्ताची उलटी, काळी चिकट शौच किंवा न थांबणारा जास्त रक्तस्राव — तातडीने उपचार आवश्यक आहेत. 112 वर कॉल करा किंवा आत्ताच आपत्कालीन विभागात जा.",
    },
    "unconscious": {
        "en": "If someone has fainted and is not waking up, or is having a fit (seizure), call 112 now.",
        "hi": "अगर कोई बेहोश होकर होश में नहीं आ रहा, या उसे दौरा (फ़िट) पड़ रहा है, तो अभी 112 पर कॉल करें।",
        "mr": "जर कोणी बेशुद्ध होऊन शुद्धीवर येत नसेल, किंवा झटके (फिट) येत असतील, तर आत्ताच 112 वर कॉल करा.",
    },
    "suicide": {
        "en": "You don't have to go through this alone. Please talk to someone right now: call Tele-MANAS on 14416 or 1-800-891-4416 (free, 24×7, in your language). If you are in immediate danger, call 112.",
        "hi": "आपको यह अकेले नहीं झेलना है। कृपया अभी किसी से बात करें: टेली-मानस 14416 या 1-800-891-4416 पर कॉल करें (मुफ़्त, 24×7, आपकी भाषा में)। अगर आप तुरंत ख़तरे में हैं, तो 112 पर कॉल करें।",
        "mr": "तुम्हाला हे एकट्याने सहन करायची गरज नाही. कृपया आत्ताच कोणाशी तरी बोला: टेली-मानस 14416 किंवा 1-800-891-4416 वर कॉल करा (मोफत, 24×7, तुमच्या भाषेत). तुम्ही तात्काळ धोक्यात असाल तर 112 वर कॉल करा.",
    },
}
EMERGENCY_TITLE = {"en": "This could be an emergency", "hi": "यह इमरजेंसी हो सकती है", "mr": "ही आपत्कालीन स्थिती असू शकते"}
SUPPORT_TITLE = {"en": "Please reach out now", "hi": "कृपया अभी मदद लें", "mr": "कृपया आत्ताच मदत घ्या"}

# --------------------------------------------------------- schedule templates
_SLOT = {
    "morning": {"en": "in the morning", "hi": "सुबह", "mr": "सकाळी"},
    "afternoon": {"en": "in the afternoon", "hi": "दोपहर", "mr": "दुपारी"},
    "evening": {"en": "in the evening", "hi": "शाम", "mr": "संध्याकाळी"},
    "night": {"en": "at night", "hi": "रात", "mr": "रात्री"},
}
_UNIT = {
    "tablet": {"en": ("tablet", "tablets"), "hi": ("गोली", "गोलियाँ"), "mr": ("गोळी", "गोळ्या")},
    "capsule": {"en": ("capsule", "capsules"), "hi": ("कैप्सूल", "कैप्सूल"), "mr": ("कॅप्सूल", "कॅप्सूल")},
    "ml": {"en": ("ml", "ml"), "hi": ("मि.ली.", "मि.ली."), "mr": ("मि.ली.", "मि.ली.")},
    "puff": {"en": ("puff", "puffs"), "hi": ("पफ़", "पफ़"), "mr": ("पफ", "पफ")},
    "drop": {"en": ("drop", "drops"), "hi": ("बूँद", "बूँदें"), "mr": ("थेंब", "थेंब")},
    "sachet": {"en": ("sachet", "sachets"), "hi": ("पाउच", "पाउच"), "mr": ("पाऊच", "पाऊच")},
    "unit": {"en": ("unit", "units"), "hi": ("यूनिट", "यूनिट"), "mr": ("युनिट", "युनिट")},
    "application": {"en": ("application", "applications"), "hi": ("बार लगाएँ", "बार लगाएँ"), "mr": ("वेळा लावा", "वेळा लावा")},
}
_FOOD = {
    "after": {"en": "after food", "hi": "खाना खाने के बाद", "mr": "जेवणानंतर"},
    "before": {"en": "before food", "hi": "खाना खाने से पहले", "mr": "जेवणापूर्वी"},
    "with": {"en": "with food", "hi": "खाने के साथ", "mr": "जेवणासोबत"},
    "empty": {"en": "on an empty stomach", "hi": "खाली पेट", "mr": "उपाशीपोटी"},
}
_AND = {"en": " and ", "hi": " और ", "mr": " आणि "}
_END = {"en": ".", "hi": " लें।", "mr": " घ्या."}


def t(key: str, lang: str, **kw) -> str:
    table = S.get(key) or A.get(key) or {}
    text = table.get(lang) or table.get("en") or key
    return text.format(**kw) if kw else text


def fmt_amount(v: float | None) -> str:
    if v is None:
        return "1"
    whole = int(v)
    frac = round(v - whole, 2)
    sym = {0.5: "½", 0.25: "¼", 0.75: "¾"}.get(frac, "")
    if sym:
        return f"{whole}{sym}" if whole else sym
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _unit_word(unit: str | None, amount: float | None, lang: str) -> str:
    forms = _UNIT.get(unit or "tablet", _UNIT["tablet"])[lang]
    return forms[0] if (amount or 1) <= 1 else forms[1]


def _dose_phrase(amount: float | None, unit: str | None, lang: str) -> str:
    if unit == "application":
        return {"en": "apply", "hi": "लगाएँ", "mr": "लावा"}[lang]
    return f"{fmt_amount(amount)} {_unit_word(unit, amount, lang)}"


def _join(items: list[str], lang: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + _AND[lang] + items[-1]


def schedule_text(s: Schedule | None, lang: str = "en") -> str:
    """Turn a decoded schedule into one plain sentence in en / hi / mr."""
    lang = lang if lang in LANGS else "en"
    if s is None or s.is_empty():
        return {
            "en": "The instructions could not be read clearly — please ask your pharmacist how to take this.",
            "hi": "निर्देश साफ़ नहीं पढ़े जा सके — कृपया फ़ार्मासिस्ट से पूछें कि इसे कैसे लेना है।",
            "mr": "सूचना स्पष्ट वाचता आल्या नाहीत — हे कसे घ्यायचे ते कृपया फार्मासिस्टला विचारा.",
        }[lang]

    unit = s.dose_unit or "tablet"
    parts: list[str] = []

    if s.stat:
        parts.append({"en": f"Take {_dose_phrase(s.dose_amount, unit, 'en')} immediately, one time only",
                      "hi": f"तुरंत केवल एक बार {_dose_phrase(s.dose_amount, unit, 'hi')}",
                      "mr": f"लगेच फक्त एकदा {_dose_phrase(s.dose_amount, unit, 'mr')}"}[lang])
    elif s.has_slots:
        slot_bits = []
        bedtime_only = s.bedtime and s.night > 0 and not (s.morning or s.afternoon or s.evening)
        for slot in ("morning", "afternoon", "evening", "night"):
            v = getattr(s, slot)
            if v > 0:
                dose = _dose_phrase(v if unit != "application" else None, unit, lang)
                slot_word = _SLOT[slot][lang]
                if slot == "night" and bedtime_only:
                    slot_word = {"en": "at bedtime", "hi": "सोने से पहले", "mr": "झोपण्यापूर्वी"}[lang]
                if lang == "en":
                    slot_bits.append(f"{dose} {slot_word}")
                else:
                    slot_bits.append(f"{slot_word} {dose}")
        lead = "Take " if lang == "en" else ""
        parts.append(lead + _join(slot_bits, lang))
    elif s.weekly:
        parts.append({"en": f"Take {_dose_phrase(s.dose_amount, unit, 'en')} ONCE A WEEK, on the same day each week",
                      "hi": f"हफ़्ते में केवल एक बार, हर हफ़्ते एक ही दिन {_dose_phrase(s.dose_amount, unit, 'hi')}",
                      "mr": f"आठवड्यातून फक्त एकदा, दर आठवड्याला एकाच दिवशी {_dose_phrase(s.dose_amount, unit, 'mr')}"}[lang])
    elif s.times_per_day:
        n = int(s.times_per_day)
        dose = _dose_phrase(s.dose_amount, unit, lang)
        parts.append({"en": f"Take {dose} " + {1: "once a day", 2: "twice a day"}.get(n, f"{n} times a day"),
                      "hi": f"दिन में {n} बार {dose}",
                      "mr": f"दिवसातून {n} वेळा {dose}"}[lang])
    elif s.every_hours:
        dose = _dose_phrase(s.dose_amount, unit, lang)
        parts.append({"en": f"Take {dose} every {s.every_hours} hours",
                      "hi": f"हर {s.every_hours} घंटे में {dose}",
                      "mr": f"दर {s.every_hours} तासांनी {dose}"}[lang])
    elif s.as_needed:
        dose = _dose_phrase(s.dose_amount, unit, lang)
        parts.append({"en": f"Take {dose} only when needed (SOS)",
                      "hi": f"केवल ज़रूरत होने पर (SOS) {dose}",
                      "mr": f"फक्त गरज असेल तेव्हा (SOS) {dose}"}[lang])
    elif s.bedtime:
        dose = _dose_phrase(s.dose_amount, unit, lang)
        parts.append({"en": f"Take {dose} at bedtime", "hi": f"सोने से पहले {dose}", "mr": f"झोपण्यापूर्वी {dose}"}[lang])

    if s.as_needed and (s.has_slots or s.times_per_day or s.every_hours):
        parts.append({"en": "only when needed (SOS)", "hi": "केवल ज़रूरत होने पर (SOS)", "mr": "फक्त गरज असेल तेव्हा (SOS)"}[lang])
    if s.alternate_days:
        parts.append({"en": "every other day", "hi": "एक दिन छोड़कर", "mr": "एक दिवसाआड"}[lang])
    if s.bedtime and s.has_slots and not (s.night > 0 and not (s.morning or s.afternoon or s.evening)):
        parts.append({"en": "at bedtime", "hi": "सोने से पहले", "mr": "झोपण्यापूर्वी"}[lang])
    if s.food:
        parts.append(_FOOD[s.food][lang])

    tail = None  # Hindi/Marathi: text that must come AFTER the verb
    if s.duration_days:
        d = s.duration_days
        if d % 30 == 0 and d >= 30:
            n = d // 30
            unit_word = {"en": "month", "hi": "महीने", "mr": "महिना" if n == 1 else "महिने"}
        elif d % 7 == 0 and d >= 14:
            n = d // 7
            unit_word = {"en": "week", "hi": "हफ़्ते", "mr": "आठवडा" if n == 1 else "आठवडे"}
        else:
            n, unit_word = d, {"en": "day", "hi": "दिन", "mr": "दिवस"}
        parts.append({"en": f"for {n} {unit_word['en']}{'s' if n != 1 else ''}",
                      "hi": f"{n} {unit_word['hi']} तक",
                      "mr": f"{n} {unit_word['mr']}"}[lang])
    elif s.duration_note == "continue":
        if lang == "en":
            parts.append("and keep taking it until your doctor tells you to stop")
        else:
            tail = {"hi": "और डॉक्टर के मना करने तक लेते रहें", "mr": "आणि डॉक्टर थांबवायला सांगेपर्यंत घेत राहा"}[lang]
    elif s.duration_note == "until_review":
        parts.append({"en": "until your next check-up", "hi": "अगली जाँच तक", "mr": "पुढच्या तपासणीपर्यंत"}[lang])
    elif not s.stat and not s.as_needed:
        if lang == "en":
            parts.append("(how long to take it is not written — ask your doctor)")
        else:
            tail = {"hi": "(कब तक लेनी है, यह लिखा नहीं है — डॉक्टर से पूछें)",
                    "mr": "(कधीपर्यंत घ्यायचे ते लिहिलेले नाही — डॉक्टरांना विचारा)"}[lang]

    sentence = ", ".join(p for p in parts if p)
    if lang == "en":
        sentence = sentence[0].upper() + sentence[1:] if sentence else sentence
        return sentence + "."
    stop = "।" if lang == "hi" else "."
    main = sentence + {"hi": " लें", "mr": " घ्या"}[lang]
    if tail and tail.startswith("("):
        return f"{main}{stop} {tail}"
    if tail:
        return f"{main}, {tail}{stop}"
    return main + stop


def schedule_chips(s: Schedule | None) -> str:
    """Compact visual: ☀️ 1 · 🌤️ 0 · 🌙 1"""
    if s is None or not s.has_slots:
        return ""
    bits = [f"☀️ {fmt_amount(s.morning) if s.morning else '0'}", f"🌤️ {fmt_amount(s.afternoon) if s.afternoon else '0'}"]
    if s.evening:
        bits.append(f"🌇 {fmt_amount(s.evening)}")
    bits.append(f"🌙 {fmt_amount(s.night) if s.night else '0'}")
    return "  ·  ".join(bits)
