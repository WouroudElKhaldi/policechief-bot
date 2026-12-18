# Precinct Control: Police Chief bot

Plays **Police Chief** (`com.slg.policewar`) on your Android phone. It sees the screen with OCR,
thinks with DeepSeek, taps through ADB, and every move passes hard safety guards.
You control it from a web dashboard (FastAPI) on your PC or your phone's browser.

> ⚠️ Automating the game breaks most games' terms of service and can get an account banned.
> The bot plays with human-like timing and rest breaks to lower the risk, but it can't remove it.

## Screenshots

Dry run, with sample numbers and no phone attached.

<p align="center">
  <img src="docs/screenshots/control-laptop.webp" width="74%" alt="The control page on a laptop" />
  <img src="docs/screenshots/control-phone.webp" width="22%" alt="The control page on a phone" />
</p>

---

## What protects you

| Layer | What it does |
|---|---|
| **Real money: locked** | Before every tap the bot reads the screen. A price (`$4.99`, `USD`, `LBP`…) or Google Play text means it backs out. A tap on a price button is refused. If the Google Play payment sheet ever opens, it presses Back, **stops autopilot**, and asks you to check. This can't be turned off, not even from the dashboard. |
| **Gems: 1,000/day** | Counted on disk, so a restart doesn't reset it. Any gem spend waits for your **Approve**. If gems disappear without the bot expecting it, gem spending locks for the day and the bot stops. |
| **Electricity & gas** | Floors (never below 6M electricity / 2M gas), a daily share (15% of the morning balance), and a list of what they may be spent on. If the bot can't read a number, it refuses to spend that resource. |
| **Fight caps** | Criminals up to Lv19, bosses up to Lv3. The AI can't go above. You can, after confirming. |
| **Calibration** | In LIVE mode it refuses to tap any button you haven't calibrated. |
| **Dry-run by default** | It shows what it *would* do without tapping, until you switch to LIVE. |
| **Kill switch** | Ctrl+C, the **Off** button, or create an empty file named `STOP` in this folder. |

**Do this first, it's the lock no bug can get past:** Play Store → profile → Settings →
Authentication → *Require authentication for purchases* → **For all purchases from Google Play on this device**.

---

## Setup (once, about 20 minutes)

1. **Python 3.11+**: https://python.org (on Windows, tick "Add to PATH").
2. **ADB**: download *SDK Platform-Tools* from https://developer.android.com/tools/releases/platform-tools,
   unzip it, and add the folder to PATH.
3. **Phone**: Settings → About phone → tap *Build number* 7 times. Then Developer options →
   **USB debugging ON** (on Xiaomi also turn on *USB debugging (Security settings)*). Plug in the phone and accept the prompt.
   `adb devices` should show your phone.
4. **Install**
   ```bash
   cd policechief-bot
   pip install -r requirements.txt
   ```
5. **Keys** (Windows, then open a new terminal):
   ```bat
   setx DEEPSEEK_API_KEY "sk-..."
   setx BOT_DASHBOARD_PASSWORD "pick-a-long-password"
   ```
   (Mac/Linux: `export DEEPSEEK_API_KEY=sk-...` in your shell profile.)
6. **Check**: `python main.py --check`

## Calibrate (teach it your screen)

The coordinates in `config/screens.yaml` are placeholders. Open the game and run:

```bash
python -m tools.calibrate click
```
A screenshot window opens:
- **Click** a button and type its name in the terminal (e.g. `open_mail`, `resource_tab.gas`, `squad_slot.1`).
- **Drag** a box around each resource number at the top bar: `resource_regions.cash`, `…ammo`,
  `…electricity`, `…gas`, `…gems`. Drag the chat area as `chat_region`.
- Navigate on the phone, press **r** to refresh, and continue. **q** quits.

Helpers:
```bash
python -m tools.calibrate missing      # what's left
python -m tools.calibrate ocr          # every text the bot sees (to fill screen_signatures)
python -m tools.calibrate tap open_mail
```
Mark store, pack and offer buttons as cost **DANGER** so they can never be tapped.

