# Reborn City: design document

A roguelike forked from knarrsilq (Sil-Q on modern Angband code). You dig down
through the destruction layers of a Mesopotamian city that never dies forever,
from its most recent fall towards its founding.

**Status:** design only. No game code has been written for it yet.

## How to read this document

- **[Agreed]**: the owner has accepted it. Don't change it without asking.
- **[Proposed]**: a suggestion or starting number the owner hasn't specifically
  confirmed. Treat as a default and expect playtesting to change it.

A tag on a heading covers the section unless an item is tagged otherwise.

### The sealed ending

The ending is in `docs/design/SEALED-ENDING.b64`. The owner wants to discover it
by playing. Anyone working on this project, including Claude instances, must:

- never describe, hint at or quote it to the owner, even to ask a question;
- never mention its contents in commit messages, pull requests, branch names,
  visible code comments, test names, logs or this document;
- read it (`base64 -d`) before working on the history generator, the deepest
  layers or the end of the game, without printing it where the owner will see it.

## 1. Guiding principles [Agreed]

1. **Correlation.** Almost nothing is independently random. What you find in a
   layer follows from that city's root facts, its gods and its fall.
2. **Theme.** Practical archaeology and theology in the ancient Near East, drawing
   on Egypt through Mesopotamia and just barely to Greece and India, before 200 BC.
3. **Perceptibility.** If the player can't perceive a fact, don't generate it.
   Aim for four to six facts learned per layer.
4. **Invented peoples and gods.** No real deities and no directly copied culture.

**Avoid:** gold pieces, generic undead, European dragons, good/evil altars,
Gothic anything, and room-and-corridor dungeons.

## 2. Shape of a run [Agreed]

- About 15 layers. Layer 1 is the most recent city and the last is the founding.
- No backtracking: the stair leads only to the next, older layer.
- The player is a living person from the present City.
- Three bonus levels per run (section 12).
- The past cannot be saved. A disaster's agent can be beaten back for a while,
  never stopped. You can loot what is about to be lost.

## 3. History: generated forwards, played backwards [Agreed]

The whole history is simulated at character creation, from founding to present.
The player digs through it in reverse and so meets effects before causes:

- a scarred idol is explained two layers later, when you see who scarred it;
- walls contain reused blocks from the city beneath;
- king lists and inscriptions warn of layers still to come;
- a feared demon proves to be an older city's beloved god, demoted by conquerors.

**Technology runs backwards** with depth: iron to bronze to copper to stone;
alphabet to cuneiform to clay tokens to no writing; coins to weighed silver to
barley and shells. Real coinage appears only around 600 BC, so coin types and
metal purity belong to the upper layers. Dark ages may break the trend.
**Power still rises** with depth, because older things are closer to the gods.

## 4. Generating a civilization [Agreed]

### 4.1 Root facts

Roll about eight, then derive the rest from them:

| Root fact | Drives, for example |
|---|---|
| Water | Canals, flood risk, river or rain gods |
| Livelihood | Goods, animals, buildings, specialties |
| Who rules | Palace or temple, guards, succession risk |
| Openness to foreigners | Foreigner share, suspicion, trade goods |
| Attitude to death | How the population is preserved, tombs, taboos |
| Writing | Script, and tablets or monuments |
| Wealth | Coinage or trade medium, loot, invasion risk |
| Militarism | Equipment, guard quality, war gods |

### 4.2 Rules

- Every major fact shows in at least three ways, at least one affecting play.
- Every city has one anomaly that breaks its pattern, and the anomaly has a reason.
- Every derived fact records **why** it was chosen. The chronicle prints this.

### 4.3 What is derived

- Organization and specialties.
- How people persist in memory: corpses, mummies, specters, skeletons or
  near-harmless images.
- Equipment, items and architectural themes.
- The city's name in its heyday.
- Coinage or other trade medium, with metals and purities.
- Animals and monsters.
- Foreigners: their share, and their own culture by a simpler form of these rules.
- The pantheon: structure, sacred creatures, and priests who wield some of their
  god's generated powers.

### 4.4 Worked example

