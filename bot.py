import asyncio
import csv
import html
import io
import logging
import re
import time

from aiogram import Bot, Dispatcher, F, Router, BaseMiddleware
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, Command, Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton, LabeledPrice, Message, PreCheckoutQuery,
                           ReplyKeyboardMarkup)

import db
from config import BOT_TOKEN, CATEGORIES, CURRENCY, OWNER_ID, PER_PAGE

logging.basicConfig(level=logging.INFO)

# ======================= тексты =======================
AGE_TEXT = "🔞 <b>Бот только для лиц 18+.</b>\nВам уже исполнилось 18 лет?"

WELCOME = (
    "👋 <b>Добро пожаловать в маркетплейс!</b>\n\n"
    "🛍 Ищите товары, фильтруйте по цене, категории и адресу\n"
    "🏷 Следите за скидками\n"
    "➕ Выставляйте свои товары\n"
    "🚀 Продвигайте их в ТОП за ⭐ Telegram Stars\n\n"
    "⚠️ Бот и владелец <b>не ручаются</b> за сделки — мы лишь помогаем "
    "покупателю и продавцу найти друг друга. Расчёт <b>только наличными</b>."
)

DISCLAIMER = (
    "⚠️ <b>Важно перед покупкой</b>\n\n"
    "• Бот и владелец <b>не являются стороной сделки</b> и <b>не ручаются</b> за неё — "
    "мы только помогаем купить и связаться с продавцом.\n"
    "• Сделки — <b>только наличными</b> при личной встрече.\n"
    "• Проверяйте товар до оплаты, встречайтесь в людных местах.\n"
    "• Покупать могут только лица 18+.\n\n"
    "Нажимая «Понимаю и принимаю», вы соглашаетесь с этим."
)

RULES = (
    "📜 <b>Правила сервиса</b>\n\n"
    "1. Бот только для лиц 18+.\n"
    "2. Сделки — <b>только наличными</b>, при личной встрече.\n"
    "3. Бот и владелец <b>не являются стороной сделки</b> и не ручаются за товар, продавца "
    "или покупателя — мы лишь помогаем купить и связаться друг с другом.\n"
    "4. Запрещены обман, спам, подделки и всё, что запрещено законом.\n"
    "5. За нарушения — удаление объявлений и бан.\n"
    "6. Продвижение в ТОП платное (⭐ Stars) и не возвращается.\n"
    "7. Вы сами отвечаете за соблюдение законов своей страны.\n\n"
    "💬 Остались вопросы или есть жалоба? Напишите нам прямо в боте 👇"
)

POLICY_PRIV = (
    "🔒 <b>Политика конфиденциальности</b>\n\n"
    "<b>1. Какие данные мы собираем</b>\n"
    "Telegram ID, имя и username, дату регистрации и последней активности, подтверждение 18+, "
    "ваши объявления, избранное, действия в боте (просмотры, поиск, обращения) и платежи Stars.\n\n"
    "<b>2. Зачем</b>\n"
    "Для работы бота, связи покупателя и продавца, защиты от мошенничества и спама, "
    "статистики и улучшения сервиса.\n\n"
    "<b>3. Кому передаём</b>\n"
    "Мы не продаём ваши данные. Когда вы нажимаете «Купить», продавцу и покупателю "
    "передаются контакты друг друга (имя и username). Данные могут быть переданы "
    "по законному требованию уполномоченных органов.\n\n"
    "<b>4. Хранение</b>\n"
    "Данные хранятся, пока вы пользуетесь ботом. Вы можете запросить удаление данных, "
    "написав главному админу через «📜 Правила».\n\n"
    "<b>5. Ваши объявления</b>\n"
    "Информация в объявлениях (название, фото, адрес, цена) видна всем пользователям бота. "
    "Не указывайте лишних личных данных.\n\n"
    "<b>6. Изменения</b>\n"
    "Мы можем обновлять политику. Продолжая пользоваться ботом, вы соглашаетесь с актуальной версией."
)

POLICY_TERMS = (
    "📄 <b>Пользовательское соглашение</b>\n\n"
    "<b>1. Статус сервиса.</b> Бот — информационная площадка для объявлений. Владелец и бот "
    "не продают товары сами, не являются стороной сделок и не несут ответственности за "
    "качество, законность, безопасность товара и действия пользователей.\n\n"
    "<b>2. Возраст.</b> Пользоваться ботом можно только с 18 лет. Нажимая «Мне 18+», вы "
    "подтверждаете возраст.\n\n"
    "<b>3. Сделки.</b> Только наличный расчёт при личной встрече. Проверяйте товар до оплаты. "
    "Все риски сделки лежат на её участниках.\n\n"
    "<b>4. Продавцы.</b> Вы гарантируете, что вправе продавать размещаемый товар и что "
    "объявление не нарушает закон. Администрация вправе удалить любое объявление и "
    "заблокировать пользователя без объяснения причин.\n\n"
    "<b>5. Платные услуги.</b> Продвижение в ТОП оплачивается ⭐ Stars и возврату не подлежит. "
    "Бонусные минуты ТОПа не имеют денежной стоимости.\n\n"
    "<b>6. Статус «проверенный продавец»</b> означает лишь решение администрации и не является "
    "гарантией сделки.\n\n"
    "<b>7. Ответственность.</b> Используя бот, вы соглашаетесь с этими условиями и "
    "самостоятельно отвечаете за соблюдение законов вашей страны."
)

RESET_TEXTS = {"🛍 Каталог", "🔍 Поиск", "🔥 Скидки", "➕ Продать товар", "📦 Мои товары",
               "📜 Правила", "❤️ Избранное", "🎁 Рефералы", "⚙️ Админ-панель", "❌ Отмена"}


def dt(ts):
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(ts)) if ts else "—"


SORTS = {"new": "🆕 Новые", "cheap": "⬇️ Сначала дешёвые", "exp": "⬆️ Сначала дорогие"}
SORT_ORDER = ["new", "cheap", "exp"]


# ======================= утилиты =======================
def esc(s):
    return html.escape(str(s or ""))


def B(text, data=None, url=None):
    return InlineKeyboardButton(text=text, callback_data=data, url=url)


def K(*rows):
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows])


def fin_price(p):
    return round(p["price"] * (100 - p["discount"]) / 100)


def is_promo(p):
    return p["promo_until"] > time.time()


def fmt_min(m):
    m = int(m)
    h, mm = divmod(m, 60)
    dd, h = divmod(h, 24)
    parts = []
    if dd: parts.append(f"{dd} д")
    if h: parts.append(f"{h} ч")
    if mm or not parts: parts.append(f"{mm} мин")
    return " ".join(parts)


def bar(n, total, width=5):
    f = min(width, round(n / total * width)) if total else 0
    return "▰" * f + "▱" * (width - f)


LINE = "━━━━━━━━━━━━━━━"


def card(p):
    now = time.time()
    badges = []
    if is_promo(p): badges.append("🔥 ТОП")
    if p["discount"] > 0: badges.append(f"🏷 −{p['discount']}%")
    if now - p["created"] < 172800: badges.append("🆕 НОВОЕ")
    if p.get("views", 0) >= 50: badges.append("⚡ ХИТ")
    if p.get("verified"): badges.append("✅ ПРОВЕРЕННЫЙ ПРОДАВЕЦ")
    t = (" · ".join(badges) + "\n") if badges else ""
    t += f"{LINE}\n<b>{esc(p['title'])}</b>\n{LINE}\n"
    if p["discount"] > 0:
        t += (f"💰 <s>{p['price']}</s> ➜ <b>{fin_price(p)} {CURRENCY}</b>\n"
              f"🎉 Экономия: <b>{p['price'] - fin_price(p)} {CURRENCY}</b>\n")
    else:
        t += f"💰 <b>{p['price']} {CURRENCY}</b>\n"
    t += f"📂 {esc(p['category'])}\n📍 {esc(p['address'])}\n💵 Только наличные\n"
    t += f"👁 {p.get('views', 0)}"
    if p.get("favs"): t += f"  ·  ❤️ {p['favs']}"
    t += "\n"
    if is_promo(p):
        t += f"⏳ В ТОПе ещё: {fmt_min((p['promo_until'] - now) / 60)}\n"
    t += f"{LINE}\n<blockquote>{esc(p['descr'])}</blockquote>"
    if not p["active"]:
        t += "\n\n🙈 <i>Скрыт от покупателей</i>"
    return t


async def send_card(target: Message, p, kb):
    if p["photo"]:
        await target.answer_photo(p["photo"], caption=card(p), reply_markup=kb)
    else:
        await target.answer(card(p), reply_markup=kb)


async def is_adm(uid):
    u = await db.get_user(uid)
    return bool(u and u["is_admin"])


async def safe_delete(msg):
    try:
        await msg.delete()
    except Exception:
        pass


async def reset(state: FSMContext):
    flt = (await state.get_data()).get("flt")
    await state.clear()
    if flt:
        await state.update_data(flt=flt)


async def main_kb(uid):
    rows = [
        [KeyboardButton(text="🛍 Каталог"), KeyboardButton(text="🔍 Поиск")],
        [KeyboardButton(text="🔥 Скидки"), KeyboardButton(text="➕ Продать товар")],
        [KeyboardButton(text="📦 Мои товары"), KeyboardButton(text="❤️ Избранное")],
        [KeyboardButton(text="🎁 Рефералы"), KeyboardButton(text="📜 Правила")],
    ]
    if await is_adm(uid):
        rows.append([KeyboardButton(text="⚙️ Админ-панель")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


CANCEL_KB = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Отмена")]], resize_keyboard=True)
SKIP_KB = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="⏭ Пропустить")], [KeyboardButton(text="❌ Отмена")]],
    resize_keyboard=True)


