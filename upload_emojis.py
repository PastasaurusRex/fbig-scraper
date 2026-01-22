import os
import subprocess
import sys

def run_command(cmd):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return False
    return True

def main():
    print("=" * 60)
    print("  Emoji GitHub Backup Utility")
    print("=" * 60)
    
    emoji_dir = "apple-color-emoji-png"
    if not os.path.exists(emoji_dir):
        print(f"Error: {emoji_dir} not found locally.")
        return

    repo_url = input("Enter your GitHub Backup Repo URL (e.g., https://github.com/user/apple-emoji-backup): ").strip()
    if not repo_url:
        print("Repo URL is required.")
        return

    print(f"\n[1/4] Initializing git in {emoji_dir}...")
    os.chdir(emoji_dir)
    if not os.path.exists(".git"):
        run_command("git init")
    
    print("[2/4] Staging files...")
    run_command("git add .")
    
    print("[3/4] Committing...")
    run_command('git commit -m "Initialize emoji assets"')
    
    print("[4/4] Pushing to GitHub...")
    run_command(f"git remote add origin {repo_url}")
    run_command("git branch -M main")
    if run_command("git push -u origin main"):
        print("\nSUCCESS! Your emojis are now on GitHub.")
        print(f"Update CDN_BACKUP in scraper_core.py to: https://cdn.jsdelivr.net/gh/YOUR_USERNAME/apple-emoji-backup@main/")
    else:
        print("\nPush failed. Ensure you have git installed and the repo is empty.")

if __name__ == "__main__":
    main()
