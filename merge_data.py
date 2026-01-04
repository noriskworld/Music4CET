import json
import re

# Load extracted data
with open('extracted_songs.json', 'r', encoding='utf-8') as f:
    extracted_data = json.load(f)

# Load existing data from HTML
with open('Music4CET.html', 'r', encoding='utf-8') as f:
    html_content = f.read()

# Extract songsData var block
match = re.search(r'const songsData = (\[.*?\]);', html_content, re.DOTALL)
if not match:
    print("Could not find songsData in HTML")
    exit(1)

js_content = match.group(1)

# Convert JS object literal to JSON
# 1. Remove comments
js_content = re.sub(r'//.*', '', js_content)
# 2. Quote keys (simple keys assumed)
# Matches " key:" -> " "key":"
js_content = re.sub(r'(\s)([a-zA-Z0-9_]+):', r'\1"\2":', js_content)
# 3. Trailing commas
js_content = re.sub(r',(\s*[}\]])', r'\1', js_content)

try:
    existing_data = json.loads(js_content)
    print(f"Loaded {len(existing_data)} existing songs.")
except Exception as e:
    print(f"Failed to parse converted JSON: {e}")
    # Save the conversion attempt for debugging
    with open('debug_js_conversion.txt', 'w') as f:
        f.write(js_content)
    exit(1)

# Fix Extracted ID mapping
for s in extracted_data:
    if s['title'] == "Easy On Me":
        s['id'] = 22
    if "Greatest" in s['title'] and "Love" in s['title']:
        s['id'] = 21

# Merge logic
for new_song in extracted_data:
    song_id = new_song.get('id')
    title = new_song.get('title')
    
    matched = None
    # Try ID match first
    for ex in existing_data:
        if ex['id'] == song_id:
            matched = ex
            break
    
    # Try title match if no ID match
    if not matched and title:
        for ex in existing_data:
            if ex['title'].lower() == title.lower():
                matched = ex
                break
    
    if matched:
        print(f"Merging data for ID {matched['id']}: {matched['title']}")
        # Overwrite complex fields
        for field in ['vocab', 'cloze', 'syntax', 'grammar']:
            if new_song.get(field):
                matched[field] = new_song[field]
                # Syntax blocks fix
                if field == 'syntax' and 'blocks' not in matched['syntax']:
                    target = matched['syntax'].get('target', '')
                    matched['syntax']['blocks'] = [{"type": "Text", "text": target}]

# Serialize back to JSON/JS
# We want it to look like the original JS somewhat
new_songs_data_str = json.dumps(existing_data, indent=4, ensure_ascii=False)

# Replace in HTML
start, end = match.span(1)
new_html = html_content[:start] + new_songs_data_str + html_content[end:]

with open('Music4CET.html', 'w', encoding='utf-8') as f:
    f.write(new_html)

print("Successfully updated Music4CET.html")
