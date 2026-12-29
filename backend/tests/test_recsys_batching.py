from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"


def test_recommendations_are_encoded_in_small_batches(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from oasis.social_platform import recsys
    import recsys_batching

    sizes = []
    monkeypatch.setattr(
        recsys,
        "generate_post_vector",
        lambda _model, _tokenizer, texts, batch_size: sizes.append(batch_size) or texts,
    )

    recsys_batching.limit_recsys_batches()

    # The recommender looks the function up in its own module on every call.
    assert recsys.generate_post_vector(None, None, ["a", "b"], batch_size=1000) == ["a", "b"]
    assert recsys.generate_post_vector(None, None, ["a"], batch_size=4) == ["a"]
    assert sizes == [16, 4]


def test_every_script_with_twitter_limits_the_batches():
    for name in ("run_parallel_simulation.py", "run_twitter_simulation.py"):
        assert "\nlimit_recsys_batches()\n" in (SCRIPTS / name).read_text("utf-8")
