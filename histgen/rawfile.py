"""Writes and reads the raw file: JSON, one record per line.

load() gives the open records and is what everything should use. load_all()
gives every record and is only for the checker and for sealed code.
"""
import json

from histgen.model import (CODE, SCHEMA, History, HistoryError, Record,
                           is_hidden, is_number)

FORMAT = "reborn-city-history"
VERSION = 1
_TYPES = {"str": str, "int": int, "list": list}


def _quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _write_value(value):
    if isinstance(value, str):
        return _quote(value)
    if isinstance(value, list):
        return "[" + ",".join(_quote(item) for item in value) + "]"
    return str(value)


def write_record(record):
    """One record as a line of the file, without the comma."""
    fields = []
    for name, _, default in SCHEMA:
        value = getattr(record, name)
        if default is None or value != default:
            fields.append('"%s":%s' % (name, _write_value(value)))
    return "{" + ",".join(fields) + "}"


def write(history):
    """The whole file as bytes."""
    head = ('{"format":%s,"version":%d,"code":%d,"rules":%s,"texts":%s,'
            '"seed":"%d","set":%s,"cities":%d,"records":[\n'
            % (_quote(FORMAT), VERSION, history.code, _quote(history.rules),
               _quote(history.texts), history.seed, _write_value(history.set),
               history.cities))
    lines = ",\n".join(write_record(r) for r in history.records)
    return (head + lines + "\n]}\n").encode("utf-8")


def _is_text(value):
    """JSON can spell half a character, which no file can hold."""
    return type(value) is str and not any(0xD800 <= ord(c) < 0xE000
                                          for c in value)


def _right_type(kind, value):
    if kind == "str":
        return _is_text(value)
    if type(value) is not _TYPES[kind]:
        return False
    return kind != "list" or all(_is_text(item) for item in value)


def _read_record(raw, number):
    """A Record from its JSON object, and what is wrong with its form.

    A field that is wrong gets its default, or an empty value.
    """
    faults = []
    values = {}
    if type(raw) is not dict:
        raw = {}
        faults.append("it is not an object")
    for name in raw:
        if all(name != field[0] for field in SCHEMA):
            faults.append("it has an unknown field")
    for name, kind, default in SCHEMA:
        if name not in raw:
            if default is None:
                faults.append("the field '%s' is missing" % name)
        elif not _right_type(kind, raw[name]):
            faults.append("the field '%s' has the wrong type" % name)
        else:
            values[name] = raw[name]
            if raw[name] == default:
                faults.append("the field '%s' should be left out" % name)
            continue
        values[name] = _TYPES[kind]()
    record = Record(**values)
    # If the mark itself is damaged, take the record for a hidden one.
    if type(raw.get("sealed", 0)) is not int:
        record.sealed = 1
    if not record.key:
        record.key = "record %d" % number
    return record, faults


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("a field is given twice")
    return result


def load_all(path):
    """Every record, and the faults of form as (record, message) pairs.

    Raises HistoryError if the file cannot be read at all.
    """
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as error:
        raise HistoryError("cannot read %s: %s"
                           % (path, error.strerror)) from None
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise HistoryError("%s is not a JSON file" % path) from None
    if type(raw) is not dict or raw.get("format") != FORMAT:
        raise HistoryError("%s is not a history" % path)
    if type(raw.get("version")) is not int or raw["version"] != VERSION:
        raise HistoryError("%s has another version of the format" % path)
    for name, kind in (("code", "int"), ("rules", "str"), ("texts", "str"),
                       ("seed", "str"), ("set", "list"), ("cities", "int"),
                       ("records", None)):
        good = (type(raw.get(name)) is list if kind is None
                else name in raw and _right_type(kind, raw[name]))
        if not good:
            raise HistoryError("%s: the header's '%s' is wrong" % (path, name))
    seed = raw["seed"]
    if (not is_number(seed) or len(seed) > 20
            or not 0 <= int(seed) < 1 << 64):
        raise HistoryError("%s: the header's 'seed' is wrong" % path)
    records, faults = [], []
    for i, item in enumerate(raw["records"]):
        record, wrong = _read_record(item, i + 1)
        records.append(record)
        faults += [(record, message) for message in wrong]
    history = History(raw["code"], raw["rules"], raw["texts"], int(seed),
                      raw["set"], raw["cities"], records)
    if not faults and write(history) != data:
        faults.append((None, "the file is not laid out as the writer does it"))
    return history, faults


def load(path):
    """The open records only. Raises HistoryError if the file is damaged."""
    history, faults = load_all(path)
    if any(record is None or not is_hidden(record) for record, _ in faults):
        raise HistoryError("%s is damaged; 'check' says where" % path)
    history.records = [r for r in history.records if not is_hidden(r)]
    return history


def compare_content(history, content):
    """Raises HistoryError if the file was made with other code or rules.

    Gives a warning if only the sentences differ, or "".
    """
    if history.code != CODE:
        raise HistoryError("the file was made by another version of the "
                           "generator")
    if history.rules != content.rules:
        raise HistoryError("the file was made with other content files")
    if history.texts != content.texts:
        return "the sentences have changed since this file was made"
    return ""
