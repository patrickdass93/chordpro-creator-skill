import os
import tempfile
import unittest
from pathlib import Path

import chordpro_creator as c


class ChordProCreatorTests(unittest.TestCase):
    def test_chord_only_line_removes_bars_and_beat_slashes_but_preserves_slash_chords(self):
        self.assertEqual(
            c.clean_chord_only_line("|G / / / |D/F# / C / |"),
            "[G] [D/F#] [C]",
        )

    def test_plain_text_conversion_sections_and_inline_chords(self):
        text = """Verse 1
G                D/F#
Morning light is breaking
Em              C
Hope is rising now

Chorus
C            G
Sing it out, sing it clear
"""
        body = c.parse_plain_text(text)
        output = c.Song(title="Example", subtitle="Demo", key="G", body_lines=body).to_chordpro()
        self.assertIn("{title: Example}", output)
        self.assertIn("{subtitle: Demo}", output)
        self.assertIn("{key: G}", output)
        self.assertIn("{c:Verse 1}", output)
        self.assertIn("{c:Chorus}", output)
        self.assertIn("[G]", output)
        self.assertIn("[D/F#]", output)
        self.assertNotIn("|", output)
        self.assertNotRegex(output, r"(?<!\S)/(?!\S)")

    def test_refuses_overwrite_without_flag(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "song.pro"
            path.write_text("existing", encoding="utf-8")
            with self.assertRaises(SystemExit):
                c.write_output("new", str(path), overwrite=False)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing")
            c.write_output("new", str(path), overwrite=True)
            self.assertEqual(path.read_text(encoding="utf-8"), "new")

    def test_validation_summary_counts(self):
        content = """{title: Example}

{c:Verse}
[G]Line [D/F#]text
"""
        summary = c.validation_summary(content)
        self.assertEqual(summary["sections"], 1)
        self.assertEqual(summary["chords"], 2)
        self.assertEqual(summary["unique_chords"], 2)


if __name__ == "__main__":
    unittest.main()
