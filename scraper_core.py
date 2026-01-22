"""
Core Scraper Logic for Facebook & Instagram Comments
Refactored for both CLI and Web integration.
"""

import re
import time
import os
import subprocess
import shutil
import uuid
import requests
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from PIL import Image, ImageDraw, ImageFont

# Configuration
SCREENSHOTS_DIR = "static/screenshots"
AVATARS_DIR = "static/avatars"
BRAVE_USER_DATA = r"C:\Users\admin\AppData\Local\BraveSoftware\Brave-Browser\User Data"
BRAVE_EXECUTABLE = r"C:\Users\admin\AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"
CHROME_USER_DATA = os.path.join(os.environ.get('LOCALAPPDATA', ''), r"Google\Chrome\User Data")
CHROME_EXECUTABLE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# macOS Fallbacks
MACOS_BRAVE_DATA = os.path.expanduser("~/Library/Application Support/BraveSoftware/Brave-Browser")
MACOS_BRAVE_EXE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
MACOS_CHROME_DATA = os.path.expanduser("~/Library/Application Support/Google/Chrome")
MACOS_CHROME_EXE = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

DELAY_BETWEEN_REQUESTS = 3
TIMEOUT = 20000

# Font configuration
FONT_DIR = "Inter-4.1"
FONT_BOLD = os.path.join(FONT_DIR, "Inter-Bold.ttf")
FONT_REGULAR = os.path.join(FONT_DIR, "Inter-Regular.ttf")

# Image generation settings
IMAGE_PADDING = 16
AVATAR_SIZE = 44
FONT_SIZE_USERNAME = 15
FONT_SIZE_TEXT = 15
COLOR_BG = (255, 255, 255)
COLOR_USERNAME = (0, 0, 0)
COLOR_TIMESTAMP = (142, 142, 142)
COLOR_TEXT = (0, 0, 0)
EMOJI_DIR = "apple-color-emoji-png"
# No longer using CDN or cache for emojis
# EMOJI_CACHE_DIR = "static/emoji_cache"
# CDN_PRIMARY = "https://cdn.jsdelivr.net/gh/zhdsmy/apple-emoji@ios-18.4/png/160/"
# CDN_BACKUP = "https://cdn.jsdelivr.net/gh/YOUR_USERNAME/apple-emoji-backup@main/"

def create_circular_avatar(avatar_path: str, size: int) -> Image.Image:
    """Create a circular avatar from an image file."""
    try:
        if not avatar_path or not os.path.exists(avatar_path):
            raise FileNotFoundError
        avatar = Image.open(avatar_path).convert("RGBA")
        avatar = avatar.resize((size, size), Image.Resampling.LANCZOS)
        
        # Create circular mask
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size, size), fill=255)
        
        # Apply mask
        output = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        output.paste(avatar, (0, 0))
        output.putalpha(mask)
        
        return output
    except Exception as e:
        # Return a gray placeholder circle
        placeholder = Image.new("RGBA", (size, size), (200, 200, 200, 255))
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size, size), fill=255)
        placeholder.putalpha(mask)
        return placeholder

def get_emoji_image(emoji_char, size=20):
    """Get Apple emoji from local folder ONLY."""
    codepoints = []
    for char in emoji_char:
        cp = ord(char)
        if cp > 127:
            codepoints.append(f"{cp:x}")
    
    if not codepoints:
        return None
    
    hex_name = "_".join(codepoints)
    local_filename = f"emoji_u{hex_name}.png"
    local_path = os.path.join(EMOJI_DIR, local_filename)
    
    if os.path.exists(local_path):
        try:
            img = Image.open(local_path).convert("RGBA")
            return img.resize((size, size), Image.Resampling.LANCZOS)
        except Exception as e:
            print(f"Error opening local emoji {local_filename}: {e}")
            
    return None

