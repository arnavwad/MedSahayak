/* MedSahayak — a chat assistant in plain JavaScript (no framework, so it loads instantly).

   You talk to an AI agent. The server streams back what the agent does, step by step:
   which tools it used (read the photo, look up a medicine, check medicines together, work out why each
   medicine was given), the medicine cards those tools produced, and finally the agent's answer.
   Pages (the part after # in the address):
     #/                chat
     #/med/r1/m0       "More info" page for one medicine
     #/history         saved on this device (off unless you turn it on)
     #/about           how it works and privacy
   Every bit of text that came from a photo, the user or an AI is escaped before it is shown. */
'use strict';

/* ------------------------------------------------------------------ text */
const T = {
  home_title: { en: 'What is this tablet?', hi: 'यह गोली क्या है?', mr: 'ही गोळी कोणती?' },
  home_sub: { en: "Type the name printed on the strip. You'll see what it is and what it's used for.", hi: 'पत्ते पर छपा नाम लिखें। आप देखेंगे कि यह क्या है और किस लिए दी जाती है।', mr: 'स्ट्रिपवर छापलेले नाव लिहा. ते काय आहे आणि कशासाठी दिले जाते ते तुम्हाला दिसेल.' },
  search_label: { en: 'Medicine name', hi: 'दवा का नाम', mr: 'औषधाचे नाव' },
  search_ph: { en: 'e.g. Dolo 650', hi: 'जैसे Dolo 650', mr: 'उदा. Dolo 650' },
  find: { en: 'Find', hi: 'खोजें', mr: 'शोधा' },
  any_brand: { en: 'Any brand', hi: 'कोई भी ब्रांड', mr: 'कोणताही ब्रँड' },
  or_photo: { en: 'Or start from a photo', hi: 'या फ़ोटो से शुरू करें', mr: 'किंवा फोटोपासून सुरू करा' },
  act_rx: { en: 'Read a prescription', hi: 'पर्ची पढ़ें', mr: 'प्रिस्क्रिप्शन वाचा' },
  act_rx_sub: { en: "A photo of the doctor's slip. Names and phone numbers are hidden before anything is sent.", hi: 'डॉक्टर की पर्ची की फ़ोटो। कुछ भी भेजने से पहले नाम और फ़ोन नंबर छिपा दिए जाते हैं।', mr: 'डॉक्टरांच्या चिठ्ठीचा फोटो. काहीही पाठवण्यापूर्वी नावे आणि फोन नंबर लपवले जातात.' },
  act_strip: { en: 'Photo of a strip', hi: 'पत्ते की फ़ोटो', mr: 'स्ट्रिपचा फोटो' },
  act_strip_sub: { en: 'Snap the back of the strip or the box to find out which medicine it is.', hi: 'पत्ते के पीछे या डिब्बे की फ़ोटो लें और जानें कि यह कौन-सी दवा है।', mr: 'स्ट्रिपच्या मागच्या बाजूचा किंवा बॉक्सचा फोटो घ्या आणि हे कोणते औषध आहे ते जाणून घ्या.' },
  recent: { en: 'Saved on this device', hi: 'इस डिवाइस पर सहेजी गई', mr: 'या डिव्हाइसवर जतन केलेली' },
  ai_bad: { en: "Photo reading isn't working right now: {e}. Check the key in the .env file and your internet connection, then press Run again.", hi: 'अभी फ़ोटो पढ़ना काम नहीं कर रहा: {e}। .env फ़ाइल में key और इंटरनेट कनेक्शन जाँचें, फिर से Run दबाएँ।', mr: 'सध्या फोटो वाचणे चालत नाही: {e}. .env फाइलमधील key आणि इंटरनेट कनेक्शन तपासा, मग पुन्हा Run दाबा.' },
  ai_off: { en: 'Reading photos is switched off until a free Gemini key is added to the .env file. Typing a name works fully.', hi: '.env फ़ाइल में मुफ़्त Gemini key जोड़ने तक फ़ोटो पढ़ना बंद है। नाम लिखकर खोजना पूरी तरह काम करता है।', mr: '.env फाइलमध्ये मोफत Gemini key जोडेपर्यंत फोटो वाचणे बंद आहे. नाव लिहून शोधणे पूर्णपणे चालते.' },
  sample_note: { en: 'The samples below still work.', hi: 'नीचे दिए नमूने फिर भी चलते हैं।', mr: 'खालील नमुने तरीही चालतात.' },
  disclaimer: { en: 'For understanding only — not a diagnosis or medical advice. Always follow your doctor and pharmacist. Do not start, stop or change any medicine because of this app.', hi: 'यह केवल समझने के लिए है — यह निदान या चिकित्सा सलाह नहीं है। हमेशा अपने डॉक्टर और फ़ार्मासिस्ट की बात मानें। इस ऐप के कारण कोई दवा शुरू, बंद या बदलें नहीं।', mr: 'हे फक्त समजून घेण्यासाठी आहे — हे निदान किंवा वैद्यकीय सल्ला नाही. नेहमी तुमच्या डॉक्टर आणि फार्मासिस्टचे ऐका. या ॲपमुळे कोणतेही औषध सुरू, बंद किंवा बदलू नका.' },
  emergency: { en: 'Emergency 112', hi: 'इमरजेंसी 112', mr: 'आपत्काल 112' },
  telemanas: { en: 'Tele-MANAS 14416 (mental health, free, 24×7)', hi: 'टेली-मानस 14416 (मानसिक स्वास्थ्य, मुफ़्त, 24×7)', mr: 'टेली-मानस 14416 (मानसिक आरोग्य, मोफत, 24×7)' },
  nav_history: { en: 'History', hi: 'इतिहास', mr: 'इतिहास' },
  nav_about: { en: 'How it works and privacy', hi: 'यह कैसे काम करता है और गोपनीयता', mr: 'हे कसे चालते आणि गोपनीयता' },
  back: { en: 'Back', hi: 'वापस', mr: 'मागे' },
  home: { en: 'Home', hi: 'होम', mr: 'मुख्यपृष्ठ' },
  all_meds: { en: 'All medicines', hi: 'सभी दवाएँ', mr: 'सर्व औषधे' },
  more_info: { en: 'More info', hi: 'और जानकारी', mr: 'अधिक माहिती' },
  listen: { en: 'Listen', hi: 'सुनें', mr: 'ऐका' },
  listen_all: { en: 'Listen to all', hi: 'सब सुनें', mr: 'सर्व ऐका' },
  stop: { en: 'Stop', hi: 'रोकें', mr: 'थांबवा' },
  loading: { en: 'Loading…', hi: 'लोड हो रहा है…', mr: 'लोड होत आहे…' },
  found_0: { en: 'No medicine found', hi: 'कोई दवा नहीं मिली', mr: 'कोणतेही औषध सापडले नाही' },
  found_1: { en: '1 medicine found', hi: '1 दवा मिली', mr: '1 औषध सापडले' },
  found_n: { en: '{n} medicines found', hi: '{n} दवाएँ मिलीं', mr: '{n} औषधे सापडली' },
  src_typed: { en: 'You searched for “{q}”', hi: 'आपने खोजा: “{q}”', mr: 'तुम्ही शोधले: “{q}”' },
  src_rx: { en: 'From your prescription', hi: 'आपकी पर्ची से', mr: 'तुमच्या प्रिस्क्रिप्शनमधून' },
  src_rx_n: { en: 'From your {n} prescriptions, checked together', hi: 'आपकी {n} पर्चियों से, साथ में जाँची गईं', mr: 'तुमच्या {n} प्रिस्क्रिप्शनमधून, एकत्र तपासले' },
  src_strip: { en: 'From your photo of the strip', hi: 'पत्ते की आपकी फ़ोटो से', mr: 'स्ट्रिपच्या तुमच्या फोटोतून' },
  demo_note: { en: 'Demo mode: showing the saved reading of this made-up sample.', hi: 'डेमो मोड: इस काल्पनिक नमूने की सहेजी हुई रीडिंग दिखा रहे हैं।', mr: 'डेमो मोड: या काल्पनिक नमुन्याचे जतन केलेले वाचन दाखवत आहोत.' },
  match_high: { en: 'Verified match', hi: 'पक्का मिलान', mr: 'खात्रीशीर जुळणी' },
  match_medium: { en: 'Likely — please confirm', hi: 'संभावित — पुष्टि करें', mr: 'बहुधा — खात्री करा' },
  match_low: { en: 'Not verified', hi: 'पक्का नहीं', mr: 'खात्री नाही' },
  used_for: { en: 'Used for', hi: 'किस लिए', mr: 'कशासाठी' },
  not_found: { en: 'We could not find this name in our list of Indian medicines. Please show the strip to your pharmacist.', hi: 'यह नाम हमारी भारतीय दवाओं की सूची में नहीं मिला। कृपया पत्ता अपने फ़ार्मासिस्ट को दिखाएँ।', mr: 'हे नाव आमच्या भारतीय औषधांच्या यादीत सापडले नाही. कृपया स्ट्रिप तुमच्या फार्मासिस्टला दाखवा.' },
  unclear: { en: 'This line could not be read clearly. Please ask your pharmacist.', hi: 'यह लाइन साफ़ पढ़ी नहीं जा सकी। कृपया अपने फ़ार्मासिस्ट से पूछें।', mr: 'ही ओळ स्पष्ट वाचता आली नाही. कृपया तुमच्या फार्मासिस्टला विचारा.' },
  possible: { en: 'Possible reading (not confirmed)', hi: 'संभावित नाम (पक्का नहीं)', mr: 'संभाव्य नाव (खात्री नाही)' },
  no_kb: { en: 'No summary for this one yet.', hi: 'इसका सारांश अभी नहीं है।', mr: 'याचा सारांश अजून नाही.' },
  slot_morning: { en: 'Morning', hi: 'सुबह', mr: 'सकाळ' },
  slot_afternoon: { en: 'Afternoon', hi: 'दोपहर', mr: 'दुपार' },
  slot_evening: { en: 'Evening', hi: 'शाम', mr: 'संध्याकाळ' },
  slot_night: { en: 'Night', hi: 'रात', mr: 'रात्र' },
  food_after: { en: 'After food', hi: 'खाने के बाद', mr: 'जेवणानंतर' },
  food_before: { en: 'Before food', hi: 'खाने से पहले', mr: 'जेवणापूर्वी' },
  food_with: { en: 'With food', hi: 'खाने के साथ', mr: 'जेवणासोबत' },
  food_empty: { en: 'Empty stomach', hi: 'खाली पेट', mr: 'उपाशीपोटी' },
  days: { en: 'For {n} days', hi: '{n} दिन तक', mr: '{n} दिवस' },
  day1: { en: 'For 1 day', hi: '1 दिन', mr: '1 दिवस' },
  as_needed: { en: 'Only when needed', hi: 'ज़रूरत होने पर ही', mr: 'गरज असेल तेव्हाच' },
  weekly: { en: 'Once a week', hi: 'हफ़्ते में एक बार', mr: 'आठवड्यातून एकदा' },
  sec_what: { en: 'What it is', hi: 'यह क्या है', mr: 'हे काय आहे' },
  sec_used: { en: "What it's used for", hi: 'यह किस लिए दी जाती है', mr: 'हे कशासाठी दिले जाते' },
  sec_how: { en: 'How to take it', hi: 'कैसे लें', mr: 'कसे घ्यावे' },
  sec_how_note: { en: 'As written on your prescription', hi: 'जैसा आपकी पर्ची पर लिखा है', mr: 'तुमच्या प्रिस्क्रिप्शनवर लिहिल्याप्रमाणे' },
  written_as: { en: 'Written on the prescription', hi: 'पर्ची पर लिखा है', mr: 'प्रिस्क्रिप्शनवर लिहिले आहे' },
  sec_why: { en: 'Why it may have been prescribed', hi: 'यह क्यों दी गई हो सकती है', mr: 'हे का दिले असावे' },
  sec_simple: { en: 'In simple words', hi: 'आसान शब्दों में', mr: 'सोप्या शब्दांत' },
  simple_note: { en: 'Written by AI, only from the checked facts on this page.', hi: 'AI ने केवल इस पेज की जाँची हुई जानकारी से लिखा है।', mr: 'AI ने फक्त या पानावरील तपासलेल्या माहितीवरून लिहिले आहे.' },
  simple_loading: { en: 'Writing a simple explanation…', hi: 'आसान व्याख्या लिख रहे हैं…', mr: 'सोपे स्पष्टीकरण लिहित आहोत…' },
  sec_careful: { en: 'Be careful', hi: 'सावधानी', mr: 'काळजी घ्या' },
  sec_side: { en: 'Common side effects', hi: 'आम दुष्प्रभाव', mr: 'सामान्य दुष्परिणाम' },
  sec_help: { en: 'Get medical help at once if', hi: 'तुरंत डॉक्टर के पास जाएँ अगर', mr: 'लगेच वैद्यकीय मदत घ्या जर' },
  sec_tips: { en: 'General tips', hi: 'सामान्य सुझाव', mr: 'सामान्य सूचना' },
  sec_alts: { en: 'Other medicines with this name', hi: 'इसी नाम की दूसरी दवाएँ', mr: 'याच नावाची इतर औषधे' },
  sec_notes: { en: 'Please note', hi: 'ध्यान दें', mr: 'लक्षात घ्या' },
  sec_fda: { en: 'From the official US FDA label', hi: 'अमेरिकी FDA के आधिकारिक लेबल से', mr: 'अमेरिकन FDA च्या अधिकृत लेबलवरून' },
  in_english: { en: '', hi: '(अंग्रेज़ी में)', mr: '(इंग्रजीत)' },
  sources: { en: 'Sources', hi: 'स्रोत', mr: 'स्रोत' },
  made_by: { en: 'Made by {m}', hi: 'निर्माता: {m}', mr: 'उत्पादक: {m}' },
  combo_note: { en: 'Combination medicines can contain more ingredients than our list shows. Check the strip label.', hi: 'मिश्रित दवाओं में हमारी सूची से ज़्यादा घटक हो सकते हैं। पत्ते पर लिखा लेबल देखें।', mr: 'मिश्र औषधांमध्ये आमच्या यादीपेक्षा जास्त घटक असू शकतात. स्ट्रिपवरील लेबल तपासा.' },
  ask_title: { en: 'Ask about this medicine', hi: 'इस दवा के बारे में पूछें', mr: 'या औषधाबद्दल विचारा' },
  ask_ph: { en: 'e.g. Can I take it on an empty stomach?', hi: 'जैसे क्या इसे खाली पेट ले सकते हैं?', mr: 'उदा. हे उपाशीपोटी घेऊ शकतो का?' },
  ask_btn: { en: 'Ask', hi: 'पूछें', mr: 'विचारा' },
  ask_wait: { en: 'Checking…', hi: 'जाँच रहे हैं…', mr: 'तपासत आहोत…' },
  ask_badge: { en: 'Answered only from checked facts.', hi: 'केवल जाँची हुई जानकारी से जवाब।', mr: 'फक्त तपासलेल्या माहितीवरून उत्तर.' },
  add_another: { en: 'Add another prescription', hi: 'एक और पर्ची जोड़ें', mr: 'आणखी एक प्रिस्क्रिप्शन जोडा' },
  add_another_sub: { en: 'Got medicines from two doctors? Add the other slip and we check them together for repeats.', hi: 'दो डॉक्टरों से दवाएँ मिली हैं? दूसरी पर्ची जोड़ें, हम दोनों को साथ में जाँचेंगे ताकि कोई दवा दोहराई न जाए।', mr: 'दोन डॉक्टरांकडून औषधे मिळाली आहेत? दुसरी चिठ्ठी जोडा, एकच औषध पुन्हा येऊ नये म्हणून आम्ही दोन्ही एकत्र तपासू.' },
  new_search: { en: 'New search', hi: 'नई खोज', mr: 'नवीन शोध' },
  start_over: { en: 'Start over', hi: 'फिर से शुरू करें', mr: 'पुन्हा सुरू करा' },
  save_toggle: { en: 'Save to history on this device', hi: 'इस डिवाइस पर इतिहास में सहेजें', mr: 'या डिव्हाइसवर इतिहासात जतन करा' },
  saved: { en: 'Saved on this device.', hi: 'इस डिवाइस पर सहेजा गया।', mr: 'या डिव्हाइसवर जतन केले.' },
  scan_title: { en: 'Read a prescription', hi: 'पर्ची पढ़ें', mr: 'प्रिस्क्रिप्शन वाचा' },
  step_photo: { en: 'Choose a photo', hi: 'फ़ोटो चुनें', mr: 'फोटो निवडा' },
  choose_photo: { en: 'Upload a photo', hi: 'फ़ोटो अपलोड करें', mr: 'फोटो अपलोड करा' },
  use_camera: { en: 'Use the camera', hi: 'कैमरा इस्तेमाल करें', mr: 'कॅमेरा वापरा' },
  snap: { en: 'Take photo', hi: 'फ़ोटो लें', mr: 'फोटो घ्या' },
  cancel: { en: 'Cancel', hi: 'रद्द करें', mr: 'रद्द करा' },
  cam_tip: { en: 'Hold it close, flat and still, in good light, so the writing fills most of the picture.', hi: 'इसे पास, सीधा और स्थिर, अच्छी रोशनी में पकड़ें ताकि लिखावट तस्वीर का ज़्यादातर हिस्सा भर दे।', mr: 'ते जवळ, सपाट आणि स्थिर, चांगल्या प्रकाशात धरा, म्हणजे अक्षरे चित्राचा बहुतेक भाग भरतील.' },
  cam_denied: { en: "Couldn't open the camera ({e}). Allow camera access for your browser in System Settings → Privacy & Security → Camera, or upload a photo instead.", hi: 'कैमरा नहीं खुल सका ({e})। System Settings → Privacy & Security → Camera में अपने ब्राउज़र को कैमरा की अनुमति दें, या फ़ोटो अपलोड करें।', mr: 'कॅमेरा उघडता आला नाही ({e}). System Settings → Privacy & Security → Camera मध्ये तुमच्या ब्राउझरला कॅमेरा परवानगी द्या, किंवा फोटो अपलोड करा.' },
  photo_tip: { en: 'Lay the slip flat in good light and take the photo from straight above.', hi: 'पर्ची को अच्छी रोशनी में सीधा रखें और ठीक ऊपर से फ़ोटो लें।', mr: 'चिठ्ठी चांगल्या प्रकाशात सपाट ठेवा आणि अगदी वरून फोटो घ्या.' },
  try_sample: { en: 'Or try a made-up sample (no real patient):', hi: 'या एक काल्पनिक नमूना आज़माएँ (कोई असली मरीज़ नहीं):', mr: 'किंवा एक काल्पनिक नमुना वापरून पाहा (खरा रुग्ण नाही):' },
  sample_n: { en: 'Sample prescription {n}', hi: 'नमूना पर्ची {n}', mr: 'नमुना प्रिस्क्रिप्शन {n}' },
  step_check: { en: 'Check what will be sent', hi: 'जाँचें कि क्या भेजा जाएगा', mr: 'काय पाठवले जाईल ते तपासा' },
  hiding: { en: 'Hiding personal details on this computer…', hi: 'इस कंप्यूटर पर निजी जानकारी छिपा रहे हैं…', mr: 'या संगणकावर खाजगी माहिती लपवत आहोत…' },
  paint_hint: { en: 'Black boxes hide personal details. Drag your finger or mouse over anything else you want hidden.', hi: 'काले डिब्बे निजी जानकारी छिपाते हैं। जो भी और छिपाना हो, उस पर उँगली या माउस खींचें।', mr: 'काळे चौकोन खाजगी माहिती लपवतात. आणखी काही लपवायचे असेल त्यावर बोट किंवा माउस ओढा.' },
  hidden_auto: { en: 'Hidden automatically: {items}.', hi: 'अपने-आप छिपाया गया: {items}।', mr: 'आपोआप लपवले: {items}.' },
  hidden_none: { en: 'Nothing was found automatically. Please check the photo yourself.', hi: 'अपने-आप कुछ नहीं मिला। कृपया ख़ुद फ़ोटो जाँचें।', mr: 'आपोआप काही सापडले नाही. कृपया स्वतः फोटो तपासा.' },
  hidden_top: { en: 'The top of the page is covered, because automatic hiding is not installed on this computer. Drag over any other names or numbers.', hi: 'ऊपर का हिस्सा ढका गया है, क्योंकि इस कंप्यूटर पर अपने-आप छिपाने की सुविधा इंस्टॉल नहीं है। बाकी नाम या नंबर पर खींचकर छिपाएँ।', mr: 'पानाचा वरचा भाग झाकला आहे, कारण या संगणकावर आपोआप लपवण्याची सोय इंस्टॉल नाही. इतर नावे किंवा नंबरवर ओढून लपवा.' },
  undo: { en: 'Undo', hi: 'पिछला हटाएँ', mr: 'मागचे काढा' },
  change_photo: { en: 'Change photo', hi: 'फ़ोटो बदलें', mr: 'फोटो बदला' },
  step_explain: { en: 'Explain it', hi: 'समझाएँ', mr: 'समजावून सांगा' },
  explain_btn: { en: 'Explain this prescription', hi: 'यह पर्ची समझाएँ', mr: 'हे प्रिस्क्रिप्शन समजावा' },
  prog_read: { en: 'Reading the handwriting', hi: 'लिखावट पढ़ रहे हैं', mr: 'अक्षर वाचत आहोत' },
  prog_find: { en: 'Finding each tablet in the medicine list', hi: 'दवा सूची में हर गोली पहचान रहे हैं', mr: 'औषध यादीत प्रत्येक गोळी ओळखत आहोत' },
  prog_check: { en: 'Checking for problems', hi: 'समस्याएँ जाँच रहे हैं', mr: 'अडचणी तपासत आहोत' },
  read_fail: { en: "Couldn't read the photo: {e}", hi: 'फ़ोटो पढ़ी नहीं जा सकी: {e}', mr: 'फोटो वाचता आला नाही: {e}' },
  read_fail_tip: { en: 'Try a clearer photo, or type the medicine names on the home page.', hi: 'साफ़ फ़ोटो आज़माएँ, या होम पेज पर दवा का नाम लिखें।', mr: 'अधिक स्पष्ट फोटो वापरा, किंवा मुख्यपृष्ठावर औषधाचे नाव लिहा.' },
  strip_title: { en: 'Photo of a strip or box', hi: 'पत्ते या डिब्बे की फ़ोटो', mr: 'स्ट्रिप किंवा बॉक्सचा फोटो' },
  strip_tip: { en: 'Photograph the side where the name and ingredients are printed.', hi: 'उस तरफ़ की फ़ोटो लें जहाँ नाम और घटक छपे हों।', mr: 'ज्या बाजूला नाव आणि घटक छापलेले आहेत त्या बाजूचा फोटो घ्या.' },
  reading_strip: { en: 'Reading the strip…', hi: 'पत्ता पढ़ रहे हैं…', mr: 'स्ट्रिप वाचत आहोत…' },
  try_sample_strip: { en: 'Or try a made-up sample strip:', hi: 'या एक काल्पनिक नमूना पत्ता आज़माएँ:', mr: 'किंवा एक काल्पनिक नमुना स्ट्रिप वापरून पाहा:' },
  hist_title: { en: 'History on this device', hi: 'इस डिवाइस का इतिहास', mr: 'या डिव्हाइसवरील इतिहास' },
  hist_about: { en: 'Kept only in this browser, never on a server. No photos and no names: just the date and the medicines.', hi: 'केवल इसी ब्राउज़र में रखा जाता है, किसी सर्वर पर नहीं। कोई फ़ोटो या नाम नहीं: सिर्फ़ तारीख़ और दवाएँ।', mr: 'फक्त याच ब्राउझरमध्ये ठेवले जाते, कोणत्याही सर्व्हरवर नाही. फोटो किंवा नावे नाहीत: फक्त तारीख आणि औषधे.' },
  hist_empty: { en: 'Nothing saved yet. Turn on “Save to history” above, then look up a medicine.', hi: 'अभी कुछ सहेजा नहीं गया। ऊपर “इतिहास में सहेजें” चालू करें, फिर कोई दवा देखें।', mr: 'अजून काही जतन केलेले नाही. वर “इतिहासात जतन करा” चालू करा, मग एखादे औषध पाहा.' },
  delete: { en: 'Delete', hi: 'हटाएँ', mr: 'हटवा' },
  delete_all: { en: 'Delete all history', hi: 'पूरा इतिहास हटाएँ', mr: 'सर्व इतिहास हटवा' },
  kind_typed: { en: 'Searched', hi: 'खोजा', mr: 'शोधले' },
  kind_prescription: { en: 'Prescription', hi: 'पर्ची', mr: 'प्रिस्क्रिप्शन' },
  kind_medicine_pack: { en: 'Strip photo', hi: 'पत्ते की फ़ोटो', mr: 'स्ट्रिपचा फोटो' },
  sos_title: { en: 'This could be an emergency', hi: 'यह इमरजेंसी हो सकती है', mr: 'ही आपत्कालीन स्थिती असू शकते' },
  support_title: { en: 'Please reach out now', hi: 'कृपया अभी मदद लें', mr: 'कृपया आत्ताच मदत घ्या' },
  call: { en: 'Call {n}', hi: '{n} पर कॉल करें', mr: '{n} वर कॉल करा' },
  oops: { en: 'Something went wrong: {e}', hi: 'कुछ गड़बड़ हुई: {e}', mr: 'काहीतरी चुकले: {e}' },
  type_name: { en: 'Type a medicine name, for example Dolo 650.', hi: 'दवा का नाम लिखें, जैसे Dolo 650।', mr: 'औषधाचे नाव लिहा, उदा. Dolo 650.' },
  voice_off: { en: 'Voice is not available right now. Check the internet connection.', hi: 'अभी आवाज़ उपलब्ध नहीं है। इंटरनेट कनेक्शन जाँचें।', mr: 'सध्या आवाज उपलब्ध नाही. इंटरनेट कनेक्शन तपासा.' },
  nothing_open: { en: 'Nothing to show yet. Search for a medicine first.', hi: 'अभी दिखाने को कुछ नहीं है। पहले कोई दवा खोजें।', mr: 'अजून दाखवण्यासारखे काही नाही. आधी एखादे औषध शोधा.' },
  about_title: { en: 'How MedSahayak works', hi: 'MedSahayak कैसे काम करता है', mr: 'MedSahayak कसे चालते' },
};

