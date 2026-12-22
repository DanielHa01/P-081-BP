import { afterEach, describe, expect, it, vi } from 'vitest';
import { defaultPositionPolicy, findPickupPosition, reusablePosition } from './pickup-position';

const position = (age: number, accuracy: number) => ({
  coords: { latitude: 21.03, longitude: 105.85, accuracy }, timestamp: Date.now() - age,
}) as GeolocationPosition;
const policy = () => defaultPositionPolicy;

afterEach(() => vi.useRealTimers());

describe('pickup position', () => {
  it('takes a valid ordinary fix immediately according to the current backend limits', async () => {
    const limits = { maxAge: 91_000, maxAccuracy: 35, futureSkew: 5000 };
    const cached = position(90_000, 35);
    const request = vi.fn((success: PositionCallback) => success(cached));
    expect(reusablePosition(cached, limits)).toBe(true);
    expect(reusablePosition(position(92_000, 20), limits)).toBe(false);
    expect(reusablePosition(position(0, 36), limits)).toBe(false);
    const result = await findPickupPosition({ getCurrentPosition: request } as unknown as Geolocation,
      new AbortController().signal, () => limits);
    expect(result).toEqual({ position: cached });
    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenLastCalledWith(expect.any(Function), expect.any(Function),
      expect.objectContaining({ enableHighAccuracy: false, maximumAge: limits.maxAge }));
  });

  it('bounds an unanswered native request without opening another prompt', async () => {
    vi.useFakeTimers();
    const request = vi.fn();
    const pending = findPickupPosition({ getCurrentPosition: request } as unknown as Geolocation, new AbortController().signal, policy);
    await vi.advanceTimersByTimeAsync(12_000);
    expect(await pending).toMatchObject({ failure: 'TIMEOUT' });
    expect(request).toHaveBeenCalledTimes(1);
  });

  it('cancels pending acquisition on editing or leaving and ignores a late device callback', async () => {
    const controller = new AbortController();
    const request = vi.fn();
    const pending = findPickupPosition({ getCurrentPosition: request } as unknown as Geolocation, controller.signal, policy);
    const aborted = expect(pending).rejects.toHaveProperty('name', 'AbortError');
    controller.abort();
    request.mock.calls[0][0](position(0, 20));
    await aborted;
    expect(request).toHaveBeenCalledTimes(1);
  });

  it('starts the acquisition budget after a prompt is granted', async () => {
    vi.useFakeTimers();
    const permission = Object.assign(new EventTarget(), { state: 'prompt' });
    const request = vi.fn();
    const pending = findPickupPosition({ getCurrentPosition: request } as unknown as Geolocation,
      new AbortController().signal, policy, permission as unknown as PermissionStatus);
    const completed = vi.fn();
    void pending.then(completed);
    await vi.advanceTimersByTimeAsync(20_000);
    expect(completed).not.toHaveBeenCalled();
    permission.state = 'granted';
    permission.dispatchEvent(new Event('change'));
    await vi.advanceTimersByTimeAsync(12_001);
    expect(await pending).toMatchObject({ failure: 'TIMEOUT' });
    expect(request).toHaveBeenCalledTimes(1);
  });

  it('settles a denied prompt without another native request', async () => {
    const permission = Object.assign(new EventTarget(), { state: 'prompt' });
    const request = vi.fn();
    const pending = findPickupPosition({ getCurrentPosition: request } as unknown as Geolocation,
      new AbortController().signal, policy, permission as unknown as PermissionStatus);
    permission.state = 'denied';
    permission.dispatchEvent(new Event('change'));
    expect(await pending).toMatchObject({ failure: 'DENIED' });
    expect(request).toHaveBeenCalledTimes(1);
  });
});
