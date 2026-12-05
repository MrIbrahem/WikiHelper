# tests/test_refs_roundtrip.py
# Tests for round-trip integrity

from src.wikiops.refs1 import extract_refs_from_text
from src.wikiops.refs1 import restore_refs_in_text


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

        assert modified == 'A<ref name="auto1" />B<ref name="auto2" />C'
        assert len(refs) == 2
        assert refs["auto1"] == refs["auto2"]

    def test_adjacent_refs(self):
        """Test adjacent references."""
        text = "<ref>One</ref><ref>Two</ref>"

        modified, refs = extract_refs_from_text(text)

        assert modified == '<ref name="auto1" /><ref name="auto2" />'

    def test_malformed_ref_does_not_crash(self):
        """Test that malformed ref tags don't cause crashes."""
        text = "Text <ref>Unclosed ref"

        modified, refs = extract_refs_from_text(text)

        assert modified == text
        assert refs == {}

    def test_empty_text(self):
        """Test that empty text is handled."""
        modified, refs = extract_refs_from_text("")

        assert modified == ""
        assert refs == {}


class TestRefsExtract:

    def test_extract_single_ref(self, simple_wikitext):
        """Test extraction of a single unnamed reference."""
        modified, refs = extract_refs_from_text(simple_wikitext)

        assert '<ref name="auto1" />' in modified
        assert "auto1" in refs
        assert refs["auto1"] == "<ref>Reference one</ref>"

    def test_extract_multiline_ref(self, multiline_ref_wikitext):
        """Test extraction of a multiline reference."""
        modified, refs = extract_refs_from_text(multiline_ref_wikitext)

        assert '<ref name="auto1" />' in modified
        assert "\nLine one\n" in refs["auto1"]

    def test_self_closing_ref_is_left_untouched(self, self_closing_ref_wikitext):
        """Test that an already short self-closing ref is not extracted."""
        modified, refs = extract_refs_from_text(self_closing_ref_wikitext)

        assert modified == self_closing_ref_wikitext
        assert refs == {}

    def test_named_ref_keeps_its_name(self):
        """Test that a named ref with content keeps its own name."""
        text = 'A<ref name="src">Citation</ref>B'

        modified, refs = extract_refs_from_text(text)

        assert modified == 'A<ref name="src" />B'
        assert refs == {"src": '<ref name="src">Citation</ref>'}

    def test_unnamed_ref_gets_default_name(self):
        """Test that unnamed refs get sequential default names."""
        text = 'A<ref>One</ref>B<ref name="x">Two</ref>C<ref>Three</ref>'

        modified, refs = extract_refs_from_text(text)

        assert modified == 'A<ref name="auto1" />B<ref name="x" />C<ref name="auto2" />'
        assert list(refs.keys()) == ["auto1", "x", "auto2"]

    def test_default_name_avoids_existing_names(self):
        """Test that a default name never collides with a name already used."""
        text = '<ref name="auto1">Named</ref><ref>Unnamed</ref>'

        modified, refs = extract_refs_from_text(text)

        assert modified == '<ref name="auto1" /><ref name="auto2" />'
        assert refs["auto1"] == '<ref name="auto1">Named</ref>'
        assert refs["auto2"] == "<ref>Unnamed</ref>"

    def test_duplicate_full_definition_gets_new_name(self):
        """Test that a second full ref with the same name gets a default name."""
        text = '<ref name="y">One</ref><ref name="y">Two</ref>'

        modified, refs = extract_refs_from_text(text)

        assert modified == '<ref name="y" /><ref name="auto1" />'
        assert len(refs) == 2

    def test_reused_named_ref_is_not_extracted_twice(self):
        """Test that a later self-closing use of a name stays as it is."""
        text = 'A<ref name="x">Full</ref>B<ref name="x" />C'

        modified, refs = extract_refs_from_text(text)

        assert modified == 'A<ref name="x" />B<ref name="x" />C'
        assert list(refs.keys()) == ["x"]


