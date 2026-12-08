import logging


class Ignore501Errors(logging.Filter):
    def filter(self, record):
        status_code = getattr(record, "status_code", None)

        if status_code:
            if status_code == 501:
                return False
        return True


class DowngradeInvalidIBANErrors(logging.Filter):
    """
    froide_payment's StripeSEPAProvider.handle_form_communication turns form
    validation errors into a ValueError, returns the message to the client, and
    still calls logger.exception(). An invalid IBAN is user input, not a server
    error: downgrade it to a WARNING without traceback so Sentry records a
    breadcrumb instead of an event. Any other form error is left alone.

    The ValueError carries only the space-joined, already-translated error
    messages, so match those exactly. The request's language is still active
    while the log call runs, so gettext() here yields the same translation.

    Must be attached to the originating logger (froide_payment.provider.stripe):
    logger-level filters don't run for records propagated from child loggers.
    """

    # Not marked for extraction: these must match the upstream msgids verbatim.
    INVALID_IBAN_MESSAGES = (
        "Not a valid IBAN.",  # localflavor IBANValidator: checksum/format
        "The provided IBAN seems invalid.",  # froide_payment: Stripe rejected it
    )

    def is_invalid_iban(self, exc):
        from django.utils.translation import gettext

        return str(exc) in {gettext(m) for m in self.INVALID_IBAN_MESSAGES}

    def filter(self, record):
        if (
            record.funcName == "handle_form_communication"
            and record.levelno >= logging.ERROR
            and record.exc_info
            and record.exc_info[0] is ValueError
            and self.is_invalid_iban(record.exc_info[1])
        ):
            record.levelno = logging.WARNING
            record.levelname = logging.getLevelName(logging.WARNING)
            record.msg = "Payment form rejected: %s"
            record.args = (record.exc_info[1],)
            record.exc_info = None
            record.exc_text = None
        return True


def handler500(request):
    """
    500 error handler which includes ``request`` in the context.
    """

    from django.shortcuts import render

    return render(request, "500.html", {"request": request}, status=500)
