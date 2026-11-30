import pypdf

reader = pypdf.PdfReader('c:/PROJECTS/AGENTWARE 72hrs Hackathon/Agentware/ai-server/data/test_output.pdf')
print('Page count:', len(reader.pages))
text = ''
for i, page in enumerate(reader.pages):
    page_text = page.extract_text() or ''
    text += f'\n--- Page {i+1} ---\n' + page_text

print('\nPDF Content Excerpt (first 500 chars):')
print(text[:500])

checks = [
    'Hospital-Management-System',
    'Executive Summary',
    'Project Architecture',
    'Technology Stack',
    'Security Vulnerabilities',
    'Code Quality',
    'Recommendations',
    'CODE QUALITY SCORE'
]
print('\nContent verification checks:')
for c in checks:
    print(f'Contains "{c}": {c in text}')
