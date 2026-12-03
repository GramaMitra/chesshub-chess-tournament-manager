from chesshub.sqlsource import CASES, _blocks

SAMPLE = """/* fn_x
   Tujuan : contoh */
CREATE OR REPLACE FUNCTION fn_x(p INT) RETURNS INT
LANGUAGE plpgsql AS $$
BEGIN RETURN p; END;
$$;

/* v_y
   Tujuan : view */
CREATE OR REPLACE VIEW v_y AS SELECT 1;
"""


def test_blocks_parse_function_and_view():
    b = _blocks(SAMPLE)
    assert set(b) == {"fn_x", "v_y"}
    assert b["fn_x"].startswith("/* fn_x") and b["fn_x"].rstrip().endswith("$$;")
    assert b["v_y"].rstrip().endswith("SELECT 1;")


def test_cases_cover_three_members():
    assert set(CASES) == {"A", "B", "C"}
    assert all(len(v[2]) >= 3 for v in CASES.values())
