import requests
import json
import re
from datetime import datetime
from config import SOCIAL_API_TOKEN, SOURCE_ACCOUNTS
from time_utils import convert_to_kenya_time, format_kenya_datetime, format_kenya_time

def fetch_facebook_posts(limit=9):
    """
    Fetch recent posts from multiple sources.
    If primary has no NEW posts, automatically fetches from secondary.
    """
    all_posts = []
    used_ids = set()
    
    # Load existing IDs from queue and history to check what's already saved
    existing_ids = set()
    try:
        import json
        import os
        from config import POST_QUEUE_FILE, POSTED_HISTORY_FILE
        
        # Check queue
        if os.path.exists(POST_QUEUE_FILE):
            with open(POST_QUEUE_FILE, 'r') as f:
                queue = json.load(f)
                for item in queue:
                    existing_ids.add(item.get('id'))
        
        # Check history
        if os.path.exists(POSTED_HISTORY_FILE):
            with open(POSTED_HISTORY_FILE, 'r') as f:
                history = json.load(f)
                for item in history:
                    existing_ids.add(item.get('post_id'))
    except:
        pass
    
    # Sort sources by priority
    sorted_sources = sorted(SOURCE_ACCOUNTS, key=lambda x: x.get('priority', 999))
    
    total_new_posts = 0
    
    for idx, source in enumerate(sorted_sources):
        source_name = source.get('name')
        source_url = source.get('url')
        source_priority = source.get('priority', 999)
        
        print(f"  📡 Fetching from {source_name}...")
        
        posts = fetch_from_source(source_url, limit)
        
        if not posts:
            print(f"    📭 No posts from {source_name}")
            # If this is the last source and we still have no posts, try force fetch
            if idx == len(sorted_sources) - 1 and total_new_posts == 0:
                print(f"  🔄 No posts found anywhere, trying force fetch...")
                # Try to get ANY posts from the primary source
                posts = fetch_from_source(sorted_sources[0].get('url'), limit)
                if posts:
                    print(f"    ⚠️ Force adding {len(posts)} posts from primary source")
                    for post in posts[:limit]:
                        post['source_id'] = sorted_sources[0].get('id')
                        post['source_name'] = sorted_sources[0].get('name')
                        post['source_url'] = sorted_sources[0].get('url')
                        post['source_priority'] = sorted_sources[0].get('priority', 999)
                        post['force_added'] = True
                        all_posts.append(post)
            continue
        
        # Check how many are actually new (not in existing_ids)
        new_posts = []
        for post in posts:
            post_id = post.get('id')
            if post_id and post_id not in existing_ids and post_id not in used_ids:
                post['source_id'] = source.get('id')
                post['source_name'] = source_name
                post['source_url'] = source_url
                post['source_priority'] = source_priority
                new_posts.append(post)
                used_ids.add(post_id)
                existing_ids.add(post_id)  # Add to avoid duplicates within same fetch
        
        if new_posts:
            print(f"    ✅ Found {len(new_posts)} NEW posts from {source_name}")
            all_posts.extend(new_posts)
            total_new_posts += len(new_posts)
            
            # If we have enough new posts, stop
            if total_new_posts >= limit:
                print(f"  📊 Total {total_new_posts} NEW posts collected, stopping further fetches")
                break
        else:
            if posts:
                print(f"    ⏭️ Found {len(posts)} posts but all are already in queue/history")
                # If this is the primary source and no new posts, continue to next source
                if source_priority == 1:
                    print(f"    🔄 No new posts from primary, checking secondary source...")
                    continue
            else:
                print(f"    📭 No posts from {source_name}")
                continue
    
    # If no new posts found anywhere, try force fetch from primary
    if total_new_posts == 0 and not all_posts:
        print(f"  🔄 No new posts found, attempting force fetch from primary source...")
        primary_source = sorted_sources[0]
        posts = fetch_from_source(primary_source.get('url'), limit)
        if posts:
            print(f"    ⚠️ Force adding {len(posts)} posts from primary source")
            for post in posts[:limit]:
                post['source_id'] = primary_source.get('id')
                post['source_name'] = primary_source.get('name')
                post['source_url'] = primary_source.get('url')
                post['source_priority'] = primary_source.get('priority', 999)
                post['force_added'] = True
                all_posts.append(post)
    
    # Sort by priority and then by time (newest first)
    all_posts.sort(key=lambda x: (x.get('source_priority', 999), x.get('time', '')), reverse=False)
    
    # Limit to requested number
    return all_posts[:limit]

