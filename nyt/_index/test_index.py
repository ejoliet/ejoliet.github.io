"""Run with python3 -B -m unittest discover -s nyt/_index."""
import json
from pathlib import Path
import tempfile
import unittest
from indexer import from_document, in_topic, PHOTOS
from refresh import refresh, DATA, STATS, PAGE

DOCUMENT = dict(print_section='A', print_page='1', pub_date='2026-12-07',
                headline={'main':'A new perspective'}, web_url='https://www.nytimes.com/example')


class PhotoIndexTests(unittest.TestCase):
    def test_planck_photo_and_print_dates(self):
        sky=json.JSONDecoder().raw_decode(PAGE.read_text().split(DATA)[1])[0]
        row=sky['2013-03-22'][0]
        self.assertEqual(row[3:5],['Deep space','planck'])
        self.assertEqual(row[6]['articlePage'],'A10')
        self.assertTrue(in_topic('Page-one photos',row))
        self.assertTrue(in_topic('Page-one photos',sky['2026-04-07'][0]))
        self.assertFalse(in_topic('Page-one photos',sky['2025-06-24'][0]))
        for day,word in [('2023-04-21','Starship'),('2023-08-24','Chandrayaan-3')]:
            hits=[d for d,rows in sky.items() for r in rows if r[1]==sky[day][0][1]]
            self.assertEqual(hits,[day])
            self.assertIn(word,str(sky[day][0]))

    def test_photo_fields(self):
        for fields in [
            dict(multimedia=[{'caption':'NASA Roman first images'}]),
            dict(multimedia={'default':{'alt_text':'Roman Space Telescope'}}),
            dict(keywords=[{'value':'WFIRST'}]),
            dict(headline={}, caption='NASA’s Roman Telescope'),
        ]:
            day, row = from_document(dict(DOCUMENT, print_date='2026-12-09', **fields))
            self.assertEqual(day, '2026-12-09')
            self.assertEqual(row[6]['published'], '2026-12-07')
            self.assertEqual(row[3:5], ['Telescopes', 'roman'])
            self.assertTrue(in_topic('Space exploration', row))
            self.assertIn('Nancy Grace Roman', row[5])

    def test_exclude_other_pages_and_unrelated_names(self):
        for fields in [dict(print_section='B'),dict(print_page='2'),dict(print_date='bad')]:
            self.assertIsNone(from_document(dict(DOCUMENT, caption='Roman Telescope', **fields)))
        for text in ['Roman Empire','Roman Catholic','Roman roads']:
            self.assertEqual(len(from_document(dict(DOCUMENT, caption=text))[1]),3)

    def test_reimport_keeps_one_print_date_and_bulk_cursor(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder)/'index.html'
            page.write_bytes(PAGE.read_bytes())
            original = page.read_bytes()
            photo = json.loads(PHOTOS.read_text())[0]
            article = dict(DOCUMENT,headline=photo['headline'])
            source = Path(folder)/'month.json'
            source.write_text(json.dumps({'response':{'docs':[article]}}))
            refresh(page,[source])
            self.assertEqual(original, page.read_bytes(), 'Duplicated a photo or changed the cursor')
            extra = dict(DOCUMENT, print_date='2025-05-20', pub_date='2025-05-19',
                         multimedia=[{'caption':'WFIRST'}])
            source.write_text(json.dumps({'response':{'docs':[extra]}}))
            refresh(page,[source])
            data = json.JSONDecoder().raw_decode(page.read_text().split(DATA)[1])[0]
            stats = json.JSONDecoder().raw_decode(page.read_text().split(STATS)[1])[0]
            self.assertEqual(stats['bulkLast'], json.JSONDecoder().raw_decode(original.decode().split(STATS)[1])[0]['bulkLast'])
            self.assertEqual(data['2025-05-20'][0][4], 'roman')
            self.assertIs(data['2025-05-20'][0][-1],True)


if __name__=='__main__':
    unittest.main()