const PII = {
  name: { en: 'name', hi: 'नाम', mr: 'नाव' },
  contact_or_id: { en: 'contact or ID field', hi: 'संपर्क/आईडी', mr: 'संपर्क/आयडी' },
  phone: { en: 'phone number', hi: 'फ़ोन नंबर', mr: 'फोन नंबर' },
  email: { en: 'email', hi: 'ईमेल', mr: 'ईमेल' },
  id_number: { en: 'ID number', hi: 'आईडी नंबर', mr: 'आयडी क्रमांक' },
  doctor_details: { en: "doctor's name and degree", hi: 'डॉक्टर का नाम/डिग्री', mr: 'डॉक्टरांचे नाव/पदवी' },
  registration_no: { en: 'registration number', hi: 'रजिस्ट्रेशन नंबर', mr: 'नोंदणी क्रमांक' },
  address: { en: 'address', hi: 'पता', mr: 'पत्ता' },
};

const NOTES = {
  'This name is used for more than one different medicine in India. Check the strip and ask your pharmacist.': { hi: 'भारत में यह नाम एक से ज़्यादा अलग दवाओं के लिए इस्तेमाल होता है। पत्ता देखें और फ़ार्मासिस्ट से पूछें।', mr: 'भारतात हे नाव एकापेक्षा जास्त वेगवेगळ्या औषधांसाठी वापरले जाते. स्ट्रिप पाहा आणि फार्मासिस्टला विचारा.' },
  'Other products share this name — check the strength on your strip.': { hi: 'इस नाम से दूसरी दवाएँ भी आती हैं। पत्ते पर ताक़त (mg) देखें।', mr: 'या नावाने इतर औषधेही येतात. स्ट्रिपवरील ताकद (mg) तपासा.' },
  'Several different medicines start with this name. Check the full name on the strip.': { hi: 'इस नाम से कई अलग दवाएँ शुरू होती हैं। पत्ते पर पूरा नाम देखें।', mr: 'या नावाने अनेक वेगवेगळी औषधे सुरू होतात. स्ट्रिपवरील पूर्ण नाव पाहा.' },
  'Matches the ingredients printed on the pack.': { hi: 'पैक पर छपे घटकों से मेल खाता है।', mr: 'पॅकवर छापलेल्या घटकांशी जुळते.' },
  'The ingredients printed on the pack differ from our database entry — we show the printed ones. Trust the pack label.': { hi: 'पैक पर छपे घटक हमारी सूची से अलग हैं। हम छपे हुए घटक दिखा रहे हैं। पैक के लेबल पर भरोसा करें।', mr: 'पॅकवर छापलेले घटक आमच्या यादीपेक्षा वेगळे आहेत. आम्ही छापलेले घटक दाखवत आहोत. पॅकच्या लेबलवर विश्वास ठेवा.' },
  "The strength on the prescription does not match this product's strength — please confirm with your pharmacist.": { hi: 'पर्ची पर लिखी ताक़त इस दवा की ताक़त से मेल नहीं खाती। कृपया फ़ार्मासिस्ट से पुष्टि करें।', mr: 'प्रिस्क्रिप्शनवरील ताकद या औषधाच्या ताकदीशी जुळत नाही. कृपया फार्मासिस्टकडून खात्री करा.' },
};


const ABOUT_LIMITS = {
  en: 'MedSahayak helps you understand; it does not diagnose. It can misread handwriting, and the medicine list can have errors or old entries. Always confirm with your doctor or pharmacist.',
  hi: 'MedSahayak समझने में मदद करता है; यह निदान नहीं करता। यह लिखावट गलत पढ़ सकता है, और दवा सूची में गलतियाँ या पुरानी जानकारी हो सकती है। हमेशा अपने डॉक्टर या फ़ार्मासिस्ट से पुष्टि करें।',
  mr: 'MedSahayak समजून घेण्यास मदत करते; ते निदान करत नाही. ते अक्षर चुकीचे वाचू शकते, आणि औषध यादीत चुका किंवा जुनी माहिती असू शकते. नेहमी तुमच्या डॉक्टर किंवा फार्मासिस्टकडून खात्री करा.',
};


