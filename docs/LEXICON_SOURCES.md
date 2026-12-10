# Offline Lexicon Sources

PXL-2000 exposes two independent lexical references. They are not merged and neither
is treated as the authority for the other.

| API key / source ID | Edition | Role |
|---|---|---|
| `webster_1913` / `WEBSTER_1913` | Webster's Revised Unabridged Dictionary (1913) | Historical definitions and etymology |
| `open_english_wordnet_2025` / `OPEN_ENGLISH_WORDNET_2025` | Open English WordNet (2025 data release) | Modern lexical senses, examples, and semantic relations |

## Offline data setup

The application does not download dictionary data. Obtain the Webster 1913 data from
Project Gutenberg or another appropriately licensed source, and normalize it to UTF-8
JSON Lines. Each line must contain `headword` and `definition`; optional fields are
`part_of_speech`, `etymology`, and `entry_id`.

Obtain the Open English WordNet LMF XML distribution separately. Convert it locally:

```python
from pxl2000.planning.lexicon import convert_oewn_lmf

count = convert_oewn_lmf("english-wordnet.xml", "data/open-english-wordnet.jsonl")
print(f"converted {count} lexical senses")
```

The converter preserves lemma, part of speech, synset ID, definition, examples, and
synset relation targets. No network access is performed.

Configure paths before starting the API:

```sh
export PXL2000_WEBSTER_JSONL=/path/to/webster-1913.jsonl
export PXL2000_OEWN_JSONL=/path/to/open-english-wordnet.jsonl
```

Either source may be absent. The API reports `available: false` for a missing data
file; it does not report an unknown word as if the dictionary were loaded but had no
match. Lookup results retain separate source labels and separate entry arrays.

## Disambiguation contract

The current endpoint performs lexical lookup only. It does **not** claim to infer the
intended sense from a video prompt. WordNet senses remain separate by synset ID.
A later contextual ranker must return its selected sense, confidence, and evidence
without overwriting either source's original definition.

Webster 1913 is a historical reference and should not be presented as current usage.
Open English WordNet is a lexical database rather than a traditional dictionary.
Retain each dataset's license and attribution notice alongside its local data file.
