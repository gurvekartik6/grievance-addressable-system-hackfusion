
import csv
from pathlib import Path

from scripts.data_validation.schema import DATASET_SCHEMAS, DatasetSchema

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DATA_DIR = PROJECT_ROOT / "data" / "source"


class DatasetLoadError(Exception):
    """Raised when a source dataset cannot be loaded correctly."""


def load_csv(schema: DatasetSchema) -> list[dict[str, str]]:
    """
    Load a CSV dataset and validate its required columns.

    The source file is opened in read-only mode.
    """

    file_path = SOURCE_DATA_DIR / schema.filename

    if not file_path.exists():
        raise DatasetLoadError(
            f"Dataset file not found: {file_path}"
        )

    try:
        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:
            reader = csv.DictReader(csv_file)

            if reader.fieldnames is None:
                raise DatasetLoadError(
                    f"Dataset has no header: {schema.filename}"
                )

            actual_columns = set(reader.fieldnames)
            required_columns = set(schema.required_columns)

            missing_columns = required_columns - actual_columns

            if missing_columns:
                raise DatasetLoadError(
                    f"{schema.filename} is missing columns: "
                    f"{sorted(missing_columns)}"
                )

            return list(reader)

    except UnicodeDecodeError as exc:
        raise DatasetLoadError(
            f"Invalid text encoding in {schema.filename}"
        ) from exc

    except csv.Error as exc:
        raise DatasetLoadError(
            f"Unable to parse {schema.filename}: {exc}"
        ) from exc


def load_all_datasets() -> dict[str, list[dict[str, str]]]:
    """Load all registered source datasets."""

    datasets = {}

    for schema in DATASET_SCHEMAS:
        records = load_csv(schema)
        datasets[schema.filename] = records

    return datasets
