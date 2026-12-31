"""Keeps the memory and time of OASIS's Twitter recommendations independent of its scale."""

import torch
from oasis.social_platform import recsys

# OASIS encodes up to 1000 profiles and posts at once, all padded to the longest.
# With 53 accounts that took over 6 GB by round 15, and the system killed the run.
RECSYS_BATCH_SIZE = 16


def limit_recsys_batches() -> None:
    """Encode in small batches, and only the texts that are new since the last call.

    OASIS encodes every profile and post again in every round, although posts never
    change and a profile changes only when its owner writes.
    """
    encode = recsys.generate_post_vector
    vectors = {}

    def encode_new_texts(model, tokenizer, texts, batch_size):
        new = [text for text in dict.fromkeys(texts) if text not in vectors]
        if new:
            encoded = encode(model, tokenizer, new, min(batch_size, RECSYS_BATCH_SIZE))
            # A row is a view that would keep its whole batch in memory.
            vectors.update((text, row.clone()) for text, row in zip(new, encoded, strict=True))
        for text in vectors.keys() - set(texts):
            del vectors[text]
        return torch.stack([vectors[text] for text in texts])

    recsys.generate_post_vector = encode_new_texts
