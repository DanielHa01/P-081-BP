import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CallControls } from './CallControls';
import { TranscriptPanel } from './TranscriptPanel';

const noop = () => {};

describe('C1/C2 voice dock', () => {
  it('keeps the microphone names on the round dock button and toggles the turn', () => {
    const onMicrophone = vi.fn();
    const view = render(<CallControls dock demo={false} phase="ready" onStart={noop} onStop={noop} onInterrupt={noop} onMicrophone={onMicrophone} />);
    fireEvent.click(screen.getByRole('button', { name: 'Bật microphone' }));
    expect(onMicrophone).toHaveBeenLastCalledWith(true);
    expect(screen.getByText('Chạm để nói')).toBeInTheDocument();
    view.rerender(<CallControls dock demo={false} phase="listening" onStart={noop} onStop={noop} onInterrupt={noop} onMicrophone={onMicrophone} />);
    fireEvent.click(screen.getByRole('button', { name: 'Kết thúc lượt nói' }));
    expect(onMicrophone).toHaveBeenLastCalledWith(false);
  });

  it('shows no microphone action in the demo dock', () => {
    render(<CallControls dock demo phase="listening" onStart={noop} onStop={noop} onInterrupt={noop} showEnd={false} />);
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByText('Bản demo không dùng micro')).toBeInTheDocument();
  });

  it('labels transcript speakers and the session badge', () => {
    render(<TranscriptPanel badge="Trực tiếp" entries={[{ id: '1', speaker: 'customer', text: 'Đón tôi ở ga Hà Nội' }, { id: '2', speaker: 'agent', text: 'Dạ, bác muốn đến đâu ạ?' }]} />);
    const region = screen.getByRole('region', { name: 'Nội dung hội thoại' });
    expect(region).toHaveTextContent('Nội dung cuộc trò chuyện');
    expect(region).toHaveTextContent('Trực tiếp');
    expect([...region.querySelectorAll('li')].map((item) => item.querySelector('strong')?.textContent)).toEqual(['Khách hàng', 'AI']);
  });
});
