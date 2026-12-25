"""Utility taxonomy for VALORANT abilities.

IDs below are the ability slugs GRID uses in the ability supplement
(``"ability": "trapwire"``). Categories follow the Category 1 blueprint order:
Placeable first, then Recon, Smoke, Flash, Stall, Mobility; Ultimates are
tagged separately. Display names / descriptions are enriched from the public
valorant-api.com agent catalogue (``src-assets/agents.json``) when available.
"""

from __future__ import annotations

# Category order matters: it is the order used in the picker UI.
CATEGORY_ORDER = ["Placeable", "Recon", "Smoke", "Flash", "Stall", "Mobility", "Ultimate", "Other"]

CATEGORY_HINTS = {
    "Placeable": "deployables anchored to a spot — the priority blueprint",
    "Recon": "information-gathering utility",
    "Smoke": "vision blockers",
    "Flash": "blinding utility",
    "Stall": "damage / slow / concuss / suppression",
    "Mobility": "movement and repositioning",
    "Ultimate": "signature ultimate abilities",
    "Other": "utility outside the five scouting classes",
}

# ability slug -> (agent display, category)
ABILITY_TABLE = {
    # --- Cypher
    "trapwire": ("Cypher", "Placeable"),
    "cyber-cage": ("Cypher", "Placeable"),
    "spycam": ("Cypher", "Placeable"),
    "neural-theft": ("Cypher", "Ultimate"),
    # --- Killjoy
    "alarmbot": ("Killjoy", "Placeable"),
    "turret": ("Killjoy", "Placeable"),
    "nanoswarm": ("Killjoy", "Stall"),
    "lockdown": ("Killjoy", "Ultimate"),
    # --- Vyse
    "razorvine": ("Vyse", "Placeable"),
    "shear": ("Vyse", "Placeable"),
    "arc-rose": ("Vyse", "Placeable"),
    "steel-garden": ("Vyse", "Ultimate"),
    # --- Chamber
    "trademark": ("Chamber", "Placeable"),
    "rendezvous": ("Chamber", "Mobility"),
    "headhunter": ("Chamber", "Other"),
    "tour-de-force": ("Chamber", "Ultimate"),
    # --- Deadlock
    "sonic-sensor": ("Deadlock", "Placeable"),
    "barrier-mesh": ("Deadlock", "Placeable"),
    "gravnet": ("Deadlock", "Stall"),
    "annihilation": ("Deadlock", "Ultimate"),
    # --- Sage
    "barrier-orb": ("Sage", "Placeable"),
    "slow-orb": ("Sage", "Stall"),
    "healing-orb": ("Sage", "Other"),
    "resurrection": ("Sage", "Ultimate"),
    # --- Gekko
    "wingman": ("Gekko", "Placeable"),
    "dizzy": ("Gekko", "Flash"),
    "mosh-pit": ("Gekko", "Stall"),
    "thrash": ("Gekko", "Ultimate"),
    # --- Astra
    "stars": ("Astra", "Placeable"),
    "nebula-dissipate": ("Astra", "Smoke"),
    "nova-pulse": ("Astra", "Stall"),
    "gravity-well": ("Astra", "Stall"),
    "cosmic-divide": ("Astra", "Ultimate"),
    # --- Sova
    "recon-bolt": ("Sova", "Recon"),
    "owl-drone": ("Sova", "Recon"),
    "shock-bolt": ("Sova", "Stall"),
    "hunter's-fury": ("Sova", "Ultimate"),
    # --- Fade
    "haunt": ("Fade", "Recon"),
    "prowler": ("Fade", "Recon"),
    "seize": ("Fade", "Stall"),
    "nightfall": ("Fade", "Ultimate"),
    # --- Tejo
    "stealth-drone": ("Tejo", "Recon"),
    "guided-salvo": ("Tejo", "Stall"),
    "special-delivery": ("Tejo", "Stall"),
    "armageddon": ("Tejo", "Ultimate"),
    # --- Skye
    "trailblazer": ("Skye", "Recon"),
    "guiding-light": ("Skye", "Flash"),
    "regrowth": ("Skye", "Other"),
    "seekers": ("Skye", "Ultimate"),
    # --- Raze
    "boom-bot": ("Raze", "Recon"),
    "blast-pack": ("Raze", "Mobility"),
    "paint-shells": ("Raze", "Stall"),
    "showstopper": ("Raze", "Ultimate"),
    # --- Breach
    "fault-line": ("Breach", "Stall"),
    "flashpoint": ("Breach", "Flash"),
    "aftershock": ("Breach", "Stall"),
    "rolling-thunder": ("Breach", "Ultimate"),
    # --- KAY/O
    "flash-drive": ("KAY/O", "Flash"),
    "zero-point": ("KAY/O", "Stall"),
    "frag-ment": ("KAY/O", "Stall"),
    "null-cmd": ("KAY/O", "Ultimate"),
    # --- Omen
    "dark-cover": ("Omen", "Smoke"),
    "paranoia": ("Omen", "Flash"),
    "shrouded-step": ("Omen", "Mobility"),
    "from-the-shadows": ("Omen", "Ultimate"),
    # --- Viper
    "toxic-screen": ("Viper", "Smoke"),
    "poison-cloud": ("Viper", "Smoke"),
    "snake-bite": ("Viper", "Stall"),
    "viper's-pit": ("Viper", "Ultimate"),
    # --- Brimstone
    "sky-smoke": ("Brimstone", "Smoke"),
    "stim-beacon": ("Brimstone", "Other"),
    "incendiary": ("Brimstone", "Stall"),
    "orbital-strike": ("Brimstone", "Ultimate"),
    # --- Jett
    "cloudburst": ("Jett", "Smoke"),
    "updraft": ("Jett", "Mobility"),
    "tailwind": ("Jett", "Mobility"),
    "blade-storm": ("Jett", "Ultimate"),
    # --- Yoru
    "fakeout": ("Yoru", "Flash"),
    "blindside": ("Yoru", "Flash"),
    "gatecrash": ("Yoru", "Mobility"),
    "dimensional-drift": ("Yoru", "Ultimate"),
    # --- Neon
    "high-gear": ("Neon", "Mobility"),
    "relay-bolt": ("Neon", "Stall"),
    "fast-lane": ("Neon", "Smoke"),
    "overdrive": ("Neon", "Ultimate"),
    # --- Phoenix
    "hot-hands": ("Phoenix", "Stall"),
    "curveball": ("Phoenix", "Flash"),
    "blaze": ("Phoenix", "Smoke"),
    "run-it-back": ("Phoenix", "Ultimate"),
    # --- Harbor
    "high-tide": ("Harbor", "Smoke"),
    "cove": ("Harbor", "Smoke"),
    "cascade": ("Harbor", "Stall"),
    "reckoning": ("Harbor", "Ultimate"),
    # --- Clove
    "ruse": ("Clove", "Smoke"),
    "meddle": ("Clove", "Stall"),
    "pick-me-up": ("Clove", "Other"),
    "not-dead-yet": ("Clove", "Ultimate"),
    # --- Iso
    "undercut": ("Iso", "Stall"),
    "double-tap": ("Iso", "Other"),
    "contingency": ("Iso", "Other"),
    "kill-contract": ("Iso", "Ultimate"),
    # --- Reyna
    "leer": ("Reyna", "Flash"),
    "devour": ("Reyna", "Other"),
    "dismiss": ("Reyna", "Other"),
    "empress": ("Reyna", "Ultimate"),
    # --- Waylay
    "refract": ("Waylay", "Mobility"),
    "saturate": ("Waylay", "Mobility"),
    "light-speed": ("Waylay", "Mobility"),
    "convergent-paths": ("Waylay", "Ultimate"),
    # --- Veto (2026)
    "crosscut": ("Veto", "Stall"),
    "chokehold": ("Veto", "Stall"),
    "interceptor": ("Veto", "Other"),
    "evolution": ("Veto", "Ultimate"),
    # --- Miks (2026)
    "m-pulse": ("Miks", "Stall"),
    "waveform": ("Miks", "Stall"),
    "harmonize": ("Miks", "Other"),
    "bassquake": ("Miks", "Ultimate"),
}

