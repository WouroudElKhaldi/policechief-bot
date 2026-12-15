# Chief Orders (Press Office buffs, Satisfaction)
keywords: chief orders, press office, satisfaction, emergency deployment, advance preparations, chief speech, rapid construction, supply coordination, quick response, pd time, public safety, interrogation, interrogation room, police cell, reception, detective, wages
source: https://www.policechiefguides.com/guides/chief-orders (v1.0.1; ED-vs-SC math and rotation strategy are Members Only)

## The six orders (Press Office unlocks at Chief's Office Lv6)
| Order | Effect | Satisfaction | Real duration | Cooldown | Unlock |
|---|---|---|---|---|---|
| Emergency Deployment | production time −60% (output ×2.5) | 50,000 | 24 min | 8 h | always |
| Advance Preparations | instantly 5 PD-days of resources (~1 real hour of production) | 50,000 | instant | 24 h | Public Safety ≥ 40 |
| Chief Speech | citizen reports +200% (3× input) | 150,000 | 12 min | 4 h | Public Safety ≥ 60 |
| Rapid Construction | building/upgrade time −20% | 800,000 | 5 min (real time) | 24 h | Public Safety ≥ 80 |
| Supply Coordination | production amount +100% (×2) | 150,000 | 12 min | 12 h | always |
| Quick Response | police processing +200% (~3× faster pipeline) | 50,000 | 12 min | 24 h | always |
ED, QR and SC raise NPC wages +30% while active (8-20 cash/day: ignore).
PD time runs 120× real time: 1 PD-day = 12 real minutes. Cooldowns are real time.

## Satisfaction
Only source: interrogating convicted suspects, flat 200 each. No cap: bank it. Income grows with throughput (higher Chief's Office spawns more citizens; more/upgraded cells and interrogation rooms; Chief Speech + Quick Response windows).
Pipeline: citizen report at Reception → Detective → Patrol/Garage arrest → Interrogation (+200 satisfaction) → Police Cell (cash). If a later stage can't keep up, extra reports are dropped; if Reception is slow, citizens leave.
Public Safety (0-100, capped) is a different stat that gates unlocks: raised by missions, hiring staff, arresting Intel Case criminals.

## Priorities
1. Emergency Deployment on every 8 h cooldown (best ratio: ×2.5 for 50K). 2. Advance Preparations every 24 h. 3. Chief Speech + Quick Response together (200K) is the best satisfaction+cash burst, but only after cells/interrogators/detectives are scaled. 4. Bank 800K for Rapid Construction and fire it right before starting a big upgrade (e.g. Chief's Office); it lasts only 5 real minutes, so the upgrade must START inside the window. 5. Ignore the wage penalty.

## Analysis for the owner
- Emergency Deployment boosts gas and electricity production ×2.5 for 24 min, so it's the bot's best gas/electricity lever: fire every 8 h (routine `emergency_deployment`). Advance Preparations every 24 h (`advance_preparations`).
- Don't fire Emergency Deployment and Supply Coordination together hoping to stack unless verified; the site's comparison is paywalled. Default: ED first; SC when satisfaction is spare.
- Rapid Construction: only worth it when the -20% applies to a long upgrade the bot is about to start; check satisfaction ≥ 800K.
