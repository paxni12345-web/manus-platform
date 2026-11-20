"""Worker queue abstractions over Redis Streams, DLQ, and idempotency.

Callers: apps.worker.runner, apps.worker.recovery, unit tests.
Constraints: Re-export barrel only.
"""

from apps.worker.queue.dead_letter import (
    DEFAULT_DLQ_STREAM_KEY,
    DeadLetterEntry,
    DeadLetterQueue,
)
from apps.worker.queue.idempotency_store import (
    DEFAULT_IDEMPOTENCY_PREFIX,
    DEFAULT_IDEMPOTENCY_TTL_SECONDS,
    IdempotencyStore,
)
from apps.worker.queue.redis_streams import (
    DEFAULT_BLOCK_MS,
    DEFAULT_CLAIM_IDLE_MS,
    DEFAULT_CONSUMER_GROUP,
    DEFAULT_STREAM_KEY,
    RedisStreamConsumer,
    StreamEntry,
    decode_envelope_fields,
    encode_envelope_fields,
)

__all__ = [
    "DEFAULT_BLOCK_MS",
    "DEFAULT_CLAIM_IDLE_MS",
    "DEFAULT_CONSUMER_GROUP",
    "DEFAULT_DLQ_STREAM_KEY",
    "DEFAULT_IDEMPOTENCY_PREFIX",
    "DEFAULT_IDEMPOTENCY_TTL_SECONDS",
    "DEFAULT_STREAM_KEY",
    "DeadLetterEntry",
    "DeadLetterQueue",
    "IdempotencyStore",
    "RedisStreamConsumer",
    "StreamEntry",
    "decode_envelope_fields",
    "encode_envelope_fields",
]
