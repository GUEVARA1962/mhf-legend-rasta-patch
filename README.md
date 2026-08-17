# mhf-legend-rasta-patch

Rewrite the weapons that Legend Rasta NPCs can be given in *Monster Hunter
Frontier Z*.

[日本語版はこちら / Japanese version](README.ja.md)

Legend Rasta are the fourteen named NPC hunters you can contract at the Rasta
Bar. Each is locked to one weapon type and offers a fixed menu of twelve
weapons — five HR-tier, six G-rank, and one Sky Corridor weapon. This tool
rewrites the contents of that menu.

Weapon substitution is exact. Attack, reach, sharpness, element and status all
follow the substituted ID, evolution weapons included, at their final upgrade
stage.

## Status

| | |
|---|---|
| Substituting weapons in the twelve existing slots | works |
| Adding a thirteenth slot | does not work — the count lives outside `mhfdat.bin` |
| Giving a character a different weapon type | not viable — AI and animations are bound per character |

Verified against the Japanese MHF-Z client reporting version
`1.52.79_04d16dc4` (ZZ), running under Wine on Ubuntu 24.04 against a private
[Erupe](https://github.com/Mezeporta/Erupe) server. No server-side change is
required; the loadout table is entirely client-side.

## Requirements

- Python 3.10+
- A checkout of [FrontierTextHandler](https://github.com/Houmgaor/FrontierTextHandler),
  used for ECD decryption and JKR compression
- Your own `mhfdat.bin` from an MHF-Z client

No game files are distributed with this repository.

## Usage

Inspect the current table:

```bash
python3 rasta_patch.py --fth ../FrontierTextHandler -i mhfdat.bin --dump
```

Weapon names are shown if you point the tool at the CSVs that
FrontierTextHandler produces:

```bash
cd ../FrontierTextHandler
python3 main.py data/mhfdat.bin --xpath dat/weapons/melee/name
python3 main.py data/mhfdat.bin --xpath dat/weapons/ranged/name
```

Apply substitutions:

```bash
python3 rasta_patch.py --fth ../FrontierTextHandler \
    -i mhfdat.bin -o mhfdat.patched.bin \
    --names-melee  ../FrontierTextHandler/output/dat-weapons-melee-name.csv \
    --names-ranged ../FrontierTextHandler/output/dat-weapons-ranged-name.csv \
    examples/loadout.json
```

Then copy `mhfdat.patched.bin` over `dat/mhfdat.bin` in your client directory
and restart the game. Keep the original — the tool never writes in place, but
a wrong `mhfdat.bin` will break the client.

## Loadout files

A loadout file maps character names to slots to weapon IDs:

```json
{
  "keith": { "retsu": 16365 },
  "flora": { "hr1": 7948, "g": 8048 },
  "ria":   { "all":  16362 }
}
```

Character names: `flora`, `ginel`, `natasha`, `tiara`, `yuwell`, `flau`,
`taizou`, `ria`, `keith`, `chiruka`, `edward`, `leila`, `chloe`, `graham`.

Slot names:

| Slot | Meaning |
|------|---------|
| `hr1` … `hr5` | one HR-tier slot |
| `g1` … `g6` | one G-rank slot |
| `retsu` | the Sky Corridor slot |
| `hr`, `g` | every slot in that tier |
| `all` | all twelve slots |

Graham has no HR tier; his `retsu` slot holds a bespoke G-rank weapon rather
than a Sky Corridor one.

Weapon IDs are the `index` column of FrontierTextHandler's weapon name CSVs.
**Melee and ranged are separate ID spaces.** Natasha, Tiara and Yuwell take
IDs from the ranged CSV; everyone else takes them from the melee CSV. The tool
cannot detect a mismatch — you will simply get the wrong weapon.

## Safety

The tool decodes, patches, repacks, and then decodes the repacked file again,
comparing it against the patched plaintext before writing anything. If the
round trip does not match, nothing is written.

The array is located by byte signature and every record index is checked
against its expected character ID before any modification. On a client build
where the layout has shifted, the tool aborts rather than writing to a wrong
offset.

## How this was found

See [docs/table-format.md](docs/table-format.md) for the full record layout,
character ID map, record indices and the evidence behind the limitations.

The short version: the table is not indexed by character, so a character's
twelve loadouts are scattered across the array. Searching for a character's
five HR weapons as an adjacent group finds nothing, which sent the initial
search in the wrong direction. What worked was searching for the *armour* IDs
of the three characters added late in the game's life — Leila, Chloe and Graham
— whose values do not fit the arithmetic progression the original eleven follow.
Four armour pieces landing inside 128 bytes of each other is not a coincidence,
and that hit gave the record stride immediately.

## Licence

MIT — see [LICENSE](LICENSE).

This tool imports FrontierTextHandler at runtime for its cryptography and
compression primitives; that project is GPL-3.0. If you intend to redistribute
a combined work rather than the script alone, review how the two licences
interact before doing so.

*Monster Hunter Frontier* is © Capcom. Service ended in December 2019. This
repository contains no game assets, no decrypted game data and no
reimplementation of anything Capcom ships — only offsets, a field map, and a
script that edits a file you already own.
