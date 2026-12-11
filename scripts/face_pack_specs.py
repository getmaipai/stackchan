"""Face specs per themed pack (tab). Each face: id, name, note, head, eyes, mouth, nose, brow, extras, pal.
Parts come from scripts/face_parts.py. The variety rule is tested in host/tests/test_face_variety.py."""

ICONS = [  # the twelve approved faces, drawn in scripts/face_icons_original.py; eyes, mouth, nose name what each face really has
    dict(id="cracked-bot", name="Cracked Bot", note="Gray plate, a crack, one red eye", draw="cracked", eyes="mismatch_red", mouth="smile_wide", nose="none"),
    dict(id="gold-droid", name="Gold Droid", note="Gold face, striped goggle eyes", draw="goldroid", eyes="striped_goggles", mouth="smile_short", nose="none"),
    dict(id="sky-cutie", name="Sky Cutie", note="White face, big blue eyes", draw="sky", eyes="big_blue", mouth="small_open", nose="none"),
    dict(id="night-glare", name="Night Glare", note="Black face, angry red eyes", draw="night", eyes="red_glare", mouth="flat_grim", nose="none"),
    dict(id="wise-elder", name="Wise Elder", note="Green, wrinkled brow, heavy lids", draw="elder", eyes="heavy_lids", mouth="soft_curve", nose="none"),
    dict(id="spark-cheeks", name="Spark Cheeks", note="Yellow, round red cheeks", draw="spark", eyes="dots", mouth="open_grin", nose="none"),
    dict(id="star-eyes", name="Star Eyes", note="Pink, tall star-eyes", draw="stars", eyes="tall_star", mouth="tall_smile", nose="none"),
    dict(id="handlebar", name="Handlebar", note="Big mustache, bushy brows", draw="handlebar", eyes="blue_round", mouth="mustache", nose="round_nose"),
    dict(id="swamp-pal", name="Swamp Pal", note="Green, round nose, wide grin", draw="swamp", eyes="round_brown", mouth="wide_grin", nose="round_snout"),
    dict(id="moon-alien", name="Moon Alien", note="Blue, huge dark eyes, big ears", draw="moon", eyes="huge_dark", mouth="small_curve", nose="oval_nose"),
    dict(id="ember-newt", name="Ember Newt", note="Orange, wide eyes, tiny mouth", draw="newt", eyes="wide_white", mouth="tiny_o", nose="none"),
    dict(id="mask-hero", name="Mask Hero", note="Purple, a dark mask over the eyes", draw="mask", eyes="masked", mouth="tiny_curve", nose="none"),
]

def F(id, name, note, head, eyes, mouth, nose, brow, extras, /, **pal):
    return dict(id=id, name=name, note=note, head="full", eyes=eyes, mouth=mouth, nose=nose, brow=brow, extras=list(extras), pal=pal)


