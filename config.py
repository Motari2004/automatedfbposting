import os
from dotenv import load_dotenv
from datetime import datetime, timedelta
import pytz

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
# SOURCE ACCOUNTS - Multiple sources with priority
# ============================================================
SOURCE_ACCOUNTS = [
    {
        "id": "billionaire_vision",
        "name": "Billionaire Vision",
        "url": "https://www.facebook.com/profile.php?id=61590243822144",
        "category": "Motivation",
        "priority": 1  # Primary source
    },
    {
        "id": "unexpressedfeelings",
        "name": "Unexpressed Feelings",
        "url": "https://www.facebook.com/UnexpressedFeelings4U",
        "category": "Inspiration",
        "priority": 2  # Secondary source
    },
    {
        "id": "lovequotesmedia",
        "name": "Love Quotes Media",
        "url": "https://www.facebook.com/lovequotesmedia",
        "category": "Inspiration",
        "priority": 3  # Third source
    }
]

# Default to first source for backward compatibility
SOURCE_ACCOUNT = SOURCE_ACCOUNTS[0]

# ============================================================
# TIMEZONE - Kenya (GMT+3)
# ============================================================
TIMEZONE = pytz.timezone('Africa/Nairobi')
TIMEZONE_OFFSET = timedelta(hours=3)

# ============================================================
# SCHEDULE SETTINGS
# ============================================================
FETCH_INTERVAL_HOURS = 2
POST_INTERVAL_MINUTES = 15
MAX_POSTS_PER_FETCH = 9  # Per source (9 x 3 sources = up to 27 posts)
MAX_POSTS_PER_RUN = 1

# ============================================================
# FILE PATHS
# ============================================================
POST_QUEUE_FILE = "post_queue.json"
POSTED_HISTORY_FILE = "posted_history.json"