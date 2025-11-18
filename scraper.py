#!/usr/bin/env python3
"""
eBay API Documentation Table Scraper
Fetches table data from eBay developer documentation and extracts structured data.
"""

import requests
from bs4 import BeautifulSoup
import json
import os
from typing import List, Dict, Optional, Any


def fetch_table_html(url: str, debug: bool = False) -> Optional[BeautifulSoup]:
    """
    Fetch the HTML content from the given URL.

    Args:
        url: The URL to fetch
        debug: If True, save the HTML content to a file

    Returns:
        BeautifulSoup object with the parsed HTML
    """
    print(f"Fetching URL: {url}")

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        if debug:
            debug_file = 'debug_page.html'
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(response.text)
            print(f"Debug: Saved HTML to {debug_file}")

        soup = BeautifulSoup(response.text, 'html.parser')
        return soup

    except requests.RequestException as e:
        print(f"Error fetching URL: {e}")
        return None


def parse_table_data(soup: BeautifulSoup) -> List[Dict[str, str]]:
    """
    Parse the table data from the HTML.

    Args:
        soup: BeautifulSoup object with the parsed HTML

    Returns:
        List of dictionaries containing the table data
    """
    # Find the first table with id="stdOutputTable"
    table = soup.find('table', {'id': 'stdOutputTable'})

    if not table:
        print("Error: Could not find table with id='stdOutputTable'")
        # Try to find any tables for debugging
        all_tables = soup.find_all('table')
        print(f"Found {len(all_tables)} total tables on the page")
        if all_tables:
            for i, t in enumerate(all_tables[:5]):  # Show first 5 tables
                table_id = t.get('id', 'no-id')
                table_class = t.get('class', 'no-class')
                print(f"  Table {i}: id='{table_id}', class='{table_class}'")
        return []

    print(f"Found table with id='stdOutputTable'")

    # Extract table data
    rows = table.find_all('tr')
    data = []

    # Get headers
    headers = []
    header_row = rows[0] if rows else None
    if header_row:
        headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]
        print(f"Headers: {headers}")

    # Parse data rows
    for row in rows[1:]:  # Skip header row
        cols = row.find_all('td')
        if len(cols) >= 4:
            # Get text and normalize whitespace
            argument = cols[0].get_text(strip=True)

            # Remove common encoding artifacts and junk characters
            # Replace Â (often appears as garbage in HTML) with space
            argument = argument.replace('Â', ' ')
            # Replace various Unicode spaces with regular space
            import unicodedata
            argument = ''.join(
                ' ' if unicodedata.category(c) == 'Zs' else c
                for c in argument
            )
            # Normalize multiple spaces to single space
            argument = ' '.join(argument.split())

            row_data = {
                'Argument': argument,
                'Type': cols[1].get_text(strip=True),
                'Occurrence': cols[2].get_text(strip=True),
                'Meaning': cols[3].get_text(strip=True)
            }
            data.append(row_data)

    print(f"Parsed {len(data)} rows from table")
    return data


def save_data_to_json(data: List[Dict[str, str]], output_file: str = 'table_data.json'):
    """
    Save the parsed data to a JSON file.

    Args:
        data: List of dictionaries containing the table data
        output_file: Output filename
    """
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved data to {output_file}")


