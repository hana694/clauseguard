import pytest
from clauseguard import db
from clauseguard.explain import INFO
from clauseguard.model import ClauseModel
from clauseguard.sample import SAMPLE
from clauseguard.text import split_sentences


@pytest.fixture
def engine():
    return db.make_engine("sqlite:///:memory:")


@pytest.fixture(scope="session")
def model():
    return ClauseModel()


def test_split_keeps_abbreviations_and_numbers():
    s = split_sentences("4.2. Example Inc. may change these terms at any time. You will be told by email.\nShort one.")
    assert s == ["4.2. Example Inc. may change these terms at any time.", "You will be told by email."]


def test_split_empty():
    assert split_sentences("  \n ") == []


def test_labels_have_explanations(model):
    assert set(model.labels) == set(INFO)


def test_model_output(model):
    p = model.probabilities(["We may terminate your account at any time.", "The menu is on the left side."])
    assert p.shape == (2, 8) and ((p >= 0) & (p <= 1)).all()
    assert model.analyse([]) == []


def test_scores_do_not_depend_on_other_sentences(model):
    a = split_sentences(SAMPLE)
    assert abs(model.probabilities(a)[::-1] - model.probabilities(a[::-1])).max() < 1e-6


def test_db_roundtrip_and_isolation(engine):
    f = [{"position": 1, "text": "x", "labels": [("Arbitration", 0.9), ("Jurisdiction", 0.6)]}]
    i = db.save(engine, "ws1", "Svc", 5, f)
    assert db.history(engine, "ws1")[0]["flagged"] == 1
    assert db.label_counts(engine, "ws1", i) == {"Arbitration": 1, "Jurisdiction": 1}
    pid = db.load(engine, "ws1", i)[0]["predictions"][0]["id"]
    assert db.load(engine, "ws2", i) == [] and db.history(engine, "ws2") == []
    assert not db.set_feedback(engine, "ws2", pid, "wrong") and db.set_feedback(engine, "ws1", pid, "wrong")
    assert db.load(engine, "ws1", i)[0]["predictions"][0]["feedback"] == "wrong"
    db.delete(engine, "ws2", i); assert db.history(engine, "ws1")
    db.delete(engine, "ws1", i); assert not db.history(engine, "ws1")
