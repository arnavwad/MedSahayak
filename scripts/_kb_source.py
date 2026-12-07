"""Source of data/drug_kb.json — edit here, then run:  python scripts/_kb_source.py
Every fact below was checked against the linked page on 5 Dec 2026 and rewritten in plain words.
Hindi/Marathi lines: please have a native speaker review before the demo.
"""
import json
from pathlib import Path

ACC = "2026-12-05"
NHS = lambda slug, title: {"title": f"{title} – NHS", "url": f"https://www.nhs.uk/medicines/{slug}/", "publisher": "NHS (UK)", "accessed": ACC}
MLP = lambda code, title: {"title": f"{title} – MedlinePlus", "url": f"https://medlineplus.gov/druginfo/meds/{code}.html", "publisher": "U.S. National Library of Medicine", "accessed": ACC}
ODS = lambda slug, title: {"title": f"{title} – NIH Office of Dietary Supplements", "url": f"https://ods.od.nih.gov/factsheets/{slug}/", "publisher": "U.S. National Institutes of Health", "accessed": ACC}

NSAID_CLASS = {"en": "Anti-inflammatory painkiller (NSAID)", "hi": "सूजन और दर्द कम करने वाली दवा (NSAID)", "mr": "सूज व वेदना कमी करणारे औषध (NSAID)"}
PPI_CLASS = {"en": "Acid-reducing medicine (proton pump inhibitor, PPI)", "hi": "पेट का एसिड कम करने वाली दवा (PPI)", "mr": "पोटातील आम्ल कमी करणारे औषध (PPI)"}
AH_CLASS = {"en": "Anti-allergy medicine (antihistamine)", "hi": "एलर्जी की दवा (एंटीहिस्टामाइन)", "mr": "ॲलर्जीचे औषध (अँटिहिस्टामाइन)"}
STATIN_CLASS = {"en": "Cholesterol-lowering medicine (statin)", "hi": "कोलेस्ट्रॉल कम करने की दवा (स्टैटिन)", "mr": "कोलेस्टेरॉल कमी करणारे औषध (स्टॅटिन)"}
PEN_CLASS = {"en": "Antibiotic (penicillin type)", "hi": "एंटीबायोटिक (पेनिसिलिन प्रकार)", "mr": "अँटिबायोटिक (पेनिसिलिन प्रकार)"}
ALLERGY_HELP = "Swelling of the lips, mouth, throat or tongue, or trouble breathing (severe allergic reaction)"

E = []

E.append(dict(
    key="paracetamol", aliases=["acetaminophen"], class_group="paracetamol",
    names={"en": "Paracetamol", "hi": "पैरासिटामोल", "mr": "पॅरासिटामॉल"},
    cls={"en": "Pain reliever and fever reducer", "hi": "दर्द और बुखार कम करने की दवा", "mr": "वेदनाशामक आणि ताप कमी करणारे औषध"},
    used_for={"en": "Pain such as headache, toothache, body and joint aches, and to bring down a fever (for example with colds or flu).",
              "hi": "सिरदर्द, दाँत दर्द, बदन व जोड़ों के दर्द जैसे दर्द में, और बुखार उतारने के लिए (जैसे सर्दी-ज़ुकाम में)।",
              "mr": "डोकेदुखी, दातदुखी, अंगदुखी व सांधेदुखी यांसारख्या वेदनांसाठी आणि ताप उतरवण्यासाठी (उदा. सर्दी-तापात)."},
    tips=["Can be taken with or without food.", "Leave at least 4 hours between doses."],
    side_effects=["Side effects are rare when it is taken correctly."],
    warnings=["Do not take any other medicine that also contains paracetamol at the same time — many cold and flu remedies do.",
              "Check with a doctor or pharmacist first if you have liver or kidney problems, drink alcohol heavily, or weigh less than 50 kg.",
              "Don't take it for more than 3 days unless a doctor tells you to."],
    get_help=[ALLERGY_HELP, "Yellow skin or eyes, or feeling sick (possible liver problem)",
              "You have taken more than the prescribed amount — even if you feel well"],
    key_warning={"en": "Never take more than the prescribed amount, and don't combine it with other medicines that contain paracetamol.",
                 "hi": "बताई गई मात्रा से ज़्यादा कभी न लें, और पैरासिटामोल वाली दूसरी दवाओं के साथ न लें।",
                 "mr": "सांगितलेल्यापेक्षा जास्त कधीही घेऊ नका, आणि पॅरासिटामॉल असलेल्या इतर औषधांसोबत घेऊ नका."},
    max_daily={"value": 4000, "unit": "mg", "basis": "NHS adult maximum: 8 × 500 mg tablets in 24 hours"},
    sources=[NHS("paracetamol-for-adults", "Paracetamol for adults")]))

E.append(dict(
    key="ibuprofen", aliases=[], class_group="nsaid",
    names={"en": "Ibuprofen", "hi": "आइबुप्रोफ़ेन", "mr": "आयबुप्रोफेन"}, cls=NSAID_CLASS,
    used_for={"en": "Pain and swelling — such as headache, toothache, period pain, back, joint and muscle pain — and to help lower a fever.",
              "hi": "दर्द और सूजन — जैसे सिरदर्द, दाँत दर्द, माहवारी का दर्द, कमर, जोड़ों और मांसपेशियों का दर्द — और बुखार कम करने में मदद के लिए।",
              "mr": "वेदना आणि सूज — उदा. डोकेदुखी, दातदुखी, पाळीचे दुखणे, पाठ, सांधे व स्नायूंचे दुखणे — आणि ताप कमी करण्यास मदत."},
    tips=["Take tablets with or after food.", "Leave at least 4 hours between doses."],
    side_effects=["Indigestion or stomach ache", "Feeling or being sick", "Headache or dizziness", "Diarrhoea or constipation"],
    warnings=["Do not take it with aspirin or other anti-inflammatory painkillers (NSAIDs) unless a doctor told you to.",
              "Check with a doctor first if you have (or had) a stomach ulcer, asthma, or heart, liver or kidney problems, or are pregnant.",
              "Tell your doctor if you take blood thinners (like warfarin), steroids, antidepressants or blood-pressure medicines."],
    get_help=["Black, tar-like stools, vomiting blood or severe stomach pain (possible bleeding ulcer)", ALLERGY_HELP,
              "Blood in your urine, or swollen ankles or hands (possible kidney problem)"],
    key_warning={"en": "Take with or after food, and don't combine it with other painkillers of the same type (NSAIDs) unless your doctor says so.",
                 "hi": "खाना खाने के साथ या बाद में लें, और डॉक्टर के कहे बिना इसी प्रकार की दूसरी दर्द-निवारक (NSAID) दवाओं के साथ न लें।",
                 "mr": "जेवणासोबत किंवा नंतर घ्या, आणि डॉक्टरांनी सांगितल्याशिवाय याच प्रकारच्या इतर वेदनाशामक (NSAID) औषधांसोबत घेऊ नका."},
    sources=[NHS("ibuprofen-for-adults", "Ibuprofen for adults")]))

