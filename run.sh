#!/bin/bash
# Wrapper script to scrape eBay API docs and generate TypeScript types

set -e

# Default values
DEBUG=""
OUTPUT_JSON="table_data.json"
OUTPUT_TS=""
INTERFACE_NAME=""
RESOLVE_ENUMS=""

# Parse arguments
URL=""

show_usage() {
    echo "Usage: $0 <url> [options]"
    echo ""
    echo "Options:"
    echo "  --debug                Enable debug mode (saves HTML)"
    echo "  --output-json FILE     JSON output file (default: table_data.json)"
    echo "  --output-ts FILE       TypeScript output file (auto-generated if not specified)"
    echo "  --interface-name NAME  Custom interface name (auto-generated from URL if not specified)"
    echo "  --resolve-enums        Resolve custom types to enums (fetches type definition pages, slower)"
    echo "  --help                 Show this help message"
    echo ""
    echo "Example:"
    echo "  $0 'https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/GetSellerList.html#Output' --debug"
    echo "  $0 'https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/GetSellerList.html#Output' --resolve-enums"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --debug)
            DEBUG="--debug"
            shift
            ;;
        --output-json)
            OUTPUT_JSON="$2"
            shift 2
            ;;
        --output-ts)
            OUTPUT_TS="$2"
            shift 2
            ;;
        --interface-name)
            INTERFACE_NAME="$2"
            shift 2
            ;;
        --resolve-enums)
            RESOLVE_ENUMS="--resolve-enums"
            shift
            ;;
        --help)
            show_usage
            exit 0
            ;;
        *)
            if [ -z "$URL" ]; then
                URL="$1"
            else
                echo "Error: Unknown option: $1"
                show_usage
                exit 1
            fi
            shift
            ;;
    esac
done

# Check if URL is provided
if [ -z "$URL" ]; then
    echo "Error: URL is required"
    show_usage
    exit 1
fi

# Extract method name from URL for default output filename
if [ -z "$OUTPUT_TS" ]; then
    METHOD_NAME=$(echo "$URL" | grep -oE '/[A-Za-z]+\.html' | sed 's/\.html//g' | sed 's/\///g')
    if [ -n "$METHOD_NAME" ]; then
        # Convert CamelCase to kebab-case and lowercase
        KEBAB_NAME=$(echo "$METHOD_NAME" | sed 's/\([A-Z]\)/-\1/g' | sed 's/^-//' | tr '[:upper:]' '[:lower:]')
        OUTPUT_TS="types/${KEBAB_NAME}-response.ts"
    else
        OUTPUT_TS="types/ebay-api-response.ts"
    fi
fi

echo "Step 1: Scraping table from eBay documentation..."
python3 scraper.py "$URL" $DEBUG --output "$OUTPUT_JSON"

if [ $? -ne 0 ]; then
    echo "Error: Scraping failed"
    exit 1
fi

echo ""
echo "Step 2: Generating TypeScript types..."

GEN_ARGS="$OUTPUT_JSON --output $OUTPUT_TS --url $URL"
if [ -n "$INTERFACE_NAME" ]; then
    GEN_ARGS="$GEN_ARGS --interface-name $INTERFACE_NAME"
fi
if [ -n "$RESOLVE_ENUMS" ]; then
    GEN_ARGS="$GEN_ARGS $RESOLVE_ENUMS"
fi

python3 generate_types.py $GEN_ARGS

if [ $? -ne 0 ]; then
    echo "Error: Type generation failed"
    exit 1
fi

echo ""
echo "✓ Success!"
echo "  - JSON data: $OUTPUT_JSON"
echo "  - TypeScript types: $OUTPUT_TS"
