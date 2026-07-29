import os
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# ZERNIO API - For Posting
# ============================================================
ZERNIO_API_KEY = "sk_9d50208c1fc5ee719a7c50e639270ced37049c39b517b06cc8fce3fc6f5da6de"
FACEBOOK_PAGE_ID = "6a6a3443df17280d93d5d359"

# ============================================================
# SOCIALAPIS.IO - For Fetching
# ============================================================
SOCIAL_API_TOKEN = "5ae60cb46979c92bc6454e41ff94ab44a6ffb2d9fca6f4c7afa30fcaf7d05a47"

# ============================================================
# SOURCE ACCOUNT - Only one source
# ============================================================
SOURCE_ACCOUNT = {
    "id": "unexpressedfeelings",
    "name": "Unexpressed Feelings",
    "url": "https://www.facebook.com/UnexpressedFeelings4U",
    "category": "Inspiration"
}

# ============================================================
# SCHEDULE SETTINGS
# ============================================================
FETCH_INTERVAL_HOURS = 2      # Fetch new posts every 2 hours
POST_INTERVAL_MINUTES = 15    # Post from queue every 15 minutes
MAX_POSTS_PER_FETCH = 9       # Fetch 9 posts each API call
MAX_POSTS_PER_RUN = 1         # Post 1 post per 15-minute interval

# ============================================================
# FILE PATHS
# ============================================================
POST_QUEUE_FILE = "post_queue.json"
POSTED_HISTORY_FILE = "posted_history.json"