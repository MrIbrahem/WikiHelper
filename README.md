# Wiki Ref Workspace Manager

A web application designed to simplify citation management for Wikipedia articles by isolating references, converting them into structured JSON, allowing easy editing, and reconstructing clean wikitext.

## Features

- **MediaWiki OAuth Authentication**: Login securely using your MediaWiki account.
- **Workspace Management**: Create isolated workspace folders per user for managing complex wikitext citation refactoring.
- **Ref Extraction**: Automatically parses `<ref>` elements from wikitext and outputs structured JSON metadata.
- **Ref Restoration**: Merges modified reference JSON metadata back into wikitext.
- **Wikipedia Import**: Fetch articles directly from Wikipedia by title.

## Installation and Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Mdwiki-TD/WikiHelper.git
   cd WikiHelper
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables**:
   Copy `.env.example` to `.env` and configure your credentials:
   ```bash
   cp .env.example .env
   ```

   Required environment variables:
   - `FLASK_SECRET_KEY`: Flask session secret key.
   - `OAUTH_MWURI`: MediaWiki OAuth URI (e.g., `https://meta.wikimedia.org/w/index.php`).
   - `OAUTH_CONSUMER_KEY`: OAuth consumer key from MediaWiki.
   - `OAUTH_CONSUMER_SECRET`: OAuth consumer secret from MediaWiki.
   - `OAUTH_ENCRYPTION_KEY`: 32-byte URL-safe base64 string for token encryption.

4. **Run Development Server**:
   ```bash
   python src/app.py
   ```

## Running Tests

To run the full test suite with pytest:

```bash
FLASK_SECRET_KEY="test-secret" \
OAUTH_MWURI="https://meta.wikimedia.org/w/index.php" \
OAUTH_CONSUMER_KEY="test-key" \
OAUTH_CONSUMER_SECRET="test-secret" \
OAUTH_ENCRYPTION_KEY="MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=" \
pytest
```
