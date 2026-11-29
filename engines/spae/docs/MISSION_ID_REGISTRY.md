# Mission / production ID registry

The "STRATA-MEDIA-002" label could be reused by other productions or colonies. To avoid ambiguity, every production
gets a **globally unique canonical ID**. Existing repository paths are kept unchanged, so no links break.

| Canonical ID | Legacy ID / path (unchanged) | Title | Status | Final artifact (sha256) |
|---|---|---|---|---|
| `STRATA-MEDIA-001-C1-BEYONDGRIEF` | `STRATA-MEDIA-001` · `missions/STRATA-MEDIA-001/` | BEYOND GRIEF — If Your Heart Is Broken, Watch This | complete, immutable | `07_final/final.mp4` · 63,440,430 B · `e8775762…d610` |
| `STRATA-MEDIA-002-C2-SECONDCUP` | `STRATA-MEDIA-002` · `missions/STRATA-MEDIA-002/` | The Second Cup (2D cartoon) | complete, **immutable SPAE reference baseline** | `07_final/final.mp4` · 67,201,046 B · `010b052d…8daa` |
| `SPAE-HARVEST-001` | `engines/spae/` | SPAE v0.1 harvest (this work) | delivered v0.1 | — |
| `BIJAK-SPAE-DEMO-001` | `engines/spae/examples/bijak_count_apples/` | Let's Count the Apples (smoke test) | demo | `render/bijak_count_apples.mp4` · 10,351,158 B · `283069d3…a0b2` |

## Collision search performed (2026-11-29)
- Fetched every remote branch of `Polybeesnetwork/honeycomb-Uniting`, including `arena/57a548a7…` (COLONY-02,
  PR #1) and `arena/70663e3b…` (COL-11-BIJAK-FIRSTSTEP-001). Neither contains any `STRATA-MEDIA` reference.
- Searched GitHub code across the `Polybeesnetwork` organisation (`gh api search/code`, `q=STRATA-MEDIA org:Polybeesnetwork`)
  and listed the org's repos: **no other STRATA-MEDIA-002 production was found.**
- Limitation: code search only covers indexed default branches, and it cannot see private repos or productions that
  exist outside GitHub (Drive, other workspaces). The suffix scheme below makes collisions harmless even if one exists.

## Rules
1. Canonical ID = `<SERIES>-<NNN>-<COLONY/VARIANT>-<SHORTNAME>`. The SHORTNAME is upper-case letters only, with no
   spaces.
2. A timeline's `id` field must hold the canonical ID. The second_cup example uses `STRATA-MEDIA-002-C2-SECONDCUP`.
3. Legacy IDs remain valid as aliases inside their own folders. New documents should cite the canonical ID, and may
   add the legacy ID in parentheses.
4. Register a new production here **before** rendering. Record the final artifact's size and sha256 on delivery.