KAWAII = [
    F("mochi", "Mochi", "White rice cake, sparkle eyes", "round", "sparkle", "cat", "dot", "none", ["blush"], bg="#fff7f2", rim="#ffd6e0", iris="#6b4a8a"),
    F("bun", "Bun", "Cream bun, happy arcs, long ears", "pill", "closed_happy", "tiny_o", "none", "none", ["long_ears", "blush"], bg="#ffeccf", rim="#ffc98a", mouthin="#d9577a"),
    F("peach", "Peach", "Peach, heart eyes, leaf", "egg", "heart", "pout", "none", "none", ["leaf", "freckles"], bg="#ffc3b0", rim="#ff9f8a", iris="#ff4f7a", mouthin="#d9577a"),
    F("pudding", "Pudding", "Yellow, tall eyes, gap smile", "bean", "tall", "gap", "button", "none", ["hair_tuft"], bg="#ffe48a", rim="#e8b24a", hair="#7a4a1a", nose="#f6a67a", mouthin="#d9577a"),
    F("sprinkle", "Sprinkle", "Pink, star pupils, big smile", "cloud", "star_pupil", "big_smile", "dot", "arched", ["stars_bg"], bg="#ffc2dc", rim="#ff8fc0", iris="#7a4ad9", brow="#b02a6a"),
    F("bubble", "Bubble", "Blue, glossy eyes, tiny o", "round", "glossy2", "tiny_o", "none", "none", ["stars_bg"], bg="#bfe6ff", rim="#7fc2f0", iris="#2a4aa0", mouthin="#2a4aa0"),
    F("cotton", "Cotton", "Lilac, lashes, wavy mouth", "cloud", "oval_lash", "wavy", "dot", "none", ["hearts_bg"], bg="#e6d9ff", rim="#c3a8f5", iris="#7a4ad9"),
    F("mallow", "Mallow", "Mint, dot eyes, open smile", "pill", "tiny_dots", "open_d", "none", "dots", ["cheeks"], bg="#c7f2dc", rim="#8fdcb4", cheek="#ff9fb0", brow="#2a7a5a", mouthin="#d9577a"),
    F("dumpling", "Dumpling", "White, sleepy lines, cat mouth", "egg", "sleepy_lines", "cat", "button", "none", ["blush", "bandage"], bg="#fffaf0", rim="#e8d9b8", nose="#f6a67a"),
    F("jelly", "Jelly", "Green, sparkle eyes, tongue", "bean", "sparkle", "tongue", "none", "raised", ["freckles"], bg="#b8f0a0", rim="#7ed05a", iris="#1a6a3a", brow="#2a7a3a", tongue="#ff7a9a"),
    F("sunny", "Sunny", "Orange, squint arcs, grin", "round", "squint", "toothy_grin", "none", "none", ["sunray", "cheeks"], bg="#ffcf70", rim="#ff9f2a", cheek="#ff7a5a"),
    F("boba", "Boba", "Tan, heart eyes, buck teeth", "pill", "heart", "buck", "pig", "none", ["tears"], bg="#e8c9a0", rim="#b98a5a", iris="#6b3a1a"),
]

CARTOON = [
    F("goofball", "Goofball", "Bulging eyes, big grin", "round", "bulge", "toothy_grin", "big_round", "raised", ["hair_tuft"], bg="#ffd27a", rim="#e0a22a"),
    F("grump", "Grump", "Unibrow, flat mouth", "square_tv", "half_lid", "flat", "long", "unibrow", ["wrinkles"], bg="#b8c8d8", rim="#7a8fa6", lid="#7a8fa6", iris="#3a4a5a"),
    F("sneaky", "Sneaky", "Squint, smirk", "bean", "squint", "smirk", "triangle", "angry", ["mustache"], bg="#d8c0f0", rim="#a888d8", hair="#3a2a4a", brow="#3a2a4a"),
    F("dizzy", "Dizzy", "Spiral eyes, wavy mouth", "cloud", "spiral", "wavy", "dot", "none", ["sweat"], bg="#ffe0a0", rim="#e8b84a", iris="#c25a1a"),
    F("startled", "Startled", "One big eye, tiny o", "egg", "one_big", "tiny_o", "none", "worried", ["sweat"], bg="#ffc8c8", rim="#e08888", iris="#2a8a4a", mouthin="#8a1c3d"),
    F("silly", "Silly", "Cross eyes, tongue out", "round", "cross", "tongue", "button", "arched", ["freckles"], bg="#a8e0ff", rim="#5aaee8", nose="#ff9a8a"),
    F("tough", "Tough", "Scar, slit eyes, sideways mouth", "shield", "slit", "sideways", "slits", "angry", ["scar", "bandage"], bg="#c8a888", rim="#8a6a4a", iris="#6a8a2a", mouthin="#5a1a2a"),
    F("professor", "Professor", "Monocle, bushy mustache", "pill", "monocle", "smirk", "hook", "thick", ["mustache", "hair_bowl"], bg="#f0d8c0", rim="#c8a07a", hair="#8a8a96", brow="#8a8a96"),
    F("sleepyhead", "Sleepyhead", "Sleepy lines, gap mouth", "bean", "sleepy_lines", "gap", "pig", "none", ["blush"], bg="#d8e8c0", rim="#a8c880", nose="#f0a8a0", mouthin="#8a1c3d"),
    F("hothead", "Hothead", "Red, angry brows, open mouth", "hexagon", "tiny_dots", "open_d", "none", "angry", ["sweat", "hair_spikes"], bg="#ff8a6a", rim="#c8402a", hair="#3a1a0a", brow="#3a1a0a", mouthin="#6a0a1a"),
    F("bubblegum", "Bubblegum", "Pink, sparkle eyes, pout", "round", "sparkle", "pout", "dot", "dots", ["hair_bangs"], bg="#ffb0d0", rim="#ff7aa8", hair="#d8408a", brow="#d8408a"),
    F("blockhead", "Blockhead", "Goggles, buck teeth", "square_tv", "goggles", "buck", "big_round", "none", ["bolts"], bg="#c8e0c0", rim="#88a888", frame="#5a7a5a", nose="#e0a888"),
]

