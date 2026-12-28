/** Plays the last day: moves a position from where it is to 1, which is now. */

const WHOLE_DAY_TAKES = 8000;

export class Replay {
  #position = 1;
  #frame;
  #onMove;

  constructor(onMove) {
    this.#onMove = onMove;
  }

  get position() {
    return this.#position;
  }

  get isPlaying() {
    return this.#frame !== undefined;
  }

  get isNow() {
    return this.#position === 1;
  }

  moveTo(position) {
    this.stop();
    this.#position = position;
    this.#onMove();
  }

  play() {
    if (this.isNow) this.#position = 0;
    let last;
    const step = (time) => {
      this.#position = Math.min(this.#position + (time - (last ?? time)) / WHOLE_DAY_TAKES, 1);
      last = time;
      this.#frame = this.isNow ? undefined : requestAnimationFrame(step);
      this.#onMove();
    };
    this.#frame = requestAnimationFrame(step);
  }

  stop() {
    cancelAnimationFrame(this.#frame);
    this.#frame = undefined;
  }
}
