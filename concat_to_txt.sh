#!/bin/bash



####################
# This script Will help you to ask an LLM some questions about your repo
####################



# Output file
output_file="output.txt"
> "$output_file"  # Clear output file if exists

# Loop through all arguments
for path in "$@"; do
    if [ -f "$path" ]; then
        echo "Adding file: $path"
        echo "##### FILE: $path #####" >> "$output_file"
        cat "$path" >> "$output_file"
        echo -e "\n" >> "$output_file"
    elif [ -d "$path" ]; then
        echo "Entering directory: $path"
        for file in "$path"/*; do
            if [ -f "$file" ]; then
                echo "  Adding file: $file"
                echo "##### FILE: $file #####" >> "$output_file"
                cat "$file" >> "$output_file"
                echo -e "\n" >> "$output_file"
            fi
        done
    else
        echo "Warning: $path is not a valid file or directory"
    fi
done

echo "✅ All contents concatenated into $output_file"