ANIMALS = [
    F("kitty", "Kitty", "Cat ears, slit eyes, whiskers", "round", "slit", "cat", "dot", "none", ["cat_ears", "stripes"], bg="#ffd9a0", rim="#e8a850", iris="#4aa84a", cheek="#c8782a"),
    F("pup", "Pup", "Floppy ears, big eyes, tongue", "egg", "glossy2", "tongue", "big_round", "none", ["big_ears"], bg="#e0c098", rim="#a8844a", iris="#3a2410", nose="#2a1a10", tongue="#ff7a9a"),
    F("bunny", "Bunny", "Long ears, buck teeth", "pill", "tiny_dots", "buck", "button", "none", ["long_ears", "blush"], bg="#f4f0f6", rim="#cbb8d8", nose="#ff9aaa"),
    F("piggy", "Piggy", "Pink, pig nose, grin", "round", "oval_lash", "big_smile", "pig", "none", ["round_ears"], bg="#ffc0cc", rim="#ff8aa0", nose="#ff9aaa", iris="#6a3a2a", cheek="#ff7a90"),
    F("froggy", "Froggy", "Bulging eyes, wide grin", "cloud", "bulge", "wavy", "slits", "none", ["blush"], bg="#98d868", rim="#5aa83a", cheek="#ff8a8a"),
    F("owl", "Owl", "Big round eyes, beak", "hexagon", "cross", "tiny_o", "beak", "thick", ["hair_spikes"], bg="#c8a880", rim="#7a5a3a", hair="#5a3a1a", brow="#5a3a1a"),
    F("bear", "Bear", "Round ears, sleepy eyes", "round", "half_lid", "flat", "snout", "none", ["round_ears"], bg="#c89868", rim="#8a5a2a", lid="#a87a48", iris="#2a1a0a", nose="#6a4a2a"),
    F("fox", "Fox", "Orange, sharp eyes, smirk", "shield", "squint", "smirk", "triangle", "angry", ["cat_ears", "freckles"], bg="#ff9a4a", rim="#c8601a", cheek="#fff0e0", brow="#7a3a0a"),
    F("panda", "Panda", "White, dark eye patches", "bean", "sparkle", "gap", "dot", "none", ["round_ears", "tears"], bg="#f8f8f8", rim="#3a3a44", iris="#2a2a34"),
    F("monkey", "Monkey", "Brown, grin, big ears", "egg", "oval_lash", "toothy_grin", "none", "raised", ["big_ears"], bg="#c08850", rim="#8a5a2a", iris="#3a2410", brow="#5a3a1a"),
    F("chick", "Chick", "Yellow, tiny eyes, beak", "round", "tiny_dots", "none_" if False else "pout", "beak", "none", ["hair_tuft", "cheeks"], bg="#ffe45a", rim="#f0b820", cheek="#ff8a4a"),
    F("gator", "Gator", "Green, slit eyes, fangs, tusks", "pill", "x" if False else "visor", "fangs", "hook", "none", ["tusks"], bg="#6aa84a", rim="#3a7a2a", frame="#2a5a1a", iris="#ffd84a"),
]

