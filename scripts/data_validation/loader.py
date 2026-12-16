
import csv
from pathlib import Path

from scripts.data_validation.schema import DATASET_SCHEMAS, DatasetSchema

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_DATA_DIR = PROJECT_ROOT / "data" / "source"


class DatasetLoadError(Exception):
    """Raised when a source dataset cannot be loaded correctly."""


def load_csv(schema: DatasetSchema, source_dir: Path | None = None) -> list[dict[str, str]]:
    """
    Load a CSV dataset and validate its required columns.

    The source file is opened in read-only mode.
    """

    file_path = (source_dir or SOURCE_DATA_DIR) / schema.filename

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
            reader = csv.DictReader(csv_file, strict=True)

            if reader.fieldnames is None:
                raise DatasetLoadError(
                    f"Dataset has no header: {schema.filename}"
                )

            if len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise DatasetLoadError(f"Duplicate headers: {schema.filename}")

            actual_columns = set(reader.fieldnames)
            required_columns = set(schema.required_columns)

            missing_columns = required_columns - actual_columns

            if missing_columns:
                raise DatasetLoadError(
                    f"{schema.filename} is missing columns: "
                    f"{sorted(missing_columns)}"
                )

            records = []
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise DatasetLoadError(f"Malformed row {reader.line_num}: {schema.filename}")
                records.append(row)
            return records

    except UnicodeDecodeError as exc:
        raise DatasetLoadError(
            f"Invalid text encoding in {schema.filename}"
        ) from exc

    except csv.Error as exc:
        raise DatasetLoadError(
            f"Unable to parse {schema.filename}: {exc}"
        ) from exc


def load_all_datasets(source_dir: Path | None = None) -> dict[str, list[dict[str, str]]]:
    """Load all registered source datasets."""

    # Replacement packs are explicit and available only in a pinned isolated test environment.
    if source_dir is None:
        import os
        override = os.getenv('JANSAHAYAK_EVALUATION_DATA_DIR')
        if override:
            from backend.app.core.config import settings
            from scripts.isolated_target import require_isolated_target
            require_isolated_target(settings.database_url)
            source_dir = Path(override)
    datasets = {}

    for schema in DATASET_SCHEMAS:
        records = load_csv(schema, source_dir)
        datasets[schema.filename] = records

    return datasets
