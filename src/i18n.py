"""Interface text in three languages: English (en), Urdu script (ur), Roman Urdu / Hinglish (ru)."""
from __future__ import annotations

LANGS = {"en": "English", "ru": "Roman Urdu (Hinglish)", "ur": "اردو (Urdu)"}

S: dict[str, dict[str, str]] = {
    # sidebar / navigation
    "app_name": {"en": "AI Maintenance Engineer", "ru": "AI Maintenance Engineer", "ur": "اے آئی مینٹیننس انجینئر"},
    "app_sub": {"en": "for Pakistani factories · Infinity Hack '26", "ru": "Pakistani factories ke liye · Infinity Hack '26",
                "ur": "پاکستانی فیکٹریوں کے لیے · Infinity Hack '26"},
    "app_tag": {"en": "Predict failures · guide technicians in their language · automate the paperwork",
                "ru": "Kharabi se pehle khabar · technician ko apni zabaan mein rehnumai · paperwork khud ba khud",
                "ur": "خرابی سے پہلے خبر · ٹیکنیشن کی اپنی زبان میں رہنمائی · کاغذی کارروائی خودکار"},
    "lang_label": {"en": "🌐 Language", "ru": "🌐 Zabaan", "ur": "🌐 زبان"},
    "nav_dashboard": {"en": "🏭 Fleet dashboard", "ru": "🏭 Machines ka dashboard", "ur": "🏭 مشینوں کا ڈیش بورڈ"},
    "nav_ask": {"en": "🔧 Ask the AI engineer", "ru": "🔧 AI engineer se poochein", "ur": "🔧 اے آئی انجینئر سے پوچھیں"},
    "nav_new": {"en": "🧪 Test new sensor data", "ru": "🧪 Naya sensor data test karein", "ur": "🧪 نیا سینسر ڈیٹا ٹیسٹ کریں"},
    "nav_wo": {"en": "📋 Work orders", "ru": "📋 Work orders", "ur": "📋 ورک آرڈرز"},
    "nav_alerts": {"en": "🔔 Alerts", "ru": "🔔 Alerts", "ur": "🔔 الرٹس"},
    "nav_acc": {"en": "📊 Accuracy report", "ru": "📊 Accuracy report", "ur": "📊 درستگی رپورٹ"},
    "nav_about": {"en": "ℹ️ How it works", "ru": "ℹ️ Yeh kaise kaam karta hai", "ur": "ℹ️ یہ کیسے کام کرتا ہے"},

    # status
    "st_green": {"en": "🟢 Healthy", "ru": "🟢 Theek", "ur": "🟢 ٹھیک"},
    "st_yellow": {"en": "🟡 Watch", "ru": "🟡 Nazar rakhein", "ur": "🟡 نظر رکھیں"},
    "st_red": {"en": "🔴 At risk", "ru": "🔴 Khatra", "ur": "🔴 خطرہ"},
    "kpi_machines": {"en": "Machines", "ru": "Machines", "ur": "مشینیں"},
    "kpi_red": {"en": "🔴 At risk (24h)", "ru": "🔴 Khatra (24 ghante)", "ur": "🔴 خطرہ (24 گھنٹے)"},

    # dashboard
    "dash_title": {"en": "🏭 Fleet health dashboard", "ru": "🏭 Machines ki sehat ka dashboard", "ur": "🏭 مشینوں کی صحت کا ڈیش بورڈ"},
    "dash_caption": {
        "en": "Every machine scored by the failure-prediction model: will it fail in the next 24 hours? The dataset covers 2015, so the plant clock below replays that year's unseen test period (Oct–Dec 2015) hour by hour.",
        "ru": "Har machine ko model check karta hai: kya yeh agle 24 ghante mein kharab hogi? Data 2015 ka hai, is liye neeche wali plant clock Oct–Dec 2015 ka test period ghante ba ghante dikhati hai.",
        "ur": "ہر مشین کو ماڈل جانچتا ہے: کیا یہ اگلے 24 گھنٹوں میں خراب ہو گی؟ ڈیٹا 2015 کا ہے، اس لیے نیچے پلانٹ کلاک اکتوبر–دسمبر 2015 کا ٹیسٹ پیریڈ گھنٹہ بہ گھنٹہ دکھاتی ہے۔"},
    "plant_clock": {"en": "🕒 Plant clock", "ru": "🕒 Plant clock (waqt)", "ur": "🕒 پلانٹ کلاک"},
    "auto_toggle": {"en": "⚡ Auto work orders + alerts", "ru": "⚡ Auto work order + alert", "ur": "⚡ خودکار ورک آرڈر + الرٹ"},
    "auto_help": {"en": "When on, every 🔴 machine at this time gets a work order and a WhatsApp alert automatically (max one alert per machine every 6 hours).",
                  "ru": "On karne par har 🔴 machine ka work order aur WhatsApp alert khud ban jata hai (har machine ka 6 ghante mein ek alert).",
                  "ur": "آن کرنے پر ہر 🔴 مشین کا ورک آرڈر اور واٹس ایپ الرٹ خود بن جاتا ہے (ہر مشین کا 6 گھنٹے میں ایک الرٹ)۔"},
    "run_auto_btn": {"en": "⚡ Create work orders + alert supervisor for {n} 🔴 machine(s)",
                     "ru": "⚡ {n} 🔴 machine(s) ke work order banayein + supervisor ko alert",
                     "ur": "⚡ {n} 🔴 مشینوں کے ورک آرڈر بنائیں + سپروائزر کو الرٹ"},
    "inspect": {"en": "Inspect machine (sorted by risk)", "ru": "Machine dekhein (khatre ke hisaab se)", "ur": "مشین دیکھیں (خطرے کے لحاظ سے)"},
    "machine": {"en": "Machine", "ru": "Machine", "ur": "مشین"},
    "risk_metric": {"en": "Failure risk (next 24h)", "ru": "Kharabi ka khatra (agle 24 ghante)", "ur": "خرابی کا خطرہ (اگلے 24 گھنٹے)"},
    "likely_part": {"en": "Most likely part", "ru": "Mumkina kharab part", "ur": "ممکنہ خراب پرزہ"},
    "why": {"en": "Why (explained)", "ru": "Wajah", "ur": "وجہ"},
    "history_exp": {"en": "📜 Repair history of this machine", "ru": "📜 Is machine ki repair history", "ur": "📜 اس مشین کی مرمت کی تاریخ"},
    "btn_wo": {"en": "📝 Create work order", "ru": "📝 Work order banayein", "ur": "📝 ورک آرڈر بنائیں"},
    "btn_alert": {"en": "🔔 Alert supervisor", "ru": "🔔 Supervisor ko alert", "ur": "🔔 سپروائزر کو الرٹ"},
    "wo_assigned": {"en": "Work order {id} assigned to {who} ({trade})", "ru": "Work order {id} {who} ({trade}) ko de diya gaya",
                    "ur": "ورک آرڈر {id} {who} ({trade}) کو دے دیا گیا"},
    "alert_sent": {"en": "Alert sent to the supervisor ✅", "ru": "Supervisor ko alert chala gaya ✅", "ur": "سپروائزر کو الرٹ بھیج دیا گیا ✅"},
    "alert_logged": {"en": "Alert saved in the app. {info}", "ru": "Alert app mein save ho gaya. {info}", "ur": "الرٹ ایپ میں محفوظ ہو گیا۔ {info}"},
    "chart_title": {"en": "Sensor readings (last 7 days)", "ru": "Sensor readings (pichle 7 din)", "ur": "سینسر ریڈنگز (پچھلے 7 دن)"},
    "truth_exp": {"en": "🔎 Did the prediction come true? (ground truth from the failure log)", "ru": "🔎 Kya prediction sach hui? (failure log se)", "ur": "🔎 کیا پیش گوئی سچ ثابت ہوئی؟ (فیلیئر لاگ سے)"},
    "truth_yes": {"en": "Yes — machine {m} really had a **{c}** failure within 24 hours of this moment.",
                  "ru": "Haan — machine {m} mein waqai agle 24 ghante mein **{c}** kharab hua.",
                  "ur": "جی ہاں — مشین {m} میں واقعی اگلے 24 گھنٹوں میں **{c}** خراب ہوا۔"},
    "truth_no": {"en": "No failure of machine {m} in the 24 hours after this moment.", "ru": "Machine {m} agle 24 ghante mein kharab nahi hui.",
                 "ur": "مشین {m} اگلے 24 گھنٹوں میں خراب نہیں ہوئی۔"},
    "tbl_cols": {"en": "Machine|Status|Risk %|Predicted part|Actual failure in next 24h", "ru": "Machine|Status|Khatra %|Mumkina part|Asal kharabi (24 ghante)",
                 "ur": "مشین|حالت|خطرہ %|ممکنہ پرزہ|اصل خرابی (24 گھنٹے)"},

    # new data
    "new_title": {"en": "🧪 Test with new sensor readings", "ru": "🧪 Nayi sensor readings se test karein", "ur": "🧪 نئی سینسر ریڈنگز سے ٹیسٹ کریں"},
    "new_intro": {"en": "Type or upload **new hourly sensor rows** (`machineID, volt, rotate, pressure, vibration`, optional `datetime`). They are added to the end of that machine's history and the model re-scores it instantly. A 🔴 result creates a work order and alerts the supervisor.",
                  "ru": "**Nayi ghante war sensor readings** likhein ya CSV upload karein (`machineID, volt, rotate, pressure, vibration`, `datetime` optional). Yeh machine ki history ke aakhir mein jurti hain aur model foran dobara check karta hai. 🔴 aaye to work order banta hai aur supervisor ko alert jata hai.",
                  "ur": "**نئی گھنٹہ وار سینسر ریڈنگز** لکھیں یا CSV اپ لوڈ کریں (`machineID, volt, rotate, pressure, vibration`)۔ یہ مشین کی تاریخ کے آخر میں جڑتی ہیں اور ماڈل فوراً دوبارہ جانچتا ہے۔ 🔴 آنے پر ورک آرڈر بنتا ہے اور سپروائزر کو الرٹ جاتا ہے۔"},
    "preset_label": {"en": "Start from an example (then edit any cell)", "ru": "Example se shuru karein (phir koi bhi cell badlein)", "ur": "مثال سے شروع کریں (پھر کوئی بھی خانہ بدلیں)"},
    "upload": {"en": "…or upload a CSV", "ru": "…ya CSV upload karein", "ur": "…یا CSV اپ لوڈ کریں"},
    "auto_new": {"en": "⚡ Auto work order + WhatsApp alert when a machine turns 🔴", "ru": "⚡ Machine 🔴 ho to auto work order + WhatsApp alert",
                 "ur": "⚡ مشین 🔴 ہو تو خودکار ورک آرڈر + واٹس ایپ الرٹ"},
    "predict": {"en": "▶️ Predict", "ru": "▶️ Predict karein", "ur": "▶️ پیش گوئی کریں"},
    "rescoring": {"en": "Re-scoring machines with the new rows…", "ru": "Nayi readings ke saath check ho raha hai…", "ur": "نئی ریڈنگز کے ساتھ جانچ ہو رہی ہے…"},
    "bad_rows": {"en": "Could not read the rows: {e}", "ru": "Readings parh nahi saka: {e}", "ur": "ریڈنگز پڑھی نہیں جا سکیں: {e}"},
    "risk_word": {"en": "risk", "ru": "khatra", "ur": "خطرہ"},
    "model_vs_rule": {"en": "ML model risk {m}% · safety-limit check {r}", "ru": "ML model khatra {m}% · safety limit {r}",
                      "ur": "ایم ایل ماڈل خطرہ {m}% · سیفٹی حد {r}"},
    "triggered": {"en": "triggered", "ru": "cross ho gayi", "ur": "پار ہو گئی"},
    "ok": {"en": "ok", "ru": "theek", "ur": "ٹھیک"},
    "wo_created": {"en": "Work order **{id}** created ({prio}) and assigned to **{who}** ({trade}).",
                   "ru": "Work order **{id}** ban gaya ({prio}), **{who}** ({trade}) ko diya gaya.",
                   "ur": "ورک آرڈر **{id}** بن گیا ({prio})، **{who}** ({trade}) کو دیا گیا۔"},
    "new_chart": {"en": "Last 3 days + new rows", "ru": "Pichle 3 din + nayi readings", "ur": "پچھلے 3 دن + نئی ریڈنگز"},
    "new_rows": {"en": "new rows", "ru": "nayi readings", "ur": "نئی ریڈنگز"},
    "presets": {"en": "Normal readings (machine 40)|Vibration rising — coupling/alignment (machine 24)|Voltage spike — electrical (machine 36)|Pressure surge — pump seal (machine 30)",
                "ru": "Normal readings (machine 40)|Vibration barh rahi — coupling/alignment (machine 24)|Voltage spike — electrical (machine 36)|Pressure barh gaya — pump seal (machine 30)",
                "ur": "نارمل ریڈنگز (مشین 40)|وائبریشن بڑھ رہی — کپلنگ (مشین 24)|وولٹیج اسپائک — بجلی (مشین 36)|پریشر بڑھ گیا — پمپ سیل (مشین 30)"},

    # ask
    "ask_title": {"en": "🔧 Ask the AI Maintenance Engineer", "ru": "🔧 AI Maintenance Engineer se poochein", "ur": "🔧 اے آئی مینٹیننس انجینئر سے پوچھیں"},
    "ask_intro": {"en": "Describe the problem in **English, Urdu or Roman Urdu** — by text or voice. You get repair steps with **manual page numbers**.",
                  "ru": "Masla **English, Urdu ya Roman Urdu** mein likhein ya bol kar batayein. Jawab mein repair steps aur **manual ka page number** milega.",
                  "ur": "مسئلہ **انگریزی، اردو یا رومن اردو** میں لکھیں یا بول کر بتائیں۔ جواب میں مرمت کے مراحل اور **مینوئل کا صفحہ نمبر** ملے گا۔"},
    "answer_lang": {"en": "Answer language", "ru": "Jawab ki zabaan", "ur": "جواب کی زبان"},
    "answer_auto": {"en": "Same as my question", "ru": "Jis zabaan mein poocha", "ur": "جس زبان میں پوچھا"},
    "machine_no": {"en": "Machine no. (optional)", "ru": "Machine number (optional)", "ur": "مشین نمبر (اختیاری)"},
    "machine_help": {"en": "0 = not about a specific machine", "ru": "0 = kisi khaas machine ka sawal nahi", "ur": "0 = کسی خاص مشین کا سوال نہیں"},
    "speak": {"en": "🎤 Speak (Urdu / English)", "ru": "🎤 Bol kar batayein", "ur": "🎤 بول کر بتائیں"},
    "transcribing": {"en": "Transcribing with Whisper…", "ru": "Awaaz ko text mein badal rahe hain…", "ur": "آواز کو متن میں بدل رہے ہیں…"},
    "voice_fail": {"en": "Voice input failed: {e}", "ru": "Awaaz samajh nahi aayi: {e}", "ur": "آواز سمجھ نہیں آئی: {e}"},
    "your_problem": {"en": "Your problem", "ru": "Aapka masla", "ur": "آپ کا مسئلہ"},
    "get_steps": {"en": "🔍 Get repair steps", "ru": "🔍 Repair steps batayein", "ur": "🔍 مرمت کے مراحل بتائیں"},
    "reading": {"en": "Reading the manuals and repair history…", "ru": "Manuals aur repair history parh raha hai…", "ur": "مینوئل اور مرمت کی تاریخ پڑھ رہا ہے…"},
    "detected": {"en": "Detected language: **{l}** · understood as: _{e}_ · answered by {p}",
                 "ru": "Zabaan: **{l}** · matlab samjha: _{e}_ · jawab: {p}", "ur": "زبان: **{l}** · مطلب: _{e}_ · جواب: {p}"},
    "offline": {"en": "Both AI providers are unavailable right now — showing the manual's troubleshooting table.",
                "ru": "AI abhi dastyab nahi — manual ki troubleshooting table dikha rahe hain.",
                "ur": "اے آئی ابھی دستیاب نہیں — مینوئل کی ٹربل شوٹنگ ٹیبل دکھا رہے ہیں۔"},
    "manual_ref": {"en": "📖 Manual reference", "ru": "📖 Manual reference", "ur": "📖 مینوئل حوالہ"},
    "page": {"en": "page", "ru": "page", "ur": "صفحہ"},
    "hist_used": {"en": "📜 Repair history used", "ru": "📜 Repair history jo use hui", "ur": "📜 استعمال شدہ مرمت کی تاریخ"},
    "excerpts": {"en": "📄 Manual excerpts the answer is based on", "ru": "📄 Manual ke hisse jin par jawab bana", "ur": "📄 مینوئل کے حصے جن پر جواب بنا"},
    "wo_machine": {"en": "Machine for the work order", "ru": "Work order kis machine ka", "ur": "ورک آرڈر کس مشین کا"},
    "wo_from_answer": {"en": "📝 Create work order from this answer", "ru": "📝 Is jawab se work order banayein", "ur": "📝 اس جواب سے ورک آرڈر بنائیں"},

    # work orders
    "wo_title": {"en": "📋 Work orders", "ru": "📋 Work orders", "ur": "📋 ورک آرڈرز"},
    "wo_none": {"en": "No work orders yet. They are created automatically when a machine turns 🔴, or from an AI answer.",
                "ru": "Abhi koi work order nahi. Machine 🔴 hone par ya AI ke jawab se khud banta hai.",
                "ur": "ابھی کوئی ورک آرڈر نہیں۔ مشین 🔴 ہونے پر یا اے آئی جواب سے خود بنتا ہے۔"},
    "wo_open": {"en": "Open", "ru": "Khula", "ur": "کھلا"},
    "wo_prog": {"en": "In progress", "ru": "Kaam jari", "ur": "کام جاری"},
    "wo_closed": {"en": "Closed", "ru": "Band", "ur": "بند"},
    "download": {"en": "⬇️ Download all (CSV)", "ru": "⬇️ Sab download karein (CSV)", "ur": "⬇️ سب ڈاؤن لوڈ کریں (CSV)"},
    "status": {"en": "Status", "ru": "Status", "ur": "حالت"},

    # alerts
    "al_title": {"en": "🔔 Supervisor alerts", "ru": "🔔 Supervisor alerts", "ur": "🔔 سپروائزر الرٹس"},
    "al_bot_ok": {"en": "Telegram bot: ✅ configured", "ru": "Telegram bot: ✅ tayyar", "ur": "ٹیلیگرام بوٹ: ✅ تیار"},
    "al_bot_no": {"en": "No alert channel set up yet: add WHATSAPP_PHONE and WHATSAPP_APIKEY to the secrets",
                  "ru": "Abhi koi alert channel set nahi: WHATSAPP_PHONE aur WHATSAPP_APIKEY secrets mein lagayein",
                  "ur": "ابھی کوئی الرٹ چینل سیٹ نہیں: WHATSAPP_PHONE اور WHATSAPP_APIKEY سیکرٹس میں لگائیں"},
    "al_chat_ok": {"en": "Supervisor chat: ✅ connected", "ru": "Supervisor chat: ✅ connected", "ur": "سپروائزر چیٹ: ✅ منسلک"},
    "al_chat_no": {"en": "Supervisor chat: ⏳ open the bot in Telegram and press **Start**, then reload",
                   "ru": "Supervisor chat: ⏳ Telegram mein bot khol kar **Start** dabayein, phir reload karein",
                   "ur": "سپروائزر چیٹ: ⏳ ٹیلیگرام میں بوٹ کھول کر **Start** دبائیں، پھر ری لوڈ کریں"},
    "al_test": {"en": "Send test message", "ru": "Test message bhejein", "ur": "ٹیسٹ پیغام بھیجیں"},
    "al_last": {"en": "Last alert text", "ru": "Aakhri alert", "ur": "آخری الرٹ"},
    "al_none": {"en": "No alerts yet.", "ru": "Abhi koi alert nahi.", "ur": "ابھی کوئی الرٹ نہیں۔"},

    # accuracy
    "acc_title": {"en": "📊 Prediction accuracy report", "ru": "📊 Prediction accuracy report", "ur": "📊 پیش گوئی کی درستگی رپورٹ"},
    "acc_intro": {"en": "**Task:** will a machine fail in the next 24 hours, and which part? Trained on **{tr}**, threshold tuned on **{va}**, tested on **unseen {te}** ({n:,} machine-time points, {p:,} of them within 24h of a real failure).",
                  "ru": "**Kaam:** kya machine agle 24 ghante mein kharab hogi, aur kaunsa part? Training **{tr}**, threshold **{va}** par set, test **{te}** par jo model ne kabhi nahi dekha ({n:,} data points, jin mein {p:,} asal kharabi se 24 ghante pehle).",
                  "ur": "**کام:** کیا مشین اگلے 24 گھنٹوں میں خراب ہو گی، اور کون سا پرزہ؟ ٹریننگ **{tr}**، تھریشولڈ **{va}** پر، ٹیسٹ **{te}** پر جو ماڈل نے کبھی نہیں دیکھا ({n:,} ڈیٹا پوائنٹس، جن میں {p:,} اصل خرابی سے پہلے)۔"},
    "precision": {"en": "Precision", "ru": "Precision", "ur": "پریسیژن"},
    "precision_help": {"en": "Of the 🔴 warnings, how many were real", "ru": "🔴 warnings mein se kitni sach thin", "ur": "🔴 وارننگز میں سے کتنی سچ تھیں"},
    "recall": {"en": "Recall", "ru": "Recall", "ur": "ریکال"},
    "recall_help": {"en": "Of the real pre-failure moments, how many were flagged", "ru": "Asal kharabi se pehle ke lamhon mein se kitne pakde", "ur": "اصل خرابی سے پہلے کے لمحوں میں سے کتنے پکڑے"},
    "f1": {"en": "F1 score", "ru": "F1 score", "ur": "F1 اسکور"},
    "caught": {"en": "Failures caught", "ru": "Pakdi gayi kharabiyan", "ur": "پکڑی گئی خرابیاں"},
    "caught_help": {"en": "Real failures in the test period flagged 🔴 at least once in the 24h before", "ru": "Test period ki asal kharabiyan jo 24 ghante pehle 🔴 hui",
                    "ur": "ٹیسٹ پیریڈ کی اصل خرابیاں جو 24 گھنٹے پہلے 🔴 ہوئیں"},
    "acc_summary": {"en": "On average the system warned **{h} hours before** the failure. ROC-AUC {roc}, PR-AUC {pr}. Correct failing part identified in {c}% of cases.",
                    "ru": "System ne ausatan kharabi se **{h} ghante pehle** khabar di. ROC-AUC {roc}, PR-AUC {pr}. {c}% cases mein sahi part pehchana.",
                    "ur": "سسٹم نے اوسطاً خرابی سے **{h} گھنٹے پہلے** خبر دی۔ ROC-AUC {roc}، PR-AUC {pr}۔ {c}% کیسز میں صحیح پرزہ پہچانا۔"},
    "cm_title": {"en": "Confusion matrix (test period)", "ru": "Confusion matrix (test period)", "ur": "کنفیوژن میٹرکس (ٹیسٹ پیریڈ)"},
    "per_comp": {"en": "**Per-component results**", "ru": "**Har part ke results**", "ur": "**ہر پرزے کے نتائج**"},
    "thresholds": {"en": "Thresholds: 🟡 risk ≥ {y}, 🔴 risk ≥ {r} (red threshold chosen for best F1 on the validation months, never on the test months).",
                   "ru": "Thresholds: 🟡 khatra ≥ {y}, 🔴 khatra ≥ {r} (red threshold validation months par chuna gaya, test months par nahi).",
                   "ur": "تھریشولڈ: 🟡 خطرہ ≥ {y}، 🔴 خطرہ ≥ {r} (ریڈ تھریشولڈ ویلیڈیشن مہینوں پر چنا گیا، ٹیسٹ پر نہیں)۔"},
    "model_vs_full": {"en": "ML model only vs. full system (ML + safety limits)", "ru": "Sirf ML model vs. poora system (ML + safety limits)",
                      "ur": "صرف ایم ایل ماڈل بمقابلہ پورا سسٹم"},

    # about
    "about_title": {"en": "ℹ️ How it works", "ru": "ℹ️ Yeh kaise kaam karta hai", "ur": "ℹ️ یہ کیسے کام کرتا ہے"},
    "about_body": {
        "en": """**Problem:** Pakistani textile, cement, pharma and food plants lose lakhs of rupees per hour of unplanned downtime; repair knowledge lives in a few senior technicians' heads; manuals are long English PDFs.

**What this system does**
1. **Predicts failures** — XGBoost on hourly voltage / rotation / pressure / vibration, error logs and maintenance history (Microsoft Azure Predictive Maintenance dataset, 100 machines, 1 year), plus engineering safety limits. Every machine is shown 🟢 / 🟡 / 🔴 with the reason.
2. **Guides the technician** — questions in English, Urdu or Roman Urdu (text or voice via Whisper) are answered with repair steps and page numbers from real manufacturer manuals (ABB motors, Grundfos pumps), plus the machine's own repair history.
3. **Does the paperwork** — work orders with priority, steps and the right technician; WhatsApp alert to the supervisor when a machine turns 🔴.""",
        "ru": """**Masla:** Pakistan ki textile, cement, pharma aur food factories mein har ghante ki achanak kharabi lakhon rupay ka nuqsan karti hai; repair ka ilm sirf chand senior technicians ke paas hota hai; manuals lambi English PDFs hain.

**Yeh system kya karta hai**
1. **Kharabi se pehle batata hai** — XGBoost model voltage / rotation / pressure / vibration, error logs aur maintenance history par (Microsoft Azure dataset, 100 machines, 1 saal), saath safety limits. Har machine 🟢 / 🟡 / 🔴 wajah ke saath.
2. **Technician ki rehnumai** — English, Urdu ya Roman Urdu mein sawal (text ya awaaz, Whisper se); jawab mein asli manuals (ABB motors, Grundfos pumps) se repair steps aur page number, aur machine ki apni history.
3. **Paperwork khud** — priority, steps aur sahi technician ke saath work order; machine 🔴 hone par supervisor ko WhatsApp alert.""",
        "ur": """**مسئلہ:** پاکستان کی ٹیکسٹائل، سیمنٹ، فارما اور فوڈ فیکٹریوں میں ہر گھنٹے کی اچانک خرابی لاکھوں روپے کا نقصان کرتی ہے؛ مرمت کا علم صرف چند سینئر ٹیکنیشنز کے پاس ہوتا ہے؛ مینوئل لمبی انگریزی پی ڈی ایف ہیں۔

**یہ سسٹم کیا کرتا ہے**
1. **خرابی سے پہلے بتاتا ہے** — وولٹیج، روٹیشن، پریشر، وائبریشن، ایرر لاگز اور مینٹیننس ہسٹری پر XGBoost ماڈل، ساتھ سیفٹی حدود۔ ہر مشین 🟢 / 🟡 / 🔴 وجہ کے ساتھ۔
2. **ٹیکنیشن کی رہنمائی** — انگریزی، اردو یا رومن اردو میں سوال (متن یا آواز)؛ جواب میں اصل مینوئلز سے مرمت کے مراحل اور صفحہ نمبر، اور مشین کی اپنی تاریخ۔
3. **کاغذی کارروائی خود** — ترجیح، مراحل اور درست ٹیکنیشن کے ساتھ ورک آرڈر؛ مشین 🔴 ہونے پر سپروائزر کو واٹس ایپ الرٹ۔"""},
    "spend": {"en": "LLM: Gemini (primary, capped at ${b:.2f}; used ${u:.3f}) → Groq (free fallback) → offline manual tables. Calls: Gemini {g}, Groq {q}.",
              "ru": "LLM: Gemini (pehla, hadd ${b:.2f}; kharch ${u:.3f}) → Groq (free backup) → offline manual tables. Calls: Gemini {g}, Groq {q}.",
              "ur": "LLM: Gemini (حد ${b:.2f}؛ خرچ ${u:.3f}) → Groq (مفت بیک اپ) → آف لائن مینوئل ٹیبلز۔ کالز: Gemini {g}، Groq {q}۔"},
}

