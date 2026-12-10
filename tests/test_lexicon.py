import json

import pytest

from pxl2000.planning.lexicon import (
    DualLexicon, WEBSTER_SOURCE, WORDNET_SOURCE, convert_oewn_lmf,
)


def test_lookup_keeps_webster_and_wordnet_separate(tmp_path):
    webster = tmp_path / "webster.jsonl"
    wordnet = tmp_path / "wordnet.jsonl"
    webster.write_text(json.dumps({
        "headword": "bank", "part_of_speech": "noun",
        "definition": "The margin of a river.", "etymology": "historical note",
    }) + "\n", encoding="utf-8")
    wordnet.write_text("\n".join(json.dumps(x) for x in [
        {"lemma": "bank", "pos": "n", "synset_id": "bank.n.01",
         "definition": " sloping land beside a body of water ",
         "examples": ["They sat on the bank."], "relations": []},
        {"lemma": "bank", "pos": "n", "synset_id": "bank.n.02",
         "definition": "A financial institution.", "examples": [], "relations": []},
    ]) + "\n", encoding="utf-8")

    result = DualLexicon(webster, wordnet).lookup("BANK")
    assert result["webster_1913"]["source"] == WEBSTER_SOURCE
    assert result["open_english_wordnet_2025"]["source"] == WORDNET_SOURCE
    assert len(result["webster_1913"]["entries"]) == 1
    assert len(result["open_english_wordnet_2025"]["entries"]) == 2
    assert result["webster_1913"]["entries"][0]["etymology"] == "historical note"
    assert result["disambiguation"]["status"] == "not_performed"


def test_missing_sources_are_distinguished_from_no_match(tmp_path):
    result = DualLexicon(tmp_path / "missing-w.jsonl",
                         tmp_path / "missing-oewn.jsonl").lookup("quartz")
    assert result["webster_1913"]["available"] is False
    assert result["open_english_wordnet_2025"]["available"] is False
    assert result["webster_1913"]["entries"] == []


def test_bad_jsonl_record_reports_file_and_line(tmp_path):
    source = tmp_path / "bad.jsonl"
    source.write_text('{"headword":"x"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match=r"bad.jsonl:1"):
        DualLexicon(source, None).lookup("x")


def test_oewn_lmf_conversion_preserves_sense_ids_relations_and_examples(tmp_path):
    xml = tmp_path / "mini.xml"
    xml.write_text("""<LexicalResource>
      <Lexicon>
        <LexicalEntry id="bank">
          <Lemma writtenForm="bank" partOfSpeech="n"/>
          <Sense id="bank-1" synset="bank.n.01"/>
        </LexicalEntry>
        <Synset id="bank.n.01">
          <Definition>land beside a river</Definition>
          <Example>They sat by the bank.</Example>
          <SynsetRelation relType="hypernym" target="land.n.01"/>
        </Synset>
      </Lexicon>
    </LexicalResource>""", encoding="utf-8")
    output = tmp_path / "oewn.jsonl"
    assert convert_oewn_lmf(xml, output) == 1
    record = json.loads(output.read_text(encoding="utf-8"))
    assert record["synset_id"] == "bank.n.01"
    assert record["examples"] == ["They sat by the bank."]
    assert record["relations"] == [{"type": "hypernym", "target": "land.n.01"}]


def test_empty_query_rejected():
    with pytest.raises(ValueError, match="empty"):
        DualLexicon().lookup("  ")
