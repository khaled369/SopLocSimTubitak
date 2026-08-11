import json
import base64
import numpy as np
from pathlib import Path

def verify_continuity(dataset_path):
    print(f"Verifying continuity for: {dataset_path}")
    entries = []
    with open(dataset_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                entries.append(json.loads(line))
    
    # Filter for a specific transmitter-receiver pair (e.g., 0-0)
    tx0_rx0 = [e for e in entries if e['transmitter_id'] == 0 and e['receiver_id'] == 0]
    tx0_rx0.sort(key=lambda x: x['iteration'])
    
    if len(tx0_rx0) < 2:
        print("Not enough entries for transmitter 0 to verify continuity.")
        return

    for i in range(len(tx0_rx0) - 1):
        curr = tx0_rx0[i]
        nxt = tx0_rx0[i+1]
        
        # Decode transmitted signals
        curr_sig_dict = curr['transmitted_signal']
        nxt_sig_dict = nxt['transmitted_signal']
        
        curr_data = np.frombuffer(base64.b64decode(curr_sig_dict['data']), 
                                  dtype=np.dtype(curr_sig_dict['data_dtype']))
        nxt_data = np.frombuffer(base64.b64decode(nxt_sig_dict['data']), 
                                 dtype=np.dtype(nxt_sig_dict['data_dtype']))
        
        curr_time = curr['simulation_time']
        nxt_time = nxt['simulation_time']
        duration = curr_sig_dict['duration']
        
        print(f"\nChecking Iteration {curr['iteration']} -> {nxt['iteration']}")
        print(f"Time: {curr_time} -> {nxt_time} (Diff: {nxt_time - curr_time:.4f}, Duration: {duration:.4f})")
        print(f"Data Samples: {len(curr_data)} -> {len(nxt_data)}")
        
        if abs((nxt_time - curr_time) - duration) > 1e-9:
            print(f"WARNING: Gap in simulation time detected!")
        else:
            print(f"OK: Simulation time is contiguous.")

    print("\nLogic check: Transmitter uses a single buffer and pops contiguous slices.")
    print("If multiple records were generated, they MUST be contiguous parts of the same sample stream.")

if __name__ == "__main__":
    # Find the latest dataset file
    dataset_dir = Path("./dataset_output/20260129")
    if dataset_dir.exists():
        files = list(dataset_dir.glob("*.jsonl"))
        if files:
            verify_continuity(files[0])
        else:
            print("No .jsonl files found in the latest directory.")
    else:
        print(f"Dataset directory {dataset_dir} not found.")
