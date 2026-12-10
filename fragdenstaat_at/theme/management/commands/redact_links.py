"""Find download links and credentials in published messages and redact them.

New messages are redacted on arrival with ``FROIDE_CONFIG["custom_replacements"]``.
That does not reach messages stored before a pattern was added, and froide's
``replace_custom`` only replaces the first match per pattern. This command finds
what is still visible, lists it grouped by pattern, and asks per group whether to
redact all, some or none of it.

    manage.py redact_links --dry-run              # only list, never write
    manage.py redact_links                        # list, ask, then write
    manage.py redact_links --pattern /s/ --pattern we
    manage.py redact_links --request 1234

Only the redacted text (what the public sees) is changed. The original text stays
in the database, so requesters still see the links and can unredact them.
Nothing is written before the final confirmation.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils.translation import gettext

from froide.foirequest.models import FoiEvent, FoiMessage, FoiRequest
from froide.foirequest.utils import redact_plaintext_with_request

EVENT_ACTION = "redact_links"
MAX_LISTED_IDS = 5

# "<<removed>>", "[redacted]" and their translations
MARKER_RE = re.compile(r"<<[^<>\n]+>>|\[[^\[\]\n]+\]")


@dataclass
class Finding:
    """One distinct value, and the messages that show it."""

    value: str
    messages: dict = field(default_factory=dict)  # message id -> request id
    public: set = field(default_factory=set)
    hand_edited: set = field(default_factory=set)

    @property
    def host(self):
        try:
            return (urlsplit(self.value).hostname or "").lower()
        except ValueError:
            return ""


def get_value(match):
    """The secret in a pattern match, or None if there is nothing left to hide."""
    value = match.group(1).strip()
    if not re.search(r"\w", MARKER_RE.sub("", value)):
        return None
    return value


def find_values(text, patterns):
    """Yield (pattern, value) for everything in `text` that is still visible."""
    for pattern in patterns:
        for match in pattern.finditer(text or ""):
            value = get_value(match)
            if value is not None:
                yield pattern, value


def redact_values(text, patterns, values, replacement):
    """Replace exactly the pattern matches whose value is in `values`.

    Works on match positions: replacing the bare string would also hit longer
    links that start with it, and leave the rest of them behind.
    """

    def repl(match):
        if get_value(match) not in values:
            return match.group(0)
        whole, group = match.group(0), match.group(1)
        start = match.start(1) - match.start(0)
        return (
            whole[:start]
            + group.replace(group.strip(), replacement, 1)
            + whole[start + len(group) :]
        )

    for pattern in patterns:
        text = pattern.sub(repl, text or "")
    return text


def parse_selection(answer, findings):
    """Turn "1,3-5 cloud.example.at" into the findings it selects."""
    selected = []
    for token in re.split(r"[\s,]+", answer.strip()):
        if not token:
            continue
        match = re.fullmatch(r"(\d+)(?:-(\d+))?", token)
        if match:
            first = int(match.group(1))
            last = int(match.group(2) or first)
            if not 1 <= first <= last <= len(findings):
                raise ValueError(f"{token} is not between 1 and {len(findings)}")
            hits = findings[first - 1 : last]
        else:
            hits = [f for f in findings if f.host == token.lower()]
            if not hits:
                raise ValueError(f"{token} is neither a number nor a listed host")
        selected.extend(hits)
    if not selected:
        raise ValueError("nothing selected")
    return selected


def printable(value):
    """Message text comes from outside: keep control codes off the terminal."""
    return "".join(c if c.isprintable() else " " for c in value)


class Command(BaseCommand):
    help = "Find links/credentials still visible in messages and redact them."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", help="Only list matches, never write."
        )
        parser.add_argument(
            "--pattern",
            action="append",
            metavar="TEXT",
            help="Only use configured patterns containing TEXT (repeatable).",
        )
        parser.add_argument(
            "--request",
            action="append",
            type=int,
            metavar="ID",
            help="Only look at messages of this request (repeatable).",
        )

    def handle(self, *args, **options):
        patterns = self.get_patterns(options["pattern"])
        messages = FoiMessage.objects.all()
        if options["request"]:
            messages = messages.filter(request_id__in=options["request"])

        db = connection.settings_dict
        self.stdout.write(
            f"Database: {db['NAME']} on {db.get('HOST') or 'localhost'}, "
            f"{messages.count()} messages"
        )

        groups = self.scan(messages, patterns)
        if not groups:
            self.stdout.write("Nothing found.")
            return

        values = set()
        for pattern, findings in groups.items():
            self.show_group(pattern, findings)
            if not options["dry_run"]:
                values.update(f.value for f in self.ask_group(findings))

        if options["dry_run"]:
            self.stdout.write("\nDry run, nothing changed.")
            return
        if not values:
            self.stdout.write("\nNothing selected, nothing changed.")
            return

        message_ids = {
            message_id
            for findings in groups.values()
            for finding in findings
            if finding.value in values
            for message_id in finding.messages
        }
        answer = self.ask(
            f"\nRedact {len(values)} values in {len(message_ids)} messages "
            f"on {db['NAME']}? Type 'yes' to continue: "
        )
        if answer != "yes":
            self.stdout.write("Nothing changed.")
            return

        changed = 0
        for message_id in sorted(message_ids):
            changed += self.redact_message(message_id, patterns, values)
        self.stdout.write(self.style.SUCCESS(f"Redacted {changed} messages."))

    def get_patterns(self, needles):
        patterns = [
            p for p in settings.FROIDE_CONFIG["custom_replacements"] if p.groups
        ]
        if needles:
            patterns = [p for p in patterns if any(n in p.pattern for n in needles)]
        if not patterns:
            raise CommandError("No configured pattern matches.")
        return patterns

    def scan(self, messages, patterns):
        groups = {pattern: {} for pattern in patterns}
        owner = {}  # a value two patterns match is listed under the first only
        hand_edited = set(
            FoiEvent.objects.filter(event_name=FoiEvent.EVENTS.MESSAGE_REDACTED)
            .exclude(context__action=EVENT_ACTION)
            .values_list("message_id", flat=True)
        )
        queryset = (
            messages.select_related("request")
            .order_by("id")
            .only(
                "subject_redacted",
                "plaintext_redacted",
                "content_hidden",
                "is_response",
                "request__visibility",
            )
        )
        for message in queryset.iterator(chunk_size=500):
            for text in (message.subject_redacted, self.get_redacted_text(message)):
                for pattern, value in find_values(text, patterns):
                    pattern = owner.setdefault(value, pattern)
                    finding = groups[pattern].setdefault(value, Finding(value))
                    finding.messages[message.id] = message.request_id
                    if message.request.is_public() and not message.content_hidden:
                        finding.public.add(message.id)
                    if message.id in hand_edited:
                        finding.hand_edited.add(message.id)

        return {
            pattern: sorted(findings.values(), key=lambda f: (f.host, f.value))
            for pattern, findings in groups.items()
            if findings
        }

    def get_redacted_text(self, message):
        if message.plaintext_redacted is not None:
            return message.plaintext_redacted
        # Not computed yet. FoiMessage.get_content() would, but it also saves.
        return redact_plaintext_with_request(
            message.plaintext or "",
            message.request,
            redact_closing=message.is_response,
        )

    def show_group(self, pattern, findings):
        message_ids = {m for f in findings for m in f.messages}
        public = {m for f in findings for m in f.public}
        self.stdout.write(
            self.style.MIGRATE_HEADING(
                f"\n{pattern.pattern}\n{len(findings)} different values in "
                f"{len(message_ids)} messages ({len(public)} public)"
            )
        )
        hosts = Counter(f.host for f in findings if f.host)
        if hosts:
            self.stdout.write(
                "Hosts: " + ", ".join(f"{h} ({n})" for h, n in hosts.most_common())
            )
        for number, finding in enumerate(findings, 1):
            ids = [f"{r}#{m}" for m, r in finding.messages.items()]
            listed = ", ".join(ids[:MAX_LISTED_IDS])
            if len(ids) > MAX_LISTED_IDS:
                listed += f" and {len(ids) - MAX_LISTED_IDS} more"
            notes = f"{len(finding.public)} of {len(ids)} public"
            if finding.hand_edited:
                notes += ", redaction edited by hand"
            self.stdout.write(f"{number:>4}. {printable(finding.value)}")
            self.stdout.write(f"      request#message {listed} ({notes})")

    def ask_group(self, findings):
        while True:
            answer = self.ask(
                "Redact [a]ll, [n]one, or some (e.g. 1,3-5 or a host)? "
                "[q]uit without changes [n]: "
            ).lower()
            if answer in ("", "n", "none"):
                return []
            if answer in ("a", "all"):
                return findings
            if answer in ("q", "quit"):
                raise CommandError("Aborted, nothing changed.")
            try:
                return parse_selection(answer, findings)
            except ValueError as e:
                self.stdout.write(self.style.ERROR(str(e)))

    def ask(self, prompt):
        try:
            return input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            raise CommandError("Aborted, nothing changed.") from None

    @transaction.atomic
    def redact_message(self, message_id, patterns, values):
        # Read again under a lock: the text may have changed while we were asking
        message = (
            FoiMessage.objects.select_for_update(of=("self",))
            .select_related("request")
            .filter(id=message_id)
            .first()
        )
        if message is None:
            return False

        replacement = gettext("<<removed>>")
        old = (message.subject_redacted, self.get_redacted_text(message))
        new = tuple(redact_values(t, patterns, values, replacement) for t in old)
        if new == old:
            return False

        # The first message repeats the request description, which is shown separately
        self.redact_description(message.request_id, patterns, values, replacement)

        message.subject_redacted = new[0][:255]
        message.plaintext_redacted = new[1]
        message.clear_render_cache()
        # save() instead of update(): the signal refreshes the search index
        message.save(
            update_fields=[
                "subject_redacted",
                "plaintext_redacted",
                "content_rendered_auth",
                "content_rendered_anon",
                "redacted_content_auth",
                "redacted_content_anon",
            ]
        )
        FoiEvent.objects.create_event(
            FoiEvent.EVENTS.MESSAGE_REDACTED,
            message.request,
            message=message,
            action=EVENT_ACTION,
        )
        return True

    def redact_description(self, request_id, patterns, values, replacement):
        foirequest = FoiRequest.objects.select_for_update().get(id=request_id)
        old = foirequest.description_redacted
        new = redact_values(old, patterns, values, replacement)
        if new == old:
            return
        foirequest.description_redacted = new
        foirequest.clear_render_cache()
        foirequest.save(
            update_fields=[
                "description_redacted",
                "redacted_description_auth",
                "redacted_description_anon",
                "rendered_description_auth",
                "rendered_description_anon",
            ]
        )
