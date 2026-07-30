import json
import os
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import threading

from fetcher import fetch_facebook_posts
from poster import FacebookPoster
from config import (
    SOURCE_ACCOUNTS, 
    MAX_POSTS_PER_FETCH, 
    FETCH_INTERVAL_HOURS,
    POST_INTERVAL_MINUTES,
    POST_QUEUE_FILE,
    POSTED_HISTORY_FILE,
    TIMEZONE
)
from time_utils import get_kenya_time, format_kenya_datetime, format_kenya_time, format_kenya_date

class PostJob:
    """
    A self-aware post that knows when it needs to be posted.
    Each post handles its own scheduling and posting.
    """
    def __init__(self, post_data, poster, callback=None):
        self.post_data = post_data
        self.poster = poster
        self.callback = callback
        self.post_id = post_data.get('id')
        self.scheduled_time_str = post_data.get('scheduled_time')
        self.scheduled_time = None
        self.is_posted = False
        self.is_running = False
        
        # Parse scheduled time
        if self.scheduled_time_str:
            try:
                self.scheduled_time = datetime.fromisoformat(self.scheduled_time_str)
            except:
                pass
    
    def check_and_post(self):
        """Check if it's time to post and post if ready"""
        if self.is_posted:
            return False
        
        if self.is_running:
            return False
        
        # If no scheduled time, post immediately
        if not self.scheduled_time:
            self.post_now()
            return True
        
        # Check if it's time
        now = get_kenya_time()
        time_diff = (self.scheduled_time - now).total_seconds()
        
        # If scheduled time is now or in the past (within 5 seconds), post
        if time_diff <= 5:
            self.post_now()
            return True
        
        return False
    
    def post_now(self):
        """Post this job immediately"""
        if self.is_posted:
            return
        
        if self.is_running:
            return
        
        try:
            self.is_running = True
            print(f"\n  📍 Post {self.post_id[:12]}... is posting now!")
            print(f"  ⏰ Scheduled: {format_kenya_time(self.scheduled_time) if self.scheduled_time else 'Immediate'}")
            print(f"  ⏰ Current: {format_kenya_time(get_kenya_time())}")
            
            # Extract post data
            post_id = self.post_data.get('id')
            post_text = self.post_data.get('text', '')
            post_images = self.post_data.get('images', [])
            source_name = self.post_data.get('source_name', 'Unknown')
            
            # Clean text
            if post_text:
                post_text = post_text.strip()
                if post_text.startswith('"') and post_text.endswith('"'):
                    post_text = post_text[1:-1]
                if post_text.startswith("'") and post_text.endswith("'"):
                    post_text = post_text[1:-1]
                post_text = post_text.replace('"', '').replace("'", '')
            
            # NO CAPTION for image-only posts - use empty string
            if not post_text or len(post_text) < 2:
                if post_images:
                    post_text = ""  # Empty caption for image-only posts
                else:
                    post_text = "No text available"
            
            print(f"  📱 Source: {source_name}")
            if post_text and post_text.strip():
                print(f"  📝 Content: {post_text[:50]}...")
            elif post_images:
                print(f"  📝 Content: (Image only - no caption)")
            else:
                print(f"  📝 Content: No content")
            print(f"  🖼️ Images: {len(post_images)} found")
            
            # Post to Facebook
            if post_images:
                result = self.poster.post_with_images(post_text, post_images)
            else:
                result = self.poster.post_text(post_text)
            
            if result['success']:
                posted_time = format_kenya_datetime()
                print(f"  ✅ Posted! ID: {result['post_id']}")
                print(f"  🔗 URL: {result['url']}")
                print(f"  ⏰ Posted at: {posted_time}")
                self.is_posted = True
                
                # Callback to remove from queue
                if self.callback:
                    self.callback(self.post_id, result)
                
                return True
            else:
                error_msg = result.get('error', 'Unknown error')
                print(f"  ❌ Error at {format_kenya_time()}: {error_msg}")
                return False
                
        except Exception as e:
            print(f"  ❌ Exception posting {self.post_id}: {e}")
            return False
        finally:
            self.is_running = False
    
    def get_scheduled_time(self):
        """Get scheduled time as datetime"""
        return self.scheduled_time
    
    def get_scheduled_time_str(self):
        """Get scheduled time as string"""
        return self.scheduled_time_str if self.scheduled_time_str else "Immediate"
    
    def is_ready(self):
        """Check if this post is ready to be posted"""
        if self.is_posted:
            return False
        
        if not self.scheduled_time:
            return True
        
        now = get_kenya_time()
        return (self.scheduled_time - now).total_seconds() <= 5


