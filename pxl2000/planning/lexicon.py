"""Offline lexical lookup with strict source separation.

Webster 1913 and Open English WordNet are deliberately independent sources.
No network access, automatic source substitution, or definition merging occurs.
"""
from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

WEBSTER_SOURCE = "WEBSTER_1913"
WORDNET_SOURCE = "OPEN_ENGLISH_WORDNET_2025"


def _key(value: str) -> str:
    return re.sub(r"[^\w'-]+", "", value.casefold(), flags=re.UNICODE)


@dataclass(frozen=True)
class LexiconEntry:
    source: str
    headword: str
    part_of_speech: str | None
    definition: str
    entry_id: str | None = None
    examples: tuple[str, ...] = ()
    relations: tuple[dict[str, str], ...] = ()
    etymology: str | None = None


class DualLexicon:
    """Read separate normalized JSONL dictionaries and return source-tagged entries.

    Webster JSONL fields: headword, definition, part_of_speech?, etymology?, entry_id?.
    WordNet JSONL fields: lemma, definition, pos?, synset_id, examples?, relations?.
    Each line is one entry. Missing files are treated as unavailable, not as empty
    dictionaries, so callers can distinguish missing data from an unknown word.
    """

    def __init__(self, webster_path: str | Path | None = None,
                 wordnet_path: str | Path | None = None):
        self.webster_path = Path(webster_path) if webster_path else None
        self.wordnet_path = Path(wordnet_path) if wordnet_path else None
        self._webster: dict[str, list[LexiconEntry]] | None = None
        self._wordnet: dict[str, list[LexiconEntry]] | None = None

    @classmethod
    def from_env(cls) -> "DualLexicon":
        return cls(os.getenv("PXL2000_WEBSTER_JSONL"),
                   os.getenv("PXL2000_OEWN_JSONL"))

    @staticmethod
    def _load_jsonl(path: Path | None, source: str) -> dict[str, list[LexiconEntry]] | None:
        if path is None or not path.is_file():
            return None
        index: dict[str, list[LexiconEntry]] = {}
        with path.open("r", encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    item: dict[str, Any] = json.loads(line)
                    headword = str(item.get("headword") or item.get("lemma") or "").strip()
                    definition = str(item.get("definition") or "").strip()
                    if not headword or not definition:
                        raise ValueError("headword/lemma and definition are required")
                    if source == WEBSTER_SOURCE:
                        entry = LexiconEntry(
                            source, headword, item.get("part_of_speech"), definition,
                            item.get("entry_id"), etymology=item.get("etymology"))
                    else:
                        entry = LexiconEntry(
                            source, headword, item.get("pos"), definition,
                            item.get("synset_id"), tuple(item.get("examples") or ()),
                            tuple(item.get("relations") or ()))
                    index.setdefault(_key(headword), []).append(entry)
                except (TypeError, ValueError, json.JSONDecodeError) as exc:
                    raise ValueError(f"{path}:{line_no}: invalid {source} record: {exc}") from exc
        return index

    def _indexes(self):
        if self._webster is None:
            self._webster = self._load_jsonl(self.webster_path, WEBSTER_SOURCE)
        if self._wordnet is None:
            self._wordnet = self._load_jsonl(self.wordnet_path, WORDNET_SOURCE)
        return self._webster, self._wordnet

    def lookup(self, word: str) -> dict[str, Any]:
        """Return independent source results; never rank or merge definitions."""
        token = _key(word.strip())
        if not token:
            raise ValueError("word must not be empty")
        webster, wordnet = self._indexes()
        return {
            "query": word,
            "webster_1913": {
                "source": WEBSTER_SOURCE, "available": webster is not None,
                "entries": [self._serialize(x) for x in (webster or {}).get(token, [])],
            },
            "open_english_wordnet_2025": {
                "source": WORDNET_SOURCE, "available": wordnet is not None,
                "entries": [self._serialize(x) for x in (wordnet or {}).get(token, [])],
            },
            "disambiguation": {
                "status": "not_performed",
                "note": "Sense selection requires prompt context; source definitions remain separate.",
            },
        }

    def context_for_prompt(self, prompt: str, max_terms: int = 6) -> str | None:
        """Return compact, provenance-labelled candidates for ambiguous prompt words.

        Only words with multiple Open English WordNet senses are included. Webster
        remains a separate historical cross-reference and is never merged into a
        WordNet definition. This supplies candidates to the planner; it does not
        pretend that lexical lookup alone has selected the intended sense.
        """
        words = list(dict.fromkeys(
            _key(word) for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", prompt)
        ))
        lines: list[str] = []
        for word in words:
            if len(lines) >= max_terms:
                break
            result = self.lookup(word)
            senses = result["open_english_wordnet_2025"]["entries"]
            if len(senses) < 2:
                continue
            lines.append(f"WORD: {word} [OPEN_ENGLISH_WORDNET_2025]")
            for sense in senses[:8]:
                lines.append(f"  {sense.get('entry_id') or 'sense'} ({sense.get('part_of_speech') or 'pos unknown'}): {sense['definition']}")
            historical = result["webster_1913"]["entries"]
            if historical:
                lines.append(f"  WEBSTER_1913 historical cross-reference (separate source): {historical[0]['definition']}")
        return "\n".join(lines)[:12000] if lines else None

    @staticmethod
    def _serialize(entry: LexiconEntry) -> dict[str, Any]:
        return {
            "source": entry.source, "headword": entry.headword,
            "part_of_speech": entry.part_of_speech, "definition": entry.definition,
            "entry_id": entry.entry_id, "examples": list(entry.examples),
            "relations": list(entry.relations), "etymology": entry.etymology,
        }


def convert_oewn_lmf(source: str | Path, destination: str | Path) -> int:
    """Convert an Open English WordNet LMF XML file to normalized JSONL offline.

    The input file must be obtained separately from the Open English WordNet
    distribution. This function performs no download and preserves synset IDs,
    examples, and relation targets for provenance and sense distinction.
    """
    tree = ET.parse(source)
    root = tree.getroot()
    synsets: dict[str, dict[str, Any]] = {}
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "Synset":
            continue
        sid = node.attrib.get("id")
        if not sid:
            continue
        definition, examples, relations = "", [], []
        for child in node:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "Definition":
                definition = (child.text or "").strip()
            elif tag == "Example" and (child.text or "").strip():
                examples.append(child.text.strip())
            elif tag == "SynsetRelation":
                relations.append({"type": child.attrib.get("relType", ""),
                                  "target": child.attrib.get("target", "")})
        synsets[sid] = {"definition": definition, "examples": examples,
                        "relations": relations}
    count = 0
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as out:
        for node in root.iter():
            if node.tag.rsplit("}", 1)[-1] != "LexicalEntry":
                continue
            lemma = pos = ""
            for child in node:
                tag = child.tag.rsplit("}", 1)[-1]
                if tag == "Lemma":
                    lemma = child.attrib.get("writtenForm", "")
                    pos = child.attrib.get("partOfSpeech", "")
            if not lemma:
                continue
            for child in node:
                if child.tag.rsplit("}", 1)[-1] != "Sense":
                    continue
                sid = child.attrib.get("synset", "")
                data = synsets.get(sid, {})
                if not data.get("definition"):
                    continue
                out.write(json.dumps({
                    "lemma": lemma, "pos": pos, "synset_id": sid,
                    "definition": data["definition"], "examples": data["examples"],
                    "relations": data["relations"],
                }, ensure_ascii=False) + "\n")
                count += 1
    return count
