import json
import os
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from fetcher import fetch_facebook_posts
from poster import FacebookPoster
from config import (
    SOURCE_ACCOUNT, 
    MAX_POSTS_PER_FETCH, 
    FETCH_INTERVAL_HOURS,
    POST_INTERVAL_MINUTES,
    POST_QUEUE_FILE,
    POSTED_HISTORY_FILE
)

class AutoPoster:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.poster = FacebookPoster()
        self.post_queue = self.load_queue()
        self.posted_history = self.load_posted_history()
        self.running = False
        self.trigger_mode = False
        self.initialized = False
    
    # ============================================================
    # FILE MANAGEMENT
    # ============================================================
    
    def load_queue(self):
        """Load the post queue from file"""
        if os.path.exists(POST_QUEUE_FILE):
            try:
                with open(POST_QUEUE_FILE, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def save_queue(self):
        """Save the post queue to file"""
        with open(POST_QUEUE_FILE, 'w') as f:
            json.dump(self.post_queue, f, indent=2)
    
    def load_posted_history(self):
        """Load posted history"""
        if os.path.exists(POSTED_HISTORY_FILE):
            try:
                with open(POSTED_HISTORY_FILE, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def save_posted_history(self):
        """Save posted history"""
        clean_history = []
        for item in self.posted_history:
            clean_item = {}
            for key, value in item.items():
                if isinstance(value, (str, int, float, bool, list, dict, type(None))):
                    clean_item[key] = value
                else:
                    clean_item[key] = str(value)
            clean_history.append(clean_item)
        
        with open(POSTED_HISTORY_FILE, 'w') as f:
            json.dump(clean_history, f, indent=2)
    
    # ============================================================
    # QUEUE MANAGEMENT
    # ============================================================
    
    def add_to_queue(self, posts):
        """Add new posts to the queue (avoid duplicates)"""
        existing_ids = set()
        for item in self.post_queue:
            existing_ids.add(item.get('id'))
        
        for item in self.posted_history:
            existing_ids.add(item.get('post_id'))
        
        new_posts = []
        for post in posts:
            post_id = post.get('id')
            if post_id and post_id not in existing_ids:
                new_posts.append(post)
                existing_ids.add(post_id)
        
        if new_posts:
            self.post_queue.extend(new_posts)
            self.save_queue()
            print(f"  📥 Added {len(new_posts)} new posts to queue (Total: {len(self.post_queue)})")
        else:
            print(f"  📭 No new posts to add to queue")
        
        return new_posts
    
    def get_next_post(self):
        """Get the next post from the queue"""
        if not self.post_queue:
            return None
        return self.post_queue.pop(0)
    
    def get_post_by_id(self, post_id):
        """Get a post by ID from the queue"""
        for i, post in enumerate(self.post_queue):
            if post.get('id') == post_id:
                return i, post
        return None, None
    
    def remove_post_from_queue(self, post_id):
        """Remove a specific post from the queue"""
        for i, post in enumerate(self.post_queue):
            if post.get('id') == post_id:
                removed = self.post_queue.pop(i)
                self.save_queue()
                return removed
        return None
    
    def clear_queue(self):
        """Clear all posts from the queue"""
        self.post_queue = []
        self.save_queue()
    
    def get_queue_size(self):
        """Get the number of posts in the queue"""
        return len(self.post_queue)
    
    # ============================================================
    # FETCH FUNCTIONS
    # ============================================================
    
    def fetch_new_posts(self):
        """Fetch new posts from Facebook and add to queue"""
        print(f"\n📡 Fetching new posts from {SOURCE_ACCOUNT.get('name')}...")
        
        posts = fetch_facebook_posts(MAX_POSTS_PER_FETCH)
        if not posts:
            print(f"  📭 No posts fetched")
            return 0
        
        new_posts = self.add_to_queue(posts)
        return len(new_posts)
    
    # ============================================================
    # POST FUNCTIONS
    # ============================================================
    
    def post_single(self, post):
        """Post a single post from the queue"""
        post_id = post.get('id')
        post_text = post.get('text', '')
        post_images = post.get('images', [])
        
        if not post_text or len(post_text) < 2:
            if post_images:
                post_text = "📷"
            else:
                post_text = "No text available"
        
        print(f"  📝 Posting: {post_text[:50] if post_text else 'Image post'}...")
        print(f"  🖼️ Images: {len(post_images)} found")
        
        try:
            if post_images:
                result = self.poster.post_with_images(post_text, post_images)
            else:
                result = self.poster.post_text(post_text)
            
            if result['success']:
                print(f"  ✅ Posted! ID: {result['post_id']}")
                print(f"  🔗 URL: {result['url']}")
                
                history_entry = {
                    "post_id": post_id,
                    "posted_at": datetime.now().isoformat(),
                    "post_url": str(result['url']),
                    "content": (post_text[:100] if post_text else "Image post")
                }
                self.posted_history.append(history_entry)
                self.save_posted_history()
                return True, result
            else:
                error_msg = result.get('error', 'Unknown error')
                print(f"  ❌ Error: {error_msg}")
                return False, result
                
        except Exception as e:
            print(f"  ❌ Exception: {e}")
            return False, {"error": str(e)}
    
    def post_from_queue(self):
        """Post one item from the queue"""
        if not self.running:
            print(f"  ⏸️ Auto-poster is stopped. Start it to post automatically.")
            return
        
        post = self.get_next_post()
        if not post:
            print(f"  📭 Queue is empty, nothing to post")
            return
        
        print(f"  📊 Queue remaining before post: {len(self.post_queue) + 1}")
        
        success, result = self.post_single(post)
        
        if not success:
            error_msg = result.get('error', 'Unknown error')
            if 'duplicate' in error_msg.lower() or 'already' in error_msg.lower():
                print(f"  ⏭️ Already posted recently, moving to next")
            else:
                print(f"  🔄 Re-adding to queue for retry")
                self.post_queue.insert(0, post)
                self.save_queue()
        
        self.save_queue()
    
    def post_specific_from_queue(self, post_id):
        """Post a specific post from the queue by ID"""
        index, post = self.get_post_by_id(post_id)
        if not post:
            return False, {"error": "Post not found in queue"}
        
        self.post_queue.pop(index)
        self.save_queue()
        
        success, result = self.post_single(post)
        
        if not success and 'duplicate' not in str(result.get('error', '')).lower():
            self.post_queue.insert(0, post)
            self.save_queue()
        
        return success, result
    
    # ============================================================
    # MANUAL POST
    # ============================================================
    
    def manual_post(self, content, image_url=None):
        """Create and post manual content immediately"""
        manual_post = {
            "id": f"manual_{int(datetime.now().timestamp())}",
            "text": content,
            "images": [image_url] if image_url else [],
            "time": datetime.now().isoformat(),
            "manual": True
        }
        
        success, result = self.post_single(manual_post)
        
        if success:
            return {"success": True, "message": "Post published!", "url": result['url']}
        else:
            return {"success": False, "error": result.get('error', 'Post failed')}
    
    # ============================================================
    # SCHEDULER CONTROL
    # ============================================================
    
    def initialize(self):
        """Initialize the scheduler without starting it"""
        if not self.initialized:
            self.scheduler.add_job(
                self.fetch_new_posts,
                trigger=IntervalTrigger(hours=FETCH_INTERVAL_HOURS),
                id='fetch_job',
                replace_existing=True
            )
            
            self.scheduler.add_job(
                self.post_from_queue,
                trigger=IntervalTrigger(minutes=POST_INTERVAL_MINUTES),
                id='post_job',
                replace_existing=True
            )
            
            self.initialized = True
            self.scheduler.start()
            print(f"✅ Scheduler initialized but NOT started")
            print(f"📋 Source: {SOURCE_ACCOUNT.get('name')}")
            print(f"📡 Fetch: Every {FETCH_INTERVAL_HOURS} hours ({MAX_POSTS_PER_FETCH} posts each)")
            print(f"📤 Post: Every {POST_INTERVAL_MINUTES} minutes (1 post each)")
            print(f"📊 Queue: {len(self.post_queue)} posts waiting")
            print(f"🟡 Use 'Start' button to begin auto-posting")
    
    def start(self):
        """Start the auto-poster"""
        if not self.initialized:
            self.initialize()
        
        if not self.running:
            self.running = True
            print(f"✅ Auto-poster STARTED!")
            print(f"📤 Auto-posting is now active")
            
            if not self.post_queue:
                self.fetch_new_posts()
            
            if self.post_queue:
                self.post_from_queue()
        else:
            print(f"⚠️ Auto-poster is already running")
    
    def stop(self):
        """Stop the auto-poster"""
        if self.running:
            self.running = False
            print(f"🛑 Auto-poster STOPPED")
            print(f"⏸️ Auto-posting is paused")
        else:
            print(f"⚠️ Auto-poster is already stopped")
    
    def toggle(self):
        """Toggle the auto-poster on/off"""
        if self.running:
            self.stop()
        else:
            self.start()
        return self.running
    
    # ============================================================
    # MANUAL TRIGGERS
    # ============================================================
    
    def trigger_fetch(self):
        """Manually trigger a fetch"""
        self.trigger_mode = True
        count = self.fetch_new_posts()
        self.trigger_mode = False
        return count
    
    def trigger_post(self):
        """Manually trigger a post (respects running state)"""
        self.trigger_mode = True
        if not self.running:
            print(f"  ⏸️ Auto-poster is stopped. Start it first or use 'Post Now' button.")
            self.trigger_mode = False
            return
        self.post_from_queue()
        self.trigger_mode = False
    
    def trigger_post_force(self):
        """Force post from queue even if stopped"""
        self.trigger_mode = True
        old_state = self.running
        self.running = True
        self.post_from_queue()
        self.running = old_state
        self.trigger_mode = False
    
    def trigger_post_specific(self, post_id):
        """Manually trigger a specific post"""
        self.trigger_mode = True
        success, result = self.post_specific_from_queue(post_id)
        self.trigger_mode = False
        return success, result
    
    # ============================================================
    # STATUS & INFO
    # ============================================================
    
    def get_status(self):
        """Get current status"""
        return {
            "running": self.running,
            "initialized": self.initialized,
            "source": SOURCE_ACCOUNT.get('name'),
            "source_url": SOURCE_ACCOUNT.get('url'),
            "queue_size": len(self.post_queue),
            "posts_posted": len(self.posted_history),
            "last_check": datetime.now().isoformat(),
            "fetch_interval_hours": FETCH_INTERVAL_HOURS,
            "post_interval_minutes": POST_INTERVAL_MINUTES,
            "max_posts_per_fetch": MAX_POSTS_PER_FETCH
        }
    
    def get_queue(self):
        """Get the full queue"""
        return self.post_queue
    
    def get_history(self, limit=50):
        """Get posted history"""
        return self.posted_history[-limit:] if self.posted_history else []
    
    def get_queue_preview(self, limit=20):
        """Get preview of queue items"""
        return self.post_queue[:limit] if self.post_queue else []

# Create global instance
auto_poster = AutoPoster()