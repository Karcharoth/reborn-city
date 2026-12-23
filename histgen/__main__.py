"""The command line: python3 -m histgen gen|check|chronicle|years|why|names

Exit codes: 0 good, 1 faults were found, 2 bad usage or an unreadable file.
"""
import argparse
import os
import sys
import textwrap

from histgen import names, rawfile
from histgen.check import check, require_sound
from histgen.chronicle import chronicle, seen, years
from histgen.content import ContentError, load
from histgen.generate import generate
from histgen.model import MAX_CITIES, HistoryError, is_number
from histgen.why import why

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def _seed(text):
    if not is_number(text) or len(text) > 20 or not 0 <= int(text) < 1 << 64:
        raise argparse.ArgumentTypeError("a seed is from 0 to 2^64 - 1")
    return int(text)


def _cities(text):
    if not is_number(text) or len(text) > 4 or not (
            1 <= int(text) <= MAX_CITIES):
        raise argparse.ArgumentTypeError("from 1 to %d cities" % MAX_CITIES)
    return int(text)


def _depth(text):
    if not is_number(text) or text[0] == "-":
        raise argparse.ArgumentTypeError("a depth is 0 or more")
    return int(text)


def _parser():
    parser = argparse.ArgumentParser(prog="python3 -m histgen")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, help_):
        sub = commands.add_parser(name, help=help_)
        sub.add_argument("--data", default=DATA, metavar="DIR",
                         help="use other content files")
        return sub

    sub = command("gen", "make a history")
    sub.add_argument("seed", type=_seed)
    sub.add_argument("--out", required=True, metavar="FILE")
    sub.add_argument("--cities", type=_cities, default=MAX_CITIES, metavar="N")
    sub.add_argument("--set", action="append", default=[],
                     metavar="KEY=VALUE", help="decide something by hand; "
                     "city/4#anomaly=ID picks the oddity of city 4")
    sub = command("check", "look for faults in a history")
    sub.add_argument("file")
    sub.add_argument("--sealed-detail", action="store_true",
                     help="show sealed faults; not for the owner's eyes")
    sub = command("chronicle", "tell a history in sentences")
    sub.add_argument("file")
    sub.add_argument("--seen", action="store_true",
                     help="only what can be seen there, without dates or "
                     "reasons")
    sub = command("years", "print one line for each city, the newest first")
    sub.add_argument("file")
    sub = command("why", "explain one fact")
    sub.add_argument("file")
    sub.add_argument("key")
    sub.add_argument("--depth", type=_depth, metavar="N",
                     help="how many steps back to follow the causes")
    sub.add_argument("--odds", action="store_true",
                     help="show every option and what spoke for or against it")
    sub = command("names", "list the names and some words of each city")
    sub.add_argument("file")
    sub.add_argument("--blind", action="store_true",
                     help="print only names: a line for each city, its own "
                     "first")
    return parser


def _gen(args, content):
    forced = {}
    for entry in args.set:
        key, equals, value = entry.partition("=")
        if not equals or not key or not value:
            raise HistoryError("--set needs KEY=VALUE")
        if key in forced:
            raise HistoryError("%s is set twice" % key)
        forced[key] = value
    history = generate(args.seed, content, args.cities, forced)
    history.set = list(args.set)
    data = rawfile.write(history)
    try:
        with open(args.out, "wb") as f:
            f.write(data)
    except OSError as error:
        raise HistoryError("cannot write %s: %s"
                           % (args.out, error.strerror)) from None
    print(args.out)
    return 0


def _warn(history, content):
    warning = rawfile.compare_content(history, content)
    if warning:
        print("warning: " + warning, file=sys.stderr)


def _check(args, content):
    history, form_faults = rawfile.load_all(args.file)
    _warn(history, content)
    report = check(history, form_faults, content)
    for key, message in report.warnings:
        print("warning: %s: %s" % (key, message), file=sys.stderr)
    for key, message in report.open:
        print("%s: %s" % (key, message))
    if report.sealed:
        print("faults in sealed records: %d" % len(report.sealed))
        if args.sealed_detail:
            for key, message in report.sealed:
                print("%s: %s" % (key, message))
    return 1 if report.open or report.sealed else 0


def _names(history, content, blind):
    if content.words is None or content.trait("city", "named-for") is None:
        raise HistoryError("these content files have no tongues")
    if blind:
        return "".join(", ".join(some) + "\n"
                       for some in names.bare(history, content))
    return "\n".join("".join(
        textwrap.fill(line, 78, subsequent_indent="  ",
                      break_on_hyphens=False) + "\n" for line in lines)
        for lines in names.listing(history, content))


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        content = load(args.data)
        if args.command == "gen":
            return _gen(args, content)
        if args.command == "check":
            return _check(args, content)
        history = rawfile.load(args.file)
        _warn(history, content)
        require_sound(history, content)
        if args.command == "chronicle":
            text = (seen if args.seen else chronicle)(history, content)
        elif args.command == "years":
            text = years(history, content)
        elif args.command == "names":
            text = _names(history, content, args.blind)
        else:
            text = why(history, content, args.key, args.depth, args.odds)
        sys.stdout.write(text)
        return 0
    except (HistoryError, ContentError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
