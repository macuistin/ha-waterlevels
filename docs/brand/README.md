# Brand sources

`icon.svg`, `logo.svg` and `dark_logo.svg` are the sources for the PNGs in
`custom_components/water_levels/brand/`, which Home Assistant and HACS show for the
integration. The logo text is Barlow Condensed SemiBold, drawn as paths in the SVGs so rendering needs no font.

| File | Size |
| --- | --- |
| `icon.png` / `icon@2x.png` | 256 × 256 / 512 × 512 |
| `logo.png` / `logo@2x.png` | 128 / 256 high, 582 / 1164 wide |
| `dark_logo.png` / `dark_logo@2x.png` | as the logo, for dark themes |

To regenerate, render each SVG to PNG at the `@2x` size with a transparent background
(for example in a headless browser), trim the logo to its content, and scale it to half
for the plain file.