async def missing_subs(bot: Bot, uid):
    miss = []
    for ch in await db.list_channels():
        try:
            m = await bot.get_chat_member(int(ch["chat_id"]), uid)
            if m.status in ("left", "kicked"):
                miss.append(ch)
        except Exception as e:
            logging.warning("sub check failed for %s: %s", ch["chat_id"], e)
    return miss


def sub_kb(miss):
    rows = [[B(f"📢 {c['title']}", url=c["link"])] for c in miss if c["link"]]
    rows.append([B("✅ Я подписался", "check_sub")])
    return K(*rows)


SUB_TEXT = "📢 <b>Для использования бота подпишитесь на каналы:</b>"


# ======================= middleware =======================
class Guard(BaseMiddleware):
    async def __call__(self, handler, event, data):
        bot: Bot = data["bot"]
        is_msg = isinstance(event, Message)
        if is_msg:
            if event.successful_payment:
                return await handler(event, data)
            if event.chat.type != "private":
                return
        elif event.message is None:
            return await handler(event, data)
        user = event.from_user
        if user is None:
            return await handler(event, data)
        await db.upsert_user(user)
        u = await db.get_user(user.id)
        cb = None if is_msg else event.data

        if is_msg and event.text and event.text.startswith("/start ") and not u["adult"] and not u["ref_by"]:
            arg = event.text.split(maxsplit=1)[1]
            if arg.startswith("ref") and arg[3:].isdigit():
                rid = int(arg[3:])
                if rid != user.id and await db.get_user(rid):
                    await db.set_user(user.id, "ref_by", rid)
                    u = await db.get_user(user.id)

        async def reply(text, kb=None):
            if is_msg:
                await event.answer(text, reply_markup=kb)
            else:
                await event.message.answer(text, reply_markup=kb)
                await event.answer()

        if u["banned"]:
            await reply("🚫 Вы заблокированы.")
            return
        if not u["adult"]:
            if cb in ("adult_yes", "adult_no"):
                return await handler(event, data)
            await reply(AGE_TEXT, K([B("✅ Да, мне 18+", "adult_yes"), B("❌ Нет", "adult_no")]))
            return
        if not u["is_admin"]:
            miss = await missing_subs(bot, user.id)
            if miss:
                if cb == "check_sub":
                    await event.answer("❗ Вы ещё не подписались на все каналы", show_alert=True)
                else:
                    await reply(SUB_TEXT, sub_kb(miss))
                return
        # любое меню/команда/«Отмена» всегда сбрасывает текущий режим ввода
        if is_msg and event.text and (event.text in RESET_TEXTS or event.text.startswith("/")):
            st = data.get("state")
            if st:
                await reset(st)
        return await handler(event, data)


class IsAdmin(Filter):
    async def __call__(self, event):
        return await is_adm(event.from_user.id)


user = Router()
admin = Router()
admin.message.filter(IsAdmin())
admin.callback_query.filter(IsAdmin())


# ======================= состояния =======================
class AddP(StatesGroup):
    title = State(); descr = State(); price = State(); addr = State()
    cat = State(); photo = State(); disc = State()


class Sup(StatesGroup):
    msg = State(); reply = State()


class Edit(StatesGroup):
    value = State()


class Flt(StatesGroup):
    q = State(); addr = State(); price = State()


class Adm(StatesGroup):
    find = State(); addadm = State(); addch = State(); price = State(); bc = State()
    mins = State(); mgr = State()


# ======================= старт / возраст / подписка =======================
async def show_menu(msg: Message, uid):
    await msg.answer(WELCOME, reply_markup=await main_kb(uid))


@user.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await reset(state)
    await show_menu(m, m.from_user.id)


@user.callback_query(F.data == "adult_no")
async def adult_no(cb: CallbackQuery):
    await cb.message.edit_text("⛔ Доступ закрыт. Бот только для лиц 18+.")
    await cb.answer()


@user.callback_query(F.data == "adult_yes")
async def adult_yes(cb: CallbackQuery, bot: Bot):
    me = await db.get_user(cb.from_user.id)
    first = not me["adult"]
    await db.set_user(cb.from_user.id, "adult", 1)
    if first and me["ref_by"]:
        rid = me["ref_by"]
        await db.execute("UPDATE users SET bonus_min=bonus_min+30 WHERE id=?", (rid,))
        n = await db.invited_count(rid)
        msg = f"🎁 По вашей ссылке пришёл друг! <b>+30 минут ТОПа</b>\n👥 Приглашено: {n}"
        if n % 5 == 0:
            await db.execute("UPDATE users SET bonus_min=bonus_min+60 WHERE id=?", (rid,))
            msg += f"\n🏆 <b>Мега-бонус за {n} друзей: +1 час ТОПа!</b>"
        try:
            await bot.send_message(rid, msg)
        except Exception:
            pass
    await safe_delete(cb.message)
    if not await is_adm(cb.from_user.id):
        miss = await missing_subs(bot, cb.from_user.id)
        if miss:
            await cb.message.answer(SUB_TEXT, reply_markup=sub_kb(miss))
            await cb.answer()
            return
    await show_menu(cb.message, cb.from_user.id)
    await cb.answer()


@user.callback_query(F.data == "check_sub")
async def check_sub(cb: CallbackQuery):
    await safe_delete(cb.message)
    await show_menu(cb.message, cb.from_user.id)
    await cb.answer("✅ Готово!")


@user.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer()


@user.callback_query(F.data == "close")
async def close(cb: CallbackQuery):
    await safe_delete(cb.message)
    await cb.answer()


@user.message(F.text == "❌ Отмена")
async def cancel(m: Message, state: FSMContext):
    await reset(state)
    await m.answer("Отменено.", reply_markup=await main_kb(m.from_user.id))


async def is_staff(uid):
    if uid == OWNER_ID or await is_adm(uid):
        return True
    mid = await db.get_setting("manager_id")
    return bool(mid and str(uid) == mid)


async def rules_kb():
    mid = await db.get_setting("manager_id")
    mgr = "🧑‍💼 Менеджер — вопросы и помощь" if mid else "🧑‍💼 Менеджер (ответит главный админ)"
    return K([B("👑 Написать главному админу", "sup:owner")],
             [B(mgr, "sup:mgr")],
             [B("🔒 Политика конфиденциальности", "pol:priv")],
             [B("📄 Пользовательское соглашение", "pol:terms")])


@user.message(F.text == "📜 Правила")
async def rules(m: Message, state: FSMContext):
    await reset(state)
    await m.answer(RULES, reply_markup=await rules_kb())


@user.callback_query(F.data.startswith("pol:"))
async def policy(cb: CallbackQuery):
    await cb.message.answer(POLICY_PRIV if cb.data == "pol:priv" else POLICY_TERMS,
                            reply_markup=K([B("✖️ Закрыть", "close")]))
    await cb.answer()


@user.callback_query(F.data.startswith("sup:"))
async def sup_start(cb: CallbackQuery, state: FSMContext):
    kind = cb.data.split(":")[1]
    await reset(state)
    await state.set_state(Sup.msg)
    await state.update_data(sup_to=kind)
    who = "главному админу" if kind == "owner" else "менеджеру"
    await cb.message.answer(f"✍️ Напишите сообщение {who} (текст или фото) — оно будет доставлено, "
                            "ответ придёт сюда, в бот.", reply_markup=CANCEL_KB)
    await cb.answer()


@user.message(Sup.msg)
async def sup_send(m: Message, state: FSMContext, bot: Bot):
    kind = (await state.get_data()).get("sup_to", "owner")
    uid = m.from_user.id
    recent = await db.fetchone("SELECT COUNT(*) c FROM events WHERE user_id=? AND type='support' AND ts>=?",
                               (uid, int(time.time()) - 600))
    if recent["c"] >= 5:
        await reset(state)
        return await m.answer("⏳ Слишком много обращений. Подождите несколько минут.",
                              reply_markup=await main_kb(uid))
    mid = await db.get_setting("manager_id")
    target = int(mid) if (kind == "mgr" and mid) else OWNER_ID
    me = await db.get_user(uid)
    who = "менеджеру" if target != OWNER_ID else "главному админу"
    try:
        await bot.send_message(
            target, f"📩 <b>Обращение {who}</b>\nОт: {contact(me)}\nID: <code>{uid}</code>",
            reply_markup=K([B("↩️ Ответить", f"rp:{uid}")], [B("👤 Профиль", f"au:{uid}")]))
        await m.copy_to(target)
        await db.log_event(uid, "support")
        ok = True
    except Exception:
        ok = False
    await reset(state)
    await m.answer("✅ Сообщение отправлено! Ответ придёт сюда." if ok else
                   "❌ Не удалось доставить сообщение. Попробуйте позже.",
                   reply_markup=await main_kb(uid))


@user.callback_query(F.data.startswith("rp:"))
async def rp_start(cb: CallbackQuery, state: FSMContext):
    if not await is_staff(cb.from_user.id):
        return await cb.answer("Нет доступа", show_alert=True)
    await reset(state)
    await state.set_state(Sup.reply)
    await state.update_data(rp_uid=int(cb.data.split(":")[1]))
    await cb.message.answer("✍️ Напишите ответ пользователю (текст или фото):", reply_markup=CANCEL_KB)
    await cb.answer()


