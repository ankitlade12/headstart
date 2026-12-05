"""Event logs written by hand in tests, as text: parse them, or leave lines out."""
from event_log import parse_line


def parse(text):
    """Each line of text as a parsed event line."""
    return [parse_line(line) for line in text.splitlines()]


def without(text, fragment):
    """text without the lines that hold fragment."""
    return "".join(line + "\n" for line in text.splitlines() if fragment not in line)