E.append(dict(
    key="diclofenac", aliases=[], class_group="nsaid",
    names={"en": "Diclofenac", "hi": "डाइक्लोफ़ेनाक", "mr": "डायक्लोफेनॅक"}, cls=NSAID_CLASS,
    used_for={"en": "Pain and inflammation (swelling), for example in joints and muscles.",
              "hi": "दर्द और सूजन, जैसे जोड़ों और मांसपेशियों में।",
              "mr": "वेदना आणि सूज, उदा. सांधे आणि स्नायूंमध्ये."},
    tips=["Like other NSAID painkillers, tablets are usually taken with or after food."],
    side_effects=["Indigestion, stomach ache or feeling sick (as with other NSAIDs)"],
    warnings=["Do not combine it with other anti-inflammatory painkillers (NSAIDs) such as ibuprofen or aceclofenac unless a doctor told you to.",
              "Check with a doctor first if you have a stomach ulcer, or heart, liver or kidney problems."],
    get_help=["Black, tar-like stools, vomiting blood or severe stomach pain", ALLERGY_HELP],
    key_warning=None,
    sources=[NHS("diclofenac", "Diclofenac"), NHS("ibuprofen-for-adults", "Ibuprofen for adults (NSAID class cautions)")]))

E.append(dict(
    key="pantoprazole", aliases=[], class_group="ppi",
    names={"en": "Pantoprazole", "hi": "पैंटोप्राज़ोल", "mr": "पॅन्टोप्राझोल"}, cls=PPI_CLASS,
    used_for={"en": "Heartburn, acid reflux and stomach ulcers — it lowers the amount of acid your stomach makes.",
              "hi": "सीने में जलन, एसिड रिफ़्लक्स और पेट के अल्सर में — यह पेट में बनने वाले एसिड को कम करती है।",
              "mr": "छातीत जळजळ, ॲसिड रिफ्लक्स आणि पोटातील अल्सरसाठी — हे पोटात तयार होणारे आम्ल कमी करते."},
    tips=["Take it at the time written on your prescription."],
    side_effects=["Most people have none. Some get headache, diarrhoea, feeling sick, constipation, dry mouth or tiredness."],
    warnings=["Using it for more than 3 months can lower magnesium — tell your doctor if you feel very tired, dizzy or shaky, or get muscle twitches or an irregular heartbeat."],
    get_help=[ALLERGY_HELP, "Yellow skin or eyes, dark urine or worsening stomach pain", "Severe or long-lasting diarrhoea"],
    key_warning={"en": "Take it at the time written on your prescription; if you need it for a long time, your doctor should review it.",
                 "hi": "पर्ची पर लिखे समय पर लें; लंबे समय तक लेनी हो तो डॉक्टर से समीक्षा करवाएँ।",
                 "mr": "प्रिस्क्रिप्शनवर लिहिलेल्या वेळी घ्या; दीर्घकाळ घ्यायचे असल्यास डॉक्टरांकडून आढावा घ्या."},
    sources=[NHS("pantoprazole", "Pantoprazole"), {**NHS("pantoprazole/side-effects-of-pantoprazole", "Side effects of pantoprazole")}]))

E.append(dict(
    key="omeprazole", aliases=[], class_group="ppi",
    names={"en": "Omeprazole", "hi": "ओमेप्राज़ोल", "mr": "ओमेप्राझोल"}, cls=PPI_CLASS,
    used_for={"en": "Heartburn, acid reflux and stomach ulcers; also used with antibiotics to clear the stomach infection H. pylori.",
              "hi": "सीने में जलन, एसिड रिफ़्लक्स और पेट के अल्सर में; H. pylori पेट के संक्रमण के इलाज में एंटीबायोटिक के साथ भी।",
              "mr": "छातीत जळजळ, ॲसिड रिफ्लक्स आणि पोटातील अल्सरसाठी; H. pylori पोटाच्या संसर्गासाठी अँटिबायोटिकसोबतही."},
    tips=["Usually taken in the morning, with or without food. Swallow tablets/capsules whole."],
    side_effects=["Headache, stomach pain, feeling sick, diarrhoea or constipation, wind"],
    warnings=["Long use (a year or more) is linked with low vitamin B12 and weaker bones — your doctor should review it.",
              "It can interact with clopidogrel, warfarin and some other medicines — tell your doctor everything you take."],
    get_help=[ALLERGY_HELP, "Severe tiredness, dizziness or muscle weakness"],
    key_warning=None,
    sources=[NHS("omeprazole", "Omeprazole")]))