@user.message(Sup.reply)
async def rp_send(m: Message, state: FSMContext, bot: Bot):
    uid = (await state.get_data())["rp_uid"]
    kind = "owner" if m.from_user.id == OWNER_ID else "mgr"
    try:
        await bot.send_message(uid, "💬 <b>Ответ поддержки:</b>",
                               reply_markup=K([B("✍️ Ответить", f"sup:{kind}")]))
        await m.copy_to(uid)
        text = "✅ Ответ отправлен."
    except Exception:
        text = "❌ Не удалось отправить (пользователь заблокировал бота?)."
    await reset(state)
    await m.answer(text, reply_markup=await main_kb(m.from_user.id))


# ======================= каталог / поиск / фильтры =======================
def flt_text(f):
    parts = []
    if f.get("q"): parts.append(f"🔎 «{esc(f['q'])}»")
    if f.get("addr"): parts.append(f"📍 {esc(f['addr'])}")
    if f.get("cat"): parts.append(f"📂 {esc(f['cat'])}")
    if f.get("pmin") is not None or f.get("pmax") is not None:
        parts.append(f"💰 {f.get('pmin') or 0}–{f.get('pmax') or '∞'} {CURRENCY}")
    if f.get("disc"): parts.append("🏷 только со скидкой")
    parts.append(SORTS[f.get("sort", "new")])
    return " · ".join(parts)


MY_PER = 5


