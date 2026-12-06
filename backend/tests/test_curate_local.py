"""The curation filters drop doses, statistics and table fragments from the licensed guideline text."""
from __future__ import annotations

from app.knowledge.curate_local import _keep, _prose, _sentences_kept


def test_doses_are_dropped_even_without_a_space():
    assert not _keep("Folic acid supplement (500µg or 0.5mg) is advised during the first trimester.")
    assert not _keep("Calcium allowances are about 850–1050mg/day for adolescents.")
    assert not _keep("One IFA tablet a day is the recommended dosage.")
    assert _keep("Include green leafy vegetables, pulses and jaggery in the daily diet.")


def test_statistics_are_dropped_but_the_word_or_is_kept():
    assert not _keep("Weight loss improved ovulation (95% CI 1.2-2.0).")
    assert _keep("Eat whole grains or millets instead of refined flour.")


def test_sentence_filter_keeps_the_rest():
    text = "Eat a variety of foods. Take 60 mg of iron daily. Drink enough clean water."
    assert _sentences_kept(text) == "Eat a variety of foods. Drink enough clean water."


def test_table_fragments_are_not_prose():
    assert not _prose("Cereals 250 g 30 15 Pulses 85 g 20 10 Milk 300 ml 9 12")
    assert not _prose("Eatavarietyoffoodstoensureabalanceddiet GUIDELINE1")
    assert _prose("Pregnant women need extra food and regular antenatal check-ups for a healthy pregnancy outcome.")
