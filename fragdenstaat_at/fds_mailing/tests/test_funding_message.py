"""Funding message in the shared email footer, gated per intent and donor status."""

from decimal import Decimal
from types import SimpleNamespace

from django.core import mail
from django.template.loader import render_to_string

import pytest

from froide.account.factories import UserFactory
from froide.account.services import confirm_action_mail
from froide.helper.email_sending import mail_registry

from fragdenstaat_at.fds_donation.tests.factories import DonorFactory
from fragdenstaat_at.fds_newsletter.models import subscriber_already_email

from ..middleware import (
    FUNDING_MESSAGE_INTENTS,
    FundingMessageMiddleware,
    is_recurring_donor,
)


def funding_message():
    """The message as the footer renders it, so the tests pin neither its
    wording nor its position: whatever the flagged render has between the
    prefix and suffix it shares with the unflagged one.
    """
    base = render_to_string("emails/footer.txt", {})
    flagged = render_to_string("emails/footer.txt", {"show_funding_message": True})
    start = 0
    while start < len(base) and base[start] == flagged[start]:
        start += 1
    end = 0
    while end < len(base) - start and base[-1 - end] == flagged[-1 - end]:
        end += 1
    message = flagged[start : len(flagged) - end].strip()
    assert message, "footer.txt renders no funding message"
    return message


def test_recurring_donor_branch_renders_no_funding_message():
    flagged = render_to_string(
        "emails/footer.txt",
        {"show_funding_message": True, "is_recurring_donor": True},
    )
    assert funding_message() not in flagged


def test_every_listed_intent_is_registered():
    # A typo here would silently drop that mail from the list.
    # Some intents register on import of a module only celery loads.
    import froide.follow.notifications  # noqa: F401

    missing = {
        i for i in FUNDING_MESSAGE_INTENTS if mail_registry.get_intent(i) is None
    }
    assert missing == set()


def test_unlisted_intent_gets_no_flag():
    result = FundingMessageMiddleware().get_context(
        "fds_newsletter/email/subscriber_already", {}
    )
    assert result is None


@pytest.mark.django_db
def test_listed_intent_without_recipient_is_not_a_donor():
    result = FundingMessageMiddleware().get_context(
        "foirequest/emails/became_overdue", {}
    )
    assert result == {"show_funding_message": True, "is_recurring_donor": False}


@pytest.mark.django_db
def test_recurring_donor_matched_by_user():
    user = UserFactory.create()
    DonorFactory.create(user=user, email="other@example.org", recurring_amount=5)
    assert is_recurring_donor({"user": user})


@pytest.mark.django_db
def test_recurring_donor_matched_by_email_case_insensitively():
    DonorFactory.create(email="Donor@Example.org", recurring_amount=Decimal("2.50"))
    assert is_recurring_donor({"email": "donor@example.org"})
    assert is_recurring_donor(
        {"user": SimpleNamespace(pk=None, email="donor@example.org")}
    )


@pytest.mark.django_db
def test_one_off_or_cancelled_donor_is_not_recurring():
    user = UserFactory.create()
    DonorFactory.create(user=user, email=user.email, recurring_amount=0)
    assert not is_recurring_donor({"user": user})


def send_confirm_action(user):
    mail.outbox = []
    confirm_action_mail.send(
        user=user,
        context={"title": "Test", "action_url": "https://example.org/x", "name": "N"},
        subject="Test",  # confirm_action has no _subject.txt; callers pass one
    )
    assert len(mail.outbox) == 1
    return mail.outbox[0]


@pytest.mark.django_db
def test_listed_mail_shows_message():
    message = send_confirm_action(UserFactory.create())
    assert funding_message() in message.body


@pytest.mark.django_db
def test_listed_mail_to_recurring_donor_has_no_message():
    user = UserFactory.create()
    DonorFactory.create(user=user, email=user.email, recurring_amount=5)
    message = send_confirm_action(user)
    assert funding_message() not in message.body
    # the empty donor branch leaves the footer exactly as before
    assert "\n\n-- \n" in message.body


@pytest.mark.django_db
def test_unlisted_mail_has_no_message():
    mail.outbox = []
    subscriber_already_email.send(
        email="someone@example.org",
        context={
            "name": "N",
            "newsletter": SimpleNamespace(title="Newsletter"),
            "unsubscribe_url": "https://example.org/u",
        },
    )
    assert len(mail.outbox) == 1
    assert funding_message() not in mail.outbox[0].body
