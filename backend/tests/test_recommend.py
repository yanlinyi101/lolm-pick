from backend.recommend import recommend


def test_recommend_ranks_counters_to_enemy(session):
    recs = recommend(session, enemy_hero_ids=["10001"], role=None, tier=1,
                     w_counter=0.7, w_winrate=0.3, limit=10)
    ids = [r["hero_id"] for r in recs]
    assert set(ids) >= {"10049", "10059", "10016"}
    assert "10001" not in ids


def test_recommend_counter_score_is_sample_weighted(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], tier=1)}
    assert abs(recs["10049"]["counter_score"] - 0.6103) < 1e-6
    assert abs(recs["10016"]["counter_score"] - 0.5918) < 1e-6


def test_recommend_final_score_combines_weights(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], role=5, tier=1,
                                               w_counter=0.7, w_winrate=0.3)}
    xz = recs["10016"]
    assert abs(xz["final_score"] - (0.7 * 0.5918 + 0.3 * 0.55)) < 1e-6
    assert abs(xz["winrate_score"] - 0.55) < 1e-6


def test_recommend_role_filter_excludes_non_role_heroes(session):
    recs = recommend(session, enemy_hero_ids=["10001"], role=5, tier=1)
    ids = {r["hero_id"] for r in recs}
    assert ids == {"10049", "10059", "10016"}


def test_recommend_missing_counter_data_uses_neutral(session):
    recs = recommend(session, enemy_hero_ids=["99999"], role=5, tier=1)
    for r in recs:
        assert abs(r["counter_score"] - 0.5) < 1e-6


def test_recommend_respects_limit(session):
    recs = recommend(session, enemy_hero_ids=["10001"], role=5, tier=1, limit=2)
    assert len(recs) == 2


def test_recommend_includes_matchups(session):
    recs = {r["hero_id"]: r for r in recommend(session, enemy_hero_ids=["10001"], tier=1)}
    shyvana = recs["10049"]
    assert shyvana["matchups"] == [{"enemy_hero_id": "10001", "win_rate": 0.6103, "sample_size": 195}]