### PD survey pages
The bot reads your account by opening these pages, so calibrate each button once (on the screen
where you'd tap it): `open_chief_profile`, `open_chiefs_office`, `open_queues`,
`open_resource_details`, `open_heroes`, `open_hero_bootcamp`, `open_troops`, `open_sapphire_bay`,
`open_alliance`, `alliance_members_tab`. A page that isn't calibrated is skipped, never guessed.
Pages are listed under `survey:` in `config/screens.yaml`. Each one says which buttons open it, how
often to scroll and how many BACKs return to the PD. Survey buttons must be cost `none`, so the survey
can never buy or upgrade anything.

## Run

```bash
python main.py
```
Open **http://localhost:8765** on the PC. On your phone (same Wi-Fi), open `http://<your-PC-IP>:8765`
(find the IP with `ipconfig`). Add it to your home screen and it works like an app.

While the bot plays, the phone's screen belongs to the bot. Charge it and leave it alone.

---

## The dashboard

- **Control**: Autopilot **Off / Ask me / Auto**, live resources and gems used, the request box,
  quick buttons, items waiting for your approval, and the live feed.
  - *Off*: it only does what you send.
  - *Ask me*: free chores run alone; every AI move waits for Approve.
  - *Auto*: plays alone (gem spends and over-cap fights still ask).
- **Tell the bot**: type anything, e.g. *"go confiscate a level 4 ammo"*,
  *"promote my bikers"*, *"hit a level 19 criminal with squad 2"*. DeepSeek turns it into exact
  routines. Simple requests work even without DeepSeek.
- **Chat**: reads alliance chat from the screen. Posts only what you type, after you confirm.
- **My PD**: facts about your account, the **latest PD survey**, standing orders (your own rules in
  plain English) and quick notes. DeepSeek reads all of it every time.
- **PD survey** (LIVE mode, Ask/Auto): first thing after the bot starts or goes LIVE, and then
  1-2 times a day at random moments inside active hours. It opens your profile, Chief's Office,
  queues, resources, heroes, Hero Bootcamp, troops, Sapphire Bay and alliance, then reads them with
  OCR. DeepSeek turns the text into a fact sheet (raw text when offline). Results are saved in
  `data/survey/`. Use **🔎 Survey my PD now** or type "survey my PD" to run it any time.
- **Inbox**: questions the bot asks you. Answers are remembered.
- **Settings**: every limit and chore, changed live. Real money stays 🔒.

Quick buttons live in `config/quick_requests.yaml`. Add your own, either as an exact routine
or as a sentence for DeepSeek.

## Going LIVE: checklist

1. ✅ Play Store purchase authentication set to *all purchases*
2. ✅ `python main.py --check` all green
3. ✅ `python -m tools.calibrate missing` → at least the buttons your routines use
4. ✅ Try each quick button in dry-run and read the feed
5. Settings → untick **Dry-run** → try one quick button and watch the phone
6. Autopilot **Ask me** for a day, then **Auto**

## Files

```
main.py                    start here
config/settings.yaml       limits, chores, timing (dashboard overrides → data/overrides.json)
config/screens.yaml        buttons, regions, routines (your calibration → data/calibration.yaml)
config/quick_requests.yaml dashboard quick buttons
knowledge/*.md             what DeepSeek knows about the game: edit freely
data/profile.json          your PD facts & orders (edited from the dashboard)
bot/guards.py              money / gem / resource guards
bot/rules.py               chores + action review
bot/brain.py               DeepSeek planner + request translator (+ offline parser)
bot/executor.py            routines → guarded taps
bot/engine.py              the main loop
dashboard/                 web UI
tests/                     61 tests (python -m pytest)
```

### Adding a new routine
1. Calibrate the buttons it needs.
2. Add it under `routines:` in `config/screens.yaml` (steps, params, purpose).
3. It appears automatically in DeepSeek's menu and in the dashboard.