def fetch_type_definition(type_name: str, base_url: str = "https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/") -> Optional[Dict[str, Any]]:
    """
    Fetch type definition for a custom eBay type from its type definition page.
    Can return either enum values or structured field definitions.

    Args:
        type_name: The eBay type name (e.g., "BuyerProtectionCodeType", "ContactHoursDetailsType")
        base_url: Base URL for eBay documentation

    Returns:
        Dictionary with type definition:
        - For enums: {"kind": "enum", "values": ["Value1", "Value2", ...]}
        - For structs: {"kind": "struct", "fields": [{"name": "FieldName", "type": "FieldType"}, ...]}
        - None if type definition not found or not parseable
    """
    # Construct URL
    url = f"{base_url}types/{type_name}.html"

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.text, 'html.parser')

        # Check if it's an enumeration
        if "Enumeration Values" in response.text or "enumeration values" in response.text.lower():
            # Find table at //*[@id="doc"]/table
            doc_div = soup.find('div', {'id': 'doc'})
            if not doc_div:
                doc_div = soup

            table = doc_div.find('table')
            if not table:
                return None

            # Extract first column values (enum values)
            enum_values = []
            rows = table.find_all('tr')

            # Skip header row(s) and extract first column
            for row in rows[1:]:  # Skip first row (likely header)
                cols = row.find_all('td')
                if cols and len(cols) > 0:
                    enum_value = cols[0].get_text(strip=True)
                    if enum_value:
                        enum_values.append(enum_value)

            if enum_values:
                return {"kind": "enum", "values": enum_values}
            return None

        # Check if it has "Fields" section (structured type)
        if "Fields" in response.text or "fields" in response.text.lower():
            # Look for field definitions - they're typically in a list or paragraph format
            # Format: "FieldName ( FieldType )"

            # Get text content - try doc div first, otherwise use whole page
            doc_div = soup.find('div', {'id': 'doc'})
            if doc_div:
                text_content = doc_div.get_text()
            else:
                text_content = soup.get_text()

            # Extract field definitions using regex
            # Pattern: FieldName ( FieldType )
            import re
            field_pattern = re.compile(r'([A-Z][A-Za-z0-9]*)\s*\(\s*([^)]+)\s*\)')

            # Find the "Fields" section and extract fields after it
            fields_index = text_content.find("Fields")
            if fields_index < 0:
                return None

            # Search for fields after the "Fields" header (next 2000 chars should be enough)
            search_text = text_content[fields_index:fields_index+2000]

            fields = []
            seen = set()  # Track seen fields to avoid duplicates

            for match in field_pattern.finditer(search_text):
                field_name = match.group(1).strip()
                field_type = match.group(2).strip()

                # Skip if we've already seen this field (appears multiple times on page)
                if field_name in seen:
                    continue

                # Skip if it looks like it's part of a sentence or description
                # Only include if field_name starts with uppercase (eBay convention)
                if field_name and field_name[0].isupper() and field_type:
                    fields.append({
                        "name": field_name,
                        "type": field_type
                    })
                    seen.add(field_name)

            if fields:
                return {"kind": "struct", "fields": fields}
            return None

        # Type definition exists but we can't parse it
        return None

    except requests.RequestException as e:
        # Silently fail - this is expected for types that don't have definition pages
        return None
    except Exception as e:
        # Log unexpected errors but don't fail
        print(f"  Warning: Error fetching {type_name}: {e}")
        return None


# Keep old function for backward compatibility
def fetch_enum_values(type_name: str, base_url: str = "https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/") -> Optional[List[str]]:
    """
    Fetch enum values for a custom eBay type (backward compatibility wrapper).

    Args:
        type_name: The eBay type name
        base_url: Base URL for eBay documentation

    Returns:
        List of enum values if the type is an enumeration, None otherwise
    """
    result = fetch_type_definition(type_name, base_url)
    if result and result.get("kind") == "enum":
        return result.get("values")
    return None


def main():
    """Main function to run the scraper."""
    import argparse

    parser = argparse.ArgumentParser(description='Scrape eBay API documentation table')
    parser.add_argument('url', help='URL to scrape')
    parser.add_argument('--debug', action='store_true', help='Save HTML for debugging')
    parser.add_argument('--output', '-o', default='table_data.json', help='Output JSON file')

    args = parser.parse_args()

    # Fetch the HTML
    soup = fetch_table_html(args.url, debug=args.debug)
    if not soup:
        return 1

    # Parse the table
    data = parse_table_data(soup)
    if not data:
        return 1

    # Save to JSON
    save_data_to_json(data, args.output)

    print(f"\nSuccess! Extracted {len(data)} fields from the table.")
    return 0


if __name__ == '__main__':
    exit(main())
