# eBay API Type Generator

A web scraper and TypeScript type generator for eBay API documentation. This tool extracts table data from eBay developer documentation pages and automatically generates TypeScript interface definitions.

## Features

- Scrapes table data from eBay API documentation pages
- Extracts field information: Argument, Type, Occurrence, and Meaning
- Generates TypeScript interfaces with JSDoc comments
- Maps eBay API types to TypeScript types
- Handles optional fields based on occurrence
- Debug mode to save HTML for troubleshooting

## Installation

```bash
pip install -r requirements.txt
```

Or:

```bash
python3 -m pip install -r requirements.txt
```

## Usage

### Quick Start (Recommended)

Use the wrapper script to run both scraping and type generation in one command:

```bash
./run.sh 'https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/GetSellerList.html#Output' --debug
```

### Manual Usage

#### Step 1: Scrape the table data

```bash
python3 scraper.py <url> [options]
```

**Options:**
- `--debug`: Save HTML to `debug_page.html` for troubleshooting
- `--output`, `-o`: Specify output JSON file (default: `table_data.json`)

**Example:**
```bash
python3 scraper.py 'https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/GetSellerList.html#Output' --debug
```

#### Step 2: Generate TypeScript types

```bash
python3 generate_types.py <input_json> [options]
```

**Options:**
- `--output`, `-o`: Specify output TypeScript file
- `--interface-name`, `-n`: Custom interface name
- `--url`: Original URL (used to auto-generate interface name)
- `--no-comments`: Disable JSDoc comments

**Example:**
```bash
python3 generate_types.py table_data.json --output types/GetSellerListResponse.ts --url 'https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/GetSellerList.html#Output'
```

## Project Structure

```
ebay-api-type-generator/
├── scraper.py              # Web scraper to fetch table data
├── generate_types.py       # TypeScript type generator
├── run.sh                  # Convenient wrapper script
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── table_data.json        # Generated JSON data (gitignored)
├── debug_page.html        # Debug HTML output (gitignored)
└── types/                 # Generated TypeScript files (gitignored)
    ├── GetItemResponse.ts
    ├── GetSellerListResponse.ts
    └── ...
```

## Type Mapping

The generator automatically maps eBay API types to TypeScript types:

| eBay Type | TypeScript Type |
|-----------|----------------|
| string    | string         |
| int       | number         |
| long      | number         |
| double    | number         |
| boolean   | boolean        |
| dateTime  | string         |
| Custom types | Preserved as-is |

## Examples

### Example Output

For the GetSellerList API endpoint, the generated TypeScript interface looks like:

```typescript
/**
 * GetSellerListResponse
 * Generated from eBay API documentation
 */
export interface GetSellerListResponse {

  /**
   * This container is an array of one or more listings that match the input criteria.
   * @type {ItemArrayType}
   * @occurrence Always
   */
  ItemArray: ItemArrayType;

  /**
   * Contains the data properties that define one item listing.
   * @type {ItemType}
   * @occurrence Conditionally,repeatable: [0..*]
   */
  "ItemArray.Item"?: ItemType;

  // ... more fields
}
```

## Troubleshooting

### Table not found

If the scraper reports that it cannot find the table with id `stdOutputTable`, try:

1. Enable debug mode: `--debug`
2. Check `debug_page.html` to see the actual HTML structure
3. Verify the URL is correct and accessible

### Type mapping issues

If certain eBay types are not mapped correctly:

1. Check the type mapping in `generate_types.py:map_ebay_type_to_ts()`
2. Add custom mappings as needed
3. The tool preserves unknown types as-is (useful for custom eBay types)

## Notes

- The scraper targets the first table with `id="stdOutputTable"`
- Fields are marked as optional if their occurrence is "Optional" or "Conditional"
- Array types are detected from parentheses or brackets in the type string
- JSDoc comments include the original meaning and occurrence information
