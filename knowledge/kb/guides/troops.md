# Troop Training and Promotion
keywords: troops, train, training, promote, promotion, tier, T1, T5, T7, T8, T9, T10, fearless, guard, biker, marksman, division, academy, hospital, wounded, heal, deployment cap, march capacity, troop training event, speedups
source: https://www.policechiefguides.com/guides/troops (v1.1.1)

## Counter triangle and troop skills
| Troop | Role | Strong vs | Weak vs | Skill T1+ | Skill T7+ |
|---|---|---|---|---|---|
| Guard | high defence/HP | Biker | Marksman | +10% dmg vs Bikers | +10% defence vs Bikers |
| Biker | penetration | Marksman | Guard | +10% dmg vs Marksmen | 20% chance to skip Guards and hit Marksmen |
| Marksman | high attack, fragile | Guard | Biker | +10% dmg vs Guards | 10% chance to strike twice |

## Tiers (same for every type; unlocked by the division building level)
| Tier | Name | Building Lv | Power each | Load each | Train time |
|---|---|---|---|---|---|
| T1 | Rookie | 1 | 3 | 108 | 12 s |
| T2 | Junior | 4 | 4 | 124 | 17 s |
| T3 | Senior | 7 | 6 | 142 | 24 s |
| T4 | Veteran | 11 | 9 | 164 | 32 s |
| T5 | Resolute | 13 | 13 | 188 | 44 s |
| T6 | Heroic | 16 | 20 | 217 | 1:00 |
| T7 | Fearless | 19 | 28 | 249 | 1:23 |
| T8 | Elite | 22 | 38 | 287 | 1:53 |
| T9 | Honored | 26 | 50 | 330 | 2:11 |
| T10 | Royal | 30 | 66 | 379 | 2:32 |
Guards lean on ammo, Marksmen on cash, all need gas AND electricity.

## Costs per troop (T10)
| Troop | Ammo | Cash | Electricity | Gas |
|---|---|---|---|---|
| Guard | 2,788 | 2,091 | 488 | 101 |
| Biker | 2,440 | 2,301 | 474 | 109 |
| Marksman | 1,743 | 2,579 | 433 | 140 |
Promotion to T10 (Guard): from T1 481 elec / 99 gas / 2:20; T5 461 / 95 / 1:48; T7 439 / 90 / 1:09; T8 390 / 80 / 0:39; T9 244 / 50 / 0:21.
Healing a wounded T10 Guard: 279 ammo, 209 cash, 49 elec, 10 gas, 15 s (≈10% of training).

## Promotion rules
- Unlocks at division building Lv13. Promotes owned troops only to your CURRENT highest tier; you pay the cost and time difference. Total cost to reach a tier is identical by training or promoting ("promotion is cheaper" is an illusion). Never train low tiers just to promote later.
- Deployment cap = march capacity × number of march queues. Troops above cap → promote (density). At or below cap → train fresh (size).
- Power per second toward T10: fresh 0.434; T1→T10 +3.7%; T5→T10 +13%; T7→T10 +27%; T8→T10 +65%; T9→T10 +76%. Toward T8: T5→T8 +8%, T7→T8 −1%.
- One capacity buff processes more troops when promoting (batch ×1.09 from T1 up to ×7.24 from T9).
- Order: promote T1-T5 first (dead weight), then T6-T7, then T8, keep T9→T10 for Troop Training events with speed-ups.
- Training events score promotions by power GAINED (T9→T10 = 16, not 66).
- Hospital overflow goes to the Recovery Center; avoid filling the Hospital.

## Analysis for the owner (max tier T7 Fearless)
- Per-troop scarce cost scales with tier: T7 ≈ 28/66 of T10 power; expect roughly 200 electricity and 40-60 gas per T7 troop (estimate scaled from T10, verify in game). 10,000 T7 troops ≈ 2M electricity: training is a major electricity sink, so batch size must respect the floor (6M elec / 2M gas).
- Biggest free power gain right now: promote leftover T1-T6 to T7 (most power per troop, already-paid lower tiers).
- Biggest structural upgrade: division building Lv22 unlocks T8 (power 38 vs 28 = +36% per troop). Once T8 unlocks, T7→T8 promotion is roughly neutral per second; only do it if above the deployment cap.
- Guide's own inconsistencies: its "9.5 hours" example math doesn't add up and "1-15% advantage" contradicts its own +27/+65% table; the tier tables themselves are internally consistent.
