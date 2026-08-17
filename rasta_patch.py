#!/usr/bin/env python3
"""
rasta_patch.py - Rewrite Legend Rasta equipment loadouts in Monster Hunter
Frontier Z's mhfdat.bin.

Locates the Legend Rasta loadout table by byte signature, applies weapon /
armour ID substitutions described by a JSON file, and repacks the result
(JKR-LZ compression + ECD encryption) so the client accepts it.

Requires a checkout of FrontierTextHandler for the crypto and compression
primitives:  https://github.com/Houmgaor/FrontierTextHandler

  python3 rasta_patch.py --fth ../FrontierTextHandler \
      -i mhfdat.bin -o mhfdat.patched.bin examples/loadout.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Table geometry (verified against MHF-Z v1.52.79, JP, ZZ client)
# ---------------------------------------------------------------------------

STRIDE = 0x70          # 112 bytes per record
RECORD_COUNT = 175     # total records in the array

OFF_RASTA_ID = 0x30    # uint8  - Legend Rasta identifier
OFF_GENDER = 0x31      # uint8  - 1 = female, 0 = male
OFF_WEAPON = 0x38      # uint16 - weapon ID
OFF_ARMOUR = 0x3A      # uint16 x5 - head, body, arms, waist, legs
OFF_TAIL = 0x46        # uint16 x5 - constant 6 across every live record

# Record 60 = Flora's first G-rank entry. Weapon 8048 followed by her five
# armour pieces gives a 12-byte signature that is unique in the plaintext.
ANCHOR_RECORD = 60
ANCHOR = b"".join(
    v.to_bytes(2, "little") for v in (8048, 5638, 5033, 5026, 5180, 5026)
)

# Slot layout: every Legend Rasta owns 5 HR + 6 G-rank + 1 Sky Corridor
# ("retsu") entry, except Graham who has no HR tier and carries a bespoke
# G-rank weapon in place of the retsu slot.
SLOTS: dict[str, dict] = {
    "flora":   {"id": 1,  "class": "melee",  "hr": [0, 1, 2, 33, 34],        "g": list(range(60, 66)),   "retsu": 138},
    "ginel":   {"id": 2,  "class": "melee",  "hr": [3, 4, 5, 35, 36],        "g": list(range(66, 72)),   "retsu": 139},
    "natasha": {"id": 3,  "class": "ranged", "hr": [6, 7, 8, 37, 38],        "g": list(range(72, 78)),   "retsu": 140},
    "tiara":   {"id": 4,  "class": "ranged", "hr": [9, 10, 11, 39, 40],      "g": list(range(78, 84)),   "retsu": 141},
    "yuwell":  {"id": 5,  "class": "ranged", "hr": [12, 13, 14, 41, 42],     "g": list(range(84, 90)),   "retsu": 142},
    "flau":    {"id": 6,  "class": "melee",  "hr": [15, 16, 17, 43, 44],     "g": list(range(90, 96)),   "retsu": 143},
    "taizou":  {"id": 7,  "class": "melee",  "hr": [18, 19, 20, 45, 46],     "g": list(range(96, 102)),  "retsu": 144},
    "ria":     {"id": 8,  "class": "melee",  "hr": [21, 22, 23, 47, 48],     "g": list(range(102, 108)), "retsu": 145},
    "keith":   {"id": 9,  "class": "melee",  "hr": [24, 25, 26, 49, 50],     "g": list(range(108, 114)), "retsu": 146},
    "chiruka": {"id": 10, "class": "melee",  "hr": [27, 28, 29, 51, 52],     "g": list(range(114, 120)), "retsu": 147},
    "edward":  {"id": 11, "class": "melee",  "hr": [30, 31, 32, 53, 54],     "g": list(range(120, 126)), "retsu": 148},
    "leila":   {"id": 12, "class": "melee",  "hr": list(range(126, 131)),    "g": list(range(131, 137)), "retsu": 137},
    "chloe":   {"id": 15, "class": "melee",  "hr": list(range(151, 156)),    "g": list(range(156, 162)), "retsu": 162},
    "graham":  {"id": 21, "class": "melee",  "hr": [],                       "g": list(range(168, 174)), "retsu": 174},
}

WEAPON_TYPE = {
    "flora": "Sword and Shield", "flau": "Dual Swords", "ria": "Great Sword",
    "keith": "Long Sword", "ginel": "Hammer", "chiruka": "Hunting Horn",
    "edward": "Lance", "taizou": "Gunlance", "chloe": "Slash Axe F",
    "leila": "Tonfa", "graham": "Magnet Spike",
    "tiara": "Light Bowgun", "yuwell": "Heavy Bowgun", "natasha": "Bow",
}


# ---------------------------------------------------------------------------
# FrontierTextHandler bridge
# ---------------------------------------------------------------------------

def load_fth(path: Path):
    """Import crypto/compression helpers from a FrontierTextHandler checkout."""
    if not (path / "src" / "crypto.py").exists():
        raise SystemExit(f"FrontierTextHandler not found at {path}")
    sys.path.insert(0, str(path))
    from src.crypto import decode_ecd, encode_ecd_with_meta  # noqa: E402
    from src.jkr_compress import compress_jkr  # noqa: E402
    from src.jkr_decompress import CompressionType, decompress_jkr  # noqa: E402
    return decode_ecd, encode_ecd_with_meta, compress_jkr, decompress_jkr, CompressionType


# ---------------------------------------------------------------------------
# Table access
# ---------------------------------------------------------------------------

def find_table(plain: bytes) -> int:
    """Return the file offset of record 0, located via the Flora signature."""
    hits = []
    start = plain.find(ANCHOR)
    while start >= 0:
        hits.append(start)
        start = plain.find(ANCHOR, start + 1)
    if len(hits) != 1:
        raise SystemExit(
            f"expected exactly one anchor match, found {len(hits)} "
            f"({[hex(h) for h in hits]}) - client version may differ"
        )
    base = hits[0] - OFF_WEAPON - ANCHOR_RECORD * STRIDE
    if base < 0:
        raise SystemExit("anchor found too early in file")
    return base


def verify_table(plain: bytes, base: int) -> None:
    """Sanity-check the located array against the known rasta ID layout."""
    for name, spec in SLOTS.items():
        for rec in spec["hr"] + spec["g"] + [spec["retsu"]]:
            got = plain[base + rec * STRIDE + OFF_RASTA_ID]
            if got != spec["id"]:
                raise SystemExit(
                    f"verification failed: record {rec} has rasta id {got}, "
                    f"expected {spec['id']} for {name}"
                )
    print(f"table verified at {base:#x} "
          f"({RECORD_COUNT} records x {STRIDE} bytes)")


def read_u16(buf: bytes, off: int) -> int:
    return int.from_bytes(buf[off:off + 2], "little")


def write_u16(buf: bytearray, off: int, value: int) -> None:
    if not 0 <= value <= 0xFFFF:
        raise SystemExit(f"value {value} out of uint16 range")
    buf[off:off + 2] = value.to_bytes(2, "little")


# ---------------------------------------------------------------------------
# Name resolution (optional)
# ---------------------------------------------------------------------------

def load_names(csv_path: Path) -> dict[int, str]:
    if not csv_path.exists():
        return {}
    with csv_path.open(encoding="utf-8") as fh:
        return {int(r["index"]): r["source"] for r in csv.DictReader(fh)}


# ---------------------------------------------------------------------------
# Patch application
# ---------------------------------------------------------------------------

def apply_loadout(plain: bytearray, base: int, loadout: dict,
                  names: dict[str, dict[int, str]]) -> int:
    changes = 0
    for who, slots in loadout.items():
        key = who.lower()
        if key not in SLOTS:
            raise SystemExit(f"unknown Legend Rasta '{who}'")
        spec = SLOTS[key]
        table = names.get(spec["class"], {})

        for slot, weapon_id in slots.items():
            records = resolve_slot(key, spec, slot)
            for rec in records:
                off = base + rec * STRIDE + OFF_WEAPON
                before = read_u16(plain, off)
                if before == weapon_id:
                    continue
                write_u16(plain, off, weapon_id)
                changes += 1
                old = table.get(before, "?")
                new = table.get(weapon_id, "?")
                print(f"  {key:8s} rec{rec:<4d} {before:6d} -> {weapon_id:<6d} "
                      f"{old} -> {new}")
    return changes


def resolve_slot(name: str, spec: dict, slot: str) -> list[int]:
    """Map a slot name from the JSON file onto record indices."""
    slot = slot.lower()
    if slot == "retsu":
        return [spec["retsu"]]
    if slot == "all":
        return spec["hr"] + spec["g"] + [spec["retsu"]]
    for tier in ("hr", "g"):
        if slot == tier:
            return spec[tier]
        if slot.startswith(tier) and slot[len(tier):].isdigit():
            index = int(slot[len(tier):]) - 1
            if not 0 <= index < len(spec[tier]):
                raise SystemExit(
                    f"{name}: slot '{slot}' out of range "
                    f"({tier} has {len(spec[tier])} entries)"
                )
            return [spec[tier][index]]
    raise SystemExit(f"{name}: unrecognised slot '{slot}'")


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def dump_table(plain: bytes, base: int, names: dict[str, dict[int, str]]) -> None:
    for who, spec in SLOTS.items():
        table = names.get(spec["class"], {})
        print(f"\n== {who} (id {spec['id']}, {WEAPON_TYPE[who]}, {spec['class']})")
        for label, records in (("HR", spec["hr"]), ("G", spec["g"]),
                               ("retsu", [spec["retsu"]])):
            for n, rec in enumerate(records, 1):
                wid = read_u16(plain, base + rec * STRIDE + OFF_WEAPON)
                tag = f"{label}{n}" if label != "retsu" else "retsu"
                print(f"   {tag:<6s} rec{rec:<4d} {wid:6d}  {table.get(wid, '')}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("loadout", nargs="?", type=Path,
                    help="JSON file describing the substitutions")
    ap.add_argument("--fth", type=Path, required=True,
                    help="path to a FrontierTextHandler checkout")
    ap.add_argument("-i", "--input", type=Path, default=Path("mhfdat.bin"),
                    help="original mhfdat.bin (default: ./mhfdat.bin)")
    ap.add_argument("-o", "--output", type=Path,
                    help="patched output file")
    ap.add_argument("--names-melee", type=Path,
                    default=Path("dat-weapons-melee-name.csv"),
                    help="optional CSV from FrontierTextHandler for melee names")
    ap.add_argument("--names-ranged", type=Path,
                    default=Path("dat-weapons-ranged-name.csv"),
                    help="optional CSV from FrontierTextHandler for ranged names")
    ap.add_argument("--dump", action="store_true",
                    help="print the current loadout table and exit")
    args = ap.parse_args()

    decode_ecd, encode_ecd_with_meta, compress_jkr, decompress_jkr, CT = load_fth(args.fth)

    raw = args.input.read_bytes()
    plain = bytearray(decompress_jkr(decode_ecd(raw)))
    print(f"decoded {args.input} -> {len(plain):,} bytes plaintext")

    base = find_table(plain)
    verify_table(plain, base)

    names = {
        "melee": load_names(args.names_melee),
        "ranged": load_names(args.names_ranged),
    }
    if not names["melee"]:
        print("note: melee name CSV not found, IDs will be shown without names")

    if args.dump:
        dump_table(plain, base, names)
        return

    if args.loadout is None:
        ap.error("a loadout file is required unless --dump is given")
    if args.output is None:
        ap.error("-o/--output is required when patching")

    loadout = json.loads(args.loadout.read_text(encoding="utf-8"))
    loadout.pop("_comment", None)

    print("applying substitutions:")
    changes = apply_loadout(plain, base, loadout, names)
    if changes == 0:
        print("nothing to do - file already matches the requested loadout")
        return

    meta = raw[:16]
    packed = encode_ecd_with_meta(compress_jkr(bytes(plain), CT.LZ), meta)

    # Round-trip before writing: a corrupt mhfdat.bin bricks the client.
    if decompress_jkr(decode_ecd(packed)) != bytes(plain):
        raise SystemExit("round-trip verification failed, refusing to write")

    args.output.write_bytes(packed)
    print(f"{changes} record(s) changed")
    print(f"wrote {args.output} ({len(packed):,} bytes)")


if __name__ == "__main__":
    main()