/* ------------------------------------------------------------------ chat text */
Object.assign(T, {
  chat_hello: { en: "Namaste! I'm MedSahayak. Send me a photo of a prescription or a medicine strip, or ask about any medicine. I'll tell you what each tablet is, what it's for, how to take it as written, and why it was likely given.", hi: 'नमस्ते! मैं MedSahayak हूँ। मुझे पर्ची या दवा के पत्ते की फ़ोटो भेजें, या किसी भी दवा के बारे में पूछें। मैं बताऊँगा कि हर गोली क्या है, किस लिए है, लिखे अनुसार कैसे लेनी है, और शायद क्यों दी गई।', mr: 'नमस्कार! मी MedSahayak. मला प्रिस्क्रिप्शन किंवा औषधाच्या स्ट्रिपचा फोटो पाठवा, किंवा कोणत्याही औषधाबद्दल विचारा. प्रत्येक गोळी काय आहे, कशासाठी आहे, लिहिल्याप्रमाणे कशी घ्यायची आणि बहुधा का दिली, ते मी सांगेन.' },
  chat_ph: { en: 'Ask about a medicine…', hi: 'किसी दवा के बारे में पूछें…', mr: 'औषधाबद्दल विचारा…' },
  fine_short: { en: 'For understanding only, not medical advice.', hi: 'केवल समझने के लिए, चिकित्सा सलाह नहीं।', mr: 'फक्त समजण्यासाठी, वैद्यकीय सल्ला नाही.' },
  sample_note: { en: 'The sample prescriptions still work.', hi: 'नमूना पर्चियाँ फिर भी चलती हैं।', mr: 'नमुना प्रिस्क्रिप्शन तरीही चालतात.' },
  send: { en: 'Send', hi: 'भेजें', mr: 'पाठवा' },
  add_photo: { en: 'Add a photo', hi: 'फ़ोटो जोड़ें', mr: 'फोटो जोडा' },
  speak_btn: { en: 'Speak', hi: 'बोलें', mr: 'बोला' },
  listening: { en: 'Listening… speak now', hi: 'सुन रहा हूँ… अब बोलें', mr: 'ऐकत आहे… आता बोला' },
  new_chat: { en: 'New chat', hi: 'नई बातचीत', mr: 'नवीन संवाद' },
  q_dolo: { en: 'What is Dolo 650?', hi: 'Dolo 650 क्या है?', mr: 'Dolo 650 काय आहे?' },
  q_dose: { en: 'What does 1-0-1 after food mean?', hi: '1-0-1 खाने के बाद का क्या मतलब है?', mr: '1-0-1 जेवणानंतर म्हणजे काय?' },
  q_why: { en: 'Why is Pan 40 given with Combiflam?', hi: 'Combiflam के साथ Pan 40 क्यों दी जाती है?', mr: 'Combiflam सोबत Pan 40 का दिले जाते?' },
  ask_what: { en: 'What is {x}?', hi: '{x} क्या है?', mr: '{x} काय आहे?' },
  photo_rx: { en: 'Prescription photo', hi: 'पर्ची की फ़ोटो', mr: 'प्रिस्क्रिप्शनचा फोटो' },
  photo_strip: { en: 'Strip or box photo', hi: 'पत्ते/डिब्बे की फ़ोटो', mr: 'स्ट्रिप/बॉक्सचा फोटो' },
  sheet_rx: { en: 'Send a prescription', hi: 'पर्ची भेजें', mr: 'प्रिस्क्रिप्शन पाठवा' },
  sheet_strip: { en: 'Send a strip or box', hi: 'पत्ता या डिब्बा भेजें', mr: 'स्ट्रिप किंवा बॉक्स पाठवा' },
  send_photo: { en: 'Send to MedSahayak', hi: 'MedSahayak को भेजें', mr: 'MedSahayak ला पाठवा' },
  close: { en: 'Close', hi: 'बंद करें', mr: 'बंद करा' },
  why_title: { en: 'Why was it given?', hi: 'यह क्यों दी गई?', mr: 'हे का दिले?' },
  basis_written: { en: 'Written on prescription', hi: 'पर्ची पर लिखा है', mr: 'प्रिस्क्रिप्शनवर लिहिले आहे' },
  basis_likely: { en: 'Likely reason', hi: 'संभावित कारण', mr: 'बहुधा कारण' },
  basis_unknown: { en: 'Not sure', hi: 'पक्का नहीं', mr: 'खात्री नाही' },
  why_ai_note: { en: 'Reasoned by AI only from what is written on the prescription and the checked facts. Only your doctor can confirm.', hi: 'AI ने केवल पर्ची पर लिखी बात और जाँची हुई जानकारी से सोचा है। पक्का केवल आपके डॉक्टर बता सकते हैं।', mr: 'AI ने फक्त प्रिस्क्रिप्शनवर लिहिलेले आणि तपासलेल्या माहितीवरून विचार केला आहे. नक्की फक्त तुमचे डॉक्टर सांगू शकतात.' },
  why_rule_note: { en: 'From the checked facts. Only your doctor can confirm.', hi: 'जाँची हुई जानकारी से। पक्का केवल आपके डॉक्टर बता सकते हैं।', mr: 'तपासलेल्या माहितीवरून. नक्की फक्त तुमचे डॉक्टर सांगू शकतात.' },
  trace: { en: 'How I worked this out', hi: 'मैंने यह कैसे पता किया', mr: 'मी हे कसे शोधले' },
  ask_in_chat: { en: 'Ask about this in the chat', hi: 'इसके बारे में चैट में पूछें', mr: 'याबद्दल चॅटमध्ये विचारा' },
  back_chat: { en: 'Back to chat', hi: 'चैट पर वापस', mr: 'चॅटवर परत' },
  by_rules: { en: 'Answered from checked data (AI not used)', hi: 'जाँची हुई जानकारी से जवाब (AI नहीं)', mr: 'तपासलेल्या माहितीवरून उत्तर (AI नाही)' },
  tap_med: { en: 'Tap a medicine to see what it is used for, why it was given and more.', hi: 'किसी दवा पर टैप करें: वह किस लिए है, क्यों दी गई और ज़्यादा जानकारी।', mr: 'औषधावर टॅप करा: ते कशासाठी आहे, का दिले आणि अधिक माहिती.' },
  translating: { en: 'Translating…', hi: 'अनुवाद हो रहा है…', mr: 'भाषांतर होत आहे…' },
  tr_fail: { en: 'Could not translate the earlier replies right now. New replies will come in this language.', hi: 'पिछले जवाबों का अनुवाद अभी नहीं हो सका। नए जवाब इसी भाषा में आएँगे।', mr: 'आधीच्या उत्तरांचे भाषांतर आत्ता झाले नाही. नवीन उत्तरे याच भाषेत येतील.' },
  reading_last: { en: 'Reading the last answer aloud', hi: 'आख़िरी जवाब पढ़कर सुना रहा हूँ', mr: 'शेवटचे उत्तर वाचून दाखवत आहे' },
  nothing_to_read: { en: 'There is no answer to read yet.', hi: 'अभी सुनाने के लिए कोई जवाब नहीं है।', mr: 'अजून वाचून दाखवण्यासाठी उत्तर नाही.' },
  check_saved: { en: 'Check with my saved medicines ({n})', hi: 'मेरी सहेजी दवाओं से जाँचें ({n})', mr: 'माझ्या जतन केलेल्या औषधांसोबत तपासा ({n})' },
  check_saved_say: { en: 'Check these with my saved medicines', hi: 'इन्हें मेरी सहेजी दवाओं के साथ जाँचें', mr: 'ही माझ्या जतन केलेल्या औषधांसोबत तपासा' },
  ja_green: { en: 'Exact Jan Aushadhi match', hi: 'जन औषधि में बिल्कुल यही दवा', mr: 'जन औषधीमध्ये नेमके हेच औषध' },
  ja_green_sub: { en: 'Same ingredients, same strength, same form.', hi: 'वही साल्ट, वही ताक़त, वही रूप।', mr: 'तेच सॉल्ट, तीच ताकद, तेच स्वरूप.' },
  ja_yellow: { en: 'Close match: ask the chemist first', hi: 'मिलती-जुलती दवा: पहले केमिस्ट से पूछें', mr: 'जवळचे औषध: आधी केमिस्टला विचारा' },
  ja_yellow_sub: { en: 'Jan Aushadhi has the same salt, but something is different. Switch only if the chemist or doctor says it suits you.', hi: 'जन औषधि में वही साल्ट है, पर कुछ अलग है। केमिस्ट या डॉक्टर के कहने पर ही बदलें।', mr: 'जन औषधीमध्ये तेच सॉल्ट आहे, पण काहीतरी वेगळे आहे. केमिस्ट किंवा डॉक्टरांनी सांगितले तरच बदला.' },
  ja_red: { en: 'Not in the Jan Aushadhi list', hi: 'जन औषधि सूची में नहीं', mr: 'जन औषधी यादीत नाही' },
  ja_red_sub: { en: 'Ask at the Kendra (the list keeps growing), or see the same-salt brands below.', hi: 'केंद्र पर पूछें (सूची बढ़ती रहती है), या नीचे उसी साल्ट के ब्रांड देखें।', mr: 'केंद्रात विचारा (यादी वाढत असते), किंवा खाली त्याच सॉल्टचे ब्रँड पाहा.' },
  why_strength: { en: 'Different strength', hi: 'ताक़त अलग', mr: 'ताकद वेगळी' },
  why_release: { en: 'Slow-release type may differ', hi: 'धीरे असर (release) का प्रकार अलग हो सकता है', mr: 'हळू परिणामाचा (release) प्रकार वेगळा असू शकतो' },
  why_form: { en: 'Different form (e.g. syrup, not tablet)', hi: 'अलग रूप (जैसे गोली की जगह सिरप)', mr: 'वेगळे स्वरूप (उदा. गोळीऐवजी सिरप)' },
  pill_green: { en: 'Exact', hi: 'बिल्कुल वही', mr: 'नेमके तेच' },
  pill_yellow: { en: 'Ask chemist', hi: 'केमिस्ट से पूछें', mr: 'केमिस्टला विचारा' },
  pill_red: { en: 'Not listed', hi: 'सूची में नहीं', mr: 'यादीत नाही' },
  ai_summary: { en: 'AI summary', hi: 'AI सारांश', mr: 'AI सारांश' },
  ai_tag: { en: 'AI', hi: 'AI', mr: 'AI' },
  se_title: { en: 'Side effects', hi: 'दुष्प्रभाव', mr: 'दुष्परिणाम' },
  se_loading: { en: 'Getting the side effects…', hi: 'दुष्प्रभाव ला रहा हूँ…', mr: 'दुष्परिणाम आणत आहे…' },
  se_none: { en: 'No common side effects listed for this one.', hi: 'इसके आम दुष्प्रभाव सूची में नहीं हैं।', mr: 'याचे सामान्य दुष्परिणाम यादीत नाहीत.' },
  se_error: { en: 'Couldn’t get the side effects right now. Close and open this again in a minute.', hi: 'अभी दुष्प्रभाव नहीं मिल पाए। एक मिनट बाद इसे बंद करके फिर खोलें।', mr: 'आत्ता दुष्परिणाम मिळाले नाहीत. एका मिनिटाने हे बंद करून पुन्हा उघडा.' },
  se_ai_more: { en: 'More, from the AI:', hi: 'और, AI से:', mr: 'आणखी, AI कडून:' },
  se_ai_for: { en: '{x}, from the AI:', hi: '{x}, AI से:', mr: '{x}, AI कडून:' },
  ja_code: { en: 'Drug code {c}: open the official list', hi: 'ड्रग कोड {c}: सरकारी सूची खोलें', mr: 'औषध कोड {c}: सरकारी यादी उघडा' },
  ja_code_how: { en: 'Tap: its name is copied and the official Jan Aushadhi list opens. Paste it in the search box there to see just this medicine (or search the code).', hi: 'दबाएँ: दवा का नाम कॉपी होगा और जन औषधि की सरकारी सूची खुलेगी। वहाँ सर्च बॉक्स में पेस्ट करें, सिर्फ़ यही दवा दिखेगी (या कोड से खोजें)।', mr: 'दाबा: औषधाचे नाव कॉपी होईल आणि जन औषधीची सरकारी यादी उघडेल. तिथे शोध चौकटीत पेस्ट करा, फक्त हेच औषध दिसेल (किंवा कोडने शोधा).' },
  facts_loading: { en: 'Getting a short summary…', hi: 'छोटा सारांश ला रहा हूँ…', mr: 'छोटा सारांश आणत आहे…' },
  why_short: { en: 'Why given:', hi: 'क्यों दी:', mr: 'का दिले:' },
  alt_more: { en: 'More options and price notes', hi: 'और विकल्प और दाम की जानकारी', mr: 'अधिक पर्याय आणि किमतीची माहिती' },
  took: { en: 'in {s} s', hi: '{s} सेकंड में', mr: '{s} सेकंदांत' },
  by_ai: { en: 'AI agent · facts from checked tools', hi: 'AI एजेंट · जानकारी जाँचे हुए टूल से', mr: 'AI एजंट · माहिती तपासलेल्या साधनांतून' },
  st_thinking: { en: 'Thinking…', hi: 'सोच रहा हूँ…', mr: 'विचार करत आहे…' },
  st_next: { en: 'Deciding the next step…', hi: 'अगला कदम तय कर रहा हूँ…', mr: 'पुढची पायरी ठरवत आहे…' },
  st_read_photo: { en: 'Reading the photo', hi: 'फ़ोटो पढ़ रहा हूँ', mr: 'फोटो वाचत आहे' },
  st_find_medicine: { en: 'Looking up “{a}” in 2.5 lakh Indian medicines', hi: '2.5 लाख भारतीय दवाओं में “{a}” खोज रहा हूँ', mr: '2.5 लाख भारतीय औषधांमध्ये “{a}” शोधत आहे' },
  st_medicine_details: { en: 'Checking trusted facts (NHS, MedlinePlus)', hi: 'भरोसेमंद जानकारी जाँच रहा हूँ (NHS, MedlinePlus)', mr: 'विश्वासार्ह माहिती तपासत आहे (NHS, MedlinePlus)' },
  st_check_together: { en: 'Checking all your medicines together', hi: 'आपकी सभी दवाएँ साथ में जाँच रहा हूँ', mr: 'तुमची सर्व औषधे एकत्र तपासत आहे' },
  st_explain_why_given: { en: 'Working out why each medicine was given', hi: 'हर दवा क्यों दी गई, यह समझ रहा हूँ', mr: 'प्रत्येक औषध का दिले ते समजून घेत आहे' },
  st_explain_dose: { en: 'Decoding the dose “{a}”', hi: 'खुराक “{a}” समझ रहा हूँ', mr: 'डोस “{a}” समजून घेत आहे' },
  st_my_saved_medicines: { en: 'Looking at medicines saved on this device', hi: 'इस डिवाइस पर सहेजी दवाएँ देख रहा हूँ', mr: 'या डिव्हाइसवरील जतन केलेली औषधे पाहत आहे' },
  st_show_emergency_help: { en: 'Showing emergency help', hi: 'इमरजेंसी मदद दिखा रहा हूँ', mr: 'आपत्कालीन मदत दाखवत आहे' },
  st_safety: { en: 'Danger words found: showing help first (no AI)', hi: 'ख़तरे के शब्द मिले: पहले मदद दिखा रहा हूँ (AI नहीं)', mr: 'धोक्याचे शब्द सापडले: आधी मदत दाखवत आहे (AI नाही)' },
  st_rules: { en: 'AI is off: using the checked data only', hi: 'AI बंद है: केवल जाँची हुई जानकारी', mr: 'AI बंद आहे: फक्त तपासलेली माहिती' },
  st_fallback: { en: 'AI did not respond: finishing with the checked data', hi: 'AI से जवाब नहीं मिला: जाँची हुई जानकारी से पूरा कर रहा हूँ', mr: 'AI कडून उत्तर आले नाही: तपासलेल्या माहितीवरून पूर्ण करत आहे' },
  st_guard_retry: { en: 'Safety check: asked the AI to fix its wording', hi: 'सुरक्षा जाँच: AI से शब्द सुधारने को कहा', mr: 'सुरक्षा तपासणी: AI ला शब्द सुधारायला सांगितले' },
  st_guard_replaced: { en: 'Safety check: replaced the AI wording with checked text', hi: 'सुरक्षा जाँच: AI के शब्द हटाकर जाँचा हुआ पाठ दिया', mr: 'सुरक्षा तपासणी: AI चे शब्द बदलून तपासलेला मजकूर दिला' },
  st_rules_text: { en: 'Writing the answer from checked data', hi: 'जाँची हुई जानकारी से जवाब लिख रहा हूँ', mr: 'तपासलेल्या माहितीवरून उत्तर लिहित आहे' },
  try_sample_rx: { en: 'Or try a made-up sample (no real patient):', hi: 'या एक काल्पनिक नमूना आज़माएँ (कोई असली मरीज़ नहीं):', mr: 'किंवा एक काल्पनिक नमुना वापरून पाहा (खरा रुग्ण नाही):' },
  you_sent: { en: 'You sent a photo', hi: 'आपने फ़ोटो भेजी', mr: 'तुम्ही फोटो पाठवला' },
  voice_typing: { en: 'Voice typing uses your browser’s speech service.', hi: 'बोलकर लिखना आपके ब्राउज़र की सेवा से होता है।', mr: 'बोलून लिहिणे तुमच्या ब्राउझरच्या सेवेने होते.' },
});

Object.assign(T, {
  hero_title: { en: 'Namaste! What do you need help with today?', hi: 'नमस्ते! आज किस बात में मदद चाहिए?', mr: 'नमस्कार! आज कशासाठी मदत हवी आहे?' },
  hero_sub: { en: 'Tell me in your own words, in English, हिंदी or मराठी. You can also tap the mic and speak.', hi: 'अपने शब्दों में बताइए: हिंदी, English या मराठी में। माइक दबाकर बोल भी सकते हैं।', mr: 'तुमच्या शब्दांत सांगा: मराठी, हिंदी किंवा English मध्ये. माइक दाबून बोलूही शकता.' },
  hero_ph: { en: 'Type what you need…', hi: 'लिखिए आपको क्या चाहिए…', mr: 'तुम्हाला काय हवे ते लिहा…' },
  hero_eg_label: { en: 'For example:', hi: 'जैसे:', mr: 'उदाहरणार्थ:' },
  hero_eg: {
    en: ['“My father got a new prescription and we can’t read the doctor’s handwriting.”', '“We buy Telma 40 every month. Is there a cheaper one with the same salt?”', '“What is Pan 40 for, and why is it given with painkillers?”'],
    hi: ['“पापा को नई पर्ची मिली है, डॉक्टर की लिखावट समझ नहीं आ रही।”', '“हम हर महीने Telma 40 लेते हैं। क्या उसी साल्ट की सस्ती दवा है?”', '“Pan 40 किस लिए है, और दर्द की दवा के साथ क्यों दी जाती है?”'],
    mr: ['“बाबांना नवीन प्रिस्क्रिप्शन मिळाले आहे, डॉक्टरांचे अक्षर वाचता येत नाही.”', '“आम्ही दर महिन्याला Telma 40 घेतो. त्याच सॉल्टचे स्वस्त औषध आहे का?”', '“Pan 40 कशासाठी आहे, आणि वेदनाशामकासोबत का देतात?”'],
  },
  hero_trust: { en: 'Names and phone numbers are hidden before anything is sent. MedSahayak explains; your doctor decides.', hi: 'कुछ भी भेजने से पहले नाम और फ़ोन नंबर छिपा दिए जाते हैं। MedSahayak समझाता है, फ़ैसला डॉक्टर करते हैं।', mr: 'काहीही पाठवण्यापूर्वी नावे आणि फोन नंबर लपवले जातात. MedSahayak समजावतो, निर्णय डॉक्टर घेतात.' },
  opt_rx: { en: 'Read a prescription', hi: 'पर्ची पढ़वाएँ', mr: 'प्रिस्क्रिप्शन वाचून घ्या' },
  opt_rx_sub: { en: 'Snap the doctor’s slip. I’ll explain each medicine and why it was given.', hi: 'डॉक्टर की पर्ची की फ़ोटो लें। मैं हर दवा और उसे देने का कारण समझाऊँगा।', mr: 'डॉक्टरांच्या चिठ्ठीचा फोटो घ्या. मी प्रत्येक औषध आणि ते का दिले ते समजावेन.' },
  opt_name: { en: 'Look up a medicine', hi: 'दवा का नाम खोजें', mr: 'औषधाचे नाव शोधा' },
  opt_name_sub: { en: 'Type or say the name on the strip: a brand or a salt.', hi: 'पत्ते पर छपा नाम लिखें या बोलें: ब्रांड या साल्ट।', mr: 'स्ट्रिपवरचे नाव लिहा किंवा बोला: ब्रँड किंवा सॉल्ट.' },
  opt_cheap: { en: 'Find cheaper options', hi: 'सस्ता विकल्प खोजें', mr: 'स्वस्त पर्याय शोधा' },
  opt_cheap_sub: { en: 'Same salt, lower price: other brands and Jan Aushadhi.', hi: 'वही साल्ट, कम दाम: दूसरे ब्रांड और जन औषधि।', mr: 'तेच सॉल्ट, कमी किंमत: इतर ब्रँड आणि जन औषधी.' },
  opt_group: { en: 'What would you like to do?', hi: 'आप क्या करना चाहेंगे?', mr: 'तुम्हाला काय करायचे आहे?' },
  suggested: { en: 'Suggested', hi: 'सुझाव', mr: 'सुचवलेले' },
  pend_lookup: { en: 'Looking up a medicine: type its name', hi: 'दवा खोज: उसका नाम लिखें', mr: 'औषध शोध: त्याचे नाव लिहा' },
  pend_cheaper: { en: 'Cheaper options: type the medicine name', hi: 'सस्ते विकल्प: दवा का नाम लिखें', mr: 'स्वस्त पर्याय: औषधाचे नाव लिहा' },
  pend_cancel: { en: 'Cancel', hi: 'रद्द करें', mr: 'रद्द करा' },
  ph_name: { en: 'e.g. Dolo 650 or paracetamol', hi: 'जैसे Dolo 650 या paracetamol', mr: 'उदा. Dolo 650 किंवा paracetamol' },
  cheaper_for: { en: 'Cheaper options for {x}', hi: '{x} के सस्ते विकल्प', mr: '{x} चे स्वस्त पर्याय' },
  cheaper_btn: { en: 'Cheaper options', hi: 'सस्ते विकल्प', mr: 'स्वस्त पर्याय' },
  alt_title: { en: 'Same medicine, lower price', hi: 'वही दवा, कम दाम', mr: 'तेच औषध, कमी किंमत' },
  alt_yours: { en: 'Your medicine', hi: 'आपकी दवा', mr: 'तुमचे औषध' },
  alt_typical: { en: 'Usual brand price', hi: 'आम ब्रांड का दाम', mr: 'नेहमीच्या ब्रँडची किंमत' },
  alt_ja: { en: 'Jan Aushadhi', hi: 'जन औषधि', mr: 'जन औषधी' },
  alt_cheapest: { en: 'Lowest-priced brand', hi: 'सबसे सस्ता ब्रांड', mr: 'सर्वात स्वस्त ब्रँड' },
  per_unit: { en: 'per tablet', hi: 'प्रति गोली', mr: 'प्रति गोळी' },
  per_ml: { en: 'per 100 ml', hi: 'प्रति 100 ml', mr: 'प्रति 100 ml' },
  alt_mrp: { en: 'MRP {p} for {u}', hi: '{u} का MRP {p}', mr: '{u} साठी MRP {p}' },
  alt_less: { en: '{x}% less', hi: '{x}% कम', mr: '{x}% कमी' },
  alt_brands: { en: '{n} brands with the same salt and strength. Lowest prices:', hi: 'इसी साल्ट और ताक़त के {n} ब्रांड। सबसे कम दाम:', mr: 'याच सॉल्ट आणि ताकदीचे {n} ब्रँड. सर्वात कमी किमती:' },
  alt_no_ja: { en: 'This exact medicine isn’t in the Jan Aushadhi list I have. Ask at the Kendra: the list grows every year.', hi: 'ठीक यही दवा मेरी जन औषधि सूची में नहीं है। केंद्र पर पूछें: सूची हर साल बढ़ती है।', mr: 'नेमके हे औषध माझ्या जन औषधी यादीत नाही. केंद्रात विचारा: यादी दरवर्षी वाढते.' },
  alt_other: { en: 'Jan Aushadhi has this salt in another strength. That is not the same medicine, so don’t switch on your own:', hi: 'जन औषधि में यह साल्ट दूसरी ताक़त में है। यह वही दवा नहीं है, ख़ुद से न बदलें:', mr: 'जन औषधीमध्ये हे सॉल्ट दुसऱ्या ताकदीत आहे. हे तेच औषध नाही, स्वतः बदलू नका:' },
  alt_release: { en: 'Ask the pharmacist: the slow-release type may differ.', hi: 'फ़ार्मासिस्ट से पूछें: धीरे असर (release) का प्रकार अलग हो सकता है।', mr: 'फार्मासिस्टला विचारा: हळू परिणामाचा (release) प्रकार वेगळा असू शकतो.' },
  alt_narrow: { en: 'Thyroid, epilepsy, blood-thinner and similar medicines: change the brand only if your doctor agrees.', hi: 'थायरॉइड, मिर्गी, ख़ून पतला करने वाली और ऐसी दवाएँ: ब्रांड केवल डॉक्टर की सहमति से बदलें।', mr: 'थायरॉईड, अपस्मार, रक्त पातळ करणारी आणि अशी औषधे: ब्रँड फक्त डॉक्टरांच्या संमतीनेच बदला.' },
  alt_same: { en: 'Same salt, same strength, same form. Ask your doctor or pharmacist before switching.', hi: 'वही साल्ट, वही ताक़त, वही रूप। बदलने से पहले डॉक्टर या फ़ार्मासिस्ट से पूछें।', mr: 'तेच सॉल्ट, तीच ताकद, तेच स्वरूप. बदलण्यापूर्वी डॉक्टर किंवा फार्मासिस्टला विचारा.' },
  alt_prices: { en: 'Brand prices come from a public 2022 list and may have changed. Jan Aushadhi MRP from the PMBJP list ({d}). The price printed on the pack decides.', hi: 'ब्रांड के दाम 2022 की सार्वजनिक सूची से हैं, बदल गए हो सकते हैं। जन औषधि MRP, PMBJP सूची ({d}) से। पैक पर छपा दाम ही मान्य है।', mr: 'ब्रँडच्या किमती 2022 च्या सार्वजनिक यादीतून आहेत, बदललेल्या असू शकतात. जन औषधी MRP, PMBJP यादीतून ({d}). पॅकवर छापलेली किंमतच ग्राह्य.' },
  alt_title_multi: { en: 'Same medicines, lower price', hi: 'वही दवाएँ, कम दाम', mr: 'तीच औषधे, कमी किंमत' },
  alt_tap: { en: 'Jan Aushadhi price next to yours. Tap a medicine to see all options.', hi: 'आपके दाम के साथ जन औषधि का दाम। सारे विकल्प देखने के लिए दवा पर टैप करें।', mr: 'तुमच्या किमतीशेजारी जन औषधीची किंमत. सर्व पर्याय पाहण्यासाठी औषधावर टॅप करा.' },
  alt_no_ja_short: { en: 'Not in the Jan Aushadhi list', hi: 'जन औषधि सूची में नहीं', mr: 'जन औषधी यादीत नाही' },
  rx_cheaper_chip: { en: 'Cheaper options for these medicines', hi: 'इन दवाओं के सस्ते विकल्प', mr: 'या औषधांचे स्वस्त पर्याय' },
  alt_kendra: { en: 'Find a Jan Aushadhi Kendra', hi: 'जन औषधि केंद्र खोजें', mr: 'जन औषधी केंद्र शोधा' },
  alt_pick: { en: 'Pick the strength printed on your strip:', hi: 'अपने पत्ते पर छपी ताक़त चुनें:', mr: 'तुमच्या स्ट्रिपवर छापलेली ताकद निवडा:' },
  alt_not_found: { en: 'I couldn’t find “{q}” in the medicine list.', hi: '“{q}” दवाओं की सूची में नहीं मिली।', mr: '“{q}” औषधांच्या यादीत सापडले नाही.' },
  st_find_cheaper_options: { en: 'Comparing prices for “{a}”: same-salt brands and Jan Aushadhi', hi: '“{a}” के दाम मिला रहा हूँ: समान साल्ट के ब्रांड और जन औषधि', mr: '“{a}” च्या किमती तपासत आहे: समान सॉल्टचे ब्रँड आणि जन औषधी' },
  st_ask_for_photo: { en: 'Opening the camera', hi: 'कैमरा खोल रहा हूँ', mr: 'कॅमेरा उघडत आहे' },
  st_show_options: { en: 'Showing the options', hi: 'विकल्प दिखा रहा हूँ', mr: 'पर्याय दाखवत आहे' },
  by_ai: { en: 'Gemini AI, safety-checked', hi: 'Gemini AI, सुरक्षा-जाँच के बाद', mr: 'Gemini AI, सुरक्षा-तपासणीनंतर' },
  by_rules: { en: 'From checked data, no AI', hi: 'जाँची हुई जानकारी से, बिना AI', mr: 'तपासलेल्या माहितीतून, AI शिवाय' },
  agent_bad: { en: 'The AI chat isn’t connected ({e}). Looking up medicines and prices still works. Check GEMINI_API_KEY in the .env file and your internet, then press Run again.', hi: 'AI चैट नहीं जुड़ा ({e})। दवा खोज और दाम अब भी काम करते हैं। .env फ़ाइल में GEMINI_API_KEY और इंटरनेट जाँचें, फिर से Run दबाएँ।', mr: 'AI चॅट जोडलेले नाही ({e}). औषध शोध आणि किमती अजूनही चालतात. .env फाइलमधील GEMINI_API_KEY आणि इंटरनेट तपासा, मग पुन्हा Run दाबा.' },
});

