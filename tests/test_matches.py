import numpy as np
import pytest

from src.match_data import agrees, attempt, club, dense, located_plays
from src.pitch import density, formation_html, tactical_rows


@pytest.mark.parametrize(
    "a,b",
    [
        ("Bayer 04 Leverkusen", "Bayer Leverkusen"),
        ("FC Bayern München", "Bayern Munich"),
        ("TSG 1899 Hoffenheim", "Hoffenheim"),
        ("Hull City AFC", "Hull City"),
        ("Paris Saint-Germain FC", "Paris Saint-Germain"),
    ],
)
def test_alias(a, b):
    assert club(a) == club(b)


def test_match_identity():
    c = {
        "date": "2026-12-14T20:00Z",
        "competitors": [
            {"homeAway": "home", "team": {"displayName": "Hull City"}, "score": "2"},
            {"homeAway": "away", "team": {"displayName": "Tottenham"}, "score": "0"},
        ],
    }
    key = ("2026-12-14", "hullcity", "tottenham", 2, 0)
    assert agrees(c, key, False)
    assert not agrees(c, (*key[:3], 1, 0), False)
    assert not agrees(c, (key[0], "tottenham", "hullcity", 2, 0), False)
    assert not agrees(c, ("2026-12-16", *key[1:]), True)


def test_locations():
    p = dict(
        id="1",
        type={"type": "shot-blocked"},
        fieldPositionX=64,
        fieldPositionY=0,
        participants=[{"athlete": {"displayName": n}} for n in ("P", "Q")],
    )
    roster = [dict(name="P"), dict(name="Q")]
    event = {"play": p}
    assert located_plays([event, event], roster) == [("P", "Shot", 64, 0, None)]
    assert not located_plays([event], roster + roster)
    assert not located_plays([{"play": dict(p, fieldPositionX=float("nan"))}], roster)
    assert not located_plays([{"play": dict(p, fieldPositionY=120)}], roster)
    foul = dict(p, type={"type": "foul"})
    assert len(located_plays([{"play": foul}] * 2, roster)) == 2


def test_dense(monkeypatch):
    e = {
        "id": "x",
        "type": {"name": "Pass"},
        "player": {"name": "P"},
        "team": {"name": "club"},
        "location": [60, 40],
        "period": 2,
    }
    monkeypatch.setattr(
        "src.match_data.open_list", lambda _: [e, e, dict(e, id="b", location=[121, 5])]
    )
    assert dense(987654321)["points"] == [("P", "Pass", 50, 50, 2)]
    dense.clear()


def test_field():
    z = density([("P", "Carry", 75, 25, 1)])
    assert z.shape == (40, 60)
    assert np.unravel_index(z.argmax(), z.shape) == (10, 45)
    assert z.max() == 1 and z.min() >= 0
    assert not density([]).any()


def test_schematic():
    people = [
        dict(starter=True, role=r, name="<x>", short="<x>", num=i)
        for i, r in enumerate(["F", "G", "CD", "RB", "LB", "CD", "LM", "RM", "CM", "CM", "F"])
    ]
    side = dict(shape="4-4-2", players=people)
    lines = tactical_rows(side)
    assert [len(r) for r in lines] == [1, 4, 4, 2]
    assert lines[1][0]["role"] == "LB"
    assert "<x>" not in formation_html(side, True)
    assert not formation_html(dict(side, shape="4-4-3"), True)


def test_unavailable():
    def broken():
        raise ValueError("malformed")

    assert attempt(broken) == {}
