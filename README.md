# db_mp Tool

A Python tool for unpacking and repacking `db_mp` database files for **Where Winds Meet** game.

![Python](https://img.shields.io/badge/python-3.7+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

## 📸 Screenshots

![Game Screenshot 1](images/Screenshot_3.png)

![Game Screenshot 2](images/Screenshot_4.png)

![Game Screenshot 3](images/Screenshot_5.png)

![Game Screenshot 4](images/Screenshot_6.png)

![Game Screenshot 5](images/Screenshot_7.png)

![Game Screenshot 6](images/Screenshot_8.png)

![Game Screenshot 7](images/Screenshot_9.png)

## ✨ Features

- **Unpack db_mp**: Extract `db_mp` → Lua files + Export `translate_words_map_en` → CSV
- **Pack db_mp**: Pack Lua files (`hotfix_*.lua`) → `db_mp`
- **Date Filter**: Filter hotfix entries by date range when unpacking
- **UTF-8 Support**: Proper UTF-8 encoding handling for Vietnamese and other languages
- **Translation Export**: Automatically extract and export translation data to CSV

## 🚀 Quick Start

### Installation

```bash
pip install msgpack
```

### Usage

#### Unpack db_mp

Extract `db_mp` file and export translations:

```bash
python db_mp_tool.py unpack <db_mp_file> <lua_output_dir> <csv_output_file>
```

**Example:**
```bash
python db_mp_tool.py unpack db_mp output/lua translations.csv
```

**With date filter:**
```bash
python db_mp_tool.py unpack db_mp output/lua translations.csv --date-from 2025-12-19 --date-to 2025-12-22
```

**Output:**
- Lua files saved to `lua_output_dir` (only files containing `translate_words_map_en`)
- CSV file with translations exported to `csv_output_file`

#### Pack db_mp

Pack Lua files into `db_mp`:

```bash
python db_mp_tool.py pack <lua_dir> <db_mp_file>
```

**Example:**
```bash
python db_mp_tool.py pack lua_files db_mp
```

**Note:**
- Only files matching `hotfix_*.lua` pattern will be packed
- `.bak` files are automatically ignored
- Existing keys in db_mp will be UPDATED; new keys will be INSERTED

## 📋 Requirements

- Python 3.7+
- `msgpack` library

Install dependencies:
```bash
pip install -r requirements.txt
```

## 📁 File Formats

### db_mp Database

SQLite database containing hotfix patches:
- **Table**: `localdb`
- **Columns**: `key` (TEXT), `content` (BLOB)
- **Key format**: `hotfix_YYYYMMDD-HHMMSS`
- **Content**: Lua code packed with msgpack and encrypted with XOR

### Lua Hotfix Files

Format of Lua hotfix files:
```lua
-- Lua hotfix patch
-- Generated from hotfix data

local table_data = nil

table_data = dict(
    ['name']='translate_words_map_en',
    ['t_len']=12345,
    ['n_rows']=dict(
        [-123456789]='Text content here',
        [987654321]='Another text',
        ...
    )
)

G.hotfix_manager:update_table(table_data)
```

### CSV Export

CSV export format:
```csv
ID;OriginalText
-123456789;Text content here
987654321;Another text
```

- **Delimiter**: `;`
- **Encoding**: UTF-8 with BOM
- **Newlines**: Escaped as `\n` in text fields

## 🔧 Encoding Handling

The tool automatically handles encoding issues:

1. **Unpack**:
   - Uses `raw=True` when unpacking msgpack to get original bytes
   - Decodes with UTF-8 (strict), falls back to `errors='replace'` if needed
   - Fixes encoding if msgpack decoded incorrectly (latin-1 → UTF-8)

2. **Pack**:
   - Reads Lua files with UTF-8 encoding
   - Packs into msgpack with `use_bin_type=True`
   - Encrypts with XOR using key `netease_hex_xor_encrypt_key`

## ⚠️ Important Notes

- **Backup**: Always backup your `db_mp` file before packing
- **Game Restart**: Restart the game after packing to apply changes
- **File Naming**: Lua files must follow format `hotfix_YYYYMMDD-HHMMSS.lua` for successful packing
- **Date Filter**: When using date filter, both `--date-from` and `--date-to` must be specified

## 📖 Command Reference

### Unpack Command

```
python db_mp_tool.py unpack <db_mp> <lua_output> <csv_output> [--date-from YYYY-MM-DD] [--date-to YYYY-MM-DD]
```

**Arguments:**
- `db_mp`: Path to db_mp database file
- `lua_output`: Output directory for Lua files
- `csv_output`: Output CSV file for translations
- `--date-from`: Start date filter (YYYY-MM-DD)
- `--date-to`: End date filter (YYYY-MM-DD)

### Pack Command

```
python db_mp_tool.py pack <lua_dir> <db_mp>
```

**Arguments:**
- `lua_dir`: Directory containing hotfix Lua files
- `db_mp`: Path to db_mp database file

## 🐛 Troubleshooting

### Common Issues

**Issue**: `UnicodeDecodeError` when unpacking
- **Solution**: The tool automatically handles encoding issues. If problems persist, check if the db_mp file is corrupted.

**Issue**: No Lua files found when packing
- **Solution**: Ensure Lua files follow the naming pattern `hotfix_YYYYMMDD-HHMMSS.lua` and are in the specified directory.

**Issue**: Translations not exported
- **Solution**: Only hotfix entries containing `translate_words_map_en` are processed. Check if your db_mp contains translation data.

## 📝 Examples

### Example 1: Extract all translations

```bash
python db_mp_tool.py unpack db_mp ./lua_output ./translations.csv
```

### Example 2: Extract translations from specific date range

```bash
python db_mp_tool.py unpack db_mp ./lua_output ./translations.csv --date-from 2025-12-01 --date-to 2025-12-31
```

### Example 3: Pack modified Lua files

```bash
python db_mp_tool.py pack ./modified_lua db_mp
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 💬 Community

**Vietnamese Localization Discord**: [Join our Discord server](https://discord.gg/FaS4PDNVvX)

Join our community for discussions, updates, and support related to Vietnamese localization for Where Winds Meet.

---

**Note**: This tool is for educational and translation purposes only. Use at your own risk.
