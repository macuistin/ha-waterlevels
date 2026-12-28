/** Keeps the large words over the gauge's picture in the room beside the names of the levels. */

const levelIn = (hero) => hero.querySelector('.words .level');

export class WordsRoom {
  #room;
  #scale = 1;

  /**
   * The level is made smaller until it fits in `room` pixels. It is measured, as a phone can
   * make all text larger than the stylesheet says. During a replay it never grows again, so
   * that it doesn't flicker as its digits change.
   */
  fit(hero, room) {
    if (room !== this.#room) this.#scale = 1;
    this.#room = room;
    hero.style.setProperty('--words-room', `${room}px`);
    this.#show(hero);
    const needed = levelIn(hero).scrollWidth;
    if (needed <= room) return;
    this.#scale *= room / needed;
    this.#show(hero);
  }

  #show(hero) {
    hero.style.setProperty('--level-scale', this.#scale.toFixed(3));
  }
}
