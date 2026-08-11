import csv
import json
from pathlib import Path
import numpy as np
from datetime import datetime

class DatasetBuilder:
    """
    A class to build datasets from experiments.
    Attributes: experiments, output_path, format
    Methods: build(), save(), load()
    Purpose: Aggregates and stores data from experiments in a structured format.
    """
    def __init__(self, experiments=None):
        self.experiments = experiments or []
        self.output_dir = Path("./dataset_output")

    def set_experiments(self, experiments):
        self.experiments = experiments

    def _get_save_directory(self):
        """
        Create and return the save directory with format:
        ./dataset_output/yyyymmdd/
        """
        now = datetime.now()
        date_folder = now.strftime("%Y%m%d")  # Format: 20231215
        save_dir = self.output_dir / date_folder
        save_dir.mkdir(parents=True, exist_ok=True)
        return save_dir

    def _get_filename_prefix(self):
        """
        Generate filename prefix with current time:
        Format: hhmmss
        """
        now = datetime.now()
        return now.strftime("%H%M%S")  # Format: 143052

    def _serialize_value(self, v):
        """Recursively convert common non-JSON types to JSON-serializable primitives."""
        # simple primitives
        if v is None or isinstance(v, (bool, int, float, str)):
            return v

        # numpy arrays -> lists (convert dtype to Python types)
        if isinstance(v, np.ndarray):
            return v.tolist()

        # lists/tuples/sets -> list
        if isinstance(v, (list, tuple, set)):
            return [self._serialize_value(x) for x in v]

        # dict -> recursively serialize keys/values (keys assumed str-convertible)
        if isinstance(v, dict):
            return {str(k): self._serialize_value(val) for k, val in v.items()}

        # objects with to_dict/from_dict
        if hasattr(v, "to_dict") and callable(getattr(v, "to_dict")):
            return self._serialize_value(v.to_dict())

        # objects with to_json
        if hasattr(v, "to_json") and callable(getattr(v, "to_json")):
            try:
                return json.loads(v.to_json())
            except Exception:
                return str(v)

        # fall back to __dict__ if present
        if hasattr(v, "__dict__"):
            return {k: self._serialize_value(val) for k, val in vars(v).items()}

        # final fallback
        return str(v)

    def save(self, dataset, fmt="jsonl", shard_size=None, prefix="dataset", shard_index=None):
        """
        Save dataset to files in specified format.
        
        Directory structure: ./dataset_output/yyyymmdd/hhmmss_prefix.fmt
        
        Args:
            dataset: List of dictionaries containing the data (the chunk)
            fmt: Output format ('jsonl', 'json', or 'csv')
            shard_size: (Deprecated/Unused in new flow) Number of entries per shard file
            prefix: Custom prefix for output files
            shard_index: Optional index for the shard suffix
            
        Returns:
            List of saved file paths
        """
        # Get save directory (creates if doesn't exist)
        save_dir = self._get_save_directory()
        
        # Generate filename prefix if not provided
        if prefix is None:
            prefix = self._get_filename_prefix()
        
        if not dataset:
            return []
            
        # prepare serializable chunks
        serializable_dataset = []
        for entry in dataset:
            if isinstance(entry, dict):
                clean_entry = {k: self._serialize_value(v) for k, v in entry.items()}
            else:
                # if entry is not a dict, try to serialize it directly
                clean_entry = self._serialize_value(entry)
            serializable_dataset.append(clean_entry)

        # In the new flow, 'dataset' IS the chunk.
        chunk = serializable_dataset
            
        saved_files = []
        
        # Determine filename
        if shard_index is not None:
            name = f"{prefix}.{shard_index}"
        else:
            name = prefix

        if fmt == "jsonl":
            path = save_dir / f"{name}.jsonl"
            with path.open('w', encoding='utf-8') as f:
                for entry in chunk:
                    f.write(json.dumps(entry, ensure_ascii=False) + '\n')

        elif fmt == "json":
            path = save_dir / f"{name}.json"
            with path.open('w', encoding='utf-8') as f:
                json.dump(chunk, f, ensure_ascii=False, indent=2)

        elif fmt == "csv":
            path = save_dir / f"{name}.csv"
            if chunk:
                keys = list({k for entry in chunk for k in (entry.keys() if isinstance(entry, dict) else [])})
                with path.open('w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    for entry in chunk:
                        writer.writerow({k: entry.get(k) for k in keys})
        else:
            raise ValueError(f"Unsupported format: {fmt}")

        saved_files.append(str(path))
        print(f"Saved: {path}")
        return saved_files
            

    def build(self, run_experiments=True):
        dataset = []
        shard_size = 100 # Adjust this value as needed or make it configurable
        
        # Get save directory and prefix once
        save_dir = self._get_save_directory()
        prefix = self._get_filename_prefix()
        chunk_index = 0
        total_entries = 0
        saved_files = []

        buffer = []

        for experiment in self.experiments:
            if run_experiments:
                # experiment.run() is now a generator
                for entry in experiment.run():
                    buffer.append(entry)
                    if len(buffer) >= shard_size:
                        # Write chunk
                        chunk_files = self.save(buffer, fmt="jsonl", prefix=prefix, shard_index=chunk_index)
                        saved_files.extend(chunk_files)
                        total_entries += len(buffer)
                        buffer = [] # Clear buffer
                        chunk_index += 1
            else:
                # Handle legacy/static results if needed, though run_experiments=True is primary
                entries = getattr(experiment, "results", [])
                if entries:
                    buffer.extend(entries)
                    while len(buffer) >= shard_size:
                         chunk_files = self.save(buffer[:shard_size], fmt="jsonl", prefix=prefix, shard_index=chunk_index)
                         saved_files.extend(chunk_files)
                         total_entries += shard_size
                         buffer = buffer[shard_size:]
                         chunk_index += 1

        # Write remaining items in buffer
        if buffer:
            chunk_files = self.save(buffer, fmt="jsonl", prefix=prefix, shard_index=chunk_index)
            saved_files.extend(chunk_files)
            total_entries += len(buffer)

        print(f"\n✓ Dataset generation complete!")
        print(f"✓ Total entries: {total_entries}")
        print(f"✓ Files: {len(saved_files)}")
        
        return saved_files # Return list of files instead of huge dataset list
    
    


# path='./Data/testData.json'
# b = {index: value for index, value in enumerate(entries)}
# with open(path, "w") as f:
#     json.dump(b, f, indent=4)