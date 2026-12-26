import re
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from khaleesi import Khaleesi


ROOT = Path(__file__).resolve().parent
CONSONANTS = 'cьъйцкнгшщзхфвпрлджбтмсч'
WORD = 'word'
INVISIBLE = 'khaleesi.invisible'
TOKEN = re.compile(r'\[[^\]]+\]|.')
# The legacy expressions without a capture still target a specific letter.
LITERAL_TARGETS = {
    'дра': {'а': 2, 'р': 1}, 'кон': {'н': 2}, 'лл': {'л': 1},
    'что': {'ч': 0}, 'тыщ': {'щ': 2},
}


class Features:
    def __init__(self, cmap):
        self.cmap = {chr(code): name for code, name in cmap.items()}
        self.variants = {}
        self.classes = {}
        self.lookups = []
        self.lookups_in_order = []

    def variant(self, char, state, output):
        name = f'{self.cmap[char]}.kh_{state}'
        self.variants[name] = (char, output)
        return name

    def context(self, chars):
        chars = frozenset(chars)
        if chars not in self.classes:
            self.classes[chars] = f'context{len(self.classes)}'
        return '@' + self.classes[chars]

    def lookup(self, *statements):
        name = f'Khaleesi{len(self.lookups)}'
        self.lookups.append(f'lookup {name} {{\n' + '\n'.join(statements) + f'\n}} {name};')
        self.lookups_in_order.append(f'lookup {name};')

    def preserve_singletons(self, rules):
        chars = ''.join(rules)
        letters = chars + chars.upper()
        glyphs = ' '.join(self.cmap[char] for char in letters)
        untouched = ' '.join(self.variant(char, 'single', char) for char in letters)
        self.lookup(
            f"ignore sub @{WORD} [{glyphs}]', [{glyphs}]' @{WORD};",
            f"sub [{glyphs}]' by [{untouched}];",
        )

    def mark_consonant_suffixes(self, chars, state, previous_suffixes=()):
        # Scan backward so the e rule can match a final run of any length.
        glyphs = ' '.join(self.cmap[char] for char in chars)
        suffixes = [self.variant(char, state, char) for char in chars]
        self.lookup(
            f"ignore sub [{glyphs}]' @{WORD};",
            f"sub [{glyphs}]' by [{' '.join(suffixes)}];",
        )
        following = ' '.join([*suffixes, *previous_suffixes])
        self.lookup(f"rsub [{glyphs}]' [{following}] by [{' '.join(suffixes)}];")
        return suffixes

    def pattern_context(self, pattern):
        chars = (token.strip('[]') for token in TOKEN.findall(pattern))
        return [self.context(token + token.upper()) for token in chars]

    def mark_rule(self, char, index, pattern, output, suffixes, upper_suffixes):
        at_start = pattern.startswith('^')
        at_end = pattern.endswith('$')
        pattern = pattern.strip('^$')
        capture = f'({char})'
        has_suffix_rule = pattern.endswith('*')
        if has_suffix_rule:
            if pattern != f'({char})[{CONSONANTS}]*' or not at_end:
                raise ValueError(f'Unsupported repetition in {pattern}')
            before, after = '', ''
        elif capture in pattern:
            before, after = pattern.split(capture)
        else:
            offset = LITERAL_TARGETS[pattern][char]
            before, after = pattern[:offset], pattern[offset + 1:]

        left = self.pattern_context(before)
        right = self.pattern_context(after)
        substitutions = []
        # Keep each matched glyph's original identity until every rule has run.
        for letter, result in [(char, output), (char.upper(), output.upper())]:
            target = self.cmap[letter]
            glyphs = [target]
            glyphs.extend(suffix for suffix in (*suffixes, *upper_suffixes)
                          if self.variants[suffix][0] == letter)
            replacement = self.variant(letter, str(index), result)
            if has_suffix_rule:
                # The bot masks other uppercase Е with a consonant when testing this rule.
                tail = [*suffixes, *upper_suffixes] if letter.isupper() else suffixes
                self.lookup(f"sub [{' '.join(glyphs)}]' [{' '.join(tail)}] by {replacement};")
            substitutions.extend((glyph, replacement) for glyph in glyphs)

        source = ' '.join(glyph for glyph, _ in substitutions)
        result = ' '.join(glyph for _, glyph in substitutions)
        match = ' '.join([*left, f"[{source}]'", *right])
        ignores = []
        if at_start:
            ignores.append(f'@{WORD} {match}')
        if at_end:
            ignores.append(f'{match} @{WORD}')

        statements = []
        if ignores:
            statements.append('ignore sub ' + ', '.join(ignores) + ';')
        statements.append(f'sub {match} by [{result}];')
        self.lookup(*statements)

    def finish(self, font):
        single = []
        multiple = []
        font['glyf'][INVISIBLE] = TTGlyphPen(None).glyph()
        font['hmtx'][INVISIBLE] = (0, 0)
        for name, (char, output) in self.variants.items():
            source = self.cmap[char]
            font['glyf'][name] = font['glyf'][source]
            font['hmtx'][name] = font['hmtx'][source]
            glyphs = [self.cmap[letter] for letter in output] or [INVISIBLE]
            statement = f"sub {name} by {' '.join(glyphs)};"
            (single if len(glyphs) == 1 else multiple).append(statement)

        # Give the deterministic ийи correction the same non-overlapping matches as str.replace.
        correction = 'khaleesi.iyi'
        i, y = (self.cmap[letter] for letter in 'ий')
        font['glyf'][correction] = font['glyf'][i]
        font['hmtx'][correction] = font['hmtx'][i]
        font.setGlyphOrder(font['glyf'].glyphOrder)
        font['GDEF'].table.GlyphClassDef.classDefs[INVISIBLE] = 3
        self.lookup(*single)
        self.lookup(*multiple)
        self.lookup('lookupflag IgnoreMarks;', f'sub {i} {y} {i} by {correction};')
        self.lookup(f'sub {correction} by {i} {i};')

        word_chars = frozenset(char for char in self.cmap if char.isalnum() or char in '_-')
        classes = [(word_chars, WORD), *self.classes.items()]
        declarations = []
        for chars, name in classes:
            glyphs = {self.cmap[char] for char in chars if char in self.cmap}
            glyphs.update(glyph for glyph, (char, _) in self.variants.items() if char in chars)
            declarations.append(f"@{name} = [{' '.join(sorted(glyphs))}];")

        return '\n'.join([
            'languagesystem DFLT dflt;', 'languagesystem cyrl dflt;',
            *declarations, *self.lookups, 'feature calt {', *self.lookups_in_order, '} calt;',
        ])