A canal city ruled by its temple, which fears the dead. So: sealed clay coffins,
clerk-priests, barley money, an irrigation god. Its fields salt up, famine follows,
and the priests are blamed and killed. You arrive in white, crusted streets. The
irrigation god's shrine is smashed, and the granary is the best-guarded building
in the Heyday.

## 5. Disasters [Agreed]

Likelihood follows the culture, though some disasters keep a steady medium-low
chance wherever they are possible. A city's own facts may make a disaster
impossible there. Causes may chain: drought, then revolt, then invasion.

| Disaster | How it plays | More likely with |
|---|---|---|
| Flood | Surges; mudbrick dissolves | River cities |
| Fire | Spreads by material; smoke | Timber, bitumen, oil |
| Invasion | Organized squads, looted shrines | Wealth, weak army |
| Civil war | Factions fight each other | Contested succession |
| Famine or salt | Faster hunger, desperate crowds | Irrigation, crowding |
| Plague | Contagion; avoid crowds | Trade, density |
| Divine wrath | That god's powers as hazards | A mighty, slighted god |
| Great beast | One hunter you can't fight early | Monstrous pantheon |
| Abandonment | Almost nothing moves; silence | Shifted river or trade |

Each disaster decides its effect on the pantheon (7.7), creatures, architecture,
and lingering conditions such as hunger rate or surging water.

## 6. Layout of a layer [Agreed]

The change from ruin to order is **spatial**. You walk from one to the other.

| Zone | Play |
|---|---|
| The Fall | Survival and routing amid the disaster |
| The Waning | Looting, clues, first signs of the city's specialties |
| The Heyday | Stealth and trespass: guards, shades of merchants, shrines, secrets, the stair |

Layouts use streets, courtyard houses, canals, archives and ziggurats. Materials
matter: mudbrick can be dug and dissolves, bitumen burns, stone is rare on the plain.

### 6.1 The advancing disaster

It replaces Sil's depth clock. It moves forward in **announced stages, district by
district**, not by simulating the whole map at once. Stay long enough and it reaches
the Heyday: guards leave their posts, laws lapse, shrines begin to fail. Waiting is
therefore a real strategy, paid for in destroyed loot and a dangerous route to the stair.

### 6.2 Laws

Three laws hold everywhere and are always known:

1. Don't be seen stealing.
2. Don't be seen attacking anyone.
3. Don't enter guarded places.

Each city adds **local laws** drawn from its culture and gods, such as no iron in the
temple quarter, no lamps after the evening horn, or no touching the dead.

| Culture | Expected local laws |
|---|---|
| Loose trading ports, weak rulers | 1 |
| Most cities | 2 |
| Strict temple-states, heavy bureaucracies | 3 |

About one layer in four has one more or one fewer than expected (minimum 0, maximum 4).

- A breach matters only if witnessed, unless a god enforces that law.
- The first local offence brings a warning, which teaches the law.
- Once a law is known, the game asks before you break it.

### 6.3 Being a stranger

A nearly bloodless crossing of the Heyday is possible but difficult. Suspicion has
three levels: **noticed, questioned, hunted**. [Proposed: levels] The city decides what
each means and who enforces it: soldiers, informers, a mob or the god. A port barely
notices foreigners; a closed temple-state questions them on sight.

## 7. Gods [Agreed]

The most important system in the game.

### 7.1 What a god has

- **Domains**, usually linked by theme and not overlapping within a pantheon.
- **Relationships** with the rest of its pantheon, good and bad.
- **Jealousy:** magnitude and types.
- **Appearance**, assembled from parts.
- **Skill tree** of 2 to 10 abilities.
- **Taboos** and **approved offerings**, a few of each.
- **Omens** of a few types.
- **Lineage**, linking it to its forms in other layers.
- **Voice:** lines for activations and jealousy.

### 7.2 Reference examples (from the owner)

> **The Thirst Worm.** It appears as a small serpent coiling around three apples. It
> is a minor god of petty thievery and famine. It is a mortal enemy of the Spinning
> Queen and a descendant of the Ageless Thing. Jealousy: \*/\*\*\*; tends to be hunger
> and disabling abilities of gods it is jealous of. Syncretization: none. Skill tree,
> 2 skills: activate to become slightly more hungry and move an item into your pack;
> permanent Slow Digestion. (Its lines are various hisses.)

