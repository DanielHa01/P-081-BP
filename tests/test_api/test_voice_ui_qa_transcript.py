from starlette.requests import Request

from scripts.voice_ui_qa import is_local_qa_request


def test_transcript_probe_requires_matching_loopback_origin_and_custom_header():
    base = [
        (b"host", b"127.0.0.1:8023"),
        (b"origin", b"http://127.0.0.1:8023"),
        (b"x-voice-qa", b"1"),
    ]

    def request(headers, client="127.0.0.1"):
        return Request({"type": "http", "headers": headers, "client": (client, 50000)})

    assert is_local_qa_request(request(base), 8023)
    assert not is_local_qa_request(request(base[:2]), 8023)
    assert not is_local_qa_request(request(base, "192.0.2.1"), 8023)
    assert not is_local_qa_request(request([base[0], (b"origin", b"http://127.0.0.1:8022"), base[2]]), 8023)
