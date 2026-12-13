# 3-minute demo video: script

Record your screen (Windows: **Win + Alt + R** with Xbox Game Bar, or OBS) with the live app open at
https://ai-maintenance-engineer-pk.streamlit.app. Speak slowly. The **[brackets]** say what to show on screen.
Total is about 2:50.

---

### 0:00 – 0:20 · Problem
**[Sidebar visible, Fleet dashboard open]**

> "Pakistan's textile, cement and food factories lose lakhs of rupees for every hour a motor or pump
> breaks down. Repair knowledge lives in one or two senior technicians' heads, and the manuals are
> 300-page English PDFs that nobody on the floor reads. We built an AI Maintenance Engineer that fixes
> all three problems."

### 0:20 – 0:55 · Predicts failures
**[Point at the tiles: 4 red machines. Pick Machine 15 in the "Inspect machine" box.]**

> "Every one of 100 machines is scored every hour: will it fail in the next 24 hours? At this moment
> 4 machines are red. Machine 15 has a 100% risk, and the likely part is the coupling and alignment.
> And it explains *why*: vibration is up 36% in the last 24 hours, and error 5 appeared. Here is
> its repair history."

**[Open "Did the prediction come true?"]**

> "And this really happened. Machine 15 failed the next morning. On three months of data the model
> never saw, it caught all 171 failures, on average 20 hours in advance."

### 0:55 – 1:35 · Urdu technician assistant
**[Go to "Ask the AI engineer". Click the example "motor bohat garam ho rahi hai aur awaaz aa rahi hai". Click "Get repair steps".]**

> "A technician can ask in Roman Urdu, Urdu or English, by typing or by voice. 'Motor bohat garam ho
> rahi hai aur awaaz aa rahi hai.' The answer comes back in Roman Urdu: step-by-step repairs, a safety
> warning, and the exact page of the ABB motor manual, page 20."

**[Optional: click the mic, say "پمپ سے پانی کم آ رہا ہے", show the Urdu answer citing Grundfos p.35.]**

> "If I ask about machine 17, it also checks the repair history: comp2 bearings were replaced here before."

### 1:35 – 2:15 · Live test + automation
**[Go to "Test new sensor data". Choose "Vibration rising — coupling/alignment (machine 24)". Click Predict.]**

> "Judges can type any new sensor readings. Vibration on machine 24 jumps to 72. The machine turns red
> instantly, and the system automatically creates a work order: priority P1, fix within 4 hours, the
> repair steps from the manual, and the right mechanical technician based on current workload. It also
> sends the supervisor a Telegram alert."

**[Show the Telegram message on your phone if available. Then open "Work orders".]**

### 2:15 – 2:40 · Accuracy
**[Open "Accuracy report".]**

> "Here's our accuracy report on unseen test months: precision 96.6%, recall 98.4%, F1 0.975, and the
> right failing part identified 96% of the time."

### 2:40 – 2:50 · Impact
> "One avoided breakdown pays for this system many times over. Technicians get answers in their own
> language, and every repair becomes searchable company knowledge. It runs on free tools at about
> one rupee per question. Thank you!"

---

## Tips
- Before recording, open each page once so it's warmed up (the first question loads the search model).
- Zoom the browser to 110–125% so the text is readable in the video.
- Keep the video under 3:00. Trim the start and end in the Windows **Clipchamp** app.
