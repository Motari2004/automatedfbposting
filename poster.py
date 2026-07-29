import os
os.environ['PYTHONHTTPSVERIFY'] = '0'

from zernio import Zernio
from config import ZERNIO_API_KEY, FACEBOOK_PAGE_ID
import requests
from io import BytesIO

class FacebookPoster:
    def __init__(self):
        self.client = Zernio(api_key=ZERNIO_API_KEY)
        self.page_id = FACEBOOK_PAGE_ID
    
    def post_text(self, content):
        """Post text only"""
        try:
            post = self.client.posts.create(
                content=content,
                platforms=[
                    {"platform": "facebook", "accountId": self.page_id}
                ],
                publish_now=True,
            )
            return {
                "success": True,
                "post_id": post.post.field_id,
                "url": str(post.post.platforms[0].platformPostUrl),  # Convert to string
                "post": post
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def post_with_image(self, content, image_url):
        """Post with image from URL"""
        try:
            # Download image from URL
            response = requests.get(image_url, timeout=30)
            if response.status_code != 200:
                return {"success": False, "error": "Failed to download image"}
            
            # Upload image to Zernio
            image_bytes = BytesIO(response.content)
            media_result = self.client.media.upload_bytes(
                image_bytes.getvalue(),
                "image.jpg",
                mime_type=response.headers.get('content-type', 'image/jpeg')
            )
            media_url = str(media_result.files[0].url)
            
            # Create post with image
            post = self.client.posts.create(
                content=content,
                media_items=[{"url": media_url, "type": "image"}],
                platforms=[
                    {"platform": "facebook", "accountId": self.page_id}
                ],
                publish_now=True,
            )
            
            return {
                "success": True,
                "post_id": post.post.field_id,
                "url": str(post.post.platforms[0].platformPostUrl),  # Convert to string
                "post": post
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def post_with_images(self, content, image_urls):
        """Post with multiple images"""
        try:
            media_items = []
            for idx, img_url in enumerate(image_urls[:5]):  # Max 5 images
                try:
                    response = requests.get(img_url, timeout=30)
                    if response.status_code == 200:
                        image_bytes = BytesIO(response.content)
                        media_result = self.client.media.upload_bytes(
                            image_bytes.getvalue(),
                            f"image_{idx}.jpg",
                            mime_type=response.headers.get('content-type', 'image/jpeg')
                        )
                        media_url = str(media_result.files[0].url)
                        media_items.append({"url": media_url, "type": "image"})
                except Exception as e:
                    print(f"⚠️ Could not upload image {idx}: {e}")
                    continue
            
            if not media_items:
                # Fallback to text-only post
                return self.post_text(content)
            
            post = self.client.posts.create(
                content=content,
                media_items=media_items,
                platforms=[
                    {"platform": "facebook", "accountId": self.page_id}
                ],
                publish_now=True,
            )
            
            return {
                "success": True,
                "post_id": post.post.field_id,
                "url": str(post.post.platforms[0].platformPostUrl),  # Convert to string
                "post": post
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def schedule_post(self, content, scheduled_time, image_urls=None):
        """Schedule a post for later"""
        try:
            post_data = {
                "content": content,
                "platforms": [
                    {"platform": "facebook", "accountId": self.page_id}
                ],
                "scheduled_for": scheduled_time  # ISO format: "2026-07-30T10:00:00Z"
            }
            
            if image_urls:
                media_items = []
                for idx, img_url in enumerate(image_urls[:5]):
                    try:
                        response = requests.get(img_url, timeout=30)
                        if response.status_code == 200:
                            image_bytes = BytesIO(response.content)
                            media_result = self.client.media.upload_bytes(
                                image_bytes.getvalue(),
                                f"image_{idx}.jpg",
                                mime_type=response.headers.get('content-type', 'image/jpeg')
                            )
                            media_url = str(media_result.files[0].url)
                            media_items.append({"url": media_url, "type": "image"})
                    except Exception as e:
                        print(f"⚠️ Could not upload image {idx}: {e}")
                        continue
                if media_items:
                    post_data["media_items"] = media_items
            
            post = self.client.posts.create(**post_data)
            
            return {
                "success": True,
                "post_id": post.post.field_id,
                "scheduled_for": scheduled_time,
                "post": post
            }
        except Exception as e:
            return {"success": False, "error": str(e)}