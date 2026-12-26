import io
import random
import unittest

import uharfbuzz as hb
from fontTools.ttLib import TTFont

from build_font import INVISIBLE, ROOT
from khaleesi import Khaleesi, KhaleesiUtils


class ShapingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        font = TTFont(ROOT / 'Khaleesi.woff2')
        cls.glyphs = font.getGlyphOrder()
        cls.characters = {glyph: chr(code) for code, glyph in font.getBestCmap().items()}
        font.flavor = None
        data = io.BytesIO()
        font.save(data)
        cls.font = hb.Font(hb.Face(data.getvalue()))

    def shape(self, text, enabled=True):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer, {'calt': enabled})
        glyphs = (self.glyphs[info.codepoint] for info in buffer.glyph_infos)
        return ''.join(self.characters[glyph] for glyph in glyphs if glyph != INVISIBLE)

    def test_example(self):
        original = 'Дерись за меня дракон!'
        self.assertEqual(self.shape(original), 'Диись за миня даконь!')
        self.assertEqual(self.shape(original, enabled=False), original)

    def test_rules_against_bot(self):
        samples = [
            'свет', 'колокол', 'семь', 'скульптор', 'звонок', 'баллон', 'елка',
            'что же тыщ драконов?', 'ДРАКОН дракон', 'щи ржа', 'а р у щ ж ь',
            'северо-запад', 'еле-еле', 'маленькая принцесса', 'больше огня!',
            'звонок, дракон; звонок!', 'редкость', 'ведь', 'первый',
            'иийийи', 'алийи', 'е-рус', 'абестрнлмьк', 'ё Ь', 'гость', 'Дракон', 'Что?',
            'Алло, Дерись!', 'ДРАКОН!\nчто?', 'е' + 'крст' * 50, 'вЕЕ',
        ]
        randomizer = random.Random(42)
        alphabet = 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
        for _ in range(500):
            word = ''.join(randomizer.choices(alphabet, k=randomizer.randint(1, 16)))
            samples.append(randomizer.choice((str.lower, str.upper))(word))

        for text in samples:
            expected = ''.join(
                Khaleesi.replace_word(word).replace('ийи', 'ии') if len(word) > 1 else word
                for word in KhaleesiUtils.get_words(text)
            )
            with self.subTest(text=text):
                self.assertEqual('\n'.join(self.shape(line) for line in text.split('\n')), expected)
