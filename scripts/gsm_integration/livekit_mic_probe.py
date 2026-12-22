"""Local LiveKit SDK probe for microphone input and optional WAV playback."""

import asyncio
import json
import math
import sys
import time
import wave
from array import array

from livekit import rtc


async def play_fixture(source, path):
    with wave.open(path, "rb") as fixture:
        assert fixture.getnchannels() == 1 and fixture.getsampwidth() == 2
        fixture_rate, fixture_samples = fixture.getframerate(), fixture.getnframes()
        raw = bytearray(fixture.readframes(fixture_samples))
    resampler = rtc.AudioResampler(fixture_rate, 48000, num_channels=1)
    pcm = b"".join(bytes(frame.data.cast("B")) for frame in resampler.push(raw) + resampler.flush())
    frame_bytes = 960 * 2
    pcm += bytes(-len(pcm) % frame_bytes)
    frames = len(pcm) // frame_bytes
    first_ms = None
    previous = None
    max_gap = 0.0
    envelope = []
    start = time.monotonic()
    for index in range(frames):
        await asyncio.sleep(max(0.0, start + index * 0.02 - time.monotonic()))
        data = pcm[index * frame_bytes:(index + 1) * frame_bytes]
        samples = array("h", data)
        envelope.append(round(math.sqrt(sum(sample * sample for sample in samples) / 960) / 32768, 5))
        submitted = time.monotonic()
        if first_ms is None:
            first_ms = time.time_ns() / 1e6
        if previous is not None:
            max_gap = max(max_gap, submitted - previous)
        previous = submitted
        await source.capture_frame(rtc.AudioFrame(data, 48000, 1, 960))
    await source.wait_for_playout()
    return {
        "first_submit_epoch_ms": first_ms, "published_frames": frames, "published_seconds": frames * 0.02,
        "fixture_seconds": fixture_samples / fixture_rate, "max_submit_gap_ms": max_gap * 1000,
        "queue_ms": 100, "envelope": envelope,
    }


async def command():
    return (await asyncio.wait_for(asyncio.to_thread(sys.stdin.readline), 20)).strip()


async def main():
    session = json.loads(sys.stdin.readline())
    room = rtc.Room()
    received = asyncio.get_running_loop().create_future()
    tasks = set()
    source = None

    async def consume(track):
        stream = rtc.AudioStream(track, sample_rate=48000, num_channels=1)
        frames = samples = non_silent = peak = 0
        try:
            async for event in stream:
                frame = event.frame
                assert frame.sample_rate == 48000 and frame.num_channels == 1
                frames += 1
                samples += frame.samples_per_channel
                frame_peak = max(map(abs, frame.data))
                peak = max(peak, frame_peak)
                non_silent += frame_peak > 100
                if frames >= 50 and non_silent >= 25:
                    if not received.done():
                        received.set_result({
                            "frames": frames, "samples": samples, "sample_rate_hz": frame.sample_rate,
                            "duration_seconds": samples / frame.sample_rate,
                            "channels": frame.num_channels, "non_silent_frames": non_silent, "pcm_peak": peak,
                        })
                    break
        except Exception as error:
            if not received.done():
                received.set_exception(error)
        finally:
            await stream.aclose()

    @room.on("track_subscribed")
    def subscribed(track, publication, participant):
        if (participant.identity == session["publisher_identity"] and track.kind == rtc.TrackKind.KIND_AUDIO
                and publication.source == rtc.TrackSource.SOURCE_MICROPHONE):
            task = asyncio.create_task(consume(track))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

    try:
        await asyncio.wait_for(room.connect(session["server_url"], session["token"]), 15)
        assert room.name == session["room_name"] and room.isconnected()
        if session.get("fixture"):
            assert room.local_participant.identity == session["agent_identity"]
            source = rtc.AudioSource(48000, 1, queue_size_ms=100)
            track = rtc.LocalAudioTrack.create_audio_track("gsm08-qa-wav", source)
            await room.local_participant.publish_track(track, rtc.TrackPublishOptions(
                source=rtc.TrackSource.SOURCE_MICROPHONE,
            ))
        print(json.dumps({"ready": True}), flush=True)
        stats = await asyncio.wait_for(received, 20)
        if source is not None:
            print(json.dumps(stats), flush=True)
            request = await command()
            while request == "clock":
                print(json.dumps({"epoch_ms": time.time_ns() / 1e6}), flush=True)
                request = await command()
            assert request == "play"
            print(json.dumps(await play_fixture(source, session["fixture"])), flush=True)
            assert await command() == "stop"
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await room.disconnect()
        if source is not None:
            await source.aclose()
    assert not room.isconnected()
    print(json.dumps({**stats, "disconnected": True}), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
