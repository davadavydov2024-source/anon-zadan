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
CREATE TABLE IF NOT EXISTS payments(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, product_id INTEGER,
  days INTEGER, stars INTEGER, created INTEGER);
"""

PRODUCT_FIELDS = {"title", "descr", "price", "address", "category",
                  "discount", "photo", "promo_until", "active"}
USER_FIELDS = {"is_admin", "banned", "adult"}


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
    await execute("UPDATE users SET username=?, name=? WHERE id=?",
                  (u.username or "", u.full_name, u.id))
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
    return await fetchone("SELECT * FROM products WHERE id=?", (pid,))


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
