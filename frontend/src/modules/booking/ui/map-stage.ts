import { useLayoutEffect, type RefObject } from 'react';
import './map-stage.css';

/** The map covers the stage, while its camera and controls use the exposed pane. */
export function useMapStage(ref: RefObject<HTMLElement | null>, enabled = true) {
  useLayoutEffect(() => {
    if (!enabled) return;
    const pane = ref.current?.closest<HTMLElement>('[data-map-pane]');
    const stage = pane?.closest<HTMLElement>('[data-map-stage]');
    if (!pane || !stage) return;
    const media = window.matchMedia?.(stage.dataset.mapStage === 'operator' ? '(min-width: 1101px)' : '(min-width: 961px)');
    if (!media) return;
    const measure = () => {
      const outer = stage.getBoundingClientRect();
      const visible = pane.getBoundingClientRect();
      const active = media.matches && visible.width > 0 && visible.height > 0;
      pane.toggleAttribute('data-map-bleed', active);
      if (!active) return;
      pane.style.setProperty('--map-bleed-left', `${Math.max(0, visible.left - outer.left)}px`);
      pane.style.setProperty('--map-bleed-right', `${Math.max(0, outer.right - visible.right)}px`);
      pane.style.setProperty('--map-bleed-top', `${Math.max(0, visible.top - outer.top)}px`);
      pane.style.setProperty('--map-bleed-bottom', `${Math.max(0, outer.bottom - visible.bottom)}px`);
    };
    measure();
    const observer = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(measure);
    observer?.observe(pane);
    observer?.observe(stage);
    media.addEventListener?.('change', measure);
    return () => {
      observer?.disconnect();
      media.removeEventListener?.('change', measure);
      pane.removeAttribute('data-map-bleed');
    };
  }, [enabled, ref]);
}

export function visibleMapPane(node: HTMLElement) {
  return node.closest<HTMLElement>('[data-map-bleed]') ?? node;
}
