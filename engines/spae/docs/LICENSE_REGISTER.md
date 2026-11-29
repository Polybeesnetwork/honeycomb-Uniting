# SPAE v0.1: licence register

Recorded 2026-11-29 from installed package metadata (`importlib.metadata`, npm `package.json`) and upstream
licence files. "Metadata" means the licence field the package itself declares. Where that field is empty, the
upstream project licence is given and marked as such. This register is not legal advice. Have it reviewed before
commercial distribution.

## A. Vendored in this repository (redistributed)
| Asset | Path | Source | Licence | Notes |
|---|---|---|---|---|
| Inter Regular, Medium (TTF) | `assets/fonts/Inter-*.ttf` | @fontsource/inter 5.x (npm), WOFF2 → TTF via fontTools | **SIL OFL 1.1** | `LICENSE_Inter_OFL.txt`. Converted copies keep the OFL. The name "Inter" is not reserved |
| Cormorant Garamond MediumItalic, SemiBold | `assets/fonts/CormorantGaramond-*.ttf` | @fontsource/cormorant-garamond 5.x | **SIL OFL 1.1** | `LICENSE_CormorantGaramond_OFL.txt` |
| Andika Regular, Bold | `assets/fonts/Andika-*.ttf` | @fontsource/andika **5.3.0** (metadata `OFL-1.1`), © SIL International | **SIL OFL 1.1** | `LICENSE_Andika_OFL.txt`. Designed for literacy and beginning readers, which suits BIJAK. **Reserved Font Name "Andika"**: modified versions must be renamed. SPAE uses only format conversion (WOFF2 → TTF, latin subset as shipped by fontsource) |
| SPAE source code | `spae/`, `tools/`, `tests/`, `schemas/` | Written in this session; harvested from STRATA-MEDIA-001/002 code written in earlier sessions of this mission | Same licence as the repository (no LICENSE file at repo root at time of writing; **owner to decide**) | No third-party code copied |
| Character, scene and timeline specs; example art | `examples/` | Original, procedural | as above | No external images, no traced artwork |
| Narration WAVs (BIJAK n1, n2; Malay probe) | `examples/*/vo`, `examples/probes` | Platform text-to-speech tool (Arena `generate_speech`) | Use under the platform's terms. **Not independently verified** | Synthetic voices; **no real-person voice clone** |
| STRATA-002 narration (referenced, not copied) | `missions/STRATA-MEDIA-002/03_audio/vo` | Same TTS tool | as above | |
| Music, Foley, ambience | generated at build time | `spae.audio` synthesis (sine and partials, filtered noise) | Original output, no samples | **No copyrighted music** |

## B. Runtime dependencies (installed, not redistributed)
| Package | Version | Licence (metadata / upstream) | How SPAE uses it |
|---|---|---|---|
| skia-python | 144.1 | BSD (classifier); upstream skia: BSD-3-Clause | CPU raster drawing |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | arrays, DSP |
| scipy | 1.17.1 | BSD (classifier) | filters, FFT convolution |
| Pillow | 13.0.0 | MIT-CMU | PNG/JPEG stills, contact sheets |
| pyloudnorm | 0.2.0 | MIT | BS.1770 loudness |
| pocketsphinx | 5.1.1 | BSD (classifier); bundled en-US acoustic model under the CMU Sphinx BSD-style licence | forced alignment |
| jsonschema | 4.26.0 | MIT | spec validation |
| fonttools (+ brotli 1.2.1, MIT) | 4.69.1 | MIT | WOFF2 → TTF (setup only) |
| imageio-ffmpeg | 0.8.2 | wrapper BSD-2-Clause. **The bundled ffmpeg binary (n9.0.2 static) is a GPL build (includes libx264)** | encoding and decoding via **subprocess** (no linking) |
| @ffprobe-installer/linux-x64 (npm) | 5.2.0 | **GPL-3.0** | probing via subprocess |
| pytest | 9.2.0 | MIT | tests |
| GL/EGL stubs | generated | Original, trivial generated code | see SKIA_GL_STUB_WORKAROUND.md |

### Notes on GPL tools
SPAE runs ffmpeg and ffprobe as separate executables and does not link them. Encoded MP4 output is not covered by
the GPL. If you redistribute a container image that *includes* these binaries, you must meet GPL obligations
(provide or offer corresponding source). H.264 patent licensing (MPEG LA / Via LA) is the distributor's
responsibility for commercial products.

## C. Output provenance statement (for BIJAK / STRATA releases)
Every visual is procedural vector animation drawn by SPAE code. Every sound is synthesised, or is synthetic TTS
narration. Fonts are OFL. There is no stock footage, no AI-generated video, no copyrighted music and no real-person
voice clone.
