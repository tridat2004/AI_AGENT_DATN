"""Bounded, memory-only CV extraction. No OCR and no original document storage."""
import io
import json
import subprocess
import sys
import zipfile
from defusedxml.ElementTree import fromstring
from pypdf import PdfReader


def parse_document(data:bytes,filename:str)->str:
    if not data or len(data)>5*1024*1024: raise ValueError('Choose a file up to 5 MB.')
    extension=filename.rsplit('.',1)[-1].lower()
    try:
        if extension=='txt': text=data.decode('utf-8-sig')
        elif extension=='docx':
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if len(archive.infolist())>1000 or sum(i.file_size for i in archive.infolist())>10*1024*1024: raise ValueError('Document is too complex. Paste the CV text instead.')
                node=fromstring(archive.read('word/document.xml'))
                text=' '.join(n.text or '' for n in node.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'))
        elif extension=='pdf':
            if not data.startswith(b'%PDF-'): raise ValueError('Invalid PDF.')
            reader=PdfReader(io.BytesIO(data),strict=True)
            if reader.is_encrypted: raise ValueError('Use an unencrypted PDF or paste the CV text.')
            if len(reader.pages)>30: raise ValueError('Use a CV with at most 30 pages.')
            parts=[]
            for page in reader.pages:
                content=page.get_contents()
                if content is not None and len(content.get_data())>2*1024*1024: raise ValueError('PDF is too complex. Paste the CV text instead.')
                parts.append(page.extract_text() or '')
                if sum(map(len,parts))>12000: raise ValueError('Use at most 12,000 characters of CV text.')
            text='\n'.join(parts)
        else: raise ValueError('Choose PDF, DOCX or UTF-8 TXT.')
    except ValueError: raise
    except Exception as error: raise ValueError('Unable to read this document. Paste the CV text instead.') from error
    text=text.strip()
    if len(text)<20: raise ValueError('No readable CV text found. Paste the CV text instead; scanned PDFs need OCR.')
    if len(text)>12000: raise ValueError('Use at most 12,000 characters of CV text.')
    return text


def parse_document_isolated(data:bytes,filename:str)->str:
    process=subprocess.run(
        [sys.executable,'-m','app.services.cv_parser',filename],
        input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=False,
    )
    try: result=json.loads(process.stdout)
    except (ValueError,UnicodeDecodeError) as error:
        raise ValueError('Unable to read document. Paste the CV text instead.') from error
    if not isinstance(result,dict):
        raise ValueError('Unable to read document. Paste the CV text instead.')
    if result.get('error'): raise ValueError(result['error'])
    text=result.get('text')
    if not isinstance(text,str):
        raise ValueError('Unable to read document. Paste the CV text instead.')
    return text


if __name__=='__main__':
    try: print(json.dumps({'text':parse_document(sys.stdin.buffer.read(),sys.argv[1])}))
    except ValueError as error: print(json.dumps({'error':str(error)}))