# Fallback descriptions (shown in the UI tooltip when the API has none).
ABILITY_DESC = {
    "trapwire": "Placed tripwire: tethers and reveals the first enemy to cross it.",
    "alarmbot": "Deployable bot that hunts nearby enemies and applies Vulnerable.",
    "trademark": "Placed trap that slows the first enemy in range and can be re-activated.",
    "sonic-sensor": "Placed sensor that concusses enemies who make noise near it.",
    "razorvine": "Thrown vine wall that blocks sight and slows/damages enemies crossing it.",
    "shear": "Two placed walls that block vision — played like a deployable choke cut.",
    "arc-rose": "Placed rose that blinds enemies who look at it.",
    "barrier-mesh": "Placed wall that blocks vision and can be broken by gunfire.",
    "barrier-orb": "Placed wall that blocks vision and buys time.",
    "cyber-cage": "Placed vision-blocking cage that can be detonated remotely.",
    "spycam": "Placed camera that fires a tracking dart at an enemy.",
    "turret": "Deployable turret that fires at enemies in a cone.",
    "stars": "Placed Astral star, later detonated as smoke, stun or gravitational well.",
    "wingman": "Deployed creature that plants or defuses the Spike.",
    "steel-garden": "Ultimate: large thorny wall network.",
    "recon-bolt": "Reveal bolt — shows enemies in a radius.",
    "owl-drone": "Controllable scout drone that tags enemies.",
    "haunt": "Reveal orb that drops on enemies and exposes them.",
    "prowler": "Seeker that chases the first enemy it sees and nearsights them.",
    "boom-bot": "Seeker bot that chases enemies and explodes.",
    "stealth-drone": "Controllable stealth drone that marks enemies.",
    "trailblazer": "Controllable seeker that concusses enemies.",
    "dark-cover": "Placed smoke sphere.",
    "toxic-screen": "Long smoke wall.",
    "poison-cloud": "Placed smoke sphere (fuel).",
    "poison-cloud ": "",
    "nebula-dissipate": "Detonated Astral smoke.",
    "sky-smoke": "Long-range placed smoke.",
    "cloudburst": "Placed quick one-way smoke.",
    "ruse": "Placed smoke orb.",
    "fast-lane": "Wall of speed and vision-blocking energy.",
    "high-tide": "Controllable wave wall that blocks vision.",
    "cove": "Placed smoke sphere.",
    "blaze": "Curving wall of flame that blocks vision.",
    "paranoia": "Fast, long-range nearsight bolt.",
    "flashpoint": "Flash through walls.",
    "blindside": "Flash bouncing off walls.",
    "guiding-light": "Controllable flash hawk.",
    "curveball": "Curved flash.",
    "flash-drive": "Flash grenade.",
    "dizzy": "Placed flash creature.",
    "leer": "Eye that nearsights enemies who look at it.",
    "fakeout": "Decoy footsteps/dummy.",
    "nanoswarm": "Hidden molly that damages in an area.",
    "snake-bite": "Molly that damages and applies Vulnerable.",
    "paint-shells": "Cluster grenade.",
    "shock-bolt": "Damage bolt (double-tap for 150).",
    "aftershock": "Through-wall damage pulse.",
    "zero-point": "Suppresses enemy abilities in a radius.",
    "relay-bolt": "Energy bolt that concusses.",
    "guided-salvo": "Targeted missile strikes.",
    "special-delivery": "Bouncing grenade that sticks and detonates.",
    "seize": "Tether that pulls and holds enemies in place.",
    "nova-pulse": "Star detonation that concusses.",
    "gravity-well": "Star detonation that pulls enemies.",
    "frag-ment": "Frag grenade.",
    "gravnet": "Grenade that drops nets on enemies (slow + jump-slow).",
    "slow-orb": "Slow field orb.",
    "incendiary": "Molly with a CS-style lineup geometry.",
    "hot-hands": "Thrown fireball molly.",
    "undercut": "Vulnerability bolt through walls.",
    "mosh-pit": "Molly creature.",
    "storm-surge": "Slow + concuss wave.",
    "meddle": "Decay orb that applies fragile by detonating.",
    "armageddon": "Ultimate: sustained missile barrage.",
    "annihilation": "Ultimate: large cocoon field.",
    "kill-contract": "Ultimate: isolation arena.",
    "convergent-paths": "Ultimate: multi-teleport dash.",
    "bassquake": "Ultimate: sonic pulse zone.",
}


def classify(ability: str) -> tuple[str, str]:
    """Return (agent, category) for an ability slug, with safe fallbacks."""
    if ability in ABILITY_TABLE:
        return ABILITY_TABLE[ability]
    return ("Unknown", "Other")