E.append(dict(
    key="domperidone", aliases=[], class_group="antiemetic",
    names={"en": "Domperidone", "hi": "डोम्पेरिडोन", "mr": "डोम्पेरिडोन"},
    cls={"en": "Anti-sickness medicine", "hi": "मतली-उल्टी रोकने की दवा", "mr": "मळमळ-उलटी थांबवणारे औषध"},
    used_for={"en": "Feeling sick (nausea) and vomiting.", "hi": "जी मिचलाना (मतली) और उल्टी।", "mr": "मळमळ आणि उलटी."},
    tips=[], side_effects=["Dry mouth"],
    warnings=["Rarely it can cause a fast or irregular heartbeat — that needs emergency help."],
    get_help=["A fast or irregular heartbeat", "A fit (seizure)", "Unusual, uncontrolled movements of the muscles or eyes", ALLERGY_HELP],
    key_warning={"en": "A fast or irregular heartbeat while taking it is an emergency — call 112.",
                 "hi": "इसे लेते समय दिल की धड़कन तेज़ या अनियमित हो तो यह इमरजेंसी है — 112 पर कॉल करें।",
                 "mr": "हे घेताना हृदयाचे ठोके जलद किंवा अनियमित झाले तर ती आपत्कालीन स्थिती आहे — 112 वर कॉल करा."},
    sources=[NHS("domperidone", "Domperidone"), NHS("domperidone/side-effects-of-domperidone", "Side effects of domperidone")]))

E.append(dict(
    key="metformin", aliases=[], class_group="biguanide",
    names={"en": "Metformin", "hi": "मेटफ़ॉर्मिन", "mr": "मेटफॉर्मिन"},
    cls={"en": "Diabetes medicine (lowers blood sugar)", "hi": "डायबिटीज़ की दवा (ब्लड शुगर कम करती है)", "mr": "मधुमेहाचे औषध (रक्तातील साखर कमी करते)"},
    used_for={"en": "Type 2 diabetes — it helps keep blood sugar under control. It is also used for PCOS.",
              "hi": "टाइप 2 डायबिटीज़ — यह ब्लड शुगर को नियंत्रण में रखने में मदद करती है। PCOS में भी दी जाती है।",
              "mr": "टाइप 2 मधुमेह — रक्तातील साखर नियंत्रणात ठेवण्यास मदत करते. PCOS मध्येही दिले जाते."},
    tips=["Take it with food."],
    side_effects=["Feeling sick, diarrhoea, stomach pain, loss of appetite or a changed taste — these often settle after a few weeks",
                  "Low vitamin B12 with long use (can cause tiredness)"],
    warnings=["Limit alcohol.",
              "If you are vomiting, have diarrhoea or a fever, ask a doctor or pharmacist — you may become dehydrated.",
              "Not suitable for some people with kidney or liver problems, a severe infection or heart failure."],
    get_help=["Vomiting, stomach pain, muscle cramps, breathing problems and severe tiredness together (possible lactic acidosis) — call 112",
              ALLERGY_HELP, "Yellow skin or eyes"],
    key_warning={"en": "Take with food. Vomiting with stomach pain, muscle cramps and breathing problems can be serious — get emergency help.",
                 "hi": "खाने के साथ लें। उल्टी के साथ पेट दर्द, मांसपेशियों में ऐंठन और साँस की तकलीफ़ गंभीर हो सकती है — तुरंत मदद लें।",
                 "mr": "जेवणासोबत घ्या. उलटीसोबत पोटदुखी, स्नायूंत पेटके आणि श्वासाचा त्रास गंभीर असू शकतो — तातडीने मदत घ्या."},
    sources=[NHS("metformin", "Metformin")]))

E.append(dict(
    key="glimepiride", aliases=[], class_group="sulfonylurea",
    names={"en": "Glimepiride", "hi": "ग्लिमेपिराइड", "mr": "ग्लिमेपिराइड"},
    cls={"en": "Diabetes medicine (sulfonylurea)", "hi": "डायबिटीज़ की दवा (सल्फ़ोनिलयूरिया)", "mr": "मधुमेहाचे औषध (सल्फोनिलयुरिया)"},
    used_for={"en": "Type 2 diabetes, together with diet and exercise — it helps your pancreas release more insulin.",
              "hi": "टाइप 2 डायबिटीज़, आहार और व्यायाम के साथ — यह अग्न्याशय से ज़्यादा इंसुलिन निकलने में मदद करती है।",
              "mr": "टाइप 2 मधुमेह, आहार व व्यायामासोबत — हे स्वादुपिंडाला जास्त इन्सुलिन सोडण्यास मदत करते."},
    tips=["Usually taken once a day with breakfast or the first main meal."],
    side_effects=["Dizziness, feeling sick"],
    warnings=["It can make blood sugar go too low — ask your doctor or pharmacist what the warning signs are and what to do.",
              "Alcohol can make side effects worse — ask your doctor.", "Tell your doctor or dentist you take it before any surgery.",
              "Avoid too much sun — your skin can become more sensitive."],
    get_help=["Yellow skin or eyes, dark urine or pale stools", "Unusual bruising or bleeding", "Fever with a sore throat"],
    key_warning={"en": "It can make blood sugar go too low — ask your doctor what the warning signs are and what to do.",
                 "hi": "यह ब्लड शुगर बहुत कम कर सकती है — डॉक्टर से पूछें कि इसके चेतावनी संकेत क्या हैं और तब क्या करें।",
                 "mr": "हे रक्तातील साखर खूप कमी करू शकते — याची धोक्याची लक्षणे कोणती आणि तेव्हा काय करावे ते डॉक्टरांना विचारा."},
    sources=[MLP("a696016", "Glimepiride")]))

