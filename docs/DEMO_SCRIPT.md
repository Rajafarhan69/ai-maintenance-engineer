# 3-minute demo video: script

Record your screen (Windows: **Win + Alt + R** with Xbox Game Bar, or OBS) with the live app open at
https://ai-maintenance-engineer-pk.streamlit.app (it opens the new interface). Speak slowly.
**[Brackets]** say what to do on screen. Total is about 2:55.

The order follows how judges mark: prediction (20), manual Q&A (20), Urdu/voice (10), automation (15),
ease of use (15), impact (10).

---

### 0:00 – 0:15 · The problem
**[Factory floor page. Don't click anything yet.]**

> "Pakistani factories lose lakhs of rupees for every hour a motor or pump breaks down. The repair
> know-how lives in one or two senior technicians' heads, and the manuals are long English PDFs. So we
> built an AI maintenance engineer. Meet Ustad."

**[Hover over Ustad at the bottom left of the menu.]**

### 0:15 – 0:50 · It predicts failures (prediction: 20 marks)
**[Point at the red beacons on the floor map, then at the "4 at risk" and "20.7h early warning" tiles.]**

> "This is the live factory floor: 100 machines in 5 bays. Every hour the AI scores each one: will it
> fail in the next 24 hours? Right now four machines glow red."

**[Click the red machine M15 on the map.]**

> "Machine 15. The AI says the coupling and alignment will fail, and it lights up that exact part. It
> also explains why in plain words: vibration is above the danger limit, up 36% in a day, and error 5
> appeared. Below is the machine's own repair history."

**[Scroll down and open "What really happened next".]**

> "And it really happened. On three months of data the model never saw, it caught all 171 failures,
> on average 20 hours before the breakdown."

### 0:50 – 1:35 · Ask in Urdu, by voice (Q&A: 20 marks + Urdu/voice: 10 marks)
**[Press "Ask AI how to fix" on the machine page. Then clear the box and click the example
"motor bohat garam ho rahi hai aur awaaz aa rahi hai". Press the arrow.]**

> "A technician can ask in Roman Urdu, Urdu or English. While Ustad reads the manuals... the answer
> comes back in Roman Urdu: a safety warning first, then the repair steps."

**[Point at the page chips and the "Sources" panel on the right. Click "Open manual page".]**

> "Every step cites the exact page of the real ABB motor manual, and the manual opens on that page.
> It only cites pages it actually read."

**[Go back. Click the mic, say in Urdu: "پمپ سے پانی کم آ رہا ہے", click the mic again, press the arrow.]**

> "Voice works too: I just spoke Urdu, and the answer comes back in Urdu from the Grundfos pump manual."

### 1:35 – 2:15 · Automation (15 marks) + live test
**[Open "Test new readings". Click "Vibration rising · machine 24". Press "Check these readings".]**

> "Judges can type their own sensor readings or drop in a CSV. Vibration on machine 24 climbs to 72.
> The AI turns it red at once, shows the danger line on the chart, and automatically writes a work order."

**[Click the green "Work order ... made for ..." bar.]**

> "Here's the ticket: priority P1, fix within 4 hours, assigned to the right mechanical technician
> based on trade and workload, with the repair steps from the manual."

**[Hold your phone up to the camera (or show it mirrored on screen) as the WhatsApp message arrives.]**

> "And the supervisor gets it on WhatsApp within seconds: machine, risk, likely part, why, and the work
> order. We chose WhatsApp because Telegram needs a VPN in Pakistan, and every supervisor already has
> WhatsApp."

**[Tick the first step, then press "Start work".]**

### 2:15 – 2:35 · Any language, any screen (ease of use: 15 marks)
**[Click "اردو" in the language box. Show the floor page right-to-left. Then click "English" again.]**

> "The whole site switches to Urdu or Roman Urdu with one click, and it works on a phone too."

### 2:35 – 2:55 · Accuracy and impact (10 marks)
**[Open "Accuracy".]**

> "On unseen months: 96.6% precision, 98.4% recall, and the right part named 96% of the time. One avoided
> breakdown pays for this many times over, it runs on free hosting at about one rupee per question,
> and every repair becomes knowledge the whole team can use. Thank you."

---

## Before you record
- **WhatsApp alert:** check the spare phone linked to Green-API is on and online (in
  console.green-api.com the instance says "authorized"). Then press "Send a test alert" on the Alerts
  page and check it arrives on your phone. Turn the phone's sound on.
- **Get alerts page:** open it on the laptop, scan the QR with your phone, tap "Join group", then press
  "Send a test alert": the message arrives in the Ustad Alerts group. In the video: scan → join → test
  alert arrives → Test new readings → "Vibration rising · machine 24" → the red alert arrives in the group.
- Each machine alerts at most once every 6 hours. If machine 24 already alerted today, the phone stays
  quiet: show the earlier message in WhatsApp and the "Delivered" row on the Alerts page instead.
- Open the live link 2 minutes early and click through every page once, so everything is warm.
- Use Chrome, zoom to 110%, and close other tabs. Allow the microphone when the browser asks.
- If the voice step fails on the day, skip it and say "voice works the same way".
- Keep it under 3:00. Trim the start and end in the Windows **Clipchamp** app.