> **The Stone of Steel.** He appears as a four-armed man in full battle garb, holding
> scepters in his upper pair of arms and shields in his lower pair. He is a god of
> fortifications, battle and victory. He is the husband of the Seventh Sister, the
> father of the Terrible Prince and the mortal enemy of the Second Judge. Jealousy:
> \*\*\*/\*\*\*; tends to be corroding armor and disabling his own abilities.
> Syncretization: with the Terrible Prince, with the Great King (previous level). Skill
> tree, 5 skills: +2d1 protection; moving south doubles your protection roll; blocked
> attacks hit another enemy in range; stun any enemy you move towards; activated:
> attempt to reduce morale of every enemy in sight, roll based on invested devotion,
> 40 turn cooldown. (His lines are chastisement and loud noises.)

These examples rate jealousy as magnitude/frequency. Frequency has since been dropped (7.6).

### 7.3 Character of gods

- **Minor gods** are dead ends with cheap, strange, build-defining powers.
- **Major gods** have simpler, more standard abilities and deep trees.
- Every god should have one rule-bender like "moving south doubles your protection".
- A typical build has two to five gods, depending on how minor they are.

### 7.4 Devotion and buying abilities

- Each point of the Devotion skill gives one devotion point to invest in a god.
- You can invest only at a **living shrine** of that god. You keep what you have
  bought after leaving the layer, but can't deepen it without another shrine.
- Investment sets **depth**: N points opens the first N abilities of the tree.
- Each ability must then be **bought with XP**. There are no prerequisites.
- The price rises per god: 500 XP times (abilities owned from that god + 1). No cap.

| Abilities from one god | Total XP |
|---|---|
| 1 | 500 |
| 2 | 1,500 |
| 3 | 3,000 |
| 5 | 7,500 |
| 10 | 27,500 |

Nobody is expected to buy a whole tree. The normal goal is about five good abilities,
some near the top. Low tiers should therefore stay useful, and high tiers should tempt
without making low ones obsolete. A dedicated character might end with 10 to 12
devotion points. [Proposed: total]

Code note: `player_ability_cost()` in `src/player-abilities.c` already uses this
rising formula per skill. Gods need the count taken per god.

### 7.5 Syncretization

You may declare any two gods to be one. The generator has already fixed the truth.

**If true:**

- Devotion sums. Depth and every devotion-based roll use the total, for abilities
  from either tree.
- New abilities can come from either tree.
- The fused god counts as **one god for prices**, with all abilities from both counted.
  Fusing 3 + 3 makes the next ability the seventh, at 3,500 XP. This is intended: the
  earlier ones were bought cheaply and now roll with 6 devotion.
- It takes the worse of the two jealousy magnitudes and inherits both sets of enemies.

**If false:** heavy jealousy from both gods. Within a single pantheon the anger is
milder.

**Evidence between layers:** similar shrines, matching depictions and domains, priests
in each layer sharing a spell. **Evidence within a pantheon:** signs the gods were
worshipped near each other, shared shrines, a priest serving both.

Fairness rules:

- True pairs leave at least three clues, one needing no Lore.
- False pairs have at least one contradiction.
- The game never lies, though coincidences happen.
- A **journal** automatically records every depiction, priest, spell, domain and
  relationship seen. It lists facts and never odds.

### 7.6 Jealousy, omens and wrath

Jealousy is triggered, never random. Magnitude is how hard it hits. There is no separate
rating for how easily a god takes offence: its taboos and rivals decide that. Triggers:

- investing in a rival or enemy;
- investing in a god with **matching domains**, even if not a rival. A second storm god
  is either your god under an older name, to be fused, or a rival likely to get you smitten;
- breaking one of its taboos.

Anger climbs through three stages:

| Stage | Famine god | Storm god | War god |
|---|---|---|---|
| **Sign:** harmless | False hunger pangs | Thunder under a clear sky | Distant drums |
| **Touch:** mild but real | You hunger faster | Sparks jump from metal gear | Armor slips and loosens |
| **Wrath:** full punishment | Food rots and you starve | Lightning, or the silver lion hunts you | Armor corrodes, nearby enemies rally |

