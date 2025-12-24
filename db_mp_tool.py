#!/usr/bin/env python3
"""
db_mp Tool - Unpack and Repack db_mp files for Where Winds Meet game

This tool allows:
- Unpack db_mp → Lua files + Export translate_words_map_en → CSV
- Pack Lua files → db_mp

Author: Auto-generated from multitool
License: MIT
"""

import os
import sys
import csv
import re
import sqlite3
import msgpack
import argparse
from pathlib import Path
from datetime import datetime

# Key for encrypt/decrypt db_mp
DB_MP_KEY = b"netease_hex_xor_encrypt_key"

# Increase field size limit for CSV
csv.field_size_limit(min(2**31 - 1, sys.maxsize))


def xor_crypt(data, key=DB_MP_KEY):
    """XOR encrypt/decrypt data"""
    return bytes((data[i] ^ key[i % len(key)]) for i in range(len(data)))


def unescape_lua_string(text):
    """
    Unescape Lua string with correct order to avoid errors
    Ensures UTF-8 encoding is preserved for Vietnamese and other languages
    """
    if not isinstance(text, str):
        text = str(text)
    
    # Note: Must process \\ first to avoid incorrectly unescaping other escape sequences
    # Use temporary marker to avoid conflicts
    # Use marker that is not a common character to avoid conflicts with Vietnamese text
    text = text.replace('\\\\', '\x01\x02')  # Temporary marker for backslash
    text = text.replace('\\n', '\n')
    text = text.replace('\\r', '\r')
    text = text.replace('\\t', '\t')
    text = text.replace('\\"', '"')
    text = text.replace("\\'", "'")
    text = text.replace('\x01\x02', '\\')  # Restore backslash
    return text


def format_lua_code(lua_code):
    """Format Lua code with proper indentation"""
    if not isinstance(lua_code, str):
        return lua_code
    
    lines = lua_code.strip().split('\n')
    if not lines:
        return lua_code
    
    # Remove excessive separator lines at start
    while lines and ('---' * 10 in lines[0] or lines[0].strip() == ''):
        lines.pop(0)
    
    # Add header comment
    header = "-- Lua hotfix patch\n-- Generated from hotfix data\n\n"
    
    return header + '\n'.join(lines)


def save_lua_patch(output_dir, key, lua_code):
    """Save Lua patch to .lua file"""
    os.makedirs(output_dir, exist_ok=True)
    
    # Clean key for filename
    clean_key = key.replace('<', '').replace('>', '').replace(':', '_')
    filename = f"{clean_key}.lua"
    filepath = os.path.join(output_dir, filename)
    
    # Format the Lua code
    formatted_code = format_lua_code(lua_code)
    
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(formatted_code)
        return filepath
    except Exception as e:
        print(f"  ❌ ERROR saving {filename}: {e}")
        return None


def parse_timestamp_from_key(key):
    """
    Parse timestamp from key hotfix_YYYYMMDD-HHMMSS
    Returns: datetime.date object or None if parsing fails
    """
    try:
        # Format: hotfix_20251219-202706
        if not key.startswith('hotfix_'):
            return None
        
        # Extract date part: 20251219
        date_part = key[7:15]  # 'hotfix_' is 7 characters, take next 8 characters
        if len(date_part) != 8:
            return None
        
        year = int(date_part[0:4])
        month = int(date_part[4:6])
        day = int(date_part[6:8])
        
        return datetime(year, month, day).date()
    except (ValueError, IndexError):
        return None


