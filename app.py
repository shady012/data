"""موقع يعرض منشورات صفحات فيسبوك التي تديرها، عبر Graph API الرسمي."""
import os
import threading
import time

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request

load_dotenv()

GRAPH_VERSION = os.getenv("GRAPH_VERSION", "v25.0")
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
USER_TOKEN = os.getenv("FB_USER_TOKEN", "").strip()
ALLOWED_IDS = {x.strip() for x in os.getenv("FB_PAGE_IDS", "").split(",") if x.strip()}
CACHE_TTL = int(os.getenv("CACHE_SECONDS", "600"))
PAGES_TTL = 3600
POSTS_PER_PAGE = max(1, min(int(os.getenv("POSTS_PER_PAGE", "10")), 50))

app = Flask(__name__, static_folder="static", static_url_path="")

_lock = threading.Lock()
_cache = {}  # key -> (timestamp, value)


class FBError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def friendly(err):
    """رسالة عربية واضحة للمستخدم."""
    if err.code == 190:
        return "انتهت صلاحية رمز الوصول. أنشئ رمزاً جديداً وضعه في ملف .env."
    if err.code in (4, 17, 32, 613):
        return "تجاوز التطبيق حد الطلبات مؤقتاً. حاول بعد دقائق."
    if err.code in (10, 200):
        return "الصلاحيات ناقصة. تأكد من منح pages_show_list و pages_read_engagement."
    return f"رفض فيسبوك الطلب: {err}"


def graph_get(path, token, **params):
    params["access_token"] = token
    try:
        r = requests.get(f"{GRAPH}/{path}", params=params, timeout=20)
    except requests.RequestException:
        raise FBError("تعذّر الاتصال بفيسبوك.")
    try:
        data = r.json()
    except ValueError:
        raise FBError("استجابة غير صالحة من فيسبوك.")
    if r.status_code != 200 or "error" in data:
        err = data.get("error", {})
        raise FBError(err.get("message", "خطأ غير معروف"), err.get("code"))
    return data


def cached(key, ttl, loader):
    """يرجع القيمة من الكاش، وإن فشل التحميل يرجع نسخة قديمة إن وُجدت."""
    now = time.time()
    with _lock:
        hit = _cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]
    try:
        value = loader()
    except FBError:
        if hit:
            return hit[1]
        raise
    with _lock:
        _cache[key] = (now, value)
    return value


def load_pages():
    if not USER_TOKEN:
        raise FBError("لم يُضبط FB_USER_TOKEN في ملف .env")
    data = graph_get("me/accounts", USER_TOKEN, fields="id,name,access_token,picture{url}", limit=100)
    pages = {}
    for p in data.get("data", []):
        if ALLOWED_IDS and p["id"] not in ALLOWED_IDS:
            continue
        pages[p["id"]] = {
            "id": p["id"],
            "name": p.get("name", p["id"]),
            "token": p["access_token"],
            "picture": (p.get("picture") or {}).get("data", {}).get("url"),
        }
    return pages


def get_pages():
    return cached("pages", PAGES_TTL, load_pages)


def load_posts(page, after):
    params = {
        "fields": "message,created_time,full_picture,permalink_url",
        "limit": POSTS_PER_PAGE,
    }
    if after:
        params["after"] = after
    data = graph_get(f"{page['id']}/feed", page["token"], **params)
    posts = []
    for p in data.get("data", []):
        posts.append({
            "id": p["id"],
            "message": p.get("message", ""),
            # +0000 -> +00:00 ليفهمها كل المتصفحات
            "created_time": p.get("created_time", "").replace("+0000", "+00:00"),
            "image": p.get("full_picture"),
            "url": p.get("permalink_url"),
        })
    paging = data.get("paging", {})
    nxt = paging.get("cursors", {}).get("after") if "next" in paging else None
    return {"posts": posts, "next": nxt}


@app.errorhandler(FBError)
def handle_fb_error(err):
    return jsonify({"error": friendly(err)}), 502


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/pages")
def api_pages():
    pages = get_pages()
    return jsonify([{"id": p["id"], "name": p["name"], "picture": p["picture"]} for p in pages.values()])


@app.get("/api/posts")
def api_posts():
    page_id = request.args.get("page", "")
    after = request.args.get("after", "")
    page = get_pages().get(page_id)
    if not page:
        return jsonify({"error": "صفحة غير معروفة."}), 404
    return jsonify(cached(("posts", page_id, after), CACHE_TTL, lambda: load_posts(page, after)))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
