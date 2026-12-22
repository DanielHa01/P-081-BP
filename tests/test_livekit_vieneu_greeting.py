import numpy as np

from src.services.livekit_worker.vieneu_tts import _shorten_greeting_pause


def test_greeting_shortens_only_the_interior_quiet_run():
    rate = 24_000
    head = np.full(rate // 2, 0.1, dtype=np.float32)
    tail = -head
    pause = np.zeros(rate * 4 // 10, dtype=np.float32)
    initial_silence = np.zeros(rate * 32 // 100, dtype=np.float32)
    samples = np.concatenate((initial_silence, head, pause, tail, initial_silence))

    compact = _shorten_greeting_pause(samples.reshape(1, -1), rate).ravel()

    expected = np.concatenate((initial_silence, head, np.zeros(rate * 18 // 100), tail, initial_silence))
    np.testing.assert_array_equal(compact, expected)


def test_greeting_preserves_a_short_pause_and_quiet_syllable():
    rate = 24_000
    samples = np.full((1, rate), .08, dtype=np.float32)
    samples[:, rate // 5:rate * 6 // 10] = 0
    samples[:, rate * 4 // 10:rate * 4 // 10 + 10] = .014
    assert _shorten_greeting_pause(samples, rate) is samples
