// Fullscreen helpers and fitToContainer, without a browser (fakes + headless Cytoscape).
import cytoscape from 'cytoscape';
import { describe, expect, it, vi } from 'vitest';
import type { NeighbourhoodResponse } from '../types';
import { isFullscreen, toggleFullscreen, type FullscreenDocument } from './fullscreen';
import { toElements } from './graphElements';
import { fitToContainer, runLayout } from './graphLayout';

function fakePanel() {
  return { requestFullscreen: vi.fn().mockResolvedValue(undefined) } as unknown as HTMLElement;
}

function fakeDocument(fullscreenElement: Element | null): FullscreenDocument {
  return { fullscreenElement, exitFullscreen: vi.fn().mockResolvedValue(undefined) };
}

describe('toggleFullscreen', () => {
  it('asks the browser to make the panel fullscreen when nothing is fullscreen', async () => {
    const panel = fakePanel();
    const doc = fakeDocument(null);
    await toggleFullscreen(panel, doc);
    expect(panel.requestFullscreen).toHaveBeenCalledOnce();
    expect(doc.exitFullscreen).not.toHaveBeenCalled();
  });

  it('leaves fullscreen when the panel is the fullscreen element', async () => {
    const panel = fakePanel();
    const doc = fakeDocument(panel);
    await toggleFullscreen(panel, doc);
    expect(doc.exitFullscreen).toHaveBeenCalledOnce();
    expect(panel.requestFullscreen).not.toHaveBeenCalled();
  });

  it('passes a refusal of the browser on to the caller', async () => {
    const panel = {
      requestFullscreen: vi.fn().mockRejectedValue(new TypeError('not allowed')),
    } as unknown as HTMLElement;
    await expect(toggleFullscreen(panel, fakeDocument(null))).rejects.toThrow('not allowed');
  });
});

describe('isFullscreen', () => {
  it('is true only for the element that is fullscreen', () => {
    const panel = fakePanel();
    expect(isFullscreen(panel, fakeDocument(panel))).toBe(true);
    expect(isFullscreen(panel, fakeDocument(null))).toBe(false);
    expect(isFullscreen(panel, fakeDocument(fakePanel()))).toBe(false);
    expect(isFullscreen(null, fakeDocument(null))).toBe(false);
  });
});

describe('fitToContainer', () => {
  it('changes only the view: node positions stay exactly as the layout made them', () => {
    const data: NeighbourhoodResponse = {
      nodes: ['c', 'a', 'b', 'd'].map((id, i) => ({
        id,
        label: id,
        type: 'Skill' as const,
        isCenter: i === 0,
      })),
      edges: ['a', 'b', 'd'].map((t) => ({
        source: 'c',
        target: t,
        type: 'RELATED_TO' as const,
        relationType: null,
      })),
    };
    const cy = cytoscape({ headless: true, elements: toElements(data) });
    runLayout(cy);
    const before = cy.nodes().map((n) => ({ ...n.position() }));
    fitToContainer(cy);
    fitToContainer(cy); // entering and leaving fullscreen
    expect(cy.nodes().map((n) => ({ ...n.position() }))).toEqual(before);
  });
});