class TestRefsRestore:

    def test_restore_single_ref(self):
        """Test restoration of a single reference."""
        text = 'Hello <ref name="auto1" /> world'
        refs = {"auto1": "<ref>Test</ref>"}

        restored = restore_refs_in_text(text, refs)

        assert restored == "Hello <ref>Test</ref> world"

    def test_restore_missing_ref_key(self):
        """Test that unknown names are preserved."""
        text = 'Hello <ref name="zzz" /> world'
        refs = {"auto1": "<ref>Test</ref>"}

        restored = restore_refs_in_text(text, refs)

        assert restored == text

    def test_restore_only_first_occurrence(self):
        """Test that only the first use of a name becomes the full ref."""
        text = 'A<ref name="x" />B<ref name="x" />C'
        refs = {"x": '<ref name="x">Full</ref>'}

        restored = restore_refs_in_text(text, refs)

        assert restored == 'A<ref name="x">Full</ref>B<ref name="x" />C'

    def test_restore_handles_other_quote_styles(self):
        """Test that single-quoted and unquoted names are recognised."""
        refs = {"x": "<ref>X</ref>"}

        assert restore_refs_in_text("<ref name='x' />", refs) == "<ref>X</ref>"
        assert restore_refs_in_text("<ref name=x />", refs) == "<ref>X</ref>"

    def test_restore_follows_a_moved_placeholder(self):
        """Test that a placeholder moved by the user is restored where it is."""
        text = "A<ref>One</ref>B<ref>Two</ref>C"
        modified, refs = extract_refs_from_text(text)

        swapped = 'A<ref name="auto2" />B<ref name="auto1" />C'
        restored = restore_refs_in_text(swapped, refs)

        assert restored == "A<ref>Two</ref>B<ref>One</ref>C"

    def test_restore_ignores_full_ref_tags(self):
        """Test that a full ref typed by the user is not touched."""
        text = 'A<ref name="x">New</ref>B'

        assert restore_refs_in_text(text, {"x": "<ref>Old</ref>"}) == text


class TestRefsRoundTrip:

    def test_roundtrip_preserves_original(self, mixed_refs_wikitext):
        """Test that extract + restore produces byte-for-byte identical text."""
        modified, refs = extract_refs_from_text(mixed_refs_wikitext)
        restored = restore_refs_in_text(modified, refs)

        assert restored == mixed_refs_wikitext

    def test_roundtrip_with_reused_named_ref(self):
        """Test the round trip when a name is defined once and reused."""
        text = 'A<ref name="x">Full</ref>B<ref name="x" />C<ref>Other</ref>'

        modified, refs = extract_refs_from_text(text)

        assert restore_refs_in_text(modified, refs) == text

    def test_ref_order_preserved(self, mixed_refs_wikitext):
        """Test that refs are stored in the order they appear in the text."""
        modified, refs = extract_refs_from_text(mixed_refs_wikitext)

        positions = [modified.index(f'<ref name="{key}" />') for key in refs]

        assert positions == sorted(positions)

    def test_roundtrip_complex_wikitext_with_refs(self, complex_wikitext_with_refs):
        """Test round-trip with complex WikiText containing wikilinks, Arabic text, and refs."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_refs)
        restored = restore_refs_in_text(modified, refs)

        assert restored == complex_wikitext_with_refs

    def test_complex_wikitext_ref_count(self, complex_wikitext_with_refs):
        """Test that all refs with content are extracted from complex WikiText."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_refs)

        # The text has 5 refs: 2 unnamed, 2 named with content, and 1 self-closing
        # ("tramway"). The self-closing one is already short, so it is not extracted.
        assert list(refs.keys()) == ["auto1", "levels", "auto2", "tour"]
        assert not any(value.rstrip().endswith("/>") for value in refs.values())

        # Every extracted ref is replaced by a short tag in the edited text.
        for key in refs:
            assert f'<ref name="{key}" />' in modified

        # The existing self-closing ref is left exactly as it was.
        assert '<ref name="tramway" />' in modified
        assert "tramway" not in refs

    def test_wikilinks_preserved_without_refs(self, complex_wikitext_with_wikilinks):
        """Test that wikilinks (including Arabic) are preserved when no refs exist."""
        modified, refs = extract_refs_from_text(complex_wikitext_with_wikilinks)

        # No refs in this text, should be unchanged
        assert modified == complex_wikitext_with_wikilinks
        assert refs == {}
        # Verify Arabic wikilinks are preserved
        assert "[[لونغ آيلند]]" in modified
        assert "[[ماراثون مدينة نيويورك]]" in modified
