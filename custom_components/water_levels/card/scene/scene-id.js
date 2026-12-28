/** Names for the gradients of a picture: a page may show many pictures, and ids are shared. */

let scenes = 0;

export function newSceneId() {
  scenes += 1;
  return `river-${scenes}`;
}