const ABOUT = {
  en: [
    ['An AI agent with tools.', 'When you send a photo or a question, an AI agent (Gemini) decides which tools to use: read the photo, look up each tablet, check facts, check medicines together, decode doses, and work out why each medicine was likely given. You can open "How I worked this out" under any answer to see every step.'],
    ['Privacy first.', "Your photo is cleaned on this computer: hidden data such as GPS location is removed, and printed names, phone numbers, IDs, the doctor's details and addresses are blacked out before anything is sent. You see exactly what the AI will see and can hide more."],
    ['The tablet is identified from data.', 'Names are matched against about 2.5 lakh Indian medicines (brand to active ingredient), not taken from the AI\'s memory.'],
    ['Facts come from checked sources.', 'What a medicine is for comes from NHS, MedlinePlus and NIH pages, with links. If we have no checked facts, we say we don\'t know.'],
    ['Doses are decoded by fixed rules.', 'Codes like 1-0-1, BD, TDS, HS and SOS are read by rules, and the English, Hindi or Marathi sentence comes from templates. The AI never invents or translates a dose.'],
    ['Safety is in the code, not only in the AI.', 'Danger words show 112 or Tele-MANAS help before any AI is used. Every AI answer is checked: no numbers the tools did not give, and no advice to stop or change a medicine. If a check fails, the AI is asked to fix it, or a safe checked answer is shown instead.'],
    ['Nothing is stored.', 'The conversation stays in the app\'s memory for 30 minutes at most and is never written to disk. History is off unless you switch it on, and then it stays only in this browser.'],
  ],
  hi: [
    ['टूल वाला AI एजेंट।', 'जब आप फ़ोटो या सवाल भेजते हैं, एक AI एजेंट (Gemini) तय करता है कि कौन-से टूल इस्तेमाल करने हैं: फ़ोटो पढ़ना, हर गोली पहचानना, जानकारी जाँचना, दवाएँ साथ में जाँचना, खुराक समझना, और हर दवा शायद क्यों दी गई। हर जवाब के नीचे "मैंने यह कैसे पता किया" खोलकर हर कदम देख सकते हैं।'],
    ['पहले गोपनीयता।', 'आपकी फ़ोटो इसी कंप्यूटर पर साफ़ की जाती है: GPS जैसी छिपी जानकारी हटाई जाती है, और कुछ भी भेजने से पहले छपे नाम, फ़ोन नंबर, आईडी, डॉक्टर की जानकारी और पते काले कर दिए जाते हैं।'],
    ['गोली की पहचान डेटा से होती है।', 'नाम लगभग 2.5 लाख भारतीय दवाओं की सूची से मिलाए जाते हैं, AI की याददाश्त से नहीं।'],
    ['जानकारी जाँचे हुए स्रोतों से।', 'दवा किस लिए है, यह NHS, MedlinePlus और NIH से है, लिंक के साथ। अगर जाँची हुई जानकारी नहीं है, तो हम कहते हैं कि हमें नहीं पता।'],
    ['खुराक तय नियमों से।', '1-0-1, BD, TDS, HS, SOS जैसे कोड नियमों से पढ़े जाते हैं, और वाक्य टेम्पलेट से बनता है। AI कभी खुराक नहीं बनाता या अनुवाद नहीं करता।'],
    ['सुरक्षा कोड में है, सिर्फ़ AI में नहीं।', 'ख़तरे के शब्दों पर AI से पहले ही 112 या टेली-मानस की मदद दिखती है। हर AI जवाब जाँचा जाता है: टूल से न आए नंबर नहीं, और दवा बंद या बदलने की सलाह नहीं। जाँच में फ़ेल होने पर AI से सुधार करवाया जाता है, या जाँचा हुआ सुरक्षित जवाब दिखाया जाता है।'],
    ['कुछ भी सहेजा नहीं जाता।', 'बातचीत ऐप की मेमोरी में ज़्यादा से ज़्यादा 30 मिनट रहती है और कभी डिस्क पर नहीं लिखी जाती। इतिहास तभी चालू होता है जब आप करें, और तब भी सिर्फ़ इसी ब्राउज़र में।'],
  ],
  mr: [
    ['साधने वापरणारा AI एजंट.', 'तुम्ही फोटो किंवा प्रश्न पाठवता तेव्हा AI एजंट (Gemini) कोणती साधने वापरायची ते ठरवतो: फोटो वाचणे, प्रत्येक गोळी ओळखणे, माहिती तपासणे, औषधे एकत्र तपासणे, डोस समजणे, आणि प्रत्येक औषध बहुधा का दिले. प्रत्येक उत्तराखाली "मी हे कसे शोधले" उघडून प्रत्येक पायरी पाहू शकता.'],
    ['आधी गोपनीयता.', 'तुमचा फोटो याच संगणकावर स्वच्छ केला जातो: GPS सारखी लपलेली माहिती काढली जाते, आणि काहीही पाठवण्यापूर्वी छापलेली नावे, फोन नंबर, आयडी, डॉक्टरांची माहिती आणि पत्ते काळे केले जातात.'],
    ['गोळी डेटावरून ओळखली जाते.', 'नावे सुमारे 2.5 लाख भारतीय औषधांच्या यादीशी जुळवली जातात, AI च्या आठवणीतून नाही.'],
    ['माहिती तपासलेल्या स्रोतांतून.', 'औषध कशासाठी आहे ते NHS, MedlinePlus आणि NIH मधून, लिंकसह. तपासलेली माहिती नसेल तर आम्ही माहीत नाही असे सांगतो.'],
    ['डोस ठरलेल्या नियमांनी.', '1-0-1, BD, TDS, HS, SOS सारखे कोड नियमांनी वाचले जातात, आणि वाक्य टेम्पलेटमधून येते. AI कधीही डोस बनवत नाही किंवा भाषांतर करत नाही.'],
    ['सुरक्षा कोडमध्ये आहे, फक्त AI मध्ये नाही.', 'धोक्याच्या शब्दांवर AI आधीच 112 किंवा टेली-मानस मदत दिसते. प्रत्येक AI उत्तर तपासले जाते: साधनांतून न आलेले नंबर नाहीत, आणि औषध बंद किंवा बदलण्याचा सल्ला नाही. तपासणीत चुकल्यास AI कडून सुधारणा करून घेतली जाते, किंवा तपासलेले सुरक्षित उत्तर दाखवले जाते.'],
    ['काहीही साठवले जात नाही.', 'संवाद ॲपच्या मेमरीत जास्तीत जास्त 30 मिनिटे राहतो आणि कधीही डिस्कवर लिहिला जात नाही. इतिहास तुम्ही चालू केला तरच, आणि तेव्हाही फक्त याच ब्राउझरमध्ये.'],
  ],
};

/* ------------------------------------------------------------------ helpers */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const app = $('#app');

function t(key, vars) {
  const e = T[key];
  let s = e ? (e[state.lang] ?? e.en) : key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? ''));
  return s;
}
function tx(obj) { return obj ? (obj[state.lang] ?? obj.en ?? '') : ''; }

const ICONS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4.2-4.2"/>',
  back: '<path d="m15 18-6-6 6-6"/>',
  rx: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/><path d="M10 13h6M10 17h6"/>',
  strip: '<rect x="3" y="6" width="18" height="12" rx="3"/><circle cx="8" cy="10" r="1.5"/><circle cx="12" cy="10" r="1.5"/><circle cx="16" cy="10" r="1.5"/><circle cx="8" cy="14.5" r="1.5"/><circle cx="12" cy="14.5" r="1.5"/><circle cx="16" cy="14.5" r="1.5"/>',
  speaker: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  warn: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17.5v.01"/>',
  urgent: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.01"/>',
  phone: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  camera: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
};
const icon = (n) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n]}</svg>`;

function load(key, fallback, store = localStorage) {
  try { const v = store.getItem(key); return v == null ? fallback : JSON.parse(v); } catch { return fallback; }
}
function keep(key, value, store = localStorage) {
  try { store.setItem(key, JSON.stringify(value)); } catch { /* private mode: keep in memory only */ }
}

Object.assign(ICONS, {
  send: '<path d="M4 12 20 4l-6 16-3-7z"/><path d="m11 13 9-9"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  image: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-8 8"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  chat: '<path d="M4 5h16v11H8l-4 4z"/>',
  check: '<path d="m5 12 5 5 9-10"/>',
  sparkle: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
});
Object.assign(ICONS, {
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  pill: '<path d="M10.5 20.5 3.5 13.5a4.95 4.95 0 1 1 7-7l7 7a4.95 4.95 0 1 1-7 7Z"/><path d="m8.5 8.5 7 7"/>',
  rupee: '<path d="M7 5h10M7 9h10M9 5c4 0 6 1.6 6 4s-2 4-6 4H7l7 6"/>',
  ext: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
});

function money(x) {
  if (x == null || !isFinite(x)) return '';
  return '₹' + (x < 100 ? x.toFixed(2) : Math.round(x).toLocaleString('en-IN'));
}


/* ------------------------------------------------------------------ pieces */
function fmt(n) {
  n = Number(n) || 0;
  const whole = Math.floor(n), frac = n - whole;
  if (Math.abs(frac - 0.5) < 0.01) return (whole ? String(whole) : '') + '½';
  return String(Math.round(n * 100) / 100);
}

function blister(dose, big = false, mini = false) {
  if (!dose || !dose.slots || !dose.slots.length) return '';
  const label = dose.slots.map((s) => `${t('slot_' + s.slot)}: ${fmt(s.n)}`).join(', ');
  const pockets = dose.slots.map((s, i) => {
    const n = Number(s.n) || 0;
    const pill = n > 0 ? `<span class="pill${n < 1 ? ' half' : ''}"></span>${n > 1 ? `<span class="count">×${fmt(n)}</span>` : ''}` : '';
    return `<div class="pocket${n > 0 ? ' on' : ''}" style="--i:${i}"><span class="dome">${pill}</span><small>${t('slot_' + s.slot)}</small></div>`;
  }).join('');
  return `<div class="blister${mini ? ' mini' : ' drop'}${big ? ' big' : ''}" role="img" aria-label="${esc(label)}">${pockets}</div>`;
}

function doseWords(dose) {
  if (!dose) return [];
  const out = [];
  if (dose.as_needed) out.push(t('as_needed'));
  if (dose.weekly) out.push(t('weekly'));
  if (dose.food) out.push(t('food_' + dose.food));
  if (dose.days) out.push(dose.days === 1 ? t('day1') : t('days', { n: dose.days }));
  return out;
}

function matchChip(c) {
  const k = { high: 'match_high', medium: 'match_medium', low: 'match_low' }[c.confidence] || 'match_low';
  return `<span class="match ${esc(c.confidence || 'low')}">${t(k)}</span>`;
}

function whatLines(c) {
  if (!c.what_it_is.length) return '';
  if (c.what_it_is.length === 1) return `<span>${esc(c.what_it_is[0][1])}</span>`;
  return c.what_it_is.map(([nm, cls]) => `<span>${esc(nm)}: ${esc(cls)}</span>`).join('');
}

function usedShort(c) {
  if (!c.used_for.length) return '';
  if (c.used_for.length === 1) return `<b>${t('used_for')}:</b> ${esc(c.used_for[0][1])}`;
  return c.used_for.map(([nm, uf]) => `<b>${esc(nm)}:</b> ${esc(uf)}`).join(' ');
}

function sourcesHtml(list) {
  if (!list || !list.length) return '';
  return `<p class="sources note">${t('sources')}: ${list.map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>`).join(' ')}</p>`;
}

function alertHtml(a) {
  const ic = { urgent: 'urgent', warn: 'warn', info: 'info' }[a.level] || 'info';
  return `<div class="alert ${esc(a.level)}" role="${a.level === 'urgent' ? 'alert' : 'note'}">${icon(ic)}<span>${esc(a.text)}</span></div>`;
}

function sosBox(msgs) {
  const support = msgs.some((m) => m.category === 'suicide');
  const calls = (support ? `<a class="btn" href="tel:14416">${icon('phone')}Tele-MANAS 14416</a><a class="btn" href="tel:18008914416">${icon('phone')}1-800-891-4416</a>` : '')
    + `<a class="btn" href="tel:112">${icon('phone')}${t('call', { n: '112' })}</a>`;
  return `<div class="sos" role="alert"><h1>${t(support ? 'support_title' : 'sos_title')}</h1>${msgs.map((m) => `<p>${esc(m.text)}</p>`).join('')}<div class="row">${calls}</div></div>`;
}


/* ------------------------------------------------------------------ voice */
function stopAudio() {
  if (state.audio) { state.audio.pause(); state.audio = null; }
  if (state.speaking) { state.speaking = false; try { speechSynthesis.cancel(); } catch { /* no speech engine */ } }
  const b = state.audioBtn;
  if (b && b.dataset.idle) { b.innerHTML = b.dataset.idle; b.classList.remove('playing'); }
  state.audioBtn = null;
}

const SYNTH = 'speechSynthesis' in window ? window.speechSynthesis : null;
if (SYNTH) SYNTH.getVoices();   // voices load in the background
function deviceVoice(lang) {
  if (!SYNTH) return null;
  const voices = SYNTH.getVoices();
  const want = { en: ['en-in', 'en-gb', 'en-us', 'en'], hi: ['hi-in', 'hi'], mr: ['mr-in', 'mr'] }[lang] || ['en'];
  for (const w of want) {
    const v = voices.find((x) => (x.lang || '').replace('_', '-').toLowerCase().startsWith(w));
    if (v) return v;
  }
  return null;
}
function chunks(text) {
  const out = [];
  let cur = '';
  for (const part of text.replace(/\s*\n+\s*/g, '. ').match(/[^.!?।]+[.!?।]*/g) || [text]) {
    if ((cur + part).length > 220 && cur) { out.push(cur); cur = ''; }
    cur += part;
  }
  if (cur.trim()) out.push(cur);
  return out;
}
function speakOnDevice(btn, text, voice) {
  SYNTH.cancel();
  const parts = chunks(text);
  state.speaking = true;
  state.audioBtn = btn;
  btn.dataset.idle = btn.innerHTML;
  btn.classList.add('playing');
  btn.innerHTML = icon('stop') + `<span>${t('stop')}</span>`;
  parts.forEach((p, i) => {
    const u = new SpeechSynthesisUtterance(p);
    u.voice = voice;
    u.lang = voice.lang;
    u.rate = 0.95;
    if (i === parts.length - 1) u.onend = () => { if (state.audioBtn === btn) stopAudio(); };
    u.onerror = () => { if (state.audioBtn === btn) stopAudio(); };
    SYNTH.speak(u);
  });
}

async function listen(btn, text) {
  if (state.audio || state.speaking) { const same = state.audioBtn === btn; stopAudio(); if (same) return; }
  const voice = deviceVoice(state.lang);
  if (voice) { speakOnDevice(btn, text, voice); return; }
  const idle = btn.innerHTML;
  btn.dataset.idle = idle;
  btn.disabled = true;
  btn.innerHTML = icon('speaker') + `<span>${t('loading')}</span>`;
  try {
    const r = await fetch('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, lang: state.lang }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || t('voice_off'));
    const audio = new Audio(URL.createObjectURL(await r.blob()));
    state.audio = audio;
    state.audioBtn = btn;
    btn.classList.add('playing');
    btn.innerHTML = icon('stop') + `<span>${t('stop')}</span>`;
    audio.onended = stopAudio;
    await audio.play();
  } catch (e) {
    toast(e.message || t('voice_off'));
    btn.innerHTML = idle;
  } finally {
    btn.disabled = false;
  }
}


/* ------------------------------------------------------------------ camera (laptop webcam or phone camera) */
const camOK = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
function cameraButton() {
  return camOK ? `<button class="btn primary" type="button" id="camBtn">${icon('camera')}${t('use_camera')}</button>` : '';
}
function cameraBox() {
  return `<div id="cam" class="cam" hidden><video id="camv" autoplay playsinline muted></video>
    <p class="note">${t('cam_tip')}</p>
    <div class="row"><button class="btn primary big" type="button" id="snap">${icon('camera')}${t('snap')}</button>
    <button class="btn quiet" type="button" id="camCancel">${t('cancel')}</button></div></div>`;
}
function stopCamera() {
  if (state.stream) { state.stream.getTracks().forEach((tr) => tr.stop()); state.stream = null; }
  const box = $('#cam');
  if (box) box.hidden = true;
}
async function openCamera(onPhoto) {
  stopCamera();
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: false,
      video: { facingMode: 'environment', width: { ideal: 1920 }, height: { ideal: 1080 } } });
    state.stream = stream;
    const v = $('#camv');
    v.srcObject = stream;
    $('#cam').hidden = false;
    $('#cam').scrollIntoView({ block: 'center', behavior: 'smooth' });
    $('#snap').onclick = () => {
      if (!v.videoWidth) return;
      const c = document.createElement('canvas');
      c.width = v.videoWidth;
      c.height = v.videoHeight;
      c.getContext('2d').drawImage(v, 0, 0);
      stopCamera();
      c.toBlob((b) => onPhoto(new File([b], 'camera.jpg', { type: 'image/jpeg' })), 'image/jpeg', 0.92);
    };
    $('#camCancel').onclick = stopCamera;
  } catch (e) {
    toast(t('cam_denied', { e: e.name || e.message }));
  }
}