ANIME = [
    F("hero", "Hero", "Tall eyes, spiky hair, grin", "egg", "glossy2", "toothy_grin", "dot", "angry", ["hair_spikes"], bg="#ffd9b8", rim="#e8a878", hair="#2a2a5a", iris="#2a6ad9", brow="#2a2a5a"),
    F("rival", "Rival", "Cool half-lids, smirk", "egg", "half_lid", "smirk", "none", "raised", ["hair_bangs"], bg="#f0d8c8", rim="#c8a088", hair="#1a1a2a", lid="#d8b8a0", iris="#6a2a8a", brow="#1a1a2a"),
    F("tsun", "Tsun", "Blush, pout, bowl hair", "round", "oval_lash", "pout", "none", "angry", ["hair_bowl", "blush"], bg="#ffe0d0", rim="#f0b098", hair="#d86a2a", iris="#c8402a", brow="#d86a2a"),
    F("genki", "Genki", "Sparkle eyes, open smile", "pill", "sparkle", "open_d", "none", "arched", ["hair_tuft", "cheeks"], bg="#ffeab0", rim="#f0c860", hair="#e8a020", iris="#2a8a4a", cheek="#ff8a6a", brow="#e8a020"),
    F("shy", "Shy", "Closed arcs, wavy mouth, blush", "bean", "closed_happy", "wavy", "none", "worried", ["hair_bangs", "blush"], bg="#f8e0e8", rim="#e0a8c0", hair="#8a5aa8", brow="#8a5aa8"),
    F("ninja", "Ninja", "Visor, flat mouth", "shield", "visor", "flat", "none", "none", ["bandage"], bg="#2a2a36", rim="#0a0a12", frame="#c8402a", iris="#ff4a4a"),
    F("mage", "Mage", "Star pupils, gem", "egg", "star_pupil", "cat", "dot", "dots", ["gem", "stars_bg"], bg="#d8c8f8", rim="#a888e0", iris="#6a2ad9", cheek="#ff4a9a", brow="#4a2a8a"),
    F("brawler", "Brawler", "Scar, slits, fangs", "square_tv", "slit", "fangs", "slits", "thick", ["scar", "mohawk"], bg="#e8b890", rim="#b87848", iris="#c8402a", hair="#2a1a0a", brow="#2a1a0a"),
    F("idol", "Idol", "Heart eyes, big smile", "round", "heart", "big_smile", "none", "arched", ["ear_phones", "hearts_bg"], bg="#ffc0e0", rim="#ff80b8", iris="#ff3a8a", cheek="#ff3a8a", brow="#b0306a"),
    F("sensei", "Sensei", "Wrinkles, calm lids", "pill", "sleepy_lines", "tiny_o", "long", "unibrow", ["wrinkles", "mustache"], bg="#e0d8c8", rim="#a8a088", hair="#d8d8e0", brow="#d8d8e0", nose="#e8d8c0"),
    F("chibi", "Chibi", "Dot eyes, cat mouth", "round", "tiny_dots", "gap", "button", "none", ["hair_spikes", "sweat"], bg="#d8f0ff", rim="#98d0f0", hair="#3a6ad9", nose="#ffc8a8", mouthin="#8a1c3d"),
    F("dazed", "Dazed", "Spiral eyes, zigzag", "cloud", "spiral", "zigzag", "dot", "none", ["tears"], bg="#fff0c0", rim="#e8d070", iris="#e8702a"),
]

