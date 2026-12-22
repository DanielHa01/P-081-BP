"""Private OTLP/HTTP exporter construction shared by the API and the QA LiveKit worker."""

import logging
from threading import get_ident
from urllib.parse import urlsplit


def validate_endpoint(endpoint: str, *, production: bool) -> None:
    parsed = urlsplit(endpoint)
    hosts = {'172.29.251.1'} if production else {'127.0.0.1', '172.29.251.1'}
    if (parsed.scheme != 'http' or parsed.hostname not in hosts or not parsed.port
            or parsed.path != '/v1/traces' or parsed.username or parsed.password
            or parsed.query or parsed.fragment):
        raise ValueError('Invalid observability endpoint')


def build_exporter(endpoint: str):
    """OTLP exporter that ignores ambient OTLP headers, proxies and malformed-header warnings."""
    from opentelemetry.exporter.otlp.proto.http import Compression
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from requests import Session

    class _PrivateOTLPSession(Session):
        def request(self, method, url, **kwargs):
            # The SDK merges ambient OTLP headers even when explicit headers are passed.
            kwargs['headers'] = {'Content-Type': 'application/x-protobuf'}
            return super().request(method, url, **kwargs)

    session = _PrivateOTLPSession()
    session.trust_env = False
    # The pinned SDK also includes malformed ambient header text in parser warnings.
    header_parser_log = logging.getLogger('opentelemetry.util.re')
    startup_thread = get_ident()

    def allow_other_threads(_record):
        return get_ident() != startup_thread

    header_parser_log.addFilter(allow_other_threads)
    try:
        return OTLPSpanExporter(endpoint=endpoint, timeout=2, session=session, compression=Compression.NoCompression)
    finally:
        header_parser_log.removeFilter(allow_other_threads)