async def render_my(uid, page):
    now = int(time.time())
    items, total = await db.search({"seller_id": uid, "all": True}, page, MY_PER)
    pages = max(1, -(-total // MY_PER))
    st = await db.fetchone(
        "SELECT COALESCE(SUM(views),0) v, COALESCE(SUM(promo_until>?),0) t FROM products WHERE seller_id=?",
        (now, uid))
    me = await db.get_user(uid)
    text = ("📦 <b>Мои товары</b>\n━━━━━━━━━━━━━━━\n"
            f"Всего: <b>{total}</b> · 🔥 в ТОПе: <b>{st['t']}</b> · 👁 просмотров: <b>{st['v']}</b>\n"
            f"💎 Бонусное время ТОПа: <b>{fmt_min(me['bonus_min'])}</b>\n")
    rows = []
    if not items:
        text += "\nУ вас пока нет товаров. Нажмите «➕ Добавить товар»."
    for i, p in enumerate(items):
        n = page * MY_PER + i + 1
        if not p["active"]:
            status = "🙈 скрыт от покупателей"
        elif is_promo(p):
            status = f"🔥 в ТОПе ещё {fmt_min((p['promo_until'] - now) / 60)}"
        else:
            status = "⚪ без ТОПа"
        price = f"{fin_price(p)} {CURRENCY}" + (f" (−{p['discount']}%)" if p["discount"] else "")
        text += (f"\n<b>{n}. {esc(p['title'][:40])}</b>\n"
                 f"   💰 {price} · 👁 {p['views']} · 🛒 {p['buys']}\n   {status}\n")
        rows.append([B(f"👁 {n}", f"p:{p['id']}"), B(f"✏️ {n}", f"ed:{p['id']}"),
                     B(f"🚀 Буст {n}", f"promo:{p['id']}"), B(f"🗑 {n}", f"del:{p['id']}")])
    if items:
        text += "\n👁 открыть · ✏️ изменить · 🚀 продвинуть в ТОП · 🗑 удалить"
    nav = []
    if page > 0: nav.append(B("◀️", f"mpg:{page-1}"))
    nav.append(B(f"{page+1}/{pages}", "noop"))
    if page < pages - 1: nav.append(B("▶️", f"mpg:{page+1}"))
    rows.append(nav)
    rows.append([B("➕ Добавить товар", "my:add"), B("🔄 Обновить", f"mpg:{page}")])
    return text, K(*rows)


@user.callback_query(F.data == "my:add")
async def my_add(cb: CallbackQuery, state: FSMContext):
    await begin_add(cb.message, state)
    await cb.answer()


async def render(kind, uid, flt, page):
    if kind == "my":
        return await render_my(uid, page)
    if kind == "fav":
        f, pre = {"fav_uid": uid}, "fpg"
    elif kind == "adm":
        f, pre = {"all": True}, "apg"
    else:
        f, pre = dict(flt), "pg"
    items, total = await db.search(f, page)
    pages = max(1, -(-total // PER_PAGE))
    rows = []
    for p in items:
        mark = ("🔥 " if is_promo(p) else "") + ("🆕 " if time.time() - p["created"] < 172800 else "")
        d = f" −{p['discount']}%" if p["discount"] else ""
        hid = "🙈 " if not p["active"] else ""
        rows.append([B(f"{hid}{mark}{p['title'][:28]} — {fin_price(p)}{CURRENCY}{d}", f"p:{p['id']}")])
    nav = []
    if page > 0: nav.append(B("◀️", f"{pre}:{page-1}"))
    nav.append(B(f"{page+1}/{pages}", "noop"))
    if page < pages - 1: nav.append(B("▶️", f"{pre}:{page+1}"))
    rows.append(nav)
    if kind == "cat":
        rows.append([B("🎛 Фильтры", "flt"), B("🧹 Сбросить", "fr")])
        title = f"🛍 <b>Каталог</b> — найдено: {total}\n{flt_text(flt)}"
    elif kind == "my":
        title = f"📦 <b>Мои товары</b> — {total}"
    elif kind == "fav":
        title = f"❤️ <b>Избранное</b> — {total}"
    else:
        rows.append([B("➕ Создать товар", "adm:new"), B("◀️ Назад", "adm")])
        title = f"📦 <b>Все товары</b> — {total}"
    if not items:
        title += "\n\nНичего не найдено 🤷"
    return title, K(*rows)


async def send_list(msg: Message, uid, state, kind="cat", page=0, edit=False):
    flt = (await state.get_data()).get("flt", {})
    text, kb = await render(kind, uid, flt, page)
    if edit:
        try:
            await msg.edit_text(text, reply_markup=kb)
        except TelegramBadRequest:
            pass
    else:
        await msg.answer(text, reply_markup=kb)


@user.message(F.text == "🛍 Каталог")
async def catalog(m: Message, state: FSMContext):
    await reset(state)
    await state.update_data(flt={})
    await send_list(m, m.from_user.id, state)


@user.message(F.text == "🔥 Скидки")
async def discounts(m: Message, state: FSMContext):
    await reset(state)
    await state.update_data(flt={"disc": True, "sort": "new"})
    await send_list(m, m.from_user.id, state)


@user.message(F.text == "🔍 Поиск")
async def search_menu(m: Message, state: FSMContext):
    await reset(state)
    flt = (await state.get_data()).get("flt", {})
    await m.answer(
        "🔍 <b>Поиск</b>\nПросто напишите название, адрес или район — найду по всему сразу.\n"
        "Или настройте фильтры:", reply_markup=flt_kb(flt))


@user.message(F.text == "📦 Мои товары")
async def my_products(m: Message, state: FSMContext):
    await reset(state)
    await send_list(m, m.from_user.id, state, kind="my")


@user.message(F.text == "❤️ Избранное")
async def favorites(m: Message, state: FSMContext):
    await reset(state)
    await send_list(m, m.from_user.id, state, kind="fav")


async def ref_screen(uid, bot):
    me = await db.get_user(uid)
    uname = (await bot.get_me()).username
    n = await db.invited_count(uid)
    to_next = 5 - n % 5
    text = (
        "🎁 <b>Бонусы и рефералы</b>\n━━━━━━━━━━━━━━━\n"
        "👫 За каждого друга по вашей ссылке (после подтверждения 18+):\n"
        "   • <b>+30 минут ТОПа</b>\n"
        "   • каждый 5-й друг — ещё <b>+1 час</b> сверху\n"
        "📅 Каждый день — бесплатный бонус <b>+10 минут</b>\n\n"
        f"🔗 Ваша ссылка:\n<code>https://t.me/{uname}?start=ref{uid}</code>\n\n"
        f"👥 Приглашено: <b>{n}</b>\n"
        f"🏆 До мега-бонуса: {bar(n % 5, 5)} ещё {to_next}\n"
        f"💎 Бонусный баланс: <b>{fmt_min(me['bonus_min'])}</b>\n\n"
        "Тратится в «📦 Мои товары» → товар → «🚀 Продвинуть в ТОП».")
    ready = time.time() - me["daily_ts"] >= 86400
    kb = K([B("🎁 Забрать ежедневный бонус (+10 мин)" if ready else "⏳ Ежедневный бонус уже получен", "daily")],
           [B("📦 Потратить на мой товар", "mpg:0")])
    return text, kb


@user.message(F.text == "🎁 Рефералы")
async def referrals(m: Message, state: FSMContext, bot: Bot):
    await reset(state)
    text, kb = await ref_screen(m.from_user.id, bot)
    await m.answer(text, reply_markup=kb)


@user.callback_query(F.data == "daily")
async def daily(cb: CallbackQuery, bot: Bot):
    me = await db.get_user(cb.from_user.id)
    now = int(time.time())
    if now - me["daily_ts"] < 86400:
        wait = 86400 - (now - me["daily_ts"])
        return await cb.answer(f"Следующий бонус через {fmt_min(wait // 60 + 1)}", show_alert=True)
    await db.execute("UPDATE users SET bonus_min=bonus_min+10, daily_ts=? WHERE id=?", (now, cb.from_user.id))
    text, kb = await ref_screen(cb.from_user.id, bot)
    try:
        await cb.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest:
        pass
    await cb.answer("🎁 +10 минут ТОПа!")


@user.callback_query(F.data.regexp(r"^(pg|mpg|apg|fpg):(\d+)$"))
async def paging(cb: CallbackQuery, state: FSMContext):
    pre, page = cb.data.split(":")
    kind = {"pg": "cat", "mpg": "my", "apg": "adm", "fpg": "fav"}[pre]
    if kind == "adm" and not await is_adm(cb.from_user.id):
        return await cb.answer()
    await send_list(cb.message, cb.from_user.id, state, kind, int(page), edit=True)
    await cb.answer()


def flt_kb(f):
    return K(
        [B("📂 Категория", "flt:cat"), B("💰 Цена", "flt:price")],
        [B("📍 Адрес", "flt:addr"), B("🔎 Название", "flt:q")],
        [B(("✅ " if f.get("disc") else "▫️ ") + "Только скидки", "flt:disc")],
        [B(SORTS[f.get("sort", "new")], "flt:sort")],
        [B("📋 Показать результаты", "pg:0")],
    )


@user.callback_query(F.data == "flt")
async def flt_open(cb: CallbackQuery, state: FSMContext):
    f = (await state.get_data()).get("flt", {})
    try:
        await cb.message.edit_text(f"🎛 <b>Фильтры</b>\n{flt_text(f)}", reply_markup=flt_kb(f))
    except TelegramBadRequest:
        pass
    await cb.answer()


@user.callback_query(F.data == "fr")
async def flt_reset(cb: CallbackQuery, state: FSMContext):
    await state.update_data(flt={})
    await send_list(cb.message, cb.from_user.id, state, edit=True)
    await cb.answer("Сброшено")


@user.callback_query(F.data.startswith("flt:"))
async def flt_action(cb: CallbackQuery, state: FSMContext):
    act = cb.data.split(":")[1]
    f = dict((await state.get_data()).get("flt", {}))
    if act == "disc":
        f["disc"] = not f.get("disc")
    elif act == "sort":
        f["sort"] = SORT_ORDER[(SORT_ORDER.index(f.get("sort", "new")) + 1) % 3]
    elif act == "cat":
        rows = [[B(c, f"fc:{i}")] for i, c in enumerate(CATEGORIES)]
        rows.append([B("Любая", "fc:all")])
        await cb.message.edit_text("📂 Выберите категорию:", reply_markup=K(*rows))
        return await cb.answer()
    else:
        prompts = {
            "price": ("💰 Введите цену: <code>100-500</code>, <code>до 500</code> или <code>от 100</code>", Flt.price),
            "addr": ("📍 Введите адрес, город или район:", Flt.addr),
            "q": ("🔎 Введите название товара:", Flt.q),
        }
        text, st = prompts[act]
        await state.set_state(st)
        await cb.message.answer(text, reply_markup=CANCEL_KB)
        return await cb.answer()
    await state.update_data(flt=f)
    await cb.message.edit_text(f"🎛 <b>Фильтры</b>\n{flt_text(f)}", reply_markup=flt_kb(f))
    await cb.answer()


@user.callback_query(F.data.startswith("fc:"))
async def flt_cat(cb: CallbackQuery, state: FSMContext):
    v = cb.data.split(":")[1]
    f = dict((await state.get_data()).get("flt", {}))
    if v == "all":
        f.pop("cat", None)
    else:
        f["cat"] = CATEGORIES[int(v)]
    await state.update_data(flt=f)
    await cb.message.edit_text(f"🎛 <b>Фильтры</b>\n{flt_text(f)}", reply_markup=flt_kb(f))
    await cb.answer()


def parse_price(t):
    t = t.lower().replace(" ", "")
    nums = [int(x) for x in re.findall(r"\d+", t)]
    if not nums:
        return None
    if t.startswith("от"): return (nums[0], None)
    if len(nums) >= 2 and not t.startswith("до"): return (min(nums[:2]), max(nums[:2]))
    return (None, nums[0])


async def flt_input(m: Message, state: FSMContext, key):
    f = dict((await state.get_data()).get("flt", {}))
    if key == "price":
        r = parse_price(m.text)
        if not r:
            return await m.answer("Не понял. Пример: <code>100-500</code>")
        f["pmin"], f["pmax"] = r
    else:
        f[key] = m.text.strip()[:100]
    await state.clear()
    await state.update_data(flt=f)
    await db.log_event(m.from_user.id, "search")
    await m.answer("✅ Применено", reply_markup=await main_kb(m.from_user.id))
    await send_list(m, m.from_user.id, state)


@user.message(Flt.price, F.text)
async def flt_price(m: Message, state: FSMContext): await flt_input(m, state, "price")


@user.message(Flt.addr, F.text)
async def flt_addr(m: Message, state: FSMContext): await flt_input(m, state, "addr")


@user.message(Flt.q, F.text)
async def flt_q(m: Message, state: FSMContext): await flt_input(m, state, "q")


# ======================= карточка товара =======================
async def can_edit(uid, p):
    return p["seller_id"] == uid or await is_adm(uid)


async def product_kb(p, uid):
    adm = await is_adm(uid)
    own = p["seller_id"] == uid
    rows = []
    if not own:
        fav = await db.is_fav(uid, p["id"])
        rows.append([B("🛒 Купить", f"buy:{p['id']}"),
                     B("❤️ В избранном" if fav else "🤍 В избранное", f"fav:{p['id']}")])
    if own or adm:
        rows.append([B("✏️ Изменить", f"ed:{p['id']}"), B("🗑 Удалить", f"del:{p['id']}")])
    if own:
        rows.append([B("🚀 Продвинуть в ТОП", f"promo:{p['id']}")])
    if adm:
        rows.append([B("🚀 ТОП 7 дн. бесплатно", f"apromo:{p['id']}:7"),
                     B("👤 Продавец", f"au:{p['seller_id']}")])
    if not own:
        rows.append([B("🚩 Пожаловаться", f"rep:{p['id']}")])
    rows.append([B("✖️ Закрыть", "close")])
    return K(*rows)


@user.callback_query(F.data.startswith("fav:"))
async def fav_toggle(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if not p:
        return await cb.answer("Товар не найден", show_alert=True)
    state_now = await db.toggle_fav(cb.from_user.id, pid)
    try:
        await cb.message.edit_reply_markup(reply_markup=await product_kb(p, cb.from_user.id))
    except TelegramBadRequest:
        pass
    await cb.answer("❤️ Добавлено в избранное" if state_now else "Убрано из избранного")


@user.callback_query(F.data.startswith("rep:"))
async def report(cb: CallbackQuery, bot: Bot):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if not p:
        return await cb.answer("Товар не найден", show_alert=True)
    if await db.event_exists(cb.from_user.id, "report", pid):
        return await cb.answer("Вы уже отправляли жалобу на этот товар", show_alert=True)
    await db.log_event(cb.from_user.id, "report", pid)
    rep = await db.get_user(cb.from_user.id)
    for a in await db.list_admins():
        try:
            await bot.send_message(
                a["id"], f"🚩 <b>Жалоба на товар</b> #{pid} «{esc(p['title'])}»\n"
                f"От: {contact(rep)}\nПродавец ID: <code>{p['seller_id']}</code>",
                reply_markup=K([B("👁 Открыть", f"p:{pid}"), B("🗑 Удалить", f"del:{pid}")],
                               [B("🚫 Забанить продавца", f"ban:{p['seller_id']}")]))
        except Exception:
            pass
    await cb.answer("🚩 Жалоба отправлена администраторам", show_alert=True)


@user.callback_query(F.data.regexp(r"^p:\d+$"))
async def open_product(cb: CallbackQuery):
    p = await db.get_product(int(cb.data.split(":")[1]))
    if not p:
        return await cb.answer("Товар не найден", show_alert=True)
    if not p["active"] and not await can_edit(cb.from_user.id, p):
        return await cb.answer("Товар недоступен", show_alert=True)
    if p["seller_id"] != cb.from_user.id:
        await db.execute("UPDATE products SET views=views+1 WHERE id=?", (p["id"],))
        await db.log_event(cb.from_user.id, "view", p["id"])
        p["views"] += 1
    p["favs"] = await db.fav_count(p["id"])
    await send_card(cb.message, p, await product_kb(p, cb.from_user.id))
    await cb.answer()


# ======================= покупка =======================
@user.callback_query(F.data.startswith("buy:"))
async def buy(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    await cb.message.answer(DISCLAIMER, reply_markup=K(
        [B("✅ Понимаю и принимаю", f"buyok:{pid}")], [B("❌ Отмена", "close")]))
    await cb.answer()


def contact(u):
    link = f"<a href='tg://user?id={u['id']}'>{esc(u['name'])}</a>"
    if u["username"]:
        link += f" (@{esc(u['username'])})"
    return link


@user.callback_query(F.data.startswith("buyok:"))
async def buy_ok(cb: CallbackQuery, bot: Bot):
    p = await db.get_product(int(cb.data.split(":")[1]))
    if not p or not p["active"]:
        return await cb.answer("Товар недоступен", show_alert=True)
    seller = await db.get_user(p["seller_id"])
    buyer = await db.get_user(cb.from_user.id)
    if p["seller_id"] == cb.from_user.id:
        return await cb.answer("Это ваш товар", show_alert=True)
    await safe_delete(cb.message)
    await db.execute("UPDATE products SET buys=buys+1 WHERE id=?", (p["id"],))
    await db.log_event(cb.from_user.id, "buy", p["id"])
    sent = True
    try:
        await bot.send_message(
            p["seller_id"],
            f"🛒 <b>Новый покупатель!</b>\nТовар: <b>{esc(p['title'])}</b> — {fin_price(p)} {CURRENCY}\n"
            f"Покупатель: {contact(buyer)}\n\n"
            "Свяжитесь и договоритесь о встрече. Только наличные. "
            "Бот и владелец за сделку не ручаются.")
    except Exception:
        sent = False
    text = (f"✅ Продавец: {contact(seller)}\n📍 {esc(p['address'])}\n"
            f"💰 {fin_price(p)} {CURRENCY} наличными\n\n")
    text += ("Мы уведомили продавца — он напишет вам, либо напишите ему сами."
             if sent else "Продавец не получил уведомление — напишите ему сами.")
    text += "\n\n⚠️ Бот и владелец не ручаются за сделку."
    await cb.message.answer(text)
    await cb.answer()


# ======================= создание товара =======================
async def begin_add(msg: Message, state: FSMContext):
    await reset(state)
    await state.set_state(AddP.title)
    await msg.answer("➕ <b>Новый товар</b>\n\n1/7 Введите название:", reply_markup=CANCEL_KB)


@user.message(F.text == "➕ Продать товар")
async def add_start(m: Message, state: FSMContext):
    await begin_add(m, state)


@user.message(AddP.title, F.text)
async def ap_title(m: Message, state: FSMContext):
    await state.update_data(title=m.text.strip()[:60])
    await state.set_state(AddP.descr)
    await m.answer("2/7 Введите описание (до 600 символов):")


@user.message(AddP.descr, F.text)
async def ap_descr(m: Message, state: FSMContext):
    await state.update_data(descr=m.text.strip()[:600])
    await state.set_state(AddP.price)
    await m.answer(f"3/7 Цена в {CURRENCY} (числом):")


@user.message(AddP.price, F.text)
async def ap_price(m: Message, state: FSMContext):
    n = re.sub(r"\D", "", m.text)
    if not n or int(n) <= 0:
        return await m.answer("Введите цену числом, например 1500")
    await state.update_data(price=int(n))
    await state.set_state(AddP.addr)
    await m.answer("4/7 Адрес / город / район (где можно забрать):")


@user.message(AddP.addr, F.text)
async def ap_addr(m: Message, state: FSMContext):
    await state.update_data(address=m.text.strip()[:100])
    await state.set_state(AddP.cat)
    await m.answer("5/7 Выберите категорию:", reply_markup=K(
        *[[B(c, f"ac:{i}")] for i, c in enumerate(CATEGORIES)]))


@user.callback_query(AddP.cat, F.data.startswith("ac:"))
async def ap_cat(cb: CallbackQuery, state: FSMContext):
    await state.update_data(category=CATEGORIES[int(cb.data.split(":")[1])])
    await state.set_state(AddP.photo)
    await safe_delete(cb.message)
    await cb.message.answer("6/7 Отправьте фото товара:", reply_markup=SKIP_KB)
    await cb.answer()


async def ask_disc(m: Message, state: FSMContext):
    await state.set_state(AddP.disc)
    await m.answer("7/7 Скидка в % (0–90). Если без скидки — «Пропустить»:", reply_markup=SKIP_KB)


@user.message(AddP.photo, F.photo)
async def ap_photo(m: Message, state: FSMContext):
    await state.update_data(photo=m.photo[-1].file_id)
    await ask_disc(m, state)


@user.message(AddP.photo, F.text == "⏭ Пропустить")
async def ap_photo_skip(m: Message, state: FSMContext):
    await state.update_data(photo=None)
    await ask_disc(m, state)


@user.message(AddP.photo)
async def ap_photo_bad(m: Message):
    await m.answer("Пришлите фото или нажмите «Пропустить».")


@user.message(AddP.disc, F.text)
async def ap_disc(m: Message, state: FSMContext):
    if m.text == "⏭ Пропустить":
        d = 0
    else:
        n = re.sub(r"\D", "", m.text)
        if not n or not 0 <= int(n) <= 90:
            return await m.answer("Введите число от 0 до 90")
        d = int(n)
    data = await state.get_data()
    pid = await db.add_product({
        "seller_id": m.from_user.id, "title": data["title"], "descr": data["descr"],
        "price": data["price"], "address": data["address"], "category": data["category"],
        "photo": data.get("photo"), "discount": d})
    await reset(state)
    await m.answer("✅ Товар опубликован! Чтобы он был выше всех — продвиньте его в ТОП 🚀",
                   reply_markup=await main_kb(m.from_user.id))
    p = await db.get_product(pid)
    await send_card(m, p, await product_kb(p, m.from_user.id))


# ======================= редактирование / удаление =======================
FIELDS = {"title": "Название", "descr": "Описание", "price": "Цена", "address": "Адрес",
          "category": "Категория", "discount": "Скидка", "photo": "Фото"}


@user.callback_query(F.data.startswith("ed:"))
async def ed_menu(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if not p or not await can_edit(cb.from_user.id, p):
        return await cb.answer("Нет доступа", show_alert=True)
    rows = [[B(v, f"edf:{pid}:{k}")] for k, v in FIELDS.items()]
    rows.append([B("🙈 Показать/скрыть", f"edf:{pid}:active")])
    rows.append([B("✖️ Закрыть", "close")])
    await cb.message.answer("✏️ Что изменить?", reply_markup=K(*rows))
    await cb.answer()


@user.callback_query(F.data.startswith("edf:"))
async def ed_field(cb: CallbackQuery, state: FSMContext):
    _, pid, field = cb.data.split(":")
    pid = int(pid)
    p = await db.get_product(pid)
    if not p or not await can_edit(cb.from_user.id, p):
        return await cb.answer("Нет доступа", show_alert=True)
    if field == "active":
        await db.update_product(pid, "active", 0 if p["active"] else 1)
        await safe_delete(cb.message)
        return await cb.answer("Скрыт" if p["active"] else "Показан", show_alert=True)
    if field == "category":
        await cb.message.edit_text("Выберите категорию:", reply_markup=K(
            *[[B(c, f"eca:{pid}:{i}")] for i, c in enumerate(CATEGORIES)]))
        return await cb.answer()
    await state.set_state(Edit.value)
    await state.update_data(pid=pid, field=field)
    hint = {"price": "числом", "discount": "числом 0–90 (0 — убрать скидку)", "photo": "отправьте фото"}.get(field, "текстом")
    await cb.message.answer(f"Введите новое значение — {FIELDS[field].lower()} ({hint}):", reply_markup=CANCEL_KB)
    await cb.answer()


@user.callback_query(F.data.startswith("eca:"))
async def ed_cat(cb: CallbackQuery):
    _, pid, i = cb.data.split(":")
    p = await db.get_product(int(pid))
    if not p or not await can_edit(cb.from_user.id, p):
        return await cb.answer("Нет доступа", show_alert=True)
    await db.update_product(int(pid), "category", CATEGORIES[int(i)])
    await safe_delete(cb.message)
    await cb.answer("✅ Сохранено", show_alert=True)


async def ed_save(m: Message, state: FSMContext, value):
    d = await state.get_data()
    await db.update_product(d["pid"], d["field"], value)
    await reset(state)
    await m.answer("✅ Сохранено", reply_markup=await main_kb(m.from_user.id))
    p = await db.get_product(d["pid"])
    await send_card(m, p, await product_kb(p, m.from_user.id))


@user.message(Edit.value, F.photo)
async def ed_photo(m: Message, state: FSMContext):
    if (await state.get_data())["field"] != "photo":
        return await m.answer("Нужен текст, не фото.")
    await ed_save(m, state, m.photo[-1].file_id)


@user.message(Edit.value, F.text)
async def ed_text(m: Message, state: FSMContext):
    field = (await state.get_data())["field"]
    t = m.text.strip()
    if field == "photo":
        return await m.answer("Отправьте фото.")
    if field in ("price", "discount"):
        n = re.sub(r"\D", "", t)
        if not n:
            return await m.answer("Нужно число.")
        n = int(n)
        if field == "price" and n <= 0:
            return await m.answer("Цена должна быть больше 0.")
        if field == "discount" and n > 90:
            return await m.answer("Скидка 0–90.")
        return await ed_save(m, state, n)
    limit = {"title": 60, "descr": 600, "address": 100}[field]
    await ed_save(m, state, t[:limit])


@user.callback_query(F.data.startswith("del:"))
async def del_ask(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if not p or not await can_edit(cb.from_user.id, p):
        return await cb.answer("Нет доступа", show_alert=True)
    await cb.message.answer(f"🗑 Удалить «{esc(p['title'])}»?", reply_markup=K(
        [B("✅ Да, удалить", f"delc:{pid}"), B("❌ Нет", "close")]))
    await cb.answer()


@user.callback_query(F.data.startswith("delc:"))
async def del_ok(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if p and await can_edit(cb.from_user.id, p):
        await db.delete_product(pid)
    await safe_delete(cb.message)
    await cb.answer("🗑 Удалено", show_alert=True)


# ======================= продвижение за Stars =======================
async def promo_prices():
    return {d: int(await db.get_setting(f"promo_{d}", 100)) for d in (1, 3, 7)}


@user.callback_query(F.data.startswith("promo:"))
async def promo_menu(cb: CallbackQuery):
    pid = int(cb.data.split(":")[1])
    p = await db.get_product(pid)
    if not p or p["seller_id"] != cb.from_user.id:
        return await cb.answer("Нет доступа", show_alert=True)
    pr = await promo_prices()
    me = await db.get_user(cb.from_user.id)
    have = me["bonus_min"]
    bonus = []
    if have > 0:
        if have > 30:
            bonus.append([B("🎁 Потратить 30 мин", f"bonus:{pid}:30")])
        bonus.append([B(f"🎁 Потратить всё ({fmt_min(have)})", f"bonus:{pid}:all")])
    await cb.message.answer(
        "🚀 <b>Продвижение в ТОП</b>\nТовар с пометкой 🔥 всегда показывается выше остальных "
        "в каталоге и поиске.\nОплата в ⭐ Telegram Stars:",
        reply_markup=K(*bonus, *[[B(f"{d} дн. — {s} ⭐", f"buyp:{pid}:{d}")] for d, s in pr.items()],
                       [B("✖️ Закрыть", "close")]))
    await cb.answer()


@user.callback_query(F.data.startswith("bonus:"))
async def use_bonus(cb: CallbackQuery):
    _, pid, amt = cb.data.split(":")
    p = await db.get_product(int(pid))
    if not p or p["seller_id"] != cb.from_user.id:
        return await cb.answer("Нет доступа", show_alert=True)
    me = await db.get_user(cb.from_user.id)
    have = me["bonus_min"]
    if have <= 0:
        return await cb.answer("Бонусного времени нет", show_alert=True)
    use = have if amt == "all" else min(int(amt), have)
    await db.set_user(cb.from_user.id, "bonus_min", have - use)
    await db.update_product(int(pid), "promo_until", max(int(time.time()), p["promo_until"]) + use * 60)
    await safe_delete(cb.message)
    await cb.answer(f"🔥 ТОП продлён на {fmt_min(use)}!", show_alert=True)


@user.callback_query(F.data.startswith("buyp:"))
async def promo_buy(cb: CallbackQuery):
    _, pid, days = cb.data.split(":")
    p = await db.get_product(int(pid))
    if not p or p["seller_id"] != cb.from_user.id:
        return await cb.answer("Нет доступа", show_alert=True)
    stars = (await promo_prices())[int(days)]
    await cb.message.answer_invoice(
        title=f"ТОП на {days} дн.",
        description=f"Продвижение товара «{p['title'][:50]}»",
        payload=f"promo:{pid}:{days}", provider_token="", currency="XTR",
        prices=[LabeledPrice(label=f"ТОП {days} дн.", amount=stars)])
    await cb.answer()


@user.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    await q.answer(ok=True)


@user.message(F.successful_payment)
async def paid(m: Message):
    sp = m.successful_payment
    _, pid, days = sp.invoice_payload.split(":")
    p = await db.get_product(int(pid))
    if not p:
        return await m.answer("Товар не найден. Напишите владельцу.")
    new = max(int(time.time()), p["promo_until"]) + int(days) * 86400
    await db.update_product(int(pid), "promo_until", new)
    await db.execute("INSERT INTO payments(user_id,product_id,days,stars,created) VALUES(?,?,?,?,?)",
                     (m.from_user.id, int(pid), int(days), sp.total_amount, int(time.time())))
    await m.answer(f"✅ Оплачено! Товар «{esc(p['title'])}» в ТОПе на {days} дн. 🔥")


# ======================= быстрый поиск (последним) =======================
@user.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def quick_search(m: Message, state: FSMContext):
    await state.update_data(flt={"q": m.text.strip()[:100]})
    await db.log_event(m.from_user.id, "search")
    await send_list(m, m.from_user.id, state)


# ======================= АДМИН-ПАНЕЛЬ =======================
def admin_kb():
    return K(
        [B("📈 Аналитика", "adm:an"), B("📊 Статистика", "adm:stats")],
        [B("📦 Товары", "apg:0"), B("👥 Пользователи", "adm:users")],
        [B("👮 Админы", "adm:admins"), B("📢 Каналы (подписка)", "adm:ch")],
        [B("🚀 Цены продвижения", "adm:promo"), B("📨 Рассылка", "adm:bc")],
        [B("🏆 Топы", "adm:top"), B("📥 Экспорт (CSV)", "adm:csv")],
        [B("🧑‍💼 Менеджер поддержки", "adm:mgr")],
        [B("✖️ Закрыть", "close")])


@admin.message(F.text == "⚙️ Админ-панель")
@admin.message(Command("admin"))
async def admin_panel(m: Message, state: FSMContext):
    await reset(state)
    await m.answer("⚙️ <b>Админ-панель</b>", reply_markup=admin_kb())


@admin.callback_query(F.data == "adm")
async def admin_back(cb: CallbackQuery):
    await cb.message.edit_text("⚙️ <b>Админ-панель</b>", reply_markup=admin_kb())
    await cb.answer()


@admin.callback_query(F.data == "adm:new")
async def admin_new(cb: CallbackQuery, state: FSMContext):
    await begin_add(cb.message, state)
    await cb.answer()


@admin.callback_query(F.data == "adm:stats")
async def a_stats(cb: CallbackQuery):
    s = await db.stats()
    await cb.message.edit_text(
        "📊 <b>Статистика</b>\n\n"
        f"👥 Пользователей: {s['users']}\n🚫 Забанено: {s['banned']}\n👮 Админов: {s['admins']}\n"
        f"📦 Товаров: {s['products']}\n🔥 В ТОПе сейчас: {s['promo']}\n"
        f"⭐ Получено Stars: {s['stars']}", reply_markup=K([B("◀️ Назад", "adm")]))
    await cb.answer()


# ---------- пользователи ----------
async def user_card(uid):
    u = await db.get_user(uid)
    if not u:
        return None, None
    cnt = (await db.fetchone("SELECT COUNT(*) c FROM products WHERE seller_id=?", (uid,)))["c"]
    text = (f"👤 <b>{esc(u['name'])}</b>\nID: <code>{u['id']}</code>\n"
            f"Username: {('@' + esc(u['username'])) if u['username'] else '—'}\n"
            f"Товаров: {cnt}\nАдмин: {'да' if u['is_admin'] else 'нет'}\n"
            f"Бан: {'да 🚫' if u['banned'] else 'нет'}\n"
            f"✅ Проверенный: {'да' if u.get('verified') else 'нет'}\n"
            f"💎 Бонус ТОПа: {fmt_min(u.get('bonus_min', 0))}\n"
            f"📅 Регистрация: {dt(u['joined'])}\n👀 Был(а): {dt(u['last_seen'])}\n"
            f"👥 Привёл друзей: {await db.invited_count(uid)}"
            + (f"\n🔗 Пришёл от ID: <code>{u['ref_by']}</code>" if u["ref_by"] else ""))
    rows = [[B("✅ Разбанить", f"unban:{uid}") if u["banned"] else B("🚫 Забанить", f"ban:{uid}")],
            [B("⬇️ Снять админку", f"rmadm:{uid}") if u["is_admin"] else B("⭐ Дать админку", f"mkadm:{uid}")],
            [B("⏱ +30 мин", f"gmq:{uid}:30"), B("⏱ +60 мин", f"gmq:{uid}:60"), B("⏱ +3 ч", f"gmq:{uid}:180")],
            [B("⏱ Своё количество минут", f"gm:{uid}")],
            [B("❌ Снять галочку" if u.get("verified") else "✅ Выдать галочку проверенного", f"vrf:{uid}")],
            [B("🗑 Удалить все его товары", f"dprods:{uid}")],
            [B("✖️ Закрыть", "close")]]
    return text, K(*rows)


async def find_user(text):
    t = text.strip().lstrip("@")
    return await (db.get_user(int(t)) if t.isdigit() else db.get_user_by_username(t))


async def users_page(page):
    per = 10
    total = (await db.fetchone("SELECT COUNT(*) c FROM users"))["c"]
    rows = await db.fetchall("SELECT * FROM users ORDER BY joined DESC LIMIT ? OFFSET ?", (per, page * per))
    kb = []
    for u in rows:
        flags = ("👑" if u["id"] == OWNER_ID else "👮" if u["is_admin"] else "") \
            + ("✅" if u["verified"] else "") + ("🚫" if u["banned"] else "")
        name = f"@{u['username']}" if u["username"] else (u["name"] or "—")[:18]
        kb.append([B(f"{flags} {name} · {u['id']}".strip(), f"au:{u['id']}")])
    pages = max(1, -(-total // per))
    nav = []
    if page > 0: nav.append(B("◀️", f"ulist:{page-1}"))
    nav.append(B(f"{page+1}/{pages}", "noop"))
    if page < pages - 1: nav.append(B("▶️", f"ulist:{page+1}"))
    kb.append(nav)
    kb.append([B("🔎 Найти по ID / @username", "adm:ufind")])
    kb.append([B("◀️ Назад", "adm:users")])
    text = (f"📋 <b>Все пользователи</b> — {total}\n"
            "Нажмите на пользователя, чтобы открыть профиль.\n"
            "✅ проверен · 🚫 бан · 👮 админ · 👑 владелец")
    return text, K(*kb)


@admin.callback_query(F.data == "adm:users")
async def a_users_menu(cb: CallbackQuery):
    await cb.message.edit_text(
        "👥 <b>Пользователи</b>\nПросмотр профилей, бан, проверенный продавец, минуты ТОПа.",
        reply_markup=K([B("📋 Список всех пользователей", "ulist:0")],
                       [B("🔎 Найти по ID / @username", "adm:ufind")],
                       [B("◀️ Назад", "adm")]))
    await cb.answer()


@admin.callback_query(F.data.regexp(r"^ulist:\d+$"))
async def a_ulist(cb: CallbackQuery):
    text, kb = await users_page(int(cb.data.split(":")[1]))
    try:
        await cb.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest:
        pass
    await cb.answer()


@admin.callback_query(F.data == "adm:ufind")
async def a_users(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.find)
    await cb.message.answer("👥 Отправьте ID или @username пользователя "
                            "(он должен был запускать бота):", reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.find, F.text)
async def a_find(m: Message, state: FSMContext):
    u = await find_user(m.text)
    if not u:
        return await m.answer("Не найден. Попробуйте ещё или «Отмена».")
    await reset(state)
    text, kb = await user_card(u["id"])
    await m.answer("Найдено:", reply_markup=await main_kb(m.from_user.id))
    await m.answer(text, reply_markup=kb)


@admin.callback_query(F.data.regexp(r"^au:\d+$"))
async def a_user_open(cb: CallbackQuery):
    text, kb = await user_card(int(cb.data.split(":")[1]))
    if not text:
        return await cb.answer("Не найден", show_alert=True)
    await cb.message.answer(text, reply_markup=kb)
    await cb.answer()


async def refresh_card(cb: CallbackQuery, uid):
    if cb.message.text:
        text, kb = await user_card(uid)
        try:
            await cb.message.edit_text(text, reply_markup=kb)
        except TelegramBadRequest:
            pass


@admin.callback_query(F.data.regexp(r"^(ban|unban):\d+$"))
async def a_ban(cb: CallbackQuery, bot: Bot):
    act, uid = cb.data.split(":")
    uid = int(uid)
    t = await db.get_user(uid)
    if not t:
        return await cb.answer("Не найден", show_alert=True)
    if uid == OWNER_ID or (t["is_admin"] and cb.from_user.id != OWNER_ID):
        return await cb.answer("Нельзя банить админов (кроме владельца)", show_alert=True)
    if act == "ban":
        await db.set_user(uid, "banned", 1)
        await db.hide_user_products(uid)
        try:
            await bot.send_message(uid, "🚫 Вы заблокированы в боте.")
        except Exception:
            pass
    else:
        await db.set_user(uid, "banned", 0)
    await cb.answer("Готово", show_alert=True)
    await refresh_card(cb, uid)


@admin.callback_query(F.data.startswith("mkadm:"))
async def a_mkadm(cb: CallbackQuery, bot: Bot):
    uid = int(cb.data.split(":")[1])
    if not await db.get_user(uid):
        return await cb.answer("Не найден", show_alert=True)
    await db.set_user(uid, "is_admin", 1)
    try:
        await bot.send_message(uid, "⭐ Вам выдали права администратора. Нажмите /start")
    except Exception:
        pass
    await cb.answer("Админка выдана", show_alert=True)
    await refresh_card(cb, uid)


@admin.callback_query(F.data.startswith("rmadm:"))
async def a_rmadm(cb: CallbackQuery):
    uid = int(cb.data.split(":")[1])
    if cb.from_user.id != OWNER_ID:
        return await cb.answer("Снимать админку может только владелец", show_alert=True)
    if uid == OWNER_ID:
        return await cb.answer("Владельца нельзя", show_alert=True)
    await db.set_user(uid, "is_admin", 0)
    await cb.answer("Админка снята", show_alert=True)
    await refresh_card(cb, uid)


@admin.callback_query(F.data.startswith("vrf:"))
async def a_verify(cb: CallbackQuery):
    uid = int(cb.data.split(":")[1])
    u = await db.get_user(uid)
    if not u:
        return await cb.answer("Не найден", show_alert=True)
    await db.set_user(uid, "verified", 0 if u["verified"] else 1)
    await cb.answer("Галочка снята" if u["verified"] else "✅ Продавец проверен", show_alert=True)
    await refresh_card(cb, uid)


@admin.callback_query(F.data.startswith("dprods:"))
async def a_dprods(cb: CallbackQuery):
    uid = int(cb.data.split(":")[1])
    await db.delete_user_products(uid)
    await cb.answer("Все товары удалены", show_alert=True)
    await refresh_card(cb, uid)


# ---------- админы ----------
@admin.callback_query(F.data == "adm:admins")
async def a_admins(cb: CallbackQuery):
    rows = [[B(f"{'👑' if a['id'] == OWNER_ID else '👮'} {a['name'][:25]} ({a['id']})", f"au:{a['id']}")]
            for a in await db.list_admins()]
    rows.append([B("➕ Добавить админа", "adm:addadm")])
    rows.append([B("◀️ Назад", "adm")])
    await cb.message.edit_text("👮 <b>Администраторы</b>\n(снимать админку может только владелец)",
                               reply_markup=K(*rows))
    await cb.answer()


@admin.callback_query(F.data == "adm:addadm")
async def a_addadm(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.addadm)
    await cb.message.answer("Отправьте ID или @username нового админа:", reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.addadm, F.text)
async def a_addadm_do(m: Message, state: FSMContext, bot: Bot):
    u = await find_user(m.text)
    if not u:
        return await m.answer("Не найден — пользователь должен сначала запустить бота.")
    await db.set_user(u["id"], "is_admin", 1)
    await reset(state)
    try:
        await bot.send_message(u["id"], "⭐ Вам выдали права администратора. Нажмите /start")
    except Exception:
        pass
    await m.answer(f"✅ {esc(u['name'])} теперь админ.", reply_markup=await main_kb(m.from_user.id))


# ---------- каналы ----------
@admin.callback_query(F.data == "adm:ch")
async def a_channels(cb: CallbackQuery):
    chs = await db.list_channels()
    rows = [[B(f"🗑 {c['title'][:30]}", f"chd:{c['id']}")] for c in chs]
    rows.append([B("➕ Добавить канал", "adm:addch")])
    rows.append([B("◀️ Назад", "adm")])
    await cb.message.edit_text(
        "📢 <b>Обязательная подписка</b>\nПользователи (кроме админов) не смогут пользоваться "
        f"ботом без подписки.\nКаналов: {len(chs)}\n\n"
        "⚠️ Бот должен быть администратором канала.", reply_markup=K(*rows))
    await cb.answer()


@admin.callback_query(F.data == "adm:addch")
async def a_addch(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.addch)
    await cb.message.answer("Отправьте @username канала или его числовой ID (например -1001234567890).\n"
                            "Для приватного канала можно добавить ссылку через пробел:\n"
                            "<code>-1001234567890 https://t.me/+abc</code>", reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.addch, F.text)
async def a_addch_do(m: Message, state: FSMContext, bot: Bot):
    parts = m.text.split()
    ref = parts[0]
    try:
        chat = await bot.get_chat(int(ref) if re.fullmatch(r"-?\d+", ref) else ref)
    except Exception as e:
        return await m.answer(f"❌ Не удалось найти канал: {esc(e)}")
    link = parts[1] if len(parts) > 1 else (f"https://t.me/{chat.username}" if chat.username else chat.invite_link)
    if not link:
        try:
            link = await bot.export_chat_invite_link(chat.id)
        except Exception:
            link = None
    warn = ""
    try:
        me = await bot.get_chat_member(chat.id, bot.id)
        if me.status not in ("administrator", "creator"):
            warn = "\n⚠️ Бот не админ канала — проверка подписки не будет работать!"
    except Exception:
        warn = "\n⚠️ Не удалось проверить права бота в канале."
    await db.add_channel(chat.id, chat.title or ref, link)
    await reset(state)
    await m.answer(f"✅ Канал «{esc(chat.title)}» добавлен.{warn}", reply_markup=await main_kb(m.from_user.id))


@admin.callback_query(F.data.startswith("chd:"))
async def a_chdel(cb: CallbackQuery):
    await db.del_channel(int(cb.data.split(":")[1]))
    await cb.answer("Удалён", show_alert=True)
    await a_channels(cb)


# ---------- цены продвижения ----------
@admin.callback_query(F.data == "adm:promo")
async def a_promo(cb: CallbackQuery):
    pr = await promo_prices()
    await cb.message.edit_text("🚀 <b>Цены продвижения (⭐ Stars)</b>\nНажмите, чтобы изменить:",
                               reply_markup=K(*[[B(f"{d} дн. — {s} ⭐", f"pp:{d}")] for d, s in pr.items()],
                                              [B("◀️ Назад", "adm")]))
    await cb.answer()


@admin.callback_query(F.data.startswith("pp:"))
async def a_pp(cb: CallbackQuery, state: FSMContext):
    d = cb.data.split(":")[1]
    await state.set_state(Adm.price)
    await state.update_data(days=d)
    await cb.message.answer(f"Новая цена за {d} дн. в ⭐ (числом):", reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.price, F.text)
async def a_pp_do(m: Message, state: FSMContext):
    n = re.sub(r"\D", "", m.text)
    if not n or int(n) <= 0:
        return await m.answer("Нужно число > 0")
    d = (await state.get_data())["days"]
    await db.set_setting(f"promo_{d}", int(n))
    await reset(state)
    await m.answer("✅ Сохранено", reply_markup=await main_kb(m.from_user.id))


# ---------- минуты ТОПа пользователю ----------
async def give_minutes(uid, mins, bot):
    await db.execute("UPDATE users SET bonus_min=bonus_min+? WHERE id=?", (mins, uid))
    try:
        await bot.send_message(uid, f"🎁 Администратор начислил вам <b>{fmt_min(mins)}</b> ТОПа!\n"
                                    "Потратить: «📦 Мои товары» → товар → «🚀 Продвинуть в ТОП».")
    except Exception:
        pass


@admin.callback_query(F.data.startswith("gmq:"))
async def a_gmq(cb: CallbackQuery, bot: Bot):
    _, uid, mins = cb.data.split(":")
    if not await db.get_user(int(uid)):
        return await cb.answer("Не найден", show_alert=True)
    await give_minutes(int(uid), int(mins), bot)
    await cb.answer(f"✅ Начислено {fmt_min(int(mins))}", show_alert=True)
    await refresh_card(cb, int(uid))


@admin.callback_query(F.data.regexp(r"^gm:\d+$"))
async def a_gm(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.mins)
    await state.update_data(gm_uid=int(cb.data.split(":")[1]))
    await cb.message.answer("⏱ Сколько минут ТОПа начислить? Введите число:", reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.mins, F.text)
async def a_gm_do(m: Message, state: FSMContext, bot: Bot):
    n = re.sub(r"\D", "", m.text)
    if not n or not 0 < int(n) <= 525600:
        return await m.answer("Введите число минут от 1 до 525600.")
    uid = (await state.get_data())["gm_uid"]
    await give_minutes(uid, int(n), bot)
    await reset(state)
    await m.answer(f"✅ Начислено {fmt_min(int(n))}.", reply_markup=await main_kb(m.from_user.id))


# ---------- менеджер поддержки ----------
@admin.callback_query(F.data == "adm:mgr")
async def a_mgr(cb: CallbackQuery):
    mid = await db.get_setting("manager_id")
    cur = "не назначен (обращения идут главному админу)"
    if mid:
        u = await db.get_user(int(mid))
        cur = contact(u) if u else f"ID {mid}"
    await cb.message.edit_text(
        f"🧑‍💼 <b>Менеджер поддержки</b>\nТекущий: {cur}\n\n"
        "Менеджер получает обращения из «📜 Правила» → «Менеджер» и может отвечать прямо в боте.",
        reply_markup=K([B("➕ Назначить менеджера", "adm:mgrset")],
                       [B("🗑 Убрать менеджера", "adm:mgrdel")],
                       [B("◀️ Назад", "adm")]))
    await cb.answer()


@admin.callback_query(F.data == "adm:mgrset")
async def a_mgrset(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.mgr)
    await cb.message.answer("Отправьте ID или @username менеджера (он должен был запускать бота):",
                            reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.mgr, F.text)
async def a_mgr_do(m: Message, state: FSMContext, bot: Bot):
    u = await find_user(m.text)
    if not u:
        return await m.answer("Не найден — пользователь должен сначала запустить бота.")
    await db.set_setting("manager_id", u["id"])
    await reset(state)
    try:
        await bot.send_message(u["id"], "🧑‍💼 Вы назначены менеджером поддержки. "
                                        "Обращения пользователей будут приходить сюда.")
    except Exception:
        pass
    await m.answer(f"✅ Менеджер: {esc(u['name'])}", reply_markup=await main_kb(m.from_user.id))


@admin.callback_query(F.data == "adm:mgrdel")
async def a_mgrdel(cb: CallbackQuery):
    await db.set_setting("manager_id", "")
    await cb.answer("Менеджер убран", show_alert=True)
    await a_mgr(cb)


# ---------- аналитика ----------
def spark(vals):
    bars = "▁▂▃▄▅▆▇█"
    m = max(vals) or 1
    return "".join(bars[min(7, int(v / m * 7))] if v else "▁" for v in vals)


@admin.callback_query(F.data == "adm:an")
async def a_analytics(cb: CallbackQuery):
    a = await db.analytics()
    conv = f"{a['buys7'] / a['views7'] * 100:.1f}%" if a["views7"] else "—"
    pct = f"{a['adult'] / a['total'] * 100:.0f}%" if a["total"] else "—"
    text = (
        "📈 <b>Аналитика</b>\n\n"
        "👥 <b>Пользователи</b>\n"
        f"Всего: <b>{a['total']}</b> (прошли 18+: {a['adult']}, {pct})\n"
        f"Новые: 24ч — <b>{a['new24']}</b> · 7д — <b>{a['new7']}</b> · 30д — <b>{a['new30']}</b>\n"
        f"Активные: 24ч — <b>{a['act24']}</b> · 7д — <b>{a['act7']}</b>\n"
        f"Рост за 7 дней: <code>{spark(a['series'])}</code> ({' '.join(map(str, a['series']))})\n"
        f"Пришло по рефералам: {a['refs']}\nПродавцов: {a['sellers']}\n\n"
        "📦 <b>Активность за 7 дней</b>\n"
        f"👁 Просмотров: {a['views7']}\n🛒 Нажатий «Купить»: {a['buys7']}\n"
        f"🔎 Поисков: {a['search7']}\n🚩 Жалоб: {a['rep7']}\n"
        f"📊 Конверсия просмотр → покупка: {conv}\n\n"
        "⭐ <b>Доход Stars</b>\n"
        f"7 дн.: {a['stars7']} · 30 дн.: {a['stars30']} · всего: {a['stars_all']}")
    try:
        await cb.message.edit_text(text, reply_markup=K(
            [B("🏆 Топы", "adm:top"), B("📥 CSV", "adm:csv")],
            [B("🔄 Обновить", "adm:an"), B("◀️ Назад", "adm")]))
    except TelegramBadRequest:
        pass
    await cb.answer("Обновлено")


@admin.callback_query(F.data == "adm:top")
async def a_top(cb: CallbackQuery):
    a = await db.analytics()
    t = "🏆 <b>Топы</b>\n\n<b>Товары по просмотрам</b>\n"
    t += "\n".join(f"{i}. {esc(p['title'][:30])} — 👁 {p['views']} · 🛒 {p['buys']}"
                   for i, p in enumerate(a["top_products"], 1)) or "—"
    t += "\n\n<b>Продавцы</b>\n"
    t += "\n".join(f"{i}. {esc(s['name'][:20])} {('@' + esc(s['username'])) if s['username'] else ''} "
                   f"— {s['n']} тов. · 👁 {s['v']}" for i, s in enumerate(a["top_sellers"], 1)) or "—"
    t += "\n\n<b>Категории</b>\n"
    t += "\n".join(f"{c['category']}: {c['n']}" for c in a["cats"]) or "—"
    try:
        await cb.message.edit_text(t, reply_markup=K([B("📈 Аналитика", "adm:an"), B("◀️ Назад", "adm")]))
    except TelegramBadRequest:
        pass
    await cb.answer()


@admin.callback_query(F.data == "adm:csv")
async def a_csv(cb: CallbackQuery):
    rows = await db.users_export()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "username", "name", "admin", "banned", "18+", "joined", "last_seen",
                "ref_by", "bonus_min", "products"])
    for u in rows:
        w.writerow([u["id"], u["username"], u["name"], u["is_admin"], u["banned"], u["adult"],
                    dt(u["joined"]), dt(u["last_seen"]), u["ref_by"], u["bonus_min"], u["pc"]])
    await cb.message.answer_document(
        BufferedInputFile(buf.getvalue().encode("utf-8-sig"), filename="users.csv"),
        caption=f"📥 Пользователей: {len(rows)}")
    await cb.answer()


# ---------- рассылка ----------
@admin.callback_query(F.data == "adm:bc")
async def a_bc(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Adm.bc)
    await cb.message.answer("📨 Отправьте сообщение (текст/фото) — оно уйдёт <b>всем</b> пользователям:",
                            reply_markup=CANCEL_KB)
    await cb.answer()


@admin.message(Adm.bc)
async def a_bc_do(m: Message, state: FSMContext):
    await reset(state)
    ids = await db.all_user_ids()
    await m.answer(f"⏳ Рассылка на {len(ids)} пользователей...", reply_markup=await main_kb(m.from_user.id))
    ok = 0
    for uid in ids:
        try:
            await m.copy_to(uid)
            ok += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)
    await m.answer(f"✅ Доставлено: {ok}/{len(ids)}")


# ---------- бесплатное продвижение ----------
@admin.callback_query(F.data.startswith("apromo:"))
async def a_apromo(cb: CallbackQuery):
    _, pid, days = cb.data.split(":")
    p = await db.get_product(int(pid))
    if not p:
        return await cb.answer("Не найден", show_alert=True)
    await db.update_product(int(pid), "promo_until", max(int(time.time()), p["promo_until"]) + int(days) * 86400)
    await cb.answer(f"🔥 ТОП на {days} дн. включён", show_alert=True)


# ======================= запуск =======================
async def main():
    if not BOT_TOKEN:
        raise SystemExit("Укажите BOT_TOKEN в файле .env")
    await db.init()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    guard = Guard()
    dp.message.outer_middleware(guard)
    dp.callback_query.outer_middleware(guard)
    dp.include_router(admin)
    dp.include_router(user)
    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Бот запущен")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
