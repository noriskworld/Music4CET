import json
import re
from bs4 import BeautifulSoup

def parse_cet_html(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        html_content = f.read()

    soup = BeautifulSoup(html_content, 'html.parser')
    songs_data = []
    
    # helper to find the next element with specific text
    def find_section_header(start_element, section_text_list):
        curr = start_element
        while curr:
            curr = curr.find_next()
            if not curr: break
            text = curr.get_text(strip=True)
            if any(s in text for s in section_text_list):
                 # Check if it looks like a header (h1, h2, h3 or bold p)
                 if curr.name in ['h1', 'h2', 'h3'] or (curr.name == 'p' and curr.find('b')):
                     return curr
        return None

    lesson_headers = soup.find_all('h1')
    lesson_headers = [h for h in lesson_headers if "音乐精读教案" in h.get_text()]
    
    print(f"Found {len(lesson_headers)} lesson plans.")

    for header in lesson_headers:
        try:
            song_entry = {}
            title_text = header.get_text(strip=True)
            title = re.sub(r'\s*-\s*CET.*', '', title_text)
            title = re.sub(r'^\W+', '', title)
            title = title.replace("音乐精读教案模板", "").strip()
            # Clean title: replace newlines with space
            title = re.sub(r'\s+', ' ', title).strip()
            
            if "[Song Title]" in title: continue

            print(f"Processing: {title}")
            song_entry['title'] = title
            
            # Limit scope to next lesson header or end of file
            next_lesson_header = header.find_next('h1')
            while next_lesson_header and "音乐精读教案" not in next_lesson_header.get_text():
                next_lesson_header = next_lesson_header.find_next('h1')
            
            # Helper to search within scope
            def search_in_scope(key_patterns):
                curr = header
                while curr and (curr != next_lesson_header):
                    text = curr.get_text(strip=True)
                    for key in key_patterns:
                        if key in text:
                            return curr, text
                    curr = curr.find_next()
                return None, None

            # 1. Meta Info
            # Artist
            _, artist_text = search_in_scope(["Artist", "歌手"])
            if artist_text:
                song_entry['artist'] = re.split(r"(Artist|歌手).*[:：]", artist_text, flags=re.IGNORECASE)[-1].strip()
                # Clean up if Genre is in the same line
                if "Genre" in song_entry['artist'] or "风格" in song_entry['artist']:
                    parts = re.split(r"(Genre|风格)", song_entry['artist'], flags=re.IGNORECASE)
                    song_entry['artist'] = parts[0].strip().rstrip('/').strip()
                    if len(parts) > 1:
                         song_entry['genre'] = parts[-1].split(":", 1)[-1].strip()
            
            # Genre (if not found above)
            if 'genre' not in song_entry:
                _, genre_text = search_in_scope(["Genre", "风格"])
                if genre_text:
                    song_entry['genre'] = re.split(r"(Genre|风格).*[:：]", genre_text, flags=re.IGNORECASE)[-1].strip()
            
            # Difficulty
            _, diff_text = search_in_scope(["Difficulty", "难度"])
            if diff_text:
                diff_val = re.split(r"(Difficulty|难度).*[:：]", diff_text, flags=re.IGNORECASE)[-1].strip()
                song_entry['difficulty'] = diff_val.count('⭐') if '⭐' in diff_val else 2
            
            # Core Point
            _, point_text = search_in_scope(["Core Exam Point", "Core Point", "核心考点"])
            if point_text:
                song_entry['point'] = re.split(r"(Point|考点).*[:：]", point_text, flags=re.IGNORECASE)[-1].strip()
            
            # ID
            _, id_text = search_in_scope(["No.", "序号"])
            if id_text:
                match = re.search(r'(No\.|序号).*?(\d+)', id_text, re.IGNORECASE)
                if match:
                    song_entry['id'] = int(match.group(2))
            
            if 'id' not in song_entry:
                 song_entry['id'] = abs(hash(title)) % 1000 + 100

            # 2. Vocab
            vocab_list = []
            vocab_node, _ = search_in_scope(["Vocabulary", "Vocab", "词汇"])
            if vocab_node:
                curr = vocab_node
                count = 0
                while curr and (curr != next_lesson_header) and count < 30: 
                    curr = curr.find_next()
                    if not curr: break
                    text = curr.get_text(strip=True)
                    if any(x in text for x in ["Step-by-Step", "Teaching Steps", "教学步骤"]): break
                    
                    # Pattern 1: 1. Word: Def
                    match1 = re.search(r'^\d+\.\s*([A-Za-z\s]+)[:：](.+)', text)
                    if match1:
                        vocab_list.append({"word": match1.group(1).strip(), "def": match1.group(2).strip(), "note": ""})
                        continue

                    # Pattern 2: Bullet point + Italic/Bold Word
                    if "○" in text or "●" in text:
                        cleaned = text.replace("○", "").replace("●", "").strip()
                        match2 = re.match(r'([A-Za-z\s]+)(\(.*\)|[:：].*)', cleaned)
                        if match2:
                            word = match2.group(1).strip()
                            defn = match2.group(2).strip()
                            vocab_list.append({"word": word, "def": defn, "note": ""})
                    
                    count += 1
            song_entry['vocab'] = vocab_list

            # 3. Cloze
            cloze_list = []
            cloze_node, _ = search_in_scope(["Cloze Test", "核心词听写"])
            if cloze_node:
                curr = cloze_node
                count = 0
                while curr and (curr != next_lesson_header) and count < 20:
                    curr = curr.find_next()
                    if not curr: break
                    text = curr.get_text(separator="\n", strip=True) 
                    if "Answer Key" in text or "Phase 2" in text: break
                    
                    if "__________" in text:
                        cleaned_lines = text.split('\n')
                        for line in cleaned_lines:
                             if "__________" in line:
                                 # Remove leading bullets or numbers
                                 line_clean = re.sub(r'^\d+\.\s*', '', line)
                                 line_clean = re.sub(r'^[○●]\s*', '', line_clean)
                                 # Remove quotes if they are wrapping the sentence
                                 line_clean = line_clean.strip('"')
                                 cloze_list.append({"text": line_clean, "answer": "?"})
                    count += 1
            
            # Answers
            ans_node, ans_text = search_in_scope(["Answer Key", "答案"])
            if ans_text:
                answers = re.findall(r'\(\d+\)\s*([a-zA-Z\s]+)', ans_text)
                for i, ans in enumerate(answers):
                    if i < len(cloze_list):
                        cloze_list[i]['answer'] = ans.strip()
            
            song_entry['cloze'] = cloze_list

            # 4. Syntax
            syntax_entry = {}
            syntax_node, _ = search_in_scope(["Syntax Master", "长难句"])
            if syntax_node:
                curr = syntax_node
                for _ in range(10):
                    curr = curr.find_next()
                    if not curr: break
                    text = curr.get_text(strip=True)
                    if "Target Sentence" in text:
                        if ":" in text or "：" in text:
                            syntax_entry['target'] = re.split(r"[:：]", text, 1)[1].strip()
                        else:
                            nxt = curr.find_next()
                            if nxt: syntax_entry['target'] = nxt.get_text(strip=True)
                        break
                
                curr = syntax_node
                for _ in range(30):
                    curr = curr.find_next()
                    if not curr: break
                    text = curr.get_text(strip=True)
                    if "Translation" in text or "参考译文" in text:
                         syntax_entry['translation'] = re.split(r"[:：]", text, 1)[-1].strip()
                         break
            song_entry['syntax'] = syntax_entry

            # 5. Grammar
            grammar_entry = {}
            grammar_node, _ = search_in_scope(["Grammar Focus", "语法精讲"])
            if grammar_node:
                curr = grammar_node
                for _ in range(10):
                    curr = curr.find_next()
                    if not curr: break
                    text = curr.get_text(strip=True)
                    if "Rule" in text or "考点解析" in text:
                        grammar_entry['rule'] = re.split(r"[:：]", text, 1)[-1].strip()
                        break
            song_entry['grammar'] = grammar_entry

            songs_data.append(song_entry)

        except Exception as e:
            print(f"Error processing {title}: {e}")
            continue

    return songs_data

if __name__ == "__main__":
    data = parse_cet_html('/Users/yunweihu/Documents/code/Music4CET/CET.html')
    print(json.dumps(data, indent=4, ensure_ascii=False))
    
    with open('extracted_songs.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
