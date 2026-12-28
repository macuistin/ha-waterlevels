/**
 * Lets the browser's or phone's back button close something that is open, as it closes
 * Home Assistant's own dialogs: opening adds a step to the history, and closing takes it back.
 */

const OURS = 'waterLevelsGauge';

const isOurStep = () => Boolean(history.state?.[OURS]);

export class BackButton {
  #onBack;
  #listener = () => {
    if (!isOurStep()) this.#onBack();
  };

  constructor(onBack) {
    this.#onBack = onBack;
  }

  opened() {
    history.pushState({ ...history.state, [OURS]: true }, '');
    window.addEventListener('popstate', this.#listener);
  }

  /** Resolves once the history is as it was before, so another dialog can add its own step. */
  async closed() {
    window.removeEventListener('popstate', this.#listener);
    if (!isOurStep()) return;
    await new Promise((resolve) => {
      window.addEventListener('popstate', resolve, { once: true });
      history.back();
    });
  }
}
