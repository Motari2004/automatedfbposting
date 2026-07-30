from datetime import datetime
import pytz
from config import TIMEZONE

def get_kenya_time():
    """Get current time in Kenya (GMT+3)"""
    return datetime.now(TIMEZONE)

def format_kenya_time(dt=None):
    """Format datetime in Kenya time with 12-hour format"""
    if dt is None:
        dt = get_kenya_time()
    elif dt.tzinfo is None:
        # If naive datetime, assume UTC and convert
        dt = pytz.UTC.localize(dt).astimezone(TIMEZONE)
    else:
        dt = dt.astimezone(TIMEZONE)
    
    return dt.strftime("%I:%M %p")

def format_kenya_date(dt=None):
    """Format date in Kenya time"""
    if dt is None:
        dt = get_kenya_time()
    elif dt.tzinfo is None:
        dt = pytz.UTC.localize(dt).astimezone(TIMEZONE)
    else:
        dt = dt.astimezone(TIMEZONE)
    
    return dt.strftime("%B %d, %Y")

def format_kenya_datetime(dt=None):
    """Format full datetime in Kenya time"""
    if dt is None:
        dt = get_kenya_time()
    elif dt.tzinfo is None:
        dt = pytz.UTC.localize(dt).astimezone(TIMEZONE)
    else:
        dt = dt.astimezone(TIMEZONE)
    
    return dt.strftime("%I:%M %p - %B %d, %Y")

def convert_to_kenya_time(dt):
    """Convert any datetime to Kenya time"""
    if dt is None:
        return get_kenya_time()
    
    if dt.tzinfo is None:
        # Assume UTC if naive
        dt = pytz.UTC.localize(dt)
    
    return dt.astimezone(TIMEZONE)

def get_kenya_timezone_display():
    """Get timezone display string"""
    now = get_kenya_time()
    return now.strftime("%Z")

# For use in templates and logs
KENYA_TIMEZONE_NAME = "EAT"
KENYA_TIMEZONE_OFFSET = "GMT+3"