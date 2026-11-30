# SVG Asset Engine — supported and unsupported features (SPAE v0.2)

Code: `spae/svg/{sanitize,asset,puppet,registry}.py`. Tests: `tests/test_v02.py` (sanitiser attacks, BIJAK hashes,
viseme mouth) plus the oracle comparison described below.

## Supported
| area | detail |
|---|---|
| Geometry | viewBox; preserveAspectRatio (meet / slice / none, all 9 alignments); nested `<g>` |
| Transforms | matrix, translate, scale, rotate(a [cx cy]), skewX, skewY (composed per element) |
| Paths | the full path grammar: M L H V C S Q T A Z, absolute and relative, compact numbers, arc flags |
| Shapes | rect (rx/ry), circle, ellipse, line, polyline, polygon |
| Reuse | `<use>` with local `#id` (cycle-safe), `<defs>` |
| Paint | hex (3/4/6/8 digits), rgb(), rgba(), hsl(), `currentColor`, a **59-name subset** of the CSS colour names; fill-rule; stroke width, linecap, linejoin, miterlimit, dasharray, dashoffset |
| Opacity | `opacity` (group layer), fill-opacity, stroke-opacity, display, visibility |
| Gradients | linear and radial; objectBoundingBox and userSpaceOnUse units; gradientTransform; spreadMethod; focal point; href stop inheritance; stop-opacity |
| Clipping | clip-path (clipPathUnits user / objectBoundingBox), clip-rule, transforms on the clip |
| Styling | presentation attributes, inline `style=""`, inheritance |
| Engine | anchors (fixed or part-bound), placement (anchor, scale, height/width fit, rotation, flips), puppet parts and motions from a rig JSON, recolouring map, viseme mouth replacement; the source file is never modified |

## Unsupported (removed by the sanitiser and listed in the asset report)
| feature | behaviour | workaround |
|---|---|---|
| `<text>`, `<tspan>`, `<textPath>` | removed | add labels with the edu `callout` / `equation` components or overlay text (Andika font) |
| `<filter>` (blur, drop shadow, …) | removed | the shape is drawn unfiltered. For shadows, bake them as shapes in the artwork |
| `<mask>` | removed | use `clip-path` (hard edge), or bake the effect |
| `<pattern>` | removed; fills referencing it use the url() fallback colour, otherwise no fill | flat colour or a gradient |
| `<marker>` | removed (no arrowheads on paths) | the edu `arrow` component |
| `<image>` (raster or external) | removed; nothing is ever fetched | none by design: rasters are out of scope for the vector pipeline |
| `<symbol>`, `<switch>`, `<font>`, `<view>`, `<cursor>`, `<metadata>` | removed | inline the content |
| CSS `<style>` sheets and classes | removed (security drop) | convert to presentation attributes (e.g. `svgo --enable=inlineStyles`) |
| SMIL `<animate*>`, `<set>`, `<discard>` | removed | animate with rig motions and timeline tracks instead |
| nested `<svg>` viewport | treated as a plain group (no own viewBox or clip); a warning is reported | flatten in an editor |
| CSS colour names outside the 59-name table | warning, drawn black | use hex |
| `vector-effect`, `paint-order`, `mix-blend-mode`, `isolation` | ignored | — |
| `%` lengths on shapes | resolved against the viewBox size (approximation) | absolute units |

## Security policy (deny by default)
- DOCTYPE / ENTITY declarations are rejected (XXE and entity expansion). Tested with `tests/svg_fixtures/xxe.svg` and `entity_bomb.svg`.
- `on*` event attributes are removed, along with `<script>`, `foreignObject`, `iframe`, `embed` and `object`.
- `href` may only reference local `#id`. External, `data:` and `javascript:` references are removed. The same applies to `url(...)` in attributes and styles; `@import` and `expression(` are removed.
- Size, node and depth caps: 2 MB, 20,000 nodes, depth 64.
- The engine has no resource loader at all, so an SVG cannot cause a network or file access.

## Rendering verification and oracle limitations
Our renderer was compared pixel-by-pixel with skia's built-in `SVGDOM` renderer as an *oracle*. That oracle is
another implementation, not a ground truth, and it has its own gaps, which are bugs in the oracle rather than in our renderer:
- It needs `xlink:href`, not plain `href`.
- It does not support `hsl()`.
- An objectBoundingBox `radialGradient` renders black.

`tests/svg_fixtures/features_oracle.svg` avoids these constructs. Results (self-assessed):
- `features_oracle.svg`: PSNR 20.94 dB. The entire residual is in the oracle's radial-gradient region.
- `hostile.svg`: identical to the oracle after sanitising (6 elements removed).
- All six BIJAK SVGs: pixel-identical to the oracle.

No browser engine (Chrome or Firefox) was available for a third reference.
