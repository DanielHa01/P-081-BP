import { StrictMode } from 'react';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { VoicePanel } from './VoicePanel';

describe('voice stage lifecycle', () => {
  afterEach(() => vi.unstubAllGlobals());
  it('connects under StrictMode and resumes after suspension', async () => {
    const view = render(<StrictMode><VoicePanel demo callId="demo-call" /></StrictMode>);
    await waitFor(() => expect(screen.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toBeInTheDocument());
    view.rerender(<StrictMode><VoicePanel demo callId="demo-call" suspended /></StrictMode>);
    view.rerender(<StrictMode><VoicePanel demo callId="demo-call" /></StrictMode>);
    await waitFor(() => expect(screen.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toBeInTheDocument());
    view.unmount();
  });
  it('distinguishes an existing REST call from unavailable voice', () => {
    render(<VoicePanel demo={false} callId="server-call" />);
    expect(screen.getByText('Thoại chưa sẵn sàng')).toBeInTheDocument();
    expect(screen.getByText(/microphone chưa được kết nối/)).toBeInTheDocument();
    expect(screen.queryByText('Đang chờ')).not.toBeInTheDocument();
  });
  it('reports live microphone capture while the assistant speaks', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
    const onMicCaptureChange = vi.fn();
    let listener: (event: unknown) => void = () => {};
    const makeLiveTransport = () => ({ connect: async () => {}, disconnect: () => {},
      stopPlayback: () => {}, interrupt: async () => {},
      onEvent: (callback: (event: unknown) => void) => { listener = callback; return () => {}; },
    });
    const props = { demo: false, callId: 'server-call', desktopCall: true, inlineControls: true, audible: true,
      makeLiveTransport, onMicCaptureChange };
    const view = render(<VoicePanel {...props} />);
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Bật microphone' })); });
    let seq = 0;
    const send = (type: string, data = {}) => {
      seq += 1;
      act(() => listener({ version: 1, callId: 'server-call', eventId: String(seq), seq, type, ...data }));
    };
    send('session.ready');
    expect(onMicCaptureChange).toHaveBeenLastCalledWith(false);
    send('mic.state', { enabled: true, capturing: true });
    send('agent.speaking');
    expect(onMicCaptureChange).toHaveBeenLastCalledWith(true);
    expect(view.container.querySelector('.pet-mic-stage')).toHaveAttribute('data-wave-source', 'operator');
    view.rerender(<VoicePanel {...props} customerSpeaking />);
    expect(view.container.querySelector('.pet-mic-stage')).toHaveAttribute('data-wave-source', 'customer');
    send('mic.state', { enabled: false, capturing: false });
    expect(onMicCaptureChange).toHaveBeenLastCalledWith(false);
  });
  it('keeps received-turn feedback independent of microphone recovery in the compact call', async () => {
    const statusTarget = document.createElement('div');
    const onProcessingChange = vi.fn();
    const setMicrophone = vi.fn();
    let listener: (event: unknown) => void = () => {};
    const makeLiveTransport = () => ({ connect: async () => {}, disconnect: () => {},
      stopPlayback: () => {}, interrupt: async () => {}, setMicrophone,
      onEvent: (callback: (event: unknown) => void) => { listener = callback; return () => {}; },
    });
    document.body.append(statusTarget);
    try {
      render(<VoicePanel demo={false} compact callId="server-call" makeLiveTransport={makeLiveTransport}
        statusTarget={statusTarget} onProcessingChange={onProcessingChange} />);
      await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Bật microphone' })); });
      let seq = 0;
      const send = (type: string, data = {}) => act(() => {
        seq += 1;
        listener({ version: 1, callId: 'server-call', eventId: String(seq), seq, type, ...data });
      });
      send('session.ready');
      send('mic.state', { enabled: true, capturing: true });
      expect(within(statusTarget).queryByRole('button', { name: 'Gửi lượt nói' })).not.toBeInTheDocument();
      send('agent.transcribing');
      send('transcript.partial', { text: 'tôi muốn đón ở VinUni' });
      expect(statusTarget).toHaveTextContent('Mic đang thu âm');
      expect(screen.queryAllByText(/Đang nhận dạng/)).toHaveLength(0);
      send('agent.processing');
      send('mic.state', { enabled: true, capturing: false, reason: 'recovering' });
      expect(statusTarget).toHaveTextContent('Đã nhận lời nói · Đang xử lý');
      expect(statusTarget).toHaveTextContent('Mic gián đoạn · Đang khôi phục');
      expect(onProcessingChange).toHaveBeenLastCalledWith(true);
      fireEvent.click(screen.getByRole('button', { name: 'Bật lại microphone' }));
      expect(setMicrophone).toHaveBeenLastCalledWith(true);
      send('mic.state', { enabled: true, capturing: true });
      expect(statusTarget).toHaveTextContent('Mic đang thu âm');
      expect(statusTarget).toHaveTextContent('Đã nhận lời nói · Đang xử lý');
      send('transcript.final', { speaker: 'customer', text: 'Tôi muốn đón ở VinUni.' });
      expect(screen.getByText('Tôi muốn đón ở VinUni.')).toBeInTheDocument();
      send('voice.notice', { message: 'Chưa nghe rõ. Bạn nói lại nhé.', endsReply: true });
      expect(statusTarget).toHaveTextContent('Chưa nghe rõ. Bạn nói lại nhé.');
      expect(statusTarget).not.toHaveTextContent('Đã nhận lời nói');
      expect(onProcessingChange).toHaveBeenLastCalledWith(false);
    } finally {
      statusTarget.remove();
    }
  });
  it('removes the visibility subscription after repeated mount and unmount', () => {
    const add = vi.spyOn(document, 'addEventListener');
    const remove = vi.spyOn(document, 'removeEventListener');
    for (let index = 0; index < 3; index++) {
      const view = render(<VoicePanel demo={false} />);
      view.unmount();
    }
    const additions = add.mock.calls.filter(([type]) => type === 'visibilitychange');
    const removals = remove.mock.calls.filter(([type]) => type === 'visibilitychange');
    expect(additions).toHaveLength(3);
    expect(removals.map(([, callback]) => callback)).toEqual(additions.map(([, callback]) => callback));
    add.mockRestore(); remove.mockRestore();
  });
});
