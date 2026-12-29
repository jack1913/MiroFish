"""Keeps the memory of OASIS's Twitter recommendations independent of its scale."""

from oasis.social_platform import recsys

# OASIS encodes up to 1000 profiles and posts at once, all padded to the longest.
# With 53 accounts that took over 6 GB by round 15, and the system killed the run.
RECSYS_BATCH_SIZE = 16


def limit_recsys_batches() -> None:
    encode = recsys.generate_post_vector

    def encode_in_small_batches(model, tokenizer, texts, batch_size):
        return encode(model, tokenizer, texts, min(batch_size, RECSYS_BATCH_SIZE))

    recsys.generate_post_vector = encode_in_small_batches
