"""Small helpers that the model/ scripts share (standard library only at import time)."""
import csv
import datetime as dt
import io
import os


def raw_recording_path(raw, folder, name):
    """Where a fetched recording is kept: RAW/<earthquake_id>/<device_id>.csv for an earthquake,
    RAW/quiet/<hour>.csv for quiet noise; t_unix,x,y,z in gal."""
    return os.path.join(raw, folder, name + ".csv")


def write_raw_recording(raw, folder, name, samples):
    """Writes (t_unix, x, y, z) samples, in gal as recorded, where read_raw_recording finds them."""
    write_atomically(raw_recording_path(raw, folder, name),
                     "t_unix,x,y,z\n" + "".join(f"{s[0]:.3f},{s[1]},{s[2]},{s[3]}\n"
                                                for s in samples))


def read_raw_recording(raw, folder, name):
    """One fetched recording as a numpy structured array with t_unix, x, y and z columns."""
    import numpy as np  # here, so that model/fetch_data.py stays standard-library only
    return np.genfromtxt(raw_recording_path(raw, folder, name), delimiter=",", names=True)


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


def replace_between(text, begin, end, block):
    """text with what lies between its begin and end markers replaced by block, on lines of its
    own: how the README's generated sections are rewritten."""
    head, rest = text.split(begin, 1)
    _, tail = rest.split(end, 1)
    return f"{head}{begin}\n{block}\n{end}{tail}"
