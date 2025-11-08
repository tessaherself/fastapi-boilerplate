#!/bin/bash

####################
# This script will help you to ask an LLM some questions about your repo
# It recursively traverses directories and adds all files to the output
####################

# Function to display help
show_help() {
    cat << EOF
Usage: $0 [OPTIONS] <file_or_directory> [file_or_directory...]

This script recursively traverses directories and concatenates all text files
into a single output file for LLM analysis.

OPTIONS:
    -h, --help      Show this help message and exit

ARGUMENTS:
    file_or_directory   One or more files or directories to process

DESCRIPTION:
    The script will:
    - Process all specified files and directories recursively
    - Skip binary files and non-text content
    - Concatenate all text files into 'output.txt'
    - Add file headers for easy identification

EXAMPLES:
    $0 src/                    # Process entire src directory
    $0 file.py dir/            # Process specific file and directory
    $0 -h                      # Show this help message

OUTPUT:
    All content is written to 'output.txt' in the current directory.

EOF
}

# Check for help flag or no arguments
if [ $# -eq 0 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
    show_help
    exit 0
fi

# Output file
output_file="output.txt"
> "$output_file"  # Clear output file if exists

# Function to process files and directories recursively
process_path() {
    local path="$1"
    local indent="$2"

    if [ -f "$path" ]; then
        # exclude binary files and certain file types like cache, images, etc.
        if file "$path" | grep -qE 'text|empty'; then
            :
        else
            echo "${indent}Skipping binary or non-text file: $path"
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
