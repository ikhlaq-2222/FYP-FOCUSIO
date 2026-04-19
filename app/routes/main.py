from flask import Blueprint, jsonify, send_from_directory, render_template
from app.models import FAQ

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def index():
    return render_template("index.html")

@main_bp.route("/manifest.json")
def manifest():
    return jsonify({
        "name": "Focusio", "short_name": "Focusio",
        "description": "AI-Powered Productivity Management",
        "start_url": "/", "display": "standalone",
        "background_color": "#0A0E1A", "theme_color": "#3B82F6",
        "icons": [
            {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"}
        ]
    })

@main_bp.route("/sw.js")
def sw():
    code = """
const CACHE='focusio-v4';
const SHELL=['/','/manifest.json'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)));self.skipWaiting();});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))));self.clients.claim();});
self.addEventListener('fetch',e=>{
  if(new URL(e.request.url).pathname.startsWith('/api/')){
    e.respondWith(fetch(e.request).catch(()=>new Response(JSON.stringify({error:'Offline'}),{status:503,headers:{'Content-Type':'application/json'}})));return;
  }
  e.respondWith(caches.match(e.request).then(cached=>{const nw=fetch(e.request).then(r=>{if(r&&r.status===200){const c=r.clone();caches.open(CACHE).then(ca=>ca.put(e.request,c));}return r;});return cached||nw;}));
});
"""
    return code, 200, {"Content-Type": "application/javascript", "Cache-Control": "no-cache"}

@main_bp.route("/api/faqs")
def get_faqs():
    return jsonify([{"id":f.id,"question":f.question,"answer":f.answer,"category":f.category,
                     "order_num":f.order_num} for f in FAQ.query.order_by(FAQ.order_num).all()])