function reportText(rep) {
  if (!rep) return '';
  if (!rep.ocr) return t('hidden_top');
  const items = Object.entries(rep.counts || {}).map(([k, n]) => `${tx(PII[k]) || k} (${n})`);
  return items.length ? t('hidden_auto', { items: items.join(', ') }) : t('hidden_none');
}


/* ------------------------------------------------------------------ state */
const state = {
  se: {},                                          // side effects per card and language, for the drop-down
  lang: load('rx_lang', 'en'),
  status: null,
  sid: load('rx_sid', null, sessionStorage) || newSid(),
  messages: load('rx_msgs', [], sessionStorage),   // the conversation as shown on screen
  results: load('rx_results', {}, sessionStorage), // rid -> {analysis, views, meta, kind}
  why: load('rx_why', {}, sessionStorage),         // rid -> {lang: why summary}
  more: {},
  save: load('rx_save', false),                    // history is OFF unless the user turns it on
  history: load('rx_history', []),
  busy: false,
  sheet: null,
  stream: null,
  audio: null,
  audioBtn: null,
  prefill: '',
  pending: null,                                    // 'lookup' | 'cheaper': what the next message is for
  aiFacts: load('rx_aifacts3', {}),                 // short AI summaries for ingredients without checked facts
  gen: 0,                                           // which chat an answer belongs to (bumped by "New chat")
  ctrl: null,
  chatSaved: load('rx_chat_saved', [], sessionStorage), // history entries saved during THIS chat
  egIndex: Math.floor(Math.random() * 3),
  chatScroll: null,
};
if (!['en', 'hi', 'mr'].includes(state.lang)) state.lang = 'en';
keep('rx_sid', state.sid, sessionStorage);

function newSid() {
  return (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/[^a-zA-Z0-9-]/g, '');
}
function saveChat() {
  keep('rx_chat_saved', state.chatSaved, sessionStorage);
  keep('rx_msgs', state.messages, sessionStorage);
  keep('rx_results', state.results, sessionStorage);
  keep('rx_why', state.why, sessionStorage);
}

/* ------------------------------------------------------------------ api */
const topline = $('#topline');
async function api(path, opts = {}) {
  const timer = setTimeout(() => topline.classList.add('on'), 150);
  try {
    const r = await fetch(path, opts);
    let data = null;
    try { data = await r.json(); } catch { /* not JSON */ }
    if (!r.ok) throw new Error((data && (data.detail || data.error)) || `HTTP ${r.status}`);
    return data;
  } finally {
    clearTimeout(timer);
    topline.classList.remove('on');
  }
}
const postJSON = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

let toastTimer;
function toast(msg) {
  const el = $('#toast');
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 5000);
}
function go(hash) { if (location.hash === hash) render(); else location.hash = hash; }

function offlineNote() {
  const s = state.status;
  if (!s) return '';
  if (s.agent && s.agent_check && s.agent_check.state === 'error') return `<p class="status err">${esc(t('agent_bad', { e: s.agent_check.detail }))}</p>`;
  if (s.ai && s.ai_check && s.ai_check.state === 'error') return `<p class="status err">${esc(t('ai_bad', { e: s.ai_check.detail }))}</p>`;
  if (s.ai) return '';
  return `<p class="offline">${t('ai_off')} ${t('sample_note')}</p>`;
}

/* tiny, safe formatting for the AI's words: **bold** and "- " bullet lines (everything is escaped first) */
function md(text) {
  const lines = esc(text || '').split(/\n+/);
  let html = '', list = false;
  for (const raw of lines) {
    const line = raw.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
    const m = line.match(/^\s*(?:[-•*]|\d+[.)])\s+(.*)$/);
    if (m) { if (!list) { html += '<ul>'; list = true; } html += `<li>${m[1]}</li>`; continue; }
    if (list) { html += '</ul>'; list = false; }
    if (line.trim()) html += `<p>${line}</p>`;
  }
  return html + (list ? '</ul>' : '');
}

/* ------------------------------------------------------------------ medicine card inside the chat */
/* ingredients without checked facts (all of them for an unchecked medicine, some for a combination) */
function missingOf(c) {
  if (c.missing_keys) return { keys: c.missing_keys, names: c.missing || [] };
  return c.what_it_is.length ? { keys: [], names: [] } : { keys: c.salt_keys || [], names: c.contains || [] };
}
const aiTag = () => `<span class="ai-tag" title="${esc(t('ai_summary'))}">${icon('sparkle')}${t('ai_tag')}</span>`;
/* what each ingredient is and what it is for: checked facts first, then a short AI summary for the others */
function summaryRows(c) {
  const rows = c.what_it_is.map(([nm, cls], i) => ({ nm, what: cls, used: (c.used_for[i] || [])[1] || '', ai: false }));
  const { keys, names } = missingOf(c);
  let waiting = false;
  keys.forEach((k, i) => {
    const f = state.aiFacts[k];
    if (f) { const x = f[state.lang] || f.en; rows.push({ nm: names[i] || k, what: x.what, used: x.used, ai: true }); }
    else if (state.status && state.status.ai && factsAsked.has(k)) waiting = true;
  });
  return { rows, waiting };
}
const factsAsked = new Set();
async function fetchFacts(rid) {
  const r = state.results[rid];
  if (!r || !(state.status && state.status.ai)) return;
  const salts = [];
  for (const c of r.views.en.cards) {
    if (!['brand', 'generic', 'ambiguous'].includes(c.status)) continue;
    const { keys, names } = missingOf(c);
    keys.forEach((k, i) => {
      if (!state.aiFacts[k] && !factsAsked.has(k)) { factsAsked.add(k); salts.push({ key: k, name: names[i] || k }); }
    });
  }
  if (!salts.length) return;
  try {
    const d = await postJSON('/api/facts', { salts: salts.slice(0, 12) });
    Object.assign(state.aiFacts, d.facts || {});
    keep('rx_aifacts3', state.aiFacts);
  } catch { /* the card keeps the "no checked facts" line */ }
  salts.forEach((x) => factsAsked.add(x.key));
  state.messages.filter((m) => m.role === 'bot' && m.blocks.some((b) => b.rid === rid)).forEach(updateBot);
}

function whyItem(rid, c) {
  const w = whyFor(rid);
  if (!w || !w.items) return null;
  return w.items.find((i) => i.med_id === c.med_id || (i.ref && i.ref.endsWith(':' + c.med_id)) || i.title === c.title) || null;
}

function summaryHtml(c) {
  const { rows, waiting } = summaryRows(c);
  const wait = waiting ? `<p class="med-msg wait"><span class="spin"></span>${t('facts_loading')}</p>` : '';
  if (!rows.length) return wait || `<p class="med-msg">${t('no_kb')}</p>`;
  const one = rows.length === 1;
  const what = rows.map((r) => `<span>${one ? '' : `${esc(r.nm)}: `}${esc(r.what)}${r.ai ? aiTag() : ''}</span>`).join('');
  const used = rows.filter((r) => r.used).map((r) => (one ? `<b>${t('used_for')}:</b> ${esc(r.used)}` : `<b>${esc(r.nm)}:</b> ${esc(r.used)}`)).join(' ');
  return `<p class="med-what">${what}</p>${used ? `<p class="med-for">${used}</p>` : ''}${wait}`;
}

/* side effects drop-down on each medicine card: checked ones in the chosen language, plus a short AI list (marked AI)
   for ingredients without checked facts. Loaded the first time it is opened, then kept. */
const seOpen = new Set();
function seDrop(rid, c) {
  const key = `${rid}|${c.med_id}`;
  const open = seOpen.has(key);
  return `<details class="med-se" data-se="${esc(key)}"${open ? ' open' : ''}><summary>${t('se_title')}<span class="chev" aria-hidden="true">${icon('down')}</span></summary>
    <div class="se-body">${open ? seBody(key) : ''}</div></details>`;
}
function seBody(key) {
  const d = state.se[`${key}|${state.lang}`];
  if (!d) return `<p class="med-msg wait"><span class="spin"></span>${t('se_loading')}</p>`;
  if (d.failed) return `<p class="med-msg">${t('se_error')}</p>`;
  const ul = (arr) => `<ul>${arr.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>`;
  const checked = d.checked || [], ai = d.ai || [];
  if (!checked.length && !ai.length) return `<p class="med-msg">${t('se_none')}</p>`;
  return (checked.length ? ul(checked) + (d.in_english ? `<p class="note">${t('in_english')}</p>` : '') : '')
    + (ai.length ? `${checked.length ? `<p class="se-more">${(d.ai_for || []).length ? esc(t('se_ai_for', { x: d.ai_for.join(', ') })) : t('se_ai_more')}</p>` : ''}${ul(ai)}<p class="ai-label">${icon('sparkle')}<span>${t('ai_summary')}</span></p>` : '');
}
const seBusy = new Set();
async function loadSE(key) {
  const lang = state.lang, lk = `${key}|${lang}`;
  const cached = state.se[lk];
  if ((cached && !cached.failed) || seBusy.has(lk)) return;
  const [rid, medId] = key.split('|');
  const r = state.results[rid];
  if (!r) return;
  seBusy.add(lk);
  let d;
  try {
    d = await postJSON('/api/side_effects', { analysis: r.analysis, med_id: medId, lang });
    if (d.error && !(d.checked || []).length && !(d.ai || []).length) d = { failed: true };
  } catch { d = { failed: true }; }
  seBusy.delete(lk);
  state.se[lk] = d;                     // a failed answer is asked again the next time it is opened
  if (state.lang === lang) $$(`details.med-se[data-se="${CSS.escape(key)}"] .se-body`).forEach((b) => { b.innerHTML = seBody(key); });
}
document.addEventListener('toggle', (e) => {
  const d = e.target;
  if (!d.classList || !d.classList.contains('med-se')) return;
  const key = d.dataset.se;
  if (!d.open) { seOpen.delete(key); return; }
  seOpen.add(key);
  d.querySelector('.se-body').innerHTML = seBody(key);
  loadSE(key);
}, true);                               // "toggle" does not bubble, so listen while it travels down
function syncSE() { seOpen.forEach((key) => loadSE(key)); }

function medCard(c, rid, kind, compact) {
  const words = doseWords(c.dose);
  const hasDose = c.dose && (c.dose.slots.length || words.length);
  const doseRow = hasDose
    ? `<div class="dose-row">${blister(c.dose)}${words.length ? `<div class="dose-notes">${words.map((w) => `<span>${esc(w)}</span>`).join('')}</div>` : ''}</div>`
    : (c.how_to_take && kind === 'prescription' ? `<p class="dose-word">${esc(c.how_to_take)}</p>` : '');
  if (c.status === 'unclear') {
    return `<article class="med unclear"><div class="med-body">
      <div class="med-top"><h3 class="med-name">${esc(c.title)}</h3>${matchChip({ confidence: 'low' })}</div>
      <p class="med-msg">${t('unclear')}</p>
      ${c.possible_reading ? `<p class="med-salt">${t('possible')}: ${esc(c.possible_reading)}</p>` : ''}
      ${c.raw_text ? `<p class="note">“${esc(c.raw_text)}”</p>` : ''}
    </div>${doseRow ? `<div class="tear">${doseRow}</div>` : ''}</article>`;
  }
  const notFound = c.status === 'not_found' || !c.contains.length;
  const body = notFound
    ? `<p class="med-msg">${t('not_found')}</p>`
    : `<p class="med-salt">${esc(c.contains.join(' + '))}</p>
       ${summaryHtml(c)}`;
  const wAll = whyFor(rid);
  const wi0 = notFound ? null : whyItem(rid, c);
  // a rule-written "likely" reason only repeats "Used for", so show the line when it adds something
  const wi = wi0 && (wAll.ai || wi0.basis !== 'likely') ? wi0 : null;
  const why = wi ? `<p class="med-why"><b>${t('why_short')}</b> ${esc(wi.reason)} <span class="basis ${esc(wi.basis)}">${t('basis_' + wi.basis)}</span></p>` : '';
  const more = notFound ? '' : `<span class="med-btns"><button class="icon-btn sm" type="button" data-say="${esc(t('cheaper_for', { x: c.title }))}" title="${esc(t('cheaper_btn'))}">${icon('rupee')}<span class="sr">${t('cheaper_btn')}</span></button><a class="btn primary small" href="#/med/${esc(rid)}/${esc(c.med_id)}">${t('more_info')}</a></span>`;
  const foot = doseRow ? `<div class="tear">${doseRow}${more}</div>` : (more ? `<div class="med-foot">${more}</div>` : '');
  if (compact && !notFound) {
    const what = c.what_it_is.length ? c.what_it_is.map(([nm, cls]) => (c.what_it_is.length > 1 ? `${nm}: ${cls}` : cls)).join('; ') : t('no_kb');
    const doseLine = hasDose ? `${blister(c.dose, false, true)}${words.length ? `<span>${esc(words.join(', '))}</span>` : ''}`
      : (c.how_to_take && kind === 'prescription' ? `<span>${esc(c.how_to_take)}</span>` : '');
    return `<details class="med mini"><summary>
        <span class="mini-main"><span class="mini-top"><h3 class="med-name">${esc(c.title)}</h3>${c.confidence === 'high' ? '' : matchChip(c)}</span>
        <span class="mini-what">${esc(what)}</span>${doseLine ? `<span class="mini-dose">${doseLine}</span>` : ''}</span>
        <span class="chev" aria-hidden="true">${icon('down')}</span></summary>
      <div class="mini-more"><p class="med-salt">${esc(c.contains.join(' + '))} ${c.confidence === 'high' ? matchChip(c) : ''}</p>
        ${c.what_it_is.length ? `<p class="med-for">${usedShort(c)}</p>` : ''}${why}${more ? `<div class="mini-btns">${more}</div>` : ''}</div></details>`;
  }
  return `<article class="med"><div class="med-body">
      <div class="med-top"><h3 class="med-name">${esc(c.title)}</h3>${matchChip(c)}</div>${body}${why}${notFound ? '' : seDrop(rid, c)}</div>${foot}</article>`;
}

function whyFor(rid) {
  const w = state.why[rid];
  if (!w) return null;
  return w[state.lang] || Object.values(w)[0] || null;
}

function whyCard(rid, inline) {
  const w = whyFor(rid);
  if (!w) return '';
  const items = inline ? '' : (w.items || []).map((i) => `<li><div class="why-head"><b>${esc(i.title)}</b><span class="basis ${esc(i.basis)}">${t('basis_' + i.basis)}</span></div><p>${esc(i.reason)}</p></li>`).join('');
  return `<section class="why"><h3>${icon('sparkle')}${t('why_title')}</h3><p class="why-overall">${esc(w.overall)}</p>
    ${items ? `<ul class="why-list">${items}</ul>` : ''}<p class="note">${t(w.ai ? 'why_ai_note' : 'why_rule_note')}</p></section>`;
}

/* ------------------------------------------------------------------ chat messages */
function secs(ms) { return ms == null ? '' : (ms < 1000 ? (ms / 1000).toFixed(1) : (ms / 1000).toFixed(ms < 10000 ? 1 : 0)); }
function stepText(s) {
  const base = s.key === 'tool' ? t('st_' + s.tool, { a: s.arg || '' }) : t('st_' + s.key);
  return s.ms != null ? `${base} (${secs(s.ms)} s)` : base;
}

function botBlocks(m) {
  let html = '';
  const shown = new Set();
  const key = (a) => a.code + '|' + ((a.meds && a.meds.length) ? a.meds.slice().sort().join(',') : a.text);
  for (const b of m.blocks) {
    if (b.type === 'emergency') html += sosBox(b.messages[state.lang] || b.messages.en || []);
    else if (b.type === 'notice') html += `<p class="status ${b.level === 'err' ? 'err' : ''}">${esc(b.text)}</p>`;
    else if (b.type === 'result') {
      const r = state.results[b.rid];
      if (!r) continue;
      const v = r.views[state.lang] || r.views.en;
      if (r.meta && r.meta.from_cache) html += `<p class="status">${t('demo_note')}</p>`;
      v.alerts.forEach((a) => { if (!shown.has(key(a))) { shown.add(key(a)); html += alertHtml(a); } });
      html += v.cards.map((c) => medCard(c, b.rid, r.kind, false)).join('');
    } else if (b.type === 'alerts') {
      const list = b.alerts[state.lang] || b.alerts.en || [];
      list.forEach((a) => { if (!shown.has(key(a))) { shown.add(key(a)); html += alertHtml(a); } });
    } else if (b.type === 'didyoumean') {
      const say = (o) => (b.intent === 'cheaper' ? t('cheaper_for', { x: o }) : t('ask_what', { x: o }));
      html += `<div class="chips">${b.options.map((o) => `<button class="chip" type="button" data-say="${esc(say(o))}">${esc(o)}</button>`).join('')}</div>`;
    } else if (b.type === 'alts') {
      html += (b.items || []).length > 1 ? altsMulti(b.items) : (b.items || []).map((x) => altCard(x)).join('');
    } else if (b.type === 'options') {
      html += optionsHtml(b.highlight, !b.seen);
      b.seen = true;
    }
  }
  // the "why" summary comes after the medicines it explains
  for (const b of m.blocks) if (b.type === 'why') html += whyCard(b.rid, m.blocks.some((x) => x.type === 'result' && x.rid === b.rid));
  const rx = m.blocks.some((b) => b.type === 'result' && state.results[b.rid] && state.results[b.rid].kind === 'prescription');
  const older = state.save ? state.history.filter((h) => !(state.chatSaved || []).includes(h.id)) : [];
  if (rx && !m.pending) {
    html += `<div class="chips next"><button class="chip big" type="button" data-opt="cheaper">${icon('rupee')}${t('rx_cheaper_chip')}</button>
      ${older.length ? `<button class="chip big" type="button" data-intent="check_saved" data-label="${esc(t('check_saved_say'))}">${icon('check')}${t('check_saved', { n: older.length })}</button>` : ''}</div>`;
  }
  return html;
}

/* the reply in the language on screen: rule-written replies come in all three; AI replies are translated on demand */
function msgText(m) {
  return (m.texts && m.texts[state.lang]) || m.text || '';
}
function needsTranslation(m, lang) {
  return m.role === 'bot' && !m.pending && m.text && !(m.texts && m.texts[lang]);
}

