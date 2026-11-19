// Fullscreen for the graph panel with the browser's Fullscreen API (no dependency).
// Why the API and not a CSS overlay: the browser itself handles Escape, the panel
// really fills the screen, and Edge / Chrome / Firefox on Windows all support it.

/** The part of `document` we use; a parameter so tests can pass a fake. */
export interface FullscreenDocument {
  fullscreenElement: Element | null;
  exitFullscreen(): Promise<void>;
}

export function isFullscreen(element: Element | null, doc: FullscreenDocument = document): boolean {
  return element !== null && doc.fullscreenElement === element;
}

/** Enter fullscreen for `element`, or leave it if `element` is already fullscreen. */
export async function toggleFullscreen(
  element: HTMLElement,
  doc: FullscreenDocument = document,
): Promise<void> {
  if (isFullscreen(element, doc)) {
    await doc.exitFullscreen();
  } else {
    await element.requestFullscreen();
  }
}
