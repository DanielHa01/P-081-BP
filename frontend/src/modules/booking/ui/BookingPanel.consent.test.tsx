import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '@/shared/theme/ThemeProvider';
import { useRideGateway } from '../api/RideProvider';
import type { RideObject } from '../api/ride.gateway';
import { BookingPanel } from './BookingPanel';

vi.mock(import('../api/RideProvider'), async (importOriginal) => ({ ...await importOriginal(), useRideGateway: vi.fn() }));
vi.mock('@/shared/config/env', () => ({ env: { vietmapTileKey: '' } }));

const callId = 'call-fixture';
const quoteId = 'quote-fixture';
const confirmationId = 'confirmation-fixture';
const hash = 'a'.repeat(64);
const summary = 'Đặt hộ người khác. Xe máy điện, 30.500 đồng theo giá mô phỏng của dự án.';
const pickup = { display_address: 'Ga Hà Nội', location: { lat: 21.02, lng: 105.84 } };
const dropoff = { display_address: 'Công viên Thống Nhất', location: { lat: 21.01, lng: 105.84 } };
const route = { provider: 'VIETMAP', travel_mode: 'TWO_WHEELER', distance_m: 2100, duration_s: 480 };
const car = { option_id: 'car', service_name: 'Ô tô 4 chỗ', vehicle_category: 'CAR', fare_vnd: 54500,
  fare_basis: 'PROJECT_DEMO', eta_s: 660, vehicle_ready: true };
const motorbike = { ...car, option_id: 'bike', service_name: 'Xe máy xanh', vehicle_category: 'MOTORBIKE',
  fare_vnd: 30500, eta_s: 120, route };

