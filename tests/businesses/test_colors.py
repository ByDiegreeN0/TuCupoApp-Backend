import pytest

from apps.businesses.colors import contrast, readable_on, stands_out

LIGHT, DARK = "LIGHT", "DARK"


@pytest.mark.parametrize(
    ("one", "other", "expected"),
    [("#000000", "#ffffff", 21), ("#ffffff", "#ffffff", 1), ("#777777", "#ffffff", 4.48)],
)
def test_contrast_is_the_one_of_wcag(one, other, expected):
    assert contrast(one, other) == pytest.approx(expected, abs=0.01)
    assert contrast(other, one) == contrast(one, other)


@pytest.mark.parametrize(
    ("primary", "text"),
    [
        ("#d9202b", "#ffffff"),
        ("#db2777", "#ffffff"),
        ("#ec4899", "#000000"),
        ("#facc15", "#000000"),
    ],
)
def test_the_text_on_the_primary_is_the_one_that_reads(primary, text):
    assert readable_on(primary) == text


def test_there_is_a_readable_text_for_any_primary():
    levels = range(0, 256, 15)
    for red in levels:
        for green in levels:
            for blue in levels:
                primary = f"#{red:02x}{green:02x}{blue:02x}"
                assert contrast(readable_on(primary), primary) >= 4.5, primary


@pytest.mark.parametrize(
    ("primary", "mode", "expected"),
    [
        ("#d9202b", DARK, True),
        ("#d9202b", LIGHT, True),
        ("#db2777", LIGHT, True),
        ("#facc15", DARK, True),
        ("#facc15", LIGHT, False),
        ("#1e1b4b", LIGHT, True),
        ("#1e1b4b", DARK, False),
    ],
)
def test_the_primary_must_be_seen_on_the_background(primary, mode, expected):
    assert stands_out(primary, mode) is expected
