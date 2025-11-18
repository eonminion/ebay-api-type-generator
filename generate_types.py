#!/usr/bin/env python3
"""
TypeScript Type Generator
Generates TypeScript type definitions from eBay API table data.
"""

import json
import os
import re
from typing import List, Dict, Optional, Any
from collections import defaultdict


def normalize_field_name(name: str) -> str:
    """
    Normalize field name to be a valid TypeScript property name.

    Args:
        name: Original field name

    Returns:
        Normalized field name
    """
    # Remove any leading/trailing whitespace
    name = name.strip()
    return name


def map_ebay_type_to_ts(ebay_type: str, occurrence: str) -> tuple[str, bool]:
    """
    Map eBay API type to TypeScript type.
    Handles:
    1. Standard primitive types (string, int, boolean, etc.)
    2. Custom types with type hints: AmountType (double) -> number
    3. Custom types without hints -> None (will check enum or become 'any')

    Args:
        ebay_type: The eBay API type
        occurrence: The occurrence (Optional, Required, etc.)

    Returns:
        Tuple of (TypeScript type string or None, is_optional)
    """
    # Clean up the type string
    ebay_type = ebay_type.strip()

    # Standard/primitive type mappings (eBay XML Schema to TypeScript)
    # All keys are lowercase since we do .lower() lookup
    type_map = {
        'string': 'string',
        'int': 'number',
        'integer': 'number',
        'long': 'bigint',  # 64-bit integer
        'double': 'number',
        'float': 'number',
        'boolean': 'boolean',
        'datetime': 'string',  # ISO 8601 datetime
        'date': 'string',
        'time': 'string',  # ISO 8601 time
        'duration': 'string',  # ISO 8601 duration
        'token': 'string',
        'anyuri': 'string',
        'base64binary': 'string',  # Base64 encoded binary
        'decimal': 'number',
    }

    # First, check if it's a standard primitive type
    ts_type = type_map.get(ebay_type.lower())

    # If not a primitive, check if it has a type hint in parentheses
    # e.g., "AmountType (double)" or "SKUType (string)"
    if not ts_type:
        match = re.search(r'\(([^)]+)\)', ebay_type)
        if match:
            # Extract the type inside parentheses
            inner_type = match.group(1).strip()
            # Map the inner type
            ts_type = type_map.get(inner_type.lower())
            # If inner type is not mappable, return None (will become 'any' or check enum)

    # If still no type, return None (custom type without hint - check enum or use 'any')

    # Add optional marker based on occurrence
    occurrence_lower = occurrence.lower()
    is_optional = 'optional' in occurrence_lower or 'conditional' in occurrence_lower

    return ts_type, is_optional


