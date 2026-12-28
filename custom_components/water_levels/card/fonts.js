/** Barlow, the lettering of the cards (SIL Open Font Licence, see fonts/OFL.txt). */

const FACES = [
  { family: 'Water Levels Barlow', weight: '400', file: 'Barlow-400.woff2' },
  { family: 'Water Levels Barlow', weight: '600', file: 'Barlow-600.woff2' },
  { family: 'Water Levels Barlow Condensed', weight: '700', file: 'BarlowCondensed-700.woff2' },
];

/** A font named in a shadow root's own style is ignored, so the page has to hold them. */
export function loadFonts() {
  for (const { family, weight, file } of FACES) {
    const source = `url(${new URL(`./fonts/${file}`, import.meta.url)}) format("woff2")`;
    document.fonts.add(new FontFace(family, source, { weight, display: 'swap' }));
  }
}
