"""A boss opens a table with the orders that the company really had, and watches those weeks."""

from datetime import date
from pathlib import Path

import pytest

from bikefactory.factory import DataError, load_factory
from bikefactory.orders import MINUTES_PER_DAY
from bikefactory.runs import past_orders

ROOT = Path(__file__).parents[1]
COLUMNS = "Came in,Model,Colour,Bikes,Due,Rush\n"


def test_an_order_comes_on_its_day_and_is_due_at_the_end_of_another(tmp_path: Path) -> None:
    (tmp_path / "orders.csv").write_text(
        "Customer;Due;Came in;Bikes;Model;Color;Rush\n"
        '"Miller; and\nsons";13.3.2026;4.3.2026;12;City;red;x\n'  # Wednesday to Friday a week later
        "Lee;15.3.2026;7.3.2026;1;Kids;blue;\n",  # Saturday to a Sunday
        "utf-8",
    )

    run, past = past_orders(load_factory(ROOT / "data/factory.json"), tmp_path / "orders.csv", 1)

    # Day 1 is Monday, 2 March, and only Monday to Friday count: 13 March is day 10. The factory is
    # open from 08:00 to midnight, 960 minutes.
    came = {
        number: [
            (order.quantity, order.model, order.colour, order.rush, order.release, order.deadline)
            for order in day.orders
        ]
        for number, day in enumerate(run.days, start=1)
        if day.orders
    }
    assert came == {
        3: [(12, "City", "red", True, 0, 7 * MINUTES_PER_DAY + 960)],
        6: [(1, "Kids", "blue", False, 0, 4 * MINUTES_PER_DAY + 960)],  # Monday to Friday
    }
    assert past.in_words() == "2 orders of 13 bikes, 4 March to 7 March 2026"


def test_a_table_that_makes_no_sense_is_refused_with_each_line_and_the_reason(
    tmp_path: Path,
) -> None:
    wrong = {
        "2026-02-30,City,red,1,2026-03-09,no": "2026-02-30",
        "3/2/2026,City,red,1,2026-03-09,no": "month",
        "2026-03-02,Trike,red,1,2026-03-09,no": "Trike",
        "2026-03-02,City,pink,1,2026-03-09,no": "pink",
        "2026-03-02,City,red,1.5,2026-03-09,no": "1.5",
        "2026-03-09,City,red,1,2026-03-02,no": "before it came in",
        "2026-03-02,City,red,1,2026-03-09,perhaps": "perhaps",
        "2026-03-02,City": "Colour",
    }
    good = '2026-03-02,City,red,1,2026-03-09,no,"a note\nin two lines"\n'  # lines 2 and 3
    (tmp_path / "orders.csv").write_text(COLUMNS + good + "\n".join(wrong), "utf-8")

    with pytest.raises(DataError) as refused:
        past_orders(load_factory(ROOT / "data/factory.json"), tmp_path / "orders.csv", 1)

    _, *sentences = str(refused.value).splitlines()
    for number, (sentence, why) in enumerate(zip(sentences, wrong.values(), strict=True), start=4):
        assert sentence.startswith(f"Line {number}: ")
        assert why in sentence


def test_more_weeks_than_can_be_played_are_left_out_and_it_says_which(tmp_path: Path) -> None:
    # One order on each Monday from 5 January to 9 March 2026: 10 weeks, and 8 can be played.
    mondays = [date.fromordinal(date(2026, 1, 5).toordinal() + 7 * week) for week in range(10)]
    lines = [f"{monday},City,red,3,{monday},no\n" for monday in mondays]
    (tmp_path / "orders.csv").write_text(COLUMNS + "".join(lines), "utf-8")

    run, past = past_orders(load_factory(ROOT / "data/factory.json"), tmp_path / "orders.csv", 1)

    assert past.in_words() == "8 orders of 24 bikes, 19 January to 9 March 2026"
    assert "2 orders of 6 bikes from before 19 January 2026" in (past.left_out() or "")
    assert [bool(day.orders) for day in run.days[:40]] == [True, False, False, False, False] * 8
