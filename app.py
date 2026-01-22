from flask import Flask, render_template, request, jsonify, Response
import threading
import queue
import json
import os
from scraper_core import CommentScraper, SCREENSHOTS_DIR, AVATARS_DIR

app = Flask(__name__)

# Global state to track progress and results
scraping_status = {
    "is_running": False,
    "progress_logs": [],
    "results": []
}

log_queue = queue.Queue()
current_scraper = None

@app.route("/cancel", methods=["POST"])
def cancel_scrape():
    global current_scraper
    if current_scraper:
        current_scraper.cancel()
        return jsonify({"message": "Cancellation request sent"}), 200
    return jsonify({"error": "No scraping in progress"}), 400

def progress_callback(message):
    log_queue.put(message)
    scraping_status["progress_logs"].append(message)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/scrape", methods=["POST"])
def start_scrape():
    if scraping_status["is_running"]:
        return jsonify({"error": "Scraping already in progress"}), 400
    
    data = request.json
    links = data.get("links", [])
    days = data.get("days", 5)
    if not links:
        return jsonify({"error": "No links provided"}), 400
    
    # Basic URL validation
    valid_links = []
    for link in links:
        link = link.strip()
        if link.startswith('http') and ('facebook.com' in link or 'instagram.com' in link):
            valid_links.append(link)
    
    if not valid_links:
        return jsonify({"error": "No valid Facebook or Instagram links provided"}), 400
    
    scraping_status["is_running"] = True
    scraping_status["progress_logs"] = []
    scraping_status["results"] = []
    
    # Run scraper in a separate thread
    thread = threading.Thread(target=run_scraper, args=(valid_links, days))
    thread.start()
    
    return jsonify({"message": "Scraping started"}), 200

def run_scraper(links, days):
    global current_scraper
    try:
        current_scraper = CommentScraper(progress_callback=progress_callback, max_days=days)
        results = current_scraper.scrape(links)
        scraping_status["results"] = results
        log_queue.put("DONE")
    except Exception as e:
        progress_callback(f"FATAL ERROR: {e}")
    finally:
        scraping_status["is_running"] = False
        current_scraper = None

@app.route("/progress")
def progress():
    def generate():
        while True:
            try:
                message = log_queue.get(timeout=30)
                if message == "DONE":
                    yield f"data: {json.dumps({'message': 'DONE'})}\n\n"
                    break
                yield f"data: {json.dumps({'message': message})}\n\n"
            except queue.Empty:
                yield ": keep-alive\n\n"
    return Response(generate(), mimetype="text/event-stream")

@app.route("/results")
def get_results():
    return jsonify(scraping_status["results"])

# Static files are served automatically by Flask from the 'static' folder

if __name__ == "__main__":
    # For local dev, debug=True is fine, but for production use environment variable
    debug_mode = os.environ.get("FLASK_DEBUG", "False").lower() == "true"
    app.run(port=5000, debug=debug_mode, threaded=True)