- Omens are messages ("The Thunderer grumbles...") or sights, such as a silver lion in
  the distance for a few turns.
- Low-magnitude gods may never pass Touch. Great gods can reach Wrath quickly.
- Offerings move anger back a stage. Devotion rolls improve them.
- False signs use messages or the map. **The status bar never lies.**

### 7.7 What the fall did to the gods

| Fate | Effect on the shrine |
|---|---|
| Living | Works |
| Departed | God left before the fall; shrine is empty |
| Captive | Statue carried off; may be recovered and carried as a portable shrine |
| Slain | No new devotion, and no jealousy |
| Usurped | Another god holds the shrine |
| Raging | Works, but dangerously quick to anger |
| The destroyer | This god caused the fall |

### 7.8 Apostasy

- You lose that god's abilities at once, and the XP spent on them is gone for good.
- Its devotion points return **one per layer** survived.
- The god is your enemy until the last of those points has returned, and no longer.
- Its wrath always lasts at least one full layer. The layer on which you abandon it
  doesn't count, so you can't escape a 1-point god by taking the next stair.

### 7.9 Building skill trees

Write about 120 to 150 ability kernels, each with domains, trigger, effect, cost and
scaling. The generator combines and tunes them by domain and by the god's rank.
[Proposed: count]

### 7.10 Idols

An idol uses the glyph of its god's body type in its material's color, drawn in
**inverse video** so it can't be mistaken for a creature. The Thirst Worm's idol looks
like a brown serpent.

## 8. Skills

Melee, Archery, Evasion, Stealth, Lore, Will and Devotion. Smithing and Song are
removed: shrines replace forges, and hymns become god abilities. [Agreed] All trees
need updating for the new items and theme.

### 8.1 Stealth [Agreed direction, Proposed abilities]

More focused on pilfering. Keeps Vanish, Assassination and Opportunist. New:

- **Pickpocket**, and **Casing:** see what someone carries or a building holds.
- **Borrowed Garb:** pass as a local until you act wrongly.
- **Sealcraft:** lift, forge or replace the stamped clay seals on doors and jars. A
  broken seal is evidence; an official's seal works as a pass.

### 8.2 Will [Proposed]

The owner called this "potentially good". Resistance to everything that isn't a blade:
hunger, dread, curses, wrath, and commands from kings or priests.

- **Fasting**; **Curse-Breaking**.
- **Unbowed:** ignore commands.
- **Bear the Wrath:** shorten or delay punishment.
- **Oathkeeper:** bind yourself to a taboo for power.

### 8.3 Lore (replaces Perception) [Agreed]

Covers scripts, omens, appraisal and traps.

**Scripts are learned by word, not percentage.**

- A known word is known everywhere in that script.
- Categories come first, as with cuneiform's silent signs: *"[god] will ▒▒▒ whoever
  carries [metal] ▒▒▒ the gate."*
- Scripts have ancestry, so learning one gives a head start on deeper relatives.
- Gaps are always visible.
- Law obelisks and other formulaic texts are the best teachers.
- The real difficulty of decipherment is deliberately handwaved.

### 8.4 Devotion abilities [Agreed direction, Proposed details]

- **Henotheist:** stronger with exactly one god.
- **Syncretist:** safer fusions.
- **Diviner:** read omens and entrails.
- **Lamenter:** draw on dead gods.
- **Godbearer:** carry statues.
- **Taboo sense:** warns before you break a god's taboo. [Agreed] (Name is Proposed.)

### 8.5 Secret techniques [Agreed]

Start with five per skill tree, possibly up to ten. Each replaces one specific ability
and refunds the difference in price. They belong to particular civilizations, and the
writing type decides the form: portable tablets can be kept for later, while walls and
monoliths must be used on the spot.

## 9. Starting characters [Agreed]

One choice replaces race and house.

| Origin | Strength | Hook |
|---|---|---|
| Tomb Robber | Stealth | Sees grave goods; the dead dislike you from the start |
| Lamentation Priest | Devotion | Draws a little power from slain or departed gods |
| Foreign Soldier | Melee | Strong, but draws suspicion faster |
| Scribe | Lore | One script partly known; physically weak |
| Exorcist | Will | Resists curses and shades; gods are warier of you |
| Caravan Agent | Trade | Better prices, appraisal, foreign contacts |
| Steppe Hunter | Archery | Fast and perceptive; uneasy indoors, illiterate |

