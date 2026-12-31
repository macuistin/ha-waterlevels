/** Go to another page of Home Assistant, the way its own links do, with no reload. */
export function goToPage(path) {
  history.pushState(null, '', path);
  window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
}
