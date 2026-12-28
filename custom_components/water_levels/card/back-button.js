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
  #goingBack;
  #listener = () => {
    if (stepsNow() >= this.#steps) return;
    this.#steps = stepsNow();
    this.#onBack(this.#steps);
  };

  /** `onBack` is told how many of the things that were opened are still to be open. */
  constructor(onBack) {
    this.#onBack = onBack;
  }

  opened() {
    if (!this.#steps) window.addEventListener('popstate', this.#listener);
    this.#steps += 1;
    history.pushState({ ...history.state, [OURS]: this.#steps }, '');
  }

  /** What was opened last is closed. The history follows, and `onBack` hears of it. */
  closedLast() {
    this.#goingBack = this.#goBack(1);
  }

  /** Resolves once the history is as it was before, so another dialog can add its own step. */
  async closed() {
    window.removeEventListener('popstate', this.#listener);
    // Two moves at once would go back too far
    await this.#goingBack;
    await this.#goBack(stepsNow());
  }

  async #goBack(steps) {
    if (!steps) return;
    await new Promise((resolve) => {
      window.addEventListener('popstate', resolve, { once: true });
      history.go(-steps);
    });
  }
}
