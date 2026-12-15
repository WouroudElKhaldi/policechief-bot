# Game update changes that matter (changelog, June to Sept 2026)
keywords: changelog, patch, update, version, nerf, buff, changed, new event, warehouse popup, mail claim, daily chest, teleport, shield, k9 construction skill, academy training speed
source: https://www.policechiefguides.com/changelog (client v0.0.793 to v0.1.69, 2026-06-11 to 2026-09-24). Full summary: policechief-kb/raw/changelog_summary.md

## UI behaviour the bot must handle
- Warehouse popup blocks taps for about 1.8 seconds (v0.1.65; it was 0.1s in v0.1.45). Wait about 2 seconds after it opens before tapping. Automatic reward popups use a short delay.
- Mail: a mail with a jump link must have that link opened before its attached reward can be claimed (v0.1.1).
- Daily task milestone chests must be claimed by hand; they are not auto-claimed (v0.0.967).
- Arrest Rewards are pooled on a world-map screen for one-tap claiming and expire after 100 hours (limited rollout, v0.1.1).
- Events below your Chief's Office requirement show "Event starting soon" (v0.1.2).
- Hero level-up blocked by Chief's Office level shows an upgrade shortcut (v0.1.22).
- Shop opens on the first category with something new or claimable (v0.1.45).
- The Patrol shortcut appears when a test fight shows you can beat the next stage (v0.1.65).

## Map, march and safety rules
- PD teleport is blocked while any squad is out or an enemy squad is marching at you. Territory Teleporter must land in your own alliance territory (v0.1.45).
- Fog: hidden tiles cannot be attacked until scouted (v0.1.45).
- Shields cannot be used while supporting at Capitol, Cannon, Prison or alliance facilities, and reinforcing cancels your shield (v0.0.967). All shields show as one buff icon with the longest time (v0.1.65).
- Holding prisoners or being held slows construction, research, training and healing (v0.0.863).
- Scout/attack/rally limits use the Electro (Power-Core) effective level, not the raw Office level (v0.0.915).
- Tier 9 and 10 troops cannot be disbanded (v0.1.45).
- One reinforcement group per ally city (v0.0.967).

## Economy and speed facts
- K9 Construction Speed skill applies only to construction started within 5 minutes after using it (v0.0.984). Use the skill, then start the build at once.
- Every Academy (Guard, Biker, Marksman) adds to general Training Speed for all troop types (v0.1.13).
- Detective Division: with more than 15 files and File Cabinet Lv19+, one arrest takes 3 suspects instead of 1 (v0.0.984).
- Daily VIP login points capped at 500 on States 56+ (v0.0.930/946).
- Offline Income cap about 12h (glossary).
- Electro Core lets max PD buildings go past Lv30 up to Electro 45 (v0.0.848).
- Recruitment: Hikari, Dmitry, Sea-ah fragments 2.50% per pull, hero card 0.12%; Ammo filler 2.00%, speedups 1.33%, Hero EXP about 12.7% (v0.1.13).
- Legendary hero gear can be Empowered from Lv100 up to Lv200; enhancement stops one level below 120/140/160/180/200 (v0.0.967).
- Empowerment talents: Lv140 hero Health 7.5% (was 15%), Lv180 hero Attack and Defense 15% (was 7.5%) (v0.0.984).

## Event changes
- Hot Pursuit: first on State day 11, then day 31-37, then every 21 days (v0.0.930). Clearing all 50 stages pays an end reward; stopping early pays part (v0.1.1). Champion Trial rewards roughly doubled and paid as plunder-proof Safe packs, with Electro Core and Chief Eqpt Materials Chests; Hero EXP is the same at every difficulty, so the easy ones give the most EXP per effort (v0.1.2). March time to a fugitive is divided by 10, max 60 seconds (v0.1.22).
- Mafia Attack: tiers 11 to 21 on States older than 175 days; top wave about 25× the old top tier; solo resource rewards are now choose-one Resource Chests (v0.1.45).
- Chief Almighty: no longer starts automatically every 14 days; opened manually. One rotation's Day 1 top tier rose from 800,000 to 3,010,000 points (v0.1.1, v0.1.22). Starts 00:00 server time on the Monday after a State Showdown bye (v0.0.984).
- State Showdown: repeats every 28 days; battle phase 12 hours; no points for hitting cities more than 3 effective Office levels apart (v0.0.930-v0.0.984).
- State Prison Crime Boss diamond rewards cut tenfold: Assassin 100, Lord of the Streets 600 (limited rollout, v0.0.967).
- Coffee Run diamonds cut: level-up tiers 1,600-2,500 (was 5,000) (v0.0.984).
- Trick Shot (new, 3 days, 80 Normal + 10 Advanced stages) rewards reduced in v0.1.69; Advanced stages need the Normal stage cleared.
- Alliance Mobilization: Elite → Glory needs top 3 with ≥7,000 points; Glory drops only at ≤5,000 (v0.0.967). Task points raised 2-4× (v0.0.930).
- Prison Clash needs Chief's Office 7 (v0.1.22). PD Assessment opens at Office 19 (v0.0.967); formations reset weekly, and opening the All-Tower screen wipes saved formations if one needs more troops than you have (v0.0.984).
- Vault Trap Achievements pay on your best ever single-trap damage (v0.1.1).
- Marcus, Duke, Lexie obtainable after State day 112 (fragments from day 113), not in Recruitment; Duke silences (no skills or ultimate) with Contrabass Blast (v0.1.65).
- Hikari's basic attack buff applies to herself (v0.1.13).
- Joint Escort: re-roll cost rises only for diamond re-rolls (v0.0.967).
- Survey rewards: 500 diamonds each at PD 11 and 16 on States 129+ (v0.1.45).

## Analysis for the owner
- Bot timing: after opening the Warehouse, wait 2 seconds before the next tap, or taps are swallowed. The current screens.yaml has no wait there; add one when calibrating.
- claim_mail: mails with a "Go"/jump link must be opened first, otherwise Claim does nothing. claim_daily: tap each milestone chest.
- Use K9's construction-speed skill right before upgrade_chiefs_office starts, never long before.
- Hot Pursuit: pick a difficulty you can fully clear (50 stages), because partial clears pay less, and Hero EXP rewards do not grow with difficulty.
- The bot must recall marches before any teleport; it does no PvP and does not teleport on its own.
- These come from the site's own patch summary, not official notes; limited-rollout items may not apply to the owner's State.
