"""Illustrative category images and display names for products.

The UCI Online Retail dataset has no product photos or category labels, so
each product is matched to a broad category from keywords in its name. The
app shows a generated product-style photo for that category and labels it as
illustrative, not a photo of the actual product. Keyword rules are checked
in order; the first match wins.
"""
import os
import re

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# (category key, display label, keywords) - first matching category wins.
# Keywords match on word boundaries, case-insensitive.
CATEGORIES = [
    ("hearts", "Hearts & Love",
     ["HEART", "LOVE", "VALENTINE", "WEDDING", "BRIDAL"]),
    ("seasonal", "Christmas & Seasonal",
     ["CHRISTMAS", "XMAS", "SANTA", "SNOWMAN", "REINDEER", "STOCKING",
      "WREATH", "BAUBLE", "ADVENT", "NOEL", "ELF", "SNOWFLAKE", "NATIVITY",
      "TREE", "EASTER", "HALLOWEEN", "PUMPKIN"]),
    ("jewellery", "Jewellery & Charms",
     ["NECKLACE", "BRACELET", "EARRING", "BROOCH", "CHARM", "PENDANT",
      "BEAD", "LOCKET", "ANKLET", "KEYRING", "KEY FOB", "BANGLE"]),
    ("candles", "Candles & Lights",
     ["CANDLE", "T-LIGHT", "TEALIGHT", "TEA LIGHT", "LANTERN", "LAMP",
      "TORCH", "NIGHTLIGHT", "LIGHT"]),
    ("bags", "Bags & Purses",
     ["BAG", "PURSE", "TOTE", "HANDBAG", "BACKPACK", "WALLET", "SATCHEL",
      "CLUTCH", "SHOPPER"]),
    ("textiles", "Home Textiles",
     ["CUSHION", "BLANKET", "THROW", "TOWEL", "NAPKIN", "DOILY",
      "TABLECLOTH", "QUILT", "BEDDING", "CURTAIN", "PILLOW", "RUG",
      "FABRIC", "KNIT", "CROCHET", "COSY", "COVER", "WARMER"]),
    ("mugs", "Mugs, Tea & Coffee",
     ["MUG", "CUP", "TEACUP", "BEAKER", "ESPRESSO", "TEAPOT", "COFFEE",
      "CAFETIERE", "TEA"]),
    ("baking", "Baking & Cakes",
     ["CAKE", "BAKING", "MUFFIN", "CUPCAKE", "COOKIE", "BISCUIT", "WHISK",
      "ROLLING PIN", "ICING", "SPATULA", "CAKESTAND", "BAKE"]),
    ("kitchen", "Kitchen & Dining",
     ["KNIFE", "FORK", "SPOON", "CUTLERY", "CHOPPING", "APRON",
      "OVEN GLOVE", "KITCHEN", "LADLE", "SIEVE", "COLANDER", "TRIVET",
      "COASTER", "EGG CUP", "PANTRY", "PLATE", "BOWL", "DISH", "PLATTER",
      "SAUCER", "GLASS", "TUMBLER", "GOBLET", "VASE", "JAR", "BOTTLE",
      "TRAY", "JUG", "PLACEMAT", "TEATIME", "HOLDER", "JAM",
      "POPCORN", "BREAD BIN", "BREAD"]),
    ("storage", "Storage & Boxes",
     ["BOX", "TIN", "STORAGE", "BASKET", "CRATE", "CADDY", "TIDY",
      "ORGANISER", "TRINKET", "DRAWER", "SHELF", "CABINET", "HANGER",
      "PEG", "RACK", "CHEST", "BUCKET"]),
    ("party", "Party & Bunting",
     ["BUNTING", "PARTY", "BALLOON", "GARLAND", "CONFETTI", "STREAMER",
      "BANNER", "CRACKER", "BIRTHDAY", "POPPER", "PLAYING CARDS"]),
    ("garden", "Garden & Flowers",
     ["GARDEN", "FLOWER", "FLORAL", "BOUQUET", "PLANT", "WATERING",
      "SEED", "HERB", "PICNIC", "OUTDOOR", "DAISY", "TULIP", "SUNFLOWER",
      "POPPY", "LAVENDER", "BLOSSOM", "BLOOM", "BIRDHOUSE", "ROSES"]),
    ("animals", "Birds & Animals",
     ["BIRD", "RABBIT", "BUNNY", "CAT", "DOG", "FOX", "OWL", "BUTTERFLY",
      "DUCK", "CHICKEN", "HEN", "BEE", "LADYBIRD", "HORSE", "PIG", "MOUSE",
      "MICE", "ELEPHANT", "ZEBRA", "DINOSAUR", "UNICORN", "LLAMA", "PANDA",
      "FISH", "WHALE", "SNAIL", "HEDGEHOG", "SHEEP", "LAMB", "DEER", "STAG",
      "SQUIRREL", "FROG", "DRAGONFLY", "PEACOCK", "FLAMINGO", "SWAN",
      "ROBIN", "SCOTTIE"]),
    ("toys", "Toys & Kids",
     ["DOLL", "TOY", "TEDDY", "ROBOT", "GAME", "PUZZLE", "SKIPPING",
      "YOYO", "SPINNING", "KITE", "DOMINOES", "BLOCK", "RATTLE",
      "NURSERY", "BABY", "CHILDREN", "KIDS", "DOLLY", "GLIDER",
      "PLANE", "AEROPLANE", "SKIPPING ROPE", "SKITTLE"]),
    ("stationery", "Cards & Stationery",
     ["CARD", "PAPER", "WRAP", "NOTEBOOK", "PENCIL", "PEN", "STICKER",
      "TAG", "ENVELOPE", "STAMP", "TAPE", "SCISSORS", "RIBBON",
      "TISSUE", "CALENDAR", "DIARY", "ALBUM", "COLOURING", "COLORING",
      "CRAYON", "PAINT"]),
    ("decor", "Home Decor & Signs",
     ["SIGN", "PLAQUE", "WALL", "FRAME", "MIRROR", "CLOCK", "DECORATION",
      "DECOR", "ORNAMENT", "CHALKBOARD", "PHOTO", "PICTURE", "ART",
      "PRINT", "POSTER", "STAR", "HOOK", "HANGING", "MAGNET", "DOOR",
      "DOORMAT", "BOARD", "SKULL", "TABLE", "ASHTRAY"]),
    ("bath", "Bath & Body",
     ["SOAP", "BATH", "LOTION", "BALM", "PERFUME", "TOILETRIES",
      "MANICURE", "NAIL", "SPONGE", "FLANNEL", "LIP GLOSS", "BUBBLE",
      "HAND CREAM", "BODY CREAM"]),
    ("other", "Gifts & Other", []),
]