TECH = [
    F("circuit", "Circuit", "Visor, circuit lines", "square_tv", "visor", "flat", "none", "none", ["circuit", "antenna"], bg="#1c2a36", rim="#0a1218", frame="#3adcff", iris="#3adcff", cheek="#3adcff"),
    F("pixel", "Pixel", "Square dots, gamepad", "hexagon", "tall", "zigzag", "none", "none", ["dpad"], bg="#2a1a46", rim="#120a26", cheek="#ff4adc"),
    F("servo", "Servo", "Goggles, bolts", "pill", "goggles", "toothy_grin", "button", "thick", ["bolts", "antenna"], bg="#c8ccd8", rim="#7a8294", frame="#e8a020", brow="#3a4252", nose="#8a92a4", cheek="#e8a020"),
    F("scanner", "Scanner", "One big eye, flat mouth", "round", "one_big", "flat", "none", "none", ["circuit"], bg="#0e1a2a", rim="#050a12", iris="#ff3a3a", cheek="#ff3a3a"),
    F("glitch", "Glitch", "X eyes, zigzag", "square_tv", "x", "sideways", "slits", "none", ["crack", "dpad"], bg="#3a3a46", rim="#14141c", cheek="#44ff88", mouthin="#14141c"),
    F("cyber", "Cyber", "Shades, fangs, mohawk", "shield", "shades", "fangs", "none", "none", ["mohawk", "circuit"], bg="#2a1a3a", rim="#0e0818", hair="#ff3aa8", cheek="#ff3aa8"),
    F("retro", "Retro", "Spiral eyes, wavy mouth", "square_tv", "spiral", "wavy", "dot", "none", ["dpad"], bg="#d8c8a0", rim="#8a7a50", iris="#2a6a8a", cheek="#c84a2a"),
    F("nanny", "Helper Bot", "Round eyes, smile, ear phones", "round", "glossy2", "big_smile", "none", "none", ["ear_phones", "antenna"], bg="#e8f4ff", rim="#a0c8e8", iris="#2a8ad9", cheek="#2a8ad9"),
    F("drone", "Drone", "Squint, antenna, gap mouth", "hexagon", "squint", "gap", "triangle", "angry", ["gem", "bolts"], bg="#98a8b8", rim="#58687a", nose="#5a6a7a", brow="#2a3242", mouthin="#2a3242", cheek="#ffd84a"),
    F("calc", "Calc", "Cross eyes, tiny o", "pill", "cross", "tiny_o", "none", "none", ["gem"], bg="#c8e8c8", rim="#7ab07a", cheek="#2a7a3a", mouthin="#2a3242"),
    F("laser", "Laser", "Sparkle eyes, smirk", "bean", "sparkle", "smirk", "beak" if False else "button", "raised", ["gem", "bolts"], bg="#ffdcdc", rim="#e88a8a", iris="#e8202a", cheek="#e8202a", brow="#7a1018", nose="#ffa8a8"),
    F("oldtv", "Static", "Half-lids, buck teeth", "square_tv", "half_lid", "buck", "pig", "none", ["crack"], bg="#a8b8b8", rim="#587070", lid="#788888", iris="#2a3a3a", nose="#889a9a"),
]

MONSTERS = [
    F("fuzz", "Fuzz", "Purple fur, one eye, grin", "cloud", "one_big", "toothy_grin", "none", "none", ["horns"], bg="#a878d8", rim="#6a3aa8", iris="#ffd84a"),
    F("chomp", "Chomp", "Green, tusks, bulging eyes", "bean", "bulge", "fangs", "snout", "thick", ["tusks"], bg="#78c850", rim="#3a8a28", nose="#58a838", brow="#2a5a1a"),
    F("blob", "Blob", "Teal, tiny eyes, wavy mouth", "cloud", "tiny_dots", "wavy", "none", "none", ["sweat"], bg="#68d8c8", rim="#2aa898"),
    F("ghoul", "Ghoul", "Pale, X eyes, zigzag", "egg", "x", "zigzag", "slits", "none", ["scar", "bandage"], bg="#d8e0d0", rim="#98a890"),
    F("imp", "Imp", "Red, slits, horns", "shield", "slit", "smirk", "triangle", "angry", ["horns"], bg="#e84a3a", rim="#8a1a10", iris="#ffd84a", nose="#8a1a10", brow="#2a0a0a"),
    F("cyclops", "Cyclops", "Big eye, buck teeth", "round", "one_big", "buck", "pig", "unibrow" if False else "none", ["hair_tuft"], bg="#e8c868", rim="#b8983a", iris="#3a8a3a", nose="#d8a858", hair="#6a3a1a"),
    F("slime", "Slime", "Lime, spiral eyes, grin", "cloud", "spiral", "big_smile", "dot", "none", ["freckles"], bg="#c8f058", rim="#88b828", iris="#5a8a1a"),
    F("grimlin", "Grimlin", "Big ears, sparkle, tongue", "pill", "sparkle", "tongue", "hook", "worried", ["big_ears"], bg="#88a878", rim="#587a48", iris="#d8402a", brow="#2a3a1a"),
    F("yeti", "Yeti", "White fur, half lids, gap", "bean", "half_lid", "gap", "big_round", "thick", ["snow"], bg="#e8f0f8", rim="#a8c0d8", lid="#c8d8e8", iris="#3a5a8a", nose="#9ab0c8", brow="#6a7a8a", mouthin="#3a4a5a"),
    F("kraken", "Squishy", "Pink, heart eyes, open smile", "egg", "heart", "open_d", "none", "none", ["stripes"], bg="#f098c0", rim="#c8588a", iris="#8a2a6a", cheek="#c8588a"),
    F("gloomy", "Gloom", "Dark, glowing eyes, flat", "hexagon", "glossy2", "flat", "none", "angry", ["stars_bg"], bg="#2a2a44", rim="#0a0a1a", iris="#ff8a2a", brow="#8a8ab8"),
    F("mummy", "Wrap", "Bandages, sleepy lines", "pill", "sleepy_lines", "pout", "dot", "dots", ["bandage", "sweat"], bg="#e8dcc0", rim="#a89870", mouthin="#8a1c3d"),
]

