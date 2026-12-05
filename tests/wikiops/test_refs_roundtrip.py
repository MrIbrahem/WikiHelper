# tests/test_refs_roundtrip.py
# Tests for round-trip integrity

from src.main_app.wikiops.refs import extract_refs_from_text
from src.main_app.wikiops.refs import restore_refs_in_text


class TestEdgeCases:
    def test_text_without_refs(self):
        """Test text without any references."""
        text = "Plain text without references."

        modified, refs = extract_refs_from_text(text)

        assert modified == text
        assert refs == {}

    def test_duplicate_ref_content(self):
        """Test text with duplicate reference content."""
        text = "A<ref>Same</ref>B<ref>Same</ref>C"

        modified, refs = extract_refs_from_text(text)

        assert modified.count("[ref") == 2
        assert len(refs) == 2
        assert refs["ref1"] == refs["ref2"]

    def test_adjacent_refs(self):
        """Test adjacent references."""
        text = "<ref>One</ref><ref>Two</ref>"

        modified, refs = extract_refs_from_text(text)

        assert modified == "[ref1][ref2]"

    def test_malformed_ref_does_not_crash(self):
        """Test that malformed ref tags don't cause crashes."""
        text = "Text <ref>Unclosed ref"

        modified, refs = extract_refs_from_text(text)

        assert modified == text
        assert refs == {}


class TestRefsExtract:

    def test_extract_single_ref(self, simple_wikitext):
        """Test extraction of a single reference."""
        modified, refs = extract_refs_from_text(simple_wikitext)

        assert "[ref1]" in modified
        assert "ref1" in refs
        assert refs["ref1"] == "<ref>Reference one</ref>"

    def test_extract_multiline_ref(self, multiline_ref_wikitext):
        """Test extraction of a multiline reference."""
        modified, refs = extract_refs_from_text(multiline_ref_wikitext)

        assert "[ref1]" in modified
        assert "\nLine one\n" in refs["ref1"]

    def test_extract_self_closing_ref(self, self_closing_ref_wikitext):
        """Test extraction of a self-closing reference."""
        modified, refs = extract_refs_from_text(self_closing_ref_wikitext)

        assert "[ref1]" in modified
        assert refs["ref1"].startswith("<ref")
        assert refs["ref1"].endswith("/>")


class TestRefsRestore:

    def test_restore_single_ref(self):
        """Test restoration of a single reference."""
        text = "Hello [ref1] world"
        refs = {"ref1": "<ref>Test</ref>"}

        restored = restore_refs_in_text(text, refs)

        assert "<ref>Test</ref>" in restored
        assert "[ref1]" not in restored

    def test_restore_missing_ref_key(self):
        """Test that missing reference keys are preserved."""
        text = "Hello [ref99] world"
        refs = {"ref1": "<ref>Test</ref>"}

        restored = restore_refs_in_text(text, refs)

        assert "[ref99]" in restored


class TestRefsRoundTrip:

    def test_roundtrip_preserves_original(self, mixed_refs_wikitext):
        """Test that extract + restore produces byte-for-byte identical text."""
        modified, refs = extract_refs_from_text(mixed_refs_wikitext)
        restored = restore_refs_in_text(modified, refs)

        assert restored == mixed_refs_wikitext

    def test_ref_order_preserved(self, mixed_refs_wikitext):
        """Test that reference order is preserved during extraction."""
        modified, refs = extract_refs_from_text(mixed_refs_wikitext)

        assert list(refs.keys()) == ["ref1", "ref2", "ref3"]

    def test_roundtrip_complex_wikitext_with_refs(self, complex_wikitext_with_refs):
        """Test round-trip with complex WikiText containing wikilinks, Arabic text, and refs."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_refs)
        restored = restore_refs_in_text(modified, refs)

        assert restored == complex_wikitext_with_refs

    def test_complex_wikitext_ref_count(self, complex_wikitext_with_refs):
        """Test that all refs are extracted from complex WikiText."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_refs)

        # Should have 5 refs: 3 regular, 2 with names (1 self-closing)
        assert len(refs) == 5
        assert list(refs.keys()) == ["ref1", "ref2", "ref3", "ref4", "ref5"]

    def test_wikilinks_preserved_without_refs(self, complex_wikitext_with_wikilinks):
        """Test that wikilinks (including Arabic) are preserved when no refs exist."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_wikilinks)

        # No refs in this text, should be unchanged
        assert modified == complex_wikitext_with_wikilinks
        assert refs == {}
        # Verify Arabic wikilinks are preserved
        assert "[[لونغ آيلند]]" in modified
        assert "[[ماراثون مدينة نيويورك]]" in modified