let trRun = 0;
async function translateAll() {
  const lang = state.lang, run = ++trRun;
  const msgs = state.messages.filter((m) => needsTranslation(m, lang));
  const items = msgs.map((m) => ({ id: 'm|' + m.id, text: m.text }));
  const whys = [];
  for (const [rid, w] of Object.entries(state.why)) {
    const src = Object.values(w || {}).find((x) => x && x.ai);
    if (!src || (w[lang] && w[lang].ai)) continue;
    whys.push([rid, src]);
    items.push({ id: `w|${rid}|o`, text: src.overall });
    (src.items || []).forEach((it, i) => items.push({ id: `w|${rid}|${i}`, text: it.reason }));
  }
  if (!items.length) return;
  if (!(state.status && state.status.ai)) return;   // no AI: rule-written replies are already in every language
  msgs.forEach((m) => { m.translating = true; updateBot(m); });
  let got = [];
  try {
    got = (await postJSON('/api/translate', { lang, items: items.slice(0, 60) })).items || [];
  } catch { toast(t('tr_fail')); }
  if (run !== trRun || lang !== state.lang) return;   // the user switched again meanwhile
  const by = Object.fromEntries(got.map((x) => [x.id, x.text]));
  for (const m of msgs) {
    m.translating = false;
    if (by['m|' + m.id]) m.texts = Object.assign({}, m.texts || { [m.lang0 || 'en']: m.text }, { [lang]: by['m|' + m.id] });
  }
  for (const [rid, src] of whys) {
    if (!by[`w|${rid}|o`]) continue;
    const items2 = (src.items || []).map((it, i) => Object.assign({}, it, { reason: by[`w|${rid}|${i}`] || it.reason }));
    state.why[rid][lang] = Object.assign({}, src, { overall: by[`w|${rid}|o`], items: items2 });
  }
  saveChat();
  const y = window.scrollY;
  render(true);
  window.scrollTo(0, y);
}

function botHtml(m) {
  const live = m.pending ? (m.steps.length ? m.steps[m.steps.length - 1] : { key: 'thinking' }) : null;
  const trace = m.steps.filter((s) => !['thinking', 'next'].includes(s.key));
  return `<div class="msg bot" id="m-${esc(m.id)}">
    <div class="avatar" aria-hidden="true"><svg viewBox="0 0 32 32"><rect x="11" y="3" width="10" height="26" rx="3" fill="#fff"/><rect x="3" y="11" width="26" height="10" rx="3" fill="#fff"/></svg></div>
    <div class="bubble">
      ${m.text ? `<div class="answer-text">${md(msgText(m))}${m.translating ? `<p class="tr-note"><span class="spin"></span>${t('translating')}</p>` : ''}</div>` : ''}
      ${botBlocks(m)}
      ${live ? `<p class="live"><span class="spin"></span>${esc(stepText(live))}</p>` : ''}
      ${!m.pending && (m.text || m.blocks.length) ? `<div class="msg-actions">
        <button class="btn quiet small" type="button" data-listen="${esc(m.id)}">${icon('speaker')}<span>${t('listen')}</span></button>
        ${trace.length ? `<details class="trace"><summary>${t('trace')} (${trace.length})</summary><ol>${trace.map((s) => `<li>${esc(stepText(s))}</li>`).join('')}</ol></details>` : ''}
        <span class="by">${m.by === 'ai' ? t('by_ai') : m.by === 'rules' ? t('by_rules') : ''}${m.ms != null ? ` ${t('took', { s: secs(m.ms) })}` : ''}</span></div>` : ''}
    </div></div>`;
}

function userHtml(m) {
  return `<div class="msg user"><div class="bubble">
    ${m.thumb ? `<figure class="sent-photo"><img src="${esc(m.thumb)}" alt="${esc(t(m.kind === 'medicine_pack' ? 'photo_strip' : 'photo_rx'))}"><figcaption>${t(m.kind === 'medicine_pack' ? 'photo_strip' : 'photo_rx')}</figcaption></figure>` : ''}
    ${m.text ? `<p>${esc(m.text)}</p>` : ''}</div></div>`;
}

/* ------------------------------------------------------------------ first screen: ask what the user needs */
function heroStrip() {
  // a small blister strip: the app's mark. Two tablets already taken (empty pockets), the rest still in the foil.
  const pockets = [];
  for (let i = 0; i < 5; i++) {
    for (let j = 0; j < 2; j++) {
      const cx = 22 + i * 30, cy = 20 + j * 26, taken = (i === 0 && j === 0) || (i === 1 && j === 0);
      pockets.push(taken
        ? `<ellipse cx="${cx}" cy="${cy}" rx="10.5" ry="8.5" fill="#cfd8d4" stroke="#b5c1bb"/>`
        : `<ellipse cx="${cx}" cy="${cy}" rx="10.5" ry="8.5" fill="#fff" stroke="#c3cdc8"/><ellipse cx="${cx}" cy="${cy}" rx="7" ry="5.2" fill="#0a7c59"/><ellipse cx="${cx - 2.2}" cy="${cy - 1.8}" rx="2.6" ry="1.4" fill="#fff" opacity=".45"/>`);
    }
  }
  return `<svg class="hero-strip" viewBox="0 0 164 66" aria-hidden="true"><defs><linearGradient id="foil" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f4f7f6"/><stop offset=".45" stop-color="#dfe6e3"/><stop offset=".6" stop-color="#eef2f0"/><stop offset="1" stop-color="#d3dcd8"/></linearGradient></defs>
    <rect x="1" y="1" width="162" height="64" rx="10" fill="url(#foil)" stroke="#c3cdc8"/>${pockets.join('')}</svg>`;
}

function heroHtml() {
  const eg = T.hero_eg[state.lang] || T.hero_eg.en;
  const pick = eg[state.egIndex % eg.length];
  return `<section class="hero wrap" aria-labelledby="heroTitle">
    ${heroStrip()}
    <h1 class="hero-title" id="heroTitle">${t('hero_title')}</h1>
    <p class="hero-sub">${t('hero_sub')}</p>
    ${composerHtml(true)}
    <p class="hero-eg"><b>${t('hero_eg_label')}</b> ${esc(pick)}</p>
    <div id="offline">${offlineNote()}</div>
    <p class="hero-trust">${icon('lock')}<span>${t('hero_trust')} <a href="tel:112">${t('emergency')}</a></span></p>
  </section>`;
}

function pendingHtml() {
  if (!state.pending) return '';
  return `<span>${icon(state.pending === 'cheaper' ? 'rupee' : 'pill')}${t('pend_' + state.pending)}</span>
    <button type="button" class="pend-x" data-act="pend-cancel" title="${esc(t('pend_cancel'))}">${icon('close')}<span class="sr">${t('pend_cancel')}</span></button>`;
}

function setPending(mode) {
  state.pending = mode || null;
  const bar = $('#pending'), msg = $('#msg');
  if (bar) { bar.innerHTML = pendingHtml(); bar.hidden = !state.pending; }
  if (msg) {
    msg.placeholder = state.pending ? t('ph_name') : t('chat_ph');
    if (state.pending) msg.focus({ preventScroll: true });
  }
}

function composerHtml(hero) {
  const ph = state.pending ? t('ph_name') : hero ? t('hero_ph') : t('chat_ph');
  return `<form class="composer${hero ? ' in-hero' : ' wrap'}" id="composer" autocomplete="off">
    ${hero ? '' : `<div class="attach">
      <button class="icon-btn" type="button" id="attachBtn" aria-haspopup="menu" aria-expanded="false" title="${esc(t('add_photo'))}">${icon('camera')}<span class="sr">${t('add_photo')}</span></button>
      <div class="menu" id="attachMenu" role="menu" hidden>
        <button type="button" role="menuitem" data-act="sheet:prescription">${icon('rx')}${t('photo_rx')}</button>
        <button type="button" role="menuitem" data-act="sheet:medicine_pack">${icon('strip')}${t('photo_strip')}</button>
      </div>
    </div>`}
    <div class="field">
      <label class="sr" for="msg">${hero ? t('hero_title') : t('chat_ph')}</label>
      <textarea id="msg" rows="1" maxlength="900" placeholder="${esc(ph)}" enterkeyhint="send"></textarea>
      <ul id="sugg" class="suggest${hero ? '' : ' up'}" role="listbox" hidden></ul>
    </div>
    ${SR ? `<button class="icon-btn" type="button" id="micBtn" title="${esc(t('speak_btn'))}">${icon('mic')}<span class="sr">${t('speak_btn')}</span></button>` : ''}
    <button class="send" type="submit" id="sendBtn" title="${esc(t('send'))}">${icon('send')}<span class="sr">${t('send')}</span></button>
  </form>`;
}

/* ------------------------------------------------------------------ the three options */
function optionsHtml(hl, fresh) {
  const opts = [['rx', 'opt_rx', 'rx'], ['name', 'opt_name', 'pill'], ['cheaper', 'opt_cheap', 'rupee']];
  return `<div class="options${fresh ? ' fresh' : ''}" role="group" aria-label="${esc(t('opt_group'))}">${opts.map(([k, key, ic]) => `
    <button type="button" class="opt${hl === k ? ' hl' : ''}" data-opt="${k}">
      <span class="ic-pocket">${icon(ic)}</span>
      <span class="opt-text"><b>${t(key)}</b><span>${t(key + '_sub')}</span></span>
      ${hl === k ? `<span class="tag">${t('suggested')}</span>` : ''}
    </button>`).join('')}</div>`;
}

/* ------------------------------------------------------------------ price card: same salt, lower price */
// The official Jan Aushadhi list has no page per medicine and can't be opened already searched, so one tap copies the
// medicine's official name and opens the list: pasting the name in its search box shows just that medicine (searching
// the short code alone also matches other codes and prices).
const JA_LIST_URL = 'https://janaushadhi.gov.in/product-portfolio/product-mrp-list';
function jaCodeLink(code, name) {
  return `<p class="ja-code-row"><a class="ja-code" href="${JA_LIST_URL}" target="_blank" rel="noopener" data-ja-copy="${esc(name || code)}">${esc(t('ja_code', { c: code }))}${icon('ext')}</a>
    <small>${esc(t('ja_code_how'))}</small></p>`;
}
function copyText(text) {
  try {
    const ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, text.length);
    const ok = document.execCommand('copy');
    ta.remove();
    if (ok) return;
  } catch { /* try the newer way */ }
  try { navigator.clipboard.writeText(text).catch(() => {}); } catch { /* the page still opens */ }
}
document.addEventListener('click', (e) => {
  const a = e.target.closest && e.target.closest('a.ja-code');
  if (a) copyText(a.dataset.jaCopy);   // no preventDefault: the official list still opens in a new tab
});

function altCard(a, inner) {
  if (!a.found) return `<p class="status">${esc(t('alt_not_found', { q: a.query }))}</p>`;
  if (a.need_strength) {
    return `<section class="alts"><h3><span class="ic-pocket sm">${icon('rupee')}</span>${t('alt_title')}</h3>
      <p class="alts-pick">${t('alt_pick')} <b>${esc(a.contains)}</b></p>
      <div class="chips">${a.options.map((o) => `<button class="chip" type="button" data-say="${esc(t('cheaper_for', { x: o }))}">${esc(o)}</button>`).join('')}</div></section>`;
  }
  const m = a.medicine;
  const ml = a.per === 'ml';
  const scale = ml ? 100 : 1;
  const unit = ml ? t('per_ml') : t('per_unit');
  const ja = a.jan_aushadhi.filter((j) => !j.check && j.unit_price);
  const rows = [];
  const own = m.unit_price || null;
  if (own) rows.push({ cls: 'yours', label: m.is_brand ? t('alt_yours') : t('alt_typical'), name: m.is_brand ? m.name : '', p: own });
  else if (a.ref_unit_price) rows.push({ cls: 'yours', label: t('alt_typical'), name: '', p: a.ref_unit_price });
  if (ja[0]) rows.push({ cls: 'ja', label: t('alt_ja'), name: ja[0].name, code: ja[0].code, p: ja[0].unit_price, pct: ja[0].saving_pct, sub: t('alt_mrp', { p: money(ja[0].mrp), u: ja[0].unit }) });
  if (a.brands[0]) rows.push({ cls: 'other', label: t('alt_cheapest'), name: a.brands[0].name, p: a.brands[0].unit_price, pct: a.brands[0].saving_pct, sub: a.brands[0].maker || '' });
  const max = Math.max(...rows.map((r) => r.p), 0.0001);
  const row = (r) => `<li class="cmp-row ${r.cls}">
      <div class="cmp-head"><span class="cmp-label">${esc(r.label)}</span>${r.pct >= 5 ? `<span class="save">${t('alt_less', { x: r.pct })}</span>` : ''}</div>
      ${r.name ? `<p class="cmp-name">${esc(r.name)}</p>` : ''}
      <div class="cmp-price"><span class="meter"><span style="width:${Math.max(5, Math.round((r.p / max) * 100))}%"></span></span>
        <b>${money(r.p * scale)}</b><small>${unit}</small></div>
      ${r.sub ? `<p class="cmp-sub">${esc(r.sub)}</p>` : ''}${r.code ? jaCodeLink(r.code, r.name) : ''}</li>`;
  const shown = a.per ? rows.slice(0, 2) : [];
  const extra = a.per ? rows.slice(2) : [];
  const cmp = shown.map(row).join('');
  const brandList = a.brands.length > 1 ? `<div class="alt-brands"><p class="alt-brands-h">${t('alt_brands', { n: a.n_brands })}</p><ol>${a.brands.map((b) =>
    `<li><span><b>${esc(b.name)}</b><small>${esc([b.maker, b.pack].filter(Boolean).join(', '))}</small></span><span class="pp">${money(b.unit_price * scale)} <small>${unit}</small></span></li>`).join('')}</ol></div>` : '';
  const notes = [];
  if (jaStatus(a) === 'green' && a.ja_other_strengths.length) notes.push(`<p class="note">${t('alt_other')} ${esc(a.ja_other_strengths.map((j) => j.name).join('; '))}</p>`);
  const foot = `<p class="alts-foot"><a href="${esc(a.kendra_url)}" target="_blank" rel="noopener">${t('alt_kendra')}${icon('ext')}</a><small>${esc(t('alt_prices', { d: a.ja_as_of || '' }))}</small></p>`;
  const more = extra.length || brandList || notes.length
    ? `<details class="alt-more"><summary>${t('alt_more')}</summary>${extra.length ? `<ul class="cmp">${extra.map(row).join('')}</ul>` : ''}${brandList}${notes.join('')}</details>` : '';
  return `<section class="alts${inner ? ' inner' : ''}">
    ${inner ? '' : `<h3><span class="ic-pocket sm">${icon('rupee')}</span>${t('alt_title')}</h3>
    <p class="alts-med"><b>${esc(m.name)}</b> <span>${esc(m.contains)}</span></p>`}
    ${jaLight(a)}
    ${cmp ? `<ul class="cmp">${cmp}</ul>` : ''}
    <p class="alts-safe ${a.narrow.length ? 'narrow' : ''}">${icon(a.narrow.length ? 'warn' : 'check')}<span>${t(a.narrow.length ? 'alt_narrow' : 'alt_same')}</span></p>
    ${more}
    ${inner ? '' : foot}
  </section>`;
}

/* green = exact Jan Aushadhi swap, yellow = close (the chemist must check), red = nothing in the list */
function jaStatus(a) {
  return a.ja_status || (a.jan_aushadhi.some((j) => !j.check) ? 'green' : a.jan_aushadhi.length || a.ja_other_strengths.length ? 'yellow' : 'red');
}
function jaLight(a) {
  const st = jaStatus(a);
  const ic = { green: 'check', yellow: 'warn', red: 'close' }[st];
  const close = st === 'yellow' ? (a.ja_close || []).map((c) => `<li><span><b>${esc(c.name)}</b><small>${esc(t('alt_mrp', { p: money(c.mrp), u: c.unit }))}</small></span>
      <span class="why-chip">${t('why_' + c.why)}</span></li>`).join('') : '';
  return `<div class="ja-light ${st}" role="status"><span class="ja-dot" aria-hidden="true">${icon(ic)}</span>
    <span class="ja-txt"><b>${t('ja_' + st)}</b><span>${t('ja_' + st + '_sub')}</span></span></div>
    ${close ? `<ul class="ja-close">${close}</ul>` : ''}`;
}
function jaPill(a) {
  const st = jaStatus(a);
  return `<span class="ja-pill ${st}">${icon({ green: 'check', yellow: 'warn', red: 'close' }[st])}${t('pill_' + st)}</span>`;
}

/* several medicines at once (after a prescription): one line each, tap to open the full comparison */
function altsMulti(items) {
  const rows = items.map((a) => {
    if (!a.found || a.need_strength) return altCard(a);
    const m = a.medicine, scale = a.per === 'ml' ? 100 : 1, unit = a.per === 'ml' ? t('per_ml') : t('per_unit');
    const ja = a.jan_aushadhi.find((j) => !j.check && j.unit_price);
    const own = m.unit_price || a.ref_unit_price;
    const right = ja
      ? `<span class="ai-prices">${own ? `<s>${money(own * scale)}</s>` : ''}<b>${money(ja.unit_price * scale)}</b><small>${unit}</small></span>${ja.saving_pct >= 5 ? `<span class="save">${t('alt_less', { x: ja.saving_pct })}</span>` : ''}`
      : '';
    return `<details class="alt-item"><summary><span class="ai-name"><b>${esc(m.name)}</b><small>${esc(m.contains)}</small></span>
      <span class="ai-right">${a.narrow.length ? `<span class="ai-warn" title="${esc(t('alt_narrow'))}">${icon('warn')}</span>` : ''}${jaPill(a)}${right}</span></summary>${altCard(a, true)}</details>`;
  }).join('');
  const a0 = items.find((a) => a.found && !a.need_strength) || {};
  return `<section class="alts multi"><h3><span class="ic-pocket sm">${icon('rupee')}</span>${t('alt_title_multi')}</h3>
    <p class="alts-hint">${t('alt_tap')}</p><div class="alt-items">${rows}</div>
    <p class="alts-foot"><a href="${esc(a0.kendra_url || 'https://janaushadhi.gov.in/')}" target="_blank" rel="noopener">${t('alt_kendra')}${icon('ext')}</a><small>${esc(t('alt_prices', { d: a0.ja_as_of || '' }))}</small></p></section>`;
}

function chatPage() {
  if (!state.messages.length) return heroHtml() + (state.sheet ? sheetHtml() : '');
  return `<section class="chat wrap">
    <h1 class="sr" id="h">MedSahayak</h1>
    <div id="offline">${offlineNote()}</div>
    <div id="thread" class="thread" aria-live="polite">${state.messages.map((m) => (m.role === 'user' ? userHtml(m) : botHtml(m))).join('')}</div>
    <div id="endSpace" aria-hidden="true"></div>
  </section>
  <div class="composer-wrap">
    <div class="pending wrap" id="pending"${state.pending ? '' : ' hidden'}>${pendingHtml()}</div>
    ${composerHtml(false)}
    <p class="fineprint wrap"><span class="fp-long">${t('disclaimer')}</span><span class="fp-short">${t('fine_short')}</span> <a href="tel:112">${t('emergency')}</a> <a href="tel:14416">Tele-MANAS 14416</a></p></div>
  ${state.sheet ? sheetHtml() : ''}`;
}

