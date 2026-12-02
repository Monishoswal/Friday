# Owner Manual Verification Checklist (`AUDIT/10_owner_manual_checklist.md`)

Complete these physical-world checks on your laptop and phone, and note PASS / FAIL + observations next to each item.

- [ ] **1. Quiet-Room Voice Commands (20 commands):** Speak 20 normal commands in a quiet room. Note any missed first words or wrong actions. *(Result: ____)*
- [ ] **2. Noisy-Room Voice Commands (20 commands):** Speak 20 commands with fan noise or background music playing. Note which failed. *(Result: ____)*
- [ ] **3. Wake Word Distance (1 m & 3 m):** Say the wake word at 1 meter and 3 meters. Note whether the Dynamic Island turns to `LISTENING` within ~300 ms and whether false triggers occur. *(Result: ____)*
- [ ] **4. Barge-In / Interruption:** Interrupt Friday mid-sentence by speaking or saying `"stop"`. Note if Friday stops cleanly without self-triggering. *(Result: ____)*
- [ ] **5. 5-Minute Free Conversation:** Chat naturally with Friday for 5 minutes. Note any robotic pauses, repeated canned lines, or forgotten context. *(Result: ____)*
- [ ] **6. Multi-Monitor & Windows Scaling:** Move Friday onto a second monitor and test Windows display scaling (`100%`, `125%`, `150%`). Note any clipped text, off-center notch, or flicker. *(Result: ____)*
- [ ] **7. Telegram Phone Control (Wi-Fi & Mobile Data):** Test `/screen`, `/battery`, `/volume`, `/get <file>`, `/location`, and `/stream` on both Wi-Fi and mobile data. Note latency and any failures. *(Result: ____)*
- [ ] **8. Charger Unplug at 94% & 95%:** With battery protection enabled, plug/unplug at `94%` and `95%`. Verify alert behavior matches expectations. *(Result: ____)*
- [ ] **9. Lid Close / Sleep & Reopen:** Close the laptop lid, wait 30 seconds, reopen, and verify Friday recovers voice + Telegram without freezing. *(Result: ____)*
- [ ] **10. Overnight Idle Soak:** Leave Friday running overnight; in Task Manager / `Cache/` check morning RAM (`MB`), CPU (`%`), and disk growth. *(Result: ____)*
- [ ] **11. Fresh PC / Clean Account Install:** Run `Friday-Setup-Web.exe` or `Friday-Setup-Offline.exe` on a clean Windows user account or second PC and complete the Setup Wizard. *(Result: ____)*