describe('BookingPanel consent', () => {
  it.each(['single match', 'spoken selection'] as const)('shows both addresses before route confirmation with %s', async (source) => {
    const hasSelection = source === 'spoken selection';
    const selectedPickup = { ...pickup, place_ref: 'place-pickup' };
    const selectedDropoff = { ...dropoff, place_ref: 'place-dropoff' };
    const candidateSets = {
      pickup: { candidates: [
        { candidate_id: 'pickup', label: pickup.display_address, address: selectedPickup },
        ...(hasSelection ? [{ candidate_id: 'other-pickup', label: 'Ga Long Biên' }] : []),
      ] },
      dropoff: { candidates: [
        { candidate_id: 'dropoff', label: dropoff.display_address, address: selectedDropoff },
        ...(hasSelection ? [{ candidate_id: 'other-dropoff', label: 'Cổng mặt đường' }] : []),
      ] },
    };
    const snapshot = (resolved: boolean) => ({
      call_session_id: callId, context_revision: resolved ? 2 : 0, status: 'ACTIVE',
      state_snapshot: {
        booking_for: 'SELF', current_quote_id: null,
        route: { pickup: resolved && hasSelection ? selectedPickup : null,
          dropoff: resolved && hasSelection ? selectedDropoff : null, confirmed: false },
        candidate_sets: resolved ? candidateSets : { pickup: null, dropoff: null },
        fallback: { manual_input_allowed: false },
      },
    });
    const getCall = vi.fn().mockResolvedValueOnce(snapshot(false)).mockResolvedValue(snapshot(true));
    const gateway = { getCall } as unknown as ReturnType<typeof useRideGateway>;
    vi.mocked(useRideGateway).mockReturnValue(gateway);
    const panel = (voiceRevision: number) => <MemoryRouter><ThemeProvider>
      <BookingPanel demo={false} desktopCall initialCallId={callId} voiceRevision={voiceRevision} />
    </ThemeProvider></MemoryRouter>;
    const view = render(panel(0));
    const trip = within(screen.getByRole('region', { name: 'Thông tin chuyến đi của bác' }));
    await trip.findByText('Chưa chọn điểm đến');
    await waitFor(() => expect(getCall).toHaveBeenCalledTimes(1));
    view.rerender(panel(1));

    expect(await trip.findByText(pickup.display_address)).toBeVisible();
    expect(await trip.findByText(dropoff.display_address)).toBeVisible();
    expect(screen.getByRole('region', { name: 'Thông tin đặt xe' })).toHaveAttribute('data-stage', 'call');
  });

  it.each(['restore', 'voice update'] as const)('shows the confirmed vehicle during quote loading on %s', async (source) => {
    const deadline = (seconds: number) => new Date(Date.now() + seconds * 1000).toISOString();
    let finishQuote!: (value: RideObject) => void;
    const quoteResponse = new Promise<RideObject>((resolve) => { finishQuote = resolve; });
    const confirmation = { call_session_id: callId, quote_id: quoteId, confirmation_request_id: confirmationId,
      idempotency_key: confirmationId, selected_option_id: 'bike', context_revision: 3, status: 'PENDING',
      summary_text: summary, summary_hash: hash, expires_at: deadline(180), amount_vnd: 30500,
      booking_for: 'OTHER', vehicle_category: 'MOTORBIKE', route, fare_basis: 'PROJECT_DEMO' };
    const quote = { call_session_id: callId, quote_id: quoteId, context_revision: 3, status: 'READY',
      expires_at: deadline(600), options: [car, motorbike], pickup, dropoff };
    let hasConfirmation = source === 'restore';
    const call = () => ({ call_session_id: callId, context_revision: 3, status: 'ACTIVE',
      state_snapshot: { booking_for: 'SELF', current_quote_id: quoteId,
        current_confirmation_request_id: hasConfirmation ? confirmationId : null,
        route: { pickup, dropoff, confirmed: true }, fallback: { manual_input_allowed: true } } });
    const gateway = {
      getCall: vi.fn(async () => call()),
      getQuote: vi.fn(() => hasConfirmation ? quoteResponse : Promise.resolve(quote)),
      getConfirmation: vi.fn(async () => confirmation),
      recordPresentation: vi.fn(async () => ({ confirmation_request_id: confirmationId,
        summary_hash: hash, channel: 'SCREEN', completed: true })),
      createBooking: vi.fn(() => new Promise<RideObject>(() => {})),
    };
    vi.mocked(useRideGateway).mockReturnValue(gateway as unknown as ReturnType<typeof useRideGateway>);
    const panel = (voiceRevision: number) => <MemoryRouter><ThemeProvider>
      <BookingPanel demo={false} initialCallId={callId} voiceRevision={voiceRevision} />
    </ThemeProvider></MemoryRouter>;
    const view = render(panel(0));
    if (source === 'voice update') {
      const radio = await screen.findByRole('radio', { name: /Ô tô 4 chỗ/ });
      fireEvent.click(radio);
      expect(radio).toBeChecked();
      hasConfirmation = true;
      view.rerender(panel(1));
    }
    await screen.findByRole('heading', { name: 'Bác xác nhận đặt chuyến này?' });
    expect(screen.getByText(summary)).toBeInTheDocument();
    expect(screen.getByText('Đặt hộ người khác')).toBeInTheDocument();
    expect(screen.getByText('2,1 km')).toBeInTheDocument();
    expect(screen.getByText('30.500 đ')).toBeInTheDocument();
    expect(screen.queryByText('Ô tô 4 chỗ')).not.toBeInTheDocument();
    if (source === 'restore') {
      expect(screen.getByText('Xe máy điện')).toBeInTheDocument();
      expect(screen.queryByText(/Đón trong/)).not.toBeInTheDocument();
    } else {
      expect(screen.getByText('Xe máy xanh')).toBeInTheDocument();
    }
    expect(screen.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeDisabled();
    expect(gateway.recordPresentation).not.toHaveBeenCalled();

    await act(async () => { finishQuote(quote); });
    expect(await screen.findByText('Xe máy xanh')).toBeInTheDocument();
    expect(screen.getByText('Đón trong ~2 phút')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled());
    expect(gateway.recordPresentation).toHaveBeenCalledTimes(1);
    expect(gateway.recordPresentation).toHaveBeenCalledWith(confirmationId, hash, 3, expect.any(String));

    const previousReads = gateway.getCall.mock.calls.length;
    let finishRefresh!: (value: ReturnType<typeof call>) => void;
    gateway.getCall.mockImplementationOnce(() => new Promise((resolve) => { finishRefresh = resolve; }));
    view.rerender(panel(2));
    await waitFor(() => expect(gateway.getCall).toHaveBeenCalledTimes(previousReads + 1));
    const button = screen.getByRole('button', { name: 'Xác nhận đặt xe' });
    expect(button).toBeEnabled();
    fireEvent.click(button);
    expect(gateway.createBooking).toHaveBeenCalledExactlyOnceWith(confirmationId, 3);
    await act(async () => finishRefresh({ ...call(), context_revision: 4 }));
    expect(gateway.getConfirmation).toHaveBeenCalledTimes(1);
  });
});
