"""Print the short-lived opt-in marker for one synthetic QA call (QA fixtures only).

    GSM_JWT_SECRET=... python scripts/qa_semantic_marker.py <call_id>

Send the value as ``x-gsm-synthetic-marker`` on ``POST /calls/<call_id>/livekit/join`` (native QA) or on the
voice WebSocket connect. It is valid for 300 seconds, bound to that call, and only has effect on a QA
deployment (``APP_ENV=test``, ``GSM_OBS_ENVIRONMENT=qa``, ``GSM_OBS_SEMANTIC_DEBUG=1``). It is derived from the
server secret, so run it only where that secret already lives; never commit or log the output.
"""

import hmac
import os
import sys
import time
from uuid import UUID


def main(argv):
    secret = os.environ.get('GSM_JWT_SECRET', '').encode()
    if len(argv) != 2 or not secret:
        sys.exit('usage: GSM_JWT_SECRET=... qa_semantic_marker.py <call_id>')
    call_id = UUID(argv[1])
    key = hmac.digest(secret, b'gsm08:observability-reference:v1', 'sha256')
    stamp = str(int(time.time()))
    print(f"{stamp}.{hmac.digest(key, b'synthetic:' + call_id.bytes + stamp.encode(), 'sha256').hex()}")


if __name__ == '__main__':
    main(sys.argv)
