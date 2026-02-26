from flask import Flask, request, jsonify
from flask_cors import CORS
import yt_dlp
import re
import os

app = Flask(__name__)
CORS(app)

PORT = 8000

def clean_input(channel):
    """Clean channel input"""
    channel = channel.strip()
    channel = channel.lstrip('@')
    channel = re.sub(r'^(https?://)?(www\.)?youtube\.com/(c/|channel/|user/)?', '', channel)
    return channel.rstrip('/')

def clean_description(desc):
    """Clean description"""
    if not desc:
        return ""
    desc = re.sub(r'\n+', ' ', desc)
    desc = re.sub(r'\s+', ' ', desc)
    return desc.strip()

@app.route('/')
def root():
    return jsonify({
        "endpoint": "/yt-info/yt?channel={username}",
        "example": "/yt-info/yt?channel=mkbhd"
    })

def get_channel_info_fast(channel_url):
    """Fast channel info extraction"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,
        'socket_timeout': 5,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
            
            if not info:
                return None
            
            channel_id = info.get('channel_id') or info.get('uploader_id')
            channel_name = info.get('channel') or info.get('uploader')
            
            if not channel_id:
                return None
            
            return {
                "channel_id": channel_id,
                "channel_name": channel_name,
                "subscribers": info.get('channel_follower_count'),
                "description": clean_description(info.get('description', ''))
            }
    except Exception as e:
        print(f"Error: {str(e)}")
        return None

def get_views_fast(channel_url):
    """Fast views calculation"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,
        'playlistend': 5,
        'socket_timeout': 5,
    }
    
    total_views = 0
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f"{channel_url}/videos", download=False)
            
            if info and 'entries' in info:
                for entry in info['entries']:
                    if entry:
                        view_count = entry.get('view_count', 0)
                        if view_count:
                            total_views += view_count
    except Exception as e:
        print(f"Views error: {str(e)}")
    
    return total_views

def search_channel(query):
    """Search for channel"""
    search_query = f"ytsearchchannel1:{query}"
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,
        'socket_timeout': 5,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_query, download=False)
            
            if not result or 'entries' not in result or not result['entries']:
                return None
            
            entry = result['entries'][0]
            if not entry:
                return None
            
            return entry.get('url') or entry.get('webpage_url')
    except Exception as e:
        print(f"Search error: {str(e)}")
        return None

@app.route('/yt-info/yt')
def get_channel_info():
    """Get YouTube channel info"""
    channel = request.args.get('channel')
    
    if not channel:
        return jsonify({"error": "Channel parameter required"}), 400
    
    try:
        clean = clean_input(channel)
        
        if clean.startswith('UC'):
            channel_url = f"https://www.youtube.com/channel/{clean}"
        else:
            channel_url = f"https://www.youtube.com/@{clean}"
        
        # Try direct
        result = get_channel_info_fast(channel_url)
        
        # Try search if failed
        search_url = None
        if not result:
            search_url = search_channel(channel)
            if search_url:
                result = get_channel_info_fast(search_url)
        
        if not result:
            return jsonify({"error": f"Channel not found: {channel}"}), 404
        
        # Get views separately
        views = get_views_fast(search_url if search_url else channel_url)
        result["total_views"] = views if views > 0 else None
        
        return jsonify({
            "success": True,
            **result
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/health')
def health():
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT, debug=False)