def build_font():
    font = TTFont(ROOT / 'vendor/NotoSansMono.ttf', recalcTimestamp=False)
    limits = {axis.axisTag: axis.defaultValue for axis in font['fvar'].axes}
    instantiateVariableFont(font, limits, inplace=True)
    del font['GSUB']
    del font['STAT']

    features = Features(font.getBestCmap())
    rules = Khaleesi.get_replaces()
    features.preserve_singletons(rules)
    consonants = CONSONANTS + CONSONANTS.upper()
    suffixes = features.mark_consonant_suffixes(consonants, 'suffix')
    upper_suffixes = features.mark_consonant_suffixes(consonants + 'Е', 'upper_suffix', suffixes)
    for char, replacements in rules.items():
        for index, (pattern, _, output) in enumerate(replacements):
            features.mark_rule(char, index, pattern, output, suffixes, upper_suffixes)
    addOpenTypeFeaturesFromString(font, features.finish(font), tables={'GSUB'})

    names = font['name']
    for name_id in (1, 2, 3, 4, 6, 16, 17, 18, 21, 22, 25):
        names.removeNames(nameID=name_id)
    names.setName('Khaleesi', 1, 3, 1, 0x409)
    names.setName('Regular', 2, 3, 1, 0x409)
    names.setName('Khaleesi Regular 1.0', 3, 3, 1, 0x409)
    names.setName('Khaleesi Regular', 4, 3, 1, 0x409)
    names.setName('Khaleesi-Regular', 6, 3, 1, 0x409)
    font.flavor = 'woff2'
    font.save(ROOT / 'Khaleesi.woff2')


if __name__ == '__main__':
    build_font()
