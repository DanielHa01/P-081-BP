"""Fixed-window budgets and atomic email challenge transitions in private Redis."""

from functools import lru_cache

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

TTL = 180
COOLDOWN = 60
LEASE = 60
NAMESPACE = "gsm08:{email-otp}:"
SEND_LIMITS = (5, 20, 15, 80)
VERIFY_LIMITS = (10, 25, 30, 120)
WINDOWS = (3600, 86400, 3600, 86400)

# Budget keys follow the operation-specific keys. An empty budget key skips
# recipient limits when the challenge is unknown, while still charging the IP.
_BUDGET = """
local function budget(start, offset, wait)
    for index = start, #KEYS do
        local key = KEYS[index]
        local args = offset + 2 * (index - start)
        if key ~= '' and tonumber(redis.call('GET', key) or '0') >= tonumber(ARGV[args]) then
            wait = math.max(wait, math.ceil(redis.call('PTTL', key) / 1000))
        end
    end
    if wait > 0 then return wait end
    for index = start, #KEYS do
        local key = KEYS[index]
        local args = offset + 2 * (index - start)
        if key ~= '' and redis.call('INCR', key) == 1 then
            redis.call('EXPIRE', key, ARGV[args + 1])
        end
    end
    return 0
end
"""

_RESERVE = _BUDGET + """
local wait = budget(2, 3, math.ceil(redis.call('PTTL', KEYS[1]) / 1000))
if wait > 0 then return wait end
redis.call('SET', KEYS[1], ARGV[1], 'EX', ARGV[2])
return 0
"""

_DECLINE = """
if redis.call('GET', KEYS[1]) == ARGV[1] and redis.call('PTTL', KEYS[1]) > 10000 then
    redis.call('EXPIRE', KEYS[1], 10)
end
return 0
"""

_PUBLISH = """
if redis.call('GET', KEYS[1]) ~= ARGV[1] then return 0 end
redis.call('HSET', KEYS[2], 'recipient', ARGV[2], 'address', ARGV[3], 'digest', ARGV[4], 'attempts', 0)
redis.call('EXPIRE', KEYS[2], ARGV[5])
redis.call('SET', KEYS[3], ARGV[1], 'EX', ARGV[5])
redis.call('EXPIRE', KEYS[1], ARGV[6])
return 1
"""

_VERIFY = _BUDGET + """
local wait = budget(3, 3, 0)
if wait > 0 then return {'limited', wait} end
local digest = redis.call('HGET', KEYS[1], 'digest')
if not digest then return {'expired', 0} end
if redis.call('GET', KEYS[2]) ~= ARGV[1] then return {'superseded', 0} end
local attempts = tonumber(redis.call('HGET', KEYS[1], 'attempts'))
if attempts >= 5 then return {'exhausted', 0} end
local difference = 0
for i = 1, 64 do
    difference = bit.bor(difference, bit.bxor(string.byte(digest, i), string.byte(ARGV[2], i)))
end
if difference ~= 0 then
    if redis.call('HINCRBY', KEYS[1], 'attempts', 1) == 5 then return {'exhausted', 0} end
    return {'invalid', 0}
end
redis.call('DEL', KEYS[1], KEYS[2])
return {'accepted', 0}
"""


@lru_cache(maxsize=4)
def connection(url):
    return Redis.from_url(
        url, decode_responses=True, socket_connect_timeout=2,
        socket_timeout=3, retry=Retry(NoBackoff(), 0),
    )


def key(kind, value):
    return f"{NAMESPACE}{kind}:{value}"


def _budgets(action, recipient, client):
    keys = [key(action + ":recipient", f"{recipient}:{window}") if recipient else "" for window in WINDOWS[:2]]
    keys += [key(action + ":client", f"{client}:{window}") for window in WINDOWS[2:]]
    limits = SEND_LIMITS if action == "send" else VERIFY_LIMITS
    args = [value for pair in zip(limits, WINDOWS, strict=True) for value in pair]
    return keys, args


def reserve(cache, ticket, recipient, client):
    keys, args = _budgets("send", recipient, client)
    return cache.eval(_RESERVE, 5, key("cooldown", recipient), *keys, ticket, LEASE, *args)


def decline(cache, ticket, recipient):
    cache.eval(_DECLINE, 1, key("cooldown", recipient), ticket)


def publish(cache, ticket, recipient, address, digest):
    return cache.eval(
        _PUBLISH, 3, key("cooldown", recipient), key("challenge", ticket), key("active", recipient),
        ticket, recipient, address, digest, TTL, COOLDOWN,
    )


def metadata(cache, ticket):
    return cache.hmget(key("challenge", ticket), "recipient", "address")


def verify(cache, ticket, recipient, client, digest):
    keys, args = _budgets("verify", recipient, client)
    return cache.eval(_VERIFY, 6, key("challenge", ticket), key("active", recipient), *keys, ticket, digest, *args)