ROMANCE = [
    F("rose", "Rose", "Soft lashes, small smile", "egg", "oval_lash", "pout", "dot", "arched", ["hearts_bg", "blush"], bg="#ffd0d8", rim="#e88aa0", iris="#7a2a4a", brow="#7a2a4a", mouthin="#c8305a"),
    F("charmer", "Charmer", "Half lids, smirk", "bean", "half_lid", "smirk", "none", "raised", ["hair_bangs"], bg="#f0d0c0", rim="#c89888", hair="#3a1a2a", lid="#d8a898", iris="#6a2a3a", brow="#3a1a2a"),
    F("sweetheart", "Sweetheart", "Heart eyes, big smile", "round", "heart", "big_smile", "none", "none", ["hearts_bg"], bg="#ffc0cc", rim="#ff7a98", iris="#e8204a", cheek="#ff5a7a"),
    F("poet", "Poet", "Dreamy glossy eyes, tiny o", "pill", "glossy2", "tiny_o", "none", "worried", ["stars_bg", "hair_bowl"], bg="#d8d0f0", rim="#a898d8", iris="#3a2a6a", hair="#4a3a6a", brow="#4a3a6a"),
    F("gentleman", "Gentleman", "Stubble stripes, monocle", "shield", "monocle", "cat", "long", "thick", ["mustache"], bg="#e0c8b0", rim="#a88868", hair="#3a2a1a", brow="#3a2a1a", nose="#d8b898"),
    F("swoon", "Swoon", "Closed arcs, happy blush", "round", "closed_happy", "open_d", "none", "none", ["blush", "hearts_bg"], bg="#ffd8e8", rim="#f098c0", mouthin="#c8305a"),
    F("sunset", "Sunset", "Warm squint, calm smile", "cloud", "squint", "wavy", "button", "none", ["sunray"], bg="#ffb890", rim="#f0784a", nose="#ffa078"),
    F("moonlit", "Moonlit", "Starry pupils, quiet mouth", "egg", "star_pupil", "flat", "dot", "dots", ["stars_bg"], bg="#2a3a6a", rim="#0e1a3a", iris="#a8c8ff", brow="#a8c8ff"),
    F("garden", "Garden", "Sparkle eyes, leaf", "pill", "sparkle", "gap", "none", "arched", ["leaf", "freckles"], bg="#d0f0c0", rim="#88c868", iris="#2a7a4a", brow="#2a7a4a", mouthin="#c8305a"),
    F("velvet", "Velvet", "Slit eyes, fang smile", "shield", "slit", "fangs", "triangle", "angry", ["hair_spikes"], bg="#5a1a3a", rim="#2a0a1a", iris="#ff4a6a", hair="#1a0a14", nose="#8a2a4a", brow="#ffc0d0"),
    F("tender", "Tender", "Tall lids, buck smile", "bean", "tall", "buck", "pig", "none", ["tears"], bg="#fce0d0", rim="#e8aa90", nose="#f0a090"),
    F("cupid", "Cupid", "Wide eyes, halo, grin", "round", "bulge", "toothy_grin", "none", "worried", ["halo", "cheeks"], bg="#fff0d8", rim="#f0cc88", cheek="#ff8a9a", brow="#8a5a2a"),
]

