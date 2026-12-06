import html
import io
import re


def post_new(client, data):
    """POST to /new as multipart form data and follow the redirect."""
    return client.post("/new", data=data, content_type="multipart/form-data", follow_redirects=True)


def test_upload_wikitext_file(client):
    data = {"title": "Test Workspace", "wikitext_file": (io.BytesIO(b"This is content from file."), "test.wiki")}
    response = post_new(client, data)

    # The workspace was created
    assert b"Workspace &#39;test-workspace&#39; created successfully." in response.data

    # The redirect goes to /w/test-workspace/edit, which shows the content in the textarea
    assert b"This is content from file." in response.data


def test_upload_overrides_textarea(client):
    data = {
        "title": "Test Workspace 2",
        "wikitext": "This text should be ignored.",
        "wikitext_file": (io.BytesIO(b"This is content from file."), "test2.wiki"),
    }
    response = post_new(client, data)

    assert b"Workspace &#39;test-workspace-2&#39; created successfully." in response.data
    assert b"This is content from file." in response.data
    assert b"This text should be ignored." not in response.data


def test_line_count_preserved(client):
    """Line count must be preserved after upload (no extra blank lines)."""
    original_text = """{{Infobox administration
| image = President Rodrigo Duterte portrait (half-body crop).jpg
| name = Presidency of Rodrigo Duterte
| term_start = June 30, 2016
| term_end = June 30, 2022
| president = Rodrigo Roa Duterte
| seat = [[قصر مالاكانانغ]], [[مانيلا]]
| party = [[PDP–Laban]]
| predecessor = [[Presidency of Benigno Aquino III|Benigno Aquino III]]
| successor = [[Presidency of Bongbong Marcos|Bongbong Marcos]]
| president_link = President of the Philippines
| election = [[2016 Philippine presidential election|2016]]
| cabinet = ''[[#Administration and cabinet|See list]]''
}}"""
    original_lines = original_text.split("\n")

    # Upload as a file
    data = {"title": "Test Infobox", "wikitext_file": (io.BytesIO(original_text.encode("utf-8")), "infobox.wiki")}
    response = post_new(client, data)

    assert b"Workspace &#39;test-infobox&#39; created successfully." in response.data

    # Extract the textarea content from the response
    textarea_match = re.search(r"<textarea[^>]*>([^<]*)</textarea>", response.data.decode("utf-8"), re.DOTALL)
    assert textarea_match is not None, "Could not find textarea in response"

    saved_text = html.unescape(textarea_match.group(1))
    saved_lines = saved_text.split("\n")

    # Show a line-by-line comparison (visible on failure or with `pytest -s`)
    print("\n=== Line-by-Line Comparison ===")
    for i in range(max(len(original_lines), len(saved_lines))):
        orig_line = original_lines[i] if i < len(original_lines) else "[MISSING]"
        saved_line = saved_lines[i] if i < len(saved_lines) else "[MISSING]"
        mark = "✓" if orig_line == saved_line else "✗"
        print(f"{mark} Line {i + 1:2d}: Original: {orig_line!r}")
        print(f"          Saved:    {saved_line!r}")

    assert len(saved_lines) == len(
        original_lines
    ), f"Line count mismatch! Original: {len(original_lines)}, Saved: {len(saved_lines)}"
