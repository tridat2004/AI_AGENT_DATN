import asyncio, io, unittest, zipfile
from app.services.cv_parser import parse_document, parse_document_isolated
class CvParserTests(unittest.TestCase):
    def test_docx_and_text(self):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as archive:
            archive.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>React developer with SQL experience</w:t></w:r></w:p></w:document>')
        self.assertIn('React developer',parse_document(stream.getvalue(),'cv.docx'))
        self.assertIn('SQL',parse_document(b'React developer with SQL experience','cv.txt'))
    def test_reject_bad_files(self):
        for data,name in [(b'garbage','cv.pdf'),(b'garbage','cv.docx'),(b'text','cv.exe'),(b'x'*5242881,'cv.txt')]:
            with self.subTest(name=name),self.assertRaises(ValueError):parse_document(data,name)
    def test_blank_pdf(self):
        from pypdf import PdfWriter
        stream=io.BytesIO(); writer=PdfWriter();writer.add_blank_page(width=100,height=100);writer.write(stream)
        with self.assertRaisesRegex(ValueError,'Paste'):parse_document(stream.getvalue(),'scan.pdf')
    def test_docx_entities(self):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as archive: archive.writestr('word/document.xml','<!DOCTYPE foo [<!ENTITY x "secret">]><foo>&x;</foo>')
        with self.assertRaises(ValueError):parse_document(stream.getvalue(),'cv.docx')
    def test_isolated_parser_works_with_selector_event_loop(self):
        loop=asyncio.SelectorEventLoop()
        try:
            text=loop.run_until_complete(asyncio.to_thread(parse_document_isolated,b'React developer with SQL experience','cv.txt'))
        finally:
            loop.close()
        self.assertIn('React developer',text)
