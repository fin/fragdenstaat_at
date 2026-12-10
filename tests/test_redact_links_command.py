from io import StringIO

from django.core.management import CommandError, call_command

import pytest

from froide.foirequest.models import FoiEvent
from froide.foirequest.tests import factories

PREFIX = "https://cloud.example.at/s/AbC"
LONGER = "https://cloud.example.at/s/AbCdef"
OTHER = "https://files.example.org/s/xyz"
TICKET = "https://portal.example.at/get?ticketKey=1"
TEXT = f"A {PREFIX} B {LONGER} C {OTHER} D {TICKET} E"


@pytest.fixture
def message(db):
    return factories.FoiMessageFactory(plaintext=TEXT, plaintext_redacted=TEXT)


def run(monkeypatch, answers, **options):
    answers = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    out = StringIO()
    call_command("redact_links", stdout=out, **options)
    return out.getvalue()


def visible(message):
    message.refresh_from_db()
    return [
        v
        for v in (PREFIX + " ", LONGER, OTHER, TICKET)
        if v in message.plaintext_redacted
    ]


def test_dry_run_lists_every_match_and_writes_nothing(message, monkeypatch):
    out = run(monkeypatch, [], dry_run=True)

    for link in (PREFIX, LONGER, OTHER, TICKET):
        assert link in out
    message.refresh_from_db()
    assert message.plaintext_redacted == TEXT


def test_redact_all(message, monkeypatch):
    message.content_rendered_anon = TEXT
    message.save()

    run(monkeypatch, ["a", "a", "yes"])

    assert visible(message) == []
    assert message.plaintext_redacted.startswith("A <<")
    assert message.plaintext_redacted.endswith(">> E")
    assert message.plaintext == TEXT
    assert message.content_rendered_anon is None
    event = FoiEvent.objects.get(message=message)
    assert event.event_name == FoiEvent.EVENTS.MESSAGE_REDACTED
    # Nothing is left to find
    assert "Nothing found" in run(monkeypatch, [])


# Groups come in settings order: ticketKey first, then /s/ with
# 1=PREFIX, 2=LONGER (cloud.example.at), 3=OTHER (files.example.org)
@pytest.mark.parametrize(
    "answers, expected",
    [
        (["n", "1", "yes"], [LONGER, OTHER, TICKET]),
        (["n", "1,3", "yes"], [LONGER, TICKET]),
        (["n", "2-3", "yes"], [PREFIX + " ", TICKET]),
        (["n", "cloud.example.at", "yes"], [OTHER, TICKET]),
        (["n", "9", "nonsense", "3", "yes"], [PREFIX + " ", LONGER, TICKET]),
        (["n", ""], [PREFIX + " ", LONGER, OTHER, TICKET]),
        (["a", "a", "no"], [PREFIX + " ", LONGER, OTHER, TICKET]),
    ],
)
def test_redact_some_or_none(message, monkeypatch, answers, expected):
    run(monkeypatch, answers)

    assert visible(message) == expected
    assert ">>def" not in message.plaintext_redacted


def test_quit_discards_earlier_answers(message, monkeypatch):
    with pytest.raises(CommandError):
        run(monkeypatch, ["a", "q"])

    message.refresh_from_db()
    assert message.plaintext_redacted == TEXT


def test_options_limit_the_search(message, monkeypatch):
    other = factories.FoiMessageFactory(plaintext=TEXT, plaintext_redacted=TEXT)

    run(monkeypatch, ["a", "yes"], pattern=["ticketKey"], request=[message.request_id])

    assert visible(message) == [PREFIX + " ", LONGER, OTHER]
    assert len(visible(other)) == 4


def test_not_yet_redacted_message_is_found(message, monkeypatch):
    message.plaintext_redacted = None
    message.save()

    # Redacting on first view hides the first /s/ link only
    run(monkeypatch, ["a", "yes"])

    assert visible(message) == []


def test_subject_description_and_existing_markers(message, monkeypatch):
    foirequest = message.request
    foirequest.description = foirequest.description_redacted = f"See {OTHER}"
    foirequest.save()
    message.subject = message.subject_redacted = f"Re: {OTHER}"
    message.plaintext_redacted = f"{OTHER}\nPasswort: <<entfernt>>\nBG-Nr: <<entfernt>>"
    message.save()

    out = run(monkeypatch, ["a", "yes"])

    assert "Passwort" not in out
    message.refresh_from_db()
    foirequest.refresh_from_db()
    assert OTHER not in message.subject_redacted
    assert OTHER not in foirequest.description_redacted
    assert message.plaintext_redacted.endswith("BG-Nr: <<entfernt>>")


def test_control_characters_are_not_printed(message, monkeypatch):
    message.plaintext_redacted = f"{OTHER}\x1b[2Jz"
    message.save()

    assert "\x1b[2J" not in run(monkeypatch, [], dry_run=True)