def extract_translate_en_from_lua(lua_content):
    """Extract ONLY translate_words_map_en from Lua content"""
    translations = []
    
    if "translate_words_map_en" not in lua_content:
        return translations
    
    # Find translate_words_map_en block
    en_pos = lua_content.find("['name']='translate_words_map_en'")
    if en_pos == -1:
        en_pos = lua_content.find('["name"]="translate_words_map_en"')
    
    if en_pos == -1:
        return translations
    
    # Find n_rows from this position - ONLY get translate_words_map_en block
    after_en = lua_content[en_pos:]
    
    # Find end point of translate_words_map_en block
    end_markers = [
        r"G\.hotfix_manager",
        r"table_data\s*=\s*dict\s*\(\s*['\"]name['\"]",
    ]
    
    block_end = len(after_en)
    for marker in end_markers:
        match = re.search(marker, after_en, re.DOTALL)
        if match and match.start() < block_end:
            block_end = match.start()
    
    # Only get the part from translate_words_map_en to end of block
    en_block = after_en[:block_end]
    
    # Find n_rows dict WITHIN this block
    n_rows_match = re.search(r"\[['\"]n_rows['\"]\]\s*=\s*dict\s*\((.*?)\)\s*\)\s*\)", en_block, re.DOTALL)
    if not n_rows_match:
        n_rows_match = re.search(r"\[['\"]n_rows['\"]\]\s*=\s*dict\s*\((.*?)\)\s*\)", en_block, re.DOTALL)
    
    if not n_rows_match:
        return translations
    
    n_rows_content = n_rows_match.group(1)
    
    # Extract entries: Separate pattern for single and double quotes for accuracy
    # Pattern for single-quoted strings: [ID]='text'
    pattern_single = r"\[(-?\d+)\]\s*=\s*'((?:[^'\\]|\\.)*)'"
    
    # Pattern for double-quoted strings: [ID]="text"
    pattern_double = r"\[(-?\d+)\]\s*=\s*\"((?:[^\"\\]|\\.)*)\""
    
    # Extract single-quoted entries
    for match in re.finditer(pattern_single, n_rows_content, re.DOTALL):
        text_id = match.group(1)
        text_content = match.group(2)
        text_content = unescape_lua_string(text_content)
        translations.append({
            'id': text_id,
            'text': text_content
        })
    
    # Extract double-quoted entries
    for match in re.finditer(pattern_double, n_rows_content, re.DOTALL):
        text_id = match.group(1)
        text_content = match.group(2)
        text_content = unescape_lua_string(text_content)
        translations.append({
            'id': text_id,
            'text': text_content
        })
    
    return translations