PART_NAMES = {
    "comp1": {"en": "Electrical supply / motor winding", "ru": "Bijli ki supply / motor winding", "ur": "بجلی کی سپلائی / موٹر وائنڈنگ"},
    "comp2": {"en": "Rotor & bearings", "ru": "Rotor aur bearings", "ur": "روٹر اور بیئرنگ"},
    "comp3": {"en": "Pump seal / pressure system", "ru": "Pump seal / pressure system", "ur": "پمپ سیل / پریشر سسٹم"},
    "comp4": {"en": "Coupling & alignment", "ru": "Coupling aur alignment", "ur": "کپلنگ اور الائنمنٹ"},
}

EXAMPLES = {
    "en": ["Motor is overheating while running, what should I check?",
           "motor bohat garam ho rahi hai aur awaaz aa rahi hai",
           "Machine 17 pe phir se noise aa raha hai, pehle kya hua tha?",
           "The motor-protective circuit breaker trips as soon as I switch on",
           "Pump runs but gives very little water",
           "bearing mein grease kab dalni chahiye?"],
    "ru": ["motor bohat garam ho rahi hai aur awaaz aa rahi hai",
           "pump se pani kam aa raha hai",
           "Machine 17 pe phir se noise aa raha hai, pehle kya hua tha?",
           "bearing mein grease kab dalni chahiye?",
           "switch on karte hi breaker trip ho jata hai",
           "coupling badalne ke baad motor bohat hil rahi hai"],
    "ur": ["موٹر بہت گرم ہو رہی ہے اور آواز آ رہی ہے",
           "پمپ سے پانی کم آ رہا ہے",
           "مشین 17 میں پھر سے شور آ رہا ہے، پہلے کیا ہوا تھا؟",
           "بیئرنگ میں گریس کب ڈالنی چاہیے؟",
           "سوئچ آن کرتے ہی بریکر ٹرپ ہو جاتا ہے",
           "کپلنگ بدلنے کے بعد موٹر بہت ہل رہی ہے"],
}


def t(key: str, lang: str = "en", **kw) -> str:
    entry = S.get(key, {})
    text = entry.get(lang) or entry.get("en") or key
    return text.format(**kw) if kw else text


def part(comp: str, lang: str = "en") -> str:
    return PART_NAMES.get(comp, {}).get(lang) or PART_NAMES.get(comp, {}).get("en", comp)
