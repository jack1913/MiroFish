from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"


def test_recommendations_are_encoded_in_small_batches(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import torch
    from oasis.social_platform import recsys
    import recsys_batching

    sizes = []
    monkeypatch.setattr(
        recsys,
        "generate_post_vector",
        lambda _model, _tokenizer, texts, batch_size: sizes.append(batch_size) or torch.zeros(len(texts), 1),
    )

    recsys_batching.limit_recsys_batches()

    # The recommender looks the function up in its own module on every call.
    assert len(recsys.generate_post_vector(None, None, ["a", "b"], batch_size=1000)) == 2
    assert len(recsys.generate_post_vector(None, None, ["c"], batch_size=4)) == 1
    assert sizes == [16, 4]


def test_every_script_with_twitter_limits_the_batches():
    for name in ("run_parallel_simulation.py", "run_twitter_simulation.py"):
        assert "\nlimit_recsys_batches()\n" in (SCRIPTS / name).read_text("utf-8")


def test_only_new_texts_are_encoded_again(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import torch
    from oasis.social_platform import recsys
    import recsys_batching

    encoded = []

    def encode(_model, _tokenizer, texts, _batch_size):
        encoded.append(list(texts))
        return torch.tensor([[float(len(text))] for text in texts])

    monkeypatch.setattr(recsys, "generate_post_vector", encode)
    recsys_batching.limit_recsys_batches()

    recsys.generate_post_vector(None, None, ["a", "bb"], batch_size=1000)
    result = recsys.generate_post_vector(None, None, ["bb", "ccc", "a", "ccc"], batch_size=1000)
    recsys.generate_post_vector(None, None, ["a"], batch_size=1000)
    recsys.generate_post_vector(None, None, ["bb"], batch_size=1000)

    assert result.tolist() == [[2.0], [3.0], [1.0], [3.0]]
    # "bb" was dropped when a call no longer needed it, so the memory cannot grow.
    assert encoded == [["a", "bb"], ["ccc"], ["bb"]]
