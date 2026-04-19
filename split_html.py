import os

# Create template directories
os.makedirs('app/templates/components', exist_ok=True)

with open('index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Instead of complex regex matching that might fail, we will manually locate the indices
# of the major div blocks and extract them.
import re

def extract_div(html, div_id):
    pattern = f'<div id="{div_id}"'
    start_idx = html.find(pattern)
    if start_idx == -1:
        pattern = f'<div class="section" id="{div_id}">'
        start_idx = html.find(pattern)
        if start_idx == -1:
            pattern = f'<div class="section active" id="{div_id}">'
            start_idx = html.find(pattern)
            if start_idx == -1:
                return html, ""
    
    # simple parsing to find matching closing div
    open_divs = 0
    end_idx = start_idx
    while end_idx < len(html):
        if html.startswith('<div', end_idx):
            open_divs += 1
            end_idx += 4
        elif html.startswith('</div', end_idx):
            open_divs -= 1
            if open_divs == 0:
                end_idx = html.find('>', end_idx) + 1
                break
            end_idx += 5
        else:
            end_idx += 1
            
    extracted = html[start_idx:end_idx]
    remainder = html[:start_idx] + f"{{% include 'components/{div_id}.html' %}}" + html[end_idx:]
    return remainder, extracted

sections = [
    'auth-screen',
    'sec-dashboard',
    'sec-tasks',
    'sec-notes',
    'sec-files',
    'sec-ai',
    'sec-settings',
    'sec-admin',
    'task-modal',
    'note-modal',
    'user-modal',
    'faq-modal',
    'img-modal'
]

for sec in sections:
    content, ext = extract_div(content, sec)
    if ext:
        with open(f'app/templates/components/{sec}.html', 'w', encoding='utf-8') as f:
            f.write(ext)

# Write the final base layout
with open('app/templates/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Template extraction complete.")
