# Public download verification: delivered films

**Date:** 2026-11-29 19:09 UTC. **Performed from:** the agent sandbox, which is outside the production workspace.
Plain `curl` was used with no credentials: curl does not read GitHub tokens from the environment, and there is no
`.netrc`. The repository `Polybeesnetwork/honeycomb-Uniting` is **public**.

| Artifact | Route | HTTP | Bytes | sha256 | Matches the recorded value |
|---|---|---|---|---|---|
| STRATA-MEDIA-002 `07_final/final.mp4` | `https://api.github.com/repos/Polybeesnetwork/honeycomb-Uniting/contents/missions/STRATA-MEDIA-002/07_final/final.mp4?ref=arena/5ce9e0e6-honeycomb-uniting` with `Accept: application/vnd.github.raw` | **200** (no redirect) | **67,201,046** | `010b052d2441461baf7b71162dd4b634d4d373e6a29aa30ad1a8bdb1a7388daa` | **yes** (size and hash) |
| STRATA-MEDIA-001 `07_final/final.mp4` | same API route, path `missions/STRATA-MEDIA-001/07_final/final.mp4` | **200** | **63,440,430** | `e8775762eda8967f5560bc1287b2f631d4414d6c67d5bc06668dce0f4f94d610` | **yes** |

The downloaded STRATA-002 copy was also probed and fully decoded: h264 1920×1080, 2,202 video frames, AAC, duration
73.400 s, `ffmpeg -f null` decode clean.

## Browser link
`https://github.com/Polybeesnetwork/honeycomb-Uniting/raw/arena/5ce9e0e6-honeycomb-uniting/missions/STRATA-MEDIA-002/07_final/final.mp4`
- Verified: this URL answers **302** and redirects to `raw.githubusercontent.com/…/final.mp4`.
- Not verified from here: the sandbox's network policy blocks TLS to `raw.githubusercontent.com`
  (`SSL_ERROR_SYSCALL`), so the body could not be fetched through that redirect *from this sandbox*. That is a
  limit of the sandbox, not of GitHub. The API route above serves the same blob, and its bytes matched exactly.
  A normal browser or client follows the 302.

## Caveats
- These links point at the **working branch** `arena/5ce9e0e6-honeycomb-uniting`. If the branch is deleted or
  force-pushed, the links break. For long-term delivery: merge to `main`, or attach the files to a GitHub Release
  (the Release step was not done in this session).
- GitHub warns about files over 50 MB, and hard-rejects files over 100 MB in normal git. Both films are under 100 MB.
