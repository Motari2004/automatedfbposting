import requests
import json
import re
from datetime import datetime
from config import SOCIAL_API_TOKEN, SOURCE_ACCOUNT

def fetch_facebook_posts(limit=9):
    """
    Fetch recent posts from the source account.
    Fetches up to 9 posts per API call.
    """
    page_url = SOURCE_ACCOUNT.get('url')
    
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
                print(f"  ⚠️ No posts found for {SOURCE_ACCOUNT.get('name')}")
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
                
                # Extract images
                image_urls = extract_image_urls(post)
                
                formatted_post = {
                    "id": details.get("post_id", "N/A"),
                    "text": text,
                    "time": values.get("publish_time", "N/A"),
                    "images": image_urls if image_urls else [],
                    "reactions": reactions.get("total_reaction_count", 0),
                    "comments": details.get("comments_count", 0),
                    "shares": details.get("share_count", 0),
                    "post_link": details.get("post_link", ""),
                    "fetched_at": datetime.now().isoformat()
                }
                
                # Only add if it has text OR images
                if text or image_urls:
                    formatted_posts.append(formatted_post)
            
            print(f"  ✅ Fetched {len(formatted_posts)} posts from {SOURCE_ACCOUNT.get('name')}")
            return formatted_posts
            
        else:
            print(f"  ❌ API Error {response.status_code} for {SOURCE_ACCOUNT.get('name')}")
            return []
            
    except Exception as e:
        print(f"  ❌ Error fetching posts: {e}")
        return []

# ============================================================
# IMAGE EXTRACTION - Full logic from your Flask app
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