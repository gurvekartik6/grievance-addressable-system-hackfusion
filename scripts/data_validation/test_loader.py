
from scripts.data_validation.loader import load_all_datasets


def main():
    datasets = load_all_datasets()

    for filename, records in datasets.items():
        print(f"\nDataset: {filename}")
        print(f"Total records: {len(records)}")

        if records:
            print(f"First record: {records[0]}")


if __name__ == "__main__":
    main()