def unpack_db_mp(db_mp_path, lua_output_dir, csv_output_file, date_from=None, date_to=None):
    """
    Unpack db_mp → Lua files + Export translate_words_map_en → CSV
    
    Args:
        db_mp_path: Path to db_mp file
        lua_output_dir: Output directory for Lua files
        csv_output_file: Output CSV file for translations
        date_from: datetime.date or None - start date filter
        date_to: datetime.date or None - end date filter
    """
    db_path = Path(db_mp_path)
    if not db_path.exists():
        print(f"❌ db_mp file not found: {db_mp_path}")
        return False
    
    print("=== Unpacking db_mp and Exporting translate_words_map_en ===")
    print("")
    
    # Create output directories
    os.makedirs(lua_output_dir, exist_ok=True)
    
    con = sqlite3.connect(str(db_path))
    cur = con.cursor()
    
    cur.execute("SELECT key, content FROM localdb WHERE key LIKE 'hotfix_%' ORDER BY key")
    rows = cur.fetchall()
    
    # Filter by date range if specified
    if date_from and date_to:
        filtered_rows = []
        for key, content in rows:
            key_date = parse_timestamp_from_key(key)
            if key_date and date_from <= key_date <= date_to:
                filtered_rows.append((key, content))
        rows = filtered_rows
        print(f"📅 Filtered by date: {date_from} to {date_to}")
        print(f"📖 Found {len(rows)} hotfix entries (after filtering)")
    else:
        print(f"📖 Found {len(rows)} hotfix entries in db_mp")
    
    print("")
    
    # Stats
    lua_files_saved = 0
    all_translations = {}
    processed_translate_keys = []
    total_rows = len(rows)
    
    # Process each hotfix
    for i, (key, content) in enumerate(rows):
        if i % 10 == 0:
            print(f"  Processing {i+1}/{total_rows}...", end='\r')
        
        try:
            decrypted = xor_crypt(content)
            
            # IMPORTANT: msgpack can store strings as bytes or str
            # When using raw=True, it returns bytes if binary, or str if text
            # When using raw=False, it auto-decodes bytes to str (may use wrong encoding)
            # To ensure correct UTF-8, we need:
            # 1. Use raw=True to get original data
            # 2. If bytes, decode with UTF-8
            # 3. If str, may have been decoded incorrectly, need to fix
            
            unpacked = msgpack.unpackb(decrypted, raw=True)
            
            if isinstance(unpacked, bytes):
                # If bytes, decode with UTF-8 (strict to ensure correctness)
                try:
                    lua_content = unpacked.decode('utf-8', errors='strict')
                except UnicodeDecodeError:
                    # If strict decode fails, bytes may not be UTF-8
                    # Try with errors='replace' but log warning
                    lua_content = unpacked.decode('utf-8', errors='replace')
                    if '\ufffd' in lua_content:
                        print(f"\n  ⚠️ WARNING: {key} contains invalid UTF-8 characters")
            elif isinstance(unpacked, str):
                # If msgpack returns str, may have been decoded with wrong encoding
                # msgpack may use latin-1 or default encoding when decoding
                # Fix by: re-encode latin-1 (1-to-1 mapping) then decode UTF-8
                try:
                    # Encode latin-1 then decode UTF-8 to fix encoding
                    lua_content = unpacked.encode('latin-1').decode('utf-8', errors='strict')
                except (UnicodeEncodeError, UnicodeDecodeError):
                    # If fix fails, string may already be correct UTF-8 or cannot be fixed
                    # Test if it's valid UTF-8
                    try:
                        # If can encode UTF-8, may already be correct
                        test = unpacked.encode('utf-8')
                        lua_content = unpacked
                    except UnicodeEncodeError:
                        # If cannot encode UTF-8, may have invalid characters
                        # Try fix by replacing
                        lua_content = unpacked.encode('utf-8', errors='replace').decode('utf-8', errors='replace')
            else:
                # If other type, convert to string
                lua_content = str(unpacked)
            
            if not lua_content or not isinstance(lua_content, str):
                continue
            
            # Only unpack Lua files that have translate_words_map_en
            has_translate_map = False
            if "translate_words_map_en" in lua_content:
                if "['name']='translate_words_map_en'" in lua_content or '["name"]="translate_words_map_en"' in lua_content:
                    has_translate_map = True
            
            # Only save Lua file if it has translate_words_map_en
            if has_translate_map:
                saved_path = save_lua_patch(lua_output_dir, key, lua_content)
                if saved_path:
                    lua_files_saved += 1
                    if lua_files_saved <= 5:  # Only show first 5 files
                        print(f"\n  ✅ Saved: {os.path.basename(saved_path)}")
                
                # Extract translate_words_map_en
                translations = extract_translate_en_from_lua(lua_content)
                if translations:
                    processed_translate_keys.append(key)
                    for trans in translations:
                        all_translations[trans['id']] = trans['text']
        
        except Exception as e:
            print(f"\n  ❌ ERROR processing {key}: {e}")
            continue
    
    con.close()
    
    print(f"\n  Processed {total_rows} entries")
    
    # Save CSV
    translation_count = 0
    if all_translations:
        sorted_items = sorted(all_translations.items(), key=lambda x: int(x[0]) if x[0].lstrip('-').isdigit() else 0)
        
        with open(csv_output_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow(['ID', 'OriginalText'])
            for text_id, text in sorted_items:
                # Ensure text is valid UTF-8 before writing
                if not isinstance(text, str):
                    text = str(text)
                text = text.encode('utf-8', errors='replace').decode('utf-8', errors='replace')
                
                # Replace actual newlines with \n
                text_escaped = text.replace('\n', '\\n').replace('\r', '')
                writer.writerow([text_id, text_escaped])
        
        translation_count = len(sorted_items)
    
    print("")
    print("=" * 70)
    print(f"✅ Completed!")
    print(f"📊 Lua files saved: {lua_files_saved}")
    print(f"📊 Directory: {lua_output_dir}/")
    print(f"")
    if translation_count > 0:
        print(f"📄 Translate CSV exported: {os.path.basename(csv_output_file)}")
        print(f"📊 Total entries: {translation_count:,}")
        print(f"📊 Processed from {len(processed_translate_keys)} hotfix keys")
    else:
        print(f"⚠️  No translate_words_map_en found")
    
    return True


def pack_db_mp(lua_dir, db_mp_path):
    """
    Pack Lua files into db_mp
    
    Args:
        lua_dir: Directory containing Lua files (hotfix_*.lua)
        db_mp_path: Path to db_mp file
    """
    lua_dir_path = Path(lua_dir)
    if not lua_dir_path.exists():
        print(f"❌ Directory not found: {lua_dir}")
        return False
    
    db_path = Path(db_mp_path)
    if not db_path.exists():
        print(f"❌ db_mp file not found: {db_mp_path}")
        return False
    
    # Find all hotfix Lua files (excluding .bak)
    lua_files = [f for f in lua_dir_path.glob("hotfix_*.lua") if not f.name.endswith('.bak')]
    
    if not lua_files:
        print(f"❌ No hotfix_*.lua files found in {lua_dir}")
        return False
    
    print(f"📦 Packing {len(lua_files)} Lua files into db_mp...")
    print(f"📁 Lua directory: {lua_dir}")
    print(f"💾 db_mp file: {os.path.basename(db_mp_path)}")
    print("")
    
    success_count = 0
    total_files = len(lua_files)
    
    for i, lua_file in enumerate(sorted(lua_files)):
        print(f"  Processing {i+1}/{total_files}: {lua_file.name}...", end='\r')
        
        try:
            # Extract key name from filename (hotfix_YYYYMMDD-HHMMSS.lua)
            key_name = lua_file.stem
            
            # Read Lua content
            try:
                lua_content = lua_file.read_text(encoding='utf-8', errors='replace')
            except Exception as e:
                print(f"\n  ❌ Cannot read file {lua_file.name}: {e}")
                continue
            
            # Pack and encrypt
            packed = msgpack.packb(lua_content, use_bin_type=True)
            crypted = xor_crypt(packed)
            
            # Inject to db_mp
            con = sqlite3.connect(str(db_path))
            cur = con.cursor()
            
            # Check if exists
            cur.execute("SELECT key FROM localdb WHERE key = ?", (key_name,))
            if cur.fetchone():
                cur.execute("UPDATE localdb SET content = ? WHERE key = ?", (crypted, key_name))
                action = "UPDATED"
            else:
                cur.execute("INSERT INTO localdb(key, content) VALUES(?, ?)", (key_name, crypted))
                action = "INSERTED"
            
            con.commit()
            con.close()
            
            print(f"\n  ✅ {action:8s} {key_name} ({len(crypted):,} bytes)")
            success_count += 1
            
        except Exception as e:
            print(f"\n  ❌ Error packing {lua_file.name}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    print("")
    print("=" * 70)
    print(f"✅ Completed!")
    print(f"📊 Success: {success_count}/{total_files}")
    print(f"💾 db_mp file has been updated")
    print(f"🎮 Restart game to apply changes")
    
    return True


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description='db_mp Tool - Unpack and Repack db_mp files for Where Winds Meet game',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Unpack db_mp
  python db_mp_tool.py unpack db_mp output/lua output.csv
  
  # Unpack with date filter
  python db_mp_tool.py unpack db_mp output/lua output.csv --date-from 2025-12-19 --date-to 2025-12-22
  
  # Pack Lua files into db_mp
  python db_mp_tool.py pack lua_dir db_mp
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Unpack command
    unpack_parser = subparsers.add_parser('unpack', help='Unpack db_mp → Lua files + CSV')
    unpack_parser.add_argument('db_mp', help='Path to db_mp file')
    unpack_parser.add_argument('lua_output', help='Output directory for Lua files')
    unpack_parser.add_argument('csv_output', help='Output CSV file for translations')
    unpack_parser.add_argument('--date-from', type=str, help='Start date filter (YYYY-MM-DD)')
    unpack_parser.add_argument('--date-to', type=str, help='End date filter (YYYY-MM-DD)')
    
    # Pack command
    pack_parser = subparsers.add_parser('pack', help='Pack Lua files → db_mp')
    pack_parser.add_argument('lua_dir', help='Directory containing Lua files (hotfix_*.lua)')
    pack_parser.add_argument('db_mp', help='Path to db_mp file')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    if args.command == 'unpack':
        date_from = None
        date_to = None
        if args.date_from:
            try:
                date_from = datetime.strptime(args.date_from, '%Y-%m-%d').date()
            except ValueError:
                print(f"❌ Error: Invalid date: {args.date_from} (must be YYYY-MM-DD)")
                return
        if args.date_to:
            try:
                date_to = datetime.strptime(args.date_to, '%Y-%m-%d').date()
            except ValueError:
                print(f"❌ Error: Invalid date: {args.date_to} (must be YYYY-MM-DD)")
                return
        
        if (args.date_from and not args.date_to) or (args.date_to and not args.date_from):
            print("❌ Error: Must specify both --date-from and --date-to or neither")
            return
        
        unpack_db_mp(args.db_mp, args.lua_output, args.csv_output, date_from, date_to)
    
    elif args.command == 'pack':
        pack_db_mp(args.lua_dir, args.db_mp)


if __name__ == '__main__':
    main()
