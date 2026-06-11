#!/usr/bin/env python3
"""Create clean ChordPro `.pro` files from URLs or plain text.

This is intentionally local-only: it writes a `.pro` file or stdout and performs
no uploads, credential access, or private integrations.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

try:  # BeautifulSoup is optional but improves HTML extraction substantially.
    from bs4 import BeautifulSoup  # type: ignore
except Exception:  # pragma: no cover - exercised when dependency absent
    BeautifulSoup = None  # type: ignore

SECTION_RE = re.compile(
    r"^(intro|verse\s*\d*|chorus\s*\d*[a-z]?|bridge\s*\d*|tag\s*\d*[a-z]?|"
    r"turnaround|instrumental|interlude|outro|pre[- ]?chorus\s*\d*|ending|"
    r"repeat\s+.+)$",
    re.IGNORECASE,
)

CHORD_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9#b/])"
    r"([A-G](?:#|b)?(?:maj|min|m|sus|dim|aug|add)?\d*(?:/[A-G](?:#|b)?)?)"
    r"(?![A-Za-z0-9#b/])"
)

BRACKETED_CHORD_RE = re.compile(r"\[([^\]]{1,32})\]")


def normalize_section(label: str) -> str:
    """Normalize a section/repeat label for `{c:...}` comments."""
    label = " ".join(label.strip().split())
    if not label:
        return label
    if label.upper().startswith("REPEAT "):
        words = label.split()
        return " ".join(w.capitalize() if not re.fullmatch(r"\d+x", w, re.I) else w.lower() for w in words)
    return " ".join(word.capitalize() if word.islower() or word.isupper() else word for word in label.split())


def is_section_label(line: str) -> bool:
    return bool(SECTION_RE.match(line.strip()))


def is_valid_chord(token: str) -> bool:
    return bool(
        re.fullmatch(
            r"[A-G](?:#|b)?(?:maj|min|m|sus|dim|aug|add)?\d*(?:/[A-G](?:#|b)?)?",
            token.strip(),
        )
    )


def extract_chords(text: str) -> List[str]:
    return [m.group(1) for m in BRACKETED_CHORD_RE.finditer(text) if is_valid_chord(m.group(1))]


def chord_tokens_with_positions(line: str) -> List[Tuple[int, str]]:
    """Return chord tokens with their source-column positions.

    Literal barlines (`|`) and standalone beat slashes (`/`) are ignored, while
    slash chords such as `D/F#` are preserved.
    """
    tokens: List[Tuple[int, str]] = []
    for match in CHORD_TOKEN_RE.finditer(line):
        token = match.group(1).strip()
        if is_valid_chord(token):
            tokens.append((match.start(1), token))
    return tokens


def is_chord_line(line: str) -> bool:
    """Heuristic for chord-over-lyric or chord-only lines."""
    stripped = line.strip()
    if not stripped or is_section_label(stripped):
        return False
    if BRACKETED_CHORD_RE.search(stripped):
        return False
    tokens = chord_tokens_with_positions(stripped)
    if not tokens:
        return False
    without_chords = CHORD_TOKEN_RE.sub(" ", stripped)
    without_rhythm = re.sub(r"[|/().,\-–—\s]+", "", without_chords)
    return not without_rhythm


def clean_chord_only_line(line: str) -> str:
    """Return clean bracketed chords only, no bars or beat slashes."""
    chords = [token for _, token in chord_tokens_with_positions(line)]
    return " ".join(f"[{chord}]" for chord in chords)


def merge_chord_line_with_lyrics(chord_line: str, lyric_line: str) -> str:
    """Merge a chord line above lyrics into inline ChordPro notation.

    Column placement is approximate but preserves the order and relative position
    of the original chart.
    """
    tokens = chord_tokens_with_positions(chord_line)
    if not tokens:
        return lyric_line.rstrip()
    result = lyric_line.rstrip("\n")
    offset = 0
    for col, chord in tokens:
        idx = min(max(col + offset, 0), len(result))
        insert = f"[{chord}]"
        result = result[:idx] + insert + result[idx:]
        offset += len(insert)
    return result.rstrip()


def strip_html_to_text(raw_html: str) -> str:
    if BeautifulSoup is not None:
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text("\n")
    text = re.sub(r"(?is)<(script|style|noscript).*?</\1>", "\n", raw_html)
    text = re.sub(r"(?s)<br\s*/?>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return html.unescape(text)


def clean_html_text(value: str) -> str:
    return html.unescape(value.replace("\xa0", " ").replace("&nbsp;", " ")).strip()


@dataclass
class Song:
    title: str = "Untitled"
    subtitle: str = ""
    key: str = ""
    source: str = ""
    comments: List[str] = field(default_factory=list)
    body_lines: List[str] = field(default_factory=list)

    def to_chordpro(self) -> str:
        lines = [f"{{title: {self.title}}}"]
        if self.subtitle:
            lines.append(f"{{subtitle: {self.subtitle}}}")
        if self.key:
            lines.append(f"{{key: {self.key}}}")
        for comment in self.comments:
            if comment:
                lines.append(f"{{comment: {comment}}}")
        if self.source:
            lines.append(f"{{comment: Source: {self.source}}}")
        lines.append("")
        lines.extend(collapse_blank_lines(self.body_lines))
        return "\n".join(lines).rstrip() + "\n"


def collapse_blank_lines(lines: Iterable[str]) -> List[str]:
    out: List[str] = []
    for line in lines:
        line = line.rstrip()
        if line == "" and (not out or out[-1] == ""):
            continue
        out.append(line)
    while out and out[-1] == "":
        out.pop()
    return out


def parse_plain_text(text: str) -> List[str]:
    """Convert plain/pasted chord sheets into ChordPro body lines."""
    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    body: List[str] = []
    i = 0
    while i < len(raw_lines):
        line = raw_lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            body.append("")
            i += 1
            continue
        if is_section_label(stripped):
            if body and body[-1] != "":
                body.append("")
            body.append(f"{{c:{normalize_section(stripped)}}}")
            i += 1
            continue
        if is_chord_line(line):
            # If followed by lyrics, merge by columns; otherwise emit chord-only.
            next_line = raw_lines[i + 1].rstrip() if i + 1 < len(raw_lines) else ""
            if next_line.strip() and not is_section_label(next_line.strip()) and not is_chord_line(next_line):
                body.append(merge_chord_line_with_lyrics(line, next_line))
                i += 2
            else:
                cleaned = clean_chord_only_line(line)
                if cleaned:
                    body.append(cleaned)
                i += 1
            continue
        body.append(line)
        i += 1
    return collapse_blank_lines(body)


def meta_content(soup: object, prop: str) -> str:
    if BeautifulSoup is None:
        return ""
    tag = soup.find("meta", {"property": prop})  # type: ignore[attr-defined]
    if not tag:
        tag = soup.find("meta", {"name": prop})  # type: ignore[attr-defined]
    return clean_html_text(tag.get("content", "")) if tag else ""  # type: ignore[union-attr]


def extract_worshiptogether_like(raw_html: str) -> Optional[Song]:
    """Extract from pages that render `.chord-pro-line` HTML segments."""
    if BeautifulSoup is None:
        return None
    soup = BeautifulSoup(raw_html, "html.parser")
    chord_lines = soup.select("div.chord-pro-line")
    if not chord_lines:
        return None

    title = meta_content(soup, "cludo:englishSongTitle")
    if not title:
        h1 = soup.find("h1")
        title = clean_html_text(h1.get_text(" ")) if h1 else "Untitled"
    subtitle = meta_content(soup, "cludo:worshipLeader")
    key = meta_content(soup, "cludo:originalKey")
    writers = [clean_html_text(tag.get("content", "")) for tag in soup.find_all("meta", {"property": "cludo:writer"})]
    comments = []
    if writers:
        comments.append("Writers: " + ", ".join(w for w in writers if w))

    body: List[str] = []
    for div in chord_lines:
        rendered = ""
        lyric_join = ""
        notes: List[str] = []
        for seg in div.select("div.chord-pro-segment"):
            note_el = seg.select_one("div.chord-pro-note")
            lyric_el = seg.select_one("div.chord-pro-lyric")
            note = clean_html_text(note_el.get_text(" ", strip=False)) if note_el else ""
            lyric = html.unescape((lyric_el.get_text("", strip=False) if lyric_el else "").replace("\xa0", " "))
            if note:
                notes.append(note)
            if lyric_el:
                if note:
                    rendered += f"[{note}]"
                rendered += lyric
                lyric_join += lyric
            elif note:
                rendered += clean_chord_only_line(note)
        rendered = rendered.rstrip()
        lyric_text = lyric_join.strip()
        if not rendered.strip():
            continue
        if lyric_text and is_section_label(lyric_text) and not any(notes):
            if body and body[-1] != "":
                body.append("")
            body.append(f"{{c:{normalize_section(lyric_text)}}}")
        else:
            body.append(rendered)

    return Song(title=title, subtitle=subtitle, key=key, comments=comments, body_lines=body)


def read_url(url: str) -> Tuple[str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "ChordProCreator/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        content_type = response.headers.get("content-type", "")
        charset_match = re.search(r"charset=([^;]+)", content_type, re.I)
        charset = charset_match.group(1) if charset_match else "utf-8"
        data = response.read()
    return data.decode(charset, "replace"), content_type


def build_song(args: argparse.Namespace) -> Song:
    if args.url:
        raw, content_type = read_url(args.url)
        if "html" in content_type.lower() or "<html" in raw[:1000].lower():
            song = extract_worshiptogether_like(raw)
            if song is None:
                song = Song(body_lines=parse_plain_text(strip_html_to_text(raw)))
            song.source = args.source or args.url
        else:
            song = Song(body_lines=parse_plain_text(raw), source=args.source or args.url)
    elif args.text:
        raw = Path(args.text).read_text(encoding="utf-8")
        song = Song(body_lines=parse_plain_text(raw), source=args.source or "")
    else:
        raw = sys.stdin.read()
        song = Song(body_lines=parse_plain_text(raw), source=args.source or "")

    if args.title:
        song.title = args.title
    elif song.title == "Untitled":
        inferred = infer_title(song.body_lines)
        if inferred:
            song.title = inferred
    if args.subtitle:
        song.subtitle = args.subtitle
    if args.key:
        song.key = args.key
    return song


def infer_title(lines: Sequence[str]) -> str:
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("{c:") and not BRACKETED_CHORD_RE.fullmatch(stripped):
            return re.sub(r"\[[^\]]+\]", "", stripped).strip()[:80]
    return ""


def validation_summary(content: str) -> dict:
    chords = extract_chords(content)
    sections = re.findall(r"^\{c:([^}]+)\}", content, flags=re.MULTILINE)
    return {
        "lines": len(content.splitlines()),
        "bytes": len(content.encode("utf-8")),
        "sections": len(sections),
        "section_names": sections,
        "chords": len(chords),
        "unique_chords": len(set(chords)),
        "contains_measure_bars": "|" in content,
        "standalone_beat_slashes": len(re.findall(r"(?<!\S)/(?!\S)", content)),
    }


def write_output(content: str, output: Optional[str], overwrite: bool) -> None:
    if not output or output == "-":
        sys.stdout.write(content)
        return
    path = Path(output)
    if path.exists() and not overwrite:
        raise SystemExit(f"Refusing to overwrite existing file: {path} (pass --overwrite)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Create clean ChordPro .pro files from URLs or text.")
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--url", help="Fetch and convert a song/chord web page")
    source.add_argument("--text", help="Convert a local plain-text chord sheet")
    parser.add_argument("--out", "-o", help="Output .pro path; omit or use '-' for stdout")
    parser.add_argument("--title", help="Override/inject title")
    parser.add_argument("--subtitle", "--artist", dest="subtitle", help="Override/inject subtitle/artist")
    parser.add_argument("--key", help="Override/inject key")
    parser.add_argument("--source", help="Source label/comment")
    parser.add_argument("--overwrite", action="store_true", help="Allow overwriting --out")
    parser.add_argument("--summary", action="store_true", help="Print validation summary to stderr")
    args = parser.parse_args(argv)

    song = build_song(args)
    content = song.to_chordpro()
    write_output(content, args.out, args.overwrite)
    if args.summary:
        summary = validation_summary(content)
        for key, value in summary.items():
            print(f"{key}: {value}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
