#!/bin/bash

####################
# This script will help you to ask an LLM some questions about your repo
# It recursively traverses directories and adds all files to the output
# Excludes .pyc files
####################

# Output file
output_file="output.txt"
> "$output_file"  # Clear output file if exists

# Function to process files and directories recursively
process_path() {
    local path="$1"
    local indent="$2"
    
    if [ -f "$path" ]; then
        if [[ "$path" == *.pyc ]]; then
            echo "${indent}Skipping .pyc file: $path"
            return
        fi
        echo "${indent}Adding file: $path"
        echo "##### FILE: $path #####" >> "$output_file"
        cat "$path" >> "$output_file"
        echo -e "\n" >> "$output_file"
    elif [ -d "$path" ]; then
        echo "${indent}Entering directory: $path"
        
        # Process all items in the directory
        for item in "$path"/*; do
            if [ -e "$item" ]; then  # Check if item exists (handles empty dirs)
                process_path "$item" "  $indent"
            fi
        done
    else
        echo "${indent}Warning: $path is not a valid file or directory"
    fi
}

# Process each argument passed to the script
for path in "$@"; do
    process_path "$path" ""
done

echo "✅ All contents recursively concatenated into $output_file"