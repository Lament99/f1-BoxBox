import json

import duckdb

from boxbox import warehouse


def test_site_data_has_what_the_page_reads(race, tmp_path):
    race.car(1, "AAA", "Red", 0, stops={6: 20}, slow={6: 3})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    race.car(3, "CCC", "Green", 30, stops={6: 20})
    race.car(4, "DDD", "Green", 32, stops={5: 20})
    race.write(tmp_path / "raw")
    with duckdb.connect() as con:
        warehouse.load_raw(con, tmp_path / "raw")
        warehouse.run_models(con)
        path = warehouse.export_site(con, tmp_path / "site" / "data.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["races"] == [{"season": 2024, "circuit": "Testring", "complete": True}]
    assert data["left_out"] == [{"reason": "team-mates", "attempts": 1}]
    assert data["attempts"] == [
        {
            "season": 2024,
            "circuit": "Testring",
            "lap": 5,
            "attacker": "BBB",
            "defender": "AAA",
            "gap": 2.0,
            "gained": 3.0,
            "reply": 1,
            "position": 2,
            "in_pits": 0.0,
            "worked": True,
        }
    ]
