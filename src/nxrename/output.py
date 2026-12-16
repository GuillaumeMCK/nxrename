"""Terminal output: old and new names with their differences highlighted."""
import difflib
import os
import re
import sys

RED, GREEN, YELLOW, DIM = "31", "32", "33", "2"
TOKEN = re.compile(r"\[[^\]]*\]|\w+|\s+|[^\w\s]")  # a whole [tag], word, gap or symbol

if os.name == "nt":
    os.system("")  # makes older Windows consoles understand colour codes


def use_color():
    return (sys.stdout.isatty() and not os.environ.get("NO_COLOR")
            and os.environ.get("TERM") != "dumb")


def paint(text, code):
    return f"\033[{code}m{text}\033[0m" if text and use_color() else text


def highlight(old, new):
    """Return both names, with removed parts in red and added parts in green."""
    a, b = TOKEN.findall(old), TOKEN.findall(new)
    left, right = [], []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, False).get_opcodes():
        before, after = "".join(a[a1:a2]), "".join(b[b1:b2])
        left.append(before if op == "equal" else paint(before, RED))
        right.append(after if op == "equal" else paint(after, GREEN))
    return "".join(left), "".join(right)


def show_rename(old, new, from_file=False, warning=""):
    left, right = highlight(old, new)
    print(f"{paint('old', DIM)}  {left}")
    print(f"{paint('new', DIM)}  {right}{paint(' *', DIM) if from_file else ''}")
    if warning:
        print(f"     {paint(warning, YELLOW)}")
    print()


def show_skip(name, reason):
    print(f"{paint('SKIP', YELLOW)} {name}\n     {reason}\n")
