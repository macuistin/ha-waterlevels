/** Home Assistant's own dialog about one entity: asking for it, and hearing that it has closed. */

const MORE_INFO = 'ha-more-info-dialog';

/** Ask Home Assistant for the dialog about one entity. */
export function showMoreInfo(element, entityId) {
  const detail = { entityId };
  element.dispatchEvent(new CustomEvent('hass-more-info', { detail, bubbles: true, composed: true }));
}

const nextEvent = (type) =>
  new Promise((resolve) => {
    window.addEventListener(type, resolve, { once: true });
  });

/**
 * Resolves once that dialog has closed and taken its step out of the history. True where the
 * page is still the one it was opened on: a link in the dialog leads to another.
 */
export async function moreInfoClosed() {
  const page = location.pathname;
  let closed;
  do closed = await nextEvent('dialog-closed');
  while (closed.detail?.dialog !== MORE_INFO);
  // Closed by its cross, its step is only now being taken back
  if (history.state?.dialog === MORE_INFO) await nextEvent('popstate');
  return location.pathname === page;
}
