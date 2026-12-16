import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import pymupdf as pdf

from scan import analyse, inspect


class ScanTests(TestCase):
    def test_text_layer_first_page_only_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp)
            f=cache/'2013-03-22.pdf'
            with pdf.open() as doc:
                page=doc.new_page()
                page.insert_text((40,42),'Nxxx,2013-03-22,A,001')
                page.insert_text((40,70),'Heat Map of the Universe')
                page.insert_textbox((40,105,540,700),'Local news and weather. '*80)
                doc.new_page().insert_text((40,70),'Astronauts on the Moon')
                doc.save(f)
            with patch('scan.subprocess.run',side_effect=AssertionError('OCR unnecessary')):
                record=inspect(f.stem,f,cache)
            self.assertEqual(record['method'],'text')
            self.assertEqual([h['term'] for h in record['hits']],['Heat Map of the Universe'])
            with patch('scan.read_page',side_effect=AssertionError('cache miss')):
                self.assertEqual(inspect(f.stem,f,cache),record)

    def test_raster_pdf_needs_ocr(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp)
            f=cache/'2013-03-22.pdf'
            with pdf.open() as doc, pdf.open() as image:
                page=image.new_page()
                page.insert_text((30,85),'A heat map of the universe',fontsize=25)
                page.insert_text((30,130),'A satellite reveals the cosmos in detail.',fontsize=16)
                page.insert_text((30,165),'A view of the cosmic microwave background.',fontsize=16)
                rendered=page.get_pixmap(matrix=pdf.Matrix(2,2))
                raster=doc.new_page()
                raster.insert_image(raster.rect,pixmap=rendered)
                doc.save(f)
            result=inspect(f.stem,f,cache)
            self.assertEqual(result['method'],'ocr')
            self.assertIn('heat map of the universe',[h['term'].lower() for h in result['hits']])

    def test_spread_and_wrong_day(self):
        lines=[(600,5,'2013-03-22,A,001'),(50,200,'NASA and the Moon'),
               (630,140,'Film review of Asteroid City. '*5),(630,155,'Cosmic micro-'),
               (630,165,'wave background')]
        record=analyse('2013-03-22','ocr',lines,1000,1000)
        self.assertEqual([h['term'] for h in record['hits']],['Cosmic microwave'])
        with self.assertRaises(ValueError):
            analyse('2013-03-21','ocr',lines,1000,1000)