def fetch_from_source(page_url, limit=9):
    """
    Fetch posts from a single source URL.
    """
    url = "https://api.socialapis.io/facebook/pages/posts"
    headers = {"x-api-token": SOCIAL_API_TOKEN}
    params = {
        "link": page_url,
        "limit": limit
    }
    
    try:
        response = requests.get(url, headers=headers, params=params, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            posts_data = result.get("data", {})
            posts = posts_data.get("posts", [])
            
            if not posts:
                return []
            
            formatted_posts = []
            for post in posts:
                details = post.get("details", {})
                values = post.get("values", {})
                reactions = post.get("reactions", {})
                
                # Get text - handle None
                text = values.get("text")
                if text is None:
                    text = ""
                elif not isinstance(text, str):
                    text = str(text)
                
                # Clean text
                text = clean_text_strong(text)
                
                # Get time and convert to Kenya time
                publish_time = values.get("publish_time")
                kenya_time_str = format_time_to_kenya(publish_time)
                
                # Extract images
                image_urls = extract_image_urls(post)
                
                formatted_post = {
                    "id": details.get("post_id", "N/A"),
                    "text": text,
                    "time": kenya_time_str,
                    "time_original": publish_time,
                    "images": image_urls if image_urls else [],
                    "reactions": reactions.get("total_reaction_count", 0),
                    "comments": details.get("comments_count", 0),
                    "shares": details.get("share_count", 0),
                    "post_link": details.get("post_link", ""),
                    "fetched_at": format_kenya_datetime()
                }
                
                # Only add if it has text OR images
                if text or image_urls:
                    formatted_posts.append(formatted_post)
            
            return formatted_posts
            
        else:
            print(f"    ❌ API Error {response.status_code} for {page_url}")
            return []
            
    except Exception as e:
        print(f"    ❌ Error fetching from {page_url}: {e}")
        return []

# ============================================================
# TIME FORMATTING FUNCTION
# ============================================================

def format_time_to_kenya(time_str):
    """Convert API time string to Kenya time format"""
    if not time_str or time_str == "N/A":
        return "N/A"
    
    try:
        if 'T' in str(time_str):
            clean_time = str(time_str).replace('Z', '+00:00')
            dt = datetime.fromisoformat(clean_time)
            kenya_dt = convert_to_kenya_time(dt)
            return kenya_dt.strftime("%d/%m/%Y, %I:%M %p")
        else:
            return str(time_str)
    except Exception as e:
        return str(time_str)

# ============================================================
# TEXT CLEANING FUNCTION
# ============================================================

def clean_text_strong(text):
    """Strongly clean text by removing quotes and fixing encoding"""
    if not text:
        return text
    
    # Remove quotes
    quote_chars = ['"', "'", '“', '”', '‘', '’', '`', '´']
    while text and text[0] in quote_chars:
        text = text[1:]
    while text and text[-1] in quote_chars:
        text = text[:-1]
    
    # Fix Unicode
    try:
        if '\\u' in text:
            text = text.encode('utf-8').decode('unicode-escape')
    except:
        pass
    
    # Fix emojis
    replacements = {
        '\\u2764\\ufe0f': '❤️',
        '\\u2764': '❤️',
        '\\ufe0f': '',
        '\\u1f60d': '😍',
        '\\u1f60a': '😊',
        '\\u1f602': '😂',
        '\\u1f64f': '🙏',
        '\\u1f31f': '🌟',
        '\\u1f44d': '👍',
        '\\u1f44f': '👏',
        '\\u1f4a5': '💥',
        '\\u1f4af': '💯',
        '\\u1f499': '💙',
        '\\u1f49a': '💚',
        '\\u1f49b': '💛',
        '\\u1f49c': '💜',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    text = text.replace('"', '').replace("'", "")
    text = ' '.join(text.split())
    
    return text.strip()

# ============================================================
# IMAGE EXTRACTION - Full logic
# ============================================================

def is_valid_post_image(url):
    """Check if a URL is a real post image"""
    if not url or not isinstance(url, str):
        return False
    
    url_lower = url.lower()
    
    if 'ctp=s1080x1350' in url_lower:
        return True
    if 'ctp=s640x640' in url_lower:
        return True
    if 'ctp=s960x960' in url_lower:
        return True
    if '_nc_sid=127cfc' in url_lower:
        return True
    
    if 'fbcdn.net' in url_lower:
        if 'ctp=s80x80' in url_lower:
            return False
        if '_nc_sid=2d3e12' in url_lower:
            return False
        if 'ctp=s64x64' in url_lower:
            return False
        if '_nc_sid=e99d92' in url_lower:
            return False
        if any(ext in url_lower for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
            return True
        if 'ctp=s' in url_lower:
            return True
    
    return False

def extract_image_urls(post):
    """Extract image URLs from a post"""
    all_image_urls = []
    
    def add_url(url):
        if url and isinstance(url, str):
            if url.startswith('{"uri":"'):
                try:
                    parsed = json.loads(url)
                    url = parsed.get('uri', url)
                except:
                    pass
            if url.startswith('http'):
                if url not in all_image_urls:
                    all_image_urls.append(url)
    
    values = post.get("values", {})
    photo_image = values.get("photo_image")
    if photo_image:
        add_url(photo_image)
    
    details = post.get("details", {})
    media = details.get("media", [])
    if media and isinstance(media, list):
        for item in media:
            if isinstance(item, dict):
                for field in ['uri', 'image', 'url', 'src', 'thumbnail']:
                    if field in item and item[field]:
                        add_url(item[field])
    
    images_field = details.get("images", [])
    if images_field and isinstance(images_field, list):
        for img in images_field:
            if isinstance(img, str):
                add_url(img)
            elif isinstance(img, dict):
                for key in ['uri', 'url', 'src']:
                    if key in img and img[key]:
                        add_url(img[key])
    
    if not all_image_urls:
        post_str = json.dumps(post)
        patterns = [
            r'https://[^"]*\.fbcdn\.net[^"]*ctp=s1080x1350[^"]*',
            r'https://[^"]*\.fbcdn\.net[^"]*ctp=s640x640[^"]*',
            r'https://[^"]*\.fbcdn\.net[^"]*ctp=s960x960[^"]*',
            r'https://[^"]*\.fbcdn\.net[^"]*_nc_sid=127cfc[^"]*',
            r'https://[^"]*\.fbcdn\.net[^"]*[^"]*\.(jpg|jpeg|png|gif|webp)[^"]*',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, post_str, re.IGNORECASE)
            for url in matches:
                add_url(url)
    
    filtered_images = [url for url in all_image_urls if is_valid_post_image(url)]
    
    if len(filtered_images) == 0 and len(all_image_urls) > 0:
        for url in all_image_urls:
            if 's1080x1350' in url or 's640x640' in url:
                filtered_images.append(url)
                break
        if not filtered_images:
            filtered_images = all_image_urls[:1]
    
    return filtered_images[:5]