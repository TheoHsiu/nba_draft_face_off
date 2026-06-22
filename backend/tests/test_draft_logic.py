from core.draft_logic import TEAM_1, TEAM_2, current_team, new_game_state, pick_order


def test_snake_pick_order_has_back_to_back_turns():
    order = pick_order("Snake")
    assert order == [TEAM_1, TEAM_2, TEAM_2, TEAM_1, TEAM_1, TEAM_2, TEAM_2, TEAM_1, TEAM_1, TEAM_2]


def test_alternating_pick_order():
    order = pick_order("Alternating")
    assert order[0] == TEAM_1
    assert order[1] == TEAM_2
    assert order[2] == TEAM_1


def test_current_team_is_none_after_draft():
    state = new_game_state("Alternating")
    state["turn_index"] = 10
    assert current_team(state) is None
