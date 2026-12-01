"""Small helpers that the model/ scripts share (standard library only)."""
import csv
import datetime as dt
import io
import os


def origin_unix(earthquake):
    """An earthquake's origin, from its catalogue row, as unix seconds."""
    return dt.datetime.fromisoformat(earthquake["origin_utc"].replace("Z", "+00:00")).timestamp()


def read_csv(path):
    """Every row of a CSV file as a dict; an empty list if the file does not exist."""
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def csv_text(fields, rows):
    """CSV text with a header line and one LF-terminated line per row."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def write_atomically(path, data):
    """Writes text or bytes through a temporary file, so a crash never leaves half a file."""
    tmp = path + ".part"
    if isinstance(data, bytes):
        with open(tmp, "wb") as f:
            f.write(data)
    else:
        with open(tmp, "w", newline="") as f:
            f.write(data)
    os.replace(tmp, path)
