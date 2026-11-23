import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

print("Checking environment...")
print("Python:", sys.version)
print("Working dir:", os.getcwd())

import main
print("✅ main.py imported")

import telegram_admin_bot
print("✅ telegram_admin_bot.py imported")

from modules.scheduler import DailyScheduler
print("✅ DailyScheduler imported (along with all 15 pipeline modules)")

from modules.channel_mirror import ChannelMirror
print("✅ ChannelMirror imported")

from modules.youtube_uploader import YouTubeUploader
print("✅ YouTubeUploader imported")

print("\n🚀 ALL CRITICAL IMPORTS VERIFIED SUCCESSFULLY ON VPS!")
