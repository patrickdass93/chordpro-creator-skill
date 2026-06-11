# ChordPro Creator Skill

A public, local-only Hermes skill and Python reference CLI for creating clean ChordPro `.pro` files from websites or plain-text chord sheets.

This repo intentionally avoids private integrations: no credentials, no uploads, no cloud-storage assumptions, no personal folder conventions.

## What it does

- Creates ChordPro-style `.pro` files.
- Supports headers like `{title}`, `{subtitle}`, and `{key}`.
- Converts section labels such as `Verse 1`, `Chorus`, and `Bridge` to `{c:...}` comments.
- Converts chord-over-lyric text charts into inline chords.
- Extracts rendered ChordPro-style HTML blocks such as `.chord-pro-line` / `.chord-pro-segment` when present.
- Cleans chord-only rhythm lines by removing measure bars and standalone beat slashes while preserving slash chords.

Example output:

```pro
{title: Example Song}
{subtitle: Demo Writer}
{key: G}

{c:Verse 1}
[G]Morning light is [D/F#]breaking
[Em]Hope is rising [C]now

{c:Chorus}
[C]Sing it out, [G]sing it clear
[D]Love is moving [Em]here
```

## Install

Requires Python 3.9+.

Optional but recommended for HTML extraction:

```bash
python -m pip install -r requirements.txt
```

The CLI can still process plain text without BeautifulSoup.

## Usage

Convert a local text chart:

```bash
python chordpro_creator.py \
  --text examples/simple-song.txt \
  --title "Example Song" \
  --subtitle "Demo Writer" \
  --key G \
  --out /tmp/example-song.pro \
  --summary
```

Fetch and convert a web page:

```bash
python chordpro_creator.py --url "https://example.com/song" --out song.pro --summary
```

Print to stdout:

```bash
python chordpro_creator.py --text examples/simple-song.txt --title "Example Song"
```

Overwrite an existing output file only when intentional:

```bash
python chordpro_creator.py --text input.txt --out song.pro --overwrite
```

## Input formats

### Inline ChordPro-style chords

```text
Verse 1
[G]Morning light is [D/F#]breaking
```

### Chords above lyrics

```text
Verse 1
G                D/F#
Morning light is breaking
Em              C
Hope is rising now
```

### Chord-only rhythm lines

```text
|G / / / |D/F# / C / |
```

becomes:

```pro
[G] [D/F#] [C]
```

## Public skill

`SKILL.md` is the reusable Hermes skill. It describes the workflow and formatting rules without any private storage or credential assumptions.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Copyright note

Do not commit copyrighted lyrics/charts as examples unless you have permission. The included examples are synthetic.

## License

MIT