E.append(dict(
    key="telmisartan", aliases=[], class_group="arb",
    names={"en": "Telmisartan", "hi": "टेल्मिसार्टन", "mr": "टेल्मिसार्टन"},
    cls={"en": "Blood pressure medicine (ARB)", "hi": "ब्लड प्रेशर की दवा (ARB)", "mr": "रक्तदाबाचे औषध (ARB)"},
    used_for={"en": "High blood pressure. In some people at high risk it also lowers the chance of heart attack and stroke.",
              "hi": "हाई ब्लड प्रेशर। कुछ ज़्यादा जोखिम वाले लोगों में यह दिल के दौरे और स्ट्रोक का ख़तरा भी कम करती है।",
              "mr": "उच्च रक्तदाब. काही जास्त जोखमीच्या लोकांमध्ये हृदयविकाराचा झटका आणि स्ट्रोकचा धोकाही कमी करते."},
    tips=["Usually once a day, at about the same time, with or without food.", "Full effect can take about 4 weeks. Don't stop it without talking to your doctor."],
    side_effects=["Back pain, blocked or painful sinuses, diarrhoea"],
    warnings=["Do not take it if you are pregnant — tell your doctor straight away if you become pregnant.",
              "Avoid potassium supplements or 'low-sodium' salt substitutes that contain potassium unless your doctor agrees.",
              "Painkillers like ibuprofen can interact with it.", "It can cause dizziness — be careful driving until you know how it affects you."],
    get_help=["Swelling of the face, lips, throat, hands or legs", "Hoarseness, or difficulty breathing or swallowing"],
    key_warning={"en": "Not safe in pregnancy — tell your doctor immediately if you become pregnant.",
                 "hi": "गर्भावस्था में सुरक्षित नहीं — गर्भवती होने पर तुरंत डॉक्टर को बताएँ।",
                 "mr": "गर्भावस्थेत सुरक्षित नाही — गरोदर झाल्यास लगेच डॉक्टरांना सांगा."},
    sources=[MLP("a601249", "Telmisartan")]))

E.append(dict(
    key="amlodipine", aliases=[], class_group="ccb",
    names={"en": "Amlodipine", "hi": "एम्लोडिपिन", "mr": "ॲम्लोडिपिन"},
    cls={"en": "Blood pressure medicine (calcium-channel blocker)", "hi": "ब्लड प्रेशर की दवा (कैल्शियम चैनल ब्लॉकर)", "mr": "रक्तदाबाचे औषध (कॅल्शियम चॅनेल ब्लॉकर)"},
    used_for={"en": "High blood pressure, and preventing chest pain (angina) — it relaxes and widens blood vessels.",
              "hi": "हाई ब्लड प्रेशर, और सीने के दर्द (एंजाइना) से बचाव — यह ख़ून की नलियों को ढीला और चौड़ा करती है।",
              "mr": "उच्च रक्तदाब, आणि छातीतील दुखणे (अँजायना) टाळणे — हे रक्तवाहिन्या सैल व रुंद करते."},
    tips=["Once a day at the same time, before or after food.", "Avoid grapefruit and grapefruit juice."],
    side_effects=["Swollen ankles or feet", "Headache, dizziness or flushing", "Palpitations or tiredness"],
    warnings=["Don't stop taking it unless your doctor says so.", "Limit alcohol — it can make your blood pressure drop too low."],
    get_help=[ALLERGY_HELP, "Sudden, severe stomach pain that doesn't go away", "Blistering or peeling skin"],
    key_warning={"en": "Don't stop it on your own. Ankle swelling is common — tell your doctor if it bothers you.",
                 "hi": "ख़ुद से बंद न करें। टखनों में सूजन आम है — परेशान करे तो डॉक्टर को बताएँ।",
                 "mr": "स्वतःहून बंद करू नका. घोट्यांना सूज येणे सामान्य आहे — त्रास झाल्यास डॉक्टरांना सांगा."},
    sources=[NHS("amlodipine", "Amlodipine")]))

STATIN_KW = {"en": "Unexplained muscle pain or weakness, especially with fever or dark urine, needs a doctor straight away.",
             "hi": "बिना वजह मांसपेशियों में दर्द या कमज़ोरी, ख़ासकर बुखार या गहरे रंग के पेशाब के साथ — तुरंत डॉक्टर को दिखाएँ।",
             "mr": "कारण नसताना स्नायूंमध्ये दुखणे किंवा अशक्तपणा, विशेषतः ताप किंवा गडद लघवीसोबत — लगेच डॉक्टरांना दाखवा."}
STATIN_USE = {"en": "High cholesterol, and lowering the risk of heart attack and stroke in people at risk.",
              "hi": "हाई कोलेस्ट्रॉल, और जोखिम वाले लोगों में दिल के दौरे व स्ट्रोक का ख़तरा कम करने के लिए।",
              "mr": "उच्च कोलेस्टेरॉल, आणि जोखमीच्या लोकांमध्ये हृदयविकाराचा झटका व स्ट्रोकचा धोका कमी करण्यासाठी."}
STATIN_HELP = ["Unexplained muscle pain, weakness or cramps — especially with a fever or red/brown urine", "Yellow skin or eyes",
               "Severe stomach pain", ALLERGY_HELP]
E.append(dict(
    key="atorvastatin", aliases=[], class_group="statin",
    names={"en": "Atorvastatin", "hi": "एटोरवास्टेटिन", "mr": "ॲटोरव्हास्टॅटिन"}, cls=STATIN_CLASS, used_for=STATIN_USE,
    tips=["Once a day at the same time, with or without food — often for a long time.", "Have no more than 1–2 small glasses of grapefruit juice a day."],
    side_effects=["Headache, dizziness, feeling sick", "Indigestion, wind, diarrhoea or constipation", "Muscle aches, sleep problems"],
    warnings=["Not recommended in pregnancy.", "Limit alcohol.", "Don't stop taking it unless your doctor says so."],
    get_help=STATIN_HELP, key_warning=STATIN_KW, sources=[NHS("atorvastatin", "Atorvastatin")]))
