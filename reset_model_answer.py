import json
import argparse

def reset_model_answer(target_file, output_file=None, default_value="not sure"):
    """
    Reset all model_answer fields in target JSONL file to a default value.
    
    Args:
        target_file: Path to target JSONL file to be updated
        output_file: Path to output file (defaults to overwriting target_file)
        default_value: Value to set for all model_answer fields
    """
    updated_lines = []
    count = 0
    
    with open(target_file, 'r') as f:
        for line in f:
            data = json.loads(line)
            data['model_answer'] = default_value
            updated_lines.append(json.dumps(data))
            count += 1
    
    # Write to output file
    output_path = output_file or target_file
    with open(output_path, 'w') as f:
        for line in updated_lines:
            f.write(line + '\n')
    
    print(f"Reset model_answer field to '{default_value}' for {count} records in {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset all model_answer fields in JSONL file")
    parser.add_argument("target_file", help="Target JSONL file to update")
    parser.add_argument("-o", "--output", help="Output file path (defaults to overwriting target)")
    parser.add_argument("-v", "--value", default="not sure", help="Value to set for model_answer (default: 'not sure')")
    
    args = parser.parse_args()
    reset_model_answer(args.target_file, args.output, args.value)