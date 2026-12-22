import type { Locator } from '@playwright/test';

export function contrast(locator: Locator, kind: 'text' | 'focus' = 'text') {
  return locator.evaluate((node, kind) => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d')!;
    const parse = (color: string) => {
      if (!CSS.supports('color', color)) throw new Error(`Unsupported color ${color}`);
      if (color === 'transparent') return [0, 0, 0, 0];
      const rgb = color.match(/^rgba?\(([^)]+)\)$/)?.[1].match(/[\d.]+/g)?.map(Number);
      if (rgb) return [rgb[0], rgb[1], rgb[2], rgb[3] ?? 1];
      context.clearRect(0, 0, 1, 1);
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a / 255];
    };
    const blend = (top: number[], bottom: number[]) => top.slice(0, 3)
      .map((channel, i) => channel * top[3] + bottom[i] * (1 - top[3])).concat(1);
    const backgrounds = (style: CSSStyleDeclaration) => {
      const base = parse(style.backgroundColor);
      if (style.backgroundImage === 'none') return [base];
      const image = style.backgroundImage;
      if (!/^(linear|radial)-gradient\(/.test(image) || image.includes('url(')) {
        throw new Error(`Unsupported contrast background ${image}`);
      }
      const stops = image.match(/(?:rgba?|color|oklch|oklab|lch|lab)\([^()]+\)/g)?.map(parse);
      if (!stops || stops.length < 2) throw new Error(`No measurable gradient stops in ${image}`);
      // Check the least favorable stop and intermediate samples instead of treating a gradient as a solid.
      const samples = [stops[0]];
      for (let i = 1; i < stops.length; i += 1) {
        const left = stops[i - 1], right = stops[i];
        for (let step = 1; step <= 8; step += 1) {
          samples.push(left.map((channel, j) => channel + (right[j] - channel) * step / 8));
        }
      }
      if (base[3] === 0) return samples;
      return samples.map((sample) => {
        const opacity = sample[3] + base[3] * (1 - sample[3]);
        return sample.slice(0, 3).map((channel, i) =>
          (channel * sample[3] + base[i] * base[3] * (1 - sample[3])) / opacity).concat(opacity);
      });
    };
    const layers: number[][][] = [];
    for (let item: Element | null = kind === 'focus' ? node.parentElement : node; item; item = item.parentElement) {
      const layer = backgrounds(getComputedStyle(item));
      layers.unshift(layer);
      if (layer.every((color) => color[3] === 1)) break;
    }
    let grid = [[255, 255, 255, 1]];
    for (const layer of layers) grid = layer.flatMap((color) => grid.map((base) => blend(color, base)));
    const style = getComputedStyle(node);
    if (kind === 'focus' && (style.outlineStyle === 'none' || parseFloat(style.outlineWidth) < 2)) {
      throw new Error('Missing visible focus outline');
    }
    const ink = parse(kind === 'focus' ? style.outlineColor : style.color);
    const luminance = (rgb: number[]) => {
      const [r, g, b] = rgb.slice(0, 3).map((v) => {
        const srgb = v / 255;
        return srgb <= .04045 ? srgb / 12.92 : ((srgb + .055) / 1.055) ** 2.4;
      });
      return .2126 * r + .7152 * g + .0722 * b;
    };
    return Math.min(...grid.map((base) => {
      const [low, high] = [luminance(base), luminance(blend(ink, base))].sort((a, b) => a - b);
      return (high + .05) / (low + .05);
    }));
  }, kind);
}