E.append(dict(
    key="rosuvastatin", aliases=[], class_group="statin",
    names={"en": "Rosuvastatin", "hi": "रोसुवास्टेटिन", "mr": "रोसुव्हास्टॅटिन"}, cls=STATIN_CLASS, used_for=STATIN_USE,
    tips=["Once a day at the same time, with or without food."],
    side_effects=["Headache, dizziness, feeling sick", "Indigestion, wind, diarrhoea or constipation", "Muscle aches, sleep problems"],
    warnings=["Not recommended in pregnancy.", "Not suitable for heavy regular drinkers.", "Don't stop taking it without medical advice."],
    get_help=STATIN_HELP, key_warning=STATIN_KW, sources=[NHS("rosuvastatin", "Rosuvastatin")]))

E.append(dict(
    key="aspirin", aliases=[], class_group="antiplatelet",
    names={"en": "Aspirin", "hi": "एस्पिरिन", "mr": "ॲस्पिरिन"},
    cls={"en": "Low dose: blood thinner (antiplatelet)", "hi": "कम मात्रा में: ख़ून पतला करने वाली दवा (एंटीप्लेटलेट)", "mr": "कमी मात्रेत: रक्त पातळ करणारे औषध (अँटीप्लेटलेट)"},
    used_for={"en": "At low dose (75 mg): preventing blood clots and lowering the risk of heart attack and stroke. Usually taken once a day for a long time.",
              "hi": "कम मात्रा (75 mg) में: ख़ून के थक्के रोकने और दिल के दौरे व स्ट्रोक का ख़तरा कम करने के लिए। आम तौर पर रोज़ एक बार, लंबे समय तक।",
              "mr": "कमी मात्रेत (75 mg): रक्ताच्या गुठळ्या टाळण्यासाठी आणि हृदयविकार व स्ट्रोकचा धोका कमी करण्यासाठी. साधारणपणे दिवसातून एकदा, दीर्घकाळ."},
    tips=["Swallow with a glass of water; dissolve dispersible tablets in water first."],
    side_effects=["Indigestion or stomach ache", "Bleeding more easily than usual"],
    warnings=["Do not give aspirin to children aged 15 or under.",
              "Avoid other painkillers like ibuprofen unless your doctor agrees — together they raise the bleeding risk.",
              "Tell your doctor if you have a stomach ulcer, asthma or a bleeding problem, or take blood thinners.", "Limit alcohol."],
    get_help=["Vomiting blood, or black, sticky, tar-like stools", ALLERGY_HELP, "Wheezing or shortness of breath"],
    key_warning={"en": "Watch for signs of bleeding (black stools, vomiting blood), and avoid other painkillers like ibuprofen unless your doctor agrees.",
                 "hi": "ख़ून बहने के संकेतों (काला मल, ख़ून की उल्टी) पर ध्यान दें, और डॉक्टर की सलाह के बिना आइबुप्रोफ़ेन जैसी दूसरी दर्द-निवारक दवाएँ न लें।",
                 "mr": "रक्तस्रावाच्या लक्षणांकडे (काळी शौच, रक्ताची उलटी) लक्ष द्या, आणि डॉक्टरांच्या सल्ल्याशिवाय आयबुप्रोफेनसारखी इतर वेदनाशामके घेऊ नका."},
    sources=[NHS("low-dose-aspirin", "Low-dose aspirin")]))

E.append(dict(
    key="fexofenadine", aliases=[], class_group="antihistamine",
    names={"en": "Fexofenadine", "hi": "फ़ेक्सोफ़ेनाडाइन", "mr": "फेक्सोफेनाडाइन"}, cls=AH_CLASS,
    used_for={"en": "Allergy symptoms such as sneezing, runny nose and itchy eyes (hay fever), and itchy rashes (hives).",
              "hi": "एलर्जी के लक्षण जैसे छींकें, नाक बहना, आँखों में खुजली, और खुजली वाले चकत्ते (पित्ती)।",
              "mr": "ॲलर्जीची लक्षणे जसे शिंका, नाक वाहणे, डोळ्यांना खाज, आणि खाज येणारे पुरळ (पित्त)."},
    tips=[], side_effects=["Feeling sick, sleepy or dizzy", "Headache"],
    warnings=["Don't drive or use machinery if you feel sleepy or dizzy."],
    get_help=["A fast or irregular heartbeat", ALLERGY_HELP],
    key_warning={"en": "Don't drive or use machinery if it makes you sleepy or dizzy.",
                 "hi": "अगर नींद या चक्कर आए तो गाड़ी या मशीन न चलाएँ।",
                 "mr": "झोप किंवा चक्कर आल्यास गाडी किंवा यंत्र चालवू नका."},
    sources=[NHS("fexofenadine", "Fexofenadine"), NHS("fexofenadine/side-effects-of-fexofenadine", "Side effects of fexofenadine")]))

AH_USE = {"en": "Allergy symptoms such as sneezing, runny nose, itchy eyes, hives and itchy skin.",
          "hi": "एलर्जी के लक्षण जैसे छींकें, नाक बहना, आँखों में खुजली, पित्ती और त्वचा की खुजली।",
          "mr": "ॲलर्जीची लक्षणे जसे शिंका, नाक वाहणे, डोळ्यांना खाज, पित्त आणि त्वचेला खाज."}
AH_KW = {"en": "Can make you sleepy — if it does, don't drive or use machinery, and go easy on alcohol.",
         "hi": "नींद ला सकती है — ऐसा हो तो गाड़ी या मशीन न चलाएँ, और शराब से बचें।",
         "mr": "झोप आणू शकते — तसे झाल्यास गाडी किंवा यंत्र चालवू नका, आणि दारू टाळा."}
E.append(dict(
    key="cetirizine", aliases=[], class_group="antihistamine",
    names={"en": "Cetirizine", "hi": "सेटिरिज़िन", "mr": "सेटिरिझिन"}, cls=AH_CLASS, used_for=AH_USE, tips=[],
    side_effects=["Drowsiness and tiredness (very common)", "Headache, dry mouth, feeling sick or dizziness"],
    warnings=["Don't drink too much alcohol while taking it.", "Don't drive, cycle or use machinery if you feel sleepy or dizzy."],
    get_help=[ALLERGY_HELP, "Bruising or bleeding more easily than usual"], key_warning=AH_KW,
    sources=[NHS("cetirizine", "Cetirizine"), NHS("cetirizine/side-effects-of-cetirizine", "Side effects of cetirizine")]))