def draw_text_with_emojis(draw, img, text, pos, font, fill, emoji_size=20):
    """Draw text with inline Apple emoji images."""
    x, y = pos
    emoji_pattern = re.compile(r'[\U0001F000-\U0001FFFF]|[\u2600-\u26FF]|[\u2700-\u27BF]|[\uFE0F]')
    
    i = 0
    while i < len(text):
        char = text[i]
        if emoji_pattern.match(char):
            emoji = char
            while i + 1 < len(text):
                next_char = text[i + 1]
                next_ord = ord(next_char)
                if next_ord == 0xFE0F or next_ord == 0x200D or emoji_pattern.match(next_char):
                    i += 1
                    emoji += next_char
                else:
                    break
            
            emoji_img = get_emoji_image(emoji, size=emoji_size)
            if emoji_img:
                img.paste(emoji_img, (int(x), int(y)), emoji_img)
                x += emoji_size + 2
            else:
                if ord(char) != 0xFE0F:
                    x += 2
        else:
            try:
                draw.text((x, y), char, font=font, fill=fill)
                x += draw.textlength(char, font=font)
            except Exception:
                x += 10 # Fallback
        i += 1
    return x

def generate_comment_image(avatar_path: str, username: str, timestamp: str, 
                           comment_text: str, output_path: str) -> str:
    """Generate a styled comment image with emoji support and 500px width limit."""
    try:
        font_bold = ImageFont.truetype(FONT_BOLD, FONT_SIZE_USERNAME)
        font_regular = ImageFont.truetype(FONT_REGULAR, FONT_SIZE_TEXT)
    except Exception:
        font_bold = ImageFont.load_default()
        font_regular = ImageFont.load_default()

    # Normalize comment text: remove existing line breaks
    comment_text = comment_text.replace('\n', ' ').strip()
    
    TARGET_WIDTH = 500
    text_x_start = IMAGE_PADDING + AVATAR_SIZE + 12
    max_text_width = TARGET_WIDTH - text_x_start - IMAGE_PADDING
    
    # Wrap text based on pixel width
    words = comment_text.split(' ')
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word])
        if font_regular.getlength(test_line) <= max_text_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
                current_line = [word]
            else:
                lines.append(word)
                current_line = []
    if current_line:
        lines.append(' '.join(current_line))

    # Calculate actual content width
    content_widths = [font_bold.getlength(username) + font_regular.getlength(f"  •  {timestamp}") + text_x_start + IMAGE_PADDING]
    for line in lines:
        content_widths.append(font_regular.getlength(line) + text_x_start + IMAGE_PADDING)
    
    natural_width = int(max(content_widths))
    creation_width = min(natural_width, 500)
    
    # Calculate height
    line_height = FONT_SIZE_TEXT + 8
    header_height = FONT_SIZE_USERNAME + 10
    text_height = len(lines) * line_height
    total_height = IMAGE_PADDING * 2 + max(AVATAR_SIZE, header_height + text_height)
    
    # Create image
    img = Image.new("RGB", (creation_width, total_height), COLOR_BG)
    draw = ImageDraw.Draw(img)
    
    # Add avatar
    avatar = create_circular_avatar(avatar_path, AVATAR_SIZE)
    img.paste(avatar, (IMAGE_PADDING, IMAGE_PADDING), avatar)
    
    # Draw username and timestamp
    draw.text((text_x_start, IMAGE_PADDING), username, font=font_bold, fill=COLOR_USERNAME)
    username_width = draw.textlength(username, font=font_bold)
    
    separator = "  •  "
    draw.text((text_x_start + username_width, IMAGE_PADDING), separator + timestamp, 
              font=font_regular, fill=COLOR_TIMESTAMP)
    
    # Draw comment text with emoji support
    text_y = IMAGE_PADDING + header_height
    for line in lines:
        draw_text_with_emojis(draw, img, line, (text_x_start, text_y), font_regular, COLOR_TEXT, emoji_size=FONT_SIZE_TEXT + 2)
        text_y += line_height
    
    # If smaller than 500px, scale up uniformly
    if creation_width < 500:
        scale_factor = 500 / creation_width
        new_height = int(total_height * scale_factor)
        img = img.resize((500, new_height), Image.Resampling.LANCZOS)
    
    img.save(output_path, "PNG")
    return output_path

