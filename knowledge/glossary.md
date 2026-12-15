# Glossary of game terms
Source: policechiefguides.com/glossary. Use these meanings when reading screens, chat and requests.

## Alliance terms
Alliance: player guild sharing tech, wars and events. Help (Alliance Assistance): members cut your build/research timers. Alliance Coins: Alliance Store currency. Alliance Flag: extends and links territory. Alliance HQ: claims territory. Ranks R1-R5: R5 leader, R4 officers with admin rights. Alliance Tech: shared research funded by donations (Contribution Points). Rally: several members' squads hit one target under a Rally Leader. Sheriff Points: from tasks and confiscation, converted weekly to Alliance Coins for high ranks. Stronghold Clash: seasonal event to take and hold Skull Gang strongholds. Verified Member List: lets ex-members rejoin with their rank.

## Buildings and what they do
Chief's Office: main building, its level is your account level and unlocks features. Armory: Ammo. Police Cell: Cash from detained criminals. Electrical Room: Electricity. Gas Station: Gas. Command Center: number of rallies and marches. Detective Division: turns Documents into Arrest Warrants, unlocks Intel Cases. Reception: citizen crime reports become Documents. Patrol Division: uses Arrest Warrants to bring in criminals, unlocks open-world patrol. Interrogation Room: produces Satisfaction (spent on Chief Orders). Press Office: issues Chief Orders (Emergency Deployment, Chief Speech). Dispatch Center: alliance help and reinforcements. Hospital: heals injured officers up to capacity. Recovery Center: treats critically wounded, recruits Reserve Officers, builds Loyalty. Research Center: technology. Hero Hall: recruit and train heroes. Guard/Biker/Marksman Academy: unlock higher troop tiers. K9 Tactical Center: K9 training. Motor Squad: patrols that gather Alloy. Parking Lot: patrol cars. Security Wall: has Durability and can station heroes. Suggestion Box: small diamond rewards.

## Resources and economy
Four primary resources: Ammo, Cash, Electricity, Gas. Alloy: from Motor Squad patrols, used for building parts and tech. Confiscation: gathering from map tiles, unlocked at Chief's Office Lv7. Protected Resources: amount kept safe in storage; anything above the cap can be looted. Safe Resources: protected form of each resource that cannot be seized. Offline Income: buildings keep producing while away, capped at about 12 hours, so collect at least every 12h. Satisfaction: from interrogation, spent on Chief Orders. Loyalty: makes Reserve Officers permanent. Construction Queue: one build slot to start; a Construction Contract temporarily opens a second. Speedups: 1 minute to 8 hours.

## Premium and shops (bot must not buy with real money)
Diamonds: premium currency bought with money or earned. Chief Emblems: premium currency that does not count toward recharge events. Chief's Supplies: diamond shop with random refresh. Night Market: rotating shop. Growth Fund, Monthly Pass (Auto-Deploy, auto rally-join), Battle Pass/Weekly Pass, VIP 1-12: all paid items, owner decides.

## Combat stats and troops
ATK damage dealt; DEF reduces damage taken; HP; Penetration cuts through enemy Defense; Lethality raw attack used against minions and troops; Crit; Load = carry capacity. Class triangle: Guard beats Marksman, Marksman beats Biker, Biker beats Guard. Guard: melee/defensive. Biker: fast attacker. Marksman: ranged damage. Troop tiers T1 Rookie to T10 Royal. Mass Training: faster per unit but costs more in total. Injured officers go to the Hospital; near-death (wounded) go to the Recovery Center; Reserve Officers appear when the hospital overflows. Repatriation: recall all squads.

## PvP and defense terms (bot does no PvP)
Burning: 30 minutes after losing a defense; the PD may then be relocated randomly. Wall Durability: if it reaches 0 the PD burns. Tactical Shield: blocks attacks and scouts for a time, then a cooldown. Scout Jammer: blocks scouting. Garrison/Stationing, Reinforcement, Scout, Teleport.

## Heroes and gear
Hero rarity: Rare (blue), Epic (purple), Legendary (gold). Hero EXP levels heroes to 80. Shards recruit heroes and raise stars. Patrol (RPG) skills are active and use Patrol Skill Books; Deployment (SLG) skills are passive world-map skills and use Deployment Skill Books. Talent Skill: squad-wide passive on some Legendaries. Combat vs Development heroes. Hero Equipment: 4 slots (Hat/Visor, Gloves, Armor, Boots), strengthen up to 100 depending on rarity. Specialized Forge: Legendary-only, Lv1-20, uses Hardened Steel. Exclusive Equipment: signature weapon for a Legendary hero. Recruitment banners have pity counters. Chief Equipment (6 slots, CO Lv22), Chief Badges (CO Lv25), Resonance = set bonus.

## Events (short)
Alliance Mobilization: seasonal alliance tasks with leagues. Alliance Training: real-time alliance battle for structures. Capitol War: control the state capitol. Chief Almighty: multi-phase progression event. Mafia Attack: wave PvE vs gangs. Lost Vault: safe-cracking puzzle using commendation medals. Vault Trap Operation: alliance boss raid. Wild West: rally the Sunset Killer to recruit a hero. Precinct Powerplay: alliance vs alliance over 3 lanes (Left/Middle/Right), flags, leagues Iron to Master, round-robin. Daily Tasks reset at server midnight.

## Map terms
Criminal: arrest target held in Police Cell for Cash. Crime Boss: strong map enemy with recommended power. Arrest Warrant: from Documents, needed for arrests. Facility: capturable structure (e.g. Cop Academy) that buffs its alliance. Skull Gang: faction defending strongholds (Ops Base, Prison). Resource Tile/Camp: gathering nodes. Territory and World/State Map. Power Grade: D to SS compared to players of your level.

## Analysis for the owner
- Offline income stops after about 12 hours, so the bot's collect_income routine must run at least twice a day even when idle.
- Anything above the storage protection cap can be looted. Spending surplus Cash/Ammo on upgrades or research before logging off keeps it safe, but the electricity 6M / gas 2M floors still apply.
- Monthly Pass auto rally-join and Auto-Deploy are paid; the bot must not buy them.