class AutoPoster:
    def __init__(self):
        self.scheduler = BackgroundScheduler(timezone=TIMEZONE)
        self.poster = FacebookPoster()
        self.post_queue = self.load_queue()
        self.posted_history = self.load_posted_history()
        self.post_jobs = {}  # Map post_id -> PostJob
        self.running = False
        self.initialized = False
        self.last_check = None
        self.last_fetch_time = None  # Track when last fetch ran
        self.next_fetch_time = None  # Track when next fetch will run
    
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
        """Save posted history with Kenya time"""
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
    
    def calculate_next_fetch_time(self):
        """Calculate when the next fetch will run"""
        from config import FETCH_INTERVAL_HOURS
        
        now = get_kenya_time()
        
        # If we have a last fetch time, calculate next
        if self.last_fetch_time:
            next_time = self.last_fetch_time + timedelta(hours=FETCH_INTERVAL_HOURS)
            # If next time is in the past, set to now + interval
            if next_time <= now:
                next_time = now + timedelta(hours=FETCH_INTERVAL_HOURS)
            return next_time
        
        # If no last fetch, set to now + interval
        return now + timedelta(hours=FETCH_INTERVAL_HOURS)
    
    def calculate_next_post_time(self):
        """Calculate when the next post should be published"""
        from config import POST_INTERVAL_MINUTES
        
        now = get_kenya_time()
        interval = POST_INTERVAL_MINUTES
        current_minutes = now.minute
        current_seconds = now.second
        
        if interval == 1:
            next_time = now + timedelta(minutes=1)
            next_time = next_time.replace(second=0, microsecond=0)
            return next_time
        
        minutes_to_add = (interval - (current_minutes % interval)) % interval
        
        if minutes_to_add == 0:
            if current_seconds == 0:
                minutes_to_add = interval
            else:
                minutes_to_add = interval
        
        next_time = now + timedelta(minutes=minutes_to_add)
        next_time = next_time.replace(second=0, microsecond=0)
        
        if next_time <= now:
            next_time = now + timedelta(minutes=interval)
            next_time = next_time.replace(second=0, microsecond=0)
        
        return next_time
    
    def add_to_queue(self, posts):
        """Add new posts to the queue with source info"""
        from config import POST_INTERVAL_MINUTES
        
        existing_ids = set()
        for item in self.post_queue:
            existing_ids.add(item.get('id'))
        
        for item in self.posted_history:
            existing_ids.add(item.get('post_id'))
        
        new_posts = []
        base_time = self.calculate_next_post_time()
        
        for idx, post in enumerate(posts):
            post_id = post.get('id')
            if post_id and post_id not in existing_ids:
                scheduled_time = base_time + timedelta(minutes=idx * POST_INTERVAL_MINUTES)
                
                post['scheduled_time'] = scheduled_time.isoformat()
                post['scheduled_time_kenya'] = format_kenya_datetime(scheduled_time)
                post['position'] = len(self.post_queue) + len(new_posts) + 1
                post['fetched_at_kenya'] = format_kenya_datetime()
                
                new_posts.append(post)
                existing_ids.add(post_id)
        
        if new_posts:
            self.post_queue.extend(new_posts)
            self.save_queue()
            
            print(f"  📥 Added {len(new_posts)} new posts to queue")
            print(f"  📤 Post interval: {POST_INTERVAL_MINUTES} minute(s)")
            
            # Show first 5 posts
            for i, post in enumerate(new_posts[:5]):
                source = post.get('source_name', 'Unknown')
                print(f"    📍 Post {i+1}: {source} - Scheduled for {post.get('scheduled_time_kenya')}")
            if len(new_posts) > 5:
                print(f"    ... and {len(new_posts) - 5} more")
            print(f"  📊 Total in queue: {len(self.post_queue)}")
            
            # Create PostJob objects for new posts
            self.create_post_jobs(new_posts)
        else:
            print(f"  📭 No new posts to add to queue")
        
        return new_posts
    
    def create_post_jobs(self, posts):
        """Create PostJob objects for posts"""
        for post in posts:
            post_id = post.get('id')
            if post_id and post_id not in self.post_jobs:
                job = PostJob(post, self.poster, self.on_post_completed)
                self.post_jobs[post_id] = job
                scheduled_time = job.get_scheduled_time_str()
                print(f"  🎯 Post {post_id[:12]}... scheduled at {scheduled_time}")
    
    def on_post_completed(self, post_id, result):
        """Callback when a post is completed"""
        print(f"  📦 Post {post_id[:12]}... completed!")
        
        # Remove from queue
        self.post_queue = [p for p in self.post_queue if p.get('id') != post_id]
        self.save_queue()
        
        # Remove from jobs
        if post_id in self.post_jobs:
            del self.post_jobs[post_id]
        
        # Update history
        history_entry = {
            "post_id": post_id,
            "source_name": result.get('source_name', 'Unknown'),
            "posted_at": datetime.now(TIMEZONE).isoformat(),
            "posted_at_kenya": format_kenya_datetime(),
            "post_url": str(result.get('url', '')),
            "content": result.get('content', '')
        }
        self.posted_history.append(history_entry)
        self.save_posted_history()
    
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
                self.update_positions()
                self.save_queue()
                if post_id in self.post_jobs:
                    del self.post_jobs[post_id]
                return removed
        return None
    
    def update_positions(self):
        """Update positions and scheduled times of all posts in queue"""
        from config import POST_INTERVAL_MINUTES
        
        if not self.post_queue:
            return
        
        base_time = self.calculate_next_post_time()
        for i, post in enumerate(self.post_queue):
            post['position'] = i + 1
            scheduled_time = base_time + timedelta(minutes=i * POST_INTERVAL_MINUTES)
            post['scheduled_time'] = scheduled_time.isoformat()
            post['scheduled_time_kenya'] = format_kenya_datetime(scheduled_time)
        
        self.save_queue()
    
    def clear_queue(self):
        """Clear all posts from the queue"""
        self.post_queue = []
        self.post_jobs = {}
        self.save_queue()
    
    def get_queue_size(self):
        """Get the number of posts in the queue"""
        return len(self.post_queue)
    
    # ============================================================
    # FETCH FUNCTIONS
    # ============================================================
    
    def fetch_new_posts(self):
        """Fetch new posts from all sources ONLY if queue is low"""
        from config import MAX_POSTS_PER_FETCH, SOURCE_ACCOUNTS, FETCH_INTERVAL_HOURS
        
        # Update fetch times
        self.last_fetch_time = get_kenya_time()
        self.next_fetch_time = self.last_fetch_time + timedelta(hours=FETCH_INTERVAL_HOURS)
        
        queue_size = len(self.post_queue)
        
        # Only fetch if queue has fewer than 5 posts
        if queue_size >= 5:
            print(f"\n📊 Queue has {queue_size} posts waiting (threshold: 5)")
            print(f"⏸️ Skipping fetch - enough posts in queue")
            print(f"⏰ Next fetch at: {format_kenya_datetime(self.next_fetch_time)}")
            return 0
        
        # Queue is low, fetch new posts
        kenya_time = format_kenya_datetime()
        print(f"\n📡 Fetching new posts from all sources...")
        print(f"⏰ Kenya Time: {kenya_time}")
        print(f"📊 Current queue size: {queue_size} posts (below threshold)")
        
        for source in SOURCE_ACCOUNTS:
            print(f"  📋 Source: {source.get('name')} (Priority {source.get('priority', 999)})")
        
        posts = fetch_facebook_posts(MAX_POSTS_PER_FETCH)
        if not posts:
            print(f"  📭 No posts fetched at {format_kenya_time()}")
            return 0
        
        new_posts = self.add_to_queue(posts)
        print(f"  ✅ Fetch completed at {format_kenya_time()}")
        print(f"  📊 New queue size: {len(self.post_queue)} posts")
        print(f"  ⏰ Next fetch at: {format_kenya_datetime(self.next_fetch_time)}")
        return len(new_posts)
    
    # ============================================================
    # POST FUNCTIONS
    # ============================================================
    
    def check_all_posts(self):
        """Check all PostJob objects and post if ready"""
        if not self.running:
            return
        
        if not self.post_jobs:
            if self.post_queue:
                self.create_post_jobs(self.post_queue)
            return
        
        posted_count = 0
        for post_id, job in list(self.post_jobs.items()):
            if job.is_posted:
                continue
            
            if job.check_and_post():
                posted_count += 1
        
        if posted_count > 0:
            self.update_positions()
            self.save_queue()
    
    def post_single(self, post):
        """Post a single post from the queue (manual)"""
        post_id = post.get('id')
        
        # Create a job and post immediately
        job = PostJob(post, self.poster, self.on_post_completed)
        job.post_now()
        
        # If posted, remove from queue
        if job.is_posted:
            self.post_queue = [p for p in self.post_queue if p.get('id') != post_id]
            self.save_queue()
            self.update_positions()
            return True
        
        return False
    
    def post_specific_from_queue(self, post_id):
        """Post a specific post from the queue by ID (forced)"""
        index, post = self.get_post_by_id(post_id)
        if not post:
            return False, {"error": "Post not found in queue"}
        
        # Create job and post immediately
        job = PostJob(post, self.poster, self.on_post_completed)
        job.post_now()
        
        if job.is_posted:
            self.post_queue.pop(index)
            self.save_queue()
            self.update_positions()
            return True, {"url": job.post_data.get('post_link', '')}
        else:
            return False, {"error": "Failed to post"}
    
    # ============================================================
    # SCHEDULER CONTROL
    # ============================================================
    
    def initialize(self):
        """Initialize the scheduler without starting it"""
        from config import POST_INTERVAL_MINUTES, FETCH_INTERVAL_HOURS
        
        if not self.initialized:
            # Fetch every 2 hours
            self.scheduler.add_job(
                self.fetch_new_posts,
                trigger=IntervalTrigger(hours=FETCH_INTERVAL_HOURS),
                id='fetch_job',
                replace_existing=True
            )
            
            # Check posts every 30 seconds as a safety net
            self.scheduler.add_job(
                self.check_all_posts,
                trigger=IntervalTrigger(seconds=30),
                id='check_job',
                replace_existing=True
            )
            
            self.initialized = True
            self.scheduler.start()
            
            # Calculate next fetch time
            self.next_fetch_time = self.calculate_next_fetch_time()
            
            kenya_time = format_kenya_datetime()
            print(f"\n{'='*60}")
            print(f"✅ Scheduler initialized but NOT started")
            print(f"📋 Sources:")
            for source in SOURCE_ACCOUNTS:
                print(f"    📱 {source.get('name')} (Priority {source.get('priority', 999)})")
            print(f"📡 Fetch: Every {FETCH_INTERVAL_HOURS} hours (smart - only if queue < 5)")
            print(f"📤 Post Interval: Every {POST_INTERVAL_MINUTES} minute(s)")
            print(f"📤 Each PostJob handles its own timing (30s safety check)")
            print(f"⏰ Next fetch at: {format_kenya_datetime(self.next_fetch_time)}")
            
            if self.post_queue:
                print(f"📊 Queue: {len(self.post_queue)} posts waiting")
                print(f"📅 Next posts scheduled:")
                for i, post in enumerate(self.post_queue[:5]):
                    scheduled = post.get('scheduled_time_kenya', 'Unknown')
                    source = post.get('source_name', 'Unknown')
                    print(f"    {i+1}. {source} - {scheduled}")
                if len(self.post_queue) > 5:
                    print(f"    ... and {len(self.post_queue) - 5} more")
                
                # Create jobs for existing posts
                self.create_post_jobs(self.post_queue)
            else:
                print(f"📊 Queue: Empty")
            
            print(f"⏰ Kenya Time: {kenya_time}")
            print(f"🌍 Timezone: EAT (GMT+3)")
            print(f"🟡 Use 'Start' button to begin auto-posting")
            print(f"{'='*60}\n")
    
    def start(self):
        """Start the auto-poster"""
        from config import POST_INTERVAL_MINUTES, FETCH_INTERVAL_HOURS
        
        if not self.initialized:
            self.initialize()
        
        if not self.running:
            self.running = True
            kenya_time = format_kenya_datetime()
            print(f"\n{'='*60}")
            print(f"✅ Auto-poster STARTED at {kenya_time}!")
            print(f"📤 Post Interval: Every {POST_INTERVAL_MINUTES} minute(s)")
            print(f"📤 Each PostJob handles its own timing")
            print(f"⏰ Posts will go out at their scheduled times")
            print(f"⏰ Next fetch at: {format_kenya_datetime(self.next_fetch_time)}")
            
            self.update_positions()
            
            print(f"{'='*60}\n")
            
            if not self.post_queue:
                self.fetch_new_posts()
            else:
                # Recreate jobs for existing posts
                self.create_post_jobs(self.post_queue)
            
            # Check immediately for any posts due now
            self.check_all_posts()
            
        else:
            print(f"⚠️ Auto-poster is already running at {format_kenya_time()}")
    
    def stop(self):
        """Stop the auto-poster"""
        if self.running:
            self.running = False
            kenya_time = format_kenya_datetime()
            print(f"\n{'='*60}")
            print(f"🛑 Auto-poster STOPPED at {kenya_time}")
            print(f"⏸️ Auto-posting is paused")
            print(f"{'='*60}\n")
        else:
            print(f"⚠️ Auto-poster is already stopped at {format_kenya_time()}")
    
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
        print(f"\n🔄 Manual fetch triggered at {format_kenya_time()}")
        count = self.fetch_new_posts()
        self.trigger_mode = False
        print(f"✅ Manual fetch completed at {format_kenya_time()}")
        return count
    
    def trigger_post(self):
        """Manually trigger a post"""
        self.trigger_mode = True
        if not self.running:
            print(f"  ⏸️ Auto-poster is stopped at {format_kenya_time()}. Start it first or use 'Post Now' button.")
            self.trigger_mode = False
            return
        
        # Force check all posts
        self.check_all_posts()
        self.trigger_mode = False
    
    def trigger_post_force(self):
        """Force post from queue even if stopped (bypasses schedule)"""
        self.trigger_mode = True
        print(f"\n🔄 Manual post forced at {format_kenya_time()}")
        
        if not self.post_queue:
            print(f"  📭 Queue is empty")
            self.trigger_mode = False
            return
        
        # Get first post
        post = self.post_queue[0] if self.post_queue else None
        if post:
            print(f"  ⚡ Forcing post now (bypassing schedule)")
            success = self.post_single(post)
            if success:
                self.update_positions()
                self.save_queue()
        
        self.trigger_mode = False
        print(f"✅ Manual post completed at {format_kenya_time()}")
    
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
        """Get current status with Kenya time and fetch schedule"""
        from config import POST_INTERVAL_MINUTES, FETCH_INTERVAL_HOURS
        
        kenya_time = format_kenya_datetime()
        
        # Calculate next fetch time if not set
        if not self.next_fetch_time:
            self.next_fetch_time = self.calculate_next_fetch_time()
        
        # If next fetch is in the past, recalculate
        now = get_kenya_time()
        if self.next_fetch_time and self.next_fetch_time <= now:
            self.next_fetch_time = self.calculate_next_fetch_time()
        
        next_post = None
        if self.post_queue and self.post_queue[0]:
            next_post = {
                "position": 1,
                "scheduled_time": self.post_queue[0].get('scheduled_time_kenya', 'Unknown'),
                "source": self.post_queue[0].get('source_name', 'Unknown')
            }
        
        return {
            "running": self.running,
            "initialized": self.initialized,
            "sources": SOURCE_ACCOUNTS,
            "queue_size": len(self.post_queue),
            "posts_posted": len(self.posted_history),
            "last_check": kenya_time,
            "kenya_time": kenya_time,
            "timezone": "EAT (GMT+3)",
            "fetch_interval_hours": FETCH_INTERVAL_HOURS,
            "post_interval_minutes": POST_INTERVAL_MINUTES,
            "max_posts_per_fetch": MAX_POSTS_PER_FETCH,
            "next_post": next_post,
            "last_fetch_time": format_kenya_datetime(self.last_fetch_time) if self.last_fetch_time else "Never",
            "next_fetch_time": format_kenya_datetime(self.next_fetch_time) if self.next_fetch_time else "Calculating..."
        }
    
    def get_queue(self):
        """Get the full queue with scheduled times"""
        self.update_positions()
        
        queue_with_info = []
        for i, post in enumerate(self.post_queue):
            post_copy = post.copy()
            post_copy['position'] = i + 1
            if 'scheduled_time_kenya' not in post_copy:
                base_time = self.calculate_next_post_time()
                scheduled_time = base_time + timedelta(minutes=i * POST_INTERVAL_MINUTES)
                post_copy['scheduled_time_kenya'] = format_kenya_datetime(scheduled_time)
            queue_with_info.append(post_copy)
        
        return queue_with_info
    
    def get_history(self, limit=50):
        """Get posted history with Kenya time"""
        return self.posted_history[-limit:] if self.posted_history else []
    
    def get_queue_preview(self, limit=20):
        """Get preview of queue items with scheduled times"""
        queue_with_info = self.get_queue()
        return queue_with_info[:limit] if queue_with_info else []

# Create global instance
auto_poster = AutoPoster()