# Wild West (Sunset Killer rallies, Rix fragments)
keywords: wild west, sunset killer, spurs, spur, leather pouch, rix, ranger rix, rix fragments, rally, initiate rally, join rally, criminal, criminals, energy
source: https://www.policechiefguides.com/guides/wild_west (v1.1; "Advanced Strategy" is Members Only)

## Overview
5-day recurring event (first opens 3 days after server launch; visible 1 day before). The ONLY way to get Ranger Rix (Epic Marksman: −20% energy use, +100% dispatch speed). Needs an alliance.

## Loop
1. Kill ANY criminal on the world map during the event: 50% chance of a Spur, separate 50% chance of a Leather Pouch (base resources). ~20 kills ≈ 10 Spurs.
2. Spend 1 Spur (event page or inventory) to spawn a Sunset Killer near your PD (one alive at a time; recommended power ~8,100; it never despawns; allies may kill it). Error "Not enough empty space near your PD" = clear space around the PD.
3. Start a rally for 25 Energy, or join allies' rallies free.
4. Collect 10 Rix fragments to recruit; ~325 total for 5★ (unlocks Exchange: 1 Spur = 1 Leather Pouch).

## Rewards per win
| | Initiator | Joiner (first 50 joins/day, per player) |
|---|---|---|
| Rix fragments | 2-4 guaranteed (avg 3) | 50% chance of 1 |
| 1-min speed-ups | 10 or 20 | 1 or 2 |
| Hero EXP | 5,000 | 1,000 |
| Ammo / Cash | 150,000 each | 15,000 each |
| Electricity | 30,000 | 3,000 |
| Gas | 7,500 | 750 |
Milestone: initiate and win 10 rallies → +10 Rix fragments (joins don't count). Realistic run: ~30 (initiated) + 10 (milestone) + up to ~125 (joins) ≈ 165 fragments; 5★ takes about two runs.

## Strategy
Before: stock ≥250 energy (10 rallies × 25), heal and finish training, be in an active alliance. Days 1-3: hunt criminals for Spurs, start rallies early. Every day: join up to 50 rallies (reset 00:00 server). Last day: spend all Spurs. Don't summon and walk away (allies may kill it, wasting your rewards).

## Analysis for the owner
- During Wild West, criminal hunting gains extra value (Spurs + Leather Pouches with gas/electricity). The bot's attack_criminal routine at the owner's safe level (≤19) is exactly the right farm; energy should be split between criminal kills (Spurs) and 25-energy rallies.
- Sunset Killer (~8,100 recommended power) is weak; owner can initiate easily. The bot has no rally routine; the owner initiates.
- Site inconsistency: says Spurs persist after the event in one place and are lost in another; spend them before the end to be safe.
