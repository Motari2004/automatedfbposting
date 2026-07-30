from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from scheduler import auto_poster
from config import SOURCE_ACCOUNTS
import json
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Facebook Auto-Poster - Admin Control</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', Arial, sans-serif; background: #f0f2f5; padding: 20px; min-height: 100vh; }
        .container { max-width: 1200px; margin: 0 auto; }
        
        .header { 
            background: linear-gradient(135deg, #1877f2, #0d65d9); 
            color: white; 
            padding: 25px 30px; 
            border-radius: 12px; 
            margin-bottom: 25px; 
        }
        .header h1 { margin: 0; font-size: 28px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
        .header p { margin: 8px 0 0; opacity: 0.9; font-size: 14px; }
        .header .status-badge { 
            display: inline-block; 
            padding: 4px 15px; 
            border-radius: 20px; 
            font-size: 14px; 
            font-weight: 600;
            margin-left: 10px;
        }
        .status-running { background: #28a745; color: white; }
        .status-stopped { background: #dc3545; color: white; }
        .status-paused { background: #ffc107; color: #212529; }
        
        .card { 
            background: white; 
            padding: 20px 25px; 
            border-radius: 12px; 
            margin-bottom: 20px; 
            box-shadow: 0 2px 8px rgba(0,0,0,0.08); 
        }
        .card h2 { 
            margin: 0 0 15px 0; 
            color: #1a1a2e; 
            font-size: 18px; 
            border-bottom: 2px solid #f0f2f5; 
            padding-bottom: 12px; 
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
        }
        .card h2 .badge {
            font-size: 12px;
            background: #1877f2;
            color: white;
            padding: 2px 12px;
            border-radius: 12px;
            font-weight: normal;
        }
        
        .stats-grid { 
            display: grid; 
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); 
            gap: 15px; 
            margin: 10px 0 5px; 
        }
        .stat-box { 
            background: #f8f9fa; 
            padding: 15px; 
            border-radius: 8px; 
            text-align: center; 
            border: 1px solid #e9ecef;
            transition: all 0.2s;
        }
        .stat-box:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
        .stat-box .number { font-size: 28px; font-weight: bold; color: #1877f2; }
        .stat-box .label { font-size: 12px; color: #666; margin-top: 4px; }
        .stat-box .icon { font-size: 20px; display: block; margin-bottom: 5px; }
        
        .controls-row { 
            display: flex; 
            flex-wrap: wrap; 
            gap: 10px; 
            margin: 10px 0 0; 
        }
        .controls-row .btn { 
            flex: 1; 
            min-width: 100px; 
            text-align: center; 
            padding: 10px 20px; 
        }
        
        .btn { 
            padding: 9px 20px; 
            border: none; 
            border-radius: 6px; 
            cursor: pointer; 
            font-weight: 600; 
            font-size: 14px; 
            transition: all 0.2s; 
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
        }
        .btn:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; box-shadow: none; }
        .btn-primary { background: #1877f2; color: white; }
        .btn-success { background: #28a745; color: white; }
        .btn-danger { background: #dc3545; color: white; }
        .btn-warning { background: #ffc107; color: #212529; }
        .btn-info { background: #17a2b8; color: white; }
        .btn-secondary { background: #6c757d; color: white; }
        .btn-sm { padding: 5px 12px; font-size: 12px; }
        
        .queue-container { max-height: 400px; overflow-y: auto; }
        .queue-item { 
            display: flex; 
            justify-content: space-between; 
            align-items: center; 
            padding: 12px 15px; 
            border-bottom: 1px solid #f0f2f5; 
            transition: background 0.2s;
        }
        .queue-item:hover { background: #f8f9fa; }
        .queue-item:last-child { border-bottom: none; }
        .queue-item .content { flex: 1; margin-right: 15px; min-width: 0; }
        .queue-item .content .text { 
            font-size: 14px; 
            word-break: break-word;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        .queue-item .content .meta { 
            font-size: 11px; 
            color: #888; 
            margin-top: 3px; 
        }
        .queue-item .content .images-preview { 
            display: flex; 
            gap: 4px; 
            margin-top: 4px; 
            flex-wrap: wrap;
        }
        .queue-item .content .images-preview img { 
            width: 30px; 
            height: 30px; 
            object-fit: cover; 
            border-radius: 4px; 
            border: 1px solid #ddd;
        }
        .queue-item .actions { display: flex; gap: 5px; flex-shrink: 0; flex-wrap: wrap; }
        .queue-empty { 
            text-align: center; 
            color: #888; 
            padding: 40px 20px; 
        }
        .queue-empty .big-icon { font-size: 48px; display: block; margin-bottom: 10px; }
        
        .history-item {
            padding: 10px 15px;
            border-bottom: 1px solid #f0f2f5;
            font-size: 13px;
        }
        .history-item:last-child { border-bottom: none; }
        .history-item .h-content { color: #333; }
        .history-item .h-meta { color: #888; font-size: 11px; margin-top: 3px; }
        .history-item .h-link { color: #1877f2; text-decoration: none; }
        .history-item .h-link:hover { text-decoration: underline; }
        
        .modal { 
            display: none; 
            position: fixed; 
            top: 0; left: 0; right: 0; bottom: 0; 
            background: rgba(0,0,0,0.5); 
            z-index: 1000; 
            justify-content: center; 
            align-items: center; 
        }
        .modal.active { display: flex; }
        .modal-content { 
            background: white; 
            padding: 30px; 
            border-radius: 12px; 
            max-width: 600px; 
            width: 90%; 
            max-height: 80vh; 
            overflow-y: auto; 
            animation: slideIn 0.3s ease;
        }
        @keyframes slideIn {
            from { transform: translateY(-20px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }
        .modal-content h3 { margin-bottom: 15px; color: #1a1a2e; }
        .modal-content label { font-weight: 600; display: block; margin: 10px 0 5px; }
        .modal-content textarea { 
            width: 100%; 
            min-height: 100px; 
            padding: 10px; 
            border: 1px solid #ddd; 
            border-radius: 6px; 
            font-family: inherit;
            font-size: 14px;
            resize: vertical;
        }
        .modal-content input[type="text"] { 
            width: 100%; 
            padding: 10px; 
            border: 1px solid #ddd; 
            border-radius: 6px; 
            font-size: 14px;
        }
        .modal-actions { 
            display: flex; 
            gap: 10px; 
            margin-top: 20px; 
            justify-content: flex-end; 
        }
        
        /* Preview Modal Specific Styles */
        .preview-modal .modal-content {
            max-width: 600px;
        }
        .preview-content {
            padding: 10px 0;
        }
        .preview-text {
            font-size: 16px;
            line-height: 1.6;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
            margin: 10px 0;
            white-space: pre-wrap;
            word-wrap: break-word;
            max-height: 200px;
            overflow-y: auto;
        }
        .preview-images {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 10px;
            margin: 15px 0;
        }
        .preview-images img {
            width: 100%;
            height: 150px;
            object-fit: cover;
            border-radius: 8px;
            border: 1px solid #ddd;
        }
        .preview-meta {
            font-size: 13px;
            color: #666;
            padding: 10px 0;
            border-top: 1px solid #eee;
        }
        .preview-meta span {
            display: inline-block;
            margin-right: 15px;
            margin-bottom: 5px;
        }
        .preview-actions {
            display: flex;
            gap: 10px;
            margin-top: 15px;
            justify-content: flex-end;
        }
        .preview-empty {
            text-align: center;
            color: #888;
            padding: 20px;
        }
        
        @media (max-width: 768px) {
            .queue-item { flex-direction: column; align-items: stretch; }
            .queue-item .actions { margin-top: 8px; }
            .controls-row .btn { flex: 1 1 45%; }
            .stats-grid { grid-template-columns: repeat(2, 1fr); }
            .header h1 { font-size: 22px; }
        }
        @media (max-width: 480px) {
            body { padding: 10px; }
            .card { padding: 15px; }
            .controls-row .btn { flex: 1 1 100%; }
            .stats-grid { grid-template-columns: 1fr 1fr; }
            .preview-images { grid-template-columns: 1fr; }
        }
        
        .queue-container::-webkit-scrollbar { width: 6px; }
        .queue-container::-webkit-scrollbar-track { background: #f1f1f1; border-radius: 3px; }
        .queue-container::-webkit-scrollbar-thumb { background: #c1c1c1; border-radius: 3px; }
        .queue-container::-webkit-scrollbar-thumb:hover { background: #a1a1a1; }
        
        .toast {
            position: fixed;
            bottom: 20px;
            right: 20px;
            padding: 12px 24px;
            border-radius: 8px;
            color: white;
            font-weight: 600;
            z-index: 2000;
            animation: slideUp 0.3s ease;
            max-width: 400px;
        }
        .toast-success { background: #28a745; }
        .toast-error { background: #dc3545; }
        .toast-info { background: #1877f2; }
        @keyframes slideUp {
            from { transform: translateY(20px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }
        .toast.hide { animation: slideDown 0.3s ease forwards; }
        @keyframes slideDown {
            to { transform: translateY(20px); opacity: 0; }
        }
        
        /* Fetch Schedule Styles */
        .fetch-schedule {
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
            padding: 10px 0;
            border-top: 1px solid #eee;
            margin-top: 10px;
        }
        .fetch-schedule .item {
            display: flex;
            align-items: center;
            gap: 5px;
            font-size: 13px;
            color: #555;
        }
        .fetch-schedule .item .label {
            font-weight: 600;
            color: #333;
        }
        .fetch-schedule .item .time {
            color: #1877f2;
            font-weight: 500;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>
                🚀 Facebook Auto-Poster
                <span id="statusBadge" class="status-badge status-paused">⏸️ Paused</span>
            </h1>
            <p>📱 Sources: 
                {% for source in sources %}
                    {{ source.name }}{% if not loop.last %} • {% endif %}
                {% endfor %}
            </p>
        </div>

        <div class="card">
            <h2>📊 Dashboard</h2>
            <div class="stats-grid">
                <div class="stat-box">
                    <span class="icon">📥</span>
                    <div class="number" id="queueCount">0</div>
                    <div class="label">Queue Size</div>
                </div>
                <div class="stat-box">
                    <span class="icon">✅</span>
                    <div class="number" id="postedCount">0</div>
                    <div class="label">Posts Posted</div>
                </div>
                <div class="stat-box">
                    <span class="icon">📡</span>
                    <div class="number" id="fetchSchedule">2h</div>
                    <div class="label">Fetch Every</div>
                </div>
                <div class="stat-box">
                    <span class="icon">📤</span>
                    <div class="number" id="postSchedule">15m</div>
                    <div class="label">Post Every</div>
                </div>
            </div>
            <div id="statusDisplay" style="margin-top:10px;font-size:14px;color:#555;"></div>
        </div>

        <div class="card">
            <h2>🎮 Admin Controls</h2>
            <div class="controls-row">
                <button class="btn btn-success" id="btnStart" onclick="startScheduler()">▶️ Start Auto</button>
                <button class="btn btn-danger" id="btnStop" onclick="stopScheduler()">⏹️ Stop Auto</button>
                <button class="btn btn-info" onclick="triggerFetch()">📡 Fetch Now</button>
                <button class="btn btn-warning" onclick="triggerPost()">📤 Post Now</button>
                <button class="btn btn-primary" onclick="openManualPost()">✏️ Manual Post</button>
                <button class="btn btn-secondary" onclick="clearQueue()">🗑️ Clear Queue</button>
            </div>
        </div>

        <div class="card">
            <h2>
                📋 Post Queue
                <span class="badge" id="queueBadge">0</span>
            </h2>
            <div class="queue-container" id="queueList">
                <div class="queue-empty">
                    <span class="big-icon">📭</span>
                    Loading queue...
                </div>
            </div>
        </div>

        <div class="card">
            <h2>
                📜 Recent Posts
                <span class="badge" id="historyBadge">0</span>
            </h2>
            <div id="historyList">
                <div style="text-align:center;color:#888;padding:20px;">Loading history...</div>
            </div>
        </div>
    </div>

    <!-- Manual Post Modal -->
    <div class="modal" id="manualPostModal">
        <div class="modal-content">
            <h3>✏️ Manual Post</h3>
            <label>Content:</label>
            <textarea id="manualContent" placeholder="Enter your post content..."></textarea>
            <label>Image URL (optional):</label>
            <input type="text" id="manualImage" placeholder="https://example.com/image.jpg">
            <div class="modal-actions">
                <button class="btn btn-secondary" onclick="closeManualPost()">Cancel</button>
                <button class="btn btn-primary" onclick="submitManualPost()">📤 Post Now</button>
            </div>
        </div>
    </div>

    <!-- Preview Modal -->
    <div class="modal preview-modal" id="previewModal">
        <div class="modal-content">
            <h3>📄 Post Preview</h3>
            <div id="previewContent">
                <div class="preview-content">
                    <div id="previewText" class="preview-text">Loading...</div>
                    <div id="previewImages" class="preview-images"></div>
                    <div id="previewMeta" class="preview-meta"></div>
                    <div class="preview-actions">
                        <button class="btn btn-secondary" onclick="closePreview()">Close</button>
                        <button class="btn btn-success" id="previewPostBtn" onclick="previewPostNow()">📤 Post Now</button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // ============================================================
        // TOAST NOTIFICATIONS
        // ============================================================
        
        function showToast(message, type = 'info') {
            const existing = document.querySelector('.toast');
            if (existing) existing.remove();
            
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            toast.textContent = message;
            document.body.appendChild(toast);
            
            setTimeout(() => {
                toast.classList.add('hide');
                setTimeout(() => toast.remove(), 400);
            }, 4000);
        }

        // ============================================================
        // API FUNCTIONS
        // ============================================================
        
        function fetchStatus() {
            fetch('/api/status')
                .then(res => res.json())
                .then(data => {
                    const badge = document.getElementById('statusBadge');
                    const statusDisplay = document.getElementById('statusDisplay');
                    
                    if (data.running) {
                        badge.textContent = '🟢 Running';
                        badge.className = 'status-badge status-running';
                    } else if (data.initialized) {
                        badge.textContent = '⏸️ Paused';
                        badge.className = 'status-badge status-paused';
                    } else {
                        badge.textContent = '🔴 Stopped';
                        badge.className = 'status-badge status-stopped';
                    }
                    
                    document.getElementById('queueCount').textContent = data.queue_size;
                    document.getElementById('postedCount').textContent = data.posts_posted;
                    document.getElementById('fetchSchedule').textContent = data.fetch_interval_hours + 'h';
                    document.getElementById('postSchedule').textContent = data.post_interval_minutes + 'm';
                    document.getElementById('queueBadge').textContent = data.queue_size;
                    
                    let nextPostInfo = '';
                    if (data.next_post) {
                        nextPostInfo = `<span style="margin-left:15px;">⏰ Next Post: ${data.next_post.scheduled_time} (${data.next_post.source})</span>`;
                    }
                    
                    // Fetch schedule info
                    let fetchInfo = `
                        <br>
                        <span style="margin-left:15px;">📡 Last Fetch: ${data.last_fetch_time || 'Never'}</span>
                        <span style="margin-left:15px;">⏰ Next Fetch: ${data.next_fetch_time || 'Calculating...'}</span>
                    `;
                    
                    let sourcesInfo = '';
                    if (data.sources) {
                        sourcesInfo = data.sources.map(s => `${s.name}`).join(' • ');
                    }
                    
                    statusDisplay.innerHTML = `
                        <span>🔄 Status: <strong>${data.running ? 'Running' : 'Paused'}</strong></span>
                        <span style="margin-left:15px;">📋 Queue: ${data.queue_size} posts</span>
                        <span style="margin-left:15px;">✅ Posted: ${data.posts_posted} posts</span>
                        ${nextPostInfo}
                        ${fetchInfo}
                        <br>
                        <span style="font-size:12px;color:#888;">📱 Sources: ${sourcesInfo}</span>
                        <span style="margin-left:15px;font-size:12px;color:#888;">⏰ Kenya Time: ${data.kenya_time}</span>
                    `;
                    
                    document.getElementById('btnStart').disabled = data.running;
                    document.getElementById('btnStop').disabled = !data.running;
                })
                .catch(err => console.error('Status error:', err));
        }
        
        function fetchQueue() {
            fetch('/api/queue')
                .then(res => res.json())
                .then(data => {
                    const list = document.getElementById('queueList');
                    
                    if (!data.queue || data.queue.length === 0) {
                        list.innerHTML = `<div class="queue-empty"><span class="big-icon">📭</span>Queue is empty. Fetch posts or add manually.</div>`;
                        return;
                    }
                    
                    list.innerHTML = data.queue.map((post, index) => {
                        const text = post.text || '📷 Image Post';
                        const shortText = text.length > 80 ? text.substring(0, 80) + '...' : text;
                        const images = post.images || [];
                        const hasImages = images.length > 0;
                        const scheduledTime = post.scheduled_time_kenya || 'Not scheduled';
                        const position = post.position || (index + 1);
                        const sourceName = post.source_name || 'Unknown';
                        const sourceEmoji = sourceName.includes('Unexpressed') ? '💖' : 
                                            sourceName.includes('Billionaire') ? '💎' : '💫';
                        
                        return `
                        <div class="queue-item">
                            <div class="content">
                                <div class="text">${shortText}</div>
                                <div class="meta">
                                    ${sourceEmoji} ${sourceName}
                                    ${hasImages ? `| 🖼️ ${images.length} images` : '| 📝 Text only'}
                                    | 📅 Scheduled: ${scheduledTime}
                                    | Position: ${position}
                                </div>
                                ${hasImages ? `<div class="images-preview">${images.slice(0,3).map(img => `<img src="${img}" alt="image" onerror="this.style.display='none'">`).join('')}${images.length > 3 ? `<span style="font-size:12px;color:#888;display:flex;align-items:center;">+${images.length - 3}</span>` : ''}</div>` : ''}
                            </div>
                            <div class="actions">
                                <button class="btn btn-info btn-sm" onclick="openPreview('${post.id}')">👁️ Preview</button>
                                <button class="btn btn-success btn-sm" onclick="postNow('${post.id}')">📤 Post</button>
                                <button class="btn btn-danger btn-sm" onclick="removeFromQueue('${post.id}')">✖</button>
                            </div>
                        </div>
                        `;
                    }).join('');
                })
                .catch(err => console.error('Queue error:', err));
        }
        
        function fetchHistory() {
            fetch('/api/history')
                .then(res => res.json())
                .then(data => {
                    const list = document.getElementById('historyList');
                    const badge = document.getElementById('historyBadge');
                    
                    if (!data.history || data.history.length === 0) {
                        list.innerHTML = '<div style="text-align:center;color:#888;padding:20px;">No posts posted yet</div>';
                        badge.textContent = '0';
                        return;
                    }
                    
                    badge.textContent = data.history.length;
                    list.innerHTML = data.history.slice(-10).reverse().map(h => `
                        <div class="history-item">
                            <div class="h-content">${h.source_name ? `📱 ${h.source_name}: ` : ''}${h.content || '📷 Image Post'}</div>
                            <div class="h-meta">
                                ${new Date(h.posted_at).toLocaleString()}
                                ${h.post_url ? ` | <a class="h-link" href="${h.post_url}" target="_blank">View Post</a>` : ''}
                            </div>
                        </div>
                    `).join('');
                })
                .catch(err => console.error('History error:', err));
        }
        
        // ============================================================
        // CONTROLS
        // ============================================================
        
        function startScheduler() {
            fetch('/api/start', {method: 'POST'})
                .then(res => res.json())
                .then(data => {
                    showToast(data.message, 'success');
                    fetchStatus();
                })
                .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function stopScheduler() {
            if (!confirm('Stop the auto-poster?')) return;
            fetch('/api/stop', {method: 'POST'})
                .then(res => res.json())
                .then(data => {
                    showToast(data.message, 'info');
                    fetchStatus();
                })
                .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function triggerFetch() {
            showToast('🔄 Fetching posts...', 'info');
            fetch('/api/trigger-fetch', {method: 'POST'})
                .then(res => res.json())
                .then(data => {
                    showToast(data.message, data.success ? 'success' : 'error');
                    fetchStatus();
                    fetchQueue();
                })
                .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function triggerPost() {
            showToast('📤 Posting from queue...', 'info');
            fetch('/api/trigger-post', {method: 'POST'})
                .then(res => res.json())
                .then(data => {
                    showToast(data.message, data.success ? 'success' : 'error');
                    fetchStatus();
                    fetchQueue();
                })
                .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function postNow(postId) {
            if (!confirm('Post this item now?')) return;
            fetch('/api/post-now', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({post_id: postId})
            })
            .then(res => res.json())
            .then(data => {
                showToast(data.message, data.success ? 'success' : 'error');
                fetchStatus();
                fetchQueue();
            })
            .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function removeFromQueue(postId) {
            if (!confirm('Remove this post from queue?')) return;
            fetch('/api/remove-from-queue', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({post_id: postId})
            })
            .then(res => res.json())
            .then(data => {
                showToast(data.message, 'info');
                fetchQueue();
            })
            .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        function clearQueue() {
            if (!confirm('⚠️ Delete ALL posts from queue?')) return;
            fetch('/api/clear-queue', {method: 'POST'})
                .then(res => res.json())
                .then(data => {
                    showToast(data.message, 'info');
                    fetchQueue();
                })
                .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        // ============================================================
        // MANUAL POST
        // ============================================================
        
        function openManualPost() {
            document.getElementById('manualPostModal').classList.add('active');
            document.getElementById('manualContent').value = '';
            document.getElementById('manualImage').value = '';
        }
        
        function closeManualPost() {
            document.getElementById('manualPostModal').classList.remove('active');
        }
        
        function submitManualPost() {
            const content = document.getElementById('manualContent').value.trim();
            const image = document.getElementById('manualImage').value.trim();
            
            if (!content && !image) {
                showToast('Please enter content or an image URL', 'error');
                return;
            }
            
            const data = {content: content};
            if (image) data.image_url = image;
            
            showToast('📤 Posting manually...', 'info');
            fetch('/api/manual-post', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(data)
            })
            .then(res => res.json())
            .then(data => {
                showToast(data.message, data.success ? 'success' : 'error');
                if (data.success) {
                    closeManualPost();
                    fetchStatus();
                    fetchQueue();
                    fetchHistory();
                }
            })
            .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        // ============================================================
        // PREVIEW FUNCTIONS
        // ============================================================
        
        let previewPostId = null;
        
        function openPreview(postId) {
            previewPostId = postId;
            
            document.getElementById('previewText').textContent = 'Loading preview...';
            document.getElementById('previewImages').innerHTML = '';
            document.getElementById('previewMeta').innerHTML = '';
            document.getElementById('previewModal').classList.add('active');
            
            fetch(`/api/preview-post/${postId}`)
                .then(res => res.json())
                .then(data => {
                    if (!data.success) {
                        document.getElementById('previewText').textContent = 'Error: ' + data.error;
                        return;
                    }
                    
                    const post = data.post;
                    
                    const textDiv = document.getElementById('previewText');
                    textDiv.textContent = post.text || '📷 Image Post (No text)';
                    
                    const imagesDiv = document.getElementById('previewImages');
                    if (post.images && post.images.length > 0) {
                        imagesDiv.innerHTML = post.images.map(img => 
                            `<img src="${img}" alt="Post image" onerror="this.style.display='none'">`
                        ).join('');
                    } else {
                        imagesDiv.innerHTML = '<div class="preview-empty">No images in this post</div>';
                    }
                    
                    const metaDiv = document.getElementById('previewMeta');
                    metaDiv.innerHTML = `
                        <span>📱 Source: ${post.source || 'Unknown'}</span>
                        <span>📅 Scheduled: ${post.scheduled_time || 'Not scheduled'}</span>
                        <span>📍 Position: ${post.position || 'Unknown'}</span>
                        ${post.reactions ? `<span>❤️ ${post.reactions} reactions</span>` : ''}
                        ${post.comments ? `<span>💬 ${post.comments} comments</span>` : ''}
                        ${post.shares ? `<span>🔄 ${post.shares} shares</span>` : ''}
                        ${post.post_link ? `<span><a href="${post.post_link}" target="_blank">🔗 Original Post</a></span>` : ''}
                    `;
                })
                .catch(err => {
                    document.getElementById('previewText').textContent = 'Error loading preview: ' + err.message;
                });
        }
        
        function closePreview() {
            document.getElementById('previewModal').classList.remove('active');
            previewPostId = null;
        }
        
        function previewPostNow() {
            if (!previewPostId) return;
            
            if (!confirm('Post this item now?')) return;
            
            closePreview();
            
            fetch('/api/post-now', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({post_id: previewPostId})
            })
            .then(res => res.json())
            .then(data => {
                showToast(data.message, data.success ? 'success' : 'error');
                fetchStatus();
                fetchQueue();
                fetchHistory();
            })
            .catch(err => showToast('Error: ' + err.message, 'error'));
        }
        
        document.getElementById('previewModal').addEventListener('click', function(e) {
            if (e.target === this) closePreview();
        });
        
        document.getElementById('manualPostModal').addEventListener('click', function(e) {
            if (e.target === this) closeManualPost();
        });
        
        // ============================================================
        // AUTO REFRESH
        // ============================================================
        
        setInterval(() => {
            fetchStatus();
            fetchQueue();
            fetchHistory();
        }, 10000);
        
        fetchStatus();
        fetchQueue();
        fetchHistory();
    </script>
</body>
</html>
"""

# ============================================================
# ROUTES
# ============================================================

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE, 
        sources=SOURCE_ACCOUNTS
    )

@app.route('/health')
def health():
    """Health check for Render"""
    return jsonify({
        "status": "healthy",
        "running": auto_poster.running,
        "queue_size": len(auto_poster.post_queue),
        "posts_posted": len(auto_poster.posted_history),
        "timestamp": datetime.now().isoformat()
    })

@app.route('/ping')
def ping():
    return "pong"

@app.route('/api/status')
def get_status():
    return jsonify(auto_poster.get_status())

@app.route('/api/queue')
def get_queue():
    return jsonify({"queue": auto_poster.get_queue()})

@app.route('/api/history')
def get_history():
    return jsonify({"history": auto_poster.get_history(limit=20)})

@app.route('/api/trigger-fetch', methods=['POST'])
def trigger_fetch():
    try:
        count = auto_poster.trigger_fetch()
        return jsonify({"success": True, "message": f"Fetched {count} new posts!"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/trigger-post', methods=['POST'])
def trigger_post():
    try:
        auto_poster.trigger_post_force()
        return jsonify({"success": True, "message": "Post attempt completed!"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/post-now', methods=['POST'])
def post_now():
    try:
        data = request.json
        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400
            
        post_id = data.get('post_id')
        if not post_id:
            return jsonify({"success": False, "error": "Post ID required"}), 400
        
        success, result = auto_poster.trigger_post_specific(post_id)
        if success:
            return jsonify({"success": True, "message": "Post published!", "url": result.get('url')})
        else:
            return jsonify({"success": False, "error": result.get('error', 'Post failed')})
    except Exception as e:
        print(f"Error posting now: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/remove-from-queue', methods=['POST'])
def remove_from_queue():
    try:
        data = request.json
        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400
            
        post_id = data.get('post_id')
        if not post_id:
            return jsonify({"success": False, "error": "Post ID required"}), 400
        
        removed = auto_poster.remove_post_from_queue(post_id)
        if removed:
            return jsonify({"success": True, "message": "Post removed from queue"})
        else:
            return jsonify({"success": False, "error": "Post not found in queue"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/clear-queue', methods=['POST'])
def clear_queue():
    try:
        auto_poster.clear_queue()
        return jsonify({"success": True, "message": "Queue cleared!"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/manual-post', methods=['POST'])
def manual_post():
    try:
        data = request.json
        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400
            
        content = data.get('content', '')
        image_url = data.get('image_url')
        
        if not content and not image_url:
            return jsonify({"success": False, "error": "Content or image required"}), 400
        
        result = auto_poster.manual_post(content, image_url)
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/preview-post/<post_id>', methods=['GET'])
def preview_post(post_id):
    """Get a post preview by ID"""
    try:
        # Find the post in queue
        post = None
        for p in auto_poster.post_queue:
            if p.get('id') == post_id:
                post = p
                break
        
        if not post:
            return jsonify({"success": False, "error": "Post not found in queue"}), 404
        
        # Create preview data
        preview_data = {
            "id": post.get('id'),
            "text": post.get('text', ''),
            "images": post.get('images', []),
            "scheduled_time": post.get('scheduled_time_kenya', 'Not scheduled'),
            "position": post.get('position', 'Unknown'),
            "reactions": post.get('reactions', 0),
            "comments": post.get('comments', 0),
            "shares": post.get('shares', 0),
            "post_link": post.get('post_link', ''),
            "source": post.get('source_name', 'Unknown')
        }
        
        return jsonify({"success": True, "post": preview_data})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/start', methods=['POST'])
def start_scheduler():
    try:
        if not auto_poster.running:
            auto_poster.start()
            return jsonify({"success": True, "message": "✅ Auto-poster started!"})
        return jsonify({"success": False, "message": "⚠️ Already running"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/stop', methods=['POST'])
def stop_scheduler():
    try:
        if auto_poster.running:
            auto_poster.stop()
            return jsonify({"success": True, "message": "⏹️ Auto-poster stopped"})
        return jsonify({"success": False, "message": "⚠️ Already stopped"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    from time_utils import format_kenya_datetime
    
    port = int(os.environ.get('PORT', 5000))
    
    kenya_time = format_kenya_datetime()
    print("=" * 60)
    print("🚀 Server is running on Render!")
    print("📱 Sources:")
    for source in SOURCE_ACCOUNTS:
        print(f"    • {source.get('name')} (Priority {source.get('priority', 999)})")
    print(f"📊 Queue: {len(auto_poster.post_queue)} posts waiting")
    print(f"⏰ Kenya Time: {kenya_time}")
    print(f"🌍 Timezone: EAT (GMT+3)")
    print("🟡 Auto-poster is PAUSED. Click 'Start' in the interface to begin.")
    print("=" * 60)
    
    app.run(debug=False, host='0.0.0.0', port=port)