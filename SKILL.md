---
name: chordpro-creator
description: Create clean ChordPro `.pro` files from websites, PDFs/images after OCR, or pasted chord sheets.
version: 1.0.0
author: Public ChordPro Creator contributors
license: MIT
metadata:
  hermes:
    tags: [chordpro, music, songbook, guitar, worship, lyrics, ocr]
---

# ChordPro Creator

## Overview

Use this skill when a user wants to create, clean up, or validate a ChordPro `.pro` / `.cho` file from a song source.

Typical inputs:

- A website URL with displayed chords and lyrics.
- A PDF chord chart, after text extraction or OCR.
- An image/screenshot of a song sheet, after OCR/vision extraction.
- Pasted lyrics/chords.
- An existing `.pro` / `.cho` file that needs normalization.

The output is a local ChordPro text file. This public skill intentionally avoids private storage integrations, credentials, upload workflows, and personal folder conventions.

## Output Format

Preferred header:

```pro
{title: Song Title}
{subtitle: Artist or Source}
{key: G}
```

Optional metadata when available:

```pro
{ccli: 1234567}
{comment: Writers: Name One, Name Two}
{comment: Source: Site Name or URL}
```

Body:

```pro
{c:Verse 1}
[G]Lyrics line with [D/F#]inline chords
[Em]Next lyric line

{c:Chorus}
[C]Chorus lyrics
```

Use square-bracket inline chords: `[G]`, `[D/F#]`, `[Bm7]`, `[Bbmaj7]`, `[Fmaj7/A]`.

Use section comments for structural labels:

- `{c:Intro}`
- `{c:Verse 1}`
- `{c:Chorus}`
- `{c:Turnaround}`
- `{c:Tag}`
- `{c:Bridge}`
- `{c:Instrumental}`
- `{c:Repeat Chorus 2x}`
- `{c:Outro}`

## Workflow

1. **Extract source content.**
   - Website: fetch page HTML; look for rendered chord/lyric blocks before relying on visible text only.
   - PDF: extract selectable text first; use OCR only if needed.
   - Image: use OCR/vision extraction and verify chord placement manually.
   - Pasted text: parse directly.

2. **Identify metadata.**
   - Title.
   - Artist/source as subtitle.
   - Original or recommended key.
   - Writers/CCLI if present.

3. **Convert chords and structure.**
   - Preserve chord placement as closely as possible.
   - Convert chord-over-lyric charts into inline ChordPro notation.
   - Convert standalone section labels to `{c:...}` comments.
   - Convert chord-only rhythm/chart bars such as `|Bb / / / |Bb / F/A C |` to clean chord-only lines like `[Bb] [Bb] [F/A] [C]`.
   - Remove literal measure bars `|` and standalone beat slashes `/` from generated output unless the user specifically wants rhythm notation.
   - Preserve slash chords such as `[F/A]`, `[C/E]`, and `[D/F#]`; only remove standalone beat slashes.
   - Do not invent missing lyrics or chords; mark uncertainty or ask for review.

4. **Validate before finishing.**
   - Count sections, chord annotations, unique chords, lines, and bytes.
   - Ensure the file is UTF-8 text and has a `.pro` or `.cho` extension.
   - Check that title/subtitle/key are populated when available.
   - If the source was OCR or messy HTML, preview the first section and any uncertain lines.

## Website Extraction Pattern

Some song sites render chord charts as segmented HTML rather than raw ChordPro.

Example shape:

```html
<div class="chord-pro-line">
  <div class="chord-pro-segment">
    <div class="chord-pro-note">Bb&nbsp;</div>
    <div class="chord-pro-lyric">Holy Spirit...</div>
  </div>
</div>
```

Extraction pattern:

- Each `.chord-pro-line` becomes one ChordPro output line.
- For each `.chord-pro-segment`, prepend `[note]` before the lyric segment if a note exists.
- If a line has notes but no lyric, treat it as a chord-only line and emit only bracketed chords separated by spaces.
- If a line has lyric text matching section labels and no notes, convert it to `{c:Section}`.
- Metadata may be in `meta` tags such as `title`, `artist`, `writer`, `originalKey`, or site-specific properties.

## Chord Regex Notes

Use a bracket extraction regex like:

```python
r'\[([^\]]{1,32})\]'
```

Then validate candidate chords against syntax.

For unbracketed chord tokens, use a syntax-aware pattern that preserves slash chords:

```python
r'([A-G](?:#|b)?(?:maj|min|m|sus|dim|aug|add)?\d*(?:/[A-G](?:#|b)?)?)'
```

Avoid treating every capital letter as a chord inside normal words; use boundaries and validate the line is mostly chord/rhythm tokens before converting it as a chord line.

## CLI Helper

This repo may include `chordpro_creator.py` as a small reference implementation.

Examples:

```bash
python chordpro_creator.py --text examples/simple-song.txt --title "Example Song" --subtitle "Demo" --key G --out example.pro
python chordpro_creator.py --url "https://example.com/song" --out song.pro --summary
```

## Safety and Copyright Notes

- Treat source lyrics/chords as user-provided material or content the user has rights to process.
- Do not publish copyrighted lyrics/charts in repository examples without permission.
- Prefer synthetic examples in public repos.
- If extraction is uncertain, produce a draft and call out uncertainty rather than silently fabricating lyrics or chords.

## Common Pitfalls

1. **Losing chord placement.** Preserve segment-level placement from HTML/PDF/OCR when available.
2. **Treating every label as lyrics.** Standalone `Verse`, `Chorus`, `Bridge`, `Tag`, `Turnaround`, `Instrumental`, and repeat cues should become `{c:...}` comments.
3. **Leaving rhythm notation artifacts.** Unless requested, do not include literal `|` bars or standalone `/` beat markers in chord-only lines.
4. **Breaking slash chords.** `[F/A]` and `[D/F#]` are chords, not beat slashes.
5. **Assuming OCR is correct.** OCR often shifts chord positions; validate suspicious lines.
6. **Overwriting files.** Do not overwrite existing output files unless explicitly requested.

## Verification Checklist

- [ ] Source was fetched or parsed successfully.
- [ ] Title, subtitle/artist, and key were inferred or supplied.
- [ ] Sections are represented as `{c:...}` comments.
- [ ] Chords are inline in `[Chord]` format.
- [ ] Slash chords are preserved.
- [ ] Standalone rhythm slashes and bars are absent unless requested.
- [ ] Generated `.pro` is UTF-8 and validates by counts/preview.
- [ ] Existing local files were not overwritten unless requested.
