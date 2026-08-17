# The Legend Rasta loadout table

Everything below was derived from `mhfdat.bin` shipped with the Japanese
MHF-Z client reporting version `1.52.79_04d16dc4` (ZZ). Offsets refer to the
**decrypted, decompressed** plaintext (26,744,189 bytes), not the file on
disk.

## Locating the array

In the reference client the array begins at `0x1399d60`. Because that offset
will move between client builds, `rasta_patch.py` searches for a 12-byte
signature instead — Flora's first G-rank record, weapon `8048` followed by her
five armour IDs:

```
70 1f 06 16 a9 13 a2 13 3c 14 a2 13
```

The array base is then `hit - 0x38 - 60 * 0x70`. The result is checked by
walking every known record index and confirming the rasta ID byte matches.

## Record layout

175 records, 112 bytes (`0x70`) each. One record is **one selectable
loadout**, not one character — a Legend Rasta owns twelve of them scattered
across the array.

| Offset | Size | Meaning |
|--------|------|---------|
| `+0x04` | u16 | per-character constant; differs between characters |
| `+0x22` | u16 | per-character constant, purpose unknown |
| `+0x30` | u8  | **Legend Rasta ID** |
| `+0x31` | u8  | gender — `1` female, `0` male |
| `+0x32` | u16 | per-character constant, purpose unknown |
| `+0x34` | u16 | per-character constant, purpose unknown |
| `+0x36` | u16 | `1537` on every live record |
| `+0x38` | u16 | **weapon ID** |
| `+0x3A` | u16 | armour — head |
| `+0x3C` | u16 | armour — body |
| `+0x3E` | u16 | armour — arms |
| `+0x40` | u16 | armour — waist |
| `+0x42` | u16 | armour — legs |
| `+0x46` | u16 ×5 | constant `6` on every live record |

Writing a new value at `+0x38` changes the entry completely: name, attack,
reach, sharpness gauge, element and status all follow the ID. Verified by
substituting three different Sword and Shield weapons into Flora's first HR
slot and reading the values back off the equipment screen.

## Character IDs

`+0x30` is *not* a uint16. The low byte is the character ID and the high byte
is a gender flag, which is why a naive uint16 read produces the confusing pair
of ranges `0x0002…0x0015` and `0x0101…0x010f`.

| ID | Name | Weapon class | Weapon type |
|----|------|--------------|-------------|
| 1  | Flora   | melee  | Sword and Shield |
| 2  | Ginel   | melee  | Hammer |
| 3  | Natasha | ranged | Bow |
| 4  | Tiara   | ranged | Light Bowgun |
| 5  | Yuwell  | ranged | Heavy Bowgun |
| 6  | Flau    | melee  | Dual Swords |
| 7  | Taizou  | melee  | Gunlance |
| 8  | Ria     | melee  | Great Sword |
| 9  | Keith   | melee  | Long Sword |
| 10 | Chiruka | melee  | Hunting Horn |
| 11 | Edward  | melee  | Lance |
| 12 | Leila   | melee  | Tonfa |
| 15 | Chloe   | melee  | Slash Axe F |
| 21 | Graham  | melee  | Magnet Spike |

IDs 13, 14, 17–20 appear on isolated records with unrelated armour and are not
Legend Rasta.

## Record indices per character

| Character | HR (5) | G-rank (6) | Sky Corridor |
|-----------|--------|------------|--------------|
| Flora   | 0, 1, 2, 33, 34    | 60–65   | 138 |
| Ginel   | 3, 4, 5, 35, 36    | 66–71   | 139 |
| Natasha | 6, 7, 8, 37, 38    | 72–77   | 140 |
| Tiara   | 9, 10, 11, 39, 40  | 78–83   | 141 |
| Yuwell  | 12, 13, 14, 41, 42 | 84–89   | 142 |
| Flau    | 15, 16, 17, 43, 44 | 90–95   | 143 |
| Taizou  | 18, 19, 20, 45, 46 | 96–101  | 144 |
| Ria     | 21, 22, 23, 47, 48 | 102–107 | 145 |
| Keith   | 24, 25, 26, 49, 50 | 108–113 | 146 |
| Chiruka | 27, 28, 29, 51, 52 | 114–119 | 147 |
| Edward  | 30, 31, 32, 53, 54 | 120–125 | 148 |
| Leila   | 126–130            | 131–136 | 137 |
| Chloe   | 151–155            | 156–161 | 162 |
| Graham  | —                  | 168–173 | 174 |

The HR tier splits into a block of three (records 0–32) and a block of two
(33–54), which reads as Capcom having grown the tier from three entries to
five and appending the extra pair rather than reflowing the array.

Records 55–59 carry Edward's character ID (55) or an ID/gender combination
belonging to nobody (56–59), all with dummy armour. They sit exactly on the
boundary between the HR and G-rank blocks and look like a reservation for one
more character that never shipped.

## What cannot be done

**Adding entries does not work.** Copying a live record into slots 55–59 and
launching the client produced no change to the in-game list. The 5 + 6 + 1
structure is fixed outside this file — most likely in `mhfo.dll` (29 MB), which
has not been examined. Record 55 already carries Edward's ID and still fails to
appear, which is the clearest evidence available.

No pointer to the array was found in the header region or anywhere else in the
plaintext, at either 4-byte-aligned or unaligned positions, so relocating and
extending the array is not currently possible either.

**Weapon class cannot be crossed.** Melee and ranged names live in separate ID
spaces (17,568 and 4,223 entries). Writing a melee ID into Natasha's, Tiara's
or Yuwell's records resolves against the ranged table and yields the wrong
weapon. Beyond that, AI and animation are bound to the weapon type per
character — Flau uses True Demon Mode, Keith has a semi-infinite spirit gauge,
Graham uses magnetic approach — so giving a character a different weapon type
would require an animation and AI set that does not exist.

## What does work

All twelve slots on all fourteen characters accept any weapon ID from the
matching class, including evolution weapons at their final upgrade stage.
Substituting `真宝刀・天叢雲剣` (16365) into Keith's Sky Corridor slot produced
attack 2659, reach long, poison 1500, paralysis 350, purple sharpness and the
weapon's "skill expansion +1" property, all rendered correctly.

## Repacking

`mhfdat.bin` is ECD-encrypted (key index 4) wrapping JKR-LZ compression.
`FrontierTextHandler`'s `compress_jkr` defaults to HFI, so the LZ type must be
passed explicitly or the client will be handed a file in the wrong format.
26.7 MB compresses in roughly 40 seconds under CPython 3.12 on a desktop-class
CPU.

The 16-byte ECD header from the original file must be reused via
`encode_ecd_with_meta` to preserve the key index.
