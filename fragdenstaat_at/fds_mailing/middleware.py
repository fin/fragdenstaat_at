from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from froide.helper.email_sending import EmailContent

from fragdenstaat_at.fds_newsletter.utils import has_newsletter

from .models import ContinuousMailing, EmailTemplate


class EmailTemplateMiddleware:
    def get_email_content(self, mail_intent, context, template_base, email_kwargs):
        email_template = None
        intent = mail_intent
        if template_base is not None:
            try:
                email_template = EmailTemplate.objects.get(
                    active=True, mail_intent=template_base
                )
            except EmailTemplate.DoesNotExist:
                pass
        if email_template is None:
            try:
                email_template = EmailTemplate.objects.get(
                    active=True, mail_intent=intent
                )
            except EmailTemplate.DoesNotExist:
                return
        context = self._enhance_context(context)
        return email_template.get_email_content(context)

    def _enhance_context(self, context):
        if context.get("user"):
            user = context["user"]
            context["has_newsletter"] = has_newsletter(user)

        return context

    def send_mail(
        self,
        mail_intent: str,
        email_content: EmailContent,
        email_address,
        context: dict,
        email_kwargs: dict,
    ):
        try:
            mailing = ContinuousMailing.objects.get(
                email_template__active=True,
                email_template__mail_intent=mail_intent,
                ready=True,
            )
        except ContinuousMailing.DoesNotExist:
            return

        message = mailing.create_message(email_address, context=context)

        # this generates email content a second time but with a different context
        # FIXME: don't generate email content twice
        return message.send(mailing_context=context)


CLASSIFICATION_REMINDER_INTENT = "foirequest/emails/classification_reminder"
# Weekly reminders while the last message is younger than this ...
CLASSIFICATION_REMINDER_MAX_AGE = timedelta(days=30)
# ... then exactly one final reminder: the task runs weekly, so a 7-day window
# contains exactly one run.
CLASSIFICATION_REMINDER_FINAL_AGE = timedelta(days=60)
CLASSIFICATION_REMINDER_FINAL_WINDOW = timedelta(days=7)


def should_send_classification_reminder(last_message, now=None):
    if now is None:
        now = timezone.now()
    age = now - last_message
    if age < CLASSIFICATION_REMINDER_MAX_AGE:
        return True
    final_start = CLASSIFICATION_REMINDER_FINAL_AGE
    return final_start <= age < final_start + CLASSIFICATION_REMINDER_FINAL_WINDOW


class StaleClassificationReminderMiddleware:
    """Limit froide's weekly "please classify" reminder.

    froide's ``get_unclassified()`` has only a lower age bound, so a request
    left in ``awaiting_classification`` gets the reminder every Saturday
    forever. Here it is sent weekly for the first 30 days after the last
    message, then once more around day 60, then never. The bound is applied
    here rather than to that queryset because the moderation queue
    (``get_unclassified_for_moderation``) reuses it.
    """

    def should_mail(self, mail_intent, context, email_kwargs):
        if mail_intent != CLASSIFICATION_REMINDER_INTENT:
            return None
        foirequest = context.get("foirequest")
        if foirequest is None or foirequest.last_message is None:
            return None
        if not should_send_classification_reminder(foirequest.last_message):
            return False
        return None


FUNDING_MESSAGE_INTENTS = frozenset(
    [
        # requests
        "foirequest/emails/message_received_notification",
        "foirequest/emails/request_update",
        "foirequest/emails/became_overdue",
        "foirequest/emails/became_asleep",
        "foirequest/emails/classification_reminder",
        "foirequest/emails/confirm_foi_request_sent",
        "foirequest/emails/confirm_foi_message_sent",
        "foirequest/emails/confirm_foi_project_created",
        "foirequest/emails/public_body_suggestion_received",
        "foirequest/emails/non_foi",
        # following, alerts, guidance
        "follow/emails/update_follower",
        "follow/emails/batch_update_follower",
        "follow/emails/confirm_follow",
        "searchalert/emails/alert_update",
        "searchalert/emails/confirm_subscribe",
        "guide/emails/new_guidance",
        # account
        "account/emails/confirmation_mail",
        "account/emails/account_reminder",
        "account/emails/confirm_action",
        "account/emails/change_email",
        "account/emails/add_to_group",
        "account/emails/verify_vip",
        "account/emails/future_cancel_user",
    ]
)


def is_recurring_donor(context):
    """True if the recipient currently has a running recurring donation.

    ``Donor.recurring_amount`` is maintained by ``fds_donation.recurrence`` and
    only counts uncancelled recurrences with at least one completed donation.
    Match on the linked user first, then on the address the mail goes to, since
    many donors are not linked to an account.
    """
    from fragdenstaat_at.fds_donation.models import Donor

    user = context.get("user")
    email = context.get("email") or getattr(user, "email", "")
    query = Q()
    if user is not None and getattr(user, "pk", None):
        query |= Q(user=user)
    if email:
        query |= Q(email__iexact=email)
    if not query:
        return False
    return Donor.objects.filter(query, recurring_amount__gt=0).exists()


class FundingMessageMiddleware:
    """Flag selected transactional mails for the funding message in the footer.

    ``emails/footer.txt`` / ``emails/footer.html`` are shared by every mail and
    cannot tell which intent they are rendered for, so the decision is made
    here and passed down as ``show_funding_message`` / ``is_recurring_donor``.
    Mails sent outside the registry (password reset, invites) never get the
    flag.
    """

    def get_context(self, mail_intent, context):
        if mail_intent not in FUNDING_MESSAGE_INTENTS:
            return None
        return {
            "show_funding_message": True,
            "is_recurring_donor": is_recurring_donor(context),
        }


class FeedbackIdMailMiddleware:
    """Add a Google FBL Feedback-ID to transactional mail, keyed on the intent.

    Mailings set their own (campaign = mailing) in MailingMessage.send. The
    registry merges this return value into the email kwargs with update(), so
    return the *merged* headers or the caller's (threading, List-Id) are lost.
    """

    def enhance_email_kwargs(self, mail_intent, context, email_kwargs):
        from .utils import make_intent_feedback_id

        headers = dict(email_kwargs.get("headers") or {})
        headers.setdefault("Feedback-ID", make_intent_feedback_id(mail_intent))
        return {"headers": headers}