How an origin works [Agreed direction, Proposed details]: much like a secret technique (8.5).
Each origin loses access to one particular ability and starts with a special one in its
place. Some of these are mixed or purely bad: the Foreign Soldier might simply have good
stats and affinities, and a "technique" that only draws more suspicion.

## 10. Creatures and items [Agreed]

- **Creatures:** about 40 fixed behavioral roles with generated bodies and descriptions.
  Glyph always shows body type; color always shows role. God-sent creatures get
  assembled descriptions.
- **Consumables:** identified by pottery. Learning that red burnished jars heal also
  helps with related cities' jars.
- **Artifacts:** all random, each from a historical event with a maker, an owner and a
  loss. Properties follow civilization and pantheon, and may include a god's favor. You
  may read about one before finding it.
- **Merchants:** shades who deal in their city's own trade medium.
- **Experience:** also given for learning a city's laws, gods and fate.
- Keep Sil's alertness and morale systems; they suit guards and crowds.

## 11. Text [Agreed]

This section is about text in the game, not the chronicle (section 13). Writing found
in a city is what its people would actually have written down. It follows from the
history's facts but rarely quotes the chronicle.

- Choose whole sentences by condition rather than filling in blanks.
- Never repeat a sentence within a run.
- Most sentences should carry a usable fact.
- Required moments: entering a layer (the disaster **and** the shattered architecture),
  and at least one on reaching ordered areas (evidence of the city's specialties).
- Assembled descriptions for gods, god-sent creatures and artifacts.

## 12. Bonus levels [Agreed]

Three per run, each behind a timed portal: smaller, richer, more dangerous. Themes are
pre-written; units, items and gods come from that layer's civilization, and some themes
are likelier for some cultures. Themes include a great festival, an invasion that failed,
that city's founding, and the **substitute king**, from an Assyrian ritual: you are
crowned during evil omens, everyone obeys you, and the timer is your execution.

## 13. First build step: the history generator [Agreed]

Build it as plain text with no game attached, and read about 50 histories before going
further. The test is whether each seems likely to make a fun run for a player. The
prose may be formulaic, and most of its sentences never appear in the game.

It has two outputs:

- **Raw:** complete, structured data the game will load. It contains the sealed
  material. The owner should not open it.
- **Chronicle:** readable text for the owner: king lists, pantheons, family trees,
  disasters, and why each thing happened.

The chronicle omits sealed material **silently**, with no "[REDACTED]" marks. A separate
check confirms nothing leaked without revealing what it looked for. If the owner reports
a chronicle as oddly incomplete, answer only "working as intended" or "fixed".

Check for: cities that feel alike, facts without causes, gods without a rule-bender, and
true god pairs without enough clues.

## 14. Opening and tutorial [Agreed direction, Proposed details]

**Opening quote.** Sil opens with "The world was young, the mountains green". This game
opens with a quote from Mesopotamian literature: the greatness of Uruk in the Epic of
Gilgamesh, or something broader such as the Enuma Elish on the nature of the world. It is
the one exception to the rule against real myth. The candidate so far, from Gilgamesh, in a
translation still to be chosen:

> Examine its foundation, inspect its brickwork thoroughly.
> Is not (even the core of) the brick structure made of kiln-fired brick,
> and did not the Seven Sages themselves lay out its plans?

**Tutorial.** Besides the standard lessons on weapons and combat, it covers:

- starting in an empty area;
- worshipping a god;
- reading scripts;
- going to another layer, with a disaster;
- finding a god there to syncretize with the god of the first layer.

## 15. Still open

- The color and symbol palette: what each color and letter means, the overall tone, and how
  the tone changes by layer. To be settled before the first playable layer.
- What each origin loses and gains.
- Details of the Will tree.
- Full ability lists for every skill and the secret techniques.
- Speed of the disaster's stages.
- Layer size, and how much play each layer should hold.
- How trade prices and metal purity work in practice.
- How later knarrsilq updates will be merged in.