def build_tree(data: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    Build a tree structure from flat field data.
    Handles attribute pattern like "FieldName [ attributeXYZ ]"

    Args:
        data: List of field dictionaries

    Returns:
        Tree structure where each node has 'children', 'type', 'occurrence', 'meaning', 'attributes'
    """
    tree = {}

    for field in data:
        argument = field.get('Argument', '').strip()
        if not argument:
            continue

        # Check for attribute pattern: "FieldName [ attributeXYZ ]"
        attr_match = re.match(r'(.+?)\s*\[\s*attribute(\w+)\s*\]', argument)

        if attr_match:
            # This is an attribute field
            parent_path = attr_match.group(1).strip()
            attr_name = attr_match.group(2)  # Extract "currencyID" from "attributecurrencyID"

            # Split parent path and navigate to parent node
            parts = [part.strip() for part in parent_path.split('.') if part.strip()]
            current = tree

            # Navigate/create path to parent field
            for i, part in enumerate(parts):
                if part not in current:
                    current[part] = {
                        'children': {},
                        'type': None,
                        'occurrence': None,
                        'meaning': None,
                        'is_leaf': True,
                        'attributes': []
                    }

                # If this is the last part (the parent field)
                if i == len(parts) - 1:
                    # Add attribute to parent's attributes list
                    if 'attributes' not in current[part]:
                        current[part]['attributes'] = []

                    current[part]['attributes'].append({
                        'name': attr_name,
                        'type': field.get('Type', ''),
                        'occurrence': field.get('Occurrence', '')
                    })
                else:
                    # Mark intermediate nodes as not leaf
                    current[part]['is_leaf'] = False
                    current = current[part]['children']

            # Skip normal tree building for attribute fields
            continue

        # Normal field (not an attribute)
        # Split the path by dots and strip each part
        parts = [part.strip() for part in argument.split('.') if part.strip()]

        # Navigate/create the tree
        current = tree
        for i, part in enumerate(parts):
            if part not in current:
                current[part] = {
                    'children': {},
                    'type': None,
                    'occurrence': None,
                    'meaning': None,
                    'is_leaf': True,
                    'attributes': []
                }

            # If this is the last part, store the metadata
            if i == len(parts) - 1:
                current[part]['type'] = field.get('Type', '')
                current[part]['occurrence'] = field.get('Occurrence', '')
                current[part]['meaning'] = field.get('Meaning', '')
            else:
                # Mark parent nodes as not leaf
                current[part]['is_leaf'] = False

            current = current[part]['children']

    return tree


def is_primitive_type(ebay_type: str) -> bool:
    """
    Check if the eBay type maps to a TypeScript primitive.

    Args:
        ebay_type: The eBay type string

    Returns:
        True if it's a primitive type
    """
    if not ebay_type:
        return False

    # Extract base type from things like "AmountType(double)"
    match = re.search(r'\(([^)]+)\)', ebay_type)
    if match:
        ebay_type = match.group(1).strip()

    primitive_types = {'string', 'int', 'integer', 'long', 'double', 'float',
                      'boolean', 'datetime', 'date', 'time', 'duration',
                      'token', 'anyuri', 'base64binary', 'decimal'}

    return ebay_type.lower() in primitive_types


def collect_custom_types(tree: Dict[str, Any]) -> set:
    """
    Recursively collect all custom type names from the tree.

    Args:
        tree: Tree structure of fields

    Returns:
        Set of custom type names (non-primitive types)
    """
    custom_types = set()

    def traverse(node):
        if isinstance(node, dict):
            # Check if this node has a type
            if 'type' in node and node['type']:
                type_name = node['type'].strip()

                # Skip empty types
                if not type_name:
                    return

                # Extract base type name (e.g., "AmountType(double)" -> "AmountType")
                base_type = re.sub(r'\s*\(.*\)\s*', '', type_name).strip()

                # Check if it's not a primitive type
                if base_type and not is_primitive_type(base_type):
                    custom_types.add(base_type)

            # Check attributes for custom types
            if 'attributes' in node:
                for attr in node['attributes']:
                    attr_type = attr.get('type', '').strip()
                    if attr_type:
                        base_type = re.sub(r'\s*\(.*\)\s*', '', attr_type).strip()
                        if base_type and not is_primitive_type(base_type):
                            custom_types.add(base_type)

            # Recurse into children
            if 'children' in node and isinstance(node['children'], dict):
                for child in node['children'].values():
                    traverse(child)

    # Traverse the entire tree
    for node in tree.values():
        traverse(node)

    return custom_types


def resolve_type_definitions(custom_types: set, base_url: str = "https://developer.ebay.com/Devzone/XML/docs/Reference/eBay/") -> Dict[str, Dict]:
    """
    Resolve custom types by fetching type definition pages.
    Can resolve both enums and structured types.

    Args:
        custom_types: Set of custom type names
        base_url: Base URL for eBay documentation

    Returns:
        Dict mapping type name to type definition:
        - For enums: {"kind": "enum", "values": [...]}
        - For structs: {"kind": "struct", "fields": [...]}
    """
    # Import fetch_type_definition from scraper
    import sys
    import os
    # Add current directory to path to import scraper
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from scraper import fetch_type_definition

    type_map = {}
    total = len(custom_types)

    print(f"\nResolving {total} custom types...")

    for i, type_name in enumerate(sorted(custom_types), 1):
        print(f"  [{i}/{total}] Checking {type_name}...", end=' ')

        type_def = fetch_type_definition(type_name, base_url)

        if type_def:
            kind = type_def.get("kind")
            if kind == "enum":
                type_map[type_name] = type_def
                print(f"✓ Enum with {len(type_def['values'])} values")
            elif kind == "struct":
                type_map[type_name] = type_def
                print(f"✓ Struct with {len(type_def['fields'])} fields")
            else:
                print("✗")
        else:
            print("✗")

    enum_count = sum(1 for v in type_map.values() if v.get("kind") == "enum")
    struct_count = sum(1 for v in type_map.values() if v.get("kind") == "struct")
    print(f"\nResolved {len(type_map)} types: {enum_count} enums, {struct_count} structs")

    return type_map


def generate_typescript_from_tree(
    tree: Dict[str, Any],
    indent: int = 2,
    add_comments: bool = True,
    type_map: Optional[Dict[str, Dict]] = None,
    common_types: Optional[set] = None
) -> List[str]:
    """
    Generate TypeScript interface lines from tree structure.

    Args:
        tree: Tree structure of fields
        indent: Current indentation level (number of spaces)
        add_comments: Whether to add JSDoc comments
        type_map: Optional mapping of type names to definitions (enums or structs)
        common_types: Optional set of type names that are imported from common

    Returns:
        List of TypeScript lines
    """
    lines = []
    indent_str = ' ' * indent

    for field_name, node in sorted(tree.items()):
        ebay_type = node.get('type', '')
        occurrence = node.get('occurrence', '')
        meaning = node.get('meaning', '')
        children = node.get('children', {})

        # Normalize field name
        normalized_name = normalize_field_name(field_name)

        # Check if field name needs quotes
        needs_quotes = not re.match(r'^[a-zA-Z_$][a-zA-Z0-9_$]*$', normalized_name)
        if needs_quotes:
            normalized_name = f'"{normalized_name}"'

        # Add JSDoc comment if requested and meaning exists
        if add_comments and meaning:
            lines.append('')
            lines.append(f'{indent_str}/**')
            # Wrap long meaning text
            meaning_lines = [meaning[i:i+75] for i in range(0, len(meaning), 75)]
            for line in meaning_lines:
                lines.append(f'{indent_str} * {line}')
            if occurrence:
                lines.append(f'{indent_str} * @occurrence {occurrence}')
            lines.append(f'{indent_str} */')

        # Determine if optional
        occurrence_lower = occurrence.lower() if occurrence else ''
        is_optional = 'optional' in occurrence_lower or 'conditional' in occurrence_lower
        optional_marker = '?' if is_optional else ''

        # If node has children, create nested object
        if children:
            lines.append(f'{indent_str}{normalized_name}{optional_marker}: {{')
            # Recursively generate children
            child_lines = generate_typescript_from_tree(children, indent + 2, add_comments, type_map, common_types)
            lines.extend(child_lines)
            lines.append(f'{indent_str}}};')
        else:
            # Leaf node - check for attributes first
            attributes = node.get('attributes', [])

            if attributes:
                # Field has attributes - generate object type or union type
                base_type, _ = map_ebay_type_to_ts(ebay_type, occurrence)

                # Check if base type is a common type first
                if not base_type:
                    base_type_name = re.sub(r'\s*\(.*\)\s*', '', ebay_type).strip()
                    if common_types and base_type_name in common_types:
                        # Use common type by reference
                        base_type = base_type_name
                    elif type_map and base_type_name in type_map:
                        # Check type_map for inline expansion
                        type_def = type_map[base_type_name]
                        if type_def.get("kind") == "enum":
                            enum_values = type_def["values"]
                            base_type = ' | '.join(f"'{v}'" for v in enum_values)

                base_type_str = base_type or 'any'

                # Build object type with value field + attribute fields
                attr_fields = [f'value: {base_type_str}']
                for attr in attributes:
                    attr_type, _ = map_ebay_type_to_ts(attr['type'], attr['occurrence'])

                    # Check if attribute type is a common type first
                    if not attr_type:
                        attr_type_name = re.sub(r'\s*\(.*\)\s*', '', attr['type']).strip()
                        if common_types and attr_type_name in common_types:
                            # Use common type by reference
                            attr_type = attr_type_name
                        elif type_map and attr_type_name in type_map:
                            # Check type_map for inline expansion
                            type_def = type_map[attr_type_name]
                            if type_def.get("kind") == "enum":
                                enum_values = type_def["values"]
                                attr_type = ' | '.join(f"'{v}'" for v in enum_values)

                    attr_type_str = attr_type or 'any'
                    attr_fields.append(f"{attr['name']}: {attr_type_str}")

                obj_type = '{ ' + '; '.join(attr_fields) + '; }'

                # If base type exists (both base field and attribute field exist), create union
                if ebay_type:
                    final_type = f'{base_type_str} | {obj_type}'
                else:
                    # Only attribute field exists
                    final_type = obj_type

                lines.append(f'{indent_str}{normalized_name}{optional_marker}: {final_type};')
            else:
                # No attributes - normal type assignment
                ts_type, _ = map_ebay_type_to_ts(ebay_type, occurrence)

                # Check common types first, then type_map for enum or struct definitions
                if not ts_type:
                    base_type_name = re.sub(r'\s*\(.*\)\s*', '', ebay_type).strip()

                    # Priority 1: Check if it's a common type
                    if common_types and base_type_name in common_types:
                        # Use common type by reference
                        ts_type = base_type_name
                    # Priority 2: Check type_map for inline expansion
                    elif type_map and base_type_name in type_map:
                        type_def = type_map[base_type_name]

                        if type_def.get("kind") == "enum":
                            # Generate TypeScript union type from enum values
                            enum_values = type_def["values"]
                            ts_type = ' | '.join(f"'{v}'" for v in enum_values)
                        elif type_def.get("kind") == "struct":
                            # Generate nested object from struct fields
                            struct_fields = type_def["fields"]
                            field_lines = []
                            for field in struct_fields:
                                field_name = field["name"]
                                field_type_str = field["type"]
                                # Map the field type
                                field_ts_type, field_optional = map_ebay_type_to_ts(field_type_str, "")
                                if not field_ts_type:
                                    # Check if field type is a common type
                                    if common_types and field_type_str in common_types:
                                        field_ts_type = field_type_str
                                    # Check if field type is also in type_map
                                    elif type_map and field_type_str in type_map:
                                        field_type_def = type_map[field_type_str]
                                        if field_type_def.get("kind") == "enum":
                                            field_ts_type = ' | '.join(f"'{v}'" for v in field_type_def["values"])
                                        else:
                                            field_ts_type = 'any'
                                    else:
                                        field_ts_type = 'any'
                                field_lines.append(f"{field_name}?: {field_ts_type}")
                            ts_type = '{ ' + '; '.join(field_lines) + '; }'

                if ts_type:
                    lines.append(f'{indent_str}{normalized_name}{optional_marker}: {ts_type};')
                else:
                    # If we can't map the type, use 'any'
                    lines.append(f'{indent_str}{normalized_name}{optional_marker}: any;')

    return lines


def collect_used_types(tree: Dict[str, Any], type_map: Optional[Dict[str, Dict]], common_types: set) -> set:
    """
    Collect which common types are actually used in the tree.

    Args:
        tree: Tree structure of fields
        type_map: Optional mapping of type names to definitions
        common_types: Set of available common type names

    Returns:
        Set of common type names that are used
    """
    used = set()

    def traverse(node):
        if isinstance(node, dict):
            # Check if this node has a type
            if 'type' in node and node['type']:
                type_name = node['type'].strip()
                # Extract base type name (e.g., "AmountType(double)" -> "AmountType")
                base_type = re.sub(r'\s*\(.*\)\s*', '', type_name).strip()

                # Check if it's a common type
                if base_type in common_types:
                    used.add(base_type)

            # Check attributes
            if 'attributes' in node:
                for attr in node['attributes']:
                    attr_type = attr.get('type', '').strip()
                    if attr_type:
                        base_type = re.sub(r'\s*\(.*\)\s*', '', attr_type).strip()
                        if base_type in common_types:
                            used.add(base_type)

            # Recurse into children
            if 'children' in node and isinstance(node['children'], dict):
                for child in node['children'].values():
                    traverse(child)

    # Traverse the entire tree
    for node in tree.values():
        traverse(node)

    # Also check types referenced in struct definitions from type_map
    if type_map:
        for type_def in type_map.values():
            if type_def.get('kind') == 'struct':
                for field in type_def.get('fields', []):
                    field_type = field.get('type', '').strip()
                    if field_type in common_types:
                        used.add(field_type)

    return used


def generate_interface_name(url: str, default: str = 'EbayApiResponse') -> str:
    """
    Generate an interface name from the URL.

    Args:
        url: The URL of the API documentation
        default: Default name if extraction fails

    Returns:
        Interface name
    """
    # Try to extract API method name from URL
    # e.g., GetSellerList.html -> GetSellerListResponse
    match = re.search(r'/([A-Za-z]+)\.html', url)
    if match:
        method_name = match.group(1)
        return f'{method_name}Response'

    return default


def generate_typescript_interface(
    data: List[Dict[str, str]],
    interface_name: str = 'EbayApiResponse',
    url: Optional[str] = None,
    type_map: Optional[Dict[str, Dict]] = None,
    common_types: Optional[set] = None
) -> str:
    """
    Generate TypeScript interface from table data.

    Args:
        data: List of dictionaries containing table data
        interface_name: Name of the TypeScript interface
        url: Optional URL to include as a comment
        type_map: Optional mapping of type names to type definitions (enums or structs)
        common_types: Optional set of type names that should be imported from './common'

    Returns:
        TypeScript interface as a string
    """
    lines = []

    # Add URL as a simple comment if provided
    if url:
        lines.append(f'// {url}')

    # Build tree from data
    tree = build_tree(data)

    # Collect types used in this interface
    used_common_types = set()
    if common_types:
        used_common_types = collect_used_types(tree, type_map, common_types)

    # Always import StandardOutputFields since we extend it
    used_common_types.add('StandardOutputFields')

    # Add import statement if we're using any common types
    if used_common_types:
        import_list = ', '.join(sorted(used_common_types))
        lines.append(f"import type {{ {import_list} }} from './common';")
        lines.append('')

    # Interface extends StandardOutputFields
    lines.append(f'export interface {interface_name} extends StandardOutputFields {{')

    # Generate TypeScript from tree (no comments)
    type_lines = generate_typescript_from_tree(tree, indent=2, add_comments=False, type_map=type_map, common_types=common_types)
    lines.extend(type_lines)

    lines.append('}')
    lines.append('')

    return '\n'.join(lines)


def main():
    """Main function to generate TypeScript types."""
    import argparse

    parser = argparse.ArgumentParser(description='Generate TypeScript types from scraped data')
    parser.add_argument('input', help='Input JSON file with table data')
    parser.add_argument('--output', '-o', help='Output TypeScript file')
    parser.add_argument('--interface-name', '-n', help='Interface name')
    parser.add_argument('--url', help='Original URL (used to infer interface name and add as comment)')
    parser.add_argument('--no-resolve', action='store_true', help='Skip resolving custom types (faster but less accurate)')

    args = parser.parse_args()

    # Read the JSON data
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file '{args.input}' not found")
        return 1
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in '{args.input}': {e}")
        return 1

    # Generate interface name
    if args.interface_name:
        interface_name = args.interface_name
    elif args.url:
        interface_name = generate_interface_name(args.url)
    else:
        interface_name = 'EbayApiResponse'

    # Define common types (types that exist in common.ts and should be imported)
    # TODO: Could be loaded from a config file or parsed from common.ts
    common_types = {
        'StandardOutputFields',
        'CountryCodeType',
        'CurrencyCodeType',
        'AddressType',
        'DaysCodeType',
    }

    # Resolve types by default (unless --no-resolve is specified)
    type_map = None
    if not args.no_resolve:
        # Build tree to collect custom types
        tree = build_tree(data)
        custom_types = collect_custom_types(tree)

        # Remove common types from custom types to avoid duplicate resolution
        custom_types = custom_types - common_types

        if custom_types:
            type_map = resolve_type_definitions(custom_types)
        else:
            print("No custom types found to resolve")

    # Generate TypeScript interface
    ts_code = generate_typescript_interface(
        data,
        interface_name=interface_name,
        url=args.url,
        type_map=type_map,
        common_types=common_types
    )

    # Determine output path
    output_path = args.output
    if output_path:
        # Ensure types directory exists if output path includes it
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

    # Output
    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(ts_code)
        print(f"Generated TypeScript interface in {output_path}")
    else:
        print(ts_code)

    return 0


if __name__ == '__main__':
    exit(main())