E.append(dict(
    key="levocetirizine", aliases=[], class_group="antihistamine",
    names={"en": "Levocetirizine", "hi": "लेवोसेटिरिज़िन", "mr": "लेव्होसेटिरिझिन"}, cls=AH_CLASS, used_for=AH_USE, tips=[],
    side_effects=["Drowsiness and tiredness", "Headache, dry mouth"],
    warnings=["Don't drive or use machinery if you feel sleepy.", "Go easy on alcohol."],
    get_help=[ALLERGY_HELP], key_warning=AH_KW,
    note="Levocetirizine is very closely related to cetirizine; the information comes from the NHS cetirizine pages.",
    sources=[NHS("cetirizine/side-effects-of-cetirizine", "Side effects of cetirizine (closely related medicine)")]))

E.append(dict(
    key="montelukast", aliases=[], class_group="leukotriene",
    names={"en": "Montelukast", "hi": "मोंटेलुकास्ट", "mr": "मॉन्टेलुकास्ट"},
    cls={"en": "Asthma and allergy preventer", "hi": "दमा और एलर्जी से बचाव की दवा", "mr": "दमा आणि ॲलर्जी प्रतिबंधक औषध"},
    used_for={"en": "Preventing asthma symptoms and attacks, and easing allergic rhinitis (allergy affecting the nose).",
              "hi": "दमे के लक्षण और दौरे रोकने के लिए, और नाक की एलर्जी (एलर्जिक राइनाइटिस) में राहत के लिए।",
              "mr": "दम्याची लक्षणे व झटके टाळण्यासाठी, आणि नाकाच्या ॲलर्जीमध्ये (ॲलर्जिक रायनायटिस) आराम मिळण्यासाठी."},
    tips=[], side_effects=["Diarrhoea, fever, headache, stomach pain, feeling sick, mild rash"],
    warnings=["It can affect mood, sleep and behaviour — tell family members you take it so they can notice changes."],
    get_help=["Mood changes such as anxiety, depression or aggression; hallucinations; nightmares or sleepwalking",
              "Thoughts of harming yourself — call 112 or Tele-MANAS 14416 immediately", "Yellow skin or eyes", ALLERGY_HELP],
    key_warning={"en": "Watch for changes in mood, sleep or behaviour; thoughts of self-harm need urgent help (Tele-MANAS 14416 / 112).",
                 "hi": "मूड, नींद या व्यवहार में बदलाव पर ध्यान दें; ख़ुद को नुक़सान पहुँचाने के विचार आएँ तो तुरंत मदद लें (टेली-मानस 14416 / 112)।",
                 "mr": "मनःस्थिती, झोप किंवा वागण्यातील बदलांकडे लक्ष द्या; स्वतःला इजा करण्याचे विचार आल्यास तातडीने मदत घ्या (टेली-मानस 14416 / 112)."},
    sources=[NHS("montelukast", "Montelukast"), NHS("montelukast/side-effects-of-montelukast", "Side effects of montelukast")]))

PEN_KW = {"en": "Tell your doctor about any penicillin allergy, and finish the full course even if you feel better.",
          "hi": "पेनिसिलिन से एलर्जी हो तो डॉक्टर को बताएँ, और बेहतर लगने पर भी पूरा कोर्स ख़त्म करें।",
          "mr": "पेनिसिलिनची ॲलर्जी असल्यास डॉक्टरांना सांगा, आणि बरे वाटले तरी पूर्ण कोर्स पूर्ण करा."}
E.append(dict(
    key="amoxicillin", aliases=["amoxycillin"], class_group="penicillin",
    names={"en": "Amoxicillin", "hi": "एमोक्सिसिलिन", "mr": "अमॉक्सिसिलिन"}, cls=PEN_CLASS,
    used_for={"en": "Bacterial infections, such as chest infections, ear infections and dental abscesses.",
              "hi": "बैक्टीरिया से होने वाले संक्रमण, जैसे छाती का संक्रमण, कान का संक्रमण और दाँत का फोड़ा।",
              "mr": "जीवाणूंमुळे होणारे संसर्ग, उदा. छातीचा संसर्ग, कानाचा संसर्ग आणि दाताचा गळू."},
    tips=["Keep taking it for as long as prescribed, even if you feel better."],
    side_effects=["Diarrhoea, feeling or being sick"],
    warnings=["Tell your doctor if you have ever had an allergic reaction to penicillin or any other antibiotic."],
    get_help=[ALLERGY_HELP, "Blistering or peeling skin"], key_warning=PEN_KW,
    sources=[NHS("amoxicillin", "Amoxicillin"), NHS("co-amoxiclav", "Co-amoxiclav (penicillin-type antibiotic)")]))
E.append(dict(
    key="amoxicillin+clavulanic acid", components=["amoxicillin", "clavulanic acid"], aliases=["co-amoxiclav"], class_group="penicillin",
    names={"en": "Amoxicillin + clavulanic acid (co-amoxiclav)", "hi": "एमोक्सिसिलिन + क्लैवुलैनिक एसिड", "mr": "अमॉक्सिसिलिन + क्लॅव्ह्युलॅनिक ॲसिड"},
    cls=PEN_CLASS,
    used_for={"en": "Bacterial infections such as ear, sinus, chest, skin and dental infections.",
              "hi": "बैक्टीरिया से होने वाले संक्रमण, जैसे कान, साइनस, छाती, त्वचा और दाँत के संक्रमण।",
              "mr": "कान, सायनस, छाती, त्वचा आणि दातांचे जीवाणूजन्य संसर्ग."},
    tips=["Take it with a meal to reduce stomach upset, with doses at least 4 hours apart.",
          "Keep taking it until the course is finished, even if you feel better."],
    side_effects=["Diarrhoea, feeling or being sick, thrush"],
    warnings=["Do not take it if you have had an allergic reaction to penicillin or another antibiotic.",
              "Tell your doctor about past liver problems or jaundice with antibiotics, or kidney problems."],
    get_help=[ALLERGY_HELP, "Blistering or peeling skin", "Pale stools, dark urine or yellow skin/eyes",
              "Severe stomach or back pain that doesn't go away"],
    key_warning=PEN_KW, sources=[NHS("co-amoxiclav", "Co-amoxiclav")]))