FALLBACK = "other"
_WORD = r"[A-Z0-9]+(?:[-'][A-Z0-9]+)?"

def _kw_pattern(kw: str) -> re.Pattern:
    # multi-word keywords match as-is; single words also match common
    # inflections (plural -s/-es, -ing, -ers) but not unrelated longer words
    if " " in kw or "-" in kw:
        return re.compile(rf"(?<![A-Z0-9]){re.escape(kw)}(?![A-Z0-9])")
    return re.compile(rf"(?<![A-Z0-9]){re.escape(kw)}(?:E?S|ING|ERS)?(?![A-Z0-9])")

_PATTERNS = {key: [_kw_pattern(kw) for kw in kws]
             for key, _label, kws in CATEGORIES}


def category_label(key: str) -> str:
    return dict((k, label) for k, label, _kws in CATEGORIES).get(key, "Gifts & Other")


def image_path(key: str) -> str:
    """Path to the category's reference image."""
    return os.path.join(ASSET_DIR, f"cat_{key}.jpg")


_REPLACEMENTS = [
    (r"\bT-LIGHT\b", "Tealight"), (r"\bTEA LIGHT\b", "Tealight"),
    (r"\bPOLKADOT\b", "Polka Dot"), (r"\bRETROSPOT\b", "Retro Spot"),
    (r"\bSPOTTY\b", "Spotted"), (r"\bW/\b", "with "),
    (r"\s+", " "),
]


