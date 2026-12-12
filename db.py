import time
import aiosqlite
from config import DB_PATH, OWNER_ID, PER_PAGE

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT, name TEXT,
  is_admin INTEGER DEFAULT 0, banned INTEGER DEFAULT 0,
  adult INTEGER DEFAULT 0, joined INTEGER);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER, title TEXT, descr TEXT,
  price INTEGER, address TEXT, category TEXT, discount INTEGER DEFAULT 0,
  photo TEXT, promo_until INTEGER DEFAULT 0, active INTEGER DEFAULT 1, created INTEGER);
CREATE TABLE IF NOT EXISTS channels(
  id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, title TEXT, link TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS favorites(
  user_id INTEGER, product_id INTEGER, PRIMARY KEY(user_id, product_id));
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, product_id INTEGER, ts INTEGER);
CREATE TABLE IF NOT EXISTS payments(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, product_id INTEGER,
  days INTEGER, stars INTEGER, created INTEGER);
"""

PRODUCT_FIELDS = {"title", "descr", "price", "address", "category",
                  "discount", "photo", "promo_until", "active"}
USER_FIELDS = {"is_admin", "banned", "adult", "ref_by", "bonus_days", "bonus_min", "verified", "daily_ts"}


async def _connect():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.create_function("lw", 1, lambda s: (s or "").lower())
    return db


async def execute(sql, args=()):
    db = await _connect()
    try:
        cur = await db.execute(sql, args)
        await db.commit()
        return cur.lastrowid
    finally:
        await db.close()


async def fetchone(sql, args=()):
    db = await _connect()
    try:
        cur = await db.execute(sql, args)
        r = await cur.fetchone()
        return dict(r) if r else None
    finally:
        await db.close()


async def fetchall(sql, args=()):
    db = await _connect()
    try:
        cur = await db.execute(sql, args)
        return [dict(r) for r in await cur.fetchall()]
    finally:
        await db.close()


async def init():
    db = await _connect()
    try:
        await db.executescript(SCHEMA)
        for tbl, col, decl in (("users", "last_seen", "INTEGER DEFAULT 0"),
                               ("users", "ref_by", "INTEGER DEFAULT 0"),
                               ("users", "bonus_days", "INTEGER DEFAULT 0"),
                               ("users", "bonus_min", "INTEGER DEFAULT 0"),
                               ("users", "verified", "INTEGER DEFAULT 0"),
                               ("users", "daily_ts", "INTEGER DEFAULT 0"),
                               ("products", "views", "INTEGER DEFAULT 0"),
                               ("products", "buys", "INTEGER DEFAULT 0")):
            try:
                await db.execute(f"ALTER TABLE {tbl} ADD COLUMN {col} {decl}")
            except Exception:
                pass
        # старые бонус-дни -> минуты
        await db.execute("UPDATE users SET bonus_min=bonus_min+bonus_days*1440, bonus_days=0 WHERE bonus_days>0")
        for k, v in (("promo_1", "50"), ("promo_3", "120"), ("promo_7", "250")):
            await db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        await db.commit()
    finally:
        await db.close()


# ---------- settings ----------
async def get_setting(key, default=None):
    r = await fetchone("SELECT value FROM settings WHERE key=?", (key,))
    return r["value"] if r else default


async def set_setting(key, value):
    await execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)))


# ---------- users ----------
async def upsert_user(u):
    await execute("INSERT OR IGNORE INTO users(id,username,name,joined) VALUES(?,?,?,?)",
                  (u.id, u.username or "", u.full_name, int(time.time())))
    await execute("UPDATE users SET username=?, name=?, last_seen=? WHERE id=?",
                  (u.username or "", u.full_name, int(time.time()), u.id))
    if u.id == OWNER_ID:
        await execute("UPDATE users SET is_admin=1 WHERE id=?", (u.id,))


async def get_user(uid):
    return await fetchone("SELECT * FROM users WHERE id=?", (uid,))


async def get_user_by_username(un):
    return await fetchone("SELECT * FROM users WHERE lw(username)=?", (un.lower(),))


async def set_user(uid, field, value):
    assert field in USER_FIELDS
    await execute(f"UPDATE users SET {field}=? WHERE id=?", (value, uid))


async def all_user_ids():
    return [r["id"] for r in await fetchall("SELECT id FROM users WHERE banned=0")]


async def list_admins():
    return await fetchall("SELECT * FROM users WHERE is_admin=1")


# ---------- products ----------
async def add_product(d):
    return await execute(
        "INSERT INTO products(seller_id,title,descr,price,address,category,discount,photo,created)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        (d["seller_id"], d["title"], d["descr"], d["price"], d["address"],
         d["category"], d.get("discount", 0), d.get("photo"), int(time.time())))


async def get_product(pid):
    return await fetchone(
        "SELECT p.*, COALESCE(u.verified,0) verified FROM products p "
        "LEFT JOIN users u ON u.id=p.seller_id WHERE p.id=?", (pid,))


async def fav_count(pid):
    return (await fetchone("SELECT COUNT(*) c FROM favorites WHERE product_id=?", (pid,)))["c"]


async def update_product(pid, field, value):
    assert field in PRODUCT_FIELDS
    await execute(f"UPDATE products SET {field}=? WHERE id=?", (value, pid))


async def delete_product(pid):
    await execute("DELETE FROM products WHERE id=?", (pid,))


async def delete_user_products(uid):
    await execute("DELETE FROM products WHERE seller_id=?", (uid,))


async def hide_user_products(uid):
    await execute("UPDATE products SET active=0 WHERE seller_id=?", (uid,))


async def search(f, page=0, per=PER_PAGE):
    where, args = [], []
    if not f.get("all"):
        where.append("active=1")
    if f.get("fav_uid"):
        where.append("id IN (SELECT product_id FROM favorites WHERE user_id=?)"); args.append(f["fav_uid"])
    if f.get("seller_id"):
        where.append("seller_id=?"); args.append(f["seller_id"])
    if f.get("q"):
        t = f"%{f['q'].lower()}%"
        where.append("(lw(title) LIKE ? OR lw(descr) LIKE ? OR lw(address) LIKE ?)")
        args += [t, t, t]
    if f.get("addr"):
        where.append("lw(address) LIKE ?"); args.append(f"%{f['addr'].lower()}%")
    if f.get("cat"):
        where.append("category=?"); args.append(f["cat"])
    if f.get("disc"):
        where.append("discount>0")
    final = "(price*(100-discount)/100.0)"
    if f.get("pmin") is not None:
        where.append(f"{final}>=?"); args.append(f["pmin"])
    if f.get("pmax") is not None:
        where.append(f"{final}<=?"); args.append(f["pmax"])
    sort = {"new": "id DESC", "cheap": f"{final} ASC", "exp": f"{final} DESC"}[f.get("sort", "new")]
    now = int(time.time())
    w = ("WHERE " + " AND ".join(where)) if where else ""
    total = (await fetchone(f"SELECT COUNT(*) c FROM products {w}", args))["c"]
    items = await fetchall(
        f"SELECT * FROM products {w} ORDER BY (promo_until>{now}) DESC, {sort} LIMIT ? OFFSET ?",
        args + [per, page * per])
    return items, total


# ---------- channels ----------
async def add_channel(chat_id, title, link):
    await execute("INSERT INTO channels(chat_id,title,link) VALUES(?,?,?)", (str(chat_id), title, link))


async def list_channels():
    return await fetchall("SELECT * FROM channels")


async def del_channel(cid):
    await execute("DELETE FROM channels WHERE id=?", (cid,))


# ---------- stats ----------
async def stats():
    q = lambda s: fetchone(s)
    return {
        "users": (await q("SELECT COUNT(*) c FROM users"))["c"],
        "banned": (await q("SELECT COUNT(*) c FROM users WHERE banned=1"))["c"],
        "admins": (await q("SELECT COUNT(*) c FROM users WHERE is_admin=1"))["c"],
        "products": (await q("SELECT COUNT(*) c FROM products"))["c"],
        "promo": (await q(f"SELECT COUNT(*) c FROM products WHERE promo_until>{int(time.time())}"))["c"],
        "stars": (await q("SELECT COALESCE(SUM(stars),0) c FROM payments"))["c"],
    }


# ---------- события, избранное ----------
async def log_event(uid, etype, pid=None):
    await execute("INSERT INTO events(user_id,type,product_id,ts) VALUES(?,?,?,?)",
                  (uid, etype, pid, int(time.time())))


async def event_exists(uid, etype, pid):
    return bool(await fetchone("SELECT 1 x FROM events WHERE user_id=? AND type=? AND product_id=?",
                               (uid, etype, pid)))


async def is_fav(uid, pid):
    return bool(await fetchone("SELECT 1 x FROM favorites WHERE user_id=? AND product_id=?", (uid, pid)))


async def toggle_fav(uid, pid):
    if await is_fav(uid, pid):
        await execute("DELETE FROM favorites WHERE user_id=? AND product_id=?", (uid, pid))
        return False
    await execute("INSERT OR IGNORE INTO favorites(user_id,product_id) VALUES(?,?)", (uid, pid))
    return True


# ---------- аналитика ----------
async def analytics():
    now, D = int(time.time()), 86400
    one = lambda s, a=(): fetchone(s, a)
    r = {}
    r["total"] = (await one("SELECT COUNT(*) c FROM users"))["c"]
    r["adult"] = (await one("SELECT COUNT(*) c FROM users WHERE adult=1"))["c"]
    for k, days in (("new24", 1), ("new7", 7), ("new30", 30)):
        r[k] = (await one("SELECT COUNT(*) c FROM users WHERE joined>=?", (now - days * D,)))["c"]
    for k, days in (("act24", 1), ("act7", 7)):
        r[k] = (await one("SELECT COUNT(*) c FROM users WHERE last_seen>=?", (now - days * D,)))["c"]
    r["refs"] = (await one("SELECT COUNT(*) c FROM users WHERE ref_by>0 AND adult=1"))["c"]
    r["sellers"] = (await one("SELECT COUNT(DISTINCT seller_id) c FROM products"))["c"]
    r["series"] = []
    for i in range(6, -1, -1):
        lo, hi = now - (i + 1) * D, now - i * D
        r["series"].append((await one("SELECT COUNT(*) c FROM users WHERE joined>=? AND joined<?", (lo, hi)))["c"])
    for k, t in (("views7", "view"), ("buys7", "buy"), ("search7", "search"), ("rep7", "report")):
        r[k] = (await one("SELECT COUNT(*) c FROM events WHERE type=? AND ts>=?", (t, now - 7 * D)))["c"]
    for k, days in (("stars7", 7), ("stars30", 30)):
        r[k] = (await one("SELECT COALESCE(SUM(stars),0) c FROM payments WHERE created>=?", (now - days * D,)))["c"]
    r["stars_all"] = (await one("SELECT COALESCE(SUM(stars),0) c FROM payments"))["c"]
    r["cats"] = await fetchall(
        "SELECT category, COUNT(*) n FROM products WHERE active=1 GROUP BY category ORDER BY n DESC")
    r["top_products"] = await fetchall(
        "SELECT id,title,views,buys FROM products ORDER BY views DESC LIMIT 5")
    r["top_sellers"] = await fetchall(
        "SELECT u.id,u.name,u.username,COUNT(p.id) n,COALESCE(SUM(p.views),0) v FROM products p "
        "JOIN users u ON u.id=p.seller_id GROUP BY u.id ORDER BY n DESC LIMIT 5")
    return r


async def users_export():
    return await fetchall(
        "SELECT u.*, (SELECT COUNT(*) FROM products WHERE seller_id=u.id) pc FROM users u ORDER BY joined")


async def invited_count(uid):
    return (await fetchone("SELECT COUNT(*) c FROM users WHERE ref_by=? AND adult=1", (uid,)))["c"]
