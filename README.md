# Social Scraper | Enterprise Comment Extraction

A Python-based web application to extract comments from Facebook and Instagram, generating high-quality styled images for visualization.

## Features
- **Web Interface**: Paste multiple links for batch processing.
- **Styled Images**: Generates 500px wide images using Pillow with Inter font and circular avatars.
- **Emoji Support**: Fetches Apple-style emojis from CDN with local caching.
- **Browser Session Reuse**: Automatically detects and uses existing logged-in browser profiles (Brave, Chrome, Edge).
- **Conflict-Free**: Clones browser profiles to a temp directory to avoid locking your main browser.
- **Real-time Logs**: Monitor scraping progress via a live web console.

## Quick Start (Web App)
1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```
2. **Run Server**:
   ```bash
   python app.py
   ```
3. **Open Browser**: Navigate to `http://127.0.0.1:5000`

## CLI Usage
Update `fbig.csv` with links and run:
```bash
python combined_scraper.py
```

## Structure
- `scraper_core.py`: Modular scraping and image generation engine.
- `app.py`: Flask web server and SSE progress streaming.
- `templates/`: HTML frontend (moderated-ui compliant).
- `static/`: CSS, generated screenshots, and avatars.
- `Inter-4.1/`: Pruned font assets.

## Deployment & Portability
- **USB Portable**: Use a portable Python distribution (like WinPython) and copy this folder.
- **Docker**: See `Dockerfile` (optional) for containerized deployment.

## Audit & Security
This app has been audited for:
- **XSS Protection**: Sanitized UI rendering.
- **Secure Process Execution**: Uses `subprocess` for system calls.
- **Profile Isolation**: Automatic cleanup of temporary browser profile data.