def simple_name(description: str) -> str:
    """Friendlier display name: tidy casing, spell out jargon, drop filler."""
    name = description.strip()
    letters = [c for c in name if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        name = name.title()  # raw stock descriptions arrive in ALL CAPS
    for pat, rep in _REPLACEMENTS:
        name = re.sub(pat, rep, name, flags=re.IGNORECASE)
    # collapse consecutive duplicate words ("Bag Bag" -> "Bag")
    name = re.sub(r"\b(\w+)( \1\b)+", r"\1", name, flags=re.IGNORECASE)
    # trailing filler words and punctuation add nothing for a shopper
    name = re.sub(r"\s+(DESIGN|ASSORTED)$", "", name, flags=re.IGNORECASE)
    name = name.rstrip(". ").strip()
    name = name[:1].upper() + name[1:] if name else name
    words = name.split()
    if len(words) > 7:  # keep the distinctive head of very long stock names
        name = " ".join(words[:7])
    return name


# --------------------------------------------------------------------------
# Finer product types. Categories are broad (all kitchenware is "Kitchen &
# Dining"); types name the actual product (bread bin, lunch box, lip gloss).
# Types drive the two suggestion sections: alternatives share a type, and
# "goes well with" only pairs types listed in COMPATIBLE_TYPES, so a bread
# bin is never "similar" to a colander and a lunch bag pairs with lunch
# boxes, not with whatever is merely popular. First matching rule wins;
# unmatched products fall back to their category as the type.
_PHRASE_OVERRIDES = [("LIP GLOSS", "bath")]  # names a shorter keyword would misfile


def category_for(name: str) -> str:
    """Category key for a product name (keyword rules, first match wins)."""
    up = name.upper()
    for phrase, key in _PHRASE_OVERRIDES:
        if phrase in up:
            return key
    for key, _label, _kws in CATEGORIES:
        if any(p.search(up) for p in _PATTERNS[key]):
            return key
    return FALLBACK


PRODUCT_TYPES = [
    ("lunch_bag", "lunch bag", ["LUNCH BAG"]),
    ("jumbo_bag", "jumbo bag", ["JUMBO BAG", "JUMBO STORAGE BAG"]),
    ("lip_gloss", "lip gloss", ["LIP GLOSS"]),
    ("sticker", "sticker", ["STICKER"]),
    ("soap_holder", "soap holder", ["SOAP HOLDER", "SOAP DISH"]),
    ("flannel", "flannel", ["FLANNEL"]),
    ("bath_sponge", "bath sponge", ["BATH SPONGE", "SPONGE"]),
    ("soap", "soap", ["SOAP"]),
    ("bubble_bath", "bubble bath", ["BUBBLE"]),
    ("lunch_box", "lunch box", ["LUNCH BOX"]),
    ("bread_bin", "bread bin", ["BREAD BIN", "BREAD"]),
    ("cakestand", "cakestand", ["CAKESTAND", "CAKE STAND"]),
    ("cake_tin", "cake tin", ["CAKE TIN", "CAKE TINS"]),
    ("cake_cases", "cake cases", ["CAKE CASES", "CUPCAKE CASES", "MUFFIN CASES"]),
    ("teacup", "teacup & saucer", ["TEACUP", "CUP AND SAUCER"]),
    ("teapot", "teapot", ["TEAPOT"]),
    ("tea_plate", "tea plate", ["TEA PLATE", "TEA PLATES"]),
    ("mug", "mug", ["MUG"]),
    ("jug", "jug", ["JUG"]),
    ("apron", "apron", ["APRON"]),
    ("bunting", "bunting", ["BUNTING"]),
    ("tealight_holder", "tealight holder",
     ["T-LIGHT HOLDER", "TEALIGHT HOLDER", "TEA LIGHT HOLDER"]),
    ("candle", "candle", ["CANDLE"]),
    ("lantern", "lantern", ["LANTERN"]),
    ("cushion", "cushion", ["CUSHION"]),
    ("blanket", "blanket or throw", ["BLANKET", "THROW"]),
    ("towel", "towel", ["TOWEL"]),
    ("necklace", "necklace", ["NECKLACE"]),
    ("bracelet", "bracelet", ["BRACELET", "BANGLE"]),
    ("earrings", "earrings", ["EARRING"]),
    ("charm", "charm", ["CHARM"]),
    ("notebook", "notebook", ["NOTEBOOK"]),
    ("pen", "pen", ["PEN SET", "PEN"]),
    ("greeting_card", "greetings card", ["GREETING CARD", "BIRTHDAY CARD", " CARD"]),
    ("wrap", "gift wrap", ["WRAP"]),
    ("frame", "picture frame", ["FRAME"]),
    ("mirror", "mirror", ["MIRROR"]),
    ("clock", "clock", ["CLOCK"]),
    ("doormat", "doormat", ["DOORMAT"]),
    ("watering_can", "watering can", ["WATERING CAN"]),
    ("storage_tin", "storage tin", ["STORAGE TIN", " TIN"]),
    ("basket", "basket", ["BASKET"]),
    ("purse", "purse or wallet", ["PURSE", "WALLET"]),
    ("keyring", "keyring", ["KEYRING", "KEY FOB"]),
    ("doll", "doll", ["DOLL"]),
    ("teddy", "teddy bear", ["TEDDY"]),
]

_TYPE_PATTERNS = {key: [_kw_pattern(kw) for kw in kws]
                  for key, _label, kws in PRODUCT_TYPES}


def product_type(name: str) -> str:
    """Finer type key for a product name; falls back to 'cat:<category>'."""
    up = name.upper()
    for key, _label, _kws in PRODUCT_TYPES:
        if any(p.search(up) for p in _TYPE_PATTERNS[key]):
            return key
    return "cat:" + category_for(name)


def type_label(key: str) -> str:
    if key.startswith("cat:"):
        return category_label(key[4:])
    return dict((k, label) for k, label, _kws in PRODUCT_TYPES).get(key, key)


# Which types genuinely complete each other. A pairing is only suggested when
# real orders also support it; this list just says which pairs make sense.
COMPATIBLE_TYPES = {
    "lunch_bag": ["lunch_box"],
    "lunch_box": ["lunch_bag"],
    "bread_bin": ["storage_tin"],
    "cakestand": ["teacup", "teapot", "tea_plate", "cake_cases", "cake_tin"],
    "teapot": ["teacup", "tea_plate"],
    "teacup": ["teapot", "tea_plate", "cakestand"],
    "cake_tin": ["cake_cases", "apron"],
    "cake_cases": ["cake_tin", "cakestand", "apron"],
    "bath_sponge": ["soap", "soap_holder", "flannel", "bubble_bath"],
    "flannel": ["soap", "soap_holder", "bath_sponge", "bubble_bath"],
    "soap": ["flannel", "bath_sponge", "soap_holder"],
    "soap_holder": ["soap", "flannel"],
    "bubble_bath": ["flannel", "bath_sponge", "soap"],
    "necklace": ["bracelet", "earrings", "charm"],
    "bracelet": ["necklace", "earrings", "charm"],
    "earrings": ["necklace", "bracelet"],
    "charm": ["bracelet", "necklace"],
    "notebook": ["pen"],
    "pen": ["notebook"],
    "greeting_card": ["wrap"],
    "wrap": ["greeting_card"],
    "cushion": ["blanket"],
    "blanket": ["cushion"],
    "tealight_holder": ["candle", "lantern"],
    "candle": ["tealight_holder"],
    "mug": ["teacup"],
}