E.append(dict(
    key="azithromycin", aliases=[], class_group="macrolide",
    names={"en": "Azithromycin", "hi": "एज़िथ्रोमाइसिन", "mr": "ॲझिथ्रोमायसिन"},
    cls={"en": "Antibiotic (macrolide)", "hi": "एंटीबायोटिक (मैक्रोलाइड)", "mr": "अँटिबायोटिक (मॅक्रोलाइड)"},
    used_for={"en": "Bacterial infections such as chest infections, pneumonia, ear and sinus infections, and some sexually transmitted infections.",
              "hi": "बैक्टीरिया से होने वाले संक्रमण जैसे छाती का संक्रमण, निमोनिया, कान और साइनस के संक्रमण, और कुछ यौन संचारित संक्रमण।",
              "mr": "जीवाणूजन्य संसर्ग जसे छातीचा संसर्ग, न्यूमोनिया, कान व सायनसचे संसर्ग, आणि काही लैंगिक संक्रमित संसर्ग."},
    tips=[], side_effects=["Feeling or being sick, diarrhoea, loss of appetite", "Headache, dizziness or tiredness", "Changes in taste"],
    warnings=["Don't drive or use machinery if you feel dizzy or tired.",
              "Severe vomiting or diarrhoea can stop the contraceptive pill from working."],
    get_help=["A fast or irregular heartbeat", "Chest pain — call 112", "Yellow skin or eyes, pale stools or dark urine",
              "Severe diarrhoea that won't stop, or diarrhoea with blood", ALLERGY_HELP],
    key_warning={"en": "A fast or irregular heartbeat, or chest pain, while taking it needs urgent help.",
                 "hi": "इसे लेते समय दिल की धड़कन तेज़/अनियमित हो या सीने में दर्द हो तो तुरंत मदद लें।",
                 "mr": "हे घेताना हृदयाचे ठोके जलद/अनियमित झाले किंवा छातीत दुखले तर तातडीने मदत घ्या."},
    sources=[NHS("azithromycin", "Azithromycin"), NHS("azithromycin/side-effects-of-azithromycin", "Side effects of azithromycin")]))

E.append(dict(
    key="levothyroxine", aliases=["thyroxine"], class_group="thyroid",
    names={"en": "Levothyroxine (thyroxine)", "hi": "लेवोथायरोक्सिन (थायरोक्सिन)", "mr": "लेव्होथायरॉक्सिन (थायरॉक्सिन)"},
    cls={"en": "Thyroid hormone replacement", "hi": "थायरॉइड हार्मोन की कमी पूरी करने की दवा", "mr": "थायरॉइड संप्रेरकाची कमतरता भरून काढणारे औषध"},
    used_for={"en": "An underactive thyroid (hypothyroidism) — it replaces the thyroid hormone your body isn't making enough of. Usually taken long-term.",
              "hi": "थायरॉइड की कम सक्रियता (हाइपोथायरॉइडिज़्म) — यह शरीर में कम बन रहे थायरॉइड हार्मोन की कमी पूरी करती है। आम तौर पर लंबे समय तक ली जाती है।",
              "mr": "थायरॉइड कमी काम करणे (हायपोथायरॉइडिझम) — शरीरात कमी तयार होणारे थायरॉइड संप्रेरक भरून काढते. साधारणपणे दीर्घकाळ घेतले जाते."},
    tips=["Take it on an empty stomach, 30–60 minutes before breakfast, tea/coffee or other medicines, at the same time each day.",
          "Calcium and iron supplements can stop it working well — take calcium carbonate at least 4 hours apart from it."],
    side_effects=["Mostly when the dose is too high: trouble sleeping, headache, anxiety, sweating or hair loss"],
    warnings=["Tell your doctor if you have a heart problem, diabetes or an adrenal gland problem."],
    get_help=["High temperature with a fast or irregular heartbeat, fainting, or yellow skin/eyes", ALLERGY_HELP],
    key_warning={"en": "Take it on an empty stomach, 30–60 minutes before breakfast, and keep calcium or iron tablets well apart from it.",
                 "hi": "इसे खाली पेट, नाश्ते से 30–60 मिनट पहले लें, और कैल्शियम या आयरन की गोलियाँ इससे काफ़ी अंतर पर लें।",
                 "mr": "हे उपाशीपोटी, नाश्त्याच्या 30–60 मिनिटे आधी घ्या, आणि कॅल्शियम किंवा लोहाच्या गोळ्या यापासून बऱ्याच अंतराने घ्या."},
    sources=[NHS("levothyroxine", "Levothyroxine"), ODS("Calcium-Consumer", "Calcium fact sheet (interaction with levothyroxine)")]))