SEASONS = [
    F("spring-bud", "Spring Bud", "Green, sparkle eyes, leaf", "round", "sparkle", "big_smile", "dot", "none", ["leaf", "blush"], bg="#c8f0a8", rim="#88d058", iris="#2a8a3a"),
    F("blossom", "Blossom", "Pink, closed arcs", "cloud", "closed_happy", "cat", "none", "none", ["hearts_bg", "blush"], bg="#ffd8e8", rim="#f8a0c0"),
    F("rainy", "Rainy Day", "Blue, tall eyes, drops", "bean", "tall", "flat", "none", "worried", ["tears", "sweat"], bg="#a8c8f0", rim="#5a88c8", brow="#2a4a8a"),
    F("sunbeam", "Sunbeam", "Gold, big eyes, grin", "round", "glossy2", "toothy_grin", "none", "arched", ["sunray"], bg="#ffe070", rim="#f0b020", iris="#8a5a0a", brow="#8a5a0a"),
    F("beach", "Beachy", "Shades, big smile", "pill", "shades", "tongue", "button", "none", ["freckles"], bg="#ffd8a8", rim="#f0a868", nose="#f6a67a"),
    F("firefly", "Firefly", "Dark, star eyes, tiny o", "egg", "star_pupil", "tiny_o", "dot", "none", ["stars_bg"], bg="#1c2a4a", rim="#080e1e", iris="#ffee58", mouthin="#ffee58"),
    F("harvest", "Harvest", "Orange, half lids, smirk", "hexagon", "half_lid", "smirk", "long", "thick", ["wrinkles"], bg="#f0a050", rim="#b8601a", lid="#c8782a", iris="#5a2a0a", nose="#e89040", brow="#5a2a0a"),
    F("acorn", "Acorn", "Brown, dot eyes, buck teeth", "bean", "tiny_dots", "buck", "pig", "dots", ["hair_bowl"], bg="#d8a870", rim="#a07038", hair="#7a4a1a", nose="#e8a878", brow="#5a3a1a"),
    F("scarecrow", "Scarecrow", "Cross eyes, zigzag stitch", "square_tv", "cross", "zigzag", "triangle", "none", ["hair_spikes", "bandage"], bg="#e8d098", rim="#a88a48", hair="#c8982a", nose="#e89040"),
    F("snowy", "Snowy", "White, sleepy lines, snow", "round", "sleepy_lines", "open_d", "beak", "none", ["snow"], bg="#eef6ff", rim="#a8c8e8", mouthin="#5a88c8"),
    F("frosty", "Frosty", "Ice blue, slit eyes, grin", "shield", "slit", "gap", "none", "angry", ["snow"], bg="#b8e8f8", rim="#58b0d8", iris="#2a88c8", brow="#2a6a98", mouthin="#2a6a98"),
    F("cozy", "Cozy", "Red scarf look, heart eyes", "pill", "heart", "wavy", "button", "none", ["ear_phones", "cheeks"], bg="#f8c8c0", rim="#e07a6a", iris="#c8302a", cheek="#e8504a", nose="#f09080"),
]

PACKS = {
    "icons": dict(title="Icons", blurb="Twelve original flat character faces.", faces=ICONS),
    "kawaii": dict(title="Kawaii", blurb="Soft, round, cute faces.", faces=KAWAII),
    "cartoon": dict(title="Cartoon", blurb="Loud, funny cartoon faces.", faces=CARTOON),
    "animals": dict(title="Animals", blurb="Twelve animal faces.", faces=ANIMALS),
    "anime": dict(title="Anime", blurb="Big-eyed anime-style faces.", faces=ANIME),
    "tech": dict(title="Tech", blurb="Robots, pixels and screens.", faces=TECH),
    "monsters": dict(title="Monsters", blurb="Friendly monsters.", faces=MONSTERS),
    "romance": dict(title="Romance", blurb="Grown-up, warm and charming faces. Nothing here is sexual.", faces=ROMANCE),
    "seasons": dict(title="Seasons", blurb="A face for every season.", faces=SEASONS),
}
