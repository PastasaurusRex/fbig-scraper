"""
Combined Comment Extraction Script (CLI Wrapper)
Uses scraper_core.py for all logic.
"""

import csv
from pathlib import Path
from scraper_core import CommentScraper, SCREENSHOTS_DIR, AVATARS_DIR

# Configuration
CSV_INPUT = "fbig.csv"
CSV_OUTPUT = "combined_results.csv"

def main():
    print("=" * 60)
    print("COMBINED COMMENT SCRAPER (CLI)")
    print("=" * 60)
    
    # Read CSV
    input_path = Path(CSV_INPUT)
    if not input_path.exists():
        print(f"ERROR: {CSV_INPUT} not found!")
        return
    
    urls = []
    with open(input_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        for row in reader:
            if row:
                url = row[0].strip()
                if url.startswith('http'):
                    urls.append(url)
    
    if not urls:
        print("No URLs found to process.")
        return

    print(f"Found {len(urls)} links to process")
    print("-" * 60)
    
    scraper = CommentScraper()
    results = scraper.scrape(urls)
    
    # Save results
    with open(CSV_OUTPUT, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['link', 'platform', 'total_comments', 'username', 'timestamp', 'text', 'screenshot'])
        writer.writeheader()
        writer.writerows(results)
    
    print("\n" + "=" * 60)
    print(f"COMPLETE!")
    print(f"  Results saved to: {CSV_OUTPUT}")
    print(f"  Total comments extracted: {len(results)}")
    print("=" * 60)

if __name__ == "__main__":
    main()