/* keep the newest question at the top of the screen and let the answer grow under it, instead of chasing the bottom */
function anchorExchange(smooth = true) {
  const users = $$('.msg.user');
  const u = users[users.length - 1];
  if (!u) return;
  const head = ($('.top') || {}).offsetHeight || 64;
  state.anchor = Math.max(0, u.getBoundingClientRect().top + window.scrollY - head - 10);
  fitSpace();
  window.scrollTo({ top: state.anchor, behavior: smooth ? 'smooth' : 'auto' });
}
function fitSpace() {
  const sp = $('#endSpace');
  if (!sp || state.anchor == null) return;
  sp.style.height = '0px';
  const need = state.anchor + window.innerHeight - document.documentElement.scrollHeight;
  sp.style.height = Math.max(0, Math.ceil(need)) + 'px';
}

function scrollToEnd(smooth) {
  const el = $('#thread');
  if (!el) return;
  window.scrollTo({ top: document.body.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
}

function updateBot(m) {
  const el = document.getElementById('m-' + m.id);
  if (!el) return;
  el.outerHTML = botHtml(m);
  fitSpace();
  syncSE();
}

function mountChat() {
  const msg = $('#msg'), list = $('#sugg');
  let items = [], sel = -1, timer = null, ctrl = null;

  const grow = () => { msg.style.height = 'auto'; msg.style.height = Math.min(msg.scrollHeight, 160) + 'px'; };
  const close = () => { list.hidden = true; sel = -1; };
  const paint = () => {
    if (!items.length) return close();
    list.innerHTML = items.map((it, i) => `<li role="option" aria-selected="${i === sel}" data-i="${i}">
      <span class="s-name">${esc(it.label)}</span>${it.generic ? `<span class="s-generic">${t('any_brand')}</span>` : `<span class="s-salt">${esc(it.contains)}</span>`}</li>`).join('');
    list.hidden = false;
  };
  const suggest = async () => {
    const text = msg.value.trim();
    // only for short inputs that look like a medicine name, not for whole sentences
    if (text.length < 2 || text.split(/\s+/).length > (state.pending ? 5 : 3) || /[?।]/.test(text)) { items = []; return close(); }
    if (ctrl) ctrl.abort();
    ctrl = new AbortController();
    try {
      const r = await fetch('/api/suggest?q=' + encodeURIComponent(text), { signal: ctrl.signal });
      items = ((await r.json()).items || []).slice(0, 6);
      sel = -1;
      paint();
    } catch { /* aborted */ }
  };
  const submit = () => {
    const text = msg.value.trim();
    if (!text || state.busy) return;
    msg.value = '';
    grow();
    close();
    const intent = state.pending === 'cheaper' ? 'cheaper' : state.pending === 'lookup' ? 'lookup' : '';
    sendMessage({ text, intent });
  };
  msg.addEventListener('input', () => { grow(); clearTimeout(timer); timer = setTimeout(suggest, 80); });
  msg.addEventListener('keydown', (e) => {
    if (!list.hidden && e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); paint(); return; }
    if (!list.hidden && e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(-1, sel - 1); paint(); return; }
    if (e.key === 'Escape') { close(); return; }
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!list.hidden && sel >= 0) { const it = items[sel]; msg.value = ''; close(); pickSuggestion(it); return; }
      submit();
    }
  });
  list.addEventListener('mousedown', (e) => {
    const li = e.target.closest('li');
    if (!li) return;
    e.preventDefault();
    const it = items[+li.dataset.i];
    msg.value = '';
    close();
    pickSuggestion(it);
  });
  msg.addEventListener('blur', () => setTimeout(close, 150));
  $('#composer').addEventListener('submit', (e) => { e.preventDefault(); submit(); });

  // photo menu
  const menuBtn = $('#attachBtn'), menu = $('#attachMenu');
  if (menuBtn) menuBtn.addEventListener('click', () => { menu.hidden = !menu.hidden; menuBtn.setAttribute('aria-expanded', String(!menu.hidden)); });

  // voice typing
  if ($('#micBtn')) $('#micBtn').addEventListener('click', () => startVoice(msg));

  if (state.prefill) { msg.value = state.prefill; state.prefill = ''; grow(); msg.focus(); }
  else if (matchMedia('(pointer: fine)').matches && !state.sheet) msg.focus({ preventScroll: true });
  if (state.sheet) mountSheet();
  if (state.chatScroll != null) { window.scrollTo(0, state.chatScroll); state.chatScroll = null; } else if ($('#thread')) scrollToEnd(false);
}

function pickSuggestion(it) {
  if (state.pending === 'cheaper') sendMessage({ text: it.label, intent: 'cheaper' });
  else if (state.pending === 'lookup') sendMessage({ text: it.label, intent: 'lookup' });
  else sendMessage({ text: t('ask_what', { x: it.label }) });
}

function chooseOption(k) {
  if (state.busy) return;
  if (k === 'rx') return sendMessage({ text: t('opt_rx'), intent: 'photo_rx' });
  if (k === 'name') return sendMessage({ text: t('opt_name'), intent: 'ask_name' });
  const hasMeds = Object.values(state.results).some((r) => r.analysis && (r.analysis.meds || []).some((x) => !x.unclear));
  return sendMessage({ text: t('opt_cheap'), intent: hasMeds ? 'cheaper_all' : 'ask_cheaper' });
}

// one listener for every button inside the conversation (cards, chips, listen)
document.addEventListener('click', (e) => {
  const menu = $('#attachMenu');
  if (menu && !menu.hidden && !e.target.closest('.attach')) { menu.hidden = true; $('#attachBtn').setAttribute('aria-expanded', 'false'); }
  const act = e.target.closest('[data-act]');
  if (act && act.dataset.act.startsWith('sheet:')) { openSheet(act.dataset.act.slice(6)); return; }
  if (act && act.dataset.act === 'pend-cancel') { setPending(null); return; }
  const opt = e.target.closest('[data-opt]');
  if (opt) { chooseOption(opt.dataset.opt); return; }
  const di = e.target.closest('[data-intent]');
  if (di && !state.busy) { sendMessage({ text: di.dataset.label || '', intent: di.dataset.intent }); return; }
  const say = e.target.closest('[data-say]');
  if (say && !state.busy) { sendMessage({ text: say.dataset.say }); return; }
  const lis = e.target.closest('[data-listen]');
  if (lis) {
    const m = state.messages.find((x) => x.id === lis.dataset.listen);
    if (m) readAloud(m, lis);
    return;
  }
  const more = e.target.closest('a[href^="#/med/"]');
  if (more) state.chatScroll = window.scrollY;
});

/* ------------------------------------------------------------------ talking to the agent */
async function sendMessage({ text = '', blob = null, kind = 'prescription', fingerprint = '', thumb = '', intent = '' }) {
  if (!blob && !intent && LISTEN_CMD.test(text.trim())) { readLatest(); return; }
  if (state.busy) return;
  if (location.hash && location.hash !== '#/') { location.hash = '#/'; }
  state.busy = true;
  state.follow = true;   // keep the newest answer in view while it arrives (until the user scrolls up)
  stopAudio();
  const first = !state.messages.some((m) => m.role === 'user');
  if (intent === 'lookup' || intent === 'cheaper') setPending(null);
  const user = { role: 'user', text, thumb, kind: blob ? kind : '' };
  const bot = { role: 'bot', id: 'b' + Date.now().toString(36), text: '', by: '', steps: [], blocks: [], pending: true };
  state.messages.push(user, bot);
  const thread = $('#thread');
  if (thread) {
    thread.insertAdjacentHTML('beforeend', userHtml(user) + botHtml(bot));
    anchorExchange(true);
  } else {
    render();            // first message: the welcome screen turns into the conversation
    anchorExchange(false);
  }
  setSending(true);
  const gen = state.gen;
  state.ctrl = new AbortController();
  const fd = new FormData();
  fd.append('sid', state.sid);
  fd.append('message', text);
  fd.append('lang', state.lang);
  const older = state.save ? state.history.filter((h) => !(state.chatSaved || []).includes(h.id)) : [];
  fd.append('history', JSON.stringify(older.slice(0, 40)));
  fd.append('intent', intent);
  fd.append('first', first && !blob ? '1' : '');
  if (blob) {
    fd.append('photo', blob, 'photo.jpg');
    fd.append('photo_kind', kind);
    fd.append('fingerprint', fingerprint || '');
  }
  try {
    const r = await fetch('/api/chat', { method: 'POST', body: fd, signal: state.ctrl.signal });
    if (!r.ok || !r.body) {
      const d = await r.json().catch(() => ({}));
      throw new Error(d.detail || d.error || `HTTP ${r.status}`);
    }
    await readEvents(r.body, (ev) => onEvent(bot, ev));
  } catch (e) {
    if (gen !== state.gen) return;            // "New chat" was pressed: this answer belongs to the old chat
    bot.blocks.push({ type: 'notice', level: 'err', text: t('oops', { e: e.message }) });
  }
  if (gen !== state.gen) return;
  bot.pending = false;
  state.busy = false;
  setSending(false);
  const act = bot.act;
  delete bot.act;
  saveChat();
  updateBot(bot);
  state.follow = false;
  if (act && act.action === 'open_photo') openSheet(act.kind);
  else if (act && act.action === 'await') setPending(act.mode);
}
window.addEventListener('wheel', (e) => { if (e.deltaY < 0) state.follow = false; }, { passive: true });

function setSending(on) {
  const b = $('#sendBtn');
  if (b) b.disabled = on;
}

async function readEvents(body, onEv) {
  const reader = body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const line = chunk.split('\n').find((l) => l.startsWith('data: '));
      if (!line) continue;
      try { onEv(JSON.parse(line.slice(6))); } catch { /* ignore a broken line */ }
    }
  }
}

function onEvent(bot, ev) {
  if (ev.type === 'step') bot.steps.push({ key: ev.key, tool: ev.tool, arg: ev.arg });
  else if (ev.type === 'result') {
    state.results[ev.rid] = { analysis: ev.analysis, views: ev.views, meta: ev.meta || {}, kind: ev.kind };
    bot.blocks.push({ type: 'result', rid: ev.rid });
    fetchFacts(ev.rid);
    if (state.save && ev.history_entry && ev.history_entry.medicines.length) {
      state.history = [ev.history_entry, ...state.history.filter((h) => h.id !== ev.history_entry.id)].slice(0, 50);
      state.chatSaved = [...(state.chatSaved || []), ev.history_entry.id];
      keep('rx_history', state.history);
    }
  } else if (ev.type === 'why') {
    state.why[ev.rid] = Object.assign(state.why[ev.rid] || {}, ev.per_lang || {});
    bot.blocks = bot.blocks.filter((b) => !(b.type === 'why' && b.rid === ev.rid));
    bot.blocks.push({ type: 'why', rid: ev.rid });
  } else if (ev.type === 'alerts') bot.blocks.push({ type: 'alerts', alerts: ev.alerts });
  else if (ev.type === 'emergency') bot.blocks.unshift({ type: 'emergency', messages: ev.messages });
  else if (ev.type === 'didyoumean') bot.blocks.push({ type: 'didyoumean', options: ev.options, intent: ev.intent || '' });
  else if (ev.type === 'alternatives') bot.blocks.push({ type: 'alts', items: ev.items, summary: ev.summary });
  else if (ev.type === 'options') { bot.blocks = bot.blocks.filter((b) => b.type !== 'options'); bot.blocks.push({ type: 'options', highlight: ev.highlight || null }); }
  else if (ev.type === 'action') bot.act = ev;
  else if (ev.type === 'timing') {
    if (ev.key === 'total') { bot.ms = ev.ms; bot.ai_ms = ev.ai_ms; }
    else {
      const st = [...bot.steps].reverse().find((x) => x.key === 'tool' && x.tool === ev.tool && x.ms == null);
      if (st) st.ms = ev.ms;
    }
  }
  else if (ev.type === 'notice') bot.blocks.push({ type: 'notice', level: ev.level, text: ev.text });
  else if (ev.type === 'answer') { bot.text = ev.text; bot.by = ev.by; bot.texts = ev.texts || { [state.lang]: ev.text }; bot.lang0 = state.lang; }
  else if (ev.type === 'error') bot.blocks.push({ type: 'notice', level: 'err', text: t('oops', { e: ev.text }) });
  if (ev.type !== 'done') updateBot(bot);
}

/* ------------------------------------------------------------------ voice typing (browser speech service) */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
function startVoice(input) {
  if (!SR) return;
  const btn = $('#micBtn');
  if (state.rec) { state.rec.stop(); return; }
  const rec = new SR();
  state.rec = rec;
  rec.lang = { en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' }[state.lang];
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  let finalText = '';
  btn.classList.add('on');
  input.placeholder = t('listening');
  rec.onresult = (e) => {
    let txt = '';
    for (const r of e.results) { txt += r[0].transcript; if (r.isFinal) finalText = txt; }
    input.value = txt;
  };
  rec.onerror = (e) => toast(t('oops', { e: e.error }));
  rec.onend = () => {
    state.rec = null;
    btn.classList.remove('on');
    input.placeholder = t('chat_ph');
    const text = (finalText || input.value).trim();
    if (text && !state.busy) { input.value = ''; sendMessage({ text }); }
  };
  rec.start();
}

/* ------------------------------------------------------------------ photo sheet: privacy check, then send */
function openSheet(kind) {
  stopCamera();
  state.sheet = { kind, stage: 'pick', strokes: [] };
  const menu = $('#attachMenu');
  if (menu) menu.hidden = true;
  const onChat = !location.hash || location.hash === '#/' || location.hash === '#';
  if (onChat && $('#composer')) refreshSheet(); else go('#/');
}
function closeSheet() {
  stopCamera();
  state.sheet = null;
  const el = $('#sheet');
  if (el) el.remove();
  document.body.classList.remove('noscroll');
}

function sheetHtml() {
  const sh = state.sheet;
  const rx = sh.kind === 'prescription';
  const samples = (state.status && state.status.samples && state.status.samples[rx ? 'prescription' : 'strip'])
    || (rx ? ['rx_fever_gp.png', 'rx_ortho.png', 'rx_diabetes.png', 'rx_unclear.png', 'rx_fever_gp_photo.png'] : ['strip_dolo.png']);
  let check = '';
  if (sh.stage === 'preparing') check = `<p class="loading-line"><span class="spin"></span>${t('hiding')}</p>`;
  else if (sh.stage === 'check') {
    check = `<p class="note">${esc(reportText(sh.report))} ${t('paint_hint')}</p>
      <div class="canvas-wrap"><canvas id="cv" aria-label="${esc(t('step_check'))}"></canvas></div>
      <div class="row" style="margin-top:10px">
        <button class="btn" type="button" id="undo">${icon('undo')}${t('undo')}</button>
        <button class="btn quiet" type="button" id="change">${t('change_photo')}</button>
        <button class="btn primary big grow" type="button" id="sendPhoto">${icon('send')}${t('send_photo')}</button>
      </div>`;
  }
  return `<div class="sheet" id="sheet" role="dialog" aria-modal="true" aria-labelledby="sheetTitle">
    <div class="sheet-card">
      <div class="sheet-top"><h2 id="sheetTitle">${t(rx ? 'sheet_rx' : 'sheet_strip')}</h2>
        <button class="icon-btn" type="button" id="sheetClose" title="${esc(t('close'))}">${icon('close')}<span class="sr">${t('close')}</span></button></div>
      ${sh.stage === 'pick' ? `
        <p class="note">${t(rx ? 'photo_tip' : 'strip_tip')}</p>
        <div class="row">${cameraButton()}<label class="btn">${icon('image')}${t('choose_photo')}<input id="file" type="file" accept="image/*" hidden></label></div>
        ${cameraBox()}
        <p class="note" style="margin:16px 0 6px">${t(rx ? 'try_sample_rx' : 'try_sample_strip')}</p>
        <div class="samples">${samples.map((n, i) => `<button type="button" data-sample="${esc(n)}" aria-label="${esc(t('sample_n', { n: i + 1 }))}"><img src="/web/img/${esc(n.replace('.png', '.jpg'))}" alt="" width="92" loading="lazy"></button>`).join('')}</div>` : `
        <h3 class="step-h"><span class="num">✓</span>${t('step_check')}</h3>${check}`}
    </div></div>`;
}

function mountSheet() {
  document.body.classList.add('noscroll');
  const sh = state.sheet;
  $('#sheetClose').addEventListener('click', closeSheet);
  $('#sheet').addEventListener('click', (e) => { if (e.target.id === 'sheet') closeSheet(); });
  if (sh.stage === 'pick') {
    $('#file').addEventListener('change', (e) => { const f = e.target.files[0]; if (f) preparePhoto(f); });
    if ($('#camBtn')) $('#camBtn').addEventListener('click', () => openCamera(preparePhoto));
    $$('.samples button', $('#sheet')).forEach((b) => b.addEventListener('click', async () => {
      const r = await fetch('/samples/' + b.dataset.sample);
      preparePhoto(new File([await r.blob()], b.dataset.sample, { type: 'image/png' }));
    }));
  } else if (sh.stage === 'check') {
    drawCanvas();
    $('#undo').addEventListener('click', () => { sh.strokes.pop(); drawCanvas(); });
    $('#change').addEventListener('click', () => { state.sheet = { kind: sh.kind, stage: 'pick', strokes: [] }; refreshSheet(); });
    $('#sendPhoto').addEventListener('click', sendPhoto);
  }
}

function refreshSheet() {
  const el = $('#sheet');
  if (!state.sheet) { if (el) el.remove(); return; }
  if (el) el.outerHTML = sheetHtml(); else document.body.insertAdjacentHTML('beforeend', sheetHtml());
  mountSheet();
}

// Phone photos are often 3-12 MB, and the server shrinks every photo to 1600 px anyway. Shrinking it here first
// sends the same picture in a far smaller upload (much faster on mobile data), and for these big photos hidden
// details like the GPS location never leave the phone.
const PHOTO_MAX_SIDE = 1600;
async function shrinkPhoto(file) {
  let url = '';
  try {
    url = URL.createObjectURL(file);
    const img = new Image();
    img.src = url;
    await img.decode();
    const s = PHOTO_MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight);
    if (!(s < 1)) return file;                  // already small (like the sample prescriptions): send it as it is
    const c = document.createElement('canvas');
    c.width = Math.round(img.naturalWidth * s);
    c.height = Math.round(img.naturalHeight * s);
    const ctx = c.getContext('2d');
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(img, 0, 0, c.width, c.height);
    const blob = await new Promise((res) => c.toBlob(res, 'image/jpeg', 0.92));
    return blob ? new File([blob], 'photo.jpg', { type: 'image/jpeg' }) : file;
  } catch {
    return file;                                // a format this browser can't open: the server still can
  } finally {
    if (url) URL.revokeObjectURL(url);
  }
}

async function preparePhoto(file) {
  stopCamera();
  const sh = state.sheet;
  if (!sh) return;
  sh.stage = 'preparing';
  refreshSheet();
  const fd = new FormData();
  fd.append('photo', await shrinkPhoto(file));
  try {
    const d = await api('/api/prepare', { method: 'POST', body: fd });
    const img = new Image();
    img.src = d.image;
    await img.decode();
    Object.assign(sh, { stage: 'check', img, fingerprint: d.fingerprint, report: d.report, strokes: [] });
  } catch (e) {
    sh.stage = 'pick';
    toast(t('oops', { e: e.message }));
  }
  if (state.sheet === sh) refreshSheet();
}