E.append(dict(
    key="methotrexate", aliases=[], class_group="dmard", high_alert=True, weekly_only=True,
    names={"en": "Methotrexate", "hi": "मेथोट्रेक्सेट", "mr": "मेथोट्रेक्सेट"},
    cls={"en": "Immune-system medicine — usually taken ONCE A WEEK", "hi": "प्रतिरक्षा तंत्र की दवा — आम तौर पर हफ़्ते में केवल एक बार", "mr": "रोगप्रतिकारक यंत्रणेचे औषध — साधारणपणे आठवड्यातून फक्त एकदा"},
    used_for={"en": "Rheumatoid arthritis, severe psoriasis and some other immune conditions; also some cancers.",
              "hi": "रूमेटॉइड आर्थराइटिस, गंभीर सोरायसिस और कुछ अन्य प्रतिरक्षा संबंधी बीमारियाँ; कुछ कैंसर में भी।",
              "mr": "संधिवात (रूमेटॉइड आर्थरायटिस), गंभीर सोरायसिस आणि काही इतर रोगप्रतिकारक आजार; काही कर्करोगांतही."},
    tips=["Usually taken once a week, on the same day each week.", "If folic acid is prescribed with it, take that on a different day."],
    side_effects=[],
    warnings=["Avoid alcohol.", "Use contraception while taking it and for at least 6 months after stopping — it can harm an unborn baby.",
              "It is not used while breastfeeding."],
    get_help=["Easy bruising or bleeding, a sudden sore throat or a high temperature", "A severe skin reaction", ALLERGY_HELP],
    key_warning={"en": "Usually taken ONCE A WEEK, not daily. Never take it more often than prescribed.",
                 "hi": "आम तौर पर हफ़्ते में केवल एक बार ली जाती है, रोज़ नहीं। बताए गए से ज़्यादा बार कभी न लें।",
                 "mr": "साधारणपणे आठवड्यातून फक्त एकदा घेतले जाते, रोज नाही. सांगितल्यापेक्षा जास्त वेळा कधीही घेऊ नका."},
    sources=[NHS("methotrexate", "Methotrexate")]))

E.append(dict(
    key="calcium carbonate", aliases=["calcium", "calcium citrate", "calcium citrate malate", "elemental calcium"], class_group="calcium",
    names={"en": "Calcium", "hi": "कैल्शियम", "mr": "कॅल्शियम"},
    cls={"en": "Mineral supplement", "hi": "खनिज सप्लीमेंट", "mr": "खनिज पूरक"},
    used_for={"en": "Topping up calcium when food doesn't give enough — calcium keeps bones strong and helps muscles and nerves work.",
              "hi": "जब भोजन से पर्याप्त कैल्शियम न मिले तब उसकी पूर्ति — कैल्शियम हड्डियों को मज़बूत रखता है और मांसपेशियों व नसों के काम में मदद करता है।",
              "mr": "आहारातून पुरेसे कॅल्शियम मिळत नसल्यास त्याची पूर्तता — कॅल्शियम हाडे मजबूत ठेवते आणि स्नायू व नसांच्या कार्यास मदत करते."},
    tips=["Calcium carbonate is absorbed best with food.", "The body absorbs 500 mg or less at a time best, so larger daily amounts are usually split."],
    side_effects=["Gas, bloating or constipation"],
    warnings=["Keep it at least 4 hours apart from thyroid medicine (levothyroxine) and 2 hours apart from some antibiotics such as ciprofloxacin.",
              "More is not better — too much calcium can cause problems."],
    get_help=[],
    key_warning={"en": "Take with food, and keep it apart from thyroid tablets (4 hours) and some antibiotics (2 hours).",
                 "hi": "खाने के साथ लें, और थायरॉइड की गोली (4 घंटे) व कुछ एंटीबायोटिक (2 घंटे) से अंतर रखें।",
                 "mr": "जेवणासोबत घ्या, आणि थायरॉइडची गोळी (4 तास) व काही अँटिबायोटिक्स (2 तास) यांपासून अंतर ठेवा."},
    sources=[ODS("Calcium-Consumer", "Calcium fact sheet")]))

E.append(dict(
    key="cholecalciferol", aliases=["vitamin d3", "colecalciferol"], class_group="vitamin_d",
    names={"en": "Vitamin D3 (cholecalciferol)", "hi": "विटामिन D3", "mr": "व्हिटॅमिन D3"},
    cls={"en": "Vitamin supplement", "hi": "विटामिन सप्लीमेंट", "mr": "जीवनसत्त्व पूरक"},
    used_for={"en": "Vitamin D helps your body absorb calcium to keep bones strong; it is given when vitamin D is low or to support bone health.",
              "hi": "विटामिन D शरीर को कैल्शियम सोखने में मदद करता है जिससे हड्डियाँ मज़बूत रहती हैं; विटामिन D कम होने पर या हड्डियों की सेहत के लिए दिया जाता है।",
              "mr": "व्हिटॅमिन D शरीराला कॅल्शियम शोषून घेण्यास मदत करते ज्यामुळे हाडे मजबूत राहतात; व्हिटॅमिन D कमी असल्यास किंवा हाडांच्या आरोग्यासाठी दिले जाते."},
    tips=["Take it exactly as prescribed — check how often (some strengths are not meant to be taken daily)."],
    side_effects=[],
    warnings=["Too much vitamin D can cause nausea, vomiting, weakness, confusion, thirst and kidney stones. The usual adult upper limit from all sources is 4,000 IU a day unless your doctor prescribes more."],
    get_help=[],
    key_warning={"en": "Take exactly as prescribed — too much vitamin D can be harmful.",
                 "hi": "बिलकुल बताए अनुसार लें — ज़्यादा विटामिन D नुक़सान कर सकता है।",
                 "mr": "अगदी सांगितल्याप्रमाणे घ्या — जास्त व्हिटॅमिन D हानिकारक ठरू शकते."},
    max_daily={"value": 4000, "unit": "iu", "basis": "NIH ODS adult upper limit from all sources (100 mcg)"},
    sources=[ODS("VitaminD-Consumer", "Vitamin D fact sheet")]))

for e in E:
    if not e.get("key_warning"):
        e.pop("key_warning", None)
    e["class"] = e.pop("cls")

out = {"version": "1.0", "checked_on": ACC,
       "note": "Plain-language facts, rewritten from the linked public sources. Edit scripts/_kb_source.py and re-run to change.",
       "entries": E}
path = Path(__file__).resolve().parent.parent / "data" / "drug_kb.json"
path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"wrote {path} with {len(E)} entries")
