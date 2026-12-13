import csv
import io


class AcquisitionError(Exception):
    """Raised when an input file cannot be acquired."""


def acquire_csv(file_storage):
    if file_storage is None:
        raise AcquisitionError("No CSV file was provided.")

    filename = (file_storage.filename or "").strip()
    if not filename.lower().endswith(".csv"):
        raise AcquisitionError("Only CSV files are supported.")

    try:
        content = file_storage.stream.read()
        if not content:
            raise AcquisitionError("The uploaded CSV file is empty.")

        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))

        if not reader.fieldnames:
            raise AcquisitionError("The CSV file has no header row.")

        rows = list(reader)
        return {
            "filename": filename,
            "headers": reader.fieldnames,
            "rows": rows,
            "records_in": len(rows),
        }

    except UnicodeDecodeError as exc:
        raise AcquisitionError("The CSV must use UTF-8 encoding.") from exc
    except csv.Error as exc:
        raise AcquisitionError("The CSV file could not be read.") from exc