function drawCanvas() {
  const sh = state.sheet, cv = $('#cv');
  if (!sh || !cv || !sh.img) return;
  const ctx = cv.getContext('2d');
  cv.width = sh.img.naturalWidth;
  cv.height = sh.img.naturalHeight;
  const stroke = (s) => {
    ctx.lineWidth = s.w;
    ctx.beginPath();
    s.pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    if (s.pts.length === 1) ctx.lineTo(s.pts[0][0] + 0.5, s.pts[0][1]);
    ctx.stroke();
  };
  ctx.drawImage(sh.img, 0, 0);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.strokeStyle = '#000';
  sh.strokes.forEach(stroke);
  let cur = null;
  const pos = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * cv.width / r.width, (e.clientY - r.top) * cv.height / r.height]; };
  cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); cur = { w: Math.max(16, cv.width * 0.04), pts: [pos(e)] }; sh.strokes.push(cur); stroke(cur); };
  cv.onpointermove = (e) => {
    if (!cur) return;
    const p = pos(e), last = cur.pts[cur.pts.length - 1];
    cur.pts.push(p);
    ctx.lineWidth = cur.w;
    ctx.beginPath(); ctx.moveTo(last[0], last[1]); ctx.lineTo(p[0], p[1]); ctx.stroke();
  };
  cv.onpointerup = cv.onpointercancel = () => { cur = null; };
}

async function sendPhoto() {
  const sh = state.sheet, cv = $('#cv');
  if (!sh || !cv) return;
  const blob = await new Promise((res) => cv.toBlob(res, 'image/jpeg', 0.9));
  const s = Math.min(1, 280 / Math.max(cv.width, cv.height));
  const small = document.createElement('canvas');
  small.width = Math.round(cv.width * s);
  small.height = Math.round(cv.height * s);
  small.getContext('2d').drawImage(cv, 0, 0, small.width, small.height);
  const thumb = small.toDataURL('image/jpeg', 0.7);
  const kind = sh.kind, fingerprint = sh.fingerprint;
  closeSheet();
  sendMessage({ blob, kind, fingerprint, thumb });
}

/* ------------------------------------------------------------------ voice output */
function speechFor(cards, alerts, kind, compact) {
  const parts = [];
  for (const a of alerts || []) if (a.level === 'urgent') parts.push(a.text);
  for (const c of cards) {
    if (c.status === 'unclear') { parts.push(t('unclear')); continue; }
    const line = [c.title + '.'];
    for (const [nm, cls] of c.what_it_is) line.push(`${nm}: ${cls}.`);
    for (const r of summaryRows(c).rows.filter((x) => x.ai)) line.push(`${r.nm}: ${r.what}. ${r.used}`);
    if (!compact) for (const [, uf] of c.used_for) line.push(uf);   // short rows show "what it is"; reading follows the screen
    if (c.how_to_take && kind === 'prescription') line.push(c.how_to_take);
    parts.push(line.join(' '));
  }
  return parts.join('\n');
}
async function readAloud(m, btn) {
  if (needsTranslation(m, state.lang) && state.status && state.status.ai) await translateAll();
  const fresh = document.querySelector(`[data-listen="${m.id}"]`) || btn;
  listen(fresh, speechForMessage(m));
}
// "सुनो", "read it aloud", "ऐका"...: read the last answer, no message sent
const LISTEN_CMD = /^(?:सुनो|सुनाओ|सुनाइए|सुनाइये|सुनो ना|पढ़कर सुनाओ|पढ़ के सुनाओ|बोलकर सुनाओ|ज़ोर से पढ़ो|जोर से पढ़ो|ऐका|ऐकव|ऐकवा|वाचून दाखवा|वाचून सांगा|मोठ्याने वाचा|suno|sunao|sunaiye|padhkar sunao|read (?:it )?(?:out|aloud)(?: to me)?|read (?:it )?to me|read it|speak|listen|say it)[\s.!?।]*$/i;
function readLatest() {
  const m = [...state.messages].reverse().find((x) => x.role === 'bot' && !x.pending && (x.text || x.blocks.length));
  if (!m) { toast(t('nothing_to_read')); return; }
  toast(t('reading_last'));
  const btn = document.querySelector(`[data-listen="${m.id}"]`);
  if (btn) readAloud(m, btn);
}

function speechForMessage(m) {
  const parts = [msgText(m).replace(/\*\*/g, '')];
  for (const b of m.blocks) {
    if (b.type !== 'result' || !state.results[b.rid]) continue;
    const r = state.results[b.rid], v = r.views[state.lang] || r.views.en;
    parts.push(speechFor(v.cards, v.alerts, r.kind, false));
  }
  for (const b of m.blocks) if (b.type === 'why') { const w = whyFor(b.rid); if (w) parts.push(w.overall); }
  for (const b of m.blocks) if (b.type === 'alts' && b.summary) parts.push(...(b.summary[state.lang] || b.summary.en || []).map((x) => x.replace(/\*\*/g, '')));
  return parts.join('\n').slice(0, 3800);
}

/* ------------------------------------------------------------------ more info page */
function detailPage(rid, medId) {
  const r = state.results[rid];
  const v = r && (r.views[state.lang] || r.views.en);
  const c = v && v.cards.find((x) => x.med_id === medId);
  if (!c) return emptyPage();
  const en = state.lang === 'en';
  const inEn = en ? '' : ` <span class="lang-note">${t('in_english')}</span>`;
  const list = (arr) => `<ul>${arr.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>`;
  const sec = (cls, title, inner) => `<section class="sec ${cls}">${title ? `<h2>${title}</h2>` : ''}${inner}</section>`;
  const notes = [...c.notes.map((n) => ({ text: (NOTES[n] && NOTES[n][state.lang]) || n, en: !(NOTES[n] && NOTES[n][state.lang]) && !en })),
    ...(c.combo ? [{ text: t('combo_note'), en: false }] : [])];
  const w = whyFor(rid);
  const whyItem = w && (w.items || []).find((i) => i.med_id === medId);

  let html = `<section class="wrap detail">
    <div class="bar">
      <a class="btn quiet" href="#/">${icon('back')}${t('back_chat')}</a>
      <button class="btn" type="button" id="listenOne">${icon('speaker')}<span>${t('listen')}</span></button>
    </div>
    <header class="detail-head">
      <h1 class="detail-name" id="h">${esc(c.title)}</h1>
      ${c.contains.length ? `<p class="detail-salt">${esc(c.contains.join(' + '))}</p>` : ''}
      ${c.manufacturer ? `<p class="detail-maker">${esc(t('made_by', { m: c.manufacturer }))}</p>` : ''}
      ${matchChip(c)}
    </header>
    <div id="simple"></div>`;
  if (c.status === 'not_found' || !c.contains.length) html += sec('', '', `<p class="big-text">${t('not_found')}</p>`);
  const sr = summaryRows(c);
  if (sr.rows.length) {
    const one = sr.rows.length === 1;
    const aiUsed = sr.rows.filter((r) => r.ai && r.used);
    html += sec('', t('sec_what'), `<p class="big-text">${sr.rows.map((r) => `${one ? '' : `${esc(r.nm)}: `}${esc(r.what)}${r.ai ? aiTag() : ''}`).join('<br>')}</p>
      ${aiUsed.length ? `<p><b>${t('used_for')}:</b> ${aiUsed.map((r) => (one ? esc(r.used) : `${esc(r.nm)}: ${esc(r.used)}`)).join(' ')}</p>` : ''}`);
  } else if (c.missing.length) {
    html += sec('', t('sec_what'), `<p>${t('no_kb')}</p>`);
  }
  if (c.used_for.length) {
    html += sec('', t('sec_used'), c.used_for.length === 1 ? `<p>${esc(c.used_for[0][1])}</p>` : c.used_for.map(([nm, uf]) => `<p><b>${esc(nm)}:</b> ${esc(uf)}</p>`).join(''));
  }
  if (whyItem) {
    html += sec('why-sec', t('why_title'), `<p><span class="basis ${esc(whyItem.basis)}">${t('basis_' + whyItem.basis)}</span></p><p class="big-text">${esc(whyItem.reason)}</p><p class="note">${t(w.ai ? 'why_ai_note' : 'why_rule_note')}</p>`);
  } else if (r.kind === 'prescription' && c.why) {
    html += sec('', t('sec_why'), `<p>${esc(c.why)}</p>`);
  }
  html += '<div id="fda"></div>';
  if (r.kind === 'prescription' && (c.how_to_take || (c.dose && c.dose.slots.length))) {
    html += sec('', t('sec_how'), `<p class="note">${t('sec_how_note')}</p><div class="foil-box">
      ${c.dose && c.dose.slots.length ? blister(c.dose, true) : ''}
      <p class="dose-sentence">${esc(c.how_to_take)}</p>
      ${c.as_written ? `<p class="note">${t('written_as')}: “${esc(c.as_written)}”</p>` : ''}</div>`);
  }
  html += '<div id="aiMore"></div>';
  if (c.key_warnings.length || c.precautions.length) {
    html += sec('careful', t('sec_careful'), `${c.key_warnings.length ? list(c.key_warnings) : ''}
      <div id="carefulMore">${c.precautions.length ? (inEn ? `<p class="lang-note" style="margin-top:8px">${t('in_english')}</p>` : '') + list(c.precautions) : ''}</div>`);
  }
  if (c.tips.length) html += sec('', t('sec_tips') + inEn, list(c.tips));
  if (c.side_effects.length) html += sec('', t('sec_side') + inEn, list(c.side_effects));
  if (c.get_help.length) html += sec('danger', t('sec_help') + inEn, list(c.get_help));
  if (notes.length) html += sec('', t('sec_notes'), `<ul>${notes.map((n) => `<li>${esc(n.text)}${n.en ? inEn : ''}</li>`).join('')}</ul>`);
  if (c.alternatives.length) {
    html += sec('', t('sec_alts'), c.alternatives.map((a) => `<div class="alt"><b>${esc(a.name)}</b><br><span class="note">${esc(a.composition)}${a.manufacturer ? ', ' + esc(a.manufacturer) : ''}</span></div>`).join(''));
  }
  html += `<div id="srcBox">${sourcesHtml(c.sources)}</div>
    <p class="row" style="margin-top:20px"><button class="btn primary" type="button" id="askChat">${icon('chat')}${t('ask_in_chat')}</button>
      <button class="btn" type="button" id="cheapChat">${icon('rupee')}${t('cheaper_btn')}</button></p>
    <p class="disclaimer">${t('disclaimer')}</p>
  </section>`;
  return html;
}

function mountDetail(rid, medId) {
  const r = state.results[rid];
  const v = r && (r.views[state.lang] || r.views.en);
  const c = v && v.cards.find((x) => x.med_id === medId);
  if (!c) return;
  const btn = $('#listenOne');
  btn.addEventListener('click', () => listen(btn, speechFor([c], [], r.kind)));
  $('#askChat').addEventListener('click', () => { state.prefill = `${c.title}: `; go('#/'); });
  $('#cheapChat').addEventListener('click', () => { go('#/'); setTimeout(() => sendMessage({ text: t('cheaper_for', { x: c.title }), intent: 'cheaper' }), 0); });
  loadMore(rid, c);
}

async function loadMore(rid, c) {
  const r = state.results[rid];
  const key = `${rid}:${c.med_id}:${state.lang}`;
  const want = (state.status && state.status.ai && c.contains.length) || (c.missing && c.missing.length);
  if (!want) return;
  const box = $('#simple');
  if (!state.more[key] && state.status && state.status.ai && box) {
    box.innerHTML = `<div class="simple"><p class="loading-line"><span class="spin"></span>${t('simple_loading')}</p></div>`;
  }
  try {
    const d = state.more[key] || (state.more[key] = await postJSON('/api/more', { analysis: r.analysis, med_id: c.med_id, lang: state.lang }));
    if (location.hash !== `#/med/${rid}/${c.med_id}` || !$('#simple')) return;
    fillMore(c, d);
  } catch {
    if ($('#simple')) $('#simple').innerHTML = '';
  }
}

function fillMore(c, d) {
  const box = $('#simple');
  box.innerHTML = d.ai && d.simple_explanation
    ? `<div class="simple"><h2>${t('sec_simple')}</h2><p>${esc(d.simple_explanation)}</p><p class="note">${t('simple_note')}</p></div>`
    : '';
  const se = d.overview && d.overview.side_effects;   // AI list for a medicine we have no checked facts for
  if (se && se.length && $('#aiMore')) {
    $('#aiMore').innerHTML = `<section class="sec"><h2>${icon('sparkle')}${t('sec_side')}</h2><ul>${se.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
      <p class="ai-label">${icon('sparkle')}<span>${t('ai_summary')}</span></p></section>`;
  }
  if (d.ai && d.precautions && d.precautions.length && state.lang !== 'en' && $('#carefulMore')) {
    $('#carefulMore').innerHTML = `<ul>${d.precautions.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>`;
  }
  if (d.fda && d.fda.length && $('#fda')) {   // technical English: kept for reference, opened with a tap
    $('#fda').innerHTML = `<details class="sec fda"><summary>${t('sec_fda')}${state.lang === 'en' ? '' : ` <span class="lang-note">${t('in_english')}</span>`}</summary>
      ${d.fda.map((f) => `<p><b>${esc(f.name)}:</b> ${esc(f.indications)}</p>`).join('')}</details>`;
  }
  if (d.sources && d.sources.length > c.sources.length && $('#srcBox')) $('#srcBox').innerHTML = sourcesHtml(d.sources);
}

/* ------------------------------------------------------------------ history and about */
function historyPage() {
  const h = state.history;
  const entries = h.map((e) => `<div class="entry">
      <div class="entry-top"><span>${esc(e.date)} · ${t('kind_' + (e.kind || 'typed'))}</span>
        <button class="btn quiet" type="button" data-del="${esc(e.id)}">${icon('trash')}${t('delete')}</button></div>
      <div class="chips">${e.medicines.map((m) => `<button class="chip" type="button" data-say="${esc(t('ask_what', { x: m.label }))}">${esc(m.label)}</button>`).join('')}</div>
    </div>`).join('');
  return `<section class="wrap">
    <div class="bar"><a class="btn quiet" href="#/">${icon('back')}${t('back_chat')}</a></div>
    <h1 class="page-title" id="h">${t('hist_title')}</h1>
    <p class="page-sub">${t('hist_about')}</p>
    <label class="toggle" style="margin:18px 0"><input type="checkbox" id="saveChk" ${state.save ? 'checked' : ''}> ${t('save_toggle')}</label>
    ${h.length ? entries + `<p style="margin-top:18px"><button class="btn" type="button" id="delAll">${icon('trash')}${t('delete_all')}</button></p>` : `<p class="status">${t('hist_empty')}</p>`}
  </section>`;
}

function mountHistory() {
  $('#saveChk').addEventListener('change', (e) => { state.save = e.target.checked; keep('rx_save', state.save); });
  $$('[data-del]').forEach((b) => b.addEventListener('click', () => {
    state.history = state.history.filter((e) => e.id !== b.dataset.del);
    keep('rx_history', state.history);
    render();
  }));
  if ($('#delAll')) $('#delAll').addEventListener('click', () => { state.history = []; keep('rx_history', []); render(); });
}

function aboutPage() {
  return `<section class="wrap prose">
    <div class="bar"><a class="btn quiet" href="#/">${icon('back')}${t('back_chat')}</a></div>
    <h1 class="page-title" id="h">${t('about_title')}</h1>
    <ol>${ABOUT[state.lang].map(([a, b]) => `<li><b>${esc(a)}</b> ${esc(b)}</li>`).join('')}</ol>
    <p class="note">${t('voice_typing')}</p>
    <p class="disclaimer">${esc(ABOUT_LIMITS[state.lang])}</p>
  </section>`;
}

function emptyPage() {
  return `<section class="wrap"><div class="bar"><a class="btn quiet" href="#/">${icon('back')}${t('back_chat')}</a></div>
    <p class="status" id="h">${t('nothing_open')}</p></section>`;
}

/* ------------------------------------------------------------------ router */
const PAGES = {
  '': [chatPage, mountChat], med: [detailPage, mountDetail], history: [historyPage, mountHistory], about: [aboutPage, null],
};

function footer(page) {
  const foot = $('.foot');
  foot.hidden = page === '';
  $('#foot').innerHTML = `${page === 'med' ? '' : `<p>${t('disclaimer')}</p>`}
    <div class="row"><a class="tel" href="tel:112">${t('emergency')}</a><a class="tel" href="tel:14416">${t('telemanas')}</a></div>
    <nav><a href="#/history">${t('nav_history')}</a><a href="#/about">${t('nav_about')}</a></nav>`;
}

function render(keepScroll) {
  const [page = '', a, b] = location.hash.replace(/^#\/?/, '').split('/');
  const [view, mount] = PAGES[page] || PAGES[''];
  document.documentElement.lang = state.lang;
  document.body.dataset.page = page || 'chat';
  $$('.langs button').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.lang === state.lang)));
  $('.nc-label').textContent = t('new_chat');
  $('#newChat').hidden = !state.messages.length;   // nothing to clear on the first screen
  if (page !== '') { closeSheet(); }
  app.innerHTML = view(a, b);
  footer(page || '');
  if (mount) mount(a, b);
  syncSE();
  if ((!keepScroll && page !== '') || (page === '' && !state.messages.length)) window.scrollTo(0, 0);
}

window.addEventListener('hashchange', () => { stopAudio(); stopCamera(); render(); });
$$('.langs button').forEach((b) => b.addEventListener('click', () => {
  state.lang = b.dataset.lang;
  keep('rx_lang', state.lang);
  stopAudio();
  stopCamera();
  const y = window.scrollY;
  render(true);
  window.scrollTo(0, state.messages.length ? y : 0);
  translateAll();
}));
$('#newChat').addEventListener('click', async () => {
  state.gen += 1;                             // anything still arriving belongs to the old chat
  if (state.ctrl) { try { state.ctrl.abort(); } catch { /* already done */ } }
  state.busy = false;
  stopAudio();
  const fd = new FormData();
  fd.append('sid', state.sid);
  fetch('/api/chat/reset', { method: 'POST', body: fd }).catch(() => {});
  state.sid = newSid();
  keep('rx_sid', state.sid, sessionStorage);
  state.messages = []; state.results = {}; state.why = {}; state.more = {}; state.pending = null; state.egIndex += 1;
  state.chatSaved = [];
  saveChat();
  closeSheet();
  go('#/');
});

render();
function loadStatus(tries) {
  api('/api/status').then((s) => {
    const first = !state.status;
    state.status = s;
    if (first && s.ai) Object.keys(state.results).forEach(fetchFacts);
    const box = $('#offline');
    if (box) box.innerHTML = offlineNote();
    const waiting = (s.ai_check && s.ai_check.state === 'checking') || (s.agent_check && s.agent_check.state === 'checking');
    if (waiting && tries > 0) setTimeout(() => loadStatus(tries - 1), 2500);
  }).catch(() => {});
}
loadStatus(6);