def is_target_comment(timestamp_text: str, max_days: int = 5) -> bool:
    """Check if comment timestamp falls within target range."""
    if not timestamp_text:
        return False
    text = timestamp_text.strip().lower()
    # All minute-based timestamps qualify (e.g., "6m", "6 min", "6 minutes")
    if re.match(r'^\d+\s*(m|min|mins|minute|minutes)$', text):
        return True
    # All hour-based timestamps qualify (e.g., "2h", "2 hr", "2 hours")
    if re.match(r'^\d+\s*(h|hr|hrs|hour|hours)$', text):
        return True
    
    # Check for direct matches like '1d', '2d', etc.
    match = re.match(r'^(\d+)\s*d(ay)?s?$', text)
    if match:
        days = int(match.group(1))
        if 1 <= days <= max_days:
            return True
            
    return False

class CommentScraper:
    def __init__(self, progress_callback=None, max_days=5):
        self.progress_callback = progress_callback
        self.max_days = max_days
        self.is_cancelled = False

    def log(self, message):
        print(message)
        if self.progress_callback:
            self.progress_callback(message)

    def cancel(self):
        self.is_cancelled = True
        self.log("Scraping cancellation requested...")

    def get_browser_config(self):
        """Detect available browser and profile paths."""
        configs = [
            (BRAVE_EXECUTABLE, BRAVE_USER_DATA, "Brave (Windows)"),
            (CHROME_EXECUTABLE, CHROME_USER_DATA, "Chrome (Windows)"),
            (MACOS_BRAVE_EXE, MACOS_BRAVE_DATA, "Brave (macOS)"),
            (MACOS_CHROME_EXE, MACOS_CHROME_DATA, "Chrome (macOS)")
        ]
        
        for exe, data, name in configs:
            if os.path.exists(exe):
                return exe, data, name
        return None, None, "None"

    def scrape(self, urls):
        results = []
        
        exe, data, browser_name = self.get_browser_config()
        self.log(f"Using browser: {browser_name}")
        
        # Prepare directories
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        os.makedirs(AVATARS_DIR, exist_ok=True)
        
        # Profile Copying to avoid lock
        temp_data_dir = os.path.join(os.getcwd(), "temp_browser_profile")
        if data and os.path.exists(data):
            self.log(f"Copying browser profile for conflict-free access...")
            try:
                # We only really need the Default folder and some base files
                # Just copying the whole thing might be slow, but it's the most reliable
                # Using a subset if possible
                profile_to_copy = "Default"
                src_profile = os.path.join(data, profile_to_copy)
                dst_profile = os.path.join(temp_data_dir, profile_to_copy)
                
                if os.path.exists(temp_data_dir):
                    shutil.rmtree(temp_data_dir, ignore_errors=True)
                os.makedirs(temp_data_dir, exist_ok=True)
                
                # Copy Local State (required for encryption/decryption)
                local_state_src = os.path.join(data, "Local State")
                if os.path.exists(local_state_src):
                    shutil.copy2(local_state_src, os.path.join(temp_data_dir, "Local State"))
                
                # Copy the Default folder (using robocopy on Windows for speed/robustness)
                if os.path.exists(src_profile):
                    if os.name == 'nt':
                        # Use subprocess.run for security and better control
                        subprocess.run(['robocopy', src_profile, dst_profile, '/E', '/R:0', '/W:0', '/XF', '*.log', '*.lock', '/NS', '/NC', '/NFL', '/NDL', '/NP'], capture_output=True)
                    else:
                        if os.path.exists(dst_profile):
                            shutil.rmtree(dst_profile)
                        shutil.copytree(src_profile, dst_profile)
                
                data = temp_data_dir
                self.log("Profile copied successfully.")
            except Exception as e:
                self.log(f"Warning: Profile copy failed ({e}). Attempting direct access...")

        with sync_playwright() as p:
            if not exe:
                self.log("No pre-configured browser found. Please log in manually.")
                browser_context = p.chromium.launch(headless=False)
                page = browser_context.new_page()
                self.log("Waiting for manual login (browser will stay open for 2 mins)...")
                page.goto("https://www.facebook.com")
                page.wait_for_timeout(120000) # Wait 2 minutes for manual login
                # After login, we don't save cookies here yet, but the session is active
            else:
                try:
                    browser_context = p.chromium.launch_persistent_context(
                        user_data_dir=data,
                        executable_path=exe,
                        headless=False,
                        slow_mo=300,
                        args=["--disable-blink-features=AutomationControlled"],
                        viewport={"width": 1400, "height": 900}
                    )
                    page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
                except Exception as e:
                    self.log(f"Could not open browser. Please ensure Brave/Chrome is closed or profile is accessible. Error: {e}")
                    return []

            for idx, url in enumerate(urls, 1):
                if self.is_cancelled:
                    break
                
                is_instagram = 'instagram.com' in url
                platform = 'IG' if is_instagram else 'FB'
                self.log(f"Processing [{idx}/{len(urls)}] {platform}: {url[:40]}...")

                try:
                    page.goto(url, timeout=TIMEOUT, wait_until="domcontentloaded")
                    page.wait_for_timeout(2000)
                    
                    if is_instagram:
                        total_comments = self.get_total_comments_ig(page)
                        comments = self.extract_ig_comments(page, url)
                    else:
                        total_comments = self.get_total_comments_fb(page)
                        comments = self.extract_fb_comments(page, url)
                    
                    self.log(f"  Total: {total_comments}, Extracted: {len(comments)}")
                    
                    for c in comments:
                        results.append({
                            'link': url,
                            'platform': platform,
                            'total_comments': total_comments,
                            'username': c['username'],
                            'timestamp': c['timestamp'],
                            'text': c['text'],
                            'screenshot': c['screenshot'].replace('\\', '/')
                        })
                except Exception as e:
                    self.log(f"  Error: {str(e)[:50]}")
                
                if idx < len(urls):
                    time.sleep(DELAY_BETWEEN_REQUESTS)

            browser_context.close()
            
            # Cleanup temp profile
            if os.path.exists(temp_data_dir):
                self.log("Cleaning up temporary browser profile...")
                shutil.rmtree(temp_data_dir, ignore_errors=True)
                
        return results

    def get_total_comments_fb(self, page):
        try:
            js_code = """
            (() => {
                let maxCount = 0;
                const spans = document.querySelectorAll('span');
                for (const span of spans) {
                    const text = span.innerText || '';
                    const match = text.match(/(\\d+)\\s*comments?/i);
                    if (match) {
                        const count = parseInt(match[1]);
                        if (count > maxCount) maxCount = count;
                    }
                    const viewAllMatch = text.match(/View all (\\d+) comments?/i);
                    if (viewAllMatch) {
                        const count = parseInt(viewAllMatch[1]);
                        if (count > maxCount) maxCount = count;
                    }
                }
                if (maxCount === 0 && document.body.innerText.includes('No comments yet')) return 0;
                return maxCount > 0 ? maxCount : -1;
            })()
            """
            count = page.evaluate(js_code)
            return count if count >= 0 else 0
        except Exception:
            return 0

    def get_total_comments_ig(self, page):
        try:
            meta = page.query_selector('meta[property="og:description"]')
            if meta:
                content = meta.get_attribute('content') or ""
                match = re.search(r'(\d+)\s*comments?', content, re.IGNORECASE)
                if match: return int(match.group(1))
            if page.query_selector('text="No comments yet"'): return 0
            return 0
        except Exception:
            return 0

    def extract_fb_comments(self, page, post_url):
        comments = []
        seen_texts = set()
        try:
            page.wait_for_timeout(2500)
            # Sort by newest
            try:
                dropdown = page.query_selector('span:has-text("Most relevant")')
                if dropdown:
                    dropdown.click()
                    page.wait_for_timeout(1000)
                    newest = page.query_selector('span:has-text("Newest")')
                    if newest: newest.click(); page.wait_for_timeout(1500)
            except Exception:
                pass
            
            # Expand
            try:
                view_more = page.query_selector_all('text=/View more comments|View all/')
                for btn in view_more[:3]:
                    btn.click()
                    page.wait_for_timeout(1000)
            except Exception:
                pass
            
            articles = page.query_selector_all('[role="article"]')
            for idx, article in enumerate(articles):
                try:
                    text_content = article.inner_text()
                    time_match = re.search(r'\b(\d+[hd])\b', text_content)
                    if not time_match: continue
                    timestamp = time_match.group(1)
                    if not is_target_comment(timestamp, self.max_days): continue
                    
                    lines = [l.strip() for l in text_content.split('\n') if l.strip() and len(l.strip()) > 2]
                    if len(lines) < 2: continue
                    username = lines[0]
                    comment_text = lines[1]
                    if comment_text in seen_texts or comment_text.lower() in ['like', 'reply', 'share']: continue
                    seen_texts.add(comment_text)
                    
                    post_id_match = re.search(r'pfbid([^/?\s]+)', post_url)
                    post_id = post_id_match.group(1)[:10] if post_id_match else f"p{uuid.uuid4().hex[:8]}"
                    
                    avatar_path = os.path.join(AVATARS_DIR, f"FB_{post_id}_{idx}_avatar.png")
                    image_path = os.path.join(SCREENSHOTS_DIR, f"FB_{post_id}_{timestamp}_{idx}.png")
                    
                    try:
                        avatar_elem = article.query_selector('image, img, [style*="background-image"]')
                        if avatar_elem: avatar_elem.screenshot(path=avatar_path)
                        else: avatar_path = ""
                    except Exception: avatar_path = ""
                    
                    generate_comment_image(avatar_path, username, timestamp, comment_text, image_path)
                    comments.append({'timestamp': timestamp, 'text': comment_text, 'username': username, 'screenshot': image_path})
                except Exception: continue
        except Exception:
            pass
        return comments

    def extract_ig_comments(self, page, post_url):
        comments = []
        seen_texts = set()
        try:
            page.wait_for_timeout(3000)
            try:
                btns = page.query_selector_all('span:has-text("View all")')
                for btn in btns[:2]: btn.click(); page.wait_for_timeout(1500)
            except Exception:
                pass
            
            time_elements = page.query_selector_all('time')
            for idx, time_elem in enumerate(time_elements):
                try:
                    timestamp = time_elem.inner_text().strip()
                    if not is_target_comment(timestamp, self.max_days): continue
                    
                    row = page.evaluate_handle('''(time) => {
                        let curr = time;
                        for (let i = 0; i < 8; i++) {
                            curr = curr.parentElement;
                            if (!curr) break;
                            if (curr.querySelector('img[alt*="profile picture"]') || curr.querySelector('img[alt*="avatar"]')) return curr;
                        }
                        return time.closest('div.x1yc453h, div[role="listitem"]') || time.parentElement.parentElement.parentElement;
                    }''', time_elem).as_element()
                    if not row: continue
                    
                    username = page.evaluate('''(time) => {
                        const h = time.closest('div');
                        if (!h) return "";
                        const a = h.querySelector("a");
                        return a ? a.innerText.trim() : "";
                    }''', time_elem)
                    
                    comment_text = page.evaluate('''(time) => {
                        const h = time.closest('div');
                        if (!h) return "";
                        const t = h.nextElementSibling;
                        return t ? t.innerText.trim() : "";
                    }''', time_elem)
                    
                    if not comment_text or comment_text in seen_texts: continue
                    if comment_text.lower().startswith('view ') or comment_text.lower() == 'reply': continue
                    seen_texts.add(comment_text)
                    
                    post_id_match = re.search(r'/p/([^/]+)', post_url)
                    post_id = post_id_match.group(1)[:10] if post_id_match else f"p{uuid.uuid4().hex[:8]}"
                    
                    avatar_path = os.path.join(AVATARS_DIR, f"IG_{post_id}_{idx}_avatar.png")
                    image_path = os.path.join(SCREENSHOTS_DIR, f"IG_{post_id}_{timestamp}_{idx}.png")
                    
                    try:
                        avatar_elem = row.query_selector('img[alt*="profile picture"]')
                        if avatar_elem:
                            page.evaluate('''(img) => {
                                if (img.complete && img.naturalWidth > 0) return true;
                                return new Promise((r) => { img.onload = () => r(true); img.onerror = () => r(false); setTimeout(() => r(false), 3000); });
                            }''', avatar_elem)
                            avatar_elem.screenshot(path=avatar_path)
                        else: avatar_path = ""
                    except Exception: avatar_path = ""
                    
                    generate_comment_image(avatar_path, username, timestamp, comment_text, image_path)
                    comments.append({'timestamp': timestamp, 'text': comment_text, 'username': username, 'screenshot': image_path})
                except Exception: continue
        except Exception:
            pass
        return comments
