import pytest

from froide.helper.text_utils import redact_plaintext


@pytest.mark.parametrize(
    "secret",
    [
        "https://portal.example.at/download?id=1&ticketKey=abc-123",
        "https://portal.example.at/abholung?zustellReferenz=abc-123&lang=de",
        "https://portal.example.at/abholung?zustellreferenz=abc-123",
        "https://we.tl/t-AbC123",
        "https://services.sendhybrid.com/exdpService02/deliveryPortal?id=abc-123",
        "https://behoerde.ftapi.com/download/abc-123",
        "https://ftapi.com/download/abc-123",
        "https://cloud.example.at/s/AbC123xyz",
        "https://cloud.example.at/index.php/s/AbC123xyz/download?path=%2F",
        "https://cryptshare.behoerde.gv.at/download?id=abc-123",
        "https://behoerde.cryptshare.at/de/download?id=abc-123",
        "https://cs-CryptShare01.example.at/download1.php?id=abc-123",
    ],
)
@pytest.mark.parametrize(
    "template", ["Siehe {} bis Freitag.", "Siehe <{}> bis Freitag."]
)
def test_download_links_are_redacted(secret, template):
    redacted = redact_plaintext(template.format(secret))

    assert "http" not in redacted
    assert "AbC123" not in redacted
    assert "abc-123" not in redacted
    # Only the link goes, not the rest of the line
    assert redacted.startswith("Siehe ")
    assert redacted.endswith(" bis Freitag.")


def test_username_is_redacted():
    redacted = redact_plaintext("Benutzer: max-m.muster\nMehr dazu morgen.")

    assert "muster" not in redacted
    assert redacted.startswith("Benutzer: ")
    assert redacted.endswith("\nMehr dazu morgen.")


@pytest.mark.parametrize(
    "text",
    [
        "https://www.ris.bka.gv.at/GeltendeFassung.wxe?Abfrage=Bundesnormen",
        "https://www.parlament.gv.at/gegenstand/XXVII/I/2238",
        "https://www.notftapi.com/download/1",
        "https://www.cryptshare.com",
        "https://www.example.at/hilfe/cryptshare/anleitung",
        "Alle Benutzer:innen finden das online.",
    ],
)
def test_public_links_stay_visible(text):
    assert redact_plaintext(text) == text
