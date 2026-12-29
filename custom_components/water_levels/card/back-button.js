/**
 * Lets the browser's or phone's back button close what is open, the last opened first, as it
 * closes Home Assistant's own dialogs: opening adds a step to the history, and closing takes
 * it back.
 */

const OURS = 'waterLevelsGauge';

const stepsNow = () => history.state?.[OURS] ?? 0;

export class BackButton {
  #onBack;
  #steps = 0;
  /** Steps of an earlier gauge, left where a link led away from it. */
  #before = 0;
  #goingBack;
  #listener = () => {
    // Home Assistant's own dialog, open over what is ours, has a step after it
    if (history.state?.dialog || this.#stepsLeft >= this.#steps) return;
    this.#steps = this.#stepsLeft;
    this.#onBack(this.#steps);
  };

  /** `onBack` is told how many of the things that were opened are still to be open. */
  constructor(onBack) {
    this.#onBack = onBack;
  }

  get #stepsLeft() {
    return Math.max(stepsNow() - this.#before, 0);
  }

  opened() {
    if (!this.#steps) {
      this.#before = stepsNow();
      window.addEventListener('popstate', this.#listener);
    }
    this.#steps += 1;
    history.pushState({ ...history.state, [OURS]: this.#before + this.#steps }, '');
  }

  /** What was opened last is closed. The history follows, and `onBack` hears of it. */
  closedLast() {
    this.#goingBack = this.#goBack(1);
  }

  /** Hear no more of the history, and leave it as it is. */
  forget() {
    window.removeEventListener('popstate', this.#listener);
  }

  /** Resolves once the history is as it was before. */
  async closed() {
    this.forget();
    // Two moves at once would go back too far
    await this.#goingBack;
    await this.#goBack(this.#stepsLeft);
  }

  async #goBack(steps) {
    if (!steps) return;
    await new Promise((resolve) => {
      window.addEventListener('popstate', resolve, { once: true });
      history.go(-steps);
    });
  }
}
