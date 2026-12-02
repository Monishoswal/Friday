# Friday AI — User Guide & Setup Instructions

Welcome to **Friday AI**, your desktop Dynamic Island assistant with voice control, window automation, Face Lock, and full remote control from Telegram (including a live finger-touch screen & trackpad on your phone).

---

## 1. First-Time Setup (API & Telegram Keys)

When you run the installer (or launch `Friday.exe` for the first time), the **Friday Setup Wizard** opens automatically:

1. **Groq API Key (Required)**
   - Go to [console.groq.com/keys](https://console.groq.com/keys) and create a free API key (starts with `gsk_...`).
   - Paste it into the Setup Wizard and click **Verify**.
2. **Telegram Bot Token (Required for Phone Control)**
   - Open Telegram, search for **@BotFather**, and send `/newbot`.
   - Follow the prompts to name your bot and copy the bot token (`123456789:ABC...`).
   - Paste it into the Setup Wizard and click **Verify** — you will see your bot's `@username` confirmed.
3. **Telegram User ID (Optional)**
   - Leave this blank to automatically pair Friday with the **first person** who sends `/start` to your bot, or enter your numeric Telegram ID from `@userinfobot`.
4. Click **Save & Complete Setup**.

> **Note on Windows SmartScreen:** If Windows shows *"Windows protected your PC"* when opening the downloaded `.exe`, click **More info → Run anyway**.

---

## 2. Using Friday on Your PC

- **Dynamic Island Notch:** Sits at the top-center of your screen. Click/hover to open the prompt bar or quick controls.
- **Hotkeys:**
  - `Ctrl + Shift + Space` — Open prompt bar / voice input
  - `Ctrl + Shift + H` — Hide / Show the Dynamic Island notch
- **Voice & Natural Commands:**
  - *"Open Chrome"*, *"Close Camera"*, *"Minimize my screen"*, *"Maximize VS Code"*
  - *"Play Blinding Lights"*, *"Pause music"*, *"Set volume to 50"*
  - *"Take a screenshot"*, *"Read my screen"*, *"Start a 25 minute timer"*
- **Settings & Face Lock:** Open **Friday Settings** (from the notch or Start Menu) to enroll Face Lock, adjust voice volume, toggle permissions, or update keys anytime.

---

## 3. Controlling Your PC from Telegram

Open your Telegram bot and send **`/menu`** for the 1-tap button dashboard, or **`/help`** for the full command list.

### Most Useful Telegram Commands

| Category | Commands |
|---|---|
| **Live Phone Screen & Mouse** | `/stream` (live desktop + finger-touch control, `🔍 1x/2x/3x` zoom, `⛶ Full` screen, Click/2x/Right/Drag buttons), `/mouse`, `/vscreen`, `/mouse pad` |
| **Apps & Windows** | `/launch`, `/launch <app>`, `close <app>`, `/closeall`, `/minimize [app\|all]`, `/maximize [app]`, `/restore`, `/layout coding\|tile\|focus`, `/hide`, `/show` |
| **Screen & Vision** | `/screen` (screenshot), `/vision [question]` (AI reads screen), `/readscreen` (OCR text), `/click <button>`, `/scroll [up\|down]` |
| **Music & Media** | `/music`, `/exitmusic`, `/play <song>`, `/pause`, `/resume`, `/next`, `/prev` |
| **PC Power & Audio** | `/battery`, `/battery_protect [on\|off]`, `/volume [0-100]`, `/mute`, `/unmute`, `/voicevol [0-100]`, `/lock`, `/sleep`, `/status` |
| **Files & Clipboard** | `/find <name>`, `/findin <text>`, `/get <name>`, `/inbox`, `/clip`, `/setclip <text>`, `/type <text>`, `/note <text>` |
| **Contacts & GPS** | `/savecontact <name> <phone>`, `/contacts`, `/whatsapp <name> <msg>`, `/location`, `/near <place>` *(or share Telegram Live Location)* |
| **Routines & Maintenance** | `/routines`, `/timer <25m>`, `/tasks`, `/diag`, `/stop`, `/cache`, `/clearcache` |
| **Security** | `/setpin <pin>`, `/changepin <old> <new>`, `/lockbot`, `/facestatus`, `/permissions`, `/audit` |

---

## 4. Tips for Live Screen on Your Phone (`/stream`)

- **Works Anywhere:** Friday automatically starts a secure **Cloudflare HTTPS link** so `/stream` works even on college/public Wi-Fi or mobile data.
- **If a link says "Site can't be reached":** Wait 10–15 seconds and refresh, enable Private DNS (`dns.google` or `one.one.one.one`) on your phone, or tap **In-Telegram Virtual Screen** inside Telegram.
- **Lowest Latency (0ms):** Connect your PC to your phone's **Mobile Hotspot** or home Wi-Fi and open the **Local Wi-Fi Link** shown in `/stream`.
