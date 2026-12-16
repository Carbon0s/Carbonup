#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
URBAN GIFTS — Full-Stack Single-File Telegram Bot + Mini App + /admin Server (Python 3)
Cases, Telegram Gifts (NFT & Regular), 5 Mini-Games, Stars (⭐) Economy,
Withdrawals, Dynamic Island, Liquid Glass & Full Admin Hub.
Isolated PostgreSQL tables: carbonup_*
"""

from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import hashlib
import hmac
import html as html_lib
import json
import logging
import math
import os
import re
import secrets
import signal
import struct
import threading
import time
import urllib.parse
import zlib
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import aiohttp
from aiohttp import web
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("urbangifts")

# ==============================================================================
# 1. CONFIGURATION & CONSTANTS
# ==============================================================================
PORT = int(os.environ.get("PORT", "10000"))
DATABASE_URL = (
    os.environ.get("DATABASE_URL", "").strip()
    or "postgres://avnadmin:AVNS_ui8VBMYvcbFDjIrZ8ja@lmbank-carbon0sik.g.aivencloud.com:11779/defaultdb?sslmode=require"
)
BOT_TOKEN = (
    os.environ.get("BOT_TOKEN", "").strip()
    or "9185483599:AAGmPMVx82W6N9_WWvW5awiw5Mcn5xw5YmQ"
)
BOT_USERNAME = (os.environ.get("BOT_USERNAME", "").strip() or "urbangiftsbot").lstrip("@")
ENV_PUBLIC_URL = (
    os.environ.get("RENDER_EXTERNAL_URL")
    or os.environ.get("PUBLIC_URL")
    or os.environ.get("WEB_APP_URL")
    or (f"https://{os.environ['RAILWAY_PUBLIC_DOMAIN']}" if os.environ.get("RAILWAY_PUBLIC_DOMAIN") else "")
    or (f"https://{os.environ['FLY_APP_NAME']}.fly.dev" if os.environ.get("FLY_APP_NAME") else "")
).strip().rstrip("/")
RUNTIME_PUBLIC_URL: str = ENV_PUBLIC_URL

ENABLE_BOT_POLLING = os.environ.get("ENABLE_BOT_POLLING", "true").strip().lower() in ("1", "true", "yes", "on")
USE_WEBHOOK = os.environ.get("USE_WEBHOOK", "false").strip().lower() in ("1", "true", "yes", "on")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "").strip() or hashlib.sha256((BOT_TOKEN or "urbangifts").encode()).hexdigest()[:24]

ADMIN_SESSION_TTL_SEC = 7 * 24 * 3600
MINIAPP_SESSION_TTL_SEC = 14 * 24 * 3600
INIT_DATA_MAX_AGE_SEC = 24 * 3600
DB_POOL_MIN = int(os.environ.get("DB_POOL_MIN", "3"))
DB_POOL_MAX = int(os.environ.get("DB_POOL_MAX", "14"))

DEFAULT_30D_RUB = 199.0
DEFAULT_10D_RUB = 89.0
DEFAULT_GRAM_RUB_RATE = 0.45
DEFAULT_TON_RUB_RATE = 63.5
DEFAULT_TON_USD_RATE = 0.77
TG_GIFT_STAR_USD = 0.0124
DEFAULT_STARS_PER_RUB = 0.98
DEFAULT_STARS_PER_XTR = 1.0
DEFAULT_ADMIN_WALLET = "UQAHJCUpqxg3b34QAGBuVLWA2UR9sc7FmJxkr_ueGuP7Hqzi"
DEFAULT_10D_STARS = 50
DEFAULT_30D_STARS = 100
REQUIRED_DAILY_ACTIVE_SEC = 180
PREM_DAILY_STARS = 3.0
PREM_STARS_PRICE_10D = 120.0
PREM_STARS_PRICE_30D = 240.0
MIN_WITHDRAW_STARS = 100.0
MIN_WITHDRAW_TON = 0.8
MIN_WITHDRAW_NFT_STARS = 300.0
DEFAULT_GIFT_CASE_DISCOUNT_PCT = 15.0
PREM_LIFETIME_MS = 9_999_999_999_999

# Optional automated payout credentials (loaded from env / Secrets only)
TON_PAYOUT_WEBHOOK = os.environ.get("TON_PAYOUT_WEBHOOK", "").strip()
NFT_PAYOUT_WEBHOOK = os.environ.get("NFT_PAYOUT_WEBHOOK", "").strip()
AUTO_PAYOUT_WEBHOOK = os.environ.get("AUTO_PAYOUT_WEBHOOK", "").strip()
AUTO_PAYOUT_SECRET = os.environ.get("AUTO_PAYOUT_SECRET", "").strip()
TELEGRAM_SENDGIFT_ENABLED = os.environ.get("TELEGRAM_SENDGIFT_ENABLED", "true").strip().lower() in ("1", "true", "yes", "on")
TG_API_ID = int(os.environ.get("TG_API_ID") or "0")
TG_API_HASH = os.environ.get("TG_API_HASH", "").strip()
TG_USERBOT_SESSION = os.environ.get("TG_USERBOT_SESSION", "").strip()
GRAM_WALLET_MNEMONIC = (
    os.environ.get("GRAM_WALLET_MNEMONIC", "").strip()
    or os.environ.get("TON_WALLET_MNEMONIC", "").strip()
)
GRAM_WALLET_VERSION = (
    os.environ.get("GRAM_WALLET_VERSION", "").strip()
    or os.environ.get("TON_WALLET_VERSION", "").strip()
    or "v4r2"
).lower()
GRAM_PAYOUT_ASSET = (
    os.environ.get("GRAM_PAYOUT_ASSET", "").strip()
    or os.environ.get("TON_PAYOUT_ASSET", "").strip()
    or "TON"
).upper()
GRAM_JETTON_MASTER = (
    os.environ.get("GRAM_JETTON_MASTER", "").strip()
    or "EQC47093oX5Xhb0xuk2lCr2RhS8rj-vul61u4W2UH5ORmG_O"
)
TONCENTER_API_KEY = os.environ.get("TONCENTER_API_KEY", "").strip()
FRAGMENT_COOKIE = os.environ.get("FRAGMENT_COOKIE", "").strip()

DEFAULT_CALENDAR_CONFIG: dict[str, Any] = {
    "enabled": True,
    "resetOnMiss": True,
    "days": [
        {"day": 1, "title": "Старт 5 ⭐", "rewardType": "STARS", "starsValue": 5, "premDays": 0, "giftSlug": "", "imageUrl": "/api/gift-art/stars_pack", "minTimeSec": 60, "minTopupRub": 0, "minGamesCount": 0, "minGameBetStars": 0},
        {"day": 2, "title": "Мишка", "rewardType": "GIFT", "starsValue": 15, "premDays": 0, "giftSlug": "reg_bear", "imageUrl": "/api/gift-art/reg_bear", "minTimeSec": 120, "minTopupRub": 0, "minGamesCount": 1, "minGameBetStars": 10},
        {"day": 3, "title": "Бонус 10 ⭐", "rewardType": "STARS", "starsValue": 10, "premDays": 0, "giftSlug": "", "imageUrl": "/api/gift-art/stars_pack", "minTimeSec": 120, "minTopupRub": 0, "minGamesCount": 2, "minGameBetStars": 20},
        {"day": 4, "title": "Роза", "rewardType": "GIFT", "starsValue": 25, "premDays": 0, "giftSlug": "reg_rose", "imageUrl": "/api/gift-art/reg_rose", "minTimeSec": 180, "minTopupRub": 0, "minGamesCount": 3, "minGameBetStars": 35},
        {"day": 5, "title": "Бонус 20 ⭐", "rewardType": "STARS", "starsValue": 20, "premDays": 0, "giftSlug": "", "imageUrl": "/api/gift-art/stars_pack", "minTimeSec": 180, "minTopupRub": 50, "minGamesCount": 4, "minGameBetStars": 60},
        {"day": 6, "title": "Тортик", "rewardType": "GIFT", "starsValue": 50, "premDays": 0, "giftSlug": "reg_cake", "imageUrl": "/api/gift-art/reg_cake", "minTimeSec": 240, "minTopupRub": 100, "minGamesCount": 5, "minGameBetStars": 120},
        {"day": 7, "title": "Premium 10 дн.", "rewardType": "PREMIUM", "starsValue": 120, "premDays": 10, "giftSlug": "", "imageUrl": "/api/gift-art/premium_crown", "minTimeSec": 300, "minTopupRub": 150, "minGamesCount": 6, "minGameBetStars": 220},
    ],
}

STATUS_RU_MAP: dict[str, str] = {
    "HELD": "В инвентаре",
    "SOLD": "Продано",
    "CLAIMED": "Зачислено",
    "WITHDRAW_PENDING": "На выводе",
    "WITHDRAWN": "Выведено",
    "PENDING": "В обработке",
    "PAID": "Оплачено",
    "APPROVED": "Одобрено",
    "REJECTED": "Отклонено",
    "IN_REVIEW": "На проверке",
    "TECH_SECTION": "Тех. отдел",
    "CONFIRMED": "Подтверждено",
    "EXPIRED": "Истекло",
    "FINISHED": "Завершено",
    "ACTIVE": "Активно",
    "ENABLED": "Включено",
    "RESTRICTED": "Ограничено",
    "HIDDEN": "Скрыто",
    "SUPPORT": "Поддержка",
    "COMPLAINT": "Жалоба",
    "SUGGESTION": "Идея",
    "NFT_GIFT": "NFT-подарок",
    "REGULAR_GIFT": "Обычный подарок",
    "GIFT": "Подарок",
    "STARS": "Звёзды",
    "TON": "TON / GRAM",
    "GRAM": "TON / GRAM",
    "PREMIUM": "Premium",
    "INFLOW": "Пополнение / Оборот",
    "OUTFLOW": "Выплата / Расход",
    "ADMIN_ADJUST": "Корректировка",
}


def status_ru(val: Any) -> str:
    k = str(val or "").strip().upper()
    return STATUS_RU_MAP.get(k, str(val or ""))

ALL_WEB_PERMS = ["view_dashboard", "view_users", "view_withdrawals", "send_dm", "broadcast"]

DB_POOL: Optional[ConnectionPool] = None
DB_EXECUTOR: Optional[concurrent.futures.ThreadPoolExecutor] = None
HTTP_SESSION: Optional[aiohttp.ClientSession] = None
BOT_POLL_TASK: Optional[asyncio.Task] = None
LOGIN_ALERTS_TASK: Optional[asyncio.Task] = None
REALTIME_NOTIFY_TASK: Optional[asyncio.Task] = None
RATES_SYNC_TASK: Optional[asyncio.Task] = None
BOT_ME_USERNAME: str = BOT_USERNAME
GIFT_BYTES_CACHE: dict[str, tuple[bytes, str, str]] = {}
SVG_ART_CACHE: dict[str, tuple[bytes, str]] = {}
AVATAR_CACHE: dict[int, tuple[bytes, str, str, float]] = {}
LIVE_GIFT_MARKET_STARS: dict[str, float] = {}
LIVE_GIFT_MARKET_TON: dict[str, float] = {}
CACHE_LOCK = threading.RLock()
MEM_CACHE: dict[str, tuple[float, Any]] = {}

DEFAULT_PERMS: dict[str, Any] = {
    "manageUsers": False,
    "banUsers": False,
    "muteUsers": False,
    "warnUsers": False,
    "grantPremium": False,
    "grantStars": False,
    "manageCases": False,
    "manageGames": False,
    "manageWithdrawals": False,
    "manageEconomy": False,
    "manageShop": False,
    "manageAds": False,
    "manageSupport": False,
    "manageSecurity": False,
    "viewUserLogs": False,
    "viewWifiLogs": False,
    "viewLipAccounts": False,
    "manageRoles": False,
    "managePermissions": False,
    "manageSpecial": False,
    "fastConnect": False,
    "canBypassMaintenance": False,
    "viewHiddenContent": False,
    "vipSupportPriority": False,
    "canHideRoleBadge": False,
    "maxGrantStars": 500,
    "maxGrantPremDays": 30,
    "maxBanHours": 168,
}
ADMIN_HUB_PERM_KEYS: tuple[str, ...] = (
    "manageAds",
    "manageUsers",
    "manageCases",
    "manageGames",
    "manageWithdrawals",
    "manageEconomy",
    "manageShop",
    "manageSupport",
    "manageSecurity",
    "viewLipAccounts",
    "manageSpecial",
)
PERM_LIMIT_DEFAULTS: dict[str, tuple[int, int, int]] = {
    "maxGrantStars": (500, 1, 1_000_000),
    "maxGrantPremDays": (30, 0, 36_500),
    "maxBanHours": (168, 1, 999_999),
}

# All 125 Official Telegram NFT Collectible Gifts sorted by live market value (Fragment / TG Store)
TG_NFT_GIFTS = [
    {"slug": "b_day_candle", "frag_slug": "bdaycandle", "title": "B-Day Candle", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "big_year", "frag_slug": "bigyear", "title": "Big Year", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "candy_cane", "frag_slug": "candycane", "title": "Candy Cane", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "chill_flame", "frag_slug": "chillflame", "title": "Chill Flame", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "easter_egg", "frag_slug": "easteregg", "title": "Easter Egg", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "happy_brownie", "frag_slug": "happybrownie", "title": "Happy Brownie", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "hex_pot", "frag_slug": "hexpot", "title": "Hex Pot", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "holiday_drink", "frag_slug": "holidaydrink", "title": "Holiday Drink", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "hypno_lollipop", "frag_slug": "hypnolollipop", "title": "Hypno Lollipop", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "ice_cream", "frag_slug": "icecream", "title": "Ice Cream", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "instant_ramen", "frag_slug": "instantramen", "title": "Instant Ramen", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "jack_in_the_box", "frag_slug": "jackinthebox", "title": "Jack-in-the-Box", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "lol_pop", "frag_slug": "lolpop", "title": "Lol Pop", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "lunar_snake", "frag_slug": "lunarsnake", "title": "Lunar Snake", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "mirage_lamp", "frag_slug": "miragelamp", "title": "Mirage Lamp", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "money_pot", "frag_slug": "moneypot", "title": "Money Pot", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "mood_pack", "frag_slug": "moodpack", "title": "Mood Pack", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "pet_snake", "frag_slug": "petsnake", "title": "Pet Snake", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "pool_float", "frag_slug": "poolfloat", "title": "Pool Float", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "snake_box", "frag_slug": "snakebox", "title": "Snake Box", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "spiced_wine", "frag_slug": "spicedwine", "title": "Spiced Wine", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "star_notepad", "frag_slug": "starnotepad", "title": "Star Notepad", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "stellar_rocket", "frag_slug": "stellarrocket", "title": "Stellar Rocket", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "tama_gadget", "frag_slug": "tamagadget", "title": "Tama Gadget", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "timeless_book", "frag_slug": "timelessbook", "title": "Timeless Book", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "vice_cream", "frag_slug": "vicecream", "title": "Vice Cream", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "victory_medal", "frag_slug": "victorymedal", "title": "Victory Medal", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "whip_cupcake", "frag_slug": "whipcupcake", "title": "Whip Cupcake", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "xmas_stocking", "frag_slug": "xmasstocking", "title": "Xmas Stocking", "rarity": "UNCOMMON", "stars": 501, "ton": 8.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "clover_pin", "frag_slug": "cloverpin", "title": "Clover Pin", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "cookie_heart", "frag_slug": "cookieheart", "title": "Cookie Heart", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "desk_calendar", "frag_slug": "deskcalendar", "title": "Desk Calendar", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "fresh_socks", "frag_slug": "freshsocks", "title": "Fresh Socks", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "ginger_cookie", "frag_slug": "gingercookie", "title": "Ginger Cookie", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "homemade_cake", "frag_slug": "homemadecake", "title": "Homemade Cake", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "jester_hat", "frag_slug": "jesterhat", "title": "Jester Hat", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "mousse_cake", "frag_slug": "moussecake", "title": "Mousse Cake", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "party_sparkler", "frag_slug": "partysparkler", "title": "Party Sparkler", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "pretty_posy", "frag_slug": "prettyposy", "title": "Pretty Posy", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "restless_jar", "frag_slug": "restlessjar", "title": "Restless Jar", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "swag_bag", "frag_slug": "swagbag", "title": "Swag Bag", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "witch_hat", "frag_slug": "witchhat", "title": "Witch Hat", "rarity": "UNCOMMON", "stars": 563.75, "ton": 9.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "bow_tie", "frag_slug": "bowtie", "title": "Bow Tie", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "eternal_candle", "frag_slug": "eternalcandle", "title": "Eternal Candle", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "faith_amulet", "frag_slug": "faithamulet", "title": "Faith Amulet", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "moon_pendant", "frag_slug": "moonpendant", "title": "Moon Pendant", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "snoop_dogg", "frag_slug": "snoopdogg", "title": "Snoop Dogg", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "spring_basket", "frag_slug": "springbasket", "title": "Spring Basket", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "winter_wreath", "frag_slug": "winterwreath", "title": "Winter Wreath", "rarity": "UNCOMMON", "stars": 626.25, "ton": 10.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "input_key", "frag_slug": "inputkey", "title": "Input Key", "rarity": "UNCOMMON", "stars": 689, "ton": 11.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "liberty_figure", "frag_slug": "libertyfigure", "title": "Liberty Figure", "rarity": "UNCOMMON", "stars": 689, "ton": 11.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "light_sword", "frag_slug": "lightsword", "title": "Light Sword", "rarity": "UNCOMMON", "stars": 689, "ton": 11.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "spy_agaric", "frag_slug": "spyagaric", "title": "Spy Agaric", "rarity": "UNCOMMON", "stars": 689, "ton": 11.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "surge_board", "frag_slug": "surgeboard", "title": "Surge Board", "rarity": "UNCOMMON", "stars": 689, "ton": 11.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "jolly_chimp", "frag_slug": "jollychimp", "title": "Jolly Chimp", "rarity": "RARE", "stars": 751.5, "ton": 12.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "santa_hat", "frag_slug": "santahat", "title": "Santa Hat", "rarity": "RARE", "stars": 751.5, "ton": 12.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "snow_mittens", "frag_slug": "snowmittens", "title": "Snow Mittens", "rarity": "RARE", "stars": 751.5, "ton": 12.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "fine_pen", "frag_slug": "finepen", "title": "Fine Pen", "rarity": "RARE", "stars": 814.25, "ton": 13.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "lush_bouquet", "frag_slug": "lushbouquet", "title": "Lush Bouquet", "rarity": "RARE", "stars": 814.25, "ton": 13.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "snow_globe", "frag_slug": "snowglobe", "title": "Snow Globe", "rarity": "RARE", "stars": 814.25, "ton": 13.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "evil_eye", "frag_slug": "evileye", "title": "Evil Eye", "rarity": "RARE", "stars": 877, "ton": 14.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "hanging_star", "frag_slug": "hangingstar", "title": "Hanging Star", "rarity": "RARE", "stars": 877, "ton": 14.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "joyful_bundle", "frag_slug": "joyfulbundle", "title": "Joyful Bundle", "rarity": "RARE", "stars": 877, "ton": 14.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "myth_mask", "frag_slug": "mythmask", "title": "Myth Mask", "rarity": "RARE", "stars": 877, "ton": 14.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "berry_box", "frag_slug": "berrybox", "title": "Berry Box", "rarity": "RARE", "stars": 939.5, "ton": 15.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "bunny_muffin", "frag_slug": "bunnymuffin", "title": "Bunny Muffin", "rarity": "RARE", "stars": 939.5, "ton": 15.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "jelly_bunny", "frag_slug": "jellybunny", "title": "Jelly Bunny", "rarity": "RARE", "stars": 939.5, "ton": 15.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "jingle_bells", "frag_slug": "jinglebells", "title": "Jingle Bells", "rarity": "RARE", "stars": 939.5, "ton": 15.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "sakura_flower", "frag_slug": "sakuraflower", "title": "Sakura Flower", "rarity": "RARE", "stars": 939.5, "ton": 15.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "sleigh_bell", "frag_slug": "sleighbell", "title": "Sleigh Bell", "rarity": "RARE", "stars": 1002.25, "ton": 16.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "top_hat", "frag_slug": "tophat", "title": "Top Hat", "rarity": "RARE", "stars": 1002.25, "ton": 16.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "skull_flower", "frag_slug": "skullflower", "title": "Skull Flower", "rarity": "RARE", "stars": 1064.75, "ton": 17.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "love_candle", "frag_slug": "lovecandle", "title": "Love Candle", "rarity": "RARE", "stars": 1127.5, "ton": 18.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "flying_broom", "frag_slug": "flyingbroom", "title": "Flying Broom", "rarity": "RARE", "stars": 1190, "ton": 19.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "mad_pumpkin", "frag_slug": "madpumpkin", "title": "Mad Pumpkin", "rarity": "RARE", "stars": 1190, "ton": 19.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "lucky_locket", "frag_slug": "luckylocket", "title": "Lucky Locket", "rarity": "RARE", "stars": 1252.75, "ton": 20.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "record_player", "frag_slug": "recordplayer", "title": "Record Player", "rarity": "RARE", "stars": 1252.75, "ton": 20.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "valentine_box", "frag_slug": "valentinebox", "title": "Valentine Box", "rarity": "RARE", "stars": 1315.25, "ton": 21.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "crystal_ball", "frag_slug": "crystalball", "title": "Crystal Ball", "rarity": "EPIC", "stars": 1503.25, "ton": 24.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "ionic_dryer", "frag_slug": "ionicdryer", "title": "Ionic Dryer", "rarity": "EPIC", "stars": 1565.75, "ton": 25.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "love_potion", "frag_slug": "lovepotion", "title": "Love Potion", "rarity": "EPIC", "stars": 1565.75, "ton": 25.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "snoop_cigar", "frag_slug": "snoopcigar", "title": "Snoop Cigar", "rarity": "EPIC", "stars": 1565.75, "ton": 25.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "trapped_heart", "frag_slug": "trappedheart", "title": "Trapped Heart", "rarity": "EPIC", "stars": 1753.75, "ton": 28.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "ufc_strike", "frag_slug": "ufcstrike", "title": "UFC Strike", "rarity": "EPIC", "stars": 1816.5, "ton": 29.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "cupid_charm", "frag_slug": "cupidcharm", "title": "Cupid Charm", "rarity": "EPIC", "stars": 2192.25, "ton": 35.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "sky_stilettos", "frag_slug": "skystilettos", "title": "Sky Stilettos", "rarity": "EPIC", "stars": 2192.25, "ton": 35.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "bling_binky", "frag_slug": "blingbinky", "title": "Bling Binky", "rarity": "EPIC", "stars": 2442.75, "ton": 39.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "rare_bird", "frag_slug": "rarebird", "title": "Rare Bird", "rarity": "EPIC", "stars": 2505.5, "ton": 40.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "khabibs_papakha", "frag_slug": "khabibspapakha", "title": "Khabib's Papakha", "rarity": "EPIC", "stars": 2818.5, "ton": 45.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "electric_skull", "frag_slug": "electricskull", "title": "Electric Skull", "rarity": "EPIC", "stars": 3069, "ton": 49.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "toy_bear", "frag_slug": "toybear", "title": "Toy Bear", "rarity": "EPIC", "stars": 3131.75, "ton": 50.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "signet_ring", "frag_slug": "signetring", "title": "Signet Ring", "rarity": "EPIC", "stars": 3319.75, "ton": 53.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "eternal_rose", "frag_slug": "eternalrose", "title": "Eternal Rose", "rarity": "EPIC", "stars": 3445, "ton": 55.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "genie_lamp", "frag_slug": "genielamp", "title": "Genie Lamp", "rarity": "EPIC", "stars": 3632.75, "ton": 58.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "neko_helmet", "frag_slug": "nekohelmet", "title": "Neko Helmet", "rarity": "EPIC", "stars": 3632.75, "ton": 58.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "diamond_ring", "frag_slug": "diamondring", "title": "Diamond Ring", "rarity": "EPIC", "stars": 3758, "ton": 60.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "bonded_ring", "frag_slug": "bondedring", "title": "Bonded Ring", "rarity": "EPIC", "stars": 3946, "ton": 63.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "voodoo_doll", "frag_slug": "voodoodoll", "title": "Voodoo Doll", "rarity": "EPIC", "stars": 3946, "ton": 63.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "vintage_cigar", "frag_slug": "vintagecigar", "title": "Vintage Cigar", "rarity": "EPIC", "stars": 4321.75, "ton": 69.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "sharp_tongue", "frag_slug": "sharptongue", "title": "Sharp Tongue", "rarity": "EPIC", "stars": 4384.5, "ton": 70.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "swiss_watch", "frag_slug": "swisswatch", "title": "Swiss Watch", "rarity": "LEGENDARY", "stars": 5324, "ton": 85.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "kissed_frog", "frag_slug": "kissedfrog", "title": "Kissed Frog", "rarity": "LEGENDARY", "stars": 5950.25, "ton": 95.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "magic_potion", "frag_slug": "magicpotion", "title": "Magic Potion", "rarity": "LEGENDARY", "stars": 6200.75, "ton": 99.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "artisan_brick", "frag_slug": "artisanbrick", "title": "Artisan Brick", "rarity": "LEGENDARY", "stars": 6263.5, "ton": 100.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "gem_signet", "frag_slug": "gemsignet", "title": "Gem Signet", "rarity": "LEGENDARY", "stars": 6576.75, "ton": 105.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "perfumed_bottle", "frag_slug": "perfumebottle", "title": "Perfume Bottle", "rarity": "LEGENDARY", "stars": 6702, "ton": 107.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "low_rider", "frag_slug": "lowrider", "title": "Low Rider", "rarity": "LEGENDARY", "stars": 6827.25, "ton": 109.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "ion_gem", "frag_slug": "iongem", "title": "Ion Gem", "rarity": "LEGENDARY", "stars": 6952.5, "ton": 111.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "mini_oscar", "frag_slug": "minioscar", "title": "Mini Oscar", "rarity": "LEGENDARY", "stars": 7578.75, "ton": 121.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "hoarse_horse", "frag_slug": "hoarsehorse", "title": "Hoarse Horse", "rarity": "LEGENDARY", "stars": 9332.5, "ton": 149.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "westside_sign", "frag_slug": "westsidesign", "title": "Westside Sign", "rarity": "LEGENDARY", "stars": 10522.75, "ton": 168.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "nail_bracelet", "frag_slug": "nailbracelet", "title": "Nail Bracelet", "rarity": "LEGENDARY", "stars": 11274.25, "ton": 180.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "mighty_arm", "frag_slug": "mightyarm", "title": "Mighty Arm", "rarity": "LEGENDARY", "stars": 11775.5, "ton": 188.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "astral_shard", "frag_slug": "astralshard", "title": "Astral Shard", "rarity": "LEGENDARY", "stars": 11838, "ton": 189.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "loot_bag", "frag_slug": "lootbag", "title": "Loot Bag", "rarity": "LEGENDARY", "stars": 11900.75, "ton": 190.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "heroic_helmet", "frag_slug": "heroichelmet", "title": "Heroic Helmet", "rarity": "MYTHIC", "stars": 16285, "ton": 260.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "durovs_glasses", "frag_slug": "durovsglasses", "title": "Durov's Glasses", "rarity": "MYTHIC", "stars": 18790.5, "ton": 300.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "scared_cat", "frag_slug": "scaredcat", "title": "Scared Cat", "rarity": "MYTHIC", "stars": 20231, "ton": 323.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
    {"slug": "precious_peach", "frag_slug": "preciouspeach", "title": "Precious Peach", "rarity": "MYTHIC", "stars": 27810, "ton": 444.0, "c1": "#EF4444", "c2": "#FB923C", "shape": "crown_orb"},
    {"slug": "resistance_dog", "frag_slug": "resistancedog", "title": "Resistance Dog", "rarity": "MYTHIC", "stars": 36641.5, "ton": 585.0, "c1": "#22D3EE", "c2": "#38BDF8", "shape": "orb"},
    {"slug": "durovs_cap", "frag_slug": "durovscap", "title": "Durov's Cap", "rarity": "MYTHIC", "stars": 37455.75, "ton": 598.0, "c1": "#10B981", "c2": "#34D399", "shape": "gem"},
    {"slug": "heart_locket", "frag_slug": "heartlocket", "title": "Heart Locket", "rarity": "MYTHIC", "stars": 111365, "ton": 1778.0, "c1": "#818CF8", "c2": "#A78BFA", "shape": "shard"},
    {"slug": "intelligence_cup", "frag_slug": "intelligencecup", "title": "Intelligence Cup", "rarity": "MYTHIC", "stars": 172246.25, "ton": 2750.0, "c1": "#F59E0B", "c2": "#FACC15", "shape": "trophy"},
    {"slug": "algorithm_cup", "frag_slug": "algorithmcup", "title": "Algorithm Cup", "rarity": "MYTHIC", "stars": 187905, "ton": 3000.0, "c1": "#EC4899", "c2": "#F472B6", "shape": "rose"},
    {"slug": "plush_pepe", "frag_slug": "plushpepe", "title": "Plush Pepe", "rarity": "MYTHIC", "stars": 556699.75, "ton": 8888.0, "c1": "#0EA5E9", "c2": "#6366F1", "shape": "potion"},
]

# 11 Regular Telegram Shop Gifts (exact official TG Star shop prices, emojis & gift IDs, sorted by value)
TG_REGULAR_GIFTS = [
    {"slug": "reg_bear", "title": "Мишка", "emoji": "🧸", "rarity": "COMMON", "stars": 15, "tg_gift_id": "5170233102089322756", "c1": "#D97706", "c2": "#FCD34D", "shape": "bear"},
    {"slug": "reg_heart", "title": "Сердечко", "emoji": "💝", "rarity": "COMMON", "stars": 15, "tg_gift_id": "5170145012310081615", "c1": "#EF4444", "c2": "#FB7185", "shape": "heart"},
    {"slug": "reg_rose", "title": "Роза", "emoji": "🌹", "rarity": "COMMON", "stars": 25, "tg_gift_id": "5168103777563050263", "c1": "#E11D48", "c2": "#F472B6", "shape": "rose"},
    {"slug": "reg_giftbox", "title": "Подарок", "emoji": "🎁", "rarity": "COMMON", "stars": 25, "tg_gift_id": "5170250947678437525", "c1": "#3B82F6", "c2": "#22D3EE", "shape": "bag"},
    {"slug": "reg_cake", "title": "Тортик", "emoji": "🎂", "rarity": "UNCOMMON", "stars": 50, "tg_gift_id": "5170144170496491616", "c1": "#F59E0B", "c2": "#F472B6", "shape": "orb"},
    {"slug": "reg_bouquet", "title": "Букет", "emoji": "💐", "rarity": "UNCOMMON", "stars": 50, "tg_gift_id": "5170314324215857265", "c1": "#10B981", "c2": "#F472B6", "shape": "rose"},
    {"slug": "reg_rocket", "title": "Ракета", "emoji": "🚀", "rarity": "UNCOMMON", "stars": 50, "tg_gift_id": "5170564780938756245", "c1": "#38BDF8", "c2": "#F97316", "shape": "rocket"},
    {"slug": "reg_champagne", "title": "Шампанское", "emoji": "🍾", "rarity": "UNCOMMON", "stars": 50, "tg_gift_id": "6028601630662853006", "c1": "#EAB308", "c2": "#22D3EE", "shape": "potion"},
    {"slug": "reg_ring", "title": "Кольцо", "emoji": "💍", "rarity": "RARE", "stars": 100, "tg_gift_id": "5170690322832818290", "c1": "#38BDF8", "c2": "#A78BFA", "shape": "ring"},
    {"slug": "reg_trophy", "title": "Кубок", "emoji": "🏆", "rarity": "RARE", "stars": 100, "tg_gift_id": "5168043875654172773", "c1": "#FACC15", "c2": "#FB923C", "shape": "trophy"},
    {"slug": "reg_diamond", "title": "Бриллиант", "emoji": "💎", "rarity": "RARE", "stars": 100, "tg_gift_id": "5170521118301225164", "c1": "#22D3EE", "c2": "#38BDF8", "shape": "gem"},
]

ALL_GIFT_PRESETS = {g["slug"]: g for g in (TG_NFT_GIFTS + TG_REGULAR_GIFTS)}

STARTER_CASES = [
    {
        "title": "Неон Старт",
        "subtitle": "Доступный кейс для первого дропа и разгона",
        "badge_text": "ХИТ",
        "price_stars": 25.0,
        "accent_color": "#22D3EE",
        "image_url": "/api/gift-art/case_neon_start",
        "sort_order": 1,
        "prizes": [
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_bear", "title": "Мишка", "rarity": "COMMON", "stars_value": 15, "prem_days": 0, "weight": 340, "image_url": "/api/gift-art/reg_bear"},
            {"prize_type": "STARS", "gift_slug": "", "title": "18 звёзд", "rarity": "COMMON", "stars_value": 18, "prem_days": 0, "weight": 260, "image_url": "/api/gift-art/stars_pack"},
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_rose", "title": "Роза", "rarity": "COMMON", "stars_value": 25, "prem_days": 0, "weight": 190, "image_url": "/api/gift-art/reg_rose"},
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_cake", "title": "Тортик", "rarity": "UNCOMMON", "stars_value": 50, "prem_days": 0, "weight": 115, "image_url": "/api/gift-art/reg_cake"},
            {"prize_type": "STARS", "gift_slug": "", "title": "75 звёзд", "rarity": "RARE", "stars_value": 75, "prem_days": 0, "weight": 62, "image_url": "/api/gift-art/stars_pack"},
            {"prize_type": "NFT_GIFT", "gift_slug": "kissed_frog", "title": "Kissed Frog NFT", "rarity": "EPIC", "stars_value": 130, "prem_days": 0, "weight": 25, "image_url": "/api/gift-art/kissed_frog"},
            {"prize_type": "NFT_GIFT", "gift_slug": "toy_bear", "title": "Toy Bear NFT", "rarity": "LEGENDARY", "stars_value": 180, "prem_days": 0, "weight": 8, "image_url": "/api/gift-art/toy_bear"},
        ],
    },
    {
        "title": "Кибер Подарки",
        "subtitle": "Баланс регулярных и редких Telegram подарков",
        "badge_text": "ТОП",
        "price_stars": 65.0,
        "accent_color": "#818CF8",
        "image_url": "/api/gift-art/case_cyber",
        "sort_order": 2,
        "prizes": [
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_rose", "title": "Роза", "rarity": "COMMON", "stars_value": 25, "prem_days": 0, "weight": 290, "image_url": "/api/gift-art/reg_rose"},
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_bouquet", "title": "Букет", "rarity": "UNCOMMON", "stars_value": 50, "prem_days": 0, "weight": 270, "image_url": "/api/gift-art/reg_bouquet"},
            {"prize_type": "STARS", "gift_slug": "", "title": "80 звёзд", "rarity": "UNCOMMON", "stars_value": 80, "prem_days": 0, "weight": 170, "image_url": "/api/gift-art/stars_pack"},
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_ring", "title": "Кольцо", "rarity": "RARE", "stars_value": 100, "prem_days": 0, "weight": 135, "image_url": "/api/gift-art/reg_ring"},
            {"prize_type": "PREMIUM", "gift_slug": "", "title": "Premium 10 дней", "rarity": "RARE", "stars_value": 120, "prem_days": 10, "weight": 55, "image_url": "/api/gift-art/premium_crown"},
            {"prize_type": "NFT_GIFT", "gift_slug": "electric_skull", "title": "Electric Skull NFT", "rarity": "EPIC", "stars_value": 145, "prem_days": 0, "weight": 52, "image_url": "/api/gift-art/electric_skull"},
            {"prize_type": "NFT_GIFT", "gift_slug": "magic_potion", "title": "Magic Potion NFT", "rarity": "LEGENDARY", "stars_value": 310, "prem_days": 0, "weight": 20, "image_url": "/api/gift-art/magic_potion"},
            {"prize_type": "NFT_GIFT", "gift_slug": "ion_gem", "title": "Ion Gem NFT", "rarity": "MYTHIC", "stars_value": 780, "prem_days": 0, "weight": 8, "image_url": "/api/gift-art/ion_gem"},
        ],
    },
    {
        "title": "Золотой VIP",
        "subtitle": "Высокий шанс на NFT подарки и Premium подписку",
        "badge_text": "VIP",
        "price_stars": 190.0,
        "accent_color": "#FFC107",
        "image_url": "/api/gift-art/case_gold_vip",
        "sort_order": 3,
        "prizes": [
            {"prize_type": "REGULAR_GIFT", "gift_slug": "reg_trophy", "title": "Кубок", "rarity": "COMMON", "stars_value": 100, "prem_days": 0, "weight": 310, "image_url": "/api/gift-art/reg_trophy"},
            {"prize_type": "STARS", "gift_slug": "", "title": "160 звёзд", "rarity": "UNCOMMON", "stars_value": 160, "prem_days": 0, "weight": 250, "image_url": "/api/gift-art/stars_pack"},
            {"prize_type": "NFT_GIFT", "gift_slug": "diamond_ring", "title": "Diamond Ring NFT", "rarity": "UNCOMMON", "stars_value": 165, "prem_days": 0, "weight": 175, "image_url": "/api/gift-art/diamond_ring"},
            {"prize_type": "PREMIUM", "gift_slug": "", "title": "Premium 30 дней", "rarity": "RARE", "stars_value": 240, "prem_days": 30, "weight": 95, "image_url": "/api/gift-art/premium_crown"},
            {"prize_type": "NFT_GIFT", "gift_slug": "crystal_ball", "title": "Crystal Ball NFT", "rarity": "RARE", "stars_value": 350, "prem_days": 0, "weight": 85, "image_url": "/api/gift-art/crystal_ball"},
            {"prize_type": "NFT_GIFT", "gift_slug": "eternal_rose", "title": "Eternal Rose NFT", "rarity": "EPIC", "stars_value": 480, "prem_days": 0, "weight": 55, "image_url": "/api/gift-art/eternal_rose"},
            {"prize_type": "NFT_GIFT", "gift_slug": "swiss_watch", "title": "Swiss Watch NFT", "rarity": "LEGENDARY", "stars_value": 720, "prem_days": 0, "weight": 22, "image_url": "/api/gift-art/swiss_watch"},
            {"prize_type": "NFT_GIFT", "gift_slug": "astral_shard", "title": "Astral Shard NFT", "rarity": "MYTHIC", "stars_value": 1450, "prem_days": 0, "weight": 8, "image_url": "/api/gift-art/astral_shard"},
        ],
    },
    {
        "title": "Telegram Легенды",
        "subtitle": "Топовые NFT коллекции и Premium Навсегда",
        "badge_text": "NFT",
        "price_stars": 550.0,
        "accent_color": "#00E676",
        "image_url": "/api/gift-art/case_legend",
        "sort_order": 4,
        "prizes": [
            {"prize_type": "NFT_GIFT", "gift_slug": "magic_potion", "title": "Magic Potion NFT", "rarity": "UNCOMMON", "stars_value": 310, "prem_days": 0, "weight": 340, "image_url": "/api/gift-art/magic_potion"},
            {"prize_type": "NFT_GIFT", "gift_slug": "signet_ring", "title": "Signet Ring NFT", "rarity": "RARE", "stars_value": 430, "prem_days": 0, "weight": 270, "image_url": "/api/gift-art/signet_ring"},
            {"prize_type": "STARS", "gift_slug": "", "title": "620 звёзд", "rarity": "RARE", "stars_value": 620, "prem_days": 0, "weight": 170, "image_url": "/api/gift-art/stars_pack"},
            {"prize_type": "NFT_GIFT", "gift_slug": "scared_cat", "title": "Scared Cat NFT", "rarity": "EPIC", "stars_value": 920, "prem_days": 0, "weight": 120, "image_url": "/api/gift-art/scared_cat"},
            {"prize_type": "NFT_GIFT", "gift_slug": "loot_bag", "title": "Loot Bag NFT", "rarity": "LEGENDARY", "stars_value": 1600, "prem_days": 0, "weight": 55, "image_url": "/api/gift-art/loot_bag"},
            {"prize_type": "NFT_GIFT", "gift_slug": "precious_peach", "title": "Precious Peach NFT", "rarity": "LEGENDARY", "stars_value": 1850, "prem_days": 0, "weight": 30, "image_url": "/api/gift-art/precious_peach"},
            {"prize_type": "PREMIUM", "gift_slug": "", "title": "Premium Навсегда", "rarity": "MYTHIC", "stars_value": 2500, "prem_days": -1, "weight": 8, "image_url": "/api/gift-art/premium_crown"},
            {"prize_type": "NFT_GIFT", "gift_slug": "durovs_cap", "title": "Durov's Cap NFT", "rarity": "MYTHIC", "stars_value": 3500, "prem_days": 0, "weight": 5, "image_url": "/api/gift-art/durovs_cap"},
            {"prize_type": "NFT_GIFT", "gift_slug": "plush_pepe", "title": "Plush Pepe NFT", "rarity": "MYTHIC", "stars_value": 4200, "prem_days": 0, "weight": 2, "image_url": "/api/gift-art/plush_pepe"},
        ],
    },
]

STARTER_GAMES = [
    {
        "game_key": "crash",
        "title": "Ракетка",
        "subtitle": "Забери иксы до взрыва ракеты",
        "status_tag": "ENABLED",
        "min_bet": 5.0,
        "max_bet": 5000.0,
        "house_edge_pct": 8.0,
        "accent_color": "#4D7CFF",
        "image_url": "/api/gift-art/game_crash",
        "sort_order": 1,
    },
    {
        "game_key": "mines",
        "title": "Мины",
        "subtitle": "Поле 5x5: открывай кристаллы без мин",
        "status_tag": "ENABLED",
        "min_bet": 5.0,
        "max_bet": 3500.0,
        "house_edge_pct": 9.0,
        "accent_color": "#00E676",
        "image_url": "/api/gift-art/game_mines",
        "sort_order": 2,
    },
    {
        "game_key": "coinflip",
        "title": "Орёл и Решка",
        "subtitle": "Моментальный бросок на x1.90",
        "status_tag": "ENABLED",
        "min_bet": 5.0,
        "max_bet": 5000.0,
        "house_edge_pct": 5.0,
        "accent_color": "#FFC107",
        "image_url": "/api/gift-art/game_coinflip",
        "sort_order": 3,
    },
    {
        "game_key": "dice",
        "title": "Кубики",
        "subtitle": "Бросай кубик 1–6: больше/меньше, чёт/нечет или точное число",
        "status_tag": "ENABLED",
        "min_bet": 5.0,
        "max_bet": 5000.0,
        "house_edge_pct": 6.0,
        "accent_color": "#818CF8",
        "image_url": "/api/gift-art/game_dice",
        "sort_order": 4,
    },
    {
        "game_key": "wheel",
        "title": "Колесо Фортуны",
        "subtitle": "Секторы до x10 с выбором риска",
        "status_tag": "ENABLED",
        "min_bet": 10.0,
        "max_bet": 4000.0,
        "house_edge_pct": 10.0,
        "accent_color": "#F472B6",
        "image_url": "/api/gift-art/game_wheel",
        "sort_order": 5,
    },
    {
        "game_key": "upgrader",
        "title": "Апгрейдер",
        "subtitle": "Крути колесо шанса и умножай ставку",
        "status_tag": "ENABLED",
        "min_bet": 1.0,
        "max_bet": 5000.0,
        "house_edge_pct": 8.0,
        "accent_color": "#00E676",
        "image_url": "/api/gift-art/game_upgrader",
        "sort_order": 6,
    },
]

DEFAULT_FAKE_FEED_CONFIG: dict[str, Any] = {
    "enabled": True,
    "ruPct": 60,
    "enPct": 40,
    "minStars": 100.0,
    "maxStars": 200.0,
    "intervalSec": 4,
    "tiers": [
        {"min": 100.0, "max": 150.0, "pct": 98.0},
        {"min": 150.0, "max": 190.0, "pct": 1.0},
        {"min": 190.0, "max": 200.0, "pct": 1.0},
    ],
}

# ==============================================================================
# 2. TINY PNG ICON + SVG GIFT / GAME ART GENERATOR
# ==============================================================================
def _make_brand_png() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    w, h = 64, 64
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            dx = x - 31.5
            dy = y - 31.5
            dist = math.sqrt(dx * dx + dy * dy)
            if dist > 30:
                row.extend((0, 0, 0, 0))
            elif dist > 27:
                row.extend((34, 211, 238, 255))
            else:
                in_star = (abs(dx) + abs(dy) < 16) or (abs(dx * 0.7) < 5 and abs(dy) < 19)
                if in_star:
                    row.extend((255, 213, 79, 255))
                else:
                    row.extend((13, 18, 31, 255))
        rows.append(bytes(row))
    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"".join(rows), 9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

MINI_PNG_ICON = _make_brand_png()


FRAGMENT_SLUG_OVERRIDES = {
    "perfumed_bottle": "perfumebottle",
    **{g["slug"]: g["frag_slug"] for g in TG_NFT_GIFTS if g.get("frag_slug")},
}


def _frag_slug(slug: str) -> str:
    return FRAGMENT_SLUG_OVERRIDES.get(slug, slug.replace("_", ""))


FRAGMENT_GIFT_SLUGS = {
    g["slug"]: f"https://nft.fragment.com/gift/{_frag_slug(g['slug'])}-1.medium.jpg"
    for g in TG_NFT_GIFTS
}
FRAGMENT_PRICE_NAMES = {
    g["slug"]: _frag_slug(g["slug"])
    for g in TG_NFT_GIFTS
}
CHANGES_GIFT_URLS = {
    rg["slug"]: f"https://cdn.changes.tg/gifts/originals/{rg['tg_gift_id']}/Original.png"
    for rg in TG_REGULAR_GIFTS
}
GIFT_IMAGE_CANDIDATES: dict[str, list[str]] = {}
for _ng in TG_NFT_GIFTS:
    _slug_clean = _frag_slug(_ng["slug"])
    _title_enc = urllib.parse.quote(str(_ng["title"]))
    GIFT_IMAGE_CANDIDATES[_ng["slug"]] = [
        f"https://nft.fragment.com/gift/{_slug_clean}-1.medium.jpg",
        f"https://fragment.com/file/gifts/{_slug_clean}/thumb.webp",
        f"https://nft.fragment.com/gift/{_slug_clean}-1.large.jpg",
        f"https://cdn.changes.tg/gifts/originals/{_title_enc}/Original.png",
    ]
for _rg in TG_REGULAR_GIFTS:
    _gid = _rg["tg_gift_id"]
    GIFT_IMAGE_CANDIDATES[_rg["slug"]] = [
        f"https://cdn.changes.tg/gifts/originals/{_gid}/Original.png",
        f"https://cdn.changes.tg/gifts/originals/{_gid}/256.png",
        f"https://cdn.changes.tg/gifts/originals/{_gid}/512.png",
    ]
LIVE_TG_GIFT_FILE_URLS: dict[str, str] = {}


def build_gift_art_svg(slug: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]", "", str(slug or "stars_pack"))
    if s.startswith("case_"):
        palette = {
            "case_neon_start": ("#22D3EE", "#2563EB", "NEON"),
            "case_cyber": ("#818CF8", "#EC4899", "CYBER"),
            "case_gold_vip": ("#FFC107", "#F97316", "VIP"),
            "case_legend": ("#00E676", "#06B6D4", "NFT"),
        }
        c1, c2, lbl = palette.get(s, ("#22D3EE", "#818CF8", "CASE"))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 140" fill="none">
<defs>
  <radialGradient id="cbg_{s}" cx="50%" cy="45%" r="65%"><stop stop-color="{c1}" stop-opacity=".34"/><stop offset="1" stop-color="#070B14"/></radialGradient>
  <linearGradient id="cg_{s}" x1="0" y1="0" x2="180" y2="140"><stop stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
  <linearGradient id="gl_{s}" x1="34" y1="30" x2="146" y2="90"><stop stop-color="#FFFFFF" stop-opacity=".35"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>
</defs>
<rect width="180" height="140" rx="22" fill="#070B14"/>
<rect width="180" height="140" rx="22" fill="url(#cbg_{s})"/>
<ellipse cx="90" cy="116" rx="54" ry="9" fill="{c1}" fill-opacity=".22"/>
<rect x="30" y="38" width="120" height="72" rx="18" fill="#0F172A" stroke="url(#cg_{s})" stroke-width="3"/>
<path d="M30 56c0-10 8-18 18-18h84c10 0 18 8 18 18v8H30v-8z" fill="url(#cg_{s})" fill-opacity=".22"/>
<path d="M36 42h108v18H36z" fill="url(#gl_{s})"/>
<path d="M30 64h120" stroke="url(#cg_{s})" stroke-width="2.5"/>
<rect x="74" y="55" width="32" height="18" rx="7" fill="url(#cg_{s})"/>
<circle cx="90" cy="64" r="3.5" fill="#070B14"/>
<polygon points="90,14 96,26 109,28 99,36 102,48 90,41 78,48 81,36 71,28 84,26" fill="#FFD54F" stroke="#FFFBEB" stroke-width="1.4"/>
<text x="90" y="97" text-anchor="middle" fill="#F8FAFC" font-family="sans-serif" font-size="14" font-weight="900" letter-spacing="1.8">{lbl}</text>
</svg>'''
    if s.startswith("game_"):
        gp = {
            "game_crash": ("#4D7CFF", "#163896", '''<g opacity=".45" stroke="#4D7CFF" stroke-width=".7"><path d="M18 42h144M18 70h144M18 98h144M52 20v102M96 20v102M140 20v102"/></g>
<circle cx="34" cy="30" r="1.4" fill="#DCE9FF"/><circle cx="68" cy="24" r="1.2" fill="#8CB3FF"/><circle cx="152" cy="34" r="1.6" fill="#FFD54F"/><circle cx="144" cy="96" r="1.2" fill="#DCE9FF"/><circle cx="44" cy="58" r="1.1" fill="#8CB3FF"/>
<path d="M22 112Q78 96 130 34L130 114H22Z" fill="url(#gg_{s})" fill-opacity=".28"/>
<path d="M22 112Q78 96 130 34" stroke="#4D7CFF" stroke-width="4.5" stroke-linecap="round"/>
<path d="M114 48l10 8-16 14z" fill="#FF7A45" fill-opacity=".9"/>
<path d="M122 24l26 4-10 24-6-13-10-5z" fill="#EEF4FF" stroke="#4D7CFF" stroke-width="1.6" stroke-linejoin="round"/>
<circle cx="133" cy="35" r="3.4" fill="#3B68E8"/>
<rect x="26" y="20" width="42" height="19" rx="7" fill="#0B1638" stroke="#4D7CFF" stroke-opacity=".6"/><text x="47" y="33" text-anchor="middle" fill="#DCE9FF" font-family="sans-serif" font-size="10.5" font-weight="900">x25+</text>'''),
            "game_mines": ("#00E676", "#0D276E", '''<g opacity=".3" stroke="#1E42A8" stroke-width=".8"><circle cx="90" cy="70" r="50"/><circle cx="90" cy="70" r="32"/></g>
<rect x="33" y="22" width="32" height="32" rx="9" fill="#00E676" fill-opacity=".24" stroke="#00E676" stroke-width="2"/><polygon points="49,28 58,38 49,48 40,38" fill="#6EE7B7"/>
<rect x="74" y="22" width="32" height="32" rx="9" fill="#0B1329" stroke="#23376B" stroke-width="1.8"/><circle cx="90" cy="38" r="3" fill="#3B68E8" fill-opacity=".6"/>
<rect x="115" y="22" width="32" height="32" rx="9" fill="#00E676" fill-opacity=".24" stroke="#00E676" stroke-width="2"/><polygon points="131,28 140,38 131,48 122,38" fill="#6EE7B7"/>
<rect x="33" y="63" width="32" height="32" rx="9" fill="#0B1329" stroke="#23376B" stroke-width="1.8"/><circle cx="49" cy="79" r="3" fill="#3B68E8" fill-opacity=".6"/>
<rect x="74" y="63" width="32" height="32" rx="9" fill="#EF4444" fill-opacity=".24" stroke="#EF4444" stroke-width="2"/><circle cx="90" cy="79" r="8" fill="#EF4444"/><path d="M90 67v5M90 86v5M78 79h5M97 79h5" stroke="#FCA5A5" stroke-width="2" stroke-linecap="round"/>
<rect x="115" y="63" width="32" height="32" rx="9" fill="#00E676" fill-opacity=".24" stroke="#00E676" stroke-width="2"/><polygon points="131,69 140,79 131,89 122,79" fill="#6EE7B7"/>
<rect x="52" y="103" width="76" height="19" rx="7" fill="#091532" stroke="#00E676" stroke-opacity=".5"/><text x="90" y="116" text-anchor="middle" fill="#6EE7B7" font-family="sans-serif" font-size="10" font-weight="900">5x5 VAULT</text>'''),
            "game_coinflip": ("#FFC107", "#163896", '''<ellipse cx="90" cy="112" rx="38" ry="8" fill="#000" fill-opacity=".55"/>
<circle cx="90" cy="64" r="41" fill="url(#gg_{s})" fill-opacity=".28" stroke="#FFD54F" stroke-width="3.8"/>
<circle cx="90" cy="64" r="32" fill="#1F1400" fill-opacity=".42" stroke="#FDE047" stroke-width="1.4" stroke-dasharray="4 3"/>
<polygon points="90,41 96.5,55 112,57 100.5,67.5 103.5,83 90,75.5 76.5,83 79.5,67.5 68,57 83.5,55" fill="#FFD54F" stroke="#FFFBEB" stroke-width="1.2"/>
<path d="M64 36c8-6 18-9 29-8" stroke="#FFF" stroke-opacity=".5" stroke-width="2.4" stroke-linecap="round"/>
<rect x="64" y="101" width="52" height="19" rx="7" fill="#1C1404" stroke="#FFD54F" stroke-opacity=".6"/><text x="90" y="114" text-anchor="middle" fill="#FFD54F" font-family="sans-serif" font-size="10.5" font-weight="900">x1.90</text>'''),
            "game_dice": ("#818CF8", "#163896", '''<ellipse cx="90" cy="113" rx="36" ry="7" fill="#000" fill-opacity=".55"/>
<rect x="50" y="25" width="80" height="80" rx="20" fill="#0E1730" stroke="#818CF8" stroke-width="3"/>
<rect x="56" y="31" width="68" height="30" rx="13" fill="#4D7CFF" fill-opacity=".12"/>
<circle cx="71" cy="46" r="6.5" fill="#DCE9FF"/><circle cx="109" cy="46" r="6.5" fill="#DCE9FF"/>
<circle cx="90" cy="65" r="7" fill="#FFD54F"/>
<circle cx="71" cy="84" r="6.5" fill="#DCE9FF"/><circle cx="109" cy="84" r="6.5" fill="#DCE9FF"/>
<rect x="57" y="106" width="66" height="18" rx="6" fill="#0E1530" stroke="#818CF8" stroke-opacity=".55"/><text x="90" y="119" text-anchor="middle" fill="#C7D2FE" font-family="sans-serif" font-size="10" font-weight="900">до x5.64</text>'''),
            "game_wheel": ("#F472B6", "#163896", '''<circle cx="90" cy="70" r="43" fill="#0B1328" stroke="#3B68E8" stroke-width="4"/>
<path d="M90 70L90 29A41 41 0 0 1 125.5 49.5Z" fill="#4D7CFF" fill-opacity=".58"/>
<path d="M90 70L125.5 49.5A41 41 0 0 1 125.5 90.5Z" fill="#F472B6" fill-opacity=".55"/>
<path d="M90 70L125.5 90.5A41 41 0 0 1 90 111Z" fill="#00E676" fill-opacity=".55"/>
<path d="M90 70L54.5 90.5A41 41 0 0 1 54.5 49.5Z" fill="#FFC107" fill-opacity=".62"/>
<circle cx="90" cy="29" r="2.2" fill="#FFD54F"/><circle cx="125" cy="50" r="2.2" fill="#FFD54F"/><circle cx="125" cy="90" r="2.2" fill="#FFD54F"/><circle cx="90" cy="111" r="2.2" fill="#FFD54F"/><circle cx="55" cy="90" r="2.2" fill="#FFD54F"/><circle cx="55" cy="50" r="2.2" fill="#FFD54F"/>
<circle cx="90" cy="70" r="12" fill="#091330" stroke="#FFD54F" stroke-width="2.5"/><circle cx="90" cy="70" r="4.5" fill="#FFD54F"/>
<polygon points="90,14 82,31 98,31" fill="#FFD54F" stroke="#06080D" stroke-width="1.2"/>'''),
            "game_upgrader": ("#00E676", "#163896", '''<circle cx="90" cy="71" r="42" fill="#080F22" stroke="#1E3A8A" stroke-width="6"/>
<path d="M90 29 A42 42 0 1 1 53.6 92" fill="none" stroke="#00E676" stroke-width="7.5" stroke-linecap="round"/>
<circle cx="90" cy="71" r="23" fill="#0B1328" stroke="#4D7CFF" stroke-width="2.2"/>
<path d="M90 82V60M82 68l8-8 8 8" stroke="#00E676" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
<polygon points="90,15 83,30 97,30" fill="#FFD54F" stroke="#06080D" stroke-width="1.2"/>'''),
        }
        c1, c2, shape = gp.get(s, ("#4D7CFF", "#163896", '<circle cx="90" cy="70" r="34" stroke="#4D7CFF" stroke-width="3"/>'))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 140" fill="none">
<defs>
  <radialGradient id="gbg_{s}" cx="50%" cy="46%" r="68%"><stop stop-color="{c1}" stop-opacity=".28"/><stop offset=".55" stop-color="{c2}" stop-opacity=".18"/><stop offset="1" stop-color="#06080D"/></radialGradient>
  <linearGradient id="gg_{s}" x1="20" y1="20" x2="160" y2="120"><stop stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
</defs>
<rect width="180" height="140" rx="22" fill="#06080D"/>
<rect width="180" height="140" rx="22" fill="url(#gbg_{s})"/>
<rect x="1.5" y="1.5" width="177" height="137" rx="20.5" stroke="{c1}" stroke-opacity=".24" stroke-width="1.5"/>
{shape}
</svg>'''
    if s == "stars_pack":
        return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<defs><radialGradient id="spg" cx="50%" cy="45%" r="55%"><stop stop-color="#FFD54F" stop-opacity=".42"/><stop offset="1" stop-color="#070B14"/></radialGradient></defs>
<rect width="140" height="140" rx="26" fill="url(#spg)"/>
<polygon points="70,22 84,50 115,54 92,76 98,107 70,92 42,107 48,76 25,54 56,50" fill="#FFC107" stroke="#FFFBEB" stroke-width="2.8" stroke-linejoin="round"/>
<polygon points="70,32 79,52 100,55 85,70 89,91 70,81 51,91 55,70 40,55 61,52" fill="#FFFBEB" fill-opacity=".28"/>
</svg>'''
    if s == "premium_crown":
        return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<defs><radialGradient id="pcg" cx="50%" cy="45%" r="55%"><stop stop-color="#FACC15" stop-opacity=".38"/><stop offset="1" stop-color="#070B14"/></radialGradient></defs>
<rect width="140" height="140" rx="26" fill="url(#pcg)"/>
<path d="M26 50l22 20L70 34l22 36 22-20-8 46H34l-8-46z" fill="#FACC15" stroke="#FEF08A" stroke-width="3" stroke-linejoin="round"/>
<circle cx="26" cy="46" r="4.5" fill="#22D3EE"/><circle cx="70" cy="30" r="5" fill="#38BDF8"/><circle cx="114" cy="46" r="4.5" fill="#22D3EE"/>
</svg>'''
    g = ALL_GIFT_PRESETS.get(s)
    c1 = g["c1"] if g else "#22D3EE"
    c2 = g["c2"] if g else "#818CF8"
    shape_kind = g["shape"] if g else "gem"
    if shape_kind == "gem":
        inner = f'<polygon points="40,34 100,34 116,58 70,112 24,58" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M24 58h92M70 112L50 58l20-24 20 24-20 54" stroke="#FFF" stroke-opacity=".55" stroke-width="2"/>'
    elif shape_kind == "ring":
        inner = f'<circle cx="70" cy="78" r="28" stroke="url(#mg_{s})" stroke-width="8"/><polygon points="70,22 86,40 70,54 54,40" fill="#E0F2FE" stroke="{c2}" stroke-width="2.2"/>'
    elif shape_kind == "trophy":
        inner = f'<path d="M42 32h56v24c0 17-12 28-28 28s-28-11-28-28V32z" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M42 40H30c0 14 6 22 14 24M98 40h12c0 14-6 22-14 24M70 84v20M50 106h40" stroke="{c2}" stroke-width="3.5" stroke-linecap="round"/>'
    elif shape_kind == "heart":
        inner = f'<path d="M70 108S26 80 26 52c0-14 11-24 24-24 9 0 15 5 20 11 5-6 11-11 20-11 13 0 24 10 24 24 0 28-44 56-44 56z" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><ellipse cx="50" cy="46" rx="8" ry="4" transform="rotate(-30 50 46)" fill="#FFF" fill-opacity=".35"/>'
    elif shape_kind == "bear":
        inner = f'<circle cx="44" cy="44" r="13" fill="url(#mg_{s})" stroke="{c2}" stroke-width="2.5"/><circle cx="96" cy="44" r="13" fill="url(#mg_{s})" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="74" r="32" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><circle cx="59" cy="67" r="4" fill="#FFF"/><circle cx="81" cy="67" r="4" fill="#FFF"/><ellipse cx="70" cy="82" rx="12" ry="8" fill="#FEF3C7" fill-opacity=".85"/><circle cx="70" cy="79" r="3.5" fill="#1E293B"/>'
    elif shape_kind == "cat":
        inner = f'<polygon points="38,58 42,26 62,46" fill="{c1}" stroke="{c2}" stroke-width="2.5"/><polygon points="102,58 98,26 78,46" fill="{c1}" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="76" r="30" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><circle cx="59" cy="71" r="4.5" fill="#FDE047"/><circle cx="81" cy="71" r="4.5" fill="#FDE047"/>'
    elif shape_kind == "cap":
        inner = f'<path d="M34 76c0-22 16-36 36-36s36 14 36 36H34z" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M30 76h86c5 0 9 3.5 9 7.5s-4 6.5-11 6.5H34l-4-14z" fill="{c2}"/>'
    elif shape_kind == "bag":
        inner = f'<path d="M50 44h40l-6-14H56l-6 14z" fill="{c2}"/><path d="M36 56c0-7 6-12 14-12h40c8 0 14 5 14 12l8 38c2 8-4 14-12 14H40c-8 0-14-6-12-14l8-38z" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><text x="70" y="86" text-anchor="middle" fill="#FFD54F" font-family="sans-serif" font-size="24" font-weight="900">$</text>'
    elif shape_kind == "potion":
        inner = f'<rect x="58" y="26" width="24" height="14" rx="4" fill="{c2}"/><path d="M62 40v14L36 94c-3 6 1 14 8 14h52c7 0 11-8 8-14L78 54V40" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/>'
    elif shape_kind == "rose":
        inner = f'<circle cx="70" cy="54" r="25" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M70 79v31M70 93l17-8M70 97l-17-8" stroke="#10B981" stroke-width="3.8" stroke-linecap="round"/>'
    elif shape_kind == "watch":
        inner = f'<rect x="55" y="22" width="30" height="96" rx="9" fill="url(#mg_{s})" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="70" r="25" fill="#0F172A" stroke="{c2}" stroke-width="3.5"/><path d="M70 55v15l10 6" stroke="#22D3EE" stroke-width="3" stroke-linecap="round"/>'
    elif shape_kind == "crown_orb":
        inner = f'<circle cx="70" cy="78" r="28" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M46 44l11 9 13-14 13 14 11-9-4 16H50l-4-16z" fill="#FFD54F" stroke="#FEF08A" stroke-width="2"/><circle cx="60" cy="74" r="4" fill="#FFF"/><circle cx="80" cy="74" r="4" fill="#FFF"/>'
    elif shape_kind == "shard":
        inner = f'<polygon points="70,20 104,60 70,116 36,60" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M70 20v96M36 60h68" stroke="#FFF" stroke-opacity=".4" stroke-width="2"/>'
    elif shape_kind == "rocket":
        inner = f'<path d="M70 20c14 14 20 34 20 56H50c0-22 6-42 20-56z" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><path d="M50 64l-14 16h14M90 64l14 16H90" fill="{c2}"/><circle cx="70" cy="48" r="8" fill="#E0F2FE"/><path d="M62 82l8 22 8-22z" fill="#FFD54F"/>'
    else:
        inner = f'<circle cx="70" cy="70" r="35" fill="url(#mg_{s})" stroke="{c2}" stroke-width="3"/><circle cx="56" cy="56" r="9" fill="#FFF" fill-opacity=".28"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<defs>
  <radialGradient id="bg_{s}" cx="50%" cy="45%" r="58%"><stop stop-color="{c1}" stop-opacity=".35"/><stop offset="1" stop-color="#070B14"/></radialGradient>
  <linearGradient id="mg_{s}" x1="25" y1="25" x2="115" y2="115"><stop stop-color="{c1}" stop-opacity=".85"/><stop offset="1" stop-color="{c2}" stop-opacity=".45"/></linearGradient>
</defs>
<rect width="140" height="140" rx="26" fill="#070B14"/>
<rect width="140" height="140" rx="26" fill="url(#bg_{s})"/>
{inner}
</svg>'''


def get_cached_svg_art(slug: str) -> tuple[bytes, str]:
    clean = re.sub(r"[^a-zA-Z0-9_-]", "", str(slug or "stars_pack"))
    cached = SVG_ART_CACHE.get(clean)
    if cached:
        return cached
    raw = build_gift_art_svg(clean).encode("utf-8")
    etag = f'"cu-svg-{hashlib.sha1(raw).hexdigest()[:12]}"'
    SVG_ART_CACHE[clean] = (raw, etag)
    return raw, etag


async def sync_tg_regular_gift_icons() -> None:
    if not BOT_TOKEN or HTTP_SESSION is None:
        return
    try:
        res = await tg_api("getAvailableGifts", {})
        gifts_live = (res.get("result") or {}).get("gifts") if res.get("ok") else None
        if not isinstance(gifts_live, list):
            return
        by_id: dict[str, dict[str, Any]] = {}
        by_emoji: dict[str, dict[str, Any]] = {}
        for g in gifts_live:
            if not isinstance(g, dict):
                continue
            gid = str(g.get("id") or "")
            if gid:
                by_id[gid] = g
            st_obj = g.get("sticker") if isinstance(g.get("sticker"), dict) else {}
            emo = str(st_obj.get("emoji") or "").strip()
            if emo and emo not in by_emoji and not g.get("total_count"):
                by_emoji[emo] = g

        for rg in TG_REGULAR_GIFTS:
            slug = rg["slug"]
            gid = str(rg.get("tg_gift_id") or "")
            emo = str(rg.get("emoji") or "").strip()
            g_obj = by_id.get(gid) or (by_emoji.get(emo) if emo else None)
            if not g_obj:
                continue
            st_obj = g_obj.get("sticker") if isinstance(g_obj.get("sticker"), dict) else {}
            thumb = st_obj.get("thumbnail") if isinstance(st_obj.get("thumbnail"), dict) else {}
            fid_cands = [
                str(thumb.get("file_id") or ""),
                str(st_obj.get("file_id") or ""),
            ]
            for fid in fid_cands:
                if not fid:
                    continue
                gf = await tg_api("getFile", {"file_id": fid})
                fpath = str((gf.get("result") or {}).get("file_path") or "")
                if fpath and not fpath.lower().endswith(".tgs"):
                    LIVE_TG_GIFT_FILE_URLS[slug] = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}"
                    break
    except Exception as e:
        log.debug("sync_tg_regular_gift_icons skipped: %s", e)


async def fetch_gift_image_to_cache(slug: str) -> Optional[tuple[bytes, str, str]]:
    if HTTP_SESSION is None:
        return None
    cached = GIFT_BYTES_CACHE.get(slug)
    if cached:
        return cached
    if slug.startswith("reg_") and slug not in LIVE_TG_GIFT_FILE_URLS and BOT_TOKEN:
        await sync_tg_regular_gift_icons()
    urls: list[str] = []
    urls.extend(GIFT_IMAGE_CANDIDATES.get(slug) or [])
    if slug in LIVE_TG_GIFT_FILE_URLS:
        urls.append(LIVE_TG_GIFT_FILE_URLS[slug])
    for url in urls:
        try:
            async with HTTP_SESSION.get(
                url,
                timeout=aiohttp.ClientTimeout(total=10),
                headers={"User-Agent": "Mozilla/5.0"},
            ) as resp:
                if resp.status == 200:
                    ct = str(resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                    body = await resp.read()
                    if len(body) > 256 and not body.lstrip().startswith((b"<", b"{")):
                        if ct.startswith("image/") or url.lower().endswith((".webp", ".png", ".jpg", ".jpeg")):
                            if not ct.startswith("image/"):
                                ct = "image/webp" if url.lower().endswith(".webp") else ("image/jpeg" if url.lower().endswith((".jpg", ".jpeg")) else "image/png")
                            etag = f'"cu-img-{hashlib.sha1(body).hexdigest()[:12]}"'
                            val = (body, ct, etag)
                            GIFT_BYTES_CACHE[slug] = val
                            return val
        except Exception:
            pass
    return None


async def prewarm_gift_art() -> None:
    if HTTP_SESSION is None:
        return
    await sync_tg_regular_gift_icons()
    slugs = list(GIFT_IMAGE_CANDIDATES.keys())
    sem = asyncio.Semaphore(10)

    async def _fetch_one(slug: str) -> None:
        async with sem:
            await fetch_gift_image_to_cache(slug)

    await asyncio.gather(*(_fetch_one(s) for s in slugs), return_exceptions=True)
    log.info("Gift art cache prewarmed: %d/%d real collectibles", len(GIFT_BYTES_CACHE), len(slugs))

# ==============================================================================
# 3. GENERAL HELPERS, AUTH, SECURITY & ECONOMY MATH
# ==============================================================================
def now_ms() -> int:
    return int(time.time() * 1000)


def utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def msk_today_str() -> str:
    return datetime.fromtimestamp(time.time() + 3 * 3600, timezone.utc).strftime("%Y-%m-%d")


def msk_yesterday_str() -> str:
    return datetime.fromtimestamp(time.time() + 3 * 3600 - 86400, timezone.utc).strftime("%Y-%m-%d")


def clean_hex(col: Optional[str]) -> Optional[str]:
    if not col:
        return None
    c = str(col).strip()
    if not c:
        return None
    if not c.startswith("#"):
        c = "#" + c
    if re.fullmatch(r"#[0-9a-fA-F]{6}", c) or re.fullmatch(r"#[0-9a-fA-F]{8}", c):
        return c.upper()
    return None


def safe_json_loads(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(str(raw))
    except Exception:
        return default


def floor_quarter(val: Any) -> float:
    try:
        num = float(val or 0.0)
    except Exception:
        num = 0.0
    if not math.isfinite(num) or num <= 0.0:
        return 0.0
    q = math.floor((round(num, 6) + 1e-9) / 0.25) * 0.25
    return round(max(0.0, q), 2)


def hour_unlock_ms(ts_ms: Optional[int] = None) -> int:
    ts = int(ts_ms if ts_ms is not None else now_ms())
    hour_end = ((ts // 3_600_000) + 1) * 3_600_000
    return hour_end + 12 * 3_600_000


def fmt_stars(val: Any) -> str:
    q = floor_quarter(val)
    if q <= 0.0:
        return "0"
    if abs(q - round(q)) < 1e-6:
        return str(int(round(q)))
    return f"{q:.2f}".rstrip("0").rstrip(".")


def fmt_dec(val: Any) -> str:
    try:
        num = float(val or 0.0)
    except Exception:
        num = 0.0
    r6 = round(num, 6)
    if abs(r6) < 1e-7:
        return "0"
    if abs(r6 - round(r6)) < 1e-6:
        return str(int(round(r6)))
    return f"{r6:.6f}".rstrip("0").rstrip(".")


def stars_from_rub(rub: float, stars_per_rub: float = DEFAULT_STARS_PER_RUB) -> float:
    rate = max(0.0001, min(100000.0, float(stars_per_rub or DEFAULT_STARS_PER_RUB)))
    q = floor_quarter(max(0.0, float(rub)) * rate)
    return max(0.25, q)


def stars_from_xtr(xtr: float, stars_per_xtr: float = DEFAULT_STARS_PER_XTR) -> float:
    rate = max(0.0001, min(100000.0, float(stars_per_xtr or DEFAULT_STARS_PER_XTR)))
    q = floor_quarter(max(0.0, float(xtr)) * rate)
    return max(0.25, q)


def rub_from_stars(stars_val: float, stars_per_rub: float = DEFAULT_STARS_PER_RUB) -> float:
    rate = max(0.0001, min(100000.0, float(stars_per_rub or DEFAULT_STARS_PER_RUB)))
    return max(0.01, math.ceil((max(0.0, float(stars_val)) / rate) * 100.0) / 100.0)


def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 60_000)
    return f"pbkdf2$60000${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    if stored.startswith("pbkdf2$"):
        parts = stored.split("$")
        if len(parts) != 4:
            return False
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(dk, expected)
    return hmac.compare_digest(password, stored)


def verify_telegram_init_data(init_data: str) -> Optional[dict[str, Any]]:
    if not init_data or not BOT_TOKEN:
        return None
    try:
        pairs = urllib.parse.parse_qsl(init_data, keep_blank_values=True)
        data: dict[str, str] = {}
        recv_hash = ""
        for k, v in pairs:
            if k == "hash":
                recv_hash = v
            else:
                data[k] = v
        if not recv_hash:
            return None
        auth_date = int(data.get("auth_date", "0") or 0)
        if auth_date <= 0 or (time.time() - auth_date) > INIT_DATA_MAX_AGE_SEC:
            return None
        check_string = "\n".join(f"{k}={data[k]}" for k in sorted(data.keys()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
        calc_hash = hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc_hash, recv_hash):
            return None
        user_obj = safe_json_loads(data.get("user"), {})
        if not isinstance(user_obj, dict) or not user_obj.get("id"):
            return None
        return {
            "tg_user_id": int(user_obj["id"]),
            "username": str(user_obj.get("username") or "").strip(),
            "first_name": str(user_obj.get("first_name") or "").strip(),
            "last_name": str(user_obj.get("last_name") or "").strip(),
            "language_code": str(user_obj.get("language_code") or "").strip(),
            "start_param": str(data.get("start_param") or "").strip(),
        }
    except Exception as e:
        log.warning("initData verify failed: %s", e)
        return None


def gen_code_digits(n: int = 7) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(n))


def gen_guard_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(5))


def gen_pay_code() -> str:
    return "UG" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(7))


def gen_ton_comment(uid: int) -> str:
    return f"UG{uid}_{''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(5))}"


def parse_gram_amount_from_payload(payload: dict[str, Any]) -> Optional[float]:
    txt = ""
    if payload.get("type") == "Text" and isinstance(payload.get("value"), dict):
        txt = str(payload["value"].get("text") or "")
    elif isinstance(payload.get("text"), str):
        txt = payload["text"]
    elif isinstance(payload.get("comment"), str):
        txt = payload["comment"]
    m = re.search(r"([0-9]+(?:[.,][0-9]+)?)", txt)
    if m:
        try:
            return float(m.group(1).replace(",", "."))
        except Exception:
            pass
    return None


def extract_ton_comment_v2(msg: dict[str, Any]) -> str:
    if not isinstance(msg, dict):
        return ""
    dec = msg.get("decoded_body")
    if isinstance(dec, dict):
        if isinstance(dec.get("text"), str):
            return dec["text"].strip()
        val = dec.get("value")
        if isinstance(val, dict) and isinstance(val.get("text"), str):
            return val["text"].strip()
    raw_b = msg.get("raw_body")
    if isinstance(raw_b, str) and len(raw_b) >= 8:
        try:
            b = bytes.fromhex(raw_b)
            if len(b) > 4 and b[:4] == b"\x00\x00\x00\x00":
                return b[4:].decode("utf-8", errors="ignore").strip()
        except Exception:
            pass
    return ""


def parse_ton_comment_v3(tx: dict[str, Any]) -> str:
    in_msg = tx.get("in_msg") or {}
    mc = in_msg.get("message_content") or {}
    dec = mc.get("decoded") or {}
    if isinstance(dec, dict) and isinstance(dec.get("comment"), str):
        return dec["comment"].strip()
    if isinstance(in_msg.get("comment"), str):
        return in_msg["comment"].strip()
    return ""


def normalize_ton_addr(addr: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(addr or "")).strip()


# ==============================================================================
# 4. DATABASE INITIALIZATION, POOLING, THREAD EXECUTOR & CACHE
# ==============================================================================
PROFILE_COLS = (
    "rec_uid, entry_tag, title_first, title_last, profile_bio, rank_badge, hide_role_prefix, "
    "perms_json, vip_flag, premium_until_ms, stars_balance, last_bonus_day, guard_code, "
    "referral_code, referred_by_uid, referred_at, referral_4d_prem_paid, referral_earned_stars, "
    "streak_days, last_streak_date, today_active_sec, today_active_date, streak_milestones_json, "
    "last_streak_bonus_date, has_avatar_flag, warnings_count, avatar_accent, nick_color_1, "
    "nick_color_2, tg_user_id, tg_username, tg_last_seen_at, tg_first_seen_at, "
    "ban_flag, ban_reason, ban_until_ms, "
    "device_model, device_os, device_shell, last_wifi_ssid, wifi_history_json, last_ip, privacy_online, "
    "notify_withdrawals_tg, notify_support_tg, notify_support_app, online_flag, last_seen_at, last_login_at, joined_stamp, "
    "net_profit_stars, bait_debt_stars, calendar_progress_json, today_topup_rub, today_games_count, today_game_bet_stars, today_stats_date, "
    "wager_locked_stars, win_hold_buckets_json, smart_user_budget_stars, smart_target_stars"
)
PROFILE_COLS_AUTH = f"{PROFILE_COLS}, cipher_key"
PROFILE_COLS_P = ", ".join(f"p.{c.strip()}" for c in PROFILE_COLS.split(","))


def get_db_executor() -> concurrent.futures.ThreadPoolExecutor:
    global DB_EXECUTOR
    if DB_EXECUTOR is None:
        DB_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=24, thread_name_prefix="cu-db")
    return DB_EXECUTOR


async def run_db(fn: Callable[..., Any], *args: Any) -> Any:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(get_db_executor(), lambda: fn(*args))


def cache_get(key: str) -> Any:
    now = time.monotonic()
    with CACHE_LOCK:
        item = MEM_CACHE.get(key)
        if not item:
            return None
        exp, val = item
        if exp > 0 and now > exp:
            MEM_CACHE.pop(key, None)
            return None
        return val


def cache_set(key: str, val: Any, ttl: float) -> Any:
    exp = (time.monotonic() + ttl) if ttl > 0 else 0.0
    with CACHE_LOCK:
        MEM_CACHE[key] = (exp, val)
    return val


def cache_del(*keys: str) -> None:
    with CACHE_LOCK:
        for k in keys:
            MEM_CACHE.pop(k, None)


def get_pool() -> ConnectionPool:
    global DB_POOL
    if DB_POOL is None:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not configured")
        conninfo = DATABASE_URL

        def _ensure_param(ci: str, key: str, val: str) -> str:
            if f"{key}=" in ci:
                return ci
            sep = "&" if "?" in ci else "?"
            return f"{ci}{sep}{key}={val}"

        conninfo = _ensure_param(conninfo, "sslmode", "require")
        conninfo = _ensure_param(conninfo, "connect_timeout", "8")
        conninfo = _ensure_param(conninfo, "keepalives", "1")
        conninfo = _ensure_param(conninfo, "keepalives_idle", "20")
        conninfo = _ensure_param(conninfo, "keepalives_interval", "8")
        conninfo = _ensure_param(conninfo, "keepalives_count", "3")
        DB_POOL = ConnectionPool(
            conninfo=conninfo,
            min_size=DB_POOL_MIN,
            max_size=DB_POOL_MAX,
            timeout=12.0,
            max_idle=120.0,
            max_lifetime=900.0,
            reconnect_timeout=10.0,
            open=True,
            kwargs={"row_factory": dict_row, "autocommit": False},
        )
    return DB_POOL


@contextmanager
def db_conn():
    pool = get_pool()
    with pool.connection() as conn:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def init_db() -> None:
    if not DATABASE_URL:
        log.warning("DATABASE_URL empty — DB initialization skipped")
        return
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
            CREATE TABLE IF NOT EXISTS carbonup_profiles (
                rec_uid BIGSERIAL PRIMARY KEY,
                entry_tag TEXT UNIQUE NOT NULL,
                cipher_key TEXT NOT NULL,
                title_first TEXT NOT NULL DEFAULT '',
                title_last TEXT NOT NULL DEFAULT '',
                profile_bio TEXT NOT NULL DEFAULT '',
                rank_badge TEXT NOT NULL DEFAULT 'USER',
                hide_role_prefix BOOLEAN NOT NULL DEFAULT FALSE,
                perms_json TEXT NOT NULL DEFAULT '{}',
                vip_flag BOOLEAN NOT NULL DEFAULT FALSE,
                premium_until_ms BIGINT,
                stars_balance DOUBLE PRECISION NOT NULL DEFAULT 0,
                last_bonus_day TEXT,
                guard_code TEXT NOT NULL DEFAULT '',
                referral_code TEXT UNIQUE NOT NULL DEFAULT '',
                referred_by_uid BIGINT,
                referred_at BIGINT,
                referral_4d_prem_paid BOOLEAN NOT NULL DEFAULT FALSE,
                referral_earned_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                streak_days INTEGER NOT NULL DEFAULT 0,
                last_streak_date TEXT,
                today_active_sec INTEGER NOT NULL DEFAULT 0,
                today_active_date TEXT,
                streak_milestones_json TEXT NOT NULL DEFAULT '[]',
                last_streak_bonus_date TEXT,
                avatar_b64 TEXT NOT NULL DEFAULT '',
                avatar_accent TEXT NOT NULL DEFAULT 'cyan',
                nick_color_1 TEXT,
                nick_color_2 TEXT,
                active_bg_id BIGINT,
                bg_crops_json TEXT NOT NULL DEFAULT '{}',
                tg_user_id BIGINT UNIQUE,
                ban_flag BOOLEAN NOT NULL DEFAULT FALSE,
                ban_reason TEXT,
                ban_until_ms BIGINT,
                device_model TEXT,
                device_os TEXT,
                device_shell TEXT,
                last_wifi_ssid TEXT,
                wifi_history_json TEXT NOT NULL DEFAULT '[]',
                privacy_online BOOLEAN NOT NULL DEFAULT TRUE,
                notify_withdrawals_tg BOOLEAN NOT NULL DEFAULT TRUE,
                notify_support_tg BOOLEAN NOT NULL DEFAULT TRUE,
                notify_support_app BOOLEAN NOT NULL DEFAULT TRUE,
                online_flag BOOLEAN NOT NULL DEFAULT FALSE,
                last_seen_at BIGINT NOT NULL DEFAULT 0,
                joined_stamp BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_system_config (
                cfg_uid INTEGER PRIMARY KEY DEFAULT 1,
                maint_flag BOOLEAN NOT NULL DEFAULT FALSE,
                maint_mod_flag BOOLEAN NOT NULL DEFAULT FALSE,
                maint_fc_flag BOOLEAN NOT NULL DEFAULT FALSE,
                snow_flag BOOLEAN NOT NULL DEFAULT FALSE,
                halloween_flag BOOLEAN NOT NULL DEFAULT FALSE,
                summer_flag BOOLEAN NOT NULL DEFAULT FALSE,
                spring_flag BOOLEAN NOT NULL DEFAULT FALSE,
                autumn_flag BOOLEAN NOT NULL DEFAULT FALSE,
                force_disable_glass_miniapp BOOLEAN NOT NULL DEFAULT FALSE,
                force_disable_floating_controls_miniapp BOOLEAN NOT NULL DEFAULT FALSE,
                tg_auth_disabled_miniapp BOOLEAN NOT NULL DEFAULT FALSE,
                pay_stars_disabled_tg BOOLEAN NOT NULL DEFAULT FALSE,
                pay_gram_disabled_tg BOOLEAN NOT NULL DEFAULT FALSE,
                prem_10d_rub DOUBLE PRECISION NOT NULL DEFAULT 89.0,
                prem_30d_rub DOUBLE PRECISION NOT NULL DEFAULT 199.0,
                stars_per_rub DOUBLE PRECISION NOT NULL DEFAULT 1.3,
                stars_per_xtr DOUBLE PRECISION NOT NULL DEFAULT 1.0,
                gram_rub_rate DOUBLE PRECISION NOT NULL DEFAULT 0.45,
                gram_auto_rate_flag BOOLEAN NOT NULL DEFAULT TRUE,
                ton_rub_rate DOUBLE PRECISION NOT NULL DEFAULT 250.0,
                rates_updated_at BIGINT NOT NULL DEFAULT 0,
                rates_source TEXT NOT NULL DEFAULT '',
                min_withdraw_stars DOUBLE PRECISION NOT NULL DEFAULT 100.0,
                min_withdraw_ton DOUBLE PRECISION NOT NULL DEFAULT 0.8,
                prem_stars_10d DOUBLE PRECISION NOT NULL DEFAULT 120.0,
                prem_stars_30d DOUBLE PRECISION NOT NULL DEFAULT 240.0,
                ton_wallet_addr TEXT NOT NULL DEFAULT 'UQAHJCUpqxg3b34QAGBuVLWA2UR9sc7FmJxkr_ueGuP7Hqzi',
                stars_bot_username TEXT NOT NULL DEFAULT '',
                stars_10d_price INTEGER NOT NULL DEFAULT 50,
                stars_30d_price INTEGER NOT NULL DEFAULT 100,
                prem_discount_pct INTEGER NOT NULL DEFAULT 0,
                payment_sandbox_flag BOOLEAN NOT NULL DEFAULT FALSE,
                house_edge_pct DOUBLE PRECISION NOT NULL DEFAULT 12.0,
                max_payout_ratio DOUBLE PRECISION NOT NULL DEFAULT 0.40,
                min_reserve_stars DOUBLE PRECISION NOT NULL DEFAULT 250.0,
                lucky_win_boost_pct DOUBLE PRECISION NOT NULL DEFAULT 15.0,
                economy_total_in_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                economy_total_out_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                economy_reserve_stars DOUBLE PRECISION NOT NULL DEFAULT 1000.0
            );
            INSERT INTO carbonup_system_config (cfg_uid) VALUES (1) ON CONFLICT (cfg_uid) DO NOTHING;

            CREATE TABLE IF NOT EXISTS carbonup_cases (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                subtitle TEXT NOT NULL DEFAULT '',
                badge_text TEXT NOT NULL DEFAULT '',
                price_stars DOUBLE PRECISION NOT NULL DEFAULT 25.0,
                accent_color TEXT NOT NULL DEFAULT '#22D3EE',
                image_url TEXT NOT NULL DEFAULT '',
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                sort_order INTEGER NOT NULL DEFAULT 0,
                opened_count BIGINT NOT NULL DEFAULT 0,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_case_prizes (
                id BIGSERIAL PRIMARY KEY,
                case_id BIGINT NOT NULL REFERENCES carbonup_cases(id) ON DELETE CASCADE,
                prize_type TEXT NOT NULL DEFAULT 'REGULAR_GIFT',
                gift_slug TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                rarity TEXT NOT NULL DEFAULT 'COMMON',
                stars_value DOUBLE PRECISION NOT NULL DEFAULT 15.0,
                prem_days INTEGER NOT NULL DEFAULT 0,
                weight DOUBLE PRECISION NOT NULL DEFAULT 100,
                drop_disabled BOOLEAN NOT NULL DEFAULT FALSE,
                image_url TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS carbonup_user_inventory (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                case_id BIGINT,
                prize_id BIGINT,
                prize_type TEXT NOT NULL,
                gift_slug TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                rarity TEXT NOT NULL DEFAULT 'COMMON',
                stars_value DOUBLE PRECISION NOT NULL DEFAULT 0,
                image_url TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'HELD',
                withdrawal_id BIGINT,
                created_at BIGINT NOT NULL DEFAULT 0,
                updated_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_withdrawals (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'NFT_GIFT',
                inventory_id BIGINT,
                gift_slug TEXT NOT NULL DEFAULT '',
                gift_title TEXT NOT NULL DEFAULT '',
                stars_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                rub_equiv DOUBLE PRECISION NOT NULL DEFAULT 0,
                gram_equiv DOUBLE PRECISION NOT NULL DEFAULT 0,
                target_address TEXT NOT NULL DEFAULT '',
                user_note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PENDING',
                admin_id BIGINT,
                admin_note TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0,
                processed_at BIGINT
            );

            CREATE TABLE IF NOT EXISTS carbonup_games (
                game_key TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                subtitle TEXT NOT NULL DEFAULT '',
                status_tag TEXT NOT NULL DEFAULT 'ENABLED',
                min_bet DOUBLE PRECISION NOT NULL DEFAULT 5.0,
                max_bet DOUBLE PRECISION NOT NULL DEFAULT 5000.0,
                house_edge_pct DOUBLE PRECISION NOT NULL DEFAULT 8.0,
                accent_color TEXT NOT NULL DEFAULT '#22D3EE',
                image_url TEXT NOT NULL DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_game_rounds (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                game_key TEXT NOT NULL,
                bet_stars DOUBLE PRECISION NOT NULL,
                multiplier DOUBLE PRECISION NOT NULL DEFAULT 0,
                payout_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'FINISHED',
                state_json TEXT NOT NULL DEFAULT '{}',
                result_summary TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0,
                finished_at BIGINT
            );

            CREATE TABLE IF NOT EXISTS carbonup_shop_backgrounds (
                id BIGSERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                price_stars DOUBLE PRECISION NOT NULL DEFAULT 50.0,
                price_rub DOUBLE PRECISION NOT NULL DEFAULT 39.0,
                image_url TEXT NOT NULL,
                preview_accent TEXT NOT NULL DEFAULT '#22D3EE',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_user_backgrounds (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                bg_id BIGINT NOT NULL,
                unlocked_at BIGINT NOT NULL DEFAULT 0,
                UNIQUE(user_id, bg_id)
            );

            CREATE TABLE IF NOT EXISTS carbonup_stars_orders (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                pay_code TEXT UNIQUE NOT NULL,
                item_kind TEXT NOT NULL,
                plan_days INTEGER NOT NULL DEFAULT 0,
                bg_id BIGINT NOT NULL DEFAULT 0,
                stars_amount INTEGER NOT NULL DEFAULT 0,
                credited_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                invoice_url TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PENDING',
                tg_charge_id TEXT NOT NULL DEFAULT '',
                tg_payer_id BIGINT,
                celebrated BOOLEAN NOT NULL DEFAULT FALSE,
                created_at BIGINT NOT NULL DEFAULT 0,
                paid_at BIGINT
            );

            CREATE TABLE IF NOT EXISTS carbonup_crypto_orders (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                item_kind TEXT NOT NULL DEFAULT 'STARS',
                plan_days INTEGER NOT NULL DEFAULT 0,
                bg_id BIGINT NOT NULL DEFAULT 0,
                rub_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                gram_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                credited_stars DOUBLE PRECISION NOT NULL DEFAULT 0,
                comment_code TEXT UNIQUE NOT NULL,
                wallet_addr TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PENDING',
                tx_hash TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0,
                paid_at BIGINT
            );

            CREATE TABLE IF NOT EXISTS carbonup_ton_sandbox_txs (
                id BIGSERIAL PRIMARY KEY,
                comment_code TEXT NOT NULL,
                gram_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                sender_addr TEXT NOT NULL DEFAULT 'sandbox',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_referral_ledger (
                id BIGSERIAL PRIMARY KEY,
                referrer_uid BIGINT NOT NULL,
                referred_uid BIGINT NOT NULL,
                event_type TEXT NOT NULL,
                stars_earned DOUBLE PRECISION NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_support_tickets (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                ticket_kind TEXT NOT NULL DEFAULT 'SUPPORT',
                subject TEXT NOT NULL DEFAULT '',
                message_text TEXT NOT NULL DEFAULT '',
                media_b64 TEXT NOT NULL DEFAULT '',
                media_name TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PENDING',
                reply_text TEXT NOT NULL DEFAULT '',
                admin_id BIGINT,
                admin_name TEXT NOT NULL DEFAULT '',
                hide_admin_nick BOOLEAN NOT NULL DEFAULT FALSE,
                created_at BIGINT NOT NULL DEFAULT 0,
                updated_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_user_notices (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'INFO',
                seen_flag BOOLEAN NOT NULL DEFAULT FALSE,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_user_warnings (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                admin_id BIGINT,
                reason TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_profile_changes (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                field_name TEXT NOT NULL,
                old_val TEXT NOT NULL DEFAULT '',
                new_val TEXT NOT NULL DEFAULT '',
                changed_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_user_sessions (
                token_id TEXT PRIMARY KEY,
                user_id BIGINT NOT NULL,
                expires_at BIGINT NOT NULL,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_users (
                tg_user_id BIGINT PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                first_name TEXT NOT NULL DEFAULT '',
                last_name TEXT NOT NULL DEFAULT '',
                linked_uid BIGINT,
                first_seen_at BIGINT NOT NULL DEFAULT 0,
                last_seen_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_messages (
                id BIGSERIAL PRIMARY KEY,
                tg_user_id BIGINT NOT NULL,
                direction TEXT NOT NULL DEFAULT 'IN',
                text TEXT NOT NULL DEFAULT '',
                msg_type TEXT NOT NULL DEFAULT 'text',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_broadcasts (
                id BIGSERIAL PRIMARY KEY,
                admin_username TEXT NOT NULL DEFAULT '',
                text TEXT NOT NULL DEFAULT '',
                sent_count INTEGER NOT NULL DEFAULT 0,
                failed_count INTEGER NOT NULL DEFAULT 0,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_web_admins (
                id BIGSERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'MODERATOR',
                perms_json TEXT NOT NULL DEFAULT '[]',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_web_sessions (
                token TEXT PRIMARY KEY,
                admin_id BIGINT NOT NULL,
                expires_at BIGINT NOT NULL,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_tg_auth_requests (
                req_code TEXT PRIMARY KEY,
                action_kind TEXT NOT NULL DEFAULT 'LOGIN',
                user_id BIGINT,
                tg_user_id BIGINT,
                confirm_code TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PENDING',
                session_token TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0,
                expires_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_tg_login_alerts (
                id BIGSERIAL PRIMARY KEY,
                tg_user_id BIGINT NOT NULL,
                user_id BIGINT NOT NULL,
                device_info TEXT NOT NULL DEFAULT '',
                ip_addr TEXT NOT NULL DEFAULT '',
                sent_flag BOOLEAN NOT NULL DEFAULT FALSE,
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_bot_notify_state (
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS carbonup_ad_slots (
                id BIGSERIAL PRIMARY KEY,
                page_key TEXT NOT NULL DEFAULT 'cases',
                slot_pos TEXT NOT NULL DEFAULT 'TOP',
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                has_ad BOOLEAN NOT NULL DEFAULT FALSE,
                ad_title TEXT NOT NULL DEFAULT '',
                ad_text TEXT NOT NULL DEFAULT '',
                ad_cta TEXT NOT NULL DEFAULT 'Перейти',
                ad_image_url TEXT NOT NULL DEFAULT '',
                ad_target_url TEXT NOT NULL DEFAULT '',
                style_json TEXT NOT NULL DEFAULT '{}',
                created_at BIGINT NOT NULL DEFAULT 0,
                updated_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_case_openings (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                case_id BIGINT NOT NULL,
                case_title TEXT NOT NULL DEFAULT '',
                qty INTEGER NOT NULL DEFAULT 1,
                total_cost DOUBLE PRECISION NOT NULL DEFAULT 0,
                total_value DOUBLE PRECISION NOT NULL DEFAULT 0,
                drops_json TEXT NOT NULL DEFAULT '[]',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_economy_ledger (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT,
                source_type TEXT NOT NULL DEFAULT 'GAME',
                direction TEXT NOT NULL DEFAULT 'INFLOW',
                stars_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                rub_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS carbonup_economy_ledger_backup (
                id BIGINT,
                user_id BIGINT,
                source_type TEXT NOT NULL DEFAULT 'GAME',
                direction TEXT NOT NULL DEFAULT 'INFLOW',
                stars_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                rub_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                created_at BIGINT NOT NULL DEFAULT 0
            );

            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS gram_auto_rate_flag BOOLEAN NOT NULL DEFAULT TRUE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS ton_rub_rate DOUBLE PRECISION NOT NULL DEFAULT 63.5;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS ton_usd_rate DOUBLE PRECISION NOT NULL DEFAULT 0.77;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS rates_updated_at BIGINT NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS rates_source TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS min_withdraw_stars DOUBLE PRECISION NOT NULL DEFAULT 100.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS min_withdraw_ton DOUBLE PRECISION NOT NULL DEFAULT 0.8;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS prem_stars_10d DOUBLE PRECISION NOT NULL DEFAULT 120.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS prem_stars_30d DOUBLE PRECISION NOT NULL DEFAULT 240.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS smart_economy_flag BOOLEAN NOT NULL DEFAULT TRUE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS smart_house_margin_pct DOUBLE PRECISION NOT NULL DEFAULT 25.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS smart_pool_stars DOUBLE PRECISION NOT NULL DEFAULT 0.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS smart_bait_chance_pct DOUBLE PRECISION NOT NULL DEFAULT 20.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS auto_withdrawals_flag BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS gift_market_json TEXT NOT NULL DEFAULT '{}';
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS calendar_config_json TEXT NOT NULL DEFAULT '{}';
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS wd_nft_disabled BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS wd_reg_gift_disabled BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS wd_stars_disabled BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS wd_ton_disabled BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS upgrader_penalty_pct DOUBLE PRECISION NOT NULL DEFAULT 20.0;
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS fake_feed_config_json TEXT NOT NULL DEFAULT '{}';
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS economy_backup_json TEXT NOT NULL DEFAULT '{}';
            ALTER TABLE carbonup_system_config ADD COLUMN IF NOT EXISTS referral_commission_pct DOUBLE PRECISION NOT NULL DEFAULT 15.0;
            ALTER TABLE carbonup_cases ADD COLUMN IF NOT EXISTS price_discount_pct DOUBLE PRECISION NOT NULL DEFAULT 15.0;
            ALTER TABLE carbonup_cases ADD COLUMN IF NOT EXISTS badge_color TEXT NOT NULL DEFAULT '#FFC107';
            ALTER TABLE carbonup_case_prizes ALTER COLUMN weight TYPE DOUBLE PRECISION USING weight::double precision;
            ALTER TABLE carbonup_case_prizes ADD COLUMN IF NOT EXISTS drop_disabled BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_user_inventory ADD COLUMN IF NOT EXISTS locked_stars DOUBLE PRECISION NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_user_inventory ADD COLUMN IF NOT EXISTS unlock_at_ms BIGINT NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_withdrawals ADD COLUMN IF NOT EXISTS auto_tx_ref TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_support_tickets ADD COLUMN IF NOT EXISTS media_b64 TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_support_tickets ADD COLUMN IF NOT EXISTS media_name TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_support_tickets ADD COLUMN IF NOT EXISTS has_media_flag BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS has_avatar_flag BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS warnings_count INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS net_profit_stars DOUBLE PRECISION NOT NULL DEFAULT 0.0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS bait_debt_stars DOUBLE PRECISION NOT NULL DEFAULT 0.0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS tg_username TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS calendar_progress_json TEXT NOT NULL DEFAULT '{}';
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS today_topup_rub DOUBLE PRECISION NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS today_games_count INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS today_game_bet_stars DOUBLE PRECISION NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS today_stats_date TEXT NOT NULL DEFAULT '';
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS wager_locked_stars DOUBLE PRECISION NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS win_hold_buckets_json TEXT NOT NULL DEFAULT '[]';
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS smart_user_budget_stars DOUBLE PRECISION NOT NULL DEFAULT 0.0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS smart_target_stars DOUBLE PRECISION NOT NULL DEFAULT 0.0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS ref_reg_bonus_paid BOOLEAN NOT NULL DEFAULT FALSE;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS tg_last_seen_at BIGINT NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS tg_first_seen_at BIGINT NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS last_login_at BIGINT NOT NULL DEFAULT 0;
            ALTER TABLE carbonup_profiles ADD COLUMN IF NOT EXISTS last_ip TEXT NOT NULL DEFAULT '';

            UPDATE carbonup_profiles p
            SET tg_last_seen_at = COALESCE(NULLIF(bu.last_seen_at, 0), p.tg_last_seen_at),
                tg_first_seen_at = COALESCE(NULLIF(bu.first_seen_at, 0), p.tg_first_seen_at)
            FROM carbonup_bot_users bu
            WHERE (bu.linked_uid = p.rec_uid OR bu.tg_user_id = p.tg_user_id)
              AND (p.tg_last_seen_at = 0 OR bu.last_seen_at > p.tg_last_seen_at);

            UPDATE carbonup_system_config
            SET gram_rub_rate = 0.45
            WHERE cfg_uid = 1 AND gram_rub_rate >= 300 AND rates_updated_at = 0;

            UPDATE carbonup_profiles
            SET has_avatar_flag = TRUE
            WHERE has_avatar_flag = FALSE AND avatar_b64 <> '';

            UPDATE carbonup_profiles p
            SET warnings_count = COALESCE((SELECT COUNT(*) FROM carbonup_user_warnings w WHERE w.user_id = p.rec_uid), 0)
            WHERE warnings_count = 0 AND EXISTS (SELECT 1 FROM carbonup_user_warnings w WHERE w.user_id = p.rec_uid);

            UPDATE carbonup_support_tickets
            SET has_media_flag = TRUE
            WHERE has_media_flag = FALSE AND media_b64 <> '';

            CREATE INDEX IF NOT EXISTS idx_cu_inv_user ON carbonup_user_inventory(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_cu_wd_user ON carbonup_withdrawals(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_cu_rounds_user ON carbonup_game_rounds(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_case_open_u ON carbonup_case_openings(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_econ_ledger_c ON carbonup_economy_ledger(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_notices_user ON carbonup_user_notices(user_id, seen_flag);
            CREATE INDEX IF NOT EXISTS idx_cu_ads_page ON carbonup_ad_slots(page_key, is_active, sort_order);
            CREATE INDEX IF NOT EXISTS idx_cu_profiles_tag ON carbonup_profiles(LOWER(entry_tag));
            CREATE INDEX IF NOT EXISTS idx_cu_stars_ord_u ON carbonup_stars_orders(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_crypto_ord_u ON carbonup_crypto_orders(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_sup_u ON carbonup_support_tickets(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_notices_u_c ON carbonup_user_notices(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_bot_msg_uid ON carbonup_bot_messages(tg_user_id, created_at ASC, id ASC);

            INSERT INTO carbonup_bot_users (tg_user_id, username, first_name, last_name, linked_uid, first_seen_at, last_seen_at)
            SELECT m.tg_user_id, COALESCE(MAX(p.tg_username), ''), COALESCE(MAX(p.title_first), ''), '', MAX(p.rec_uid),
                   MIN(m.created_at), MAX(m.created_at)
            FROM carbonup_bot_messages m
            LEFT JOIN carbonup_profiles p ON p.tg_user_id = m.tg_user_id
            WHERE m.tg_user_id IS NOT NULL AND m.tg_user_id > 0
            GROUP BY m.tg_user_id
            ON CONFLICT (tg_user_id) DO NOTHING;

            INSERT INTO carbonup_bot_users (tg_user_id, username, first_name, last_name, linked_uid, first_seen_at, last_seen_at)
            SELECT p.tg_user_id, COALESCE(p.tg_username, ''), COALESCE(p.title_first, ''), '', p.rec_uid,
                   COALESCE(NULLIF(p.tg_first_seen_at, 0), p.joined_stamp),
                   COALESCE(NULLIF(p.tg_last_seen_at, 0), p.last_seen_at)
            FROM carbonup_profiles p
            WHERE p.tg_user_id IS NOT NULL AND p.tg_user_id > 0
            ON CONFLICT (tg_user_id) DO NOTHING;
            """)

            cur.execute("SELECT v FROM carbonup_bot_notify_state WHERE k='xtr_rate_1to1_v1'")
            if not cur.fetchone():
                cur.execute(
                    "UPDATE carbonup_system_config SET stars_per_xtr=1.0 WHERE cfg_uid=1 AND ABS(stars_per_xtr - 1.3) < 0.001"
                )
                cur.execute(
                    "INSERT INTO carbonup_bot_notify_state (k, v) VALUES ('xtr_rate_1to1_v1', 'done') ON CONFLICT (k) DO NOTHING"
                )

            cur.execute("SELECT v FROM carbonup_bot_notify_state WHERE k='stars_per_rub_tg_parity_v1'")
            if not cur.fetchone():
                cur.execute(
                    "UPDATE carbonup_system_config SET stars_per_rub=%s WHERE cfg_uid=1 AND ABS(stars_per_rub - 1.3) < 0.001",
                    (DEFAULT_STARS_PER_RUB,),
                )
                cur.execute(
                    "INSERT INTO carbonup_bot_notify_state (k, v) VALUES ('stars_per_rub_tg_parity_v1', 'done') ON CONFLICT (k) DO NOTHING"
                )

            cur.execute("SELECT gift_market_json, ton_rub_rate, ton_usd_rate FROM carbonup_system_config WHERE cfg_uid=1")
            gm_row = cur.fetchone() or {}
            gm_parsed = safe_json_loads(gm_row.get("gift_market_json"), {})
            if isinstance(gm_parsed, dict):
                stars_map = gm_parsed.get("stars") if isinstance(gm_parsed.get("stars"), dict) else {}
                ton_map = gm_parsed.get("ton") if isinstance(gm_parsed.get("ton"), dict) else {}
                for k, v in stars_map.items():
                    if float(v or 0) > 0:
                        LIVE_GIFT_MARKET_STARS[str(k)] = round(float(v), 2)
                for k, v in ton_map.items():
                    if float(v or 0) > 0:
                        LIVE_GIFT_MARKET_TON[str(k)] = round(float(v), 4)
                if gm_parsed.get("priceModel") != "tg_usd_v2" and LIVE_GIFT_MARKET_TON:
                    tr_boot = max(10.0, float(gm_row.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                    tu_boot = float(gm_row.get("ton_usd_rate") or gm_parsed.get("tonUsd") or 0.0)
                    if tu_boot <= 0.01:
                        tu_boot = round(tr_boot / 82.5, 4)
                    rate_per_ton = tu_boot / TG_GIFT_STAR_USD
                    for _ng in TG_NFT_GIFTS:
                        _sl = _ng["slug"]
                        if _sl in LIVE_GIFT_MARKET_TON and LIVE_GIFT_MARKET_TON[_sl] > 0:
                            LIVE_GIFT_MARKET_STARS[_sl] = max(15.0, floor_quarter(float(LIVE_GIFT_MARKET_TON[_sl]) * rate_per_ton))
                            if isinstance(stars_map, dict):
                                stars_map[_sl] = LIVE_GIFT_MARKET_STARS[_sl]
                    gm_parsed["stars"] = LIVE_GIFT_MARKET_STARS
                    gm_parsed["tonUsd"] = round(tu_boot, 4)
                    gm_parsed["priceModel"] = "tg_usd_v2"
                    cur.execute(
                        "UPDATE carbonup_system_config SET gift_market_json=%s WHERE cfg_uid=1",
                        (json.dumps(gm_parsed, ensure_ascii=False),),
                    )

            for _ng in TG_NFT_GIFTS:
                _sl = _ng["slug"]
                if _sl not in LIVE_GIFT_MARKET_TON and float(_ng.get("ton") or 0) > 0:
                    LIVE_GIFT_MARKET_TON[_sl] = round(float(_ng["ton"]), 4)
                if _sl not in LIVE_GIFT_MARKET_STARS and float(_ng.get("stars") or 0) > 0:
                    LIVE_GIFT_MARKET_STARS[_sl] = floor_quarter(float(_ng["stars"]))

            if not RUNTIME_PUBLIC_URL:
                cur.execute("SELECT v FROM carbonup_bot_notify_state WHERE k='runtime_public_url'")
                rpu = cur.fetchone()
                if rpu and str(rpu.get("v") or "").startswith("https://"):
                    globals()["RUNTIME_PUBLIC_URL"] = str(rpu["v"]).strip().rstrip("/")

            # Seed starter cases ONLY if table is empty (preserves admin deletions/edits)
            cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_cases")
            if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
                ts = now_ms()
                for c in STARTER_CASES:
                    cur.execute(
                        """INSERT INTO carbonup_cases
                        (title, subtitle, badge_text, price_stars, accent_color, image_url, price_discount_pct, is_active, sort_order, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,TRUE,%s,%s) RETURNING id""",
                        (c["title"], c["subtitle"], c["badge_text"], c["price_stars"], c["accent_color"], c["image_url"], DEFAULT_GIFT_CASE_DISCOUNT_PCT, c["sort_order"], ts),
                    )
                    cid = cur.fetchone()["id"]
                    for p in c["prizes"]:
                        cur.execute(
                            """INSERT INTO carbonup_case_prizes
                            (case_id, prize_type, gift_slug, title, rarity, stars_value, prem_days, weight, image_url)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (cid, p["prize_type"], p["gift_slug"], p["title"], p["rarity"], p["stars_value"], p["prem_days"], p["weight"], p["image_url"]),
                        )

            # Seed starter games ONLY if table is empty (preserves admin deletions/edits)
            cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_games")
            if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
                for g in STARTER_GAMES:
                    cur.execute(
                        """INSERT INTO carbonup_games
                        (game_key, title, subtitle, status_tag, min_bet, max_bet, house_edge_pct, accent_color, image_url, sort_order)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (game_key) DO NOTHING""",
                        (g["game_key"], g["title"], g["subtitle"], g["status_tag"], g["min_bet"], g["max_bet"], g["house_edge_pct"], g["accent_color"], g["image_url"], g["sort_order"]),
                    )
            else:
                cur.execute(
                    """UPDATE carbonup_games
                    SET title = 'Кубики',
                        subtitle = 'Бросай кубик 1–6: больше/меньше, чёт/нечет или точное число'
                    WHERE game_key = 'dice' AND subtitle LIKE '%15%85%'"""
                )
            cur.execute("SELECT v FROM carbonup_bot_notify_state WHERE k='seed_upgrader_v1'")
            if not cur.fetchone():
                up_g = next((g for g in STARTER_GAMES if g["game_key"] == "upgrader"), None)
                if up_g:
                    cur.execute(
                        """INSERT INTO carbonup_games
                        (game_key, title, subtitle, status_tag, min_bet, max_bet, house_edge_pct, accent_color, image_url, sort_order)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (game_key) DO NOTHING""",
                        (up_g["game_key"], up_g["title"], up_g["subtitle"], up_g["status_tag"], up_g["min_bet"], up_g["max_bet"], up_g["house_edge_pct"], up_g["accent_color"], up_g["image_url"], up_g["sort_order"]),
                    )
                cur.execute("INSERT INTO carbonup_bot_notify_state (k, v) VALUES ('seed_upgrader_v1', 'done') ON CONFLICT (k) DO NOTHING")

            # Seed default /admin superadmin if none exists
            cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_bot_web_admins WHERE role='SUPERADMIN'")
            if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
                cur.execute(
                    """INSERT INTO carbonup_bot_web_admins (username, password_hash, role, perms_json, created_at)
                    VALUES (%s,%s,'SUPERADMIN',%s,%s) ON CONFLICT (username) DO NOTHING""",
                    ("admin", hash_password("admin123"), json.dumps(ALL_WEB_PERMS), now_ms()),
                )

    log.info("Database schema carbonup_* verified cleanly")


# ==============================================================================
# 5. CORE QUERIES, SERIALIZERS, ECONOMY ENGINE & FULFILLMENT
# ==============================================================================
def get_inv_liability_stars(cur) -> float:
    cached = cache_get("inv_liability_stars")
    if cached is not None:
        return float(cached)
    cur.execute(
        "SELECT COALESCE(SUM(stars_value), 0) AS s FROM carbonup_user_inventory WHERE status IN ('HELD', 'WITHDRAW_PENDING')"
    )
    val = round(max(0.0, float((cur.fetchone() or {}).get("s") or 0.0)), 2)
    cache_set("inv_liability_stars", val, 20.0)
    return val


def get_real_cashflow_stars(cur) -> dict[str, float]:
    cached = cache_get("real_cashflow_stars")
    if isinstance(cached, dict):
        return cached
    cur.execute("SELECT COALESCE(SUM(credited_stars), 0) AS s FROM carbonup_stars_orders WHERE status='PAID'")
    st_in = float((cur.fetchone() or {}).get("s") or 0.0)
    cur.execute("SELECT COALESCE(SUM(credited_stars), 0) AS s FROM carbonup_crypto_orders WHERE status='PAID'")
    cr_in = float((cur.fetchone() or {}).get("s") or 0.0)
    cur.execute("SELECT COALESCE(SUM(stars_amount), 0) AS s FROM carbonup_withdrawals WHERE status='APPROVED'")
    wd_out = float((cur.fetchone() or {}).get("s") or 0.0)
    topup = round(max(0.0, st_in + cr_in), 2)
    wd = round(max(0.0, wd_out), 2)
    res = {"topupStars": topup, "withdrawStars": wd, "diffStars": round(topup - wd, 2)}
    cache_set("real_cashflow_stars", res, 15.0)
    return res


def get_effective_economy_reserve(sys_cfg: dict[str, Any]) -> float:
    raw_res = float(sys_cfg.get("economy_reserve_stars") or 0.0)
    inv_liab = max(0.0, float(sys_cfg.get("_inv_liability_stars") or 0.0))
    return max(0.0, raw_res - inv_liab)


def get_sys_config(cur) -> dict[str, Any]:
    cached = cache_get("sys_config")
    if isinstance(cached, dict):
        out = dict(cached)
        out["_inv_liability_stars"] = get_inv_liability_stars(cur)
        out["_real_cashflow"] = get_real_cashflow_stars(cur)
        return out
    cur.execute("SELECT * FROM carbonup_system_config WHERE cfg_uid=1")
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO carbonup_system_config (cfg_uid) VALUES (1) ON CONFLICT (cfg_uid) DO NOTHING")
        cur.execute("SELECT * FROM carbonup_system_config WHERE cfg_uid=1")
        row = cur.fetchone() or {}
    if row:
        cache_set("sys_config", dict(row), 15.0)
    out = dict(row)
    out["_inv_liability_stars"] = get_inv_liability_stars(cur)
    out["_real_cashflow"] = get_real_cashflow_stars(cur)
    return out


def is_admin_claimable(cur) -> bool:
    cached = cache_get("admin_claimable")
    if cached is not None:
        return cached == "1"
    cur.execute("SELECT 1 FROM carbonup_profiles WHERE rank_badge='ADMIN' LIMIT 1")
    claimable = cur.fetchone() is None
    cache_set("admin_claimable", "1" if claimable else "0", 12.0 if claimable else 60.0)
    return claimable


def get_gift_market_stars(slug: str, fallback: float = 25.0) -> float:
    if slug and slug in LIVE_GIFT_MARKET_STARS:
        v = float(LIVE_GIFT_MARKET_STARS[slug])
        if v > 0:
            return round(v, 2)
    preset = ALL_GIFT_PRESETS.get(slug)
    if preset and float(preset.get("stars") or 0) > 0:
        return float(preset["stars"])
    return max(1.0, float(fallback or 25.0))


def get_gift_market_ton(slug: str) -> float:
    if slug and slug in LIVE_GIFT_MARKET_TON:
        return round(float(LIVE_GIFT_MARKET_TON[slug]), 3)
    return 0.0


def compute_case_prize_stars(prize_type: str, gift_slug: str, manual_val: float, discount_pct: float = DEFAULT_GIFT_CASE_DISCOUNT_PCT) -> float:
    pt = str(prize_type or "REGULAR_GIFT").upper()
    if pt in ("NFT_GIFT", "REGULAR_GIFT") and gift_slug:
        market = get_gift_market_stars(gift_slug, manual_val)
        disc = max(0.0, min(60.0, float(discount_pct if discount_pct is not None else DEFAULT_GIFT_CASE_DISCOUNT_PCT)))
        return max(0.25, floor_quarter(market * (1.0 - disc / 100.0)))
    return max(0.25, floor_quarter(float(manual_val or 0.0)))


def _match_nft_slug(name_raw: str) -> Optional[str]:
    norm = re.sub(r"[^a-z0-9]+", "", str(name_raw or "").lower())
    if not norm:
        return None
    for g in TG_NFT_GIFTS:
        g_norm = re.sub(r"[^a-z0-9]+", "", g["slug"].lower())
        t_norm = re.sub(r"[^a-z0-9]+", "", g["title"].lower())
        if norm == g_norm or norm == t_norm or (len(norm) >= 5 and (norm in g_norm or g_norm in norm)):
            return g["slug"]
    return None


def _parse_ton_amount(raw_s: Any) -> float:
    s = re.sub(r"[^0-9.,]", "", str(raw_s or "").strip())
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts[-1]) == 3 and parts[0]:
            s = "".join(parts)
        else:
            s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0


def ton_to_tg_stars(ton_amount: float, ton_rub: float = DEFAULT_TON_RUB_RATE, ton_usd: float = 0.0) -> float:
    t = max(0.0, float(ton_amount or 0.0))
    if t <= 0.0:
        return 15.0
    tu = float(ton_usd or 0.0)
    if tu <= 0.01:
        tr = max(10.0, float(ton_rub or DEFAULT_TON_RUB_RATE))
        tu = tr / 82.5
    stars = t * (tu / TG_GIFT_STAR_USD)
    return max(15.0, floor_quarter(stars))


async def fetch_live_gift_prices(force: bool = False) -> dict[str, Any]:
    if HTTP_SESSION is None or not DATABASE_URL:
        return {"ok": False}

    def _load_cfg() -> tuple[float, float, int, str, str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                sc = get_sys_config(cur)
                gm = safe_json_loads(sc.get("gift_market_json"), {})
                upd = int(gm.get("updatedAt") or 0) if isinstance(gm, dict) else 0
                src = str(gm.get("source") or "") if isinstance(gm, dict) else ""
                pmodel = str(gm.get("priceModel") or "") if isinstance(gm, dict) else ""
                return (
                    max(10.0, float(sc.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE)),
                    float(sc.get("ton_usd_rate") or (gm.get("tonUsd") if isinstance(gm, dict) else 0) or 0.0),
                    upd,
                    src,
                    pmodel,
                )

    ton_rub, ton_usd, last_upd, last_src, last_model = await run_db(_load_cfg)
    if (
        not force
        and last_upd
        and (now_ms() - last_upd) < 120_000
        and len(LIVE_GIFT_MARKET_TON) >= max(15, len(TG_NFT_GIFTS) - 10)
        and "Fallback" not in last_src
        and last_src != "Fragment/MRKT/TG"
        and last_model == "tg_usd_v2"
    ):
        return {"ok": True, "cached": True}

    try:
        async with HTTP_SESSION.get(
            "https://tonapi.io/v2/rates?tokens=ton&currencies=rub,usd",
            timeout=aiohttp.ClientTimeout(total=6),
        ) as resp:
            if resp.status == 200:
                d_r = await resp.json(content_type=None)
                t_obj = ((d_r.get("rates") or {}).get("TON") or (d_r.get("rates") or {}).get("ton") or {})
                pr = t_obj.get("prices") or {}
                if pr.get("USD") and float(pr["USD"]) > 0.01:
                    ton_usd = float(pr["USD"])
                if pr.get("RUB") and float(pr["RUB"]) > 1.0:
                    ton_rub = float(pr["RUB"])
    except Exception:
        pass
    if ton_usd <= 0.01:
        ton_usd = round(ton_rub / 82.5, 4)

    nft_ton_samples: dict[str, list[float]] = {}
    new_ton: dict[str, float] = {}
    new_stars: dict[str, float] = {}
    sources_used: list[str] = []

    # 1. Fragment live per-collection floor prices in TON (https://fragment.com/gifts/<slug>?sort=price_asc&filter=sale)
    frag_sem = asyncio.Semaphore(6)
    frag_hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    async def _fetch_frag_floor(slug: str, frag_slug: str) -> None:
        url = f"https://fragment.com/gifts/{frag_slug}?sort=price_asc&filter=sale"
        async with frag_sem:
            for attempt in range(2):
                try:
                    async with HTTP_SESSION.get(
                        url,
                        timeout=aiohttp.ClientTimeout(total=10),
                        headers=frag_hdrs,
                    ) as resp:
                        if resp.status != 200:
                            if attempt == 0:
                                await asyncio.sleep(0.25)
                                continue
                            return
                        html_txt = await resp.text()
                        raw_vals = re.findall(
                            r'class="[^"]*tm-grid-item-value[^"]*icon-ton[^"]*"[^>]*>\s*([0-9][0-9,]*(?:\.[0-9]+)?)',
                            html_txt,
                        )
                        if not raw_vals:
                            raw_vals = re.findall(r'icon-ton[^>]*>\s*([0-9][0-9,]*(?:\.[0-9]+)?)', html_txt)
                        parsed = []
                        for rv in raw_vals[:10]:
                            tv = _parse_ton_amount(rv)
                            if 0.05 <= tv <= 100_000.0:
                                parsed.append(tv)
                        if parsed:
                            nft_ton_samples.setdefault(slug, []).append(min(parsed))
                        return
                except Exception as e:
                    if attempt == 0:
                        await asyncio.sleep(0.25)
                        continue
                    log.debug("Fragment floor fetch skipped for %s: %s", frag_slug, e)

    try:
        await asyncio.gather(
            *(_fetch_frag_floor(sl, fsl) for sl, fsl in FRAGMENT_PRICE_NAMES.items()),
            return_exceptions=True,
        )
        if nft_ton_samples:
            sources_used.append(f"Fragment ({len(nft_ton_samples)}/{len(FRAGMENT_PRICE_NAMES)})")
    except Exception as e:
        log.debug("Fragment batch skipped: %s", e)

    # 2. Supplementary aggregators (best-effort if accessible)
    try:
        async with HTTP_SESSION.get(
            "https://gifts2.tonnel.network/api/gifts/info",
            timeout=aiohttp.ClientTimeout(total=6),
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        ) as resp:
            if resp.status == 200:
                js = await resp.json(content_type=None)
                items_t = js if isinstance(js, list) else (js.get("data") or js.get("gifts") or js.get("collections") or [])
                if isinstance(items_t, list):
                    hit_t = False
                    for item in items_t:
                        if not isinstance(item, dict):
                            continue
                        slug = _match_nft_slug(str(item.get("name") or item.get("title") or item.get("giftName") or ""))
                        if not slug:
                            continue
                        fp = float(item.get("floorPrice") or item.get("floor") or item.get("price") or 0)
                        if fp > 10000:
                            fp = fp / 1e9
                        if 0.05 <= fp <= 100_000.0:
                            nft_ton_samples.setdefault(slug, []).append(fp)
                            hit_t = True
                    if hit_t:
                        sources_used.append("Tonnel")
    except Exception:
        pass

    live_nft_hits = 0
    for slug, vals in nft_ton_samples.items():
        if vals:
            tval = min(vals)
            new_ton[slug] = round(tval, 3)
            new_stars[slug] = ton_to_tg_stars(tval, ton_rub, ton_usd)
            live_nft_hits += 1

    # 3. Fetch Telegram Bot API official regular gifts
    if BOT_TOKEN:
        try:
            avail = await tg_api("getAvailableGifts", {})
            gifts_live = (avail.get("result") or {}).get("gifts") if avail.get("ok") else None
            if isinstance(gifts_live, list):
                by_gid = {str(g.get("id") or ""): g for g in gifts_live if isinstance(g, dict)}
                by_emo = {}
                for gl in gifts_live:
                    if isinstance(gl, dict) and not gl.get("total_count"):
                        emo = str(((gl.get("sticker") or {}).get("emoji")) or "").strip()
                        if emo and emo not in by_emo:
                            by_emo[emo] = gl
                for rg in TG_REGULAR_GIFTS:
                    live_g = by_gid.get(str(rg.get("tg_gift_id") or "")) or by_emo.get(str(rg.get("emoji") or ""))
                    if live_g and float(live_g.get("star_count") or 0) > 0:
                        new_stars[rg["slug"]] = floor_quarter(float(live_g["star_count"]))
                sources_used.append("TelegramBotAPI")
        except Exception:
            pass

    # Preserve previously fetched live TON floor if a collection temporarily timed out, and convert ALL uniformly with current ton_usd
    for g in TG_NFT_GIFTS + TG_REGULAR_GIFTS:
        sl = g["slug"]
        if not sl.startswith("reg_") and sl not in new_ton and sl in LIVE_GIFT_MARKET_TON and LIVE_GIFT_MARKET_TON[sl] > 0:
            t_prev = float(LIVE_GIFT_MARKET_TON[sl])
            new_ton[sl] = round(t_prev, 3)
        if not sl.startswith("reg_") and sl in new_ton and new_ton[sl] > 0:
            new_stars[sl] = ton_to_tg_stars(new_ton[sl], ton_rub, ton_usd)
        if sl not in new_stars:
            if sl in LIVE_GIFT_MARKET_STARS and LIVE_GIFT_MARKET_STARS[sl] > 0:
                new_stars[sl] = floor_quarter(float(LIVE_GIFT_MARKET_STARS[sl]))
            else:
                new_stars[sl] = floor_quarter(float(g["stars"]))
        if not sl.startswith("reg_") and sl not in new_ton:
            per_ton_st = max(1.0, ton_to_tg_stars(1.0, ton_rub, ton_usd))
            new_ton[sl] = round(new_stars[sl] / per_ton_st, 3)

    LIVE_GIFT_MARKET_STARS.update(new_stars)
    LIVE_GIFT_MARKET_TON.update(new_ton)
    ts = now_ms()
    src_str = " + ".join(dict.fromkeys(sources_used)) if live_nft_hits > 0 else "Fallback"
    payload = {
        "stars": new_stars,
        "ton": new_ton,
        "updatedAt": ts if live_nft_hits > 0 else last_upd,
        "source": src_str,
        "liveNftCount": live_nft_hits,
        "tonUsd": round(ton_usd, 4),
        "priceModel": "tg_usd_v2",
    }

    def _save_gm() -> None:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE carbonup_system_config SET gift_market_json=%s, ton_usd_rate=%s WHERE cfg_uid=1",
                    (json.dumps(payload, ensure_ascii=False), round(ton_usd, 4)),
                )
                cache_del("sys_config", "cases_bundle")

    await run_db(_save_gm)
    log.info("Gift market prices updated: liveNft=%d/%d, tonRub=%.2f, tonUsd=%.4f, source=%s", live_nft_hits, len(TG_NFT_GIFTS), ton_rub, ton_usd, src_str)
    return {"ok": live_nft_hits > 0 or bool(sources_used), "count": len(new_stars), "liveNftCount": live_nft_hits, "source": src_str}


def get_cases_cached(cur) -> tuple[list[dict[str, Any]], dict[int, list[dict[str, Any]]], dict[int, dict[str, Any]], dict[int, list[dict[str, Any]]]]:
    cached = cache_get("cases_bundle")
    if cached is not None:
        return cached
    cur.execute("SELECT * FROM carbonup_cases ORDER BY sort_order ASC, id ASC")
    cases_rows = cur.fetchall()
    disc_by_case = {int(c["id"]): float(c.get("price_discount_pct") if c.get("price_discount_pct") is not None else DEFAULT_GIFT_CASE_DISCOUNT_PCT) for c in cases_rows}
    cur.execute("SELECT * FROM carbonup_case_prizes ORDER BY stars_value ASC, id ASC")
    all_prizes = cur.fetchall()
    ser_by_case: dict[int, list[dict[str, Any]]] = {}
    raw_by_case: dict[int, list[dict[str, Any]]] = {}
    for p in all_prizes:
        cid = int(p["case_id"])
        disc = disc_by_case.get(cid, DEFAULT_GIFT_CASE_DISCOUNT_PCT)
        gslug = p.get("gift_slug") or ""
        ptype = str(p.get("prize_type") or "REGULAR_GIFT").upper()
        manual_val = float(p.get("stars_value") or 0.0)
        eff_stars = compute_case_prize_stars(ptype, gslug, manual_val, disc)
        market_stars = get_gift_market_stars(gslug, eff_stars) if ptype in ("NFT_GIFT", "REGULAR_GIFT") and gslug else eff_stars
        p_copy = dict(p)
        p_copy["stars_value"] = eff_stars
        p_copy["market_stars"] = market_stars
        p_copy["weight"] = max(0.000001, float(p.get("weight") if p.get("weight") is not None else 100.0))
        p_copy["drop_disabled"] = bool(p.get("drop_disabled", False))
        raw_by_case.setdefault(cid, []).append(p_copy)
        ser_by_case.setdefault(cid, []).append({
            "id": int(p["id"]), "caseId": cid, "prizeType": ptype,
            "giftSlug": gslug, "title": p["title"], "rarity": p.get("rarity") or "COMMON",
            "starsValue": eff_stars, "marketStars": market_stars,
            "priceDiscountPct": disc if ptype in ("NFT_GIFT", "REGULAR_GIFT") else 0.0,
            "premDays": int(p.get("prem_days") or 0),
            "weight": max(0.000001, float(p.get("weight") if p.get("weight") is not None else 100.0)),
            "dropDisabled": bool(p.get("drop_disabled", False)),
            "imageUrl": p.get("image_url") or "/api/gift-art/stars_pack",
        })
    for cid_k in ser_by_case:
        ser_by_case[cid_k].sort(key=lambda x: (float(x["starsValue"]), int(x["id"])))
        raw_by_case[cid_k].sort(key=lambda x: (float(x["stars_value"]), int(x["id"])))
    cases_map = {int(c["id"]): c for c in cases_rows}
    return cache_set("cases_bundle", (cases_rows, ser_by_case, cases_map, raw_by_case), 30.0)


def get_games_cached(cur) -> list[dict[str, Any]]:
    cached = cache_get("games_list")
    if cached is not None:
        return cached
    cur.execute("SELECT * FROM carbonup_games ORDER BY sort_order ASC")
    rows = cur.fetchall()
    return cache_set("games_list", rows, 30.0)


async def fetch_live_crypto_rates(force: bool = False) -> dict[str, Any]:
    if HTTP_SESSION is None or not DATABASE_URL:
        return {"ok": False}

    def _check_auto() -> bool:
        with db_conn() as conn:
            with conn.cursor() as cur:
                sc = get_sys_config(cur)
                return bool(force or sc.get("gram_auto_rate_flag", True))

    try:
        if not await run_db(_check_auto):
            return {"ok": False, "skipped": True}
    except Exception:
        return {"ok": False}

    gram_rub: Optional[float] = None
    ton_rub: Optional[float] = None
    ton_usd: Optional[float] = None
    source = ""
    gram_addr = "EQC47093oX5Xhb0xuk2lCr2RhS8rj-vul61u4W2UH5ORmG_O"
    try:
        async with HTTP_SESSION.get(
            f"https://tonapi.io/v2/rates?tokens={gram_addr},ton&currencies=rub,usd",
            timeout=aiohttp.ClientTimeout(total=8),
        ) as resp:
            if resp.status == 200:
                data = await resp.json(content_type=None)
                rates = data.get("rates") if isinstance(data, dict) else None
                if isinstance(rates, dict):
                    g_obj = rates.get(gram_addr) or {}
                    t_obj = rates.get("TON") or rates.get("ton") or {}
                    gp = (g_obj.get("prices") or {}).get("RUB")
                    tp = (t_obj.get("prices") or {}).get("RUB")
                    tu = (t_obj.get("prices") or {}).get("USD")
                    if gp and float(gp) > 0:
                        gram_rub = float(gp)
                    if tp and float(tp) > 0:
                        ton_rub = float(tp)
                    if tu and float(tu) > 0.01:
                        ton_usd = float(tu)
                    if gram_rub or ton_rub or ton_usd:
                        source = "TonAPI"
    except Exception:
        pass

    if not ton_rub or not ton_usd or not gram_rub:
        try:
            async with HTTP_SESSION.get(
                "https://api.coingecko.com/api/v3/simple/price?ids=tether,the-open-network&vs_currencies=rub,usd",
                timeout=aiohttp.ClientTimeout(total=6),
            ) as cr:
                if cr.status == 200:
                    cd = await cr.json(content_type=None)
                    ton_cg = cd.get("the-open-network") or {}
                    if not ton_rub and ton_cg.get("rub"):
                        ton_rub = float(ton_cg["rub"])
                        source = source or "CoinGecko"
                    if not ton_usd and ton_cg.get("usd"):
                        ton_usd = float(ton_cg["usd"])
                        source = source or "CoinGecko"
                    usd_rate = float(((cd.get("tether") or {}).get("rub")) or 82.5)
                    if not gram_rub:
                        async with HTTP_SESSION.get(
                            f"https://api.geckoterminal.com/api/v2/simple/networks/ton/token_price/{gram_addr}",
                            timeout=aiohttp.ClientTimeout(total=8),
                        ) as gr_resp:
                            if gr_resp.status == 200:
                                gd = await gr_resp.json(content_type=None)
                                usd_str = (((gd.get("data") or {}).get("attributes") or {}).get("token_prices") or {}).get(gram_addr)
                                if usd_str and float(usd_str) > 0:
                                    gram_rub = float(usd_str) * usd_rate
                                    source = source or "GeckoTerminal"
        except Exception:
            pass

    if gram_rub or ton_rub or ton_usd:
        def _save_rates() -> dict[str, Any]:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    sets = ["rates_updated_at=%s", "rates_source=%s"]
                    vals: list[Any] = [now_ms(), source or "Live"]
                    if gram_rub:
                        sets.append("gram_rub_rate=%s")
                        vals.append(round(gram_rub, 6))
                    if ton_rub:
                        sets.append("ton_rub_rate=%s")
                        vals.append(round(ton_rub, 4))
                    if ton_usd:
                        sets.append("ton_usd_rate=%s")
                        vals.append(round(ton_usd, 4))
                    cur.execute(f"UPDATE carbonup_system_config SET {', '.join(sets)} WHERE cfg_uid=1", tuple(vals))
                    cache_del("sys_config", "cases_bundle")
                    sc_new = get_sys_config(cur)
                    tr_new = max(10.0, float(sc_new.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                    tu_new = float(sc_new.get("ton_usd_rate") or DEFAULT_TON_USD_RATE)
                    for _gn in TG_NFT_GIFTS:
                        _sl = _gn["slug"]
                        if _sl in LIVE_GIFT_MARKET_TON and LIVE_GIFT_MARKET_TON[_sl] > 0:
                            LIVE_GIFT_MARKET_STARS[_sl] = ton_to_tg_stars(LIVE_GIFT_MARKET_TON[_sl], tr_new, tu_new)
                    return {"ok": True, "settings": serialize_settings(sc_new)}

        res = await run_db(_save_rates)
        try:
            await fetch_live_gift_prices(force)
        except Exception:
            pass
        return res
    try:
        await fetch_live_gift_prices(force)
    except Exception:
        pass
    return {"ok": False}


async def live_rates_loop() -> None:
    first_run = True
    while True:
        try:
            await fetch_live_crypto_rates(first_run)
            first_run = False
        except Exception:
            pass
        await asyncio.sleep(120)


def normalize_calendar_config(raw: Any) -> dict[str, Any]:
    parsed = safe_json_loads(raw, {}) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
    if not isinstance(parsed, dict) or not isinstance(parsed.get("days"), list) or not parsed.get("days"):
        return json.loads(json.dumps(DEFAULT_CALENDAR_CONFIG))
    days_out = []
    for idx, d in enumerate(parsed.get("days") or []):
        if not isinstance(d, dict):
            continue
        rt = str(d.get("rewardType") or "STARS").upper()
        if rt not in ("STARS", "GIFT", "PREMIUM"):
            rt = "STARS"
        gslug = str(d.get("giftSlug") or "").strip()
        img = str(d.get("imageUrl") or "").strip() or (f"/api/gift-art/{gslug}" if gslug else ("/api/gift-art/premium_crown" if rt == "PREMIUM" else "/api/gift-art/stars_pack"))
        days_out.append({
            "day": int(d.get("day") or (idx + 1)),
            "title": str(d.get("title") or f"День {idx + 1}").strip()[:48],
            "rewardType": rt,
            "starsValue": round(max(0.0, float(d.get("starsValue") or 0.0)), 2),
            "premDays": int(d.get("premDays") or 0),
            "giftSlug": gslug,
            "imageUrl": img,
            "minTimeSec": max(0, int(d.get("minTimeSec") or 0)),
            "minTopupRub": round(max(0.0, float(d.get("minTopupRub") or 0.0)), 2),
            "minGamesCount": max(0, int(d.get("minGamesCount") or 0)),
            "minGameBetStars": round(max(0.0, float(d.get("minGameBetStars") or 0.0)), 2),
        })
    days_out.sort(key=lambda x: x["day"])
    for i, item in enumerate(days_out):
        item["day"] = i + 1
    return {
        "enabled": bool(parsed.get("enabled", True)),
        "resetOnMiss": bool(parsed.get("resetOnMiss", True)),
        "days": days_out[:31],
    }


def normalize_fake_feed_config(raw: Any) -> dict[str, Any]:
    parsed = safe_json_loads(raw, {}) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
    if not isinstance(parsed, dict) or not parsed:
        return json.loads(json.dumps(DEFAULT_FAKE_FEED_CONFIG))
    ru_pct = max(0, min(100, int(parsed.get("ruPct") if parsed.get("ruPct") is not None else 60)))
    en_pct = max(0, min(100, int(parsed.get("enPct") if parsed.get("enPct") is not None else (100 - ru_pct))))
    min_s = max(0.25, floor_quarter(parsed.get("minStars") if parsed.get("minStars") is not None else 100.0))
    max_s = max(min_s, floor_quarter(parsed.get("maxStars") if parsed.get("maxStars") is not None else 200.0))
    tiers_in = parsed.get("tiers") if isinstance(parsed.get("tiers"), list) else DEFAULT_FAKE_FEED_CONFIG["tiers"]
    tiers_out = []
    for t in tiers_in[:8]:
        if not isinstance(t, dict):
            continue
        t_min = max(0.25, floor_quarter(t.get("min") or min_s))
        t_max = max(t_min, floor_quarter(t.get("max") or max_s))
        t_pct = max(0.0, min(100.0, float(t.get("pct") or 0.0)))
        tiers_out.append({"min": t_min, "max": t_max, "pct": round(t_pct, 2)})
    if not tiers_out:
        tiers_out = list(DEFAULT_FAKE_FEED_CONFIG["tiers"])
    return {
        "enabled": bool(parsed.get("enabled", True)),
        "ruPct": ru_pct,
        "enPct": en_pct,
        "minStars": min_s,
        "maxStars": max_s,
        "intervalSec": max(2, min(60, int(parsed.get("intervalSec") or 4))),
        "tiers": tiers_out,
    }


def serialize_settings(row: dict[str, Any]) -> dict[str, Any]:
    gm = safe_json_loads(row.get("gift_market_json"), {})
    gm_upd = int(gm.get("updatedAt") or 0) if isinstance(gm, dict) else 0
    cal_cfg = normalize_calendar_config(row.get("calendar_config_json"))
    ff_cfg = normalize_fake_feed_config(row.get("fake_feed_config_json"))
    eb_raw = safe_json_loads(row.get("economy_backup_json"), {})
    econ_backup = (
        {
            "exists": True,
            "savedAt": int(eb_raw.get("savedAt") or 0),
            "totalIn": floor_quarter(eb_raw.get("totalIn") or 0.0),
            "totalOut": floor_quarter(eb_raw.get("totalOut") or 0.0),
            "reserve": floor_quarter(eb_raw.get("reserve") or 0.0),
            "smartPool": floor_quarter(eb_raw.get("smartPool") or 0.0),
            "ledgerCount": int(eb_raw.get("ledgerCount") or 0),
        }
        if isinstance(eb_raw, dict) and eb_raw.get("exists")
        else None
    )
    return {
        "maintenanceEnabled": bool(row.get("maint_flag")),
        "maintenanceAllowModerators": bool(row.get("maint_mod_flag")),
        "maintenanceAllowFastConnect": bool(row.get("maint_fc_flag")),
        "snowEnabled": bool(row.get("snow_flag")),
        "halloweenEnabled": bool(row.get("halloween_flag")),
        "summerEnabled": bool(row.get("summer_flag")),
        "springEnabled": bool(row.get("spring_flag")),
        "autumnEnabled": bool(row.get("autumn_flag")),
        "forceDisableGlassMiniApp": bool(row.get("force_disable_glass_miniapp")),
        "forceDisableFloatingMiniApp": True,
        "tgAuthDisabledMiniApp": bool(row.get("tg_auth_disabled_miniapp")),
        "payStarsDisabledTg": bool(row.get("pay_stars_disabled_tg")),
        "payGramDisabledTg": bool(row.get("pay_gram_disabled_tg")),
        "wdNftDisabledTg": bool(row.get("wd_nft_disabled")),
        "wdRegGiftDisabledTg": bool(row.get("wd_reg_gift_disabled")),
        "wdStarsDisabledTg": bool(row.get("wd_stars_disabled")),
        "wdTonDisabledTg": bool(row.get("wd_ton_disabled")),
        "prem10dRub": float(row.get("prem_10d_rub") or DEFAULT_10D_RUB),
        "prem30dRub": float(row.get("prem_30d_rub") or DEFAULT_30D_RUB),
        "starsPerRub": float(row.get("stars_per_rub") or DEFAULT_STARS_PER_RUB),
        "starsPerXtr": float(row.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR),
        "gramRubRate": round(float(row.get("gram_rub_rate") or DEFAULT_GRAM_RUB_RATE), 6),
        "tonRubRate": round(float(row.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE), 2),
        "tonUsdRate": round(float(row.get("ton_usd_rate") or DEFAULT_TON_USD_RATE), 4),
        "gramAutoRate": bool(row.get("gram_auto_rate_flag", True)),
        "ratesUpdatedAt": int(row.get("rates_updated_at") or 0),
        "ratesSource": str(row.get("rates_source") or ""),
        "tonWalletAddress": str(row.get("ton_wallet_addr") or DEFAULT_ADMIN_WALLET),
        "starsBotUsername": str(row.get("stars_bot_username") or BOT_ME_USERNAME or ""),
        "stars10dPrice": int(row.get("stars_10d_price") or DEFAULT_10D_STARS),
        "stars30dPrice": int(row.get("stars_30d_price") or DEFAULT_30D_STARS),
        "premDiscountPct": int(row.get("prem_discount_pct") or 0),
        "paymentSandbox": bool(row.get("payment_sandbox_flag")),
        "premDailyStars": PREM_DAILY_STARS,
        "premStars10d": floor_quarter(row.get("prem_stars_10d") or PREM_STARS_PRICE_10D),
        "premStars30d": floor_quarter(row.get("prem_stars_30d") or PREM_STARS_PRICE_30D),
        "minWithdrawStars": max(0.25, floor_quarter(row.get("min_withdraw_stars") if row.get("min_withdraw_stars") is not None else MIN_WITHDRAW_STARS)),
        "minWithdrawTon": round(max(0.00001, float(row.get("min_withdraw_ton") if row.get("min_withdraw_ton") is not None else MIN_WITHDRAW_TON)), 6),
        "minWithdrawTonRub": round(max(0.00001, float(row.get("min_withdraw_ton") if row.get("min_withdraw_ton") is not None else MIN_WITHDRAW_TON)) * float(row.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE), 2),
        "minWithdrawNftStars": MIN_WITHDRAW_NFT_STARS,
        "defaultCaseDiscountPct": DEFAULT_GIFT_CASE_DISCOUNT_PCT,
        "houseEdgePct": float(row.get("house_edge_pct") or 12.0),
        "upgraderPenaltyPct": float(row.get("upgrader_penalty_pct") if row.get("upgrader_penalty_pct") is not None else 20.0),
        "maxPayoutRatio": float(row.get("max_payout_ratio") or 0.40),
        "minReserveStars": float(row.get("min_reserve_stars") or 250.0),
        "luckyWinBoostPct": float(row.get("lucky_win_boost_pct") or 0.0),
        "economyTotalIn": floor_quarter(row.get("economy_total_in_stars") or 0.0),
        "economyTotalOut": floor_quarter(row.get("economy_total_out_stars") or 0.0),
        "economyReserve": floor_quarter(row.get("economy_reserve_stars") or 0.0),
        "realTopupStars": floor_quarter((row.get("_real_cashflow") or {}).get("topupStars") or 0.0),
        "realWithdrawStars": floor_quarter((row.get("_real_cashflow") or {}).get("withdrawStars") or 0.0),
        "realCashflowDiffStars": round(float((row.get("_real_cashflow") or {}).get("diffStars") or 0.0), 2),
        "invLiabilityStars": floor_quarter(row.get("_inv_liability_stars") or 0.0),
        "effectiveReserve": floor_quarter(get_effective_economy_reserve(row)),
        "smartEconomyEnabled": bool(row.get("smart_economy_flag", True)),
        "smartHouseMarginPct": round(float(row.get("smart_house_margin_pct") or 25.0), 2),
        "smartPoolStars": floor_quarter(row.get("smart_pool_stars") or 0.0),
        "smartBaitChancePct": round(float(row.get("smart_bait_chance_pct") or 20.0), 2),
        "referralCommissionPct": round(float(row.get("referral_commission_pct") if row.get("referral_commission_pct") is not None else 15.0), 2),
        "autoWithdrawalsEnabled": bool(row.get("auto_withdrawals_flag", False)),
        "giftPricesUpdatedAt": gm_upd,
        "giftMarketStars": {k: floor_quarter(v) for k, v in LIVE_GIFT_MARKET_STARS.items()},
        "giftMarketTon": {k: v for k, v in LIVE_GIFT_MARKET_TON.items()},
        "calendar": cal_cfg,
        "fakeFeed": ff_cfg,
        "economyBackup": econ_backup,
    }


def is_user_premium_active(row: dict[str, Any]) -> bool:
    if not row or not row.get("vip_flag"):
        return False
    until = row.get("premium_until_ms")
    if until is None:
        return True
    u_int = int(until)
    if u_int <= 0 or u_int >= 9_000_000_000_000:
        return True
    return u_int > now_ms()


def is_user_prem_lifetime(row: dict[str, Any]) -> bool:
    if not is_user_premium_active(row):
        return False
    until = row.get("premium_until_ms")
    if until is None:
        return True
    u_int = int(until)
    return u_int <= 0 or u_int >= 9_000_000_000_000


def normalize_perms_dict(raw: Any) -> dict[str, Any]:
    p = dict(DEFAULT_PERMS)
    if isinstance(raw, dict):
        for k, def_v in DEFAULT_PERMS.items():
            if k in PERM_LIMIT_DEFAULTS:
                d_val, lo, hi = PERM_LIMIT_DEFAULTS[k]
                if k in raw and raw[k] is not None and str(raw[k]).strip() != "":
                    try:
                        p[k] = max(lo, min(hi, int(float(raw[k]))))
                    except Exception:
                        p[k] = d_val
            elif k in raw:
                p[k] = bool(raw[k])
    fc = bool(p.get("fastConnect") or p.get("canBypassMaintenance"))
    p["fastConnect"] = fc
    p["canBypassMaintenance"] = fc
    return p


def parse_user_perms(row: dict[str, Any]) -> dict[str, Any]:
    role = str(row.get("rank_badge") or "USER").upper()
    if role == "ADMIN":
        p = {k: True for k in DEFAULT_PERMS}
        p["maxGrantStars"] = 1000000
        p["maxGrantPremDays"] = 36500
        p["maxBanHours"] = 999999
        return p
    raw = safe_json_loads(row.get("perms_json"), {})
    p = normalize_perms_dict(raw)
    if role == "MODERATOR" and isinstance(raw, dict) and raw.get("manageUsers"):
        if "viewUserLogs" not in raw:
            p["viewUserLogs"] = True
        if "viewWifiLogs" not in raw:
            p["viewWifiLogs"] = True
    return p


def has_admin_perm(row: dict[str, Any], perm_key: str) -> bool:
    role = str(row.get("rank_badge") or "USER").upper()
    if role == "ADMIN":
        return True
    return bool(parse_user_perms(row).get(perm_key))


def has_maintenance_bypass(row: dict[str, Any], sc: dict[str, Any]) -> bool:
    role = str(row.get("rank_badge") or "USER").upper()
    if role == "ADMIN":
        return True
    if role == "MODERATOR" and bool(sc.get("maint_mod_flag")):
        return True
    perms = parse_user_perms(row)
    return bool(perms.get("fastConnect") or perms.get("canBypassMaintenance"))


def normalize_calendar_progress(row: dict[str, Any], cal_cfg: dict[str, Any]) -> dict[str, Any]:
    raw = safe_json_loads(row.get("calendar_progress_json"), {})
    if not isinstance(raw, dict):
        raw = {}
    today = msk_today_str()
    yesterday = msk_yesterday_str()
    last_claim = str(raw.get("lastClaimDate") or "").strip()
    claimed_step = max(0, int(raw.get("claimedStep") or 0))
    total_days = max(1, len(cal_cfg.get("days") or []))
    if bool(cal_cfg.get("resetOnMiss", True)) and last_claim and last_claim not in (today, yesterday):
        claimed_step = 0
    if claimed_step >= total_days and last_claim != today:
        claimed_step = 0
    act_sec = int(row.get("today_active_sec") or 0) if str(row.get("today_active_date") or "") == today else 0
    same_stats_day = str(row.get("today_stats_date") or "") == today
    return {
        "claimedStep": claimed_step,
        "lastClaimDate": last_claim,
        "claimedToday": (last_claim == today),
        "todayActiveSec": act_sec,
        "todayTopupRub": round(float(row.get("today_topup_rub") or 0.0), 2) if same_stats_day else 0.0,
        "todayGamesCount": int(row.get("today_games_count") or 0) if same_stats_day else 0,
        "todayGameBetStars": round(float(row.get("today_game_bet_stars") or 0.0), 2) if same_stats_day else 0.0,
    }


def parse_hold_buckets(raw: Any, cur_ts: Optional[int] = None) -> list[dict[str, Any]]:
    ts = int(cur_ts if cur_ts is not None else now_ms())
    arr = safe_json_loads(raw, []) if not isinstance(raw, list) else raw
    if not isinstance(arr, list):
        return []
    merged: dict[int, float] = {}
    for item in arr:
        if not isinstance(item, dict):
            continue
        uat = int(item.get("unlockAt") or 0)
        st = floor_quarter(item.get("stars") or 0.0)
        if uat > ts and st >= 0.25:
            merged[uat] = floor_quarter(merged.get(uat, 0.0) + st)
    return [{"unlockAt": k, "stars": merged[k]} for k in sorted(merged.keys()) if merged[k] >= 0.25]


def trim_hold_buckets(buckets: list[dict[str, Any]], max_hold: float) -> list[dict[str, Any]]:
    max_q = floor_quarter(max(0.0, max_hold))
    if max_q <= 0.0:
        return []
    cur_sum = floor_quarter(sum(b["stars"] for b in buckets))
    if cur_sum <= max_q:
        return [b for b in buckets if b["stars"] >= 0.25]
    excess = floor_quarter(cur_sum - max_q)
    out: list[dict[str, Any]] = []
    for b in buckets:
        if excess > 0.0:
            take = min(b["stars"], excess)
            rem = floor_quarter(b["stars"] - take)
            excess = floor_quarter(excess - take)
            if rem >= 0.25:
                out.append({"unlockAt": int(b["unlockAt"]), "stars": rem})
        else:
            out.append({"unlockAt": int(b["unlockAt"]), "stars": floor_quarter(b["stars"])})
    return out


def add_hold_bucket(buckets: list[dict[str, Any]], amount: float, unlock_at_ms: int) -> list[dict[str, Any]]:
    amt = floor_quarter(amount)
    if amt < 0.25:
        return buckets
    merged: dict[int, float] = {int(b["unlockAt"]): floor_quarter(b["stars"]) for b in buckets}
    merged[int(unlock_at_ms)] = floor_quarter(merged.get(int(unlock_at_ms), 0.0) + amt)
    return [{"unlockAt": k, "stars": merged[k]} for k in sorted(merged.keys()) if merged[k] >= 0.25]


def compute_balance_breakdown(row: dict[str, Any], ts_ms: Optional[int] = None) -> dict[str, Any]:
    ts = int(ts_ms if ts_ms is not None else now_ms())
    total = floor_quarter(row.get("stars_balance") or 0.0)
    locked = min(total, floor_quarter(row.get("wager_locked_stars") or 0.0))
    free_after = floor_quarter(max(0.0, total - locked))
    buckets = trim_hold_buckets(parse_hold_buckets(row.get("win_hold_buckets_json"), ts), free_after)
    hold_sum = floor_quarter(sum(b["stars"] for b in buckets))
    avail = floor_quarter(max(0.0, free_after - hold_sum))
    return {
        "totalStars": total,
        "wagerLockedStars": locked,
        "hold12hStars": hold_sum,
        "availableStars": avail,
        "holdBuckets": buckets,
    }


def apply_wager_settlement(
    cur,
    uid: int,
    new_balance: float,
    locked_before: float,
    buckets_before: list[dict[str, Any]],
    bet_stars: float,
    payout_stars: float,
    ts_ms: Optional[int] = None,
    unlock_at_override: Optional[int] = None,
) -> dict[str, Any]:
    ts = int(ts_ms if ts_ms is not None else now_ms())
    bal_after = floor_quarter(max(0.0, new_balance))
    bet_q = floor_quarter(bet_stars)
    pay_q = floor_quarter(payout_stars)
    profit = floor_quarter(max(0.0, pay_q - bet_q))
    locked_q = floor_quarter(max(0.0, locked_before))
    unlocked = min(locked_q, profit)
    new_locked = min(bal_after, floor_quarter(max(0.0, locked_q - unlocked)))
    free_after = floor_quarter(max(0.0, bal_after - new_locked))
    buckets = trim_hold_buckets(parse_hold_buckets(buckets_before, ts), free_after)
    hold_add = floor_quarter(unlocked + profit)
    if hold_add >= 0.25:
        cur_hold = floor_quarter(sum(b["stars"] for b in buckets))
        cap_add = floor_quarter(max(0.0, free_after - cur_hold))
        hold_add = min(hold_add, cap_add)
        if hold_add >= 0.25:
            uat = int(unlock_at_override) if (unlock_at_override and int(unlock_at_override) > ts) else hour_unlock_ms(ts)
            if uat > ts:
                buckets = add_hold_bucket(buckets, hold_add, uat)
    cur.execute(
        f"""UPDATE carbonup_profiles
        SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s
        WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
        (bal_after, new_locked, json.dumps(buckets), uid),
    )
    return cur.fetchone()


def serialize_user(cur, row: dict[str, Any], include_admin_meta: bool = False) -> dict[str, Any]:
    uid = int(row["rec_uid"])
    role = str(row.get("rank_badge") or "USER").upper()
    perms = parse_user_perms(row)
    is_admin = role == "ADMIN"
    is_mod = role == "MODERATOR"
    prem = is_user_premium_active(row)
    prem_life = is_user_prem_lifetime(row)
    ban_until = row.get("ban_until_ms")
    is_banned = bool(row.get("ban_flag")) and (not ban_until or int(ban_until) > now_ms())
    has_hub = is_admin or any(bool(perms.get(k)) for k in ADMIN_HUB_PERM_KEYS)
    warns = int(row.get("warnings_count") or 0)
    has_av = bool(row.get("has_avatar_flag") or row.get("avatar_b64"))
    bd = compute_balance_breakdown(row)
    sc = get_sys_config(cur)
    cal_cfg = normalize_calendar_config(sc.get("calendar_config_json"))
    cal_prog = normalize_calendar_progress(row, cal_cfg)
    fn = str(row.get("title_first") or "").strip()
    custom_perms_cnt = (
        len([k for k in DEFAULT_PERMS if isinstance(DEFAULT_PERMS.get(k), bool) and k not in ("canBypassMaintenance", "muteUsers")])
        if is_admin
        else sum(1 for k, v in perms.items() if isinstance(DEFAULT_PERMS.get(k), bool) and k not in ("canBypassMaintenance", "muteUsers") and bool(v))
    )
    out: dict[str, Any] = {
        "id": uid,
        "login": row["entry_tag"],
        "firstName": fn,
        "lastName": "",
        "fullName": fn or row["entry_tag"],
        "bio": "",
        "role": role,
        "isAdmin": is_admin,
        "isModerator": is_mod,
        "hasAnyAdminHub": has_hub,
        "hideRolePrefix": bool(row.get("hide_role_prefix")),
        "permissions": perms,
        "customPermsCount": custom_perms_cnt,
        "isPremium": prem,
        "isPremiumLifetime": prem_life,
        "premiumUntilMs": row.get("premium_until_ms"),
        "stars": bd["totalStars"],
        "wagerLockedStars": bd["wagerLockedStars"],
        "hold12hStars": bd["hold12hStars"],
        "availableStars": bd["availableStars"],
        "holdBuckets": bd["holdBuckets"],
        "lastBonusDay": row.get("last_bonus_day") or "",
        "securityCode": row.get("guard_code") or "",
        "referralCode": row.get("referral_code") or "",
        "referredById": row.get("referred_by_uid"),
        "referralEarnedStars": floor_quarter(row.get("referral_earned_stars") or 0.0),
        "todayActiveSec": cal_prog["todayActiveSec"],
        "calendarProgress": cal_prog,
        "avatarUrl": f"/api/media/avatar/{uid}" if has_av else "",
        "hasAvatar": has_av,
        "avatarAccent": row.get("avatar_accent") or "cyan",
        "nickColor1": row.get("nick_color_1") or "",
        "nickColor2": row.get("nick_color_2") or "",
        "tgUserId": row.get("tg_user_id"),
        "tgUsername": str(row.get("tg_username") or "").strip(),
        "tgLastSeenAt": int(row.get("tg_last_seen_at") or 0),
        "tgFirstSeenAt": int(row.get("tg_first_seen_at") or 0),
        "isBanned": is_banned,
        "banReason": row.get("ban_reason") or "",
        "banUntilMs": ban_until,
        "warningsCount": warns,
        "warningCount": warns,
        "privacyOnline": bool(row.get("privacy_online", True)),
        "notifyWithdrawalsTg": bool(row.get("notify_withdrawals_tg", True)),
        "notifySupportTg": bool(row.get("notify_support_tg", True)),
        "notifySupportApp": bool(row.get("notify_support_app", True)),
        "online": bool(row.get("online_flag")) and (now_ms() - int(row.get("last_seen_at") or 0) < 90_000),
        "lastSeenAt": int(row.get("last_seen_at") or 0),
        "lastLoginAt": int(row.get("last_login_at") or 0),
        "createdAt": int(row.get("joined_stamp") or 0),
        "netProfitStars": floor_quarter(row.get("net_profit_stars") or 0.0),
        "baitDebtStars": floor_quarter(row.get("bait_debt_stars") or 0.0),
        "smartUserBudgetStars": round(float(row.get("smart_user_budget_stars") or 0.0), 2),
        "smartTargetStars": round(float(row.get("smart_target_stars") or 0.0), 2),
    }
    if include_admin_meta:
        out["lastIp"] = str(row.get("last_ip") or "")
        out["deviceModel"] = str(row.get("device_model") or "")
        out["deviceOs"] = str(row.get("device_os") or "")
        out["lastWifi"] = str(row.get("last_wifi_ssid") or "")
    return out


def _build_user_bundle(cur, u_row: dict[str, Any]) -> dict[str, Any]:
    uid = int(u_row["rec_uid"])
    is_adm = str(u_row.get("rank_badge") or "").upper() == "ADMIN"
    perms = parse_user_perms(u_row)
    see_hidden_cases = is_adm or bool(perms.get("viewHiddenContent")) or bool(perms.get("manageCases"))
    see_hidden_games = is_adm or bool(perms.get("viewHiddenContent")) or bool(perms.get("manageGames"))

    # Cases + Prizes (cached)
    cases_rows, ser_by_case, _, _ = get_cases_cached(cur)
    cases_out = []
    for c in cases_rows:
        if not c["is_active"] and not see_hidden_cases:
            continue
        cid = int(c["id"])
        cases_out.append({
            "id": cid, "title": c["title"], "subtitle": c["subtitle"], "badgeText": c["badge_text"],
            "badgeColor": c.get("badge_color") or "#FFC107",
            "priceStars": floor_quarter(c["price_stars"]), "accentColor": c["accent_color"],
            "imageUrl": c["image_url"] or "/api/gift-art/case_neon_start", "isActive": bool(c["is_active"]),
            "priceDiscountPct": round(float(c.get("price_discount_pct") if c.get("price_discount_pct") is not None else DEFAULT_GIFT_CASE_DISCOUNT_PCT), 1),
            "sortOrder": int(c["sort_order"] or 0), "openedCount": int(c["opened_count"] or 0),
            "prizes": ser_by_case.get(cid, []),
        })

    # Games (cached) + Recent History
    games_out = [
        {
            "gameKey": g["game_key"], "title": g["title"], "subtitle": g["subtitle"], "statusTag": g["status_tag"],
            "minBet": max(0.25, floor_quarter(g["min_bet"])), "maxBet": floor_quarter(g["max_bet"]), "houseEdgePct": float(g["house_edge_pct"]),
            "accentColor": g["accent_color"], "imageUrl": g["image_url"] or f"/api/gift-art/game_{g['game_key']}",
            "sortOrder": int(g["sort_order"] or 0),
        }
        for g in get_games_cached(cur)
        if g["status_tag"] != "HIDDEN" or see_hidden_games
    ]
    cur.execute(
        "SELECT id, game_key, bet_stars, multiplier, payout_stars, result_summary, created_at FROM carbonup_game_rounds WHERE user_id=%s AND status='FINISHED' ORDER BY created_at DESC LIMIT 20",
        (uid,),
    )
    hist_out = [
        {
            "id": int(r["id"]), "gameKey": r["game_key"], "bet": floor_quarter(r["bet_stars"]),
            "multiplier": float(r["multiplier"]), "payout": floor_quarter(r["payout_stars"]),
            "summary": r["result_summary"], "createdAt": r["created_at"],
        }
        for r in cur.fetchall()
    ]

    # Inventory + Withdrawals
    cur.execute("SELECT id, prize_type, gift_slug, title, rarity, stars_value, image_url, status, withdrawal_id, locked_stars, unlock_at_ms, created_at FROM carbonup_user_inventory WHERE user_id=%s ORDER BY CASE WHEN status='HELD' THEN 0 ELSE 1 END, created_at DESC LIMIT 80", (uid,))
    inv_out = [
        {
            "id": int(r["id"]), "prizeType": r["prize_type"], "giftSlug": r["gift_slug"], "title": r["title"],
            "rarity": r["rarity"], "starsValue": floor_quarter(r["stars_value"] or 0.0),
            "imageUrl": r["image_url"] or "/api/gift-art/stars_pack", "status": r["status"],
            "withdrawalId": r["withdrawal_id"],
            "lockedStars": floor_quarter(r.get("locked_stars") or 0.0),
            "unlockAtMs": int(r.get("unlock_at_ms") or 0),
            "createdAt": r["created_at"],
        }
        for r in cur.fetchall()
    ]
    cur.execute("SELECT id, kind, gift_title, stars_amount, rub_equiv, gram_equiv, target_address, status, admin_note, created_at, processed_at FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (uid,))
    wd_out = [
        {
            "id": int(r["id"]), "kind": r["kind"], "giftTitle": r["gift_title"], "starsAmount": floor_quarter(r["stars_amount"]),
            "rubEquiv": float(r["rub_equiv"]), "gramEquiv": float(r["gram_equiv"]), "targetAddress": r["target_address"],
            "status": r["status"], "adminNote": r["admin_note"], "createdAt": r["created_at"], "processedAt": r["processed_at"],
        }
        for r in cur.fetchall()
    ]

    # Referrals
    cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_profiles WHERE referred_by_uid=%s", (uid,))
    invited = int((cur.fetchone() or {}).get("cnt") or 0)
    cur.execute("SELECT id, event_type, stars_earned, note, created_at FROM carbonup_referral_ledger WHERE referrer_uid=%s ORDER BY created_at DESC LIMIT 30", (uid,))
    ref_ledger = [{"id": r["id"], "eventType": r["event_type"], "starsEarned": float(r["stars_earned"]), "note": r["note"], "createdAt": r["created_at"]} for r in cur.fetchall()]
    ref_out = {
        "referralCode": u_row.get("referral_code") or "0000000",
        "referredById": u_row.get("referred_by_uid"),
        "invitedCount": invited,
        "totalAllTimeEarned": round(float(u_row.get("referral_earned_stars") or 0.0), 2),
        "ledger": ref_ledger,
    }

    # Stars orders + Celebrate + Notices
    cur.execute("SELECT id, pay_code, item_kind, plan_days, stars_amount, credited_stars, status, celebrated, created_at, paid_at FROM carbonup_stars_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (uid,))
    stars_rows = cur.fetchall()
    stars_ords = [
        {
            "id": o["id"], "payCode": o["pay_code"], "itemKind": o["item_kind"],
            "starsAmount": o["stars_amount"], "creditedStars": float(o["credited_stars"] or 0),
            "status": o["status"], "createdAt": o["created_at"], "paidAt": o["paid_at"],
        }
        for o in stars_rows
    ]
    cel = next((o for o in stars_rows if o["status"] == "PAID" and not o.get("celebrated")), None)
    cel_obj = {
        "id": cel["id"], "payCode": cel["pay_code"], "itemKind": cel["item_kind"],
        "planDays": cel["plan_days"], "starsAmount": cel["stars_amount"], "creditedStars": float(cel["credited_stars"] or 0),
    } if cel else None
    cur.execute("SELECT id, title, body, kind, created_at FROM carbonup_user_notices WHERE user_id=%s AND seen_flag=FALSE ORDER BY created_at DESC", (uid,))
    notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "createdAt": n["created_at"]} for n in cur.fetchall()]

    cur.execute(
        "SELECT id, case_id, case_title, qty, total_cost, total_value, drops_json, created_at FROM carbonup_case_openings WHERE user_id=%s ORDER BY created_at DESC LIMIT 25",
        (uid,),
    )
    case_openings = [
        {
            "id": int(o["id"]),
            "caseId": int(o["case_id"]),
            "caseTitle": o["case_title"],
            "qty": int(o["qty"]),
            "totalCost": round(float(o["total_cost"] or 0.0), 2),
            "totalValue": round(float(o["total_value"] or 0.0), 2),
            "drops": safe_json_loads(o.get("drops_json"), []),
            "createdAt": o["created_at"],
        }
        for o in cur.fetchall()
    ]

    return {
        "user": serialize_user(cur, u_row),
        "settings": serialize_settings(get_sys_config(cur)),
        "ads": get_ad_slots(cur, False),
        "cases": cases_out,
        "caseOpenings": case_openings,
        "games": games_out,
        "gameHistory": hist_out,
        "inventory": inv_out,
        "withdrawals": wd_out,
        "referrals": ref_out,
        "starsOrders": stars_ords,
        "notices": notices,
        "unseenNoticeCount": len(notices),
        "celebrateOrder": cel_obj,
        "adminClaimable": is_admin_claimable(cur),
    }


def _bump_cached_economy(inflow: float, outflow: float, pool_delta: float = 0.0) -> None:
    with CACHE_LOCK:
        item = MEM_CACHE.get("sys_config")
        if item and isinstance(item[1], dict):
            sc = item[1]
            sc["economy_total_in_stars"] = float(sc.get("economy_total_in_stars") or 0.0) + inflow
            sc["economy_total_out_stars"] = float(sc.get("economy_total_out_stars") or 0.0) + outflow
            sc["economy_reserve_stars"] = max(0.0, float(sc.get("economy_reserve_stars") or 0.0) + inflow - outflow)
            sc["smart_pool_stars"] = max(0.0, float(sc.get("smart_pool_stars") or 0.0) + pool_delta)


def log_economy_ledger(
    cur,
    source_type: str,
    direction: str,
    stars_amount: float,
    rub_amount: float = 0.0,
    user_id: Optional[int] = None,
    note: str = "",
) -> None:
    amt = round(max(0.0, float(stars_amount or 0.0)), 2)
    if amt <= 0 and float(rub_amount or 0.0) <= 0:
        return
    cur.execute(
        """INSERT INTO carbonup_economy_ledger
        (user_id, source_type, direction, stars_amount, rub_amount, note, created_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (user_id, str(source_type)[:32], str(direction)[:16], amt, round(max(0.0, float(rub_amount or 0.0)), 2), str(note or "")[:180], now_ms()),
    )


def track_user_daily_activity_stat(
    cur,
    uid: int,
    topup_rub: float = 0.0,
    games_add: int = 0,
    bet_add: float = 0.0,
) -> None:
    today = msk_today_str()
    cur.execute(
        """UPDATE carbonup_profiles
        SET today_topup_rub = (CASE WHEN today_stats_date = %s THEN today_topup_rub ELSE 0 END) + %s,
            today_games_count = (CASE WHEN today_stats_date = %s THEN today_games_count ELSE 0 END) + %s,
            today_game_bet_stars = (CASE WHEN today_stats_date = %s THEN today_game_bet_stars ELSE 0 END) + %s,
            today_stats_date = %s
        WHERE rec_uid = %s""",
        (today, round(max(0.0, float(topup_rub or 0.0)), 2), today, max(0, int(games_add)), today, round(max(0.0, float(bet_add or 0.0)), 2), today, uid),
    )


def apply_economy_net(cur, inflow: float, outflow: float, source_type: str = "GAME", user_id: Optional[int] = None, note: str = "") -> None:
    inf = max(0.0, float(inflow or 0.0))
    outf = max(0.0, float(outflow or 0.0))
    if inf <= 0 and outf <= 0:
        return
    cur.execute(
        """UPDATE carbonup_system_config
        SET economy_total_in_stars = economy_total_in_stars + %s,
            economy_total_out_stars = economy_total_out_stars + %s,
            economy_reserve_stars = GREATEST(0, economy_reserve_stars + %s - %s)
        WHERE cfg_uid = 1""",
        (inf, outf, inf, outf),
    )
    _bump_cached_economy(inf, outf, 0.0)
    if inf > 0:
        log_economy_ledger(cur, source_type, "INFLOW", inf, 0.0, user_id, note)
    if outf > 0:
        log_economy_ledger(cur, source_type, "OUTFLOW", outf, 0.0, user_id, note)


def apply_economy_inflow(cur, stars_amount: float, source_type: str = "TOPUP", user_id: Optional[int] = None, note: str = "") -> None:
    amt = max(0.0, float(stars_amount or 0.0))
    if amt <= 0:
        return
    apply_economy_net(cur, amt, 0.0, source_type, user_id, note)
    try:
        sc = get_sys_config(cur)
        if bool(sc.get("smart_economy_flag", True)):
            margin_pct = _effective_smart_margin_pct(sc)
            ret_frac = (100.0 - margin_pct) / 100.0
            pool_seed = round(amt * ret_frac * 0.25, 2)
            if pool_seed > 0.0:
                cur.execute(
                    "UPDATE carbonup_system_config SET smart_pool_stars = COALESCE(smart_pool_stars, 0) + %s WHERE cfg_uid = 1",
                    (pool_seed,),
                )
                _bump_cached_economy(0.0, 0.0, pool_seed)
    except Exception:
        pass


def apply_economy_outflow(cur, stars_amount: float, source_type: str = "WITHDRAW", user_id: Optional[int] = None, note: str = "") -> None:
    apply_economy_net(cur, 0.0, stars_amount, source_type, user_id, note)


def _effective_smart_margin_pct(sys_cfg: dict[str, Any]) -> float:
    house_edge = max(0.0, min(60.0, float(sys_cfg.get("house_edge_pct") or 12.0)))
    smart_margin = max(1.0, min(50.0, float(sys_cfg.get("smart_house_margin_pct") or 25.0)))
    lucky_boost = max(-50.0, min(50.0, float(sys_cfg.get("lucky_win_boost_pct") or 0.0)))
    eff_m = max(smart_margin, house_edge)
    if lucky_boost < 0.0:
        eff_m = min(75.0, eff_m + (-lucky_boost) * 0.65)
    elif lucky_boost > 0.0:
        eff_m = max(3.0, eff_m - lucky_boost * 0.30)
    return round(max(1.0, min(75.0, eff_m)), 2)


def smart_record_round(
    cur,
    uid: int,
    bet: float,
    payout: float,
    sys_cfg: dict[str, Any],
    bait_added: float = 0.0,
    source_type: str = "GAME",
    value_won: Optional[float] = None,
    budget_override: Optional[float] = None,
    target_override: Optional[float] = None,
) -> None:
    """Updates player net_profit, bait_debt, personal smart_user_budget_stars ((100 - eff_margin)% of losses),
    smart_target_stars, global smart_pool_stars, and overall reserve."""
    bet_f = max(0.0, float(bet or 0.0))
    pay_f = max(0.0, float(payout or 0.0))
    val_f = max(0.0, float(pay_f if value_won is None else (value_won or 0.0)))
    apply_economy_net(cur, bet_f, pay_f, source_type, uid)
    net = round(val_f - bet_f, 2)
    margin_pct = _effective_smart_margin_pct(sys_cfg)
    return_frac = (100.0 - margin_pct) / 100.0
    smart_on = bool(sys_cfg.get("smart_economy_flag", True))
    pool_delta = 0.0
    budget_delta = 0.0
    if smart_on:
        delta_share = round(bet_f * return_frac - val_f, 4)
        budget_delta = delta_share
        pool_delta = round(delta_share, 2)
    if pool_delta != 0.0:
        cur.execute(
            "UPDATE carbonup_system_config SET smart_pool_stars = GREATEST(0, smart_pool_stars + %s) WHERE cfg_uid = 1",
            (pool_delta,),
        )
        _bump_cached_economy(0.0, 0.0, pool_delta)

    debt_add = max(0.0, float(bait_added or 0.0))
    debt_pay = max(0.0, -net) if net < 0 else 0.0
    if budget_override is not None and target_override is not None:
        cur.execute(
            """UPDATE carbonup_profiles
            SET net_profit_stars = net_profit_stars + %s,
                bait_debt_stars = GREATEST(0, bait_debt_stars + %s - %s),
                smart_user_budget_stars = %s,
                smart_target_stars = %s
            WHERE rec_uid = %s""",
            (net, debt_add, debt_pay, max(0.0, round(float(budget_override), 4)), max(0.0, round(float(target_override), 4)), uid),
        )
    elif target_override is not None:
        cur.execute(
            """UPDATE carbonup_profiles
            SET net_profit_stars = net_profit_stars + %s,
                bait_debt_stars = GREATEST(0, bait_debt_stars + %s - %s),
                smart_user_budget_stars = GREATEST(0, smart_user_budget_stars + %s),
                smart_target_stars = %s
            WHERE rec_uid = %s""",
            (net, debt_add, debt_pay, budget_delta, max(0.0, round(float(target_override), 4)), uid),
        )
    else:
        cur.execute(
            """UPDATE carbonup_profiles
            SET net_profit_stars = net_profit_stars + %s,
                bait_debt_stars = GREATEST(0, bait_debt_stars + %s - %s),
                smart_user_budget_stars = GREATEST(0, smart_user_budget_stars + %s)
            WHERE rec_uid = %s""",
            (net, debt_add, debt_pay, budget_delta, uid),
        )


def smart_compute_game_adjust(
    u_row: Optional[dict[str, Any]],
    bet: float,
    base_prob: float,
    raw_mult: float,
    sys_cfg: dict[str, Any],
    allow_bait: bool = True,
) -> tuple[float, float]:
    """Adjusts win probability using lucky_win_boost_pct (-50..+50), reserve guard,
    strict per-user (100 - margin)% loss budget, and zero bait above x2.0."""
    bet_f = max(0.25, float(bet or 0.25))
    mult_f = max(1.01, float(raw_mult or 1.01))
    boost_pct = max(-50.0, min(50.0, float(sys_cfg.get("lucky_win_boost_pct") or 0.0)))
    if boost_pct <= 0:
        boost_factor = max(0.15, 1.0 + (boost_pct / 100.0))
    else:
        boost_factor = 1.0 + (boost_pct / 100.0) * (0.35 if mult_f >= 5.0 else 0.70)
    p = float(base_prob) * boost_factor
    bait_excess = 0.0

    pot_win = bet_f * mult_f
    profit_need = max(0.0, pot_win - bet_f)
    reserve = get_effective_economy_reserve(sys_cfg)
    min_res = max(0.0, float(sys_cfg.get("min_reserve_stars") or 250.0))
    max_ratio = max(0.10, min(0.95, float(sys_cfg.get("max_payout_ratio") or 0.40)))
    avail_headroom = max(0.0, (reserve + bet_f) - min_res)
    strict_cap = avail_headroom * max_ratio

    if reserve < min_res and profit_need > 0:
        p *= (0.22 if mult_f >= 4.0 else 0.45)
    elif profit_need > strict_cap:
        ratio_over = max(0.08, strict_cap / max(1.0, profit_need))
        p *= min(0.35, ratio_over * 0.50)

    if bool(sys_cfg.get("smart_economy_flag", True)):
        smart_margin = max(1.0, min(50.0, float(sys_cfg.get("smart_house_margin_pct") or 25.0)))
        smart_pool = max(0.0, float(sys_cfg.get("smart_pool_stars") or 0.0))
        p *= max(0.45, 1.0 - (smart_margin / 100.0) * 0.45)
        if profit_need > smart_pool + max(bet_f * 0.5, 5.0):
            if mult_f >= 4.0:
                pool_ratio = max(0.05, smart_pool / max(1.0, profit_need))
                p *= min(0.24, pool_ratio * 0.40)
            elif mult_f > 2.001:
                p *= 0.45
            else:
                p *= 0.78

        if u_row is not None:
            net_p = float(u_row.get("net_profit_stars") or 0.0)
            debt = float(u_row.get("bait_debt_stars") or 0.0)
            user_budget = max(0.0, float(u_row.get("smart_user_budget_stars") or 0.0))
            auto_bait_chance = max(45.0, min(88.0, 80.0 + boost_pct * 0.16))

            # Strictly lock big multipliers (>2x) unless funded by this user's own (100 - margin)% loss budget
            if mult_f > 2.001:
                if pot_win > user_budget + 0.01:
                    if user_budget <= 0.01:
                        p *= (0.025 if mult_f >= 5.0 else 0.06)
                    else:
                        b_ratio = max(0.03, user_budget / max(1.0, pot_win))
                        p *= min(0.30, b_ratio * 0.40)
            if debt > 1.0:
                if mult_f > 2.001 or pot_win > bet_f * 1.4:
                    p *= 0.18
                else:
                    p *= 0.55
            elif net_p > 0:
                profit_ratio = min(5.0, net_p / max(1.0, bet_f))
                if mult_f > 2.001:
                    p *= max(0.10, 0.42 - 0.07 * profit_ratio)
                else:
                    p *= max(0.38, 0.80 - 0.08 * profit_ratio)
            elif mult_f <= 2.001:
                # Zero bait above x2.0; automatic ~80% comeback within realized loss budget when player is down
                if net_p < -bet_f * 1.5 and user_budget >= pot_win:
                    p *= 1.18
                if (
                    allow_bait
                    and mult_f <= 2.001
                    and float(base_prob) >= 0.25
                    and net_p < -bet_f * 0.5
                    and user_budget >= pot_win - 0.01
                    and (secrets.randbelow(1000) / 10.0) < auto_bait_chance
                ):
                    p = min(0.84, max(p, float(base_prob) * 1.25))
                    bait_excess = round(max(0.0, pot_win - bet_f), 2)
    return max(0.0001, min(0.92, p)), bait_excess


def _compute_case_weights(
    prizes: list[dict[str, Any]],
    case_price: float,
    sys_cfg: dict[str, Any],
    u_row: Optional[dict[str, Any]] = None,
    apply_bait: bool = True,
) -> tuple[list[float], bool]:
    """Computes economy-governed drop weights so a case respects house edge,
    per-user loss budget, effective reserve (net of held inventory),
    drop_disabled exclusion, and mathematical EV/RTP cap."""
    c_price = max(0.25, float(case_price or 0.25))
    reserve = get_effective_economy_reserve(sys_cfg)
    min_res = max(0.0, float(sys_cfg.get("min_reserve_stars") or 250.0))
    max_ratio = max(0.10, min(0.95, float(sys_cfg.get("max_payout_ratio") or 0.40)))
    house_edge = max(0.0, min(60.0, float(sys_cfg.get("house_edge_pct") or 12.0)))
    lucky_boost = max(-50.0, min(50.0, float(sys_cfg.get("lucky_win_boost_pct") or 0.0)))
    smart_on = bool(sys_cfg.get("smart_economy_flag", True))
    smart_pool = max(0.0, float(sys_cfg.get("smart_pool_stars") or 0.0))

    avail_headroom = max(0.0, (reserve + c_price) - min_res)
    strict_cap = max(c_price * 1.5, avail_headroom * max_ratio)

    sorted_by_val = sorted(prizes, key=lambda x: float(x.get("stars_value") or 0.0))
    n_p = len(sorted_by_val)
    rank_by_id = {id(p): idx for idx, p in enumerate(sorted_by_val)}

    net_p = float((u_row or {}).get("net_profit_stars") or 0.0) if u_row else 0.0
    debt = float((u_row or {}).get("bait_debt_stars") or 0.0) if u_row else 0.0
    user_budget = max(0.0, float((u_row or {}).get("smart_user_budget_stars") or 0.0)) if u_row else 0.0
    batch_hits = int(sys_cfg.get("_batch_big_hits") or 0)
    profitable_cap = max(c_price * 1.02, c_price + 0.25)
    eff_edge = (
        _effective_smart_margin_pct(sys_cfg)
        if smart_on
        else min(75.0, max(1.0, house_edge + max(0.0, -lucky_boost) * 0.65 - max(0.0, lucky_boost) * 0.25))
    )
    return_frac = (100.0 - eff_edge) / 100.0
    real_loss = max(0.0, -net_p) if u_row is not None else 0.0
    loss_hook_allowance = (
        min(real_loss * return_frac * 0.90, real_loss * 0.80)
        if (u_row is not None and real_loss >= c_price * 0.25)
        else 0.0
    )
    hook_cap = max(user_budget, loss_hook_allowance)
    if reserve < min_res:
        hook_cap = min(hook_cap, c_price * 0.6)

    auto_bait_chance = max(45.0, min(88.0, 80.0 + lucky_boost * 0.16))
    eff_bait_chance = (
        auto_bait_chance
        if (
            smart_on
            and u_row is not None
            and debt <= 1.0
            and batch_hits == 0
            and hook_cap >= max(0.5, c_price * 0.15)
            and (real_loss >= c_price * 0.25 or user_budget >= c_price * 0.35)
        )
        else 0.0
    )
    bait_trigger = bool(
        apply_bait
        and eff_bait_chance > 0.0
        and (secrets.randbelow(1000) / 10.0) < eff_bait_chance
    )

    target_rtp = max(0.25, min(0.92, 1.0 - eff_edge / 100.0))
    # Reserve headroom for automatic margin-governed comebacks
    if smart_on and apply_bait is False:
        target_rtp = max(0.28, target_rtp * 0.88)

    if smart_on and u_row is not None:
        if debt > 1.0:
            target_rtp *= 0.66
        elif net_p > c_price * 2.5:
            target_rtp *= max(0.55, 0.85 - min(0.30, (net_p / max(1.0, c_price * 10.0)) * 0.30))
        elif net_p < -c_price * 2.0 and hook_cap > 0.0 and lucky_boost >= 0.0:
            target_rtp = min(0.92, target_rtp * 1.05)

    if batch_hits > 0:
        target_rtp *= (0.65 if batch_hits == 1 else 0.40)

    if reserve < min_res:
        target_rtp = min(target_rtp, 0.62)
    target_rtp = max(0.22, min(0.92, target_rtp))
    target_ev = c_price * target_rtp

    vals = [max(0.0, float(p.get("stars_value") or 0.0)) for p in prizes]
    active_candidate_vals = [v for p, v in zip(prizes, vals) if not p.get("drop_disabled")]
    min_val = min(active_candidate_vals) if active_candidate_vals else (min(vals) if vals else 0.0)
    batch_allow = max(0.0, float(sys_cfg.get("_batch_budget_allow") or 0.0))
    eff_allow_cap = max(user_budget, batch_allow)
    has_small_or_affordable = any(
        (not p.get("drop_disabled")) and (v <= profitable_cap or (v - c_price) <= eff_allow_cap + 0.01)
        for p, v in zip(prizes, vals)
    )

    weights: list[float] = []
    for p, val in zip(prizes, vals):
        if p.get("drop_disabled"):
            weights.append(0.0)
            continue
        profit_need = max(0.0, val - c_price)
        if smart_on and u_row is not None and val > profitable_cap and profit_need > eff_allow_cap + 0.01:
            if has_small_or_affordable or val > min_val * 1.05:
                weights.append(0.0)
                continue

        w = max(0.000001, float(p.get("weight") if p.get("weight") is not None else 100.0))
        rank = rank_by_id.get(id(p), 0)
        rank_ratio = (rank / max(1, n_p - 1)) if n_p > 1 else 1.0
        if lucky_boost < 0:
            w *= max(0.08, 1.0 + (lucky_boost / 115.0) * rank_ratio)
        elif lucky_boost > 0:
            w *= 1.0 + (lucky_boost / 100.0) * (0.20 + 0.80 * rank_ratio)

        if batch_hits > 0 and val > profitable_cap:
            w = max(1e-9, w * (0.04 ** batch_hits))

        if val > strict_cap and reserve < (min_res + val * 1.25):
            over_r = max(0.0005, strict_cap / max(1.0, val))
            w = max(1e-9, w * min(0.03, (over_r ** 1.8) * 0.08))
        elif val > c_price * 2.5:
            w = max(1e-9, w * max(0.10, 1.0 - (house_edge / 100.0) * 1.4))

        if smart_on:
            if profit_need > smart_pool + max(c_price * 0.5, 5.0) and val > c_price * 1.6 and (u_row is None or profit_need > eff_allow_cap + 0.01):
                pool_r = max(0.001, smart_pool / max(1.0, profit_need))
                if val >= c_price * 5.0:
                    w = max(1e-9, w * min(0.08, pool_r * 0.20))
                else:
                    w = max(1e-9, w * min(0.40, pool_r * 0.65))
            if u_row is not None:
                if debt > 1.0 and val > profitable_cap:
                    w = max(1e-9, w * 0.05)
                elif bait_trigger and val > profitable_cap and profit_need <= hook_cap + 0.01:
                    w *= 2.4
                elif net_p > c_price * 2.5 and val > c_price * 1.4:
                    cut = max(0.15, 0.55 - min(0.35, net_p / max(1.0, c_price * 15.0)))
                    w = max(1e-9, w * cut)
        weights.append(max(1e-9, w))

    # Hard Mathematical EV / RTP Cap over active non-zero weights (protecting mid-tier drops from ultra-rare jackpots)
    active_vals = [v for v, w in zip(vals, weights) if w > 0.0]
    active_min = min(active_vals) if active_vals else min_val
    if active_min >= target_ev:
        thr = active_min * 1.05
        weights = [0.0 if w <= 0.0 else (w if v <= thr else w * 1e-6) for w, v in zip(weights, vals)]
    else:
        total_w0 = sum(weights)
        ev0 = (sum(w * v for w, v in zip(weights, vals)) / total_w0) if total_w0 > 0 else 0.0
        if ev0 > target_ev:
            expos = [
                1.0
                if v <= target_ev
                else (
                    min(16.0, 2.8 + (v / max(0.25, c_price)) ** 0.45)
                    if v > c_price * 6.0
                    else min(2.6, max(0.8, (v / max(0.25, target_ev)) ** 0.55))
                )
                for v in vals
            ]

            def _ev_at(k_scale: float) -> tuple[float, list[float]]:
                ks = [
                    0.0 if w <= 0.0 else (w if v <= target_ev else max(1e-11, w * (k_scale ** ex)))
                    for w, v, ex in zip(weights, vals, expos)
                ]
                sw = sum(ks)
                return ((sum(x * v for x, v in zip(ks, vals)) / sw) if sw > 0 else active_min), ks

            lo, hi = 0.0, 1.0
            best_w = weights
            for _ in range(36):
                mid = 0.5 * (lo + hi)
                ev_m, w_m = _ev_at(mid)
                if ev_m <= target_ev:
                    lo = mid
                    best_w = w_m
                else:
                    hi = mid
            _, weights = _ev_at(lo)
            if lo <= 1e-9:
                weights = best_w

    return weights, bait_trigger


def _weighted_pick(items: list[Any], weights: list[float]) -> Any:
    tw = sum(w for w in weights if w > 0.0)
    if tw <= 0.0:
        return items[0]
    pick = (secrets.randbelow(1_000_000_000) / 1_000_000_000.0) * tw
    acc = 0.0
    last = items[-1]
    for it, w in zip(items, weights):
        if w <= 0.0:
            continue
        last = it
        acc += w
        if pick <= acc:
            return it
    return last


def _shuffle_crypto(seq: list[Any]) -> list[Any]:
    out = list(seq)
    for i in range(len(out) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def select_case_batch_with_economy(
    prizes: list[dict[str, Any]],
    case_price: float,
    qty: int,
    sys_cfg: dict[str, Any],
    u_row: Optional[dict[str, Any]] = None,
) -> tuple[list[dict[str, Any]], float, float]:
    """Selects a complete batch of `qty` (1..6) prizes strictly from drop-enabled items,
    governed solely by house margin: ~80% chance to trigger a margin-backed comeback drop
    when player is in deficit (~20% natural continued variance), followed by debt cooldown."""
    if not prizes:
        raise ValueError("Case has no prizes")
    playable = [p for p in prizes if not p.get("drop_disabled")]
    if not playable:
        playable = [min(prizes, key=lambda x: float(x.get("stars_value") or 0.0))]

    q = max(1, min(6, int(qty or 1)))
    c_price = max(0.25, float(case_price or 0.25))
    total_cost = round(c_price * q, 4)
    smart_on = bool(sys_cfg.get("smart_economy_flag", True))
    eff_margin = _effective_smart_margin_pct(sys_cfg)
    lucky_boost = max(-50.0, min(50.0, float(sys_cfg.get("lucky_win_boost_pct") or 0.0)))
    return_frac = (100.0 - eff_margin) / 100.0
    reserve = get_effective_economy_reserve(sys_cfg)
    min_res = max(0.0, float(sys_cfg.get("min_reserve_stars") or 250.0))
    max_ratio = max(0.10, min(0.95, float(sys_cfg.get("max_payout_ratio") or 0.40)))
    avail_headroom = max(0.0, (reserve + total_cost) - min_res)
    batch_strict_cap = max(total_cost * 1.5, avail_headroom * max_ratio)

    profitable_unit_cap = max(c_price * 1.02, c_price + 0.25)
    user_budget = max(0.0, float((u_row or {}).get("smart_user_budget_stars") or 0.0)) if u_row else 0.0
    saved_target = max(0.0, float((u_row or {}).get("smart_target_stars") or 0.0)) if u_row else 0.0
    debt = float((u_row or {}).get("bait_debt_stars") or 0.0) if u_row else 0.0
    net_p = float((u_row or {}).get("net_profit_stars") or 0.0) if u_row else 0.0

    # Automatic house-margin comeback allowance: up to (100 - margin)% of realized losses (capped at 80%)
    real_loss = max(0.0, -net_p) if u_row is not None else 0.0
    loss_hook_cap = (
        min(real_loss * return_frac * 0.90, real_loss * 0.80)
        if (u_row is not None and real_loss >= c_price * 0.25)
        else 0.0
    )
    hook_cap = max(user_budget, loss_hook_cap)
    if reserve < min_res:
        hook_cap = min(hook_cap, total_cost * 0.35)
    elif hook_cap > batch_strict_cap and hook_cap > user_budget:
        hook_cap = max(user_budget, batch_strict_cap)

    p_vals = [(p, max(0.0, float(p.get("stars_value") or 0.0))) for p in playable]
    sorted_pv = sorted(p_vals, key=lambda t: t[1])
    min_p, min_val = sorted_pv[0]

    # Automatic ~80% chance to grant a comeback within house margin when player is down; ~20% stays unlucky
    auto_bait_chance = max(45.0, min(88.0, 80.0 + lucky_boost * 0.16))
    eff_bait_chance = (
        auto_bait_chance
        if (
            smart_on
            and u_row is not None
            and debt <= 1.0
            and hook_cap >= max(0.5, total_cost * 0.12)
            and (real_loss >= c_price * 0.25 or user_budget >= total_cost * 0.25)
        )
        else 0.0
    )

    # 1) Single-opening (qty == 1)
    if q == 1:
        if smart_on and u_row is not None:
            big_prizes = [(p, v) for p, v in p_vals if v > profitable_unit_cap]
            max_hook_val = c_price + hook_cap
            affordable = [
                (p, v) for p, v in big_prizes
                if (v - c_price) <= hook_cap + 0.01
            ]
            unaffordable = sorted([(p, v) for p, v in big_prizes if (p, v) not in affordable], key=lambda t: t[1])

            if debt <= 1.0 and saved_target > 0.0 and (saved_target - c_price) <= hook_cap + 0.01:
                matching = [x for x in affordable if x[1] >= saved_target * 0.78]
                if matching:
                    matching.sort(key=lambda t: abs(t[1] - saved_target))
                    chosen_p, chosen_val = matching[0]
                    hook_cd = round(max(c_price * 2.5, (chosen_val - c_price) * (1.25 + eff_margin / 50.0)), 2)
                    return [chosen_p], hook_cd, 0.0

            if debt <= 1.0 and eff_bait_chance > 0.0 and (secrets.randbelow(1000) / 10.0) < eff_bait_chance:
                if affordable:
                    high_band = [x for x in affordable if (x[1] - c_price) >= min(hook_cap * 0.35, c_price * 0.30)]
                    cand = high_band if high_band else affordable
                    pref_exp = 0.70 if lucky_boost < 0 else 1.15
                    cand_w = [
                        max(0.000001, float(p.get("weight") if p.get("weight") is not None else 10.0))
                        * ((max(0.25, v - c_price) / max(1.0, max_hook_val - c_price)) ** pref_exp)
                        for p, v in cand
                    ]
                    chosen_p, chosen_val = _weighted_pick(cand, cand_w)
                    max_case_val = max((v for _, v in big_prizes), default=0.0)
                    new_t = 0.0 if (saved_target <= 0.0 or chosen_val >= saved_target * 0.78 or saved_target > max_case_val * 1.35) else saved_target
                    hook_cd = round(max(c_price * 2.5, (chosen_val - c_price) * (1.25 + eff_margin / 50.0)), 2)
                    return [chosen_p], hook_cd, new_t
                elif unaffordable and saved_target <= 0.0 and hook_cap >= min(c_price * 0.5, 5.0):
                    near_t = [t for t in unaffordable if t[1] <= max(user_budget + c_price, c_price * 8.0)]
                    if near_t:
                        saved_target = round(near_t[0][1], 4)

        sc_single = dict(sys_cfg)
        sc_single["_batch_qty"] = 1
        sc_single["_batch_big_hits"] = 0
        weights, bait_trigger = _compute_case_weights(playable, c_price, sc_single, u_row, apply_bait=False)
        chosen = _weighted_pick(playable, weights) if sum(weights) > 0.0 else min_p
        chosen_val = float(chosen.get("stars_value") or 0.0)
        profit_taken = max(0.0, chosen_val - c_price)
        next_t = 0.0 if (saved_target > 0.0 and chosen_val > profitable_unit_cap and chosen_val >= saved_target * 0.78) else saved_target
        bait_excess = round(max(c_price * 2.0, profit_taken * (1.25 + eff_margin / 50.0)), 2) if (chosen_val > profitable_unit_cap and (bait_trigger or profit_taken > user_budget + 0.01)) else 0.0
        return [chosen], bait_excess, next_t

    # 2) Multi-opening (qty == 2..6): ONE combined batch opening
    max_hook_total = total_cost + hook_cap
    max_single_hook_val = max(
        c_price + hook_cap,
        min(max_hook_total, total_cost * 2.4),
    )

    hook_fired = bool(
        smart_on
        and u_row is not None
        and debt <= 1.0
        and hook_cap >= max(0.5, total_cost * 0.12)
        and eff_bait_chance > 0.0
        and (secrets.randbelow(1000) / 10.0) < eff_bait_chance
    )

    if hook_fired:
        allowed_pv = [(p, v) for p, v in sorted_pv if v <= max_single_hook_val + 0.01]
        if not allowed_pv:
            allowed_pv = [sorted_pv[0]]
        good_pv = [(p, v) for p, v in allowed_pv if v >= c_price]
        mid_pv = [(p, v) for p, v in allowed_pv if v > min_val * 1.05]
        low_pv = [(p, v) for p, v in allowed_pv if v <= profitable_unit_cap] or allowed_pv[:1]

        min_win_sum = max(total_cost * 1.10, total_cost + max(0.5, c_price * 0.35))
        max_win_sum = max(min_win_sum, min(max_hook_total + c_price * 0.25, total_cost * 1.75))
        frac = 0.25 + (secrets.randbelow(550) / 1000.0)
        target_sum = min_win_sum + (max_win_sum - min_win_sum) * frac

        candidates: list[tuple[float, list[dict[str, Any]], float]] = []
        target_good_slots = min(q, max(2, min(4, 1 + q // 2))) if len(good_pv) > 0 else 0

        for _ in range(42):
            pick_items: list[dict[str, Any]] = []
            pick_vals: list[float] = []
            # Pick 2..target_good_slots good/mid items first so win is distributed across multiple drops
            n_good = min(q, max(2, 1 + secrets.randbelow(max(1, target_good_slots)))) if good_pv else 0
            for _g in range(n_good):
                pool_g = good_pv if good_pv else (mid_pv or allowed_pv)
                rem_after = q - len(pick_items) - 1
                room = max_win_sum - sum(pick_vals) - rem_after * min_val
                fit_g = [(p, v) for p, v in pool_g if v <= max(min_val, room)]
                src_g = fit_g if fit_g else (mid_pv or low_pv)
                gw = [max(0.000001, float(p.get("weight") if p.get("weight") is not None else 10.0)) ** 0.5 for p, _ in src_g]
                cp, cv = _weighted_pick(src_g, gw)
                pick_items.append(cp)
                pick_vals.append(cv)

            # Fill remaining slots cleanly aiming near target_sum
            while len(pick_items) < q:
                rem_slots = q - len(pick_items)
                cur_s = sum(pick_vals)
                need_each = (target_sum - cur_s) / max(1, rem_slots)
                max_slot = max(min_val, max_win_sum - cur_s - (rem_slots - 1) * min_val)
                feas = [(p, v) for p, v in allowed_pv if v <= max_slot + 0.01]
                if not feas:
                    feas = [allowed_pv[0]]
                fw = [1.0 / (1.0 + abs(v - need_each) / max(1.0, c_price * 0.5)) for _, v in feas]
                cp, cv = _weighted_pick(feas, fw)
                pick_items.append(cp)
                pick_vals.append(cv)

            s_tot = sum(pick_vals)
            good_cnt = sum(1 for v in pick_vals if v > min_val * 1.08)
            in_profit = s_tot >= total_cost * 1.05
            within_cap = s_tot <= max_hook_total + c_price * 0.40
            score = abs(s_tot - target_sum)
            if not in_profit:
                score += 10000.0 + (total_cost * 1.05 - s_tot) * 50.0
            if not within_cap:
                score += 5000.0 + (s_tot - max_hook_total) * 20.0
            if good_cnt < 2 and len(mid_pv) > 0:
                score += 400.0
            candidates.append((score, pick_items, s_tot))

        candidates.sort(key=lambda t: t[0])
        valid = [c for c in candidates if c[2] >= total_cost * 1.05 and c[2] <= max_hook_total + c_price * 0.45]
        if not valid:
            valid = [c for c in candidates if c[2] >= total_cost * 1.02]
        if valid:
            top_pool = valid[:min(4, len(valid))]
            chosen_tuple = top_pool[secrets.randbelow(len(top_pool))]
            batch_items = _shuffle_crypto(chosen_tuple[1])
            actual_sum = chosen_tuple[2]
            hook_cd = round(max(total_cost * 1.15, max(0.0, actual_sum - total_cost) * (1.25 + eff_margin / 50.0)), 2)
            return batch_items, hook_cd, 0.0

    # 3) Normal non-hook multi-open: simulate combined batch under target_rtp
    base_rtp = max(0.28, min(0.90, 1.0 - eff_margin / 100.0))
    if smart_on:
        base_rtp = max(0.30, base_rtp * 0.88)
    if smart_on and u_row is not None:
        if debt > 1.0:
            base_rtp *= 0.68
        elif net_p > total_cost:
            base_rtp *= max(0.55, 0.85 - min(0.30, (net_p / max(1.0, total_cost * 5.0)) * 0.30))
    if reserve < min_res:
        base_rtp = min(base_rtp, 0.62)

    target_batch_ev = total_cost * base_rtp
    batch_allow_profit = max(user_budget, total_cost * 0.15 if debt <= 1.0 else 0.0)
    sc_norm = dict(sys_cfg)
    sc_norm["_batch_qty"] = q
    sc_norm["_batch_big_hits"] = 0
    sc_norm["_batch_budget_allow"] = batch_allow_profit
    norm_w, _ = _compute_case_weights(playable, c_price, sc_norm, u_row, apply_bait=False)
    if sum(norm_w) <= 0.0:
        return [min_p] * q, 0.0, saved_target

    max_norm_sum = total_cost + user_budget if smart_on and u_row is not None else total_cost * 1.8
    if debt > 1.0 or net_p > total_cost * 0.5:
        max_norm_sum = min(max_norm_sum, total_cost * 0.96)
    elif max_norm_sum < min_val * q:
        max_norm_sum = min_val * q

    best_batch: list[dict[str, Any]] = []
    best_sum = 0.0
    best_dist = 1e18
    for _try in range(14):
        cand_list: list[dict[str, Any]] = []
        running = 0.0
        for slot_i in range(q):
            rem_after = q - slot_i - 1
            room = max(min_val, max_norm_sum - running - rem_after * min_val)
            slot_w = [
                w if float(p.get("stars_value") or 0.0) <= room + 0.01 else 0.0
                for p, w in zip(playable, norm_w)
            ]
            if running > target_batch_ev * 0.85:
                slot_w = [
                    (w * 0.15 if float(p.get("stars_value") or 0.0) > profitable_unit_cap else w)
                    for p, w in zip(playable, slot_w)
                ]
            cp = _weighted_pick(playable, slot_w) if sum(slot_w) > 0.0 else min_p
            cand_list.append(cp)
            running += float(cp.get("stars_value") or 0.0)

        if running <= max_norm_sum + 0.01:
            d = abs(running - target_batch_ev)
            if not best_batch or d < best_dist:
                best_batch = cand_list
                best_sum = running
                best_dist = d
            if running <= total_cost * 0.98 and (secrets.randbelow(100) < 60):
                best_batch = cand_list
                best_sum = running
                break

    if not best_batch:
        best_batch = [min_p] * q
        best_sum = min_val * q

    best_batch = _shuffle_crypto(best_batch)
    bait_ex = (
        round(max(total_cost * 1.25, (best_sum - total_cost) * (1.25 + eff_margin / 50.0)), 2)
        if best_sum > total_cost * 1.05
        else 0.0
    )
    next_t = 0.0 if (saved_target > 0.0 and any(float(p.get("stars_value") or 0.0) >= saved_target * 0.78 for p in best_batch)) else saved_target
    return best_batch, bait_ex, next_t


def select_case_prize_with_economy(
    prizes: list[dict[str, Any]],
    case_price: float,
    sys_cfg: dict[str, Any],
    u_row: Optional[dict[str, Any]] = None,
) -> tuple[dict[str, Any], float, float, float]:
    """Single-drop wrapper around select_case_batch_with_economy."""
    c_price = max(0.25, float(case_price or 0.25))
    smart_on = bool(sys_cfg.get("smart_economy_flag", True))
    return_frac = (100.0 - _effective_smart_margin_pct(sys_cfg)) / 100.0
    chosen_list, bait_ex, next_t = select_case_batch_with_economy(prizes, c_price, 1, sys_cfg, u_row)
    chosen = chosen_list[0]
    chosen_val = float(chosen.get("stars_value") or 0.0)
    b_spent = round(max(0.0, chosen_val - c_price * return_frac), 4) if smart_on else 0.0
    return chosen, bait_ex, next_t, b_spent


def grant_premium_days(cur, uid: int, days: int) -> None:
    cur.execute("SELECT vip_flag, premium_until_ms FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
    u = cur.fetchone()
    if not u:
        return
    if days < 0:
        cur.execute("UPDATE carbonup_profiles SET vip_flag=TRUE, premium_until_ms=%s WHERE rec_uid=%s", (PREM_LIFETIME_MS, uid))
        return
    cur_until = int(u.get("premium_until_ms") or 0)
    if u.get("vip_flag") and (cur_until <= 0 or cur_until >= 9_000_000_000_000):
        return
    base = max(now_ms(), cur_until)
    new_until = base + int(days) * 86_400_000
    cur.execute("UPDATE carbonup_profiles SET vip_flag=TRUE, premium_until_ms=%s WHERE rec_uid=%s", (new_until, uid))


def credit_referrer_commission(cur, buyer_uid: int, stars_equiv: float, source_label: str, rub_amount: float = 0.0) -> None:
    if stars_equiv <= 0:
        return
    cur.execute("SELECT referred_by_uid, entry_tag, ref_reg_bonus_paid FROM carbonup_profiles WHERE rec_uid=%s", (buyer_uid,))
    row = cur.fetchone()
    if not row or not row.get("referred_by_uid"):
        return
    ref_uid = int(row["referred_by_uid"])
    sc = get_sys_config(cur)
    comm_pct = max(0.0, min(100.0, float(sc.get("referral_commission_pct") if sc.get("referral_commission_pct") is not None else 15.0)))
    spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
    est_rub = float(rub_amount or 0.0) if float(rub_amount or 0.0) > 0 else rub_from_stars(stars_equiv, spr)
    ts = now_ms()

    comm_bonus = floor_quarter(stars_equiv * (comm_pct / 100.0)) if comm_pct > 0 else 0.0
    reg_bonus = 0.0
    if not bool(row.get("ref_reg_bonus_paid")) and est_rub >= 10.0:
        reg_bonus = floor_quarter(stars_from_rub(5.0, spr))
        cur.execute("UPDATE carbonup_profiles SET ref_reg_bonus_paid=TRUE WHERE rec_uid=%s", (buyer_uid,))

    total_bonus = floor_quarter(comm_bonus + reg_bonus)
    if total_bonus <= 0:
        return
    cur.execute(
        "UPDATE carbonup_profiles SET stars_balance=stars_balance+%s, wager_locked_stars=wager_locked_stars+%s, referral_earned_stars=referral_earned_stars+%s WHERE rec_uid=%s",
        (total_bonus, total_bonus, total_bonus, ref_uid),
    )
    if comm_bonus > 0:
        pct_lbl = f"{comm_pct:g}"
        cur.execute(
            """INSERT INTO carbonup_referral_ledger (referrer_uid, referred_uid, event_type, stars_earned, note, created_at)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (ref_uid, buyer_uid, "COMMISSION", comm_bonus, f"{pct_lbl}% от {source_label} (@{row['entry_tag']})", ts),
        )
    if reg_bonus > 0:
        cur.execute(
            """INSERT INTO carbonup_referral_ledger (referrer_uid, referred_uid, event_type, stars_earned, note, created_at)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (ref_uid, buyer_uid, "REG_TOPUP_BONUS", reg_bonus, f"Бонус 5 ₽ за пополнение ≥10 ₽ (@{row['entry_tag']})", ts),
        )
    apply_economy_inflow(cur, float(total_bonus), "REFERRAL", ref_uid, f"Реф. выплата от @{row['entry_tag']}")


def fulfill_order_item(
    cur,
    uid: int,
    item_kind: str,
    plan_days: int,
    bg_id: int,
    credited_stars: float,
    source_label: str,
    rub_equiv_for_ref: float = 0.0,
) -> str:
    sys_cfg = get_sys_config(cur)
    spr = max(0.0001, float(sys_cfg.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
    if item_kind == "STARS":
        amt = max(0.25, floor_quarter(credited_stars or 0.0))
        est_rub = float(rub_equiv_for_ref or rub_from_stars(amt, spr))
        cur.execute(
            "UPDATE carbonup_profiles SET stars_balance=stars_balance+%s, wager_locked_stars=wager_locked_stars+%s WHERE rec_uid=%s",
            (amt, amt, uid),
        )
        track_user_daily_activity_stat(cur, uid, topup_rub=est_rub)
        apply_economy_inflow(cur, amt, "TOPUP", uid, source_label)
        cache_del("real_cashflow_stars")
        credit_referrer_commission(cur, uid, amt, source_label, est_rub)
        return f"+{fmt_stars(amt)} ⭐ зачислено на баланс!"
    days = -1 if plan_days < 0 else (30 if plan_days >= 30 else 10)
    grant_premium_days(cur, uid, days)
    est_rub = float(rub_equiv_for_ref or (DEFAULT_30D_RUB if days >= 30 else DEFAULT_10D_RUB))
    est_stars = stars_from_rub(est_rub, spr)
    track_user_daily_activity_stat(cur, uid, topup_rub=est_rub)
    apply_economy_inflow(cur, float(est_stars), "TOPUP_PREM", uid, source_label)
    cache_del("real_cashflow_stars")
    credit_referrer_commission(cur, uid, float(est_stars), source_label, est_rub)
    return "Premium Навсегда активирован!" if days < 0 else f"Premium на {days} дн. активирован!"


def get_session_user(request: web.Request, cur) -> Optional[dict[str, Any]]:
    tok = ""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        tok = auth[7:].strip()
    if not tok:
        tok = request.query.get("t", "").strip()
    if not tok:
        tok = request.cookies.get("carbonup_ma_token", "").strip()
    if not tok:
        return None
    cur.execute(
        f"""SELECT {PROFILE_COLS_P}
        FROM carbonup_user_sessions s
        JOIN carbonup_profiles p ON p.rec_uid = s.user_id
        WHERE s.token_id=%s AND s.expires_at > %s""",
        (tok, now_ms()),
    )
    return cur.fetchone()


def issue_session(cur, uid: int) -> str:
    tok = secrets.token_urlsafe(32)
    ts = now_ms()
    cur.execute(
        "INSERT INTO carbonup_user_sessions (token_id, user_id, expires_at, created_at) VALUES (%s,%s,%s,%s)",
        (tok, uid, ts + MINIAPP_SESSION_TTL_SEC * 1000, ts),
    )
    return tok


def create_notice(cur, uid: int, title: str, body: str, kind: str = "INFO") -> None:
    cur.execute(
        "INSERT INTO carbonup_user_notices (user_id, title, body, kind, seen_flag, created_at) VALUES (%s,%s,%s,%s,FALSE,%s)",
        (uid, title, body, kind, now_ms()),
    )


def queue_login_alert(cur, tg_user_id: Optional[int], uid: int, device_info: str, ip_addr: str) -> None:
    if not tg_user_id:
        return
    cur.execute(
        "INSERT INTO carbonup_tg_login_alerts (tg_user_id, user_id, device_info, ip_addr, sent_flag, created_at) VALUES (%s,%s,%s,%s,FALSE,%s)",
        (int(tg_user_id), int(uid), device_info[:180], ip_addr[:64], now_ms()),
    )


# ==============================================================================
# 6. TELEGRAM BOT API & INTERACTIVE WORKERS
# ==============================================================================
async def tg_api(method: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    if not BOT_TOKEN or HTTP_SESSION is None:
        return {"ok": False, "description": "Bot or HTTP session not ready"}
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    try:
        async with HTTP_SESSION.post(url, json=payload or {}, timeout=aiohttp.ClientTimeout(total=20)) as r:
            return await r.json(content_type=None)
    except Exception as e:
        return {"ok": False, "description": str(e)}


def get_public_url() -> str:
    return (RUNTIME_PUBLIC_URL or ENV_PUBLIC_URL or "").strip().rstrip("/")


def _sync_save_public_url(url: str) -> None:
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO carbonup_bot_notify_state (k, v) VALUES ('runtime_public_url', %s) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
                    (url,),
                )
    except Exception:
        pass


def capture_public_url(request: web.Request) -> None:
    global RUNTIME_PUBLIC_URL
    if ENV_PUBLIC_URL:
        return
    host = (request.headers.get("X-Forwarded-Host") or request.host or "").split(",")[0].strip()
    if not host:
        return
    low = host.lower().split(":")[0]
    if low in ("localhost", "127.0.0.1", "0.0.0.0", ""):
        return
    proto = (request.headers.get("X-Forwarded-Proto") or request.scheme or "https").split(",")[0].strip().lower()
    if proto not in ("http", "https"):
        proto = "https"
    if proto == "http" and (".onrender.com" in low or ".railway.app" in low or ".fly.dev" in low):
        proto = "https"
    candidate = f"{proto}://{host}".rstrip("/")
    if candidate and candidate != RUNTIME_PUBLIC_URL:
        RUNTIME_PUBLIC_URL = candidate
        log.info("Auto-detected public URL: %s", RUNTIME_PUBLIC_URL)
        if DATABASE_URL and DB_POOL is not None:
            try:
                get_db_executor().submit(_sync_save_public_url, RUNTIME_PUBLIC_URL)
            except Exception:
                pass


async def sync_tg_avatar_for_user(uid: int, tg_uid: int, username: str = "") -> None:
    if not BOT_TOKEN or HTTP_SESSION is None or uid <= 0 or tg_uid <= 0:
        return
    ckey = f"tg_av_sync_{uid}"
    if cache_get(ckey) is not None:
        return
    cache_set(ckey, True, 900.0)
    try:
        res = await tg_api("getUserProfilePhotos", {"user_id": int(tg_uid), "limit": 1})
        photos = (res.get("result") or {}).get("photos") or []
        data_uri = ""
        if photos and isinstance(photos[0], list) and photos[0]:
            best = photos[0][-1]
            fid = str(best.get("file_id") or "")
            if fid:
                gf = await tg_api("getFile", {"file_id": fid})
                fpath = str((gf.get("result") or {}).get("file_path") or "")
                if fpath:
                    furl = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}"
                    async with HTTP_SESSION.get(furl, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status == 200:
                            raw = await r.read()
                            if 32 <= len(raw) <= 2_500_000:
                                ctype = "image/png" if fpath.lower().endswith(".png") else "image/jpeg"
                                data_uri = f"data:{ctype};base64,{base64.b64encode(raw).decode('ascii')}"
        clean_un = str(username or "").strip().lstrip("@")[:40]
        if data_uri or clean_un:
            def _save_av() -> None:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        if data_uri:
                            cur.execute(
                                "UPDATE carbonup_profiles SET avatar_b64=%s, has_avatar_flag=TRUE, tg_username=COALESCE(NULLIF(%s,''), tg_username) WHERE rec_uid=%s",
                                (data_uri, clean_un, uid),
                            )
                            AVATAR_CACHE.pop(uid, None)
                        elif clean_un:
                            cur.execute("UPDATE carbonup_profiles SET tg_username=%s WHERE rec_uid=%s", (clean_un, uid))
            await run_db(_save_av)
    except Exception:
        pass


def schedule_tg_avatar_sync(uid: Optional[int], tg_uid: Optional[int], username: str = "") -> None:
    if not uid or not tg_uid or not BOT_TOKEN or HTTP_SESSION is None:
        return
    try:
        asyncio.get_running_loop().create_task(sync_tg_avatar_for_user(int(uid), int(tg_uid), username))
    except Exception:
        pass


def bot_main_keyboard(linked_uid: Optional[int] = None) -> dict[str, Any]:
    rows: list[list[dict[str, Any]]] = []
    pub = get_public_url()
    if pub:
        rows.append([{"text": "Открыть URBAN GIFTS Mini App", "web_app": {"url": f"{pub}/"}}])
    rows.append([
        {"text": "Магазин ⭐", "callback_data": "menu_shop"},
        {"text": "Пополнение TON / GRAM", "callback_data": "menu_gram"},
    ])
    rows.append([
        {"text": "Вывод / Инвентарь", "callback_data": "menu_inv"},
        {"text": "Войти по коду", "callback_data": "menu_logincode"},
    ])
    if linked_uid:
        rows.append([{"text": "Отвязать аккаунт", "callback_data": "menu_unlink"}])
    return {"inline_keyboard": rows}


def _sync_log_bot_msg(tg_uid: int, direction: str, text: str, msg_type: str) -> None:
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO carbonup_bot_messages (tg_user_id, direction, text, msg_type, created_at) VALUES (%s,%s,%s,%s,%s)",
                    (int(tg_uid), direction, str(text)[:4000], msg_type, now_ms()),
                )
    except Exception:
        pass


def log_bot_msg(tg_uid: int, direction: str, text: str, msg_type: str = "text") -> None:
    if not DATABASE_URL:
        return
    try:
        get_db_executor().submit(_sync_log_bot_msg, tg_uid, direction, text, msg_type)
    except Exception:
        pass


async def tg_send_message(
    chat_id: int,
    text: str,
    reply_markup: Optional[dict[str, Any]] = None,
    parse_mode: str = "HTML",
    log_out: bool = True,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = await tg_api("sendMessage", payload)
    if not res.get("ok") and parse_mode and "parse entities" in str(res.get("description") or "").lower():
        payload.pop("parse_mode", None)
        res = await tg_api("sendMessage", payload)
    if res.get("ok") and log_out:
        log_bot_msg(chat_id, "OUT", text, "text")
    return res


async def tg_create_stars_invoice_link(title: str, description: str, payload_str: str, amount_xtr: int) -> str:
    res = await tg_api("createInvoiceLink", {
        "title": title[:32],
        "description": description[:255],
        "payload": payload_str[:128],
        "provider_token": "",
        "currency": "XTR",
        "prices": [{"label": title[:32], "amount": max(1, int(amount_xtr))}],
    })
    if res.get("ok") and res.get("result"):
        return str(res["result"])
    raise RuntimeError(str(res.get("description") or "Telegram createInvoiceLink error"))


async def tg_send_stars_invoice(chat_id: int, title: str, description: str, payload_str: str, amount_xtr: int) -> dict[str, Any]:
    res = await tg_api("sendInvoice", {
        "chat_id": chat_id,
        "title": title[:32],
        "description": description[:255],
        "payload": payload_str[:128],
        "provider_token": "",
        "currency": "XTR",
        "prices": [{"label": title[:32], "amount": max(1, int(amount_xtr))}],
    })
    if res.get("ok"):
        log_bot_msg(chat_id, "OUT", f"[Счёт Stars] {title} ({amount_xtr} XTR)", "invoice")
    return res


async def upsert_bot_user(tg_user: dict[str, Any]) -> Optional[int]:
    if not DATABASE_URL or not tg_user.get("id"):
        return None
    tg_id = int(tg_user["id"])
    uname = str(tg_user.get("username") or "").strip()
    fn = str(tg_user.get("first_name") or "").strip()
    ln = str(tg_user.get("last_name") or "").strip()
    ts = now_ms()

    def _work() -> Optional[int]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT rec_uid FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                p = cur.fetchone()
                linked_uid = int(p["rec_uid"]) if p else None
                cur.execute(
                    """INSERT INTO carbonup_bot_users (tg_user_id, username, first_name, last_name, linked_uid, first_seen_at, last_seen_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (tg_user_id) DO UPDATE SET
                        username=EXCLUDED.username,
                        first_name=EXCLUDED.first_name,
                        last_name=EXCLUDED.last_name,
                        linked_uid=COALESCE(EXCLUDED.linked_uid, carbonup_bot_users.linked_uid),
                        last_seen_at=EXCLUDED.last_seen_at""",
                    (tg_id, uname, fn, ln, linked_uid, ts, ts),
                )
                if linked_uid:
                    cur.execute(
                        """UPDATE carbonup_profiles
                        SET tg_last_seen_at=%s,
                            tg_first_seen_at=CASE WHEN COALESCE(tg_first_seen_at,0)<=0 THEN %s ELSE tg_first_seen_at END,
                            tg_username=COALESCE(NULLIF(%s,''), tg_username)
                        WHERE rec_uid=%s""",
                        (ts, ts, uname[:40], linked_uid),
                    )
                return linked_uid

    linked_uid = await run_db(_work)
    if linked_uid:
        schedule_tg_avatar_sync(linked_uid, tg_id, uname)
    return linked_uid


async def handle_tg_update(upd: dict[str, Any]) -> None:
    # 1. Stars pre_checkout_query
    if "pre_checkout_query" in upd:
        pcq = upd["pre_checkout_query"]
        pid = pcq.get("id")
        pl = str(pcq.get("invoice_payload") or "")
        ok = False
        err_msg = "Заказ не найден или уже оплачен"
        if (pl.startswith("carbonup_stars_") or pl.startswith("ug_stars_")) and DATABASE_URL:
            pcode = pl.split("_stars_", 1)[1]

            def _check_pcq() -> bool:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT id, status FROM carbonup_stars_orders WHERE pay_code=%s", (pcode,))
                        ord_r = cur.fetchone()
                        return bool(ord_r and ord_r["status"] == "PENDING")

            ok = await run_db(_check_pcq)
        await tg_api("answerPreCheckoutQuery", {"pre_checkout_query_id": pid, "ok": ok, **({} if ok else {"error_message": err_msg})})
        return

    # 2. Callback query
    if "callback_query" in upd:
        cb = upd["callback_query"]
        cb_id = cb.get("id")
        from_u = cb.get("from") or {}
        tg_id = int(from_u.get("id") or 0)
        chat_id = int((cb.get("message") or {}).get("chat", {}).get("id") or tg_id)
        data = str(cb.get("data") or "")
        linked_uid = await upsert_bot_user(from_u)
        if tg_id and data:
            log_bot_msg(tg_id, "IN", f"[Кнопка] {data}", "callback")
        await tg_api("answerCallbackQuery", {"callback_query_id": cb_id})

        if data == "menu_shop":
            await cmd_shop(chat_id, tg_id)
        elif data == "menu_gram":
            await cmd_gram(chat_id, tg_id)
        elif data == "menu_inv":
            await cmd_inventory(chat_id, tg_id)
        elif data == "menu_logincode":
            def _mark_await_code() -> None:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "INSERT INTO carbonup_bot_notify_state (k, v) VALUES (%s, %s) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
                            (f"await_login_code_{tg_id}", str(now_ms())),
                        )
            await run_db(_mark_await_code)
            await tg_send_message(chat_id, "Отправьте в этот чат код входа из окна авторизации (4–8 символов):")
        elif data == "menu_unlink":
            if linked_uid:
                def _do_unlink() -> None:
                    with db_conn() as conn:
                        with conn.cursor() as cur:
                            cur.execute("UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s", (linked_uid,))
                            cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE tg_user_id=%s", (tg_id,))
                await run_db(_do_unlink)
                await tg_send_message(chat_id, "Аккаунт отвязан от вашего Telegram.", bot_main_keyboard(None))
            else:
                await tg_send_message(chat_id, "К вашему Telegram пока не привязан аккаунт.", bot_main_keyboard(None))
        elif data.startswith("tgauth_ok_"):
            req_code = data[len("tgauth_ok_"):]
            uname_cb = str(from_u.get("username") or "").strip().lstrip("@")[:40]

            def _confirm_tgauth() -> tuple[str, Optional[int]]:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT * FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
                        ar = cur.fetchone()
                        if not ar or ar["status"] != "PENDING" or int(ar["expires_at"]) < now_ms():
                            return "EXPIRED", None
                        if ar["action_kind"] == "LINK":
                            uid = int(ar["user_id"])
                            ts_tg = now_ms()
                            cur.execute(
                                """UPDATE carbonup_profiles
                                SET tg_user_id=%s,
                                    tg_username=COALESCE(NULLIF(%s,''), tg_username),
                                    tg_last_seen_at=%s,
                                    tg_first_seen_at=CASE WHEN COALESCE(tg_first_seen_at,0)<=0 THEN %s ELSE tg_first_seen_at END
                                WHERE rec_uid=%s""",
                                (tg_id, uname_cb, ts_tg, ts_tg, uid),
                            )
                            cur.execute("UPDATE carbonup_bot_users SET linked_uid=%s WHERE tg_user_id=%s", (uid, tg_id))
                            cur.execute("UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', tg_user_id=%s WHERE req_code=%s", (tg_id, req_code))
                            return "LINKED", uid
                        uid = int(ar["user_id"] or 0)
                        if not uid:
                            cur.execute("SELECT rec_uid FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                            pr = cur.fetchone()
                            if not pr:
                                return "NO_ACCOUNT", None
                            uid = int(pr["rec_uid"])
                        ts_tg = now_ms()
                        cur.execute(
                            """UPDATE carbonup_profiles
                            SET tg_username=COALESCE(NULLIF(%s,''), tg_username),
                                tg_last_seen_at=%s,
                                tg_first_seen_at=CASE WHEN COALESCE(tg_first_seen_at,0)<=0 THEN %s ELSE tg_first_seen_at END
                            WHERE rec_uid=%s""",
                            (uname_cb, ts_tg, ts_tg, uid),
                        )
                        cur.execute("UPDATE carbonup_bot_users SET linked_uid=%s WHERE tg_user_id=%s", (uid, tg_id))
                        tok = issue_session(cur, uid)
                        cur.execute("UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', user_id=%s, tg_user_id=%s, session_token=%s WHERE req_code=%s", (uid, tg_id, tok, req_code))
                        return "LOGGED_IN", uid

            st_res, st_uid = await run_db(_confirm_tgauth)
            if st_uid:
                schedule_tg_avatar_sync(st_uid, tg_id, uname_cb)
            if st_res == "EXPIRED":
                await tg_send_message(chat_id, "Запрос авторизации истёк или уже обработан.")
            elif st_res == "LINKED":
                await tg_send_message(chat_id, "Аккаунт успешно привязан к вашему Telegram!", bot_main_keyboard(st_uid))
            elif st_res == "NO_ACCOUNT":
                await tg_send_message(chat_id, "Аккаунт с этим Telegram не найден. Откройте Mini App для быстрой регистрации.")
            else:
                await tg_send_message(chat_id, "Вход подтверждён! Возвращайтесь в приложение.", bot_main_keyboard(st_uid))
        elif data.startswith("tgauth_no_"):
            req_code = data[len("tgauth_no_"):]

            def _reject_tgauth() -> None:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE carbonup_tg_auth_requests SET status='REJECTED' WHERE req_code=%s", (req_code,))

            await run_db(_reject_tgauth)
            await tg_send_message(chat_id, "Запрос входа отклонён.")
        elif data.startswith("buy_stars_"):
            parts = data.split("_")
            pack = parts[2] if len(parts) > 2 else "stars100"
            if not linked_uid:
                await tg_send_message(chat_id, "Сначала откройте Mini App или привяжите аккаунт, чтобы покупка зачислилась на ваш баланс.", bot_main_keyboard(None))
                return

            def _create_stars_pack() -> tuple[bool, str, str, int]:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        sc = get_sys_config(cur)
                        if sc.get("pay_stars_disabled_tg"):
                            return False, "", "", 0
                        spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
                        packs = {
                            "xtr50": ("STARS", 0, 50, stars_from_xtr(50, spx), f"{stars_from_xtr(50, spx)} ⭐ URBAN GIFTS"),
                            "xtr150": ("STARS", 0, 150, stars_from_xtr(150, spx), f"{stars_from_xtr(150, spx)} ⭐ URBAN GIFTS"),
                            "xtr500": ("STARS", 0, 500, stars_from_xtr(500, spx), f"{stars_from_xtr(500, spx)} ⭐ URBAN GIFTS"),
                            "prem10": ("PREMIUM", 10, int(sc.get("stars_10d_price") or DEFAULT_10D_STARS), 0, "URBAN GIFTS Premium 10 дн."),
                            "prem30": ("PREMIUM", 30, int(sc.get("stars_30d_price") or DEFAULT_30D_STARS), 0, "URBAN GIFTS Premium 30 дн."),
                        }
                        kind, pdays, xtr_amt, cred, title = packs.get(pack, packs["xtr50"])
                        pcode = gen_pay_code()
                        cur.execute(
                            """INSERT INTO carbonup_stars_orders
                            (user_id, pay_code, item_kind, plan_days, stars_amount, credited_stars, status, created_at)
                            VALUES (%s,%s,%s,%s,%s,%s,'PENDING',%s)""",
                            (linked_uid, pcode, kind, pdays, xtr_amt, float(cred), now_ms()),
                        )
                        return True, pcode, title, xtr_amt

            ok_pack, pcode, title, xtr_amt = await run_db(_create_stars_pack)
            if not ok_pack:
                await tg_send_message(chat_id, "Оплата Звёздами временно отключена администратором.")
                return
            await tg_send_stars_invoice(chat_id, title, f"Оплата заказа {pcode}", f"ug_stars_{pcode}", xtr_amt)
        elif data.startswith("gram_check_"):
            cid = int(data[len("gram_check_"):] or 0)
            ok, msg_txt = await verify_gram_order_id(cid)
            await tg_send_message(chat_id, msg_txt, bot_main_keyboard(linked_uid))
        return

    # 3. Messages & Successful Payment
    msg = upd.get("message")
    if not msg:
        return
    chat_id = int((msg.get("chat") or {}).get("id") or 0)
    from_u = msg.get("from") or {}
    tg_id = int(from_u.get("id") or 0)
    linked_uid = await upsert_bot_user(from_u)

    if "successful_payment" in msg:
        sp = msg["successful_payment"]
        pl = str(sp.get("invoice_payload") or "")
        charge_id = str(sp.get("telegram_payment_charge_id") or "")
        log_bot_msg(tg_id, "IN", f"[Оплата Telegram Stars] {sp.get('total_amount') or 0} XTR ({pl})", "payment")
        if (pl.startswith("carbonup_stars_") or pl.startswith("ug_stars_")) and DATABASE_URL:
            pcode = pl.split("_stars_", 1)[1]

            def _fulfill_stars() -> str:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT * FROM carbonup_stars_orders WHERE pay_code=%s FOR UPDATE", (pcode,))
                        ord_r = cur.fetchone()
                        if ord_r and ord_r["status"] == "PENDING":
                            cur.execute(
                                "UPDATE carbonup_stars_orders SET status='PAID', tg_charge_id=%s, tg_payer_id=%s, paid_at=%s WHERE id=%s",
                                (charge_id, tg_id, now_ms(), ord_r["id"]),
                            )
                            return fulfill_order_item(
                                cur,
                                int(ord_r["user_id"]),
                                ord_r["item_kind"],
                                int(ord_r["plan_days"] or 0),
                                int(ord_r["bg_id"] or 0),
                                float(ord_r["credited_stars"] or 0.0),
                                "Telegram Stars",
                            )
                        return ""

            note_txt = await run_db(_fulfill_stars)
            if note_txt:
                await tg_send_message(chat_id, f"Оплата {pcode} успешна! {note_txt}", bot_main_keyboard(linked_uid))
        return

    text = str(msg.get("text") or "").strip()
    if text:
        log_bot_msg(tg_id, "IN", text, "text")
    elif tg_id:
        cap = str(msg.get("caption") or "").strip()
        m_kind = "media"
        m_lbl = "[Сообщение]"
        if msg.get("photo"):
            m_kind, m_lbl = "photo", "[Фото]"
        elif msg.get("sticker"):
            em = str((msg["sticker"] or {}).get("emoji") or "")
            m_kind, m_lbl = "sticker", f"[Стикер {em}]".strip()
        elif msg.get("voice"):
            m_kind, m_lbl = "voice", "[Голосовое сообщение]"
        elif msg.get("video_note"):
            m_kind, m_lbl = "video_note", "[Видеосообщение]"
        elif msg.get("video"):
            m_kind, m_lbl = "video", "[Видео]"
        elif msg.get("animation"):
            m_kind, m_lbl = "animation", "[GIF / Анимация]"
        elif msg.get("document"):
            fn_doc = str((msg["document"] or {}).get("file_name") or "").strip()
            m_kind, m_lbl = "document", f"[Файл {fn_doc}]".strip()
        elif msg.get("audio"):
            m_kind, m_lbl = "audio", "[Аудио]"
        elif msg.get("gift"):
            m_kind, m_lbl = "gift", "[Подарок Telegram]"
        elif msg.get("contact"):
            m_kind, m_lbl = "contact", "[Контакт]"
        elif msg.get("location"):
            m_kind, m_lbl = "location", "[Геолокация]"
        full_in = f"{m_lbl} {cap}".strip() if cap else m_lbl
        log_bot_msg(tg_id, "IN", full_in, m_kind)

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        param = parts[1].strip() if len(parts) > 1 else ""
        if param.startswith("tgauth_") or param.startswith("tglink_"):
            req_code = param.split("_", 1)[1]

            def _get_auth_req() -> Optional[dict[str, Any]]:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT action_kind, confirm_code, status, expires_at FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
                        return cur.fetchone()

            ar = await run_db(_get_auth_req)
            if not ar or ar["status"] != "PENDING" or int(ar["expires_at"]) < now_ms():
                await tg_send_message(chat_id, "Срок действия запроса истёк. Запросите новый код в приложении.", bot_main_keyboard(linked_uid))
                return
            action_label = "привязать этот Telegram к аккаунту" if ar["action_kind"] == "LINK" else "войти в свой аккаунт URBAN GIFTS"
            kb = {"inline_keyboard": [[
                {"text": "Подтвердить", "callback_data": f"tgauth_ok_{req_code}"},
                {"text": "Отклонить", "callback_data": f"tgauth_no_{req_code}"},
            ]]}
            await tg_send_message(chat_id, f"Подтвердите запрос: <b>{action_label}</b>\nКод: <code>{html_lib.escape(ar['confirm_code'])}</code>", kb)
            return
        if param.startswith("pay_"):
            pcode = param[len("pay_"):]

            def _get_pay_ord() -> Optional[dict[str, Any]]:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT status, stars_amount FROM carbonup_stars_orders WHERE pay_code=%s", (pcode,))
                        return cur.fetchone()

            ord_r = await run_db(_get_pay_ord)
            if ord_r and ord_r["status"] == "PENDING":
                await tg_send_stars_invoice(chat_id, f"Заказ {pcode}", "Пополнение / покупка в URBAN GIFTS", f"ug_stars_{pcode}", int(ord_r["stars_amount"]))
                return
        kb = bot_main_keyboard(linked_uid)
        await tg_send_message(
            chat_id,
            "<b>URBAN GIFTS</b> — кейсы, Telegram-подарки, мини-игры и звёзды.\n\n"
            "• Открывайте кейсы и выбивайте редкие NFT-подарки\n"
            "• Играйте в Ракетку, Мины, Орёл и Решку, Кости и Колесо\n"
            "• Выводите подарки, звёзды и TON / GRAM\n\n"
            "Нажмите кнопку ниже, чтобы запустить Mini App.",
            kb,
        )
        return

    if text.startswith("/shop"):
        await cmd_shop(chat_id, tg_id)
        return
    if text.startswith("/ton") or text.startswith("/gram"):
        await cmd_gram(chat_id, tg_id)
        return
    if text.startswith("/inventory") or text.startswith("/withdraw"):
        await cmd_inventory(chat_id, tg_id)
        return
    if text.startswith("/notify"):
        await cmd_notify(chat_id, tg_id)
        return
    if text.startswith("/link"):
        await tg_send_message(chat_id, "Чтобы привязать или авторизоваться, нажмите «Открыть URBAN GIFTS Mini App» → Настройки → Аккаунт.", bot_main_keyboard(linked_uid))
        return
    if text.startswith("/unlink"):
        if linked_uid:
            def _do_cmd_unlink() -> None:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s", (linked_uid,))
                        cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE tg_user_id=%s", (tg_id,))
            await run_db(_do_cmd_unlink)
            await tg_send_message(chat_id, "Аккаунт отвязан от Telegram.", bot_main_keyboard(None))
        else:
            await tg_send_message(chat_id, "Привязанный аккаунт не найден.", bot_main_keyboard(None))
        return

    # Check if user is entering a 2-code login confirmation code
    if text and len(text) <= 12 and DATABASE_URL:
        clean_code = re.sub(r"[^A-Za-z0-9]", "", text).upper()
        if len(clean_code) >= 4:
            def _check_code_login() -> tuple[str, Optional[int], str]:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT req_code FROM carbonup_tg_auth_requests WHERE UPPER(confirm_code)=%s AND status='PENDING' AND expires_at>%s ORDER BY created_at DESC LIMIT 1",
                            (clean_code, now_ms()),
                        )
                        ar = cur.fetchone()
                        if not ar:
                            return "NONE", None, ""
                        cur.execute("SELECT rec_uid, entry_tag FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                        pr = cur.fetchone()
                        if not pr:
                            return "NO_ACCOUNT", None, ""
                        uid = int(pr["rec_uid"])
                        tok = issue_session(cur, uid)
                        cur.execute(
                            "UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', user_id=%s, tg_user_id=%s, session_token=%s WHERE req_code=%s",
                            (uid, tg_id, tok, ar["req_code"]),
                        )
                        cur.execute("DELETE FROM carbonup_bot_notify_state WHERE k=%s", (f"await_login_code_{tg_id}",))
                        return "OK", uid, str(pr["entry_tag"])

            res_st, res_uid, res_tag = await run_db(_check_code_login)
            if res_st == "NO_ACCOUNT":
                await tg_send_message(chat_id, "К этому Telegram ещё не привязан аккаунт. Войдите в Mini App и привяжите Telegram в Настройках.")
                return
            if res_st == "OK":
                await tg_send_message(chat_id, f"Вход по коду <b>{clean_code}</b> выполнен для аккаунта <b>@{html_lib.escape(res_tag)}</b>!", bot_main_keyboard(res_uid))
                return


async def cmd_shop(chat_id: int, tg_id: int) -> None:
    def _load_sc() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                return get_sys_config(cur)

    sc = await run_db(_load_sc)
    spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
    kb = {"inline_keyboard": [
        [
            {"text": f"50 stars → {stars_from_xtr(50, spx)} ⭐", "callback_data": "buy_stars_xtr50"},
            {"text": f"150 stars → {stars_from_xtr(150, spx)} ⭐", "callback_data": "buy_stars_xtr150"},
        ],
        [
            {"text": f"500 stars → {stars_from_xtr(500, spx)} ⭐", "callback_data": "buy_stars_xtr500"},
        ],
        [
            {"text": f"Premium 10д ({int(sc.get('stars_10d_price') or 50)} stars)", "callback_data": "buy_stars_prem10"},
            {"text": f"Premium 30д ({int(sc.get('stars_30d_price') or 100)} stars)", "callback_data": "buy_stars_prem30"},
        ],
    ]}
    await tg_send_message(chat_id, "<b>Магазин URBAN GIFTS (Звёздами)</b>\nВыберите пакет для мгновенного зачисления:", kb)


async def cmd_gram(chat_id: int, tg_id: int) -> None:
    def _load() -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT rec_uid, stars_balance FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                return cur.fetchone(), get_sys_config(cur)

    p, sc = await run_db(_load)
    if not p:
        await tg_send_message(chat_id, "Сначала откройте Mini App, чтобы создать или привязать аккаунт.", bot_main_keyboard(None))
        return
    await tg_send_message(
        chat_id,
        f"<b>Пополнение через TON / GRAM</b>\n"
        f"Ваш баланс: <b>{fmt_stars(p['stars_balance'])} ⭐</b>\n"
        f"Создайте счёт в Mini App → Настройки → Календарь и Магазин (Tonkeeper, Telegram кошелёк или GRAM).",
        bot_main_keyboard(int(p["rec_uid"])),
    )


async def cmd_inventory(chat_id: int, tg_id: int) -> None:
    def _load() -> tuple[Optional[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT rec_uid, stars_balance FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                p = cur.fetchone()
                if not p:
                    return None, [], []
                uid = int(p["rec_uid"])
                cur.execute("SELECT title, prize_type, stars_value FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' ORDER BY created_at DESC LIMIT 12", (uid,))
                items = cur.fetchall()
                cur.execute("SELECT kind, gift_title, stars_amount, status FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 5", (uid,))
                wds = cur.fetchall()
                return p, items, wds

    p, items, wds = await run_db(_load)
    if not p:
        await tg_send_message(chat_id, "Привяжите аккаунт в Mini App, чтобы видеть инвентарь и выводы.", bot_main_keyboard(None))
        return
    uid = int(p["rec_uid"])
    lines = [f"<b>Ваш баланс:</b> {fmt_stars(p['stars_balance'])} ⭐", "", "<b>Предметы в инвентаре:</b>"]
    if not items:
        lines.append("— Пока пусто. Откройте кейсы в Mini App!")
    else:
        for it in items:
            lines.append(f"• {html_lib.escape(it['title'])} ({fmt_stars(it['stars_value'])} ⭐)")
    if wds:
        lines.extend(["", "<b>Последние заявки на вывод:</b>"])
        for w in wds:
            lbl = w["gift_title"] or f"{fmt_stars(w['stars_amount'])} ⭐"
            lines.append(f"• {html_lib.escape(lbl)} — <b>{html_lib.escape(status_ru(w['status']))}</b>")
    await tg_send_message(chat_id, "\n".join(lines), bot_main_keyboard(uid))


async def cmd_notify(chat_id: int, tg_id: int) -> None:
    def _load() -> Optional[dict[str, Any]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT rec_uid, notify_withdrawals_tg, notify_support_tg FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                return cur.fetchone()

    p = await run_db(_load)
    if not p:
        await tg_send_message(chat_id, "Аккаунт не привязан к Telegram.", bot_main_keyboard(None))
        return
    w_on = "Вкл" if p.get("notify_withdrawals_tg", True) else "Выкл"
    s_on = "Вкл" if p.get("notify_support_tg", True) else "Выкл"
    await tg_send_message(
        chat_id,
        f"<b>Уведомления в Telegram</b>\n• Заявки на вывод: <b>{w_on}</b>\n• Поддержка и жалобы: <b>{s_on}</b>\n\nНастроить переключатели можно в Mini App → Настройки → Приватность.",
        bot_main_keyboard(int(p["rec_uid"])),
    )


async def bot_poll_loop() -> None:
    offset = 0
    if not BOT_TOKEN:
        return
    await tg_api("deleteWebhook", {"drop_pending_updates": False})
    me = await tg_api("getMe", {})
    global BOT_ME_USERNAME
    if me.get("ok") and me.get("result", {}).get("username"):
        BOT_ME_USERNAME = str(me["result"]["username"])
    log.info("Telegram bot polling started (@%s)", BOT_ME_USERNAME or "unknown")
    while True:
        try:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
            async with HTTP_SESSION.post(
                url,
                json={"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query", "pre_checkout_query"]},
                timeout=aiohttp.ClientTimeout(total=35),
            ) as r:
                data = await r.json(content_type=None)
            if data.get("ok"):
                for upd in data.get("result") or []:
                    offset = max(offset, int(upd["update_id"]) + 1)
                    try:
                        await handle_tg_update(upd)
                    except Exception as e:
                        log.exception("Update handling error: %s", e)
            else:
                await asyncio.sleep(2.5)
        except asyncio.CancelledError:
            break
        except Exception as e:
            log.warning("Bot polling retry after error: %s", e)
            await asyncio.sleep(3.0)


async def login_alerts_loop() -> None:
    def _pop_alerts() -> list[dict[str, Any]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, tg_user_id, device_info, ip_addr FROM carbonup_tg_login_alerts WHERE sent_flag=FALSE ORDER BY created_at ASC LIMIT 10"
                )
                alerts = cur.fetchall()
                if alerts:
                    ids = [int(a["id"]) for a in alerts]
                    cur.execute("UPDATE carbonup_tg_login_alerts SET sent_flag=TRUE WHERE id = ANY(%s)", (ids,))
                return alerts

    while True:
        try:
            if DATABASE_URL and BOT_TOKEN and HTTP_SESSION is not None:
                alerts = await run_db(_pop_alerts)
                for a in alerts:
                    await tg_send_message(
                        int(a["tg_user_id"]),
                        f"<b>Вход в аккаунт URBAN GIFTS</b>\nУстройство: {html_lib.escape(a['device_info'] or 'Mini App')}\nIP: <code>{html_lib.escape(a['ip_addr'] or '-')}</code>",
                    )
        except asyncio.CancelledError:
            break
        except Exception:
            pass
        await asyncio.sleep(4.0)


# ==============================================================================
# 7. TON / GRAM BLOCKCHAIN VERIFICATION & CRYPTO FULFILLMENT
# ==============================================================================
async def verify_ton_payment_onchain(wallet_addr: str, expected_gram: float, comment_code: str, sandbox_mode: bool) -> Optional[str]:
    if sandbox_mode and DATABASE_URL:
        def _chk_sb() -> Optional[str]:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id FROM carbonup_ton_sandbox_txs WHERE comment_code=%s AND gram_amount>=%s LIMIT 1",
                        (comment_code, max(0.0, expected_gram - 0.005)),
                    )
                    r = cur.fetchone()
                    return f"sandbox_tx_{r['id']}" if r else None

        sb_hit = await run_db(_chk_sb)
        if sb_hit:
            return sb_hit
    if HTTP_SESSION is None or not wallet_addr:
        return None
    norm_w = normalize_ton_addr(wallet_addr)
    # 1) TonAPI v2 events
    try:
        u1 = f"https://tonapi.io/v2/accounts/{urllib.parse.quote(norm_w)}/events?limit=20"
        async with HTTP_SESSION.get(u1, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status == 200:
                js = await resp.json(content_type=None)
                for ev in js.get("events") or []:
                    for act in ev.get("actions") or []:
                        if act.get("type") in ("JettonTransfer", "TonTransfer"):
                            jt = act.get("JettonTransfer") or act.get("TonTransfer") or {}
                            com = str(jt.get("comment") or "").strip()
                            if com == comment_code:
                                return str(ev.get("event_id") or f"tonapi_{now_ms()}")
    except Exception:
        pass
    # 2) TonCenter v3
    try:
        u2 = f"https://toncenter.com/api/v3/transactions?account={urllib.parse.quote(norm_w)}&limit=20"
        async with HTTP_SESSION.get(u2, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status == 200:
                js = await resp.json(content_type=None)
                for tx in js.get("transactions") or []:
                    com = parse_ton_comment_v3(tx)
                    if com == comment_code:
                        return str(tx.get("hash") or f"tc_{now_ms()}")
    except Exception:
        pass
    return None


async def verify_gram_order_id(order_id: int) -> tuple[bool, str]:
    def _load_ord() -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM carbonup_crypto_orders WHERE id=%s", (order_id,))
                return cur.fetchone(), get_sys_config(cur)

    ord_r, sc = await run_db(_load_ord)
    if not ord_r:
        return False, "Счёт не найден"
    if ord_r["status"] == "PAID":
        return True, "Оплата уже подтверждена!"
    tx_hash = await verify_ton_payment_onchain(
        ord_r["wallet_addr"] or str(sc.get("ton_wallet_addr") or DEFAULT_ADMIN_WALLET),
        float(ord_r["gram_amount"] or 0.0),
        ord_r["comment_code"],
        bool(sc.get("payment_sandbox_flag")),
    )
    if not tx_hash:
        return False, "Транзакция пока не обнаружена в сети TON. Попробуйте через 15 секунд."

    def _commit_ord() -> tuple[bool, str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM carbonup_crypto_orders WHERE id=%s FOR UPDATE", (order_id,))
                ord_lock = cur.fetchone()
                if not ord_lock or ord_lock["status"] == "PAID":
                    return True, "Оплата подтверждена!"
                cur.execute(
                    "UPDATE carbonup_crypto_orders SET status='PAID', tx_hash=%s, paid_at=%s WHERE id=%s",
                    (tx_hash, now_ms(), order_id),
                )
                msg = fulfill_order_item(
                    cur,
                    int(ord_lock["user_id"]),
                    ord_lock["item_kind"],
                    int(ord_lock["plan_days"] or 0),
                    int(ord_lock["bg_id"] or 0),
                    float(ord_lock["credited_stars"] or 0.0),
                    "TON",
                    float(ord_lock["rub_amount"] or 0.0),
                )
                return True, msg

    return await run_db(_commit_ord)


# ==============================================================================
# 8. MINI APP & IN-APP ADMIN REST API HANDLERS
# ==============================================================================
def _require_auth(request: web.Request, cur) -> dict[str, Any]:
    u = get_session_user(request, cur)
    if not u:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Требуется авторизация"}), content_type="application/json")
    return u


def _require_admin_perm(u: dict[str, Any], perm_key: Optional[str] = None) -> None:
    role = str(u.get("rank_badge") or "USER").upper()
    if role == "ADMIN":
        return
    perms = parse_user_perms(u)
    if perm_key is None:
        if role == "MODERATOR" or any(bool(perms.get(k)) for k in ADMIN_HUB_PERM_KEYS):
            return
    elif perms.get(perm_key):
        return
    raise web.HTTPForbidden(text=json.dumps({"error": "Недостаточно прав"}), content_type="application/json")


def _active_ban_check(u: dict[str, Any]) -> None:
    if str(u.get("rank_badge") or "").upper() == "ADMIN":
        return
    until = u.get("ban_until_ms")
    if bool(u.get("ban_flag")) and (not until or int(until) > now_ms()):
        raise web.HTTPForbidden(text=json.dumps({"error": "Аккаунт заблокирован"}), content_type="application/json")


def _check_maintenance(cur, u: dict[str, Any]) -> None:
    sc = get_sys_config(cur)
    if sc.get("maint_flag") and not has_maintenance_bypass(u, sc):
        raise web.HTTPServiceUnavailable(
            text=json.dumps({"error": "Ведутся технические работы. Доступ временно ограничен."}),
            content_type="application/json",
        )


def _json_ok(data: dict[str, Any]) -> web.Response:
    return web.json_response(data)


def _json_err(msg: str, status: int = 400) -> web.Response:
    return web.json_response({"error": msg}, status=status)


def _schedule_tg_notify(tg_uid: Optional[int], text: str) -> None:
    if not tg_uid or not BOT_TOKEN or HTTP_SESSION is None or not text:
        return
    try:
        asyncio.get_running_loop().create_task(tg_send_message(int(tg_uid), text))
    except Exception:
        pass


async def api_bootstrap(request: web.Request) -> web.Response:
    body = safe_json_loads(await request.text(), {})
    init_data = str(body.get("initData") or "").strip()
    dev = body.get("device") if isinstance(body.get("device"), dict) else {}
    tg_info = verify_telegram_init_data(init_data)
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()

    def _work() -> tuple[web.Response, Optional[int], Optional[int], str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                sc = get_sys_config(cur)
                settings = serialize_settings(sc)
                sess_u = get_session_user(request, cur)
                tg_un_from_init = str((tg_info or {}).get("username") or "").strip().lstrip("@")[:40]
                if sess_u:
                    uid = int(sess_u["rec_uid"])
                    ts_now = now_ms()
                    cur.execute(
                        f"""UPDATE carbonup_profiles
                        SET online_flag=TRUE, last_seen_at=%s, last_login_at=%s,
                            last_ip=COALESCE(NULLIF(%s,''), last_ip),
                            device_model=COALESCE(NULLIF(%s,''), device_model),
                            device_os=COALESCE(NULLIF(%s,''), device_os),
                            tg_username=COALESCE(NULLIF(%s,''), tg_username)
                        WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                        (ts_now, ts_now, ip_addr[:64], str(dev.get("model") or ""), str(dev.get("os") or ""), tg_un_from_init, uid),
                    )
                    u_fresh = cur.fetchone()
                    tok = request.headers.get("Authorization", "").replace("Bearer ", "").strip() or request.cookies.get("carbonup_ma_token", "")
                    bundle = _build_user_bundle(cur, u_fresh)
                    bundle["authenticated"] = True
                    bundle["token"] = tok
                    sync_tg_id = int(u_fresh["tg_user_id"]) if u_fresh.get("tg_user_id") else None
                    sync_tg_un = str(u_fresh.get("tg_username") or tg_un_from_init or "")
                    return _json_ok(bundle), uid, sync_tg_id, sync_tg_un

                if tg_info and not sc.get("tg_auth_disabled_miniapp"):
                    tg_uid = int(tg_info["tg_user_id"])
                    cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE tg_user_id=%s", (tg_uid,))
                    u = cur.fetchone()
                    ts_now = now_ms()
                    if not u:
                        base_tag = re.sub(r"[^a-zA-Z0-9_]", "", tg_info.get("username") or "") or f"tg_{tg_uid}"
                        tag = base_tag[:24]
                        cur.execute("SELECT 1 FROM carbonup_profiles WHERE LOWER(entry_tag)=LOWER(%s)", (tag,))
                        if cur.fetchone():
                            tag = f"{tag[:18]}_{tg_uid % 10000}"
                        ref_by = None
                        sp = tg_info.get("start_param") or ""
                        if sp.startswith("ref_"):
                            rc = sp[4:].strip()
                            cur.execute("SELECT rec_uid FROM carbonup_profiles WHERE referral_code=%s", (rc,))
                            rr = cur.fetchone()
                            if rr:
                                ref_by = int(rr["rec_uid"])
                        claim_admin = (tag.lower() == "admin") and is_admin_claimable(cur)
                        ts = ts_now
                        cur.execute(
                            f"""INSERT INTO carbonup_profiles
                            (entry_tag, cipher_key, title_first, title_last, rank_badge, vip_flag, premium_until_ms, stars_balance, tg_user_id, tg_username, guard_code, referral_code, referred_by_uid, referred_at, device_model, device_os, last_ip, online_flag, last_seen_at, last_login_at, joined_stamp)
                            VALUES (%s,%s,%s,'',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE,%s,%s,%s) RETURNING {PROFILE_COLS}""",
                            (
                                tag, hash_password(secrets.token_urlsafe(18)),
                                (tg_info.get("first_name") or "Игрок")[:32],
                                "ADMIN" if claim_admin else "USER",
                                bool(claim_admin),
                                PREM_LIFETIME_MS if claim_admin else None,
                                2500.0 if claim_admin else 0.0,
                                tg_uid, tg_un_from_init, gen_guard_code(), gen_code_digits(7),
                                ref_by, ts if ref_by else None,
                                str(dev.get("model") or "Telegram"), str(dev.get("os") or "Mini App"),
                                ip_addr[:64], ts, ts, ts,
                            ),
                        )
                        u = cur.fetchone()
                        if claim_admin:
                            cache_del("admin_claimable")
                    else:
                        cur.execute(
                            f"""UPDATE carbonup_profiles
                            SET online_flag=TRUE, last_seen_at=%s, last_login_at=%s,
                                last_ip=COALESCE(NULLIF(%s,''), last_ip),
                                device_model=COALESCE(NULLIF(%s,''), device_model),
                                device_os=COALESCE(NULLIF(%s,''), device_os),
                                tg_username=COALESCE(NULLIF(%s,''), tg_username)
                            WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                            (ts_now, ts_now, ip_addr[:64], str(dev.get("model") or ""), str(dev.get("os") or ""), tg_un_from_init, int(u["rec_uid"])),
                        )
                        u = cur.fetchone()
                    uid = int(u["rec_uid"])
                    tok = issue_session(cur, uid)
                    queue_login_alert(cur, u.get("tg_user_id"), uid, str(dev.get("os") or "Telegram Mini App"), ip_addr)
                    bundle = _build_user_bundle(cur, u)
                    bundle["authenticated"] = True
                    bundle["token"] = tok
                    return _json_ok(bundle), uid, tg_uid, str(u.get("tg_username") or tg_un_from_init or "")

                return _json_ok({"authenticated": False, "settings": settings, "tgPinnedHint": bool(tg_info), "adminClaimable": is_admin_claimable(cur)}), None, None, ""

    resp, sync_uid, sync_tg_uid, sync_tg_un = await run_db(_work)
    if sync_uid and sync_tg_uid:
        schedule_tg_avatar_sync(sync_uid, sync_tg_uid, sync_tg_un)
    return resp


async def api_login(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    login = str(b.get("login") or "").strip().lstrip("@")
    password = str(b.get("password") or "")
    dev = b.get("device") if isinstance(b.get("device"), dict) else {}
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
    if not login or not password:
        return _json_err("Введите логин и пароль")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT {PROFILE_COLS_AUTH} FROM carbonup_profiles WHERE LOWER(entry_tag)=LOWER(%s)", (login,))
                u = cur.fetchone()
                if not u or not verify_password(password, u["cipher_key"]):
                    return _json_err("Неверный логин или пароль", 401)
                uid = int(u["rec_uid"])
                ts_now = now_ms()
                cur.execute(
                    f"""UPDATE carbonup_profiles
                    SET online_flag=TRUE, last_seen_at=%s, last_login_at=%s,
                        last_ip=COALESCE(NULLIF(%s,''), last_ip),
                        device_model=COALESCE(NULLIF(%s,''), device_model),
                        device_os=COALESCE(NULLIF(%s,''), device_os)
                    WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                    (ts_now, ts_now, ip_addr[:64], str(dev.get("model") or ""), str(dev.get("os") or ""), uid),
                )
                u_fresh = cur.fetchone()
                tok = issue_session(cur, uid)
                queue_login_alert(cur, u_fresh.get("tg_user_id"), uid, str(dev.get("os") or "Web"), ip_addr)
                bundle = _build_user_bundle(cur, u_fresh)
                bundle["token"] = tok
                return _json_ok(bundle)

    return await run_db(_work)


async def api_register(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    login = re.sub(r"[^a-zA-Z0-9_]", "", str(b.get("login") or "").strip().lstrip("@"))
    password = str(b.get("password") or "")
    first_name = str(b.get("firstName") or "").strip()[:32]
    ref_code = str(b.get("referralCode") or "").strip()
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
    if len(login) < 3 or len(password) < 4:
        return _json_err("Логин от 3 символов, пароль от 4 символов")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM carbonup_profiles WHERE LOWER(entry_tag)=LOWER(%s)", (login,))
                if cur.fetchone():
                    return _json_err("Этот логин уже занят")
                ref_by = None
                if ref_code:
                    cur.execute("SELECT rec_uid FROM carbonup_profiles WHERE referral_code=%s", (ref_code,))
                    rr = cur.fetchone()
                    if rr:
                        ref_by = int(rr["rec_uid"])
                claim_admin = (login.lower() == "admin") and is_admin_claimable(cur)
                ts = now_ms()
                cur.execute(
                    f"""INSERT INTO carbonup_profiles
                    (entry_tag, cipher_key, title_first, title_last, rank_badge, vip_flag, premium_until_ms, stars_balance, guard_code, referral_code, referred_by_uid, referred_at, last_ip, online_flag, last_seen_at, last_login_at, joined_stamp)
                    VALUES (%s,%s,%s,'',%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE,%s,%s,%s) RETURNING {PROFILE_COLS}""",
                    (
                        login, hash_password(password), first_name or login,
                        "ADMIN" if claim_admin else "USER",
                        bool(claim_admin),
                        PREM_LIFETIME_MS if claim_admin else None,
                        2500.0 if claim_admin else 0.0,
                        gen_guard_code(), gen_code_digits(7),
                        ref_by, ts if ref_by else None, ip_addr[:64], ts, ts, ts,
                    ),
                )
                u = cur.fetchone()
                if claim_admin:
                    cache_del("admin_claimable")
                tok = issue_session(cur, int(u["rec_uid"]))
                bundle = _build_user_bundle(cur, u)
                bundle["token"] = tok
                bundle["claimedAdmin"] = claim_admin
                return _json_ok(bundle)

    return await run_db(_work)


async def api_logout(request: web.Request) -> web.Response:
    tok = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if tok and DATABASE_URL:
        def _work() -> None:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM carbonup_user_sessions WHERE token_id=%s", (tok,))

        await run_db(_work)
    return _json_ok({"ok": True})


async def api_tg_auth_request(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("kind") or "LOGIN").upper()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                sc = get_sys_config(cur)
                uid = None
                if kind == "LINK":
                    u = _require_auth(request, cur)
                    uid = int(u["rec_uid"])
                elif sc.get("tg_auth_disabled_miniapp"):
                    return _json_err("Вход через Telegram временно отключён", 403)
                req_code = secrets.token_hex(6).upper()
                confirm_code = gen_code_digits(6)
                ts = now_ms()
                cur.execute(
                    """INSERT INTO carbonup_tg_auth_requests
                    (req_code, action_kind, user_id, confirm_code, status, created_at, expires_at)
                    VALUES (%s,%s,%s,%s,'PENDING',%s,%s)""",
                    (req_code, kind, uid, confirm_code, ts, ts + 5 * 60_000),
                )
                bot_un = str(sc.get("stars_bot_username") or BOT_ME_USERNAME or "").lstrip("@")
                prefix = "tglink_" if kind == "LINK" else "tgauth_"
                url = f"https://t.me/{bot_un}?start={prefix}{req_code}" if bot_un else ""
                return _json_ok({"reqCode": req_code, "confirmCode": confirm_code, "botUrl": url})

    return await run_db(_work)


async def api_tg_auth_poll(request: web.Request) -> web.Response:
    req_code = request.match_info.get("code", "")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT status, user_id, session_token FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
                ar = cur.fetchone()
                if not ar:
                    return _json_err("Запрос не найден", 404)
                if ar["status"] == "CONFIRMED":
                    uid = int(ar["user_id"] or 0)
                    cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                    u = cur.fetchone()
                    return _json_ok({"status": "CONFIRMED", "token": ar["session_token"], "user": serialize_user(cur, u) if u else None})
                return _json_ok({"status": ar["status"]})

    return await run_db(_work)


async def api_tg_unlink(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE linked_uid=%s", (uid,))
                cur.execute(f"UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (uid,))
                return _json_ok({"user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_heartbeat(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    delta = max(0, min(60, int(b.get("deltaSec") or 25)))
    dev = b.get("device") if isinstance(b.get("device"), dict) else {}
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                today = msk_today_str()
                cur_date = str(u.get("today_active_date") or "")
                act_sec = int(u.get("today_active_sec") or 0)
                if cur_date != today:
                    act_sec = delta
                else:
                    act_sec += delta
                wifi = str(dev.get("wifiSsid") or "").strip()[:80]
                whist = safe_json_loads(u.get("wifi_history_json"), [])
                if not isinstance(whist, list):
                    whist = []
                if wifi and wifi not in whist:
                    whist = ([wifi] + whist)[:20]
                cur.execute(
                    f"""UPDATE carbonup_profiles
                    SET online_flag=TRUE, last_seen_at=%s, today_active_sec=%s, today_active_date=%s,
                        last_ip=COALESCE(NULLIF(%s,''), last_ip),
                        last_wifi_ssid=COALESCE(NULLIF(%s,''), last_wifi_ssid), wifi_history_json=%s
                    WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                    (now_ms(), act_sec, today, ip_addr[:64], wifi, json.dumps(whist), uid),
                )
                u_fresh = cur.fetchone()
                cur.execute("SELECT id, title, body, kind, created_at FROM carbonup_user_notices WHERE user_id=%s AND seen_flag=FALSE ORDER BY created_at DESC", (uid,))
                notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "createdAt": n["created_at"]} for n in cur.fetchall()]
                cur.execute("SELECT id, pay_code, item_kind, plan_days, stars_amount, credited_stars FROM carbonup_stars_orders WHERE user_id=%s AND status='PAID' AND celebrated=FALSE ORDER BY paid_at DESC LIMIT 1", (uid,))
                cel = cur.fetchone()
                cel_obj = None
                if cel:
                    cel_obj = {"id": cel["id"], "payCode": cel["pay_code"], "itemKind": cel["item_kind"], "planDays": cel["plan_days"], "starsAmount": cel["stars_amount"], "creditedStars": cel["credited_stars"]}
                return _json_ok({
                    "user": serialize_user(cur, u_fresh),
                    "settings": serialize_settings(get_sys_config(cur)),
                    "ads": get_ad_slots(cur, False),
                    "newMilestone": None,
                    "celebrateOrder": cel_obj,
                    "notices": notices,
                    "unseenNoticeCount": len(notices),
                })

    return await run_db(_work)


async def api_profile_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                updates: list[str] = []
                vals: list[Any] = []
                if "newPassword" in b and str(b.get("newPassword") or "").strip():
                    old_pw = str(b.get("oldPassword") or "")
                    new_pw = str(b.get("newPassword") or "").strip()
                    if len(new_pw) < 4:
                        return _json_err("Новый пароль должен быть от 4 символов")
                    cur.execute("SELECT cipher_key FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                    pw_row = cur.fetchone() or {}
                    if not verify_password(old_pw, pw_row.get("cipher_key") or ""):
                        return _json_err("Неверный текущий пароль", 400)
                    updates.append("cipher_key=%s")
                    vals.append(hash_password(new_pw))
                if "firstName" in b:
                    fn = str(b["firstName"] or "").strip()[:32]
                    if fn != (u.get("title_first") or ""):
                        cur.execute("INSERT INTO carbonup_profile_changes (user_id, field_name, old_val, new_val, changed_at) VALUES (%s,'firstName',%s,%s,%s)", (uid, u.get("title_first") or "", fn, now_ms()))
                    updates.append("title_first=%s"); vals.append(fn)
                if "nickColor1" in b:
                    updates.append("nick_color_1=%s"); vals.append(clean_hex(b.get("nickColor1")))
                if "nickColor2" in b:
                    updates.append("nick_color_2=%s"); vals.append(clean_hex(b.get("nickColor2")))
                if "hideRolePrefix" in b and (
                    str(u.get("rank_badge") or "").upper() in ("ADMIN", "MODERATOR")
                    or bool(parse_user_perms(u).get("canHideRoleBadge"))
                ):
                    updates.append("hide_role_prefix=%s"); vals.append(bool(b["hideRolePrefix"]))
                if "privacyOnline" in b:
                    updates.append("privacy_online=%s"); vals.append(bool(b["privacyOnline"]))
                if "notifyWithdrawalsTg" in b:
                    updates.append("notify_withdrawals_tg=%s"); vals.append(bool(b["notifyWithdrawalsTg"]))
                if "notifySupportTg" in b:
                    updates.append("notify_support_tg=%s"); vals.append(bool(b["notifySupportTg"]))
                if "notifySupportApp" in b:
                    updates.append("notify_support_app=%s"); vals.append(bool(b["notifySupportApp"]))
                if updates:
                    vals.append(uid)
                    cur.execute(f"UPDATE carbonup_profiles SET {', '.join(updates)} WHERE rec_uid=%s RETURNING {PROFILE_COLS}", tuple(vals))
                    u_fresh = cur.fetchone()
                else:
                    u_fresh = u
                return _json_ok({"user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


async def api_profile_avatar(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    raw = str(b.get("imageBase64") or "").strip()
    if len(raw) > 4_000_000:
        return _json_err("Изображение слишком большое")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                cur.execute(f"UPDATE carbonup_profiles SET avatar_b64=%s, has_avatar_flag=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (raw, bool(raw), uid))
                AVATAR_CACHE.pop(uid, None)
                return _json_ok({"user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_referrals_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_profiles WHERE referred_by_uid=%s", (uid,))
                invited = int((cur.fetchone() or {}).get("cnt") or 0)
                cur.execute("SELECT id, event_type, stars_earned, note, created_at FROM carbonup_referral_ledger WHERE referrer_uid=%s ORDER BY created_at DESC LIMIT 30", (uid,))
                ledger = [{"id": r["id"], "eventType": r["event_type"], "starsEarned": float(r["stars_earned"]), "note": r["note"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                return _json_ok({
                    "referralCode": u["referral_code"],
                    "referredById": u["referred_by_uid"],
                    "invitedCount": invited,
                    "totalAllTimeEarned": round(float(u.get("referral_earned_stars") or 0.0), 2),
                    "ledger": ledger,
                })

    return await run_db(_work)


async def api_referrals_apply(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    code = str(b.get("code") or "").strip()
    if not code:
        return _json_err("Введите реферальный код")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                if u.get("referred_by_uid"):
                    return _json_err("Реферальный код уже применён")
                cur.execute("SELECT rec_uid, entry_tag FROM carbonup_profiles WHERE referral_code=%s", (code,))
                ref = cur.fetchone()
                if not ref or int(ref["rec_uid"]) == uid:
                    return _json_err("Неверный код приглашения")
                ts = now_ms()
                cur.execute(f"UPDATE carbonup_profiles SET referred_by_uid=%s, referred_at=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (int(ref["rec_uid"]), ts, uid))
                return _json_ok({"user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


# ---- Shop, Stars & TON Payments ----
async def api_shop_claim_daily(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                if not is_user_premium_active(u):
                    return _json_err("Ежедневный бонус +3 ⭐ доступен только с Premium", 403)
                today = msk_today_str()
                if str(u.get("last_bonus_day") or "") == today:
                    return _json_err("Сегодня вы уже забирали +3 ⭐")
                bonus_q = floor_quarter(PREM_DAILY_STARS)
                cur.execute(
                    f"""UPDATE carbonup_profiles
                    SET stars_balance=stars_balance+%s, wager_locked_stars=wager_locked_stars+%s, last_bonus_day=%s
                    WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                    (bonus_q, bonus_q, today, uid),
                )
                u_after = cur.fetchone()
                apply_economy_inflow(cur, float(bonus_q), "DAILY_BONUS", uid, "Ежедневный бонус +3")
                return _json_ok({"credited": bonus_q, "user": serialize_user(cur, u_after)})

    return await run_db(_work)


async def api_shop_buy_premium_stars(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    days = 30 if int(b.get("days") or 30) >= 30 else 10

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                ts = now_ms()
                sc = get_sys_config(cur)
                base_p = float(sc.get("prem_stars_30d") or PREM_STARS_PRICE_30D) if days >= 30 else float(sc.get("prem_stars_10d") or PREM_STARS_PRICE_10D)
                disc = max(0, min(90, int(sc.get("prem_discount_pct") or 0)))
                price = max(0.25, floor_quarter(base_p * (100 - disc) / 100.0))
                cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                pr = cur.fetchone() or {}
                bal = floor_quarter(pr.get("stars_balance") or 0.0)
                if bal < price:
                    return _json_err(f"Недостаточно ⭐ (нужно {fmt_stars(price)} ⭐)")
                new_bal = floor_quarter(max(0.0, bal - price))
                new_locked = min(new_bal, floor_quarter(pr.get("wager_locked_stars") or 0.0))
                free_after = floor_quarter(max(0.0, new_bal - new_locked))
                new_buckets = trim_hold_buckets(parse_hold_buckets(pr.get("win_hold_buckets_json"), ts), free_after)
                cur.execute(
                    "UPDATE carbonup_profiles SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s",
                    (new_bal, new_locked, json.dumps(new_buckets), uid),
                )
                grant_premium_days(cur, uid, days)
                cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                return _json_ok({"user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_stars_create_order(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("itemKind") or "STARS").upper()
    plan_days = int(b.get("planDays") or 30)
    xtr_custom = int(b.get("starsAmount") or 50)

    def _create_ord() -> tuple[Optional[web.Response], int, str, int, float, str]:
        nonlocal kind
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                if sc.get("pay_stars_disabled_tg"):
                    return _json_err("Оплата Telegram Stars временно отключена"), 0, "", 0, 0.0, ""
                spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
                if kind == "PREMIUM":
                    xtr = int(sc.get("stars_30d_price") or DEFAULT_30D_STARS) if plan_days >= 30 else int(sc.get("stars_10d_price") or DEFAULT_10D_STARS)
                    cred = 0.0
                    title = f"URBAN GIFTS Premium {30 if plan_days >= 30 else 10} дн."
                else:
                    kind = "STARS"
                    xtr = max(5, min(100000, xtr_custom))
                    cred = float(stars_from_xtr(xtr, spx))
                    title = f"Пополнение {fmt_stars(cred)} ⭐"
                pcode = gen_pay_code()
                cur.execute(
                    """INSERT INTO carbonup_stars_orders
                    (user_id, pay_code, item_kind, plan_days, bg_id, stars_amount, credited_stars, status, created_at)
                    VALUES (%s,%s,%s,%s,0,%s,%s,'PENDING',%s) RETURNING id""",
                    (uid, pcode, kind, plan_days, xtr, cred, now_ms()),
                )
                oid = int(cur.fetchone()["id"])
                return None, oid, pcode, xtr, cred, title

    err_resp, oid, pcode, xtr, cred, title = await run_db(_create_ord)
    if err_resp is not None:
        return err_resp
    inv_url = ""
    try:
        inv_url = await tg_create_stars_invoice_link(title, f"Заказ {pcode} • URBAN GIFTS", f"ug_stars_{pcode}", xtr)

        def _save_url() -> None:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("UPDATE carbonup_stars_orders SET invoice_url=%s WHERE id=%s", (inv_url, oid))

        await run_db(_save_url)
    except Exception as e:
        log.warning("createInvoiceLink error: %s", e)
    return _json_ok({"orderId": oid, "payCode": pcode, "starsAmount": xtr, "creditedStars": cred, "invoiceUrl": inv_url})


async def api_stars_my_orders(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("SELECT id, pay_code, item_kind, stars_amount, credited_stars, status, created_at, paid_at FROM carbonup_stars_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (u["rec_uid"],))
                orders = [
                    {
                        "id": o["id"], "payCode": o["pay_code"], "itemKind": o["item_kind"],
                        "starsAmount": o["stars_amount"], "creditedStars": float(o["credited_stars"] or 0),
                        "status": o["status"], "createdAt": o["created_at"], "paidAt": o["paid_at"],
                    }
                    for o in cur.fetchall()
                ]
                return _json_ok({"orders": orders})

    return await run_db(_work)


async def api_stars_ack_celebrated(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    oid = int(b.get("orderId") or 0)

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("UPDATE carbonup_stars_orders SET celebrated=TRUE WHERE id=%s AND user_id=%s", (oid, u["rec_uid"]))
                return _json_ok({"ok": True})

    return await run_db(_work)


async def api_crypto_create_order(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("itemKind") or "STARS").upper()
    plan_days = int(b.get("planDays") or 30)
    rub_custom = max(0.01, min(500000.0, float(b.get("rubAmount") or 100.0)))

    def _work() -> web.Response:
        nonlocal kind
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                if sc.get("pay_gram_disabled_tg"):
                    return _json_err("Оплата TON временно отключена")
                spr = float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB)
                ton_rub = max(10.0, float(sc.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                wallet = str(sc.get("ton_wallet_addr") or DEFAULT_ADMIN_WALLET)
                if kind == "PREMIUM":
                    rub = float(sc.get("prem_30d_rub") or DEFAULT_30D_RUB) if plan_days >= 30 else float(sc.get("prem_10d_rub") or DEFAULT_10D_RUB)
                    cred = 0.0
                else:
                    kind = "STARS"
                    rub = rub_custom
                    cred = float(stars_from_rub(rub, spr))
                ton_amt = round(max(0.0001, rub / ton_rub), 4)
                comment = gen_ton_comment(uid)
                cur.execute(
                    """INSERT INTO carbonup_crypto_orders
                    (user_id, item_kind, plan_days, bg_id, rub_amount, gram_amount, credited_stars, comment_code, wallet_addr, status, created_at)
                    VALUES (%s,%s,%s,0,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING id""",
                    (uid, kind, plan_days, rub, ton_amt, cred, comment, wallet, now_ms()),
                )
                cid = int(cur.fetchone()["id"])
                nano = int(round(ton_amt * 1e9))
                pub = get_public_url()
                tk_url = f"https://app.tonkeeper.com/transfer/{urllib.parse.quote(wallet)}?amount={nano}&text={urllib.parse.quote(comment)}"
                open_url = f"{pub}/pay/ton-open?wallet={urllib.parse.quote(wallet)}&amount={nano}&comment={urllib.parse.quote(comment)}&ton={ton_amt}" if pub else f"/pay/ton-open?wallet={urllib.parse.quote(wallet)}&amount={nano}&comment={urllib.parse.quote(comment)}&ton={ton_amt}"
                tg_w_url = f"{pub}/tg-wallet-pay?wallet={urllib.parse.quote(wallet)}&amount={nano}&comment={urllib.parse.quote(comment)}&ton={ton_amt}" if pub else f"/tg-wallet-pay?wallet={urllib.parse.quote(wallet)}&amount={nano}&comment={urllib.parse.quote(comment)}&ton={ton_amt}"
                return _json_ok({
                    "orderId": cid, "itemKind": kind, "rubAmount": rub, "tonAmount": ton_amt, "gramAmount": ton_amt,
                    "creditedStars": cred, "comment": comment, "walletAddress": wallet,
                    "tonkeeperUrl": tk_url, "gramOpenUrl": open_url, "tgWalletUrl": tg_w_url,
                    "sandbox": bool(sc.get("payment_sandbox_flag")),
                })

    return await run_db(_work)


async def api_crypto_verify(request: web.Request) -> web.Response:
    oid = int(request.match_info.get("order_id", 0))
    ok, msg = await verify_gram_order_id(oid)

    def _work() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                return serialize_user(cur, u)

    u_fresh = await run_db(_work)
    return _json_ok({"paid": ok, "message": msg, "user": u_fresh})


async def api_crypto_sandbox_sim(request: web.Request) -> web.Response:
    oid = int(request.match_info.get("order_id", 0))

    def _insert_sb() -> Optional[web.Response]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                _require_auth(request, cur)
                sc = get_sys_config(cur)
                if not sc.get("payment_sandbox_flag"):
                    return _json_err("Sandbox режим выключен", 403)
                cur.execute("SELECT comment_code, gram_amount FROM carbonup_crypto_orders WHERE id=%s", (oid,))
                o = cur.fetchone()
                if not o:
                    return _json_err("Счёт не найден", 404)
                cur.execute(
                    "INSERT INTO carbonup_ton_sandbox_txs (comment_code, gram_amount, created_at) VALUES (%s,%s,%s)",
                    (o["comment_code"], float(o["gram_amount"]), now_ms()),
                )
                return None

    err_resp = await run_db(_insert_sb)
    if err_resp is not None:
        return err_resp
    ok, msg = await verify_gram_order_id(oid)

    def _load_u() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                return serialize_user(cur, u)

    return _json_ok({"paid": ok, "message": msg, "user": await run_db(_load_u)})


# ---- Cases, Openings (1..6 Reels), Inventory & Manual Withdrawals ----
def _serialize_prize(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(p["id"]),
        "caseId": int(p["case_id"]),
        "prizeType": p["prize_type"],
        "giftSlug": p.get("gift_slug") or "",
        "title": p["title"],
        "rarity": p.get("rarity") or "COMMON",
        "starsValue": floor_quarter(p.get("stars_value") or 0.0),
        "premDays": int(p.get("prem_days") or 0),
        "weight": max(0.000001, float(p.get("weight") if p.get("weight") is not None else 100.0)),
        "dropDisabled": bool(p.get("drop_disabled", False)),
        "imageUrl": p.get("image_url") or "/api/gift-art/stars_pack",
    }


async def api_cases_list(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                see_hidden_cases = has_admin_perm(u, "viewHiddenContent") or has_admin_perm(u, "manageCases")
                cases_rows, ser_by_case, _, _ = get_cases_cached(cur)
                out = []
                for c in cases_rows:
                    if not c["is_active"] and not see_hidden_cases:
                        continue
                    cid = int(c["id"])
                    out.append({
                        "id": cid,
                        "title": c["title"],
                        "subtitle": c["subtitle"],
                        "badgeText": c["badge_text"],
                        "badgeColor": c.get("badge_color") or "#FFC107",
                        "priceStars": floor_quarter(c["price_stars"]),
                        "accentColor": c["accent_color"],
                        "imageUrl": c["image_url"] or "/api/gift-art/case_neon_start",
                        "isActive": bool(c["is_active"]),
                        "priceDiscountPct": round(float(c.get("price_discount_pct") if c.get("price_discount_pct") is not None else DEFAULT_GIFT_CASE_DISCOUNT_PCT), 1),
                        "sortOrder": int(c["sort_order"] or 0),
                        "openedCount": int(c["opened_count"] or 0),
                        "prizes": ser_by_case.get(cid, []),
                    })
                return _json_ok({"cases": out})

    return await run_db(_work)


async def api_cases_open(request: web.Request) -> web.Response:
    cid = int(request.match_info.get("case_id", 0))
    b = safe_json_loads(await request.text(), {})
    qty = max(1, min(6, int(b.get("qty") or 1)))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _active_ban_check(u)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                see_hidden_cases = has_admin_perm(u, "viewHiddenContent") or has_admin_perm(u, "manageCases")
                _, ser_by_case, cases_map, raw_by_case = get_cases_cached(cur)
                c = cases_map.get(cid)
                if not c or (not c["is_active"] and not see_hidden_cases):
                    return _json_err("Кейс недоступен", 404)
                prizes = raw_by_case.get(cid) or []
                if not prizes:
                    return _json_err("В кейсе пока нет предметов")
                playable_prizes = [p for p in prizes if not p.get("drop_disabled")]
                if not playable_prizes:
                    return _json_err("В кейсе нет доступных для выпадения предметов")
                ser_map = {p["id"]: p for p in (ser_by_case.get(cid) or [])}
                unit_price = max(0.25, floor_quarter(c["price_stars"] or 0.0))
                total_cost = floor_quarter(unit_price * qty)
                ts = now_ms()
                cur.execute(
                    "SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE",
                    (uid,),
                )
                p_row = cur.fetchone() or {}
                bal_before = floor_quarter(p_row.get("stars_balance") or 0.0)
                locked_before = min(bal_before, floor_quarter(p_row.get("wager_locked_stars") or 0.0))
                buckets_before = parse_hold_buckets(p_row.get("win_hold_buckets_json"), ts)
                if bal_before < total_cost:
                    return _json_err(f"Недостаточно ⭐ (нужно {fmt_stars(total_cost)} ⭐)")

                sc_sim = dict(get_sys_config(cur))
                u_sim = dict(u)
                u_sim["stars_balance"] = bal_before
                margin_pct_sim = _effective_smart_margin_pct(sc_sim)
                smart_on_sim = bool(sc_sim.get("smart_economy_flag", True))

                win_slot = 20
                reel_len = 26
                chosen_batch, bait_total, batch_new_target = select_case_batch_with_economy(playable_prizes, unit_price, qty, sc_sim, u_sim)
                u_sim["smart_target_stars"] = batch_new_target

                won_list: list[dict[str, Any]] = []
                inv_indices: list[int] = []
                inv_raw_items: list[dict[str, Any]] = []
                stars_bonus_total = 0.0
                prem_days_acc = 0
                prem_lifetime = False
                outflow_total = 0.0
                gift_vals_sum = 0.0
                batch_econ_val = 0.0

                for won in chosen_batch:
                    ptype = won["prize_type"]
                    sval = floor_quarter(won.get("stars_value") or 0.0)
                    won_list.append(won)
                    drop_econ_val = sval
                    if ptype == "STARS":
                        stars_bonus_total = floor_quarter(stars_bonus_total + sval)
                        outflow_total += sval
                    elif ptype == "PREMIUM":
                        pdays = int(won.get("prem_days") or 10)
                        if pdays < 0:
                            prem_lifetime = True
                        else:
                            prem_days_acc += pdays
                        est_out = min(sval, unit_price * 2.5)
                        drop_econ_val = est_out
                        outflow_total += est_out
                    else:
                        gift_vals_sum = floor_quarter(gift_vals_sum + sval)
                        inv_indices.append(len(won_list) - 1)
                        inv_raw_items.append({
                            "prize_id": won["id"], "ptype": ptype, "gift_slug": won.get("gift_slug") or "",
                            "title": won["title"], "rarity": won.get("rarity") or "COMMON",
                            "sval": sval, "image_url": won.get("image_url") or "/api/gift-art/stars_pack",
                        })
                    batch_econ_val += drop_econ_val

                if smart_on_sim:
                    ret_frac_sim = (100.0 - margin_pct_sim) / 100.0
                    delta_share_sim = total_cost * ret_frac_sim - batch_econ_val
                    cur_u_budget = max(0.0, float(u_sim.get("smart_user_budget_stars") or 0.0))
                    u_sim["smart_user_budget_stars"] = round(max(0.0, cur_u_budget + delta_share_sim), 4)

                bal_after = floor_quarter(max(0.0, bal_before - total_cost + stars_bonus_total))
                total_drop_val = floor_quarter(stars_bonus_total + gift_vals_sum)
                net_profit = floor_quarter(max(0.0, total_drop_val - total_cost))
                unlocked_total = min(locked_before, net_profit)
                free_before = floor_quarter(max(0.0, bal_before - locked_before))
                locked_spent = min(locked_before, floor_quarter(max(0.0, total_cost - free_before)))
                unspent_locked = floor_quarter(max(0.0, locked_before - locked_spent))
                rem_locked_from_spend = floor_quarter(max(0.0, locked_spent - unlocked_total))

                item_locked_vals = [0.0] * len(inv_raw_items)
                assigned_gift_locked = 0.0
                if inv_raw_items and rem_locked_from_spend >= 0.25 and gift_vals_sum > 0:
                    denom = max(0.25, total_drop_val)
                    gift_locked_target = min(gift_vals_sum, floor_quarter(rem_locked_from_spend * (gift_vals_sum / denom)))
                    if stars_bonus_total <= 0.0:
                        gift_locked_target = min(gift_vals_sum, rem_locked_from_spend)
                    rem_g = gift_locked_target
                    for i, it_r in enumerate(inv_raw_items):
                        if rem_g < 0.25:
                            break
                        share = min(it_r["sval"], floor_quarter(gift_locked_target * (it_r["sval"] / max(0.25, gift_vals_sum))))
                        share = min(share, rem_g)
                        item_locked_vals[i] = share
                        assigned_gift_locked = floor_quarter(assigned_gift_locked + share)
                        rem_g = floor_quarter(max(0.0, rem_g - share))
                    for i, it_r in enumerate(inv_raw_items):
                        if rem_g < 0.25:
                            break
                        room = floor_quarter(max(0.0, it_r["sval"] - item_locked_vals[i]))
                        add_i = min(room, rem_g)
                        if add_i >= 0.25:
                            item_locked_vals[i] = floor_quarter(item_locked_vals[i] + add_i)
                            assigned_gift_locked = floor_quarter(assigned_gift_locked + add_i)
                            rem_g = floor_quarter(max(0.0, rem_g - add_i))

                rem_on_stars = floor_quarter(max(0.0, rem_locked_from_spend - assigned_gift_locked))
                new_profile_locked = min(bal_after, floor_quarter(unspent_locked + rem_on_stars))
                free_after = floor_quarter(max(0.0, bal_after - new_profile_locked))
                new_buckets = trim_hold_buckets(buckets_before, free_after)
                if stars_bonus_total >= 0.25 and total_drop_val > 0 and (unlocked_total + net_profit) >= 0.25:
                    cash_share = floor_quarter((unlocked_total + net_profit) * (stars_bonus_total / total_drop_val))
                    if not inv_raw_items:
                        cash_share = floor_quarter(unlocked_total + net_profit)
                    cur_hold = floor_quarter(sum(b_i["stars"] for b_i in new_buckets))
                    cap_add = floor_quarter(max(0.0, free_after - cur_hold))
                    cash_hold_add = min(cash_share, cap_add)
                    if cash_hold_add >= 0.25:
                        new_buckets = add_hold_bucket(new_buckets, cash_hold_add, hour_unlock_ms(ts))

                item_unlock_ts = hour_unlock_ms(ts)
                inv_ids_by_idx: dict[int, int] = {}
                if inv_raw_items:
                    inv_rows_params = [
                        (
                            uid, cid, it_r["prize_id"], it_r["ptype"], it_r["gift_slug"],
                            it_r["title"], it_r["rarity"], it_r["sval"], it_r["image_url"],
                            item_locked_vals[i], item_unlock_ts, ts, ts,
                        )
                        for i, it_r in enumerate(inv_raw_items)
                    ]
                    placeholders = ", ".join(["(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'HELD',%s,%s)"] * len(inv_rows_params))
                    flat_params = [v for row_t in inv_rows_params for v in row_t]
                    cur.execute(
                        f"""INSERT INTO carbonup_user_inventory
                        (user_id, case_id, prize_id, prize_type, gift_slug, title, rarity, stars_value, image_url, locked_stars, unlock_at_ms, status, created_at, updated_at)
                        VALUES {placeholders} RETURNING id""",
                        tuple(flat_params),
                    )
                    for drop_i, r_id in zip(inv_indices, cur.fetchall()):
                        inv_ids_by_idx[drop_i] = int(r_id["id"])

                cur.execute("UPDATE carbonup_cases SET opened_count=opened_count+%s WHERE id=%s", (qty, cid))
                c["opened_count"] = int(c.get("opened_count") or 0) + qty
                total_value_won = round(outflow_total + gift_vals_sum, 2)
                smart_record_round(
                    cur,
                    uid,
                    total_cost,
                    outflow_total,
                    sc_sim,
                    bait_total,
                    source_type="CASE",
                    value_won=total_value_won,
                    budget_override=float(u_sim.get("smart_user_budget_stars") or 0.0),
                    target_override=float(u_sim.get("smart_target_stars") or 0.0),
                )
                if inv_raw_items:
                    cache_del("inv_liability_stars")

                if prem_lifetime or prem_days_acc > 0:
                    grant_premium_days(cur, uid, -1 if prem_lifetime else prem_days_acc)

                cur.execute(
                    f"""UPDATE carbonup_profiles
                    SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s
                    WHERE rec_uid=%s RETURNING {PROFILE_COLS}""",
                    (bal_after, new_profile_locked, json.dumps(new_buckets), uid),
                )
                u_fresh = cur.fetchone()

                drops = []
                reels = []
                hist_drops = []
                hist_total_val = 0.0
                for idx, won in enumerate(won_list):
                    won_ser = ser_map.get(int(won["id"])) or _serialize_prize(won)
                    strip = []
                    n_prizes = len(prizes)
                    for pos in range(reel_len):
                        if pos == win_slot:
                            strip.append(won_ser)
                        else:
                            rp = prizes[secrets.randbelow(n_prizes)]
                            strip.append(ser_map.get(int(rp["id"])) or _serialize_prize(rp))
                    reels.append({"winIndex": win_slot, "items": strip})
                    ptype = won["prize_type"]
                    d_val = floor_quarter(won_ser.get("starsValue") or 0.0)
                    hist_total_val = floor_quarter(hist_total_val + d_val)
                    hist_drops.append({
                        "title": won_ser.get("title") or "Приз",
                        "prizeType": ptype,
                        "rarity": won_ser.get("rarity") or "COMMON",
                        "starsValue": d_val,
                        "imageUrl": won_ser.get("imageUrl") or "/api/gift-art/stars_pack",
                    })
                    drops.append({
                        "inventoryId": inv_ids_by_idx.get(idx),
                        "prize": won_ser,
                        "status": "CLAIMED" if ptype in ("STARS", "PREMIUM") else "HELD",
                    })

                cur.execute(
                    """INSERT INTO carbonup_case_openings
                    (user_id, case_id, case_title, qty, total_cost, total_value, drops_json, created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (uid, cid, str(c["title"] or "Кейс")[:80], qty, total_cost, hist_total_val, json.dumps(hist_drops, ensure_ascii=False), ts),
                )

                return _json_ok({"drops": drops, "reels": reels, "totalCost": total_cost, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


async def api_cases_openings_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute(
                    "SELECT id, case_id, case_title, qty, total_cost, total_value, drops_json, created_at FROM carbonup_case_openings WHERE user_id=%s ORDER BY created_at DESC LIMIT 60",
                    (u["rec_uid"],),
                )
                rows = [
                    {
                        "id": int(r["id"]),
                        "caseId": int(r["case_id"]),
                        "caseTitle": r["case_title"],
                        "qty": int(r["qty"]),
                        "totalCost": floor_quarter(r["total_cost"] or 0.0),
                        "totalValue": floor_quarter(r["total_value"] or 0.0),
                        "drops": safe_json_loads(r.get("drops_json"), []),
                        "createdAt": r["created_at"],
                    }
                    for r in cur.fetchall()
                ]
                return _json_ok({"openings": rows})

    return await run_db(_work)


async def api_inventory_list(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                cur.execute(
                    """SELECT id, prize_type, gift_slug, title, rarity, stars_value, locked_stars, unlock_at_ms, image_url, status, withdrawal_id, created_at
                    FROM carbonup_user_inventory WHERE user_id=%s
                    ORDER BY CASE WHEN status='HELD' THEN 0 ELSE 1 END, created_at DESC LIMIT 80""",
                    (uid,),
                )
                items = [
                    {
                        "id": int(r["id"]),
                        "prizeType": r["prize_type"],
                        "giftSlug": r["gift_slug"],
                        "title": r["title"],
                        "rarity": r["rarity"],
                        "starsValue": floor_quarter(r["stars_value"] or 0.0),
                        "lockedStars": floor_quarter(r.get("locked_stars") or 0.0),
                        "unlockAtMs": int(r.get("unlock_at_ms") or 0),
                        "imageUrl": r["image_url"] or "/api/gift-art/stars_pack",
                        "status": r["status"],
                        "withdrawalId": r["withdrawal_id"],
                        "createdAt": r["created_at"],
                    }
                    for r in cur.fetchall()
                ]
                return _json_ok({"items": items})

    return await run_db(_work)


async def api_inventory_sell(request: web.Request) -> web.Response:
    inv_id = int(request.match_info.get("inv_id", 0))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                ts = now_ms()
                cur.execute(
                    "SELECT id, status, stars_value, locked_stars, unlock_at_ms FROM carbonup_user_inventory WHERE id=%s AND user_id=%s FOR UPDATE",
                    (inv_id, uid),
                )
                it = cur.fetchone()
                if not it or it["status"] != "HELD":
                    return _json_err("Предмет уже использован или не найден")
                cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                pr = cur.fetchone() or {}
                sval = floor_quarter(it["stars_value"] or 0.0)
                item_locked = min(sval, floor_quarter(it.get("locked_stars") or 0.0))
                item_free = floor_quarter(max(0.0, sval - item_locked))
                uat = int(it.get("unlock_at_ms") or 0) or hour_unlock_ms(ts)
                bal_after = floor_quarter(float(pr.get("stars_balance") or 0.0) + sval)
                new_locked = min(bal_after, floor_quarter(float(pr.get("wager_locked_stars") or 0.0) + item_locked))
                free_after = floor_quarter(max(0.0, bal_after - new_locked))
                buckets = trim_hold_buckets(parse_hold_buckets(pr.get("win_hold_buckets_json"), ts), free_after)
                if item_free >= 0.25 and uat > ts:
                    buckets = add_hold_bucket(buckets, item_free, uat)
                    buckets = trim_hold_buckets(buckets, free_after)

                cur.execute("UPDATE carbonup_user_inventory SET status='SOLD', updated_at=%s WHERE id=%s", (ts, inv_id))
                cache_del("inv_liability_stars")
                apply_economy_outflow(cur, sval, "SELL_GIFT", uid)
                cur.execute(
                    f"UPDATE carbonup_profiles SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
                    (bal_after, new_locked, json.dumps(buckets), uid),
                )
                return _json_ok({"credited": sval, "user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_inventory_sell_all(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    ids = b.get("inventoryIds") if isinstance(b.get("inventoryIds"), list) else None

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                ts = now_ms()
                if ids:
                    clean_ids = [int(x) for x in ids if str(x).isdigit()]
                    cur.execute(
                        "SELECT id, stars_value, locked_stars, unlock_at_ms FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' AND id = ANY(%s) FOR UPDATE",
                        (uid, clean_ids),
                    )
                else:
                    cur.execute(
                        "SELECT id, stars_value, locked_stars, unlock_at_ms FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' FOR UPDATE",
                        (uid,),
                    )
                rows = cur.fetchall()
                if not rows:
                    return _json_err("Нет предметов для продажи")
                cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                pr = cur.fetchone() or {}
                total = floor_quarter(sum(floor_quarter(r["stars_value"] or 0.0) for r in rows))
                locked_add = 0.0
                buckets = parse_hold_buckets(pr.get("win_hold_buckets_json"), ts)
                for r in rows:
                    sv = floor_quarter(r["stars_value"] or 0.0)
                    il = min(sv, floor_quarter(r.get("locked_stars") or 0.0))
                    ifr = floor_quarter(max(0.0, sv - il))
                    uat = int(r.get("unlock_at_ms") or 0) or hour_unlock_ms(ts)
                    locked_add = floor_quarter(locked_add + il)
                    if ifr >= 0.25 and uat > ts:
                        buckets = add_hold_bucket(buckets, ifr, uat)
                bal_after = floor_quarter(float(pr.get("stars_balance") or 0.0) + total)
                new_locked = min(bal_after, floor_quarter(float(pr.get("wager_locked_stars") or 0.0) + locked_add))
                free_after = floor_quarter(max(0.0, bal_after - new_locked))
                buckets = trim_hold_buckets(buckets, free_after)

                r_ids = [int(r["id"]) for r in rows]
                cur.execute("UPDATE carbonup_user_inventory SET status='SOLD', updated_at=%s WHERE id = ANY(%s)", (ts, r_ids))
                cache_del("inv_liability_stars")
                apply_economy_outflow(cur, total, "SELL_GIFT", uid)
                cur.execute(
                    f"UPDATE carbonup_profiles SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
                    (bal_after, new_locked, json.dumps(buckets), uid),
                )
                return _json_ok({"soldCount": len(rows), "credited": total, "user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_withdrawals_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("SELECT id, kind, gift_title, stars_amount, rub_equiv, gram_equiv, target_address, status, admin_note, created_at, processed_at FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (u["rec_uid"],))
                rows = [
                    {
                        "id": int(r["id"]),
                        "kind": r["kind"],
                        "giftTitle": r["gift_title"],
                        "starsAmount": float(r["stars_amount"]),
                        "rubEquiv": float(r["rub_equiv"]),
                        "gramEquiv": float(r["gram_equiv"]),
                        "targetAddress": r["target_address"],
                        "status": r["status"],
                        "adminNote": r["admin_note"],
                        "createdAt": r["created_at"],
                        "processedAt": r["processed_at"],
                    }
                    for r in cur.fetchall()
                ]
                return _json_ok({"withdrawals": rows})

    return await run_db(_work)


def get_gateway_status(bot_stars: Optional[int] = None) -> dict[str, Any]:
    has_mnemonic = bool(GRAM_WALLET_MNEMONIC)
    has_fragment = bool(has_mnemonic and FRAGMENT_COOKIE)
    return {
        "botApiReady": bool(BOT_TOKEN and TELEGRAM_SENDGIFT_ENABLED),
        "botUsername": (BOT_ME_USERNAME or BOT_USERNAME or "urbangiftsbot").lstrip("@"),
        "botStarsBalance": bot_stars,
        "telethonReady": bool(TG_API_ID > 0 and TG_API_HASH and TG_USERBOT_SESSION),
        "nftWebhookReady": bool(NFT_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK),
        "tonMnemonicReady": has_mnemonic,
        "fragmentReady": has_fragment,
        "tonWebhookReady": bool(has_mnemonic or TON_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK),
        "starsWebhookReady": bool(has_fragment or AUTO_PAYOUT_WEBHOOK),
        "payoutAsset": GRAM_PAYOUT_ASSET,
    }


async def get_cached_bot_stars() -> Optional[int]:
    if not BOT_TOKEN or HTTP_SESSION is None:
        return None
    cached = cache_get("bot_star_balance")
    if cached is not None:
        return None if cached == -1 else int(cached)
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/getMyStarBalance"
        async with HTTP_SESSION.post(url, json={}, timeout=aiohttp.ClientTimeout(total=2.0)) as r:
            js = await r.json(content_type=None)
            if js.get("ok") and isinstance(js.get("result"), dict):
                amt = int(js["result"].get("amount") or 0)
                cache_set("bot_star_balance", amt, 30.0)
                return amt
    except Exception:
        pass
    cache_set("bot_star_balance", -1, 15.0)
    return None


def _compute_users_profit_map(cur: Any, user_ids: list[int], spr: float, s_xtr: float) -> dict[int, dict[str, Any]]:
    uids = sorted({int(x) for x in user_ids if int(x or 0) > 0})
    out: dict[int, dict[str, Any]] = {}
    if not uids:
        return out
    spr_safe = max(0.0001, float(spr or DEFAULT_STARS_PER_RUB))
    xtr_safe = max(0.0001, float(s_xtr or DEFAULT_STARS_PER_XTR))

    stars_map: dict[int, tuple[float, float]] = {}
    cur.execute(
        """SELECT user_id, COALESCE(SUM(stars_amount),0) AS xtr_sum, COALESCE(SUM(credited_stars),0) AS cr_sum
        FROM carbonup_stars_orders WHERE user_id = ANY(%s) AND status='PAID' GROUP BY user_id""",
        (uids,),
    )
    for r in cur.fetchall():
        stars_map[int(r["user_id"])] = (float(r["xtr_sum"] or 0.0), float(r["cr_sum"] or 0.0))

    crypto_map: dict[int, tuple[float, float]] = {}
    cur.execute(
        """SELECT user_id, COALESCE(SUM(rub_amount),0) AS rub_sum, COALESCE(SUM(credited_stars),0) AS cr_sum
        FROM carbonup_crypto_orders WHERE user_id = ANY(%s) AND status='PAID' GROUP BY user_id""",
        (uids,),
    )
    for r in cur.fetchall():
        crypto_map[int(r["user_id"])] = (float(r["rub_sum"] or 0.0), float(r["cr_sum"] or 0.0))

    wd_map: dict[int, float] = {}
    cur.execute(
        """SELECT user_id, COALESCE(SUM(stars_amount),0) AS wd_stars
        FROM carbonup_withdrawals WHERE user_id = ANY(%s) AND status='APPROVED' GROUP BY user_id""",
        (uids,),
    )
    for r in cur.fetchall():
        wd_map[int(r["user_id"])] = float(r["wd_stars"] or 0.0)

    net_map: dict[int, float] = {}
    cur.execute("SELECT rec_uid, net_profit_stars FROM carbonup_profiles WHERE rec_uid = ANY(%s)", (uids,))
    for r in cur.fetchall():
        net_map[int(r["rec_uid"])] = float(r["net_profit_stars"] or 0.0)

    for uid in uids:
        xtr_sum, xtr_cr = stars_map.get(uid, (0.0, 0.0))
        ton_rub_sum, ton_cr = crypto_map.get(uid, (0.0, 0.0))
        wd_stars = wd_map.get(uid, 0.0)
        net_p = net_map.get(uid, 0.0)
        topup_stars = round(xtr_cr + ton_cr, 2)
        topup_rub = round(ton_rub_sum + rub_from_stars(xtr_sum * xtr_safe, spr_safe), 2)
        house_gain_stars = max(0.0, -net_p)
        profit_stars = round((topup_stars - wd_stars) + house_gain_stars * 0.5, 2)
        profit_rub = round(profit_stars / spr_safe, 2)
        out[uid] = {
            "topupRub": topup_rub,
            "topupStars": topup_stars,
            "approvedWdStars": round(wd_stars, 2),
            "profitScoreStars": profit_stars,
            "profitScoreRub": profit_rub,
        }
    return out


async def _open_gram_wallet() -> tuple[Any, Any, Any, Any, Any]:
    """Opens Toncenter client and Wallet (v4r2/v5r1/v3r2) from GRAM_WALLET_MNEMONIC (12 or 24 words)."""
    words = [w.strip().lower() for w in re.split(r"[\s,;]+", GRAM_WALLET_MNEMONIC) if w.strip()]
    if len(words) not in (12, 24):
        raise ValueError(f"GRAM_WALLET_MNEMONIC должна содержать 12 или 24 слова (сейчас: {len(words)})")

    ToncenterCls = None
    try:
        from tonutils.clients import ToncenterClient  # type: ignore
        ToncenterCls = ToncenterClient
    except ImportError:
        try:
            from tonutils.client import ToncenterV2Client  # type: ignore
            ToncenterCls = ToncenterV2Client
        except ImportError:
            from tonutils.client import ToncenterClient  # type: ignore
            ToncenterCls = ToncenterClient

    WalletV4R2Cls = WalletV5R1Cls = WalletV3R2Cls = None
    try:
        from tonutils.contracts import WalletV4R2 as _W4, WalletV5R1 as _W5, WalletV3R2 as _W3  # type: ignore
        WalletV4R2Cls, WalletV5R1Cls, WalletV3R2Cls = _W4, _W5, _W3
    except ImportError:
        from tonutils.wallet import WalletV4R2 as _W4, WalletV3R2 as _W3  # type: ignore
        WalletV4R2Cls, WalletV3R2Cls = _W4, _W3
        try:
            from tonutils.wallet import WalletV5R1 as _W5  # type: ignore
            WalletV5R1Cls = _W5
        except ImportError:
            WalletV5R1Cls = _W4

    CellCls = begin_cell_fn = AddressCls = None
    try:
        from ton_core import Cell as _C, begin_cell as _bc, Address as _A  # type: ignore
        CellCls, begin_cell_fn, AddressCls = _C, _bc, _A
    except ImportError:
        from pytoniq_core import Cell as _C, begin_cell as _bc, Address as _A  # type: ignore
        CellCls, begin_cell_fn, AddressCls = _C, _bc, _A

    client_kwargs: dict[str, Any] = {}
    if TONCENTER_API_KEY:
        client_kwargs["api_key"] = TONCENTER_API_KEY
    client = ToncenterCls(**client_kwargs)
    if hasattr(client, "connect") and asyncio.iscoroutinefunction(client.connect):
        await client.connect()

    ver = GRAM_WALLET_VERSION.replace("-", "").replace("_", "")
    if ver in ("v5", "v5r1", "w5") and WalletV5R1Cls is not None:
        w_cls = WalletV5R1Cls
    elif ver in ("v3", "v3r2") and WalletV3R2Cls is not None:
        w_cls = WalletV3R2Cls
    else:
        w_cls = WalletV4R2Cls

    res = w_cls.from_mnemonic(client, words)
    if asyncio.iscoroutine(res):
        res = await res
    wallet = res[0] if isinstance(res, tuple) else res
    return client, wallet, CellCls, begin_cell_fn, AddressCls


async def _send_via_gram_wallet(
    dest_addr: str,
    amount_coins: float,
    comment: str = "",
    jetton_gram: bool = False,
    raw_payload_b64: Optional[str] = None,
    exact_nanotons: Optional[int] = None,
) -> tuple[bool, str, str]:
    dest = (dest_addr or "").strip()
    if not dest:
        return False, "", "Не указан адрес кошелька получателя"
    if not GRAM_WALLET_MNEMONIC:
        return False, "", "Не задана переменная GRAM_WALLET_MNEMONIC"

    from decimal import Decimal
    client = None
    try:
        client, wallet, CellCls, begin_cell_fn, AddressCls = await _open_gram_wallet()
        sender_str = wallet.address.to_str() if hasattr(wallet.address, "to_str") else str(wallet.address)

        if raw_payload_b64 and exact_nanotons is not None:
            raw_bytes = base64.b64decode(raw_payload_b64)
            if hasattr(CellCls, "one_from_boc"):
                body_cell = CellCls.one_from_boc(raw_bytes)
            else:
                parsed = CellCls.from_boc(raw_bytes)
                body_cell = parsed[0] if isinstance(parsed, (list, tuple)) else parsed
            coins_dec = Decimal(int(exact_nanotons)) / Decimal(1_000_000_000)
            tx_hash = await wallet.transfer(destination=dest, amount=coins_dec, body=body_cell)
            ref = str(tx_hash or f"gram_{int(time.time())}")
            return True, ref, "Транзакция подписана и отправлена из кошелька (12 слов)"

        if jetton_gram:
            jetton_nano = int(round(max(0.0, float(amount_coins)) * 1_000_000_000))
            if jetton_nano <= 0:
                return False, "", "Сумма GRAM должна быть больше 0"
            j_wallet_addr = ""
            try:
                from tonutils.jetton import JettonMasterStandard  # type: ignore
                jw = await JettonMasterStandard.get_wallet_address(
                    client=client,
                    owner_address=sender_str,
                    jetton_master_address=GRAM_JETTON_MASTER,
                )
                j_wallet_addr = jw.to_str() if hasattr(jw, "to_str") else str(jw)
            except Exception:
                try:
                    from tonutils.contracts import JettonMaster  # type: ignore
                    jm = JettonMaster(client, GRAM_JETTON_MASTER)
                    jw = await jm.get_wallet_address(sender_str)
                    j_wallet_addr = jw.to_str() if hasattr(jw, "to_str") else str(jw)
                except Exception:
                    j_wallet_addr = ""
            if not j_wallet_addr and HTTP_SESSION is not None:
                tc_hdr = {"X-API-Key": TONCENTER_API_KEY} if TONCENTER_API_KEY else {}
                owner_boc = base64.b64encode(
                    begin_cell_fn().store_address(AddressCls(sender_str)).end_cell().to_boc()
                ).decode("ascii")
                async with HTTP_SESSION.post(
                    "https://toncenter.com/api/v2/runGetMethod",
                    json={"address": GRAM_JETTON_MASTER, "method": "get_wallet_address", "stack": [["tvm.Slice", owner_boc]]},
                    headers=tc_hdr,
                    timeout=aiohttp.ClientTimeout(total=12),
                ) as tr:
                    tjs = await tr.json(content_type=None)
                    st = ((tjs.get("result") or {}).get("stack") or [])
                    if st and isinstance(st[0], list) and len(st[0]) >= 2 and isinstance(st[0][1], dict):
                        b64_res = st[0][1].get("bytes")
                        if b64_res:
                            rb = base64.b64decode(b64_res)
                            c_res = CellCls.one_from_boc(rb) if hasattr(CellCls, "one_from_boc") else CellCls.from_boc(rb)[0]
                            j_wallet_addr = c_res.begin_parse().load_address().to_str()
            if not j_wallet_addr:
                return False, "", "Не удалось определить Jetton-кошелёк GRAM для адреса отправителя"

            jb = (
                begin_cell_fn()
                .store_uint(0x0F8A7EA5, 32)
                .store_uint(0, 64)
                .store_coins(jetton_nano)
                .store_address(AddressCls(dest))
                .store_address(AddressCls(sender_str))
                .store_bit(0)
                .store_coins(1)
            )
            if comment:
                fwd = begin_cell_fn().store_uint(0, 32).store_string(comment[:100]).end_cell()
                jb = jb.store_bit(1).store_ref(fwd)
            else:
                jb = jb.store_bit(0)
            tx_hash = await wallet.transfer(destination=j_wallet_addr, amount=0.05, body=jb.end_cell())
            ref = str(tx_hash or f"gram_jetton_{int(time.time())}")
            return True, ref, f"Jetton GRAM ({round(float(amount_coins), 4)}) отправлен из кошелька (12 слов)"

        coins = round(max(0.0, float(amount_coins)), 9)
        if coins <= 0:
            return False, "", "Сумма TON должна быть больше 0"
        tx_hash = await wallet.transfer(destination=dest, amount=coins, body=(comment[:120] if comment else None))
        ref = str(tx_hash or f"ton_{int(time.time())}")
        return True, ref, f"Отправлено {coins} TON из кошелька (12 слов)"
    except ImportError:
        return False, "", "На сервере не установлена библиотека tonutils (выполните: pip install tonutils ton-core)"
    except Exception as e:
        log.warning("Gram/TON mnemonic transfer error: %s", e)
        return False, "", f"Ошибка кошелька TON/GRAM: {str(e)[:140]}"
    finally:
        if client is not None:
            try:
                if hasattr(client, "close"):
                    c_res = client.close()
                    if asyncio.iscoroutine(c_res):
                        await c_res
            except Exception:
                pass


async def _buy_stars_via_fragment(target_username: str, stars_qty: float) -> tuple[bool, str, str]:
    """Purchases Telegram Stars via Fragment using FRAGMENT_COOKIE + GRAM_WALLET_MNEMONIC."""
    if not GRAM_WALLET_MNEMONIC:
        return False, "", "Не задана переменная GRAM_WALLET_MNEMONIC (12 слов)"
    if not FRAGMENT_COOKIE:
        return False, "", "Для покупки Stars на Fragment кроме 12 слов нужна переменная FRAGMENT_COOKIE"
    if HTTP_SESSION is None:
        return False, "", "HTTP-сессия не готова"

    uname = (target_username or "").strip().lstrip("@")
    if not uname or uname.startswith("tg_id:") or uname.isdigit():
        return False, "", "Для вывода Stars через Fragment у получателя должен быть @username в Telegram"
    qty = int(round(float(stars_qty or 0.0)))
    if qty < 50:
        return False, "", "Минимум для автоматической покупки Stars через Fragment — 50 ⭐"

    client = None
    try:
        client, wallet, _, _, _ = await _open_gram_wallet()
        sender_str = wallet.address.to_str() if hasattr(wallet.address, "to_str") else str(wallet.address)
    except ImportError:
        return False, "", "На сервере не установлена библиотека tonutils (pip install tonutils ton-core)"
    except Exception as e:
        return False, "", f"Ошибка открытия кошелька: {str(e)[:120]}"
    finally:
        if client is not None:
            try:
                if hasattr(client, "close"):
                    c_res = client.close()
                    if asyncio.iscoroutine(c_res):
                        await c_res
            except Exception:
                pass

    frag_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Origin": "https://fragment.com",
        "Referer": "https://fragment.com/stars/buy",
        "Cookie": FRAGMENT_COOKIE,
        "X-Requested-With": "XMLHttpRequest",
    }
    try:
        async with HTTP_SESSION.get("https://fragment.com/stars/buy", headers=frag_headers, timeout=aiohttp.ClientTimeout(total=15)) as r_pg:
            html_txt = await r_pg.text()
        m_hash = re.search(r"api\?hash=([a-fA-F0-9]+)", html_txt)
        if not m_hash:
            return False, "", "FRAGMENT_COOKIE недействительны или устарели (не найден api?hash)"
        api_url = f"https://fragment.com/api?hash={m_hash.group(1)}"

        async with HTTP_SESSION.post(api_url, data={"query": uname, "quantity": str(qty), "method": "searchStarsRecipient"}, headers=frag_headers, timeout=aiohttp.ClientTimeout(total=15)) as r_s:
            js_s = await r_s.json(content_type=None)
        recipient = ((js_s.get("found") or {}).get("recipient") or "").strip()
        if not js_s.get("ok") or not recipient:
            return False, "", f"Fragment: получатель @{uname} не найден ({js_s.get('error') or 'ошибка поиска'})"

        async with HTTP_SESSION.post(api_url, data={"recipient": recipient, "quantity": str(qty), "method": "initBuyStarsRequest"}, headers=frag_headers, timeout=aiohttp.ClientTimeout(total=15)) as r_i:
            js_i = await r_i.json(content_type=None)
        req_id = str(js_i.get("req_id") or "").strip()
        if not req_id:
            return False, "", f"Fragment initBuyStarsRequest: {js_i.get('error') or 'не удалось создать заказ'}"

        acc_json = json.dumps({"address": sender_str, "chain": "-239"}, separators=(",", ":"))
        dev_json = json.dumps({"platform": "web", "appName": "Tonkeeper", "appVersion": "3.0"}, separators=(",", ":"))
        async with HTTP_SESSION.post(
            api_url,
            data={"id": req_id, "account": acc_json, "device": dev_json, "transaction": "1", "show_sender": "0", "method": "getBuyStarsLink"},
            headers=frag_headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as r_l:
            js_l = await r_l.json(content_type=None)
        msgs = ((js_l.get("transaction") or {}).get("messages") or [])
        if not msgs:
            return False, "", f"Fragment: нужна KYC-верификация или свежие FRAGMENT_COOKIE ({js_l.get('error') or 'нет транзакции'})"
        m0 = msgs[0]
        tx_addr = str(m0.get("address") or "").strip()
        tx_nanos = int(m0.get("amount") or 0)
        tx_payload = str(m0.get("payload") or "").strip()
        if not tx_addr or tx_nanos <= 0:
            return False, "", "Fragment вернул некорректные параметры TON-транзакции"

        ok_tx, ref_tx, msg_tx = await _send_via_gram_wallet(
            tx_addr,
            0.0,
            raw_payload_b64=tx_payload or None,
            exact_nanotons=tx_nanos,
        )
        if not ok_tx:
            return False, "", msg_tx
        return True, f"frag_{ref_tx}", f"Куплено {qty} ⭐ через Fragment для @{uname}"
    except Exception as e:
        log.warning("Fragment stars buy error: %s", e)
        return False, "", f"Ошибка Fragment: {str(e)[:140]}"


async def try_auto_execute_withdrawal(wid: int, w_row: dict[str, Any], u_tg_id: Optional[int], stars_override: Optional[float] = None, rub_override: Optional[float] = None, ton_override: Optional[float] = None) -> tuple[bool, str, str]:
    """Attempts real automated withdrawal via Bot API (sendGift), Telethon, 12-word Gram/TON wallet, Fragment Stars, or signed payout webhook."""
    kind = str(w_row.get("kind") or "").upper()
    slug = str(w_row.get("gift_slug") or "").strip()
    gift_title = str(w_row.get("gift_title") or "").strip()
    target = str(w_row.get("target_address") or "").strip()
    stars_val = float(stars_override if stars_override is not None else (w_row.get("stars_amount") or 0.0))
    rub_val = float(rub_override if rub_override is not None else (w_row.get("rub_equiv") or 0.0))
    ton_val = float(ton_override if ton_override is not None else (w_row.get("gram_equiv") or 0.0))

    # 1. Direct Bot API sendGift for regular TG gifts (ONLY needs BOT_TOKEN + Stars on bot balance + numeric TG user_id; NO 12 words or Fragment needed)
    preset = ALL_GIFT_PRESETS.get(slug) or {}
    if not preset and gift_title:
        gt_low = gift_title.strip().lower()
        for rg in TG_REGULAR_GIFTS:
            if rg["title"].lower() == gt_low or rg["title"].lower() in gt_low:
                preset = rg
                break
    tg_gift_id = str(preset.get("tg_gift_id") or "").strip()
    t_num = target[6:] if target.startswith("tg_id:") else target
    recv_tg_id = int(t_num) if t_num.isdigit() else (int(u_tg_id) if u_tg_id else 0)
    if recv_tg_id <= 0 and target.startswith("@"):
        uname_lookup = target.lstrip("@").strip()
        if uname_lookup:
            def _lookup_tg_id_by_uname() -> int:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT tg_user_id FROM carbonup_bot_users WHERE LOWER(username)=LOWER(%s) ORDER BY last_seen_at DESC LIMIT 1",
                            (uname_lookup,),
                        )
                        r_bu = cur.fetchone()
                        if r_bu and r_bu.get("tg_user_id"):
                            return int(r_bu["tg_user_id"])
                        cur.execute(
                            "SELECT tg_user_id FROM carbonup_profiles WHERE LOWER(tg_username)=LOWER(%s) AND tg_user_id IS NOT NULL ORDER BY rec_uid DESC LIMIT 1",
                            (uname_lookup,),
                        )
                        r_pr = cur.fetchone()
                        if r_pr and r_pr.get("tg_user_id"):
                            return int(r_pr["tg_user_id"])
                return 0
            try:
                recv_tg_id = await run_db(_lookup_tg_id_by_uname)
            except Exception:
                recv_tg_id = 0
            if recv_tg_id <= 0 and BOT_TOKEN:
                gc = await tg_api("getChat", {"chat_id": f"@{uname_lookup}"})
                if gc.get("ok") and isinstance(gc.get("result"), dict):
                    cid_val = int(gc["result"].get("id") or 0)
                    if cid_val > 0:
                        recv_tg_id = cid_val

    if kind == "REGULAR_GIFT" and TELEGRAM_SENDGIFT_ENABLED and BOT_TOKEN and tg_gift_id and recv_tg_id > 0:
        res = await tg_api("sendGift", {
            "user_id": recv_tg_id,
            "gift_id": tg_gift_id,
            "text": f"URBAN GIFTS Вывод #{wid}",
        })
        if res.get("ok"):
            cache_del("bot_star_balance")
            return True, f"tg_sendgift_{tg_gift_id}", "Подарок отправлен автоматически через Telegram Bot API"
        desc = str(res.get("description") or "Ошибка sendGift в Bot API")
        desc_u = desc.upper()
        # If Telegram rotated gift IDs, resolve live gift_id via getAvailableGifts and retry once
        if "GIFT_ID_INVALID" in desc_u or "STARGIFT_INVALID" in desc_u:
            avail = await tg_api("getAvailableGifts", {})
            gifts_live = (avail.get("result") or {}).get("gifts") if avail.get("ok") else None
            if isinstance(gifts_live, list):
                want_stars = int(round(float(preset.get("stars") or stars_val or 15)))
                alt_id = ""
                for gl in gifts_live:
                    if not isinstance(gl, dict):
                        continue
                    if int(gl.get("star_count") or 0) == want_stars and not gl.get("total_count"):
                        alt_id = str(gl.get("id") or "")
                        if alt_id and alt_id != tg_gift_id:
                            break
                if alt_id:
                    res2 = await tg_api("sendGift", {
                        "user_id": recv_tg_id,
                        "gift_id": alt_id,
                        "text": f"URBAN GIFTS Вывод #{wid}",
                    })
                    if res2.get("ok"):
                        cache_del("bot_star_balance")
                        return True, f"tg_sendgift_{alt_id}", "Подарок отправлен автоматически через Telegram Bot API"
                    desc = str(res2.get("description") or desc)
                    desc_u = desc.upper()
        if "BALANCE_TOO_LOW" in desc_u or "STARS" in desc_u or "ENOUGH" in desc_u:
            return False, "", f"На балансе бота не хватает Stars (⭐) для отправки подарка (для обычных подарков 12 слов и Fragment не нужны — нужны только Stars у бота). Ответ Telegram: {desc}"
        if "USER_ID_INVALID" in desc_u or "PEER_ID_INVALID" in desc_u or "CHAT NOT FOUND" in desc_u:
            return False, "", f"Бот не может отправить подарок пользователю (игрок должен сначала написать /start боту или привязать Telegram). Ответ Telegram: {desc}"
        return False, "", f"Ошибка Bot API sendGift: {desc}"

    # 2. Optional in-process Telethon userbot for regular gifts / owned NFT gifts if TG_API_ID + TG_API_HASH + TG_USERBOT_SESSION are set
    if TG_API_ID > 0 and TG_API_HASH and TG_USERBOT_SESSION and kind in ("NFT_GIFT", "REGULAR_GIFT") and (recv_tg_id > 0 or target.startswith("@")):
        try:
            from telethon import TelegramClient, functions, types  # type: ignore
            from telethon.sessions import StringSession  # type: ignore

            peer_target: Any = recv_tg_id if recv_tg_id > 0 else target
            async with TelegramClient(StringSession(TG_USERBOT_SESSION), TG_API_ID, TG_API_HASH) as client:
                entity = await client.get_input_entity(peer_target)
                if kind == "NFT_GIFT" and hasattr(functions.payments, "GetSavedStarGiftsRequest"):
                    saved = await client(functions.payments.GetSavedStarGiftsRequest(peer=types.InputPeerSelf(), offset="", limit=100))
                    matched_gift = None
                    slug_norm = re.sub(r"[^a-z0-9]+", "", slug.lower())
                    title_norm = re.sub(r"[^a-z0-9]+", "", gift_title.lower())
                    for sg in getattr(saved, "gifts", []) or []:
                        g_obj = getattr(sg, "gift", None)
                        g_slug = re.sub(r"[^a-z0-9]+", "", str(getattr(g_obj, "slug", "") or "").lower())
                        g_title = re.sub(r"[^a-z0-9]+", "", str(getattr(g_obj, "title", "") or "").lower())
                        if (slug_norm and slug_norm in g_slug) or (title_norm and title_norm == g_title) or (slug_norm and slug_norm == g_title):
                            matched_gift = sg
                            break
                    if matched_gift is not None and getattr(matched_gift, "msg_id", None):
                        in_sg = types.InputSavedStarGiftUser(msg_id=int(matched_gift.msg_id))
                        try:
                            await client(functions.payments.TransferStarGiftRequest(stargift=in_sg, to_id=entity))
                            return True, f"telethon_nft_{wid}", "NFT-подарок отправлен автоматически через Userbot"
                        except Exception:
                            inv = types.InputInvoiceStarGiftTransfer(stargift=in_sg, to_id=entity)
                            form = await client(functions.payments.GetPaymentFormRequest(invoice=inv))
                            await client(functions.payments.SendStarsFormRequest(form_id=form.form_id, invoice=inv))
                            return True, f"telethon_nft_{wid}", "NFT-подарок отправлен автоматически через Userbot"
                    if not (NFT_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK):
                        return False, "", f"На аккаунте Userbot не найден NFT «{gift_title or slug}» для передачи"
                elif tg_gift_id and tg_gift_id.isdigit():
                    inv_res = await client(functions.payments.GetPaymentFormRequest(
                        invoice=functions.InputInvoiceStarGift(user_id=entity, gift_id=int(tg_gift_id))
                    ))
                    await client(functions.payments.SendStarsFormRequest(
                        form_id=inv_res.form_id,
                        invoice=functions.InputInvoiceStarGift(user_id=entity, gift_id=int(tg_gift_id)),
                    ))
                    return True, f"telethon_gift_{wid}", "Подарок отправлен автоматически через Userbot"
        except ImportError:
            if not (NFT_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK):
                return False, "", "На сервере не установлена библиотека telethon (pip install telethon)"
        except Exception as e:
            log.warning("Telethon userbot payout #%s skipped: %s", wid, e)
            if not (NFT_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK):
                return False, "", f"Ошибка Userbot Telegram: {str(e)[:120]}"

    # 3. Direct 12-word Gram/TON wallet transfer (TON or Jetton GRAM)
    if kind in ("TON", "GRAM") and GRAM_WALLET_MNEMONIC:
        use_jetton = (GRAM_PAYOUT_ASSET == "GRAM")
        send_amt = ton_val
        if use_jetton:
            cached_sc = MEM_CACHE.get("sys_config") if isinstance(MEM_CACHE.get("sys_config"), dict) else {}
            g_rate = max(0.0001, float((cached_sc or {}).get("gram_rub_rate") or DEFAULT_GRAM_RUB_RATE))
            send_amt = round(max(0.0, rub_val / g_rate), 4)
        ok_w, ref_w, msg_w = await _send_via_gram_wallet(
            target,
            send_amt,
            comment=f"URBAN GIFTS #{wid}",
            jetton_gram=use_jetton,
        )
        if ok_w:
            return True, ref_w, msg_w
        if not (TON_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK):
            return False, "", msg_w

    # 4. Direct Fragment Stars purchase using 12 words (GRAM_WALLET_MNEMONIC) + FRAGMENT_COOKIE
    if kind == "STARS" and GRAM_WALLET_MNEMONIC and FRAGMENT_COOKIE:
        ok_f, ref_f, msg_f = await _buy_stars_via_fragment(target, stars_val)
        if ok_f:
            return True, ref_f, msg_f
        if not AUTO_PAYOUT_WEBHOOK:
            return False, "", msg_f

    # 5. Signed Webhook fallback for NFT_GIFT / TON / STARS / REGULAR_GIFT
    hook_url = ""
    if kind == "NFT_GIFT":
        hook_url = NFT_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK
    elif kind in ("TON", "GRAM"):
        hook_url = TON_PAYOUT_WEBHOOK or AUTO_PAYOUT_WEBHOOK
    elif kind in ("STARS", "REGULAR_GIFT"):
        hook_url = AUTO_PAYOUT_WEBHOOK

    if not hook_url or HTTP_SESSION is None:
        if kind == "REGULAR_GIFT":
            if not BOT_TOKEN:
                return False, "", "Не задан BOT_TOKEN для отправки обычных подарков (12 слов и Fragment для подарков не нужны)"
            if not TELEGRAM_SENDGIFT_ENABLED:
                return False, "", "Отправка подарков через Bot API отключена (TELEGRAM_SENDGIFT_ENABLED=false)"
            if recv_tg_id <= 0:
                return False, "", f"У получателя ({target or 'без ID'}) не найден числовой Telegram ID: игрок должен привязать Telegram в настройках или написать /start боту (12 слов и Fragment для подарков не нужны)"
            if not tg_gift_id:
                return False, "", f"Не найден Telegram gift_id для подарка «{gift_title or slug}» (12 слов и Fragment для подарков не нужны)"
            return False, "", "Не удалось отправить обычный подарок через Bot API (12 слов и Fragment не нужны)"
        if kind == "NFT_GIFT":
            return False, "", "Не подключён Userbot Telegram (API ID/Hash/Session) или шлюз NFT_PAYOUT_WEBHOOK"
        if kind in ("TON", "GRAM"):
            return False, "", "Укажите 12 слов в GRAM_WALLET_MNEMONIC (или шлюз TON_PAYOUT_WEBHOOK)"
        if GRAM_WALLET_MNEMONIC and not FRAGMENT_COOKIE:
            return False, "", "Для автопокупки Stars через Fragment кроме GRAM_WALLET_MNEMONIC нужна переменная FRAGMENT_COOKIE"
        return False, "", "Для автопокупки Stars укажите GRAM_WALLET_MNEMONIC + FRAGMENT_COOKIE (или шлюз AUTO_PAYOUT_WEBHOOK)"

    payload = {
        "withdrawalId": wid,
        "kind": kind,
        "giftSlug": slug,
        "giftTitle": gift_title,
        "starsAmount": stars_val,
        "rubEquiv": rub_val,
        "tonEquiv": ton_val,
        "targetAddress": target,
        "tgUserId": u_tg_id,
    }
    raw_body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    headers = {"Content-Type": "application/json"}
    if AUTO_PAYOUT_SECRET:
        sig = hmac.new(AUTO_PAYOUT_SECRET.encode("utf-8"), raw_body.encode("utf-8"), hashlib.sha256).hexdigest()
        headers["X-UrbanGifts-Signature"] = sig
    try:
        async with HTTP_SESSION.post(hook_url, data=raw_body.encode("utf-8"), headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
            js = await r.json(content_type=None)
            if r.status in (200, 201) and (js.get("ok") or js.get("txHash") or js.get("status") == "OK"):
                tx_ref = str(js.get("txHash") or js.get("ref") or f"auto_{wid}")
                return True, tx_ref, str(js.get("message") or "Автоматически отправлено через шлюз")
            return False, "", str(js.get("error") or js.get("message") or f"HTTP {r.status}")
    except Exception as e:
        return False, "", str(e)


async def api_withdrawals_create(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("kind") or "NFT_GIFT").upper()
    if kind == "GRAM":
        kind = "TON"
    inv_id = int(b.get("inventoryId") or 0)
    raw_target = str(b.get("targetAddress") or "").strip()[:120]
    note = str(b.get("note") or "").strip()[:240]
    if kind == "TON" and not raw_target:
        return _json_err("Укажите TON / GRAM кошелёк для вывода")

    def _work() -> tuple[Optional[web.Response], int, Optional[dict[str, Any]], Optional[int], bool]:
        nonlocal kind
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _active_ban_check(u)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
                ton_rub = max(1.0, float(sc.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                min_wd = max(0.00001, float(sc.get("min_withdraw_stars") if sc.get("min_withdraw_stars") is not None else MIN_WITHDRAW_STARS))
                min_ton = max(0.00001, float(sc.get("min_withdraw_ton") if sc.get("min_withdraw_ton") is not None else MIN_WITHDRAW_TON))
                auto_flag = bool(sc.get("auto_withdrawals_flag", False))
                ts = now_ms()

                # Auto-resolve linked Telegram target for STARS, NFT_GIFT and REGULAR_GIFT
                if kind in ("NFT_GIFT", "REGULAR_GIFT", "STARS"):
                    tg_un = str(u.get("tg_username") or "").strip().lstrip("@")
                    tg_uid_val = u.get("tg_user_id")
                    if tg_un:
                        target = f"@{tg_un}"
                    elif tg_uid_val:
                        target = f"tg_id:{tg_uid_val}"
                    elif raw_target:
                        target = raw_target
                    else:
                        return _json_err("Привяжите Telegram в Настройках → Аккаунт для вывода Stars и подарков"), 0, None, None, False
                else:
                    target = raw_target

                if kind in ("NFT_GIFT", "REGULAR_GIFT"):
                    cur.execute(
                        "SELECT id, status, prize_type, stars_value, locked_stars, unlock_at_ms, gift_slug, title FROM carbonup_user_inventory WHERE id=%s AND user_id=%s FOR UPDATE",
                        (inv_id, uid),
                    )
                    it = cur.fetchone()
                    if not it or it["status"] != "HELD":
                        return _json_err("Предмет недоступен для вывода"), 0, None, None, False
                    item_locked = floor_quarter(it.get("locked_stars") or 0.0)
                    if item_locked >= 0.25:
                        return _json_err(f"Подарок получен за неотыгранные средства (отыграйте {fmt_stars(item_locked)} ⭐ или продайте подарок в инвентаре и отыграйте баланс)"), 0, None, None, False
                    uat = int(it.get("unlock_at_ms") or 0)
                    if uat > ts:
                        msk_str = datetime.fromtimestamp(uat / 1000.0, MSK_TZ).strftime("%d.%m %H:%M")
                        return _json_err(f"Вывод подарка будет доступен через 12ч после выигрыша (после {msk_str} МСК)"), 0, None, None, False
                    req_kind = "NFT_GIFT" if it["prize_type"] == "NFT_GIFT" else "REGULAR_GIFT"
                    if req_kind == "NFT_GIFT":
                        if sc.get("wd_nft_disabled"):
                            return _json_err("Вывод NFT-подарков временно отключён администратором"), 0, None, None, False
                    else:
                        if sc.get("wd_reg_gift_disabled"):
                            return _json_err("Вывод обычных подарков временно отключён администратором"), 0, None, None, False
                    sval = floor_quarter(it["stars_value"] or 0.0)
                    if req_kind == "NFT_GIFT" and sval < MIN_WITHDRAW_NFT_STARS:
                        return _json_err(f"Вывод NFT-подарка возможен от {int(MIN_WITHDRAW_NFT_STARS)} ⭐. Подарки дешевле можно продать за ⭐."), 0, None, None, False
                    rub_eq = rub_from_stars(sval, spr)
                    ton_eq = round(rub_eq / ton_rub, 6)
                    cur.execute(
                        """INSERT INTO carbonup_withdrawals
                        (user_id, kind, inventory_id, gift_slug, gift_title, stars_amount, rub_equiv, gram_equiv, target_address, user_note, status, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING *""",
                        (uid, req_kind, inv_id, it["gift_slug"], it["title"], sval, rub_eq, ton_eq, target, note, ts),
                    )
                    w_row = cur.fetchone()
                    wid = int(w_row["id"])
                    cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAW_PENDING', withdrawal_id=%s, updated_at=%s WHERE id=%s", (wid, ts, inv_id))
                    u_fresh = u
                else:
                    if kind not in ("STARS", "TON"):
                        kind = "STARS"
                    if kind == "STARS" and sc.get("wd_stars_disabled"):
                        return _json_err("Вывод Telegram Stars временно отключён администратором"), 0, None, None, False
                    if kind == "TON" and sc.get("wd_ton_disabled"):
                        return _json_err("Вывод TON / GRAM временно отключён администратором"), 0, None, None, False
                    req_ton_raw = float(b.get("tonAmount") or 0.0) if kind == "TON" else 0.0
                    if kind == "TON" and req_ton_raw > 0:
                        amt = floor_quarter(max(0.0, req_ton_raw * ton_rub * spr))
                        exact_rub = amt / spr
                        rub_eq = round(exact_rub, 6) if exact_rub < 1.0 else round(exact_rub, 2)
                        ton_eq = round(exact_rub / ton_rub, 8)
                    else:
                        amt = floor_quarter(max(0.0, float(b.get("starsAmount") or 0.0)))
                        exact_rub = amt / spr
                        rub_eq = round(exact_rub, 6) if exact_rub < 1.0 else round(exact_rub, 2)
                        ton_eq = round(exact_rub / ton_rub, 8)
                    if amt < 0.25:
                        return _json_err("Минимальный шаг вывода — 0.25 ⭐"), 0, None, None, False
                    if kind == "TON":
                        if ton_eq + 1e-9 < min_ton:
                            min_ton_stars = floor_quarter(min_ton * ton_rub * spr)
                            return _json_err(f"Минимальный вывод TON — от {fmt_dec(min_ton, 4)} TON (~{fmt_stars(min_ton_stars)} ⭐)"), 0, None, None, False
                    elif amt + 1e-9 < max(0.25, floor_quarter(min_wd)):
                        return _json_err(f"Минимальная сумма вывода Stars — {fmt_stars(max(0.25, floor_quarter(min_wd)))} ⭐"), 0, None, None, False
                    cur.execute(
                        "SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE",
                        (uid,),
                    )
                    pr = cur.fetchone() or {}
                    bd = compute_balance_breakdown(pr, ts)
                    if amt > bd["totalStars"] + 1e-9:
                        return _json_err("Недостаточно ⭐ на балансе"), 0, None, None, False
                    if amt > bd["availableStars"] + 1e-9:
                        parts = []
                        if bd["wagerLockedStars"] > 0:
                            parts.append(f"не отыграно {fmt_stars(bd['wagerLockedStars'])} ⭐")
                        if bd["hold12hStars"] > 0:
                            parts.append(f"на удержании 12ч {fmt_stars(bd['hold12hStars'])} ⭐")
                        detail_msg = (" (" + ", ".join(parts) + ")") if parts else ""
                        return _json_err(f"К выводу сейчас доступно только {fmt_stars(bd['availableStars'])} ⭐{detail_msg}"), 0, None, None, False
                    new_bal = floor_quarter(max(0.0, bd["totalStars"] - amt))
                    cur.execute(
                        """INSERT INTO carbonup_withdrawals
                        (user_id, kind, stars_amount, rub_equiv, gram_equiv, target_address, user_note, status, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING *""",
                        (uid, kind, amt, rub_eq, ton_eq, target, note, ts),
                    )
                    w_row = cur.fetchone()
                    wid = int(w_row["id"])
                    cur.execute(
                        f"UPDATE carbonup_profiles SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
                        (new_bal, bd["wagerLockedStars"], json.dumps(bd["holdBuckets"]), uid),
                    )
                    u_fresh = cur.fetchone()

                u_tg = int(u_fresh["tg_user_id"]) if u_fresh.get("tg_user_id") else None
                return None, wid, dict(w_row), u_tg, auto_flag

    err_resp, wid, w_row, u_tg, _auto_flag = await run_db(_work)
    if err_resp is not None:
        return err_resp

    def _reload_u() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                return serialize_user(cur, u)

    return _json_ok({"withdrawalId": wid, "autoExecuted": False, "autoNote": "Заявка создана и ждёт подтверждения администратора", "user": await run_db(_reload_u)})


# ---- 5 Server-Backed Mini-Games ----
def _serialize_game(g: dict[str, Any]) -> dict[str, Any]:
    return {
        "gameKey": g["game_key"],
        "title": g["title"],
        "subtitle": g["subtitle"],
        "statusTag": g["status_tag"],
        "minBet": max(0.25, floor_quarter(g["min_bet"])),
        "maxBet": floor_quarter(g["max_bet"]),
        "houseEdgePct": float(g["house_edge_pct"]),
        "accentColor": g["accent_color"],
        "imageUrl": g["image_url"] or f"/api/gift-art/game_{g['game_key']}",
        "sortOrder": int(g["sort_order"] or 0),
    }


def _check_game_bet(cur, u: dict[str, Any], gkey: str, bet: float) -> tuple[dict[str, Any], float]:
    _active_ban_check(u)
    _check_maintenance(cur, u)
    see_hidden_games = has_admin_perm(u, "viewHiddenContent") or has_admin_perm(u, "manageGames")
    g = next((x for x in get_games_cached(cur) if x["game_key"] == gkey), None)
    if not g or (g["status_tag"] != "ENABLED" and not (g["status_tag"] == "HIDDEN" and see_hidden_games)):
        raise ValueError("Игра сейчас отключена или ограничена")
    b_val = floor_quarter(bet or 0.0)
    min_b = max(0.25, floor_quarter(g["min_bet"]))
    max_b = floor_quarter(g["max_bet"])
    if b_val < min_b or b_val > max_b:
        raise ValueError(f"Ставка от {fmt_stars(min_b)} до {fmt_stars(max_b)} ⭐")
    cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (u["rec_uid"],))
    pr = cur.fetchone() or {}
    bal = floor_quarter(pr.get("stars_balance") or 0.0)
    if bal < b_val:
        raise ValueError("Недостаточно ⭐ на балансе")
    u["stars_balance"] = bal
    u["wager_locked_stars"] = floor_quarter(pr.get("wager_locked_stars") or 0.0)
    u["win_hold_buckets_json"] = pr.get("win_hold_buckets_json") or "[]"
    return g, b_val


def _clamp_wager_after_loss(cur, uid: int, ts_ms: int) -> dict[str, Any]:
    cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_game_rounds WHERE user_id=%s AND status='ACTIVE'", (uid,))
    active_cnt = int((cur.fetchone() or {}).get("cnt") or 0)
    if active_cnt == 0:
        cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
        pr = cur.fetchone() or {}
        bal = floor_quarter(pr.get("stars_balance") or 0.0)
        locked = min(bal, floor_quarter(pr.get("wager_locked_stars") or 0.0))
        free_after = floor_quarter(max(0.0, bal - locked))
        buckets = trim_hold_buckets(parse_hold_buckets(pr.get("win_hold_buckets_json"), ts_ms), free_after)
        cur.execute(
            f"UPDATE carbonup_profiles SET wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
            (locked, json.dumps(buckets), uid),
        )
        return cur.fetchone()
    cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
    return cur.fetchone()


def _cap_game_multiplier(cur, g: dict[str, Any], bet: float, raw_mult: float) -> float:
    sc = get_sys_config(cur)
    reserve = get_effective_economy_reserve(sc)
    min_res = float(sc.get("min_reserve_stars") or 250.0)
    max_ratio = max(0.15, float(sc.get("max_payout_ratio") or 0.40))
    headroom = max(bet * 2.0, (reserve - min_res) * max_ratio)
    max_mult = max(1.1, headroom / max(1.0, bet))
    return min(raw_mult, round(max_mult, 2))


async def api_games_list(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                see_hidden_games = has_admin_perm(u, "viewHiddenContent") or has_admin_perm(u, "manageGames")
                rows = [
                    _serialize_game(g)
                    for g in get_games_cached(cur)
                    if g["status_tag"] != "HIDDEN" or see_hidden_games
                ]
                cur.execute(
                    "SELECT id, game_key, bet_stars, multiplier, payout_stars, result_summary, created_at FROM carbonup_game_rounds WHERE user_id=%s AND status='FINISHED' ORDER BY created_at DESC LIMIT 20",
                    (u["rec_uid"],),
                )
                hist = [
                    {
                        "id": int(r["id"]), "gameKey": r["game_key"], "bet": floor_quarter(r["bet_stars"]),
                        "multiplier": float(r["multiplier"]), "payout": floor_quarter(r["payout_stars"]),
                        "summary": r["result_summary"], "createdAt": r["created_at"],
                    }
                    for r in cur.fetchall()
                ]
                return _json_ok({"games": rows, "history": hist})

    return await run_db(_work)


async def api_game_coinflip_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    choice = str(b.get("choice") or "HEADS").upper()
    if choice not in ("HEADS", "TAILS"):
        choice = "HEADS"

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    g, bet = _check_game_bet(cur, u, "coinflip", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                sc = get_sys_config(cur)
                edge = max(1.0, min(30.0, float(g["house_edge_pct"] or 5.0)))
                base_prob = max(0.20, 0.50 * (1.0 - edge / 100.0))
                win_prob, bait_ex = smart_compute_game_adjust(u, bet, base_prob, 1.90, sc)
                roll = secrets.randbelow(10_000) / 10_000.0
                won = roll < win_prob
                outcome = choice if won else ("TAILS" if choice == "HEADS" else "HEADS")
                mult = 1.90 if won else 0.0
                payout = floor_quarter(bet * mult) if won else 0.0

                smart_record_round(cur, uid, bet, payout, sc, bait_ex if won else 0.0)
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                ts = now_ms()
                summary = f"{'Выпал Орёл' if outcome=='HEADS' else 'Выпала Решка'} • {'Победа' if won else 'Проигрыш'}"
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                    VALUES (%s,'coinflip',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                    (uid, bet, mult, payout, json.dumps({"choice": choice, "outcome": outcome}), summary, ts, ts),
                )
                bal_before = float(u.get("stars_balance") or 0.0)
                u_fresh = apply_wager_settlement(
                    cur, uid, bal_before - bet + payout,
                    float(u.get("wager_locked_stars") or 0.0),
                    parse_hold_buckets(u.get("win_hold_buckets_json"), ts),
                    bet, payout, ts,
                )
                return _json_ok({"won": won, "outcome": outcome, "multiplier": mult, "payout": payout, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


async def api_game_dice_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    mode = str(b.get("mode") or "").upper()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    g, bet = _check_game_bet(cur, u, "dice", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                sc = get_sys_config(cur)
                edge = max(1.0, min(35.0, float(g["house_edge_pct"] or 6.0)))
                if mode in ("LOW", "HIGH", "EVEN", "ODD", "EXACT"):
                    target = max(1, min(6, int(b.get("target") or 6)))
                    if mode == "EXACT":
                        base_prob = max(0.06, (1.0 / 6.0) * (1.0 - edge / 100.0))
                        mult = round(6.0 * (1.0 - edge / 100.0), 2)
                    else:
                        base_prob = max(0.20, 0.50 * (1.0 - edge / 100.0))
                        mult = round(2.0 * (1.0 - edge / 100.0), 2)
                    win_prob, bait_ex = smart_compute_game_adjust(u, bet, base_prob, mult, sc)
                    won = (secrets.randbelow(10_000) / 10_000.0) < win_prob
                    if mode == "LOW":
                        pool = [1, 2, 3] if won else [4, 5, 6]
                        roll = pool[secrets.randbelow(len(pool))]
                        mode_lbl = "1–3 (Меньше)"
                    elif mode == "HIGH":
                        pool = [4, 5, 6] if won else [1, 2, 3]
                        roll = pool[secrets.randbelow(len(pool))]
                        mode_lbl = "4–6 (Больше)"
                    elif mode == "EVEN":
                        pool = [2, 4, 6] if won else [1, 3, 5]
                        roll = pool[secrets.randbelow(len(pool))]
                        mode_lbl = "Чёт (2,4,6)"
                    elif mode == "ODD":
                        pool = [1, 3, 5] if won else [2, 4, 6]
                        roll = pool[secrets.randbelow(len(pool))]
                        mode_lbl = "Нечет (1,3,5)"
                    else:
                        if won:
                            roll = target
                        else:
                            pool = [x for x in (1, 2, 3, 4, 5, 6) if x != target]
                            roll = pool[secrets.randbelow(len(pool))]
                        mode_lbl = f"Точное ({target})"
                    payout = floor_quarter(bet * mult) if won else 0.0
                    summary = f"Кубик {roll} • {mode_lbl}"
                    st_json = json.dumps({"mode": mode, "target": target, "roll": roll})
                else:
                    direction = str(b.get("direction") or "UNDER").upper()
                    chance = max(15, min(85, int(b.get("chance") or 50)))
                    mult = round((100.0 / chance) * (1.0 - edge / 100.0), 2)
                    base_prob = chance / 100.0
                    win_prob, bait_ex = smart_compute_game_adjust(u, bet, base_prob, mult, sc)
                    won = (secrets.randbelow(10_000) / 10_000.0) < win_prob
                    if direction == "UNDER":
                        roll = (secrets.randbelow(chance) + 1) if won else (chance + 1 + secrets.randbelow(max(1, 100 - chance)))
                    else:
                        thr = 100 - chance
                        roll = (thr + 1 + secrets.randbelow(max(1, chance))) if won else (secrets.randbelow(max(1, thr)) + 1)
                    payout = floor_quarter(bet * mult) if won else 0.0
                    summary = f"Выпало {roll} ({'<' if direction=='UNDER' else '>'}{chance if direction=='UNDER' else (100-chance)})"
                    st_json = json.dumps({"roll": roll, "chance": chance, "direction": direction})

                smart_record_round(cur, uid, bet, payout, sc, bait_ex if won else 0.0)
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                ts = now_ms()
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                    VALUES (%s,'dice',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                    (uid, bet, mult if won else 0.0, payout, st_json, summary, ts, ts),
                )
                bal_before = float(u.get("stars_balance") or 0.0)
                u_fresh = apply_wager_settlement(
                    cur, uid, bal_before - bet + payout,
                    float(u.get("wager_locked_stars") or 0.0),
                    parse_hold_buckets(u.get("win_hold_buckets_json"), ts),
                    bet, payout, ts,
                )
                return _json_ok({"won": won, "roll": roll, "multiplier": mult if won else 0.0, "targetMult": mult, "payout": payout, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


WHEEL_TABLES = {
    "LOW": [0.0, 1.2, 0.5, 1.5, 0.0, 1.2, 1.8, 0.5, 1.2, 2.0, 0.0, 1.5],
    "MEDIUM": [0.0, 1.5, 0.0, 2.2, 0.5, 0.0, 3.0, 0.0, 1.5, 0.0, 4.0, 1.2],
    "HIGH": [0.0, 0.0, 3.5, 0.0, 0.0, 5.0, 0.0, 0.0, 2.5, 0.0, 0.0, 10.0],
}


async def api_game_wheel_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    risk = str(b.get("risk") or "MEDIUM").upper()
    if risk not in WHEEL_TABLES:
        risk = "MEDIUM"
    sectors = WHEEL_TABLES[risk]

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    g, bet = _check_game_bet(cur, u, "wheel", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                edge = max(2.0, min(35.0, float(g["house_edge_pct"] or 10.0)))
                sc = get_sys_config(cur)
                reserve = get_effective_economy_reserve(sc)
                min_res = float(sc.get("min_reserve_stars") or 250.0)
                lucky_boost = max(-50.0, min(50.0, float(sc.get("lucky_win_boost_pct") or 0.0)))
                smart_on = bool(sc.get("smart_economy_flag", True))
                net_p = float(u.get("net_profit_stars") or 0.0)
                debt = float(u.get("bait_debt_stars") or 0.0)
                bal = float(u.get("stars_balance") or 0.0)
                user_budget = max(0.0, float(u.get("smart_user_budget_stars") or 0.0))
                auto_bait_chance = max(45.0, min(88.0, 80.0 + lucky_boost * 0.16))
                bait_trigger = bool(
                    smart_on and debt <= 1.0 and user_budget >= bet * 1.2 and net_p < -bet * 0.5
                    and (secrets.randbelow(1000) / 10.0) < auto_bait_chance
                )
                max_m = max(sectors) or 1.0
                weights = []
                for m in sectors:
                    w = 100.0
                    if m == 0.0:
                        w = 100.0 * (1.0 + edge / 80.0)
                        if lucky_boost < 0:
                            w *= 1.0 + abs(lucky_boost) / 120.0
                    else:
                        ratio = m / max_m
                        if lucky_boost < 0:
                            w *= max(0.10, 1.0 + (lucky_boost / 100.0) * ratio)
                        elif lucky_boost > 0:
                            w *= 1.0 + (lucky_boost / 100.0) * ratio
                        if m >= 4.0 and reserve < min_res + bet * m:
                            w = 10.0
                        elif m >= 3.0:
                            w *= 0.58
                        if smart_on:
                            pot_win_m = bet * m
                            if m > 2.001 and pot_win_m > user_budget + 0.01:
                                w *= 0.05 if user_budget <= 0.01 else max(0.05, min(0.28, (user_budget / max(1.0, pot_win_m)) * 0.35))
                            elif debt > 1.0 and m > 1.3:
                                w *= 0.35
                            elif bait_trigger and 1.0 < m <= 2.001 and pot_win_m <= user_budget + 0.01:
                                w *= 2.1
                            elif net_p > bet * 3.0 and m > 1.5:
                                w *= 0.60
                    weights.append(max(0.5, w))
                pick = (secrets.randbelow(1_000_000) / 1_000_000.0) * sum(weights)
                acc = 0.0
                s_idx = 0
                for idx, w in enumerate(weights):
                    acc += w
                    if pick <= acc:
                        s_idx = idx
                        break
                mult = float(sectors[s_idx])
                payout = floor_quarter(bet * mult)
                bait_ex = floor_quarter(max(0.0, payout - bet)) if (bait_trigger and 1.0 < mult <= 2.001 and payout > bet) else 0.0
                smart_record_round(cur, uid, bet, payout, sc, bait_ex)
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                ts = now_ms()
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                    VALUES (%s,'wheel',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                    (uid, bet, mult, payout, json.dumps({"risk": risk, "sectorIndex": s_idx}), f"Колесо ({risk}): x{mult}", ts, ts),
                )
                u_fresh = apply_wager_settlement(
                    cur, uid, bal - bet + payout,
                    float(u.get("wager_locked_stars") or 0.0),
                    parse_hold_buckets(u.get("win_hold_buckets_json"), ts),
                    bet, payout, ts,
                )
                return _json_ok({"sectorIndex": s_idx, "multiplier": mult, "payout": payout, "sectors": sectors, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


async def api_game_upgrader_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    _g, bet = _check_game_bet(cur, u, "upgrader", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                sc = get_sys_config(cur)
                penalty_pct = max(0.0, min(85.0, float(sc.get("upgrader_penalty_pct") if sc.get("upgrader_penalty_pct") is not None else 20.0)))
                game_edge = max(0.0, min(60.0, float(_g.get("house_edge_pct") or sc.get("house_edge_pct") or 8.0)))
                chance = round(max(1.0, min(85.0, float(b.get("chancePct") or 50.0))), 2)
                mult = round(max(1.01, 100.0 / chance), 2)
                # Commission & house edge reduce win probability only; displayed multiplier & green arc stay 100/chance
                base_prob = (chance / 100.0) * (1.0 - penalty_pct / 100.0) * (1.0 - game_edge / 100.0)
                if mult >= 10.0:
                    base_prob *= 0.80
                elif mult >= 5.0:
                    base_prob *= 0.88
                # Strictly zero bait chance in Upgrader above x2.0
                win_prob, bait_ex = smart_compute_game_adjust(u, bet, base_prob, mult, sc, allow_bait=(mult <= 2.0))
                roll = secrets.randbelow(100_000) / 100_000.0
                won = roll < win_prob

                green_deg = round(chance * 3.6, 4)
                margin = min(1.5, green_deg * 0.12, (360.0 - green_deg) * 0.12)
                if won:
                    lo = margin
                    hi = max(lo + 0.2, green_deg - margin)
                else:
                    lo = green_deg + margin
                    hi = max(lo + 0.2, 360.0 - margin)
                landed_deg = round(lo + (secrets.randbelow(10_000) / 10_000.0) * (hi - lo), 2)

                payout = floor_quarter(bet * mult) if won else 0.0
                smart_record_round(cur, uid, bet, payout, sc, bait_ex if won else 0.0)
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                ts = now_ms()
                summary = f"Апгрейдер {chance:.1f}% (x{mult:.2f}) • {'Победа' if won else 'Мимо'}"
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                    VALUES (%s,'upgrader',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                    (uid, bet, mult if won else 0.0, payout, json.dumps({"chancePct": chance, "greenDeg": green_deg, "landedDeg": landed_deg, "penaltyPct": penalty_pct}), summary, ts, ts),
                )
                bal_before = float(u.get("stars_balance") or 0.0)
                u_fresh = apply_wager_settlement(
                    cur, uid, bal_before - bet + payout,
                    float(u.get("wager_locked_stars") or 0.0),
                    parse_hold_buckets(u.get("win_hold_buckets_json"), ts),
                    bet, payout, ts,
                )
                return _json_ok({
                    "won": won,
                    "chancePct": chance,
                    "greenDeg": green_deg,
                    "landedDeg": landed_deg,
                    "multiplier": mult if won else 0.0,
                    "targetMult": mult,
                    "payout": payout,
                    "user": serialize_user(cur, u_fresh),
                })

    return await run_db(_work)


def _mines_mult(safe_picks: int, mines_count: int, house_edge: float) -> float:
    if safe_picks <= 0:
        return 1.0
    m = 1.0
    for i in range(safe_picks):
        rem_total = 25 - i
        rem_safe = 25 - mines_count - i
        if rem_safe <= 0:
            break
        m *= rem_total / rem_safe
    return round(max(1.01, m * (1.0 - house_edge / 100.0)), 2)


async def api_game_mines_start(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    mines_cnt = max(1, min(15, int(b.get("minesCount") or 5)))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    g, bet = _check_game_bet(cur, u, "mines", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                sc = get_sys_config(cur)
                pool = list(range(25))
                bombs = []
                for _ in range(mines_cnt):
                    j = secrets.randbelow(len(pool))
                    bombs.append(pool.pop(j))
                boost_pct = max(-50.0, min(50.0, float(sc.get("lucky_win_boost_pct") or 0.0)))
                smart_on = bool(sc.get("smart_economy_flag", True))
                debt = float(u.get("bait_debt_stars") or 0.0)
                eff_edge = float(g["house_edge_pct"] or 9.0)
                trap_bias = 0.0
                if boost_pct < 0:
                    trap_bias += abs(boost_pct) * 0.006
                elif boost_pct > 0:
                    trap_bias -= boost_pct * 0.004
                if smart_on and debt > 1.0:
                    trap_bias += 0.14
                state = {"mines": sorted(bombs), "minesCount": mines_cnt, "revealed": [], "edge": eff_edge, "trapBias": round(trap_bias, 3)}
                ts = now_ms()
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at)
                    VALUES (%s,'mines',%s,1.0,0,'ACTIVE',%s,'Игра в процессе',%s) RETURNING id""",
                    (uid, bet, json.dumps(state), ts),
                )
                rid = int(cur.fetchone()["id"])
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                new_bal = floor_quarter(max(0.0, float(u.get("stars_balance") or 0.0) - bet))
                cur.execute(f"UPDATE carbonup_profiles SET stars_balance=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (new_bal, uid))
                return _json_ok({"roundId": rid, "minesCount": mines_cnt, "revealed": [], "currentMult": 1.0, "nextMult": _mines_mult(1, mines_cnt, state["edge"]), "user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


async def api_game_mines_reveal(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    cell = int(b.get("cell") or -1)
    if cell < 0 or cell >= 25:
        return _json_err("Неверная клетка")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                cur.execute("SELECT id, status, state_json, bet_stars FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='mines' FOR UPDATE", (rid, uid))
                r = cur.fetchone()
                if not r or r["status"] != "ACTIVE":
                    return _json_err("Раунд завершён")
                st = safe_json_loads(r["state_json"], {})
                bombs = st.get("mines") or []
                rev = st.get("revealed") or []
                if cell in rev:
                    return _json_err("Клетка уже открыта")
                trap_bias = float(st.get("trapBias") or 0.0)
                if trap_bias > 0 and cell not in bombs and len(bombs) < 25 - len(rev):
                    if (secrets.randbelow(1000) / 1000.0) < trap_bias:
                        bombs.pop()
                        bombs.append(cell)
                        bombs.sort()
                        st["mines"] = bombs
                ts = now_ms()
                bet_f = floor_quarter(r["bet_stars"])
                if cell in bombs:
                    smart_record_round(cur, uid, bet_f, 0.0, sc, 0.0)
                    cur.execute(
                        "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, state_json=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                        (json.dumps(st), f"Подрыв на мине (шаг {len(rev)+1})", ts, rid),
                    )
                    u_fresh = _clamp_wager_after_loss(cur, uid, ts)
                    return _json_ok({"hitBomb": True, "cell": cell, "bombs": bombs, "revealed": rev, "multiplier": 0, "payout": 0, "user": serialize_user(cur, u_fresh)})
                rev.append(cell)
                st["revealed"] = rev
                mult = _mines_mult(len(rev), int(st.get("minesCount") or len(bombs)), float(st.get("edge") or 9.0))
                next_m = _mines_mult(len(rev) + 1, int(st.get("minesCount") or len(bombs)), float(st.get("edge") or 9.0))
                auto_win = len(rev) >= (25 - len(bombs))
                payout = 0.0
                if auto_win:
                    payout = floor_quarter(bet_f * mult)
                    smart_record_round(cur, uid, bet_f, payout, sc, 0.0)
                    cur.execute(
                        "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=%s, payout_stars=%s, state_json=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                        (mult, payout, json.dumps(st), f"Все {len(rev)} кристаллов открыты!", ts, rid),
                    )
                    cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                    pr = cur.fetchone() or {}
                    u_fresh = apply_wager_settlement(
                        cur, uid, float(pr.get("stars_balance") or 0.0) + payout,
                        float(pr.get("wager_locked_stars") or 0.0),
                        parse_hold_buckets(pr.get("win_hold_buckets_json"), ts),
                        bet_f, payout, ts,
                    )
                else:
                    cur.execute("UPDATE carbonup_game_rounds SET multiplier=%s, state_json=%s WHERE id=%s", (mult, json.dumps(st), rid))
                    u_fresh = u
                return _json_ok({
                    "hitBomb": False, "cell": cell, "revealed": rev, "currentMult": mult, "nextMult": next_m,
                    "finished": auto_win, "bombs": bombs if auto_win else [], "payout": payout,
                    "user": serialize_user(cur, u_fresh),
                })

    return await run_db(_work)


async def api_game_mines_cashout(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                cur.execute("SELECT id, status, state_json, multiplier, bet_stars FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='mines' FOR UPDATE", (rid, uid))
                r = cur.fetchone()
                if not r or r["status"] != "ACTIVE":
                    return _json_err("Раунд уже завершён")
                st = safe_json_loads(r["state_json"], {})
                rev = st.get("revealed") or []
                if not rev:
                    return _json_err("Откройте хотя бы 1 клетку перед выводом")
                ts = now_ms()
                mult = float(r["multiplier"] or 1.0)
                bet_f = floor_quarter(r["bet_stars"])
                payout = floor_quarter(bet_f * mult)
                smart_record_round(cur, uid, bet_f, payout, sc, 0.0)
                cur.execute(
                    "UPDATE carbonup_game_rounds SET status='FINISHED', payout_stars=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                    (payout, f"Мины: забрано x{mult} ({len(rev)} кл.)", ts, rid),
                )
                cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                pr = cur.fetchone() or {}
                u_fresh = apply_wager_settlement(
                    cur, uid, float(pr.get("stars_balance") or 0.0) + payout,
                    float(pr.get("wager_locked_stars") or 0.0),
                    parse_hold_buckets(pr.get("win_hold_buckets_json"), ts),
                    bet_f, payout, ts,
                )
                return _json_ok({"multiplier": mult, "payout": payout, "bombs": st.get("mines") or [], "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


async def api_game_crash_start(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                uid = int(u["rec_uid"])
                try:
                    g, bet = _check_game_bet(cur, u, "crash", float(b.get("bet") or 0))
                except ValueError as e:
                    return _json_err(str(e))
                sc = get_sys_config(cur)
                edge = max(2.0, min(30.0, float(g["house_edge_pct"] or 8.0)))
                boost_pct = max(-50.0, min(50.0, float(sc.get("lucky_win_boost_pct") or 0.0)))
                smart_on = bool(sc.get("smart_economy_flag", True))
                debt = float(u.get("bait_debt_stars") or 0.0)
                net_p = float(u.get("net_profit_stars") or 0.0)
                bal = float(u.get("stars_balance") or 0.0)
                user_budget = max(0.0, float(u.get("smart_user_budget_stars") or 0.0))
                auto_bait_chance = max(45.0, min(88.0, 80.0 + boost_pct * 0.16))
                bait_trigger = bool(smart_on and debt <= 1.0 and user_budget >= bet * 1.25 and net_p < -bet * 0.5 and (secrets.randbelow(1000) / 10.0) < auto_bait_chance)

                u_rand = (secrets.randbelow(999_999) + 1) / 1_000_000.0
                scale = max(0.45, 1.0 + (boost_pct / 100.0) * 0.7)
                raw_pt = ((1.0 - edge / 100.0) / max(0.03, u_rand)) * scale
                crash_pt = round(max(1.02, min(25.0, _cap_game_multiplier(cur, g, bet, raw_pt))), 2)
                instant_edge = int(round(max(2.0, edge - boost_pct * 0.25)))
                if secrets.randbelow(100) < instant_edge:
                    crash_pt = round(1.01 + secrets.randbelow(12) / 100.0, 2)
                if smart_on:
                    if debt > 1.0:
                        crash_pt = round(min(crash_pt, 1.05 + secrets.randbelow(45) / 100.0), 2)
                    elif bait_trigger:
                        cap_mult = min(2.0, max(1.25, user_budget / max(0.25, bet)))
                        crash_pt = round(max(1.25, min(crash_pt, cap_mult)), 2)
                    elif net_p > bet * 3.0:
                        crash_pt = round(min(crash_pt, 1.55), 2)
                    elif bet * crash_pt > max(bet * 2.0, user_budget):
                        max_allowed = max(1.45, user_budget / max(0.25, bet))
                        crash_pt = round(min(crash_pt, max_allowed), 2)
                raw_auto = str(b.get("autoStop") or "").replace(",", ".").strip()
                try:
                    auto_stop = round(float(raw_auto), 2) if raw_auto else 0.0
                except Exception:
                    auto_stop = 0.0
                if auto_stop < 1.01:
                    auto_stop = 0.0
                elif auto_stop > 100.0:
                    auto_stop = 100.0

                ts = now_ms()
                state = {"crashAt": crash_pt, "startedAt": ts, "baitEligible": bait_trigger, "autoStop": auto_stop}
                cur.execute(
                    """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at)
                    VALUES (%s,'crash',%s,1.0,0,'ACTIVE',%s,'Полёт...',%s) RETURNING id""",
                    (uid, bet, json.dumps(state), ts),
                )
                rid = int(cur.fetchone()["id"])
                track_user_daily_activity_stat(cur, uid, games_add=1, bet_add=bet)
                new_bal = floor_quarter(max(0.0, bal - bet))
                cur.execute(f"UPDATE carbonup_profiles SET stars_balance=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (new_bal, uid))
                return _json_ok({"roundId": rid, "startedAt": ts, "serverNow": ts, "crashAt": crash_pt, "autoStop": auto_stop, "user": serialize_user(cur, cur.fetchone())})

    return await run_db(_work)


def _crash_x_at_elapsed(elapsed_ms: int) -> float:
    return round(math.exp(0.000155 * max(0, elapsed_ms)), 2)


def _settle_crash_win(cur, uid: int, rid: int, bet_f: float, claim_x: float, crash_at: float, st: dict[str, Any], sc: dict[str, Any], ts: int) -> tuple[float, dict[str, Any]]:
    payout = floor_quarter(bet_f * claim_x)
    bait_ex = floor_quarter(max(0.0, payout - bet_f)) if (st.get("baitEligible") and claim_x <= 2.001 and payout > bet_f) else 0.0
    smart_record_round(cur, uid, bet_f, payout, sc, bait_ex)
    cur.execute(
        "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=%s, payout_stars=%s, result_summary=%s, finished_at=%s WHERE id=%s",
        (claim_x, payout, f"Успешный выход на x{claim_x:.2f} (краш x{crash_at:.2f})", ts, rid),
    )
    cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
    pr = cur.fetchone() or {}
    u_fresh = apply_wager_settlement(
        cur, uid, float(pr.get("stars_balance") or 0.0) + payout,
        float(pr.get("wager_locked_stars") or 0.0),
        parse_hold_buckets(pr.get("win_hold_buckets_json"), ts),
        bet_f, payout, ts,
    )
    return payout, u_fresh


async def api_game_crash_check(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                cur.execute("SELECT id, status, state_json, bet_stars, multiplier, payout_stars, created_at FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='crash' FOR UPDATE", (rid, uid))
                r = cur.fetchone()
                if not r:
                    return _json_err("Раунд не найден", 404)
                st = safe_json_loads(r["state_json"], {})
                crash_at = float(st.get("crashAt") or 1.5)
                auto_stop = float(st.get("autoStop") or 0.0)
                started_at = int(st.get("startedAt") or r["created_at"])
                ts = now_ms()
                cur_x = _crash_x_at_elapsed(ts - started_at)
                if r["status"] != "ACTIVE":
                    mult_done = float(r["multiplier"] or 0.0)
                    return _json_ok({"finished": True, "crashed": mult_done == 0.0, "multiplier": mult_done, "crashAt": crash_at, "payout": floor_quarter(r["payout_stars"] or 0)})
                bet_f = floor_quarter(r["bet_stars"])
                if auto_stop >= 1.01 and auto_stop < crash_at and cur_x >= auto_stop:
                    payout, u_fresh = _settle_crash_win(cur, uid, rid, bet_f, auto_stop, crash_at, st, sc, ts)
                    return _json_ok({"finished": True, "crashed": False, "multiplier": auto_stop, "crashAt": crash_at, "currentX": auto_stop, "payout": payout, "user": serialize_user(cur, u_fresh)})
                if cur_x >= crash_at:
                    smart_record_round(cur, uid, bet_f, 0.0, sc, 0.0)
                    cur.execute(
                        "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, result_summary=%s, finished_at=%s WHERE id=%s",
                        (f"Краш на x{crash_at:.2f}", ts, rid),
                    )
                    u_fresh = _clamp_wager_after_loss(cur, uid, ts)
                    return _json_ok({"finished": True, "crashed": True, "crashAt": crash_at, "currentX": crash_at, "payout": 0, "user": serialize_user(cur, u_fresh)})
                return _json_ok({"finished": False, "crashed": False, "currentX": cur_x})

    return await run_db(_work)


async def api_game_crash_cashout(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    is_auto = bool(b.get("auto", False))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                cur.execute("SELECT id, status, state_json, bet_stars, multiplier, payout_stars, created_at FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='crash' FOR UPDATE", (rid, uid))
                r = cur.fetchone()
                if not r:
                    return _json_err("Раунд не найден", 404)
                st = safe_json_loads(r["state_json"], {})
                crash_at = float(st.get("crashAt") or 1.5)
                auto_stop = float(st.get("autoStop") or 0.0)
                if r["status"] != "ACTIVE":
                    mult_done = float(r.get("multiplier") or 0.0)
                    if mult_done > 0.0:
                        cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                        u_now = cur.fetchone() or u
                        return _json_ok({"crashed": False, "multiplier": mult_done, "crashAt": crash_at, "payout": floor_quarter(r.get("payout_stars") or 0), "user": serialize_user(cur, u_now)})
                    return _json_err("Полёт уже завершён")
                started_at = int(st.get("startedAt") or r["created_at"])
                ts = now_ms()
                server_x = _crash_x_at_elapsed(ts - started_at)
                bet_f = floor_quarter(r["bet_stars"])

                # If autoStop was locked at round start and is strictly below crashAt,
                # server honors autoStop even if HTTP cashout arrived late due to network/frame lag.
                auto_valid = bool(auto_stop >= 1.01 and auto_stop < crash_at)
                if auto_valid and (server_x >= crash_at or (is_auto and server_x >= max(1.00, auto_stop - 0.03))):
                    claim_x = auto_stop
                elif server_x >= crash_at:
                    smart_record_round(cur, uid, bet_f, 0.0, sc, 0.0)
                    cur.execute(
                        "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, result_summary=%s, finished_at=%s WHERE id=%s",
                        (f"Не успели! Краш на x{crash_at:.2f}", ts, rid),
                    )
                    u_fresh = _clamp_wager_after_loss(cur, uid, ts)
                    return _json_ok({"crashed": True, "crashAt": crash_at, "payout": 0, "user": serialize_user(cur, u_fresh)})
                else:
                    req_x = float(b.get("claimX") or server_x)
                    target_x = auto_stop if (auto_valid and req_x >= auto_stop) else req_x
                    claim_x = max(1.01, min(server_x, target_x))
                payout, u_fresh = _settle_crash_win(cur, uid, rid, bet_f, claim_x, crash_at, st, sc, ts)
                return _json_ok({"crashed": False, "multiplier": claim_x, "crashAt": crash_at, "payout": payout, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


# ---- Support, Warnings & Notices ----
async def api_support_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute(
                    """SELECT t.id, t.ticket_kind, t.subject, t.message_text, t.status, t.reply_text,
                        t.hide_admin_nick, t.admin_name, t.has_media_flag, t.media_name, t.created_at, t.updated_at,
                        p.vip_flag, p.premium_until_ms, p.rank_badge, p.perms_json
                    FROM carbonup_support_tickets t
                    LEFT JOIN carbonup_profiles p ON p.rec_uid=t.user_id
                    WHERE t.user_id=%s ORDER BY t.updated_at DESC LIMIT 30""",
                    (u["rec_uid"],),
                )
                tickets = [
                    {
                        "id": int(t["id"]), "ticketKind": t["ticket_kind"], "subject": t["subject"],
                        "messageText": t["message_text"], "status": t["status"], "replyText": t["reply_text"],
                        "adminName": "" if t["hide_admin_nick"] else t["admin_name"],
                        "hasMedia": bool(t.get("has_media_flag")), "mediaName": t.get("media_name") or "",
                        "priority": is_user_premium_active(t) or bool(parse_user_perms(t).get("vipSupportPriority")),
                        "createdAt": t["created_at"], "updatedAt": t["updated_at"],
                    }
                    for t in cur.fetchall()
                ]
                return _json_ok({"tickets": tickets})

    return await run_db(_work)


async def api_support_create(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    subject = str(b.get("subject") or "Обращение в поддержку").strip()[:100]
    msg = str(b.get("message") or "").strip()[:2000]
    kind = str(b.get("ticketKind") or "SUPPORT").upper()
    media_b64 = str(b.get("mediaBase64") or "").strip()
    media_name = str(b.get("mediaName") or "").strip()[:120]
    if len(media_b64) > 4_000_000:
        return _json_err("Прикреплённое изображение слишком большое")
    if len(msg) < 3:
        return _json_err("Опишите вопрос подробнее")
    ts = now_ms()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute(
                    """INSERT INTO carbonup_support_tickets
                    (user_id, ticket_kind, subject, message_text, media_b64, media_name, has_media_flag, status, created_at, updated_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,'PENDING',%s,%s) RETURNING id""",
                    (u["rec_uid"], kind, subject, msg, media_b64, media_name, bool(media_b64), ts, ts),
                )
                return _json_ok({"ticketId": int(cur.fetchone()["id"])})

    return await run_db(_work)


async def api_support_media(request: web.Request) -> web.Response:
    tid = int(request.match_info.get("tid", 0))

    def _work() -> tuple[Optional[str], int]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("SELECT user_id, media_b64 FROM carbonup_support_tickets WHERE id=%s", (tid,))
                t = cur.fetchone()
                if not t or not t.get("media_b64"):
                    return None, 404
                is_staff = has_admin_perm(u, "manageSupport")
                if int(t["user_id"]) != int(u["rec_uid"]) and not is_staff:
                    return None, 403
                return str(t["media_b64"]), 200

    raw, st_code = await run_db(_work)
    if st_code != 200 or not raw:
        return web.Response(status=st_code)
    if raw.startswith("data:"):
        m = re.match(r"data:([^;]+);base64,(.*)", raw, re.S)
        if m:
            return web.Response(body=base64.b64decode(m.group(2)), content_type=m.group(1), headers={"Cache-Control": "private, max-age=300"})
    return web.Response(body=MINI_PNG_ICON, content_type="image/png")


async def api_support_claim(request: web.Request) -> web.Response:
    tid = int(request.match_info.get("tid", 0))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageSupport")
                cur.execute("SELECT status FROM carbonup_support_tickets WHERE id=%s", (tid,))
                t = cur.fetchone()
                if not t:
                    return _json_err("Тикет не найден", 404)
                st_out = t["status"]
                if t["status"] == "PENDING":
                    aname = (f"{u.get('title_first') or ''} {u.get('title_last') or ''}").strip() or u["entry_tag"]
                    cur.execute(
                        "UPDATE carbonup_support_tickets SET status='IN_REVIEW', admin_id=%s, admin_name=%s, updated_at=%s WHERE id=%s RETURNING status",
                        (u["rec_uid"], aname, now_ms(), tid),
                    )
                    st_out = (cur.fetchone() or {}).get("status", "IN_REVIEW")
                return _json_ok({"status": st_out})

    return await run_db(_work)


async def api_warnings_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute(
                    """SELECT w.id, w.reason, w.created_at, a.entry_tag AS issuer_tag, a.title_first AS issuer_fn
                    FROM carbonup_user_warnings w LEFT JOIN carbonup_profiles a ON a.rec_uid=w.admin_id
                    WHERE w.user_id=%s ORDER BY w.created_at DESC LIMIT 30""",
                    (u["rec_uid"],),
                )
                rows = [
                    {
                        "id": int(w["id"]),
                        "reason": w["reason"],
                        "issuer": w.get("issuer_fn") or (f"@{w['issuer_tag']}" if w.get("issuer_tag") else "Администратор"),
                        "createdAt": w["created_at"],
                    }
                    for w in cur.fetchall()
                ]
                return _json_ok({"warnings": rows})

    return await run_db(_work)


async def api_notices_my(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("SELECT id, title, body, kind, seen_flag, created_at FROM carbonup_user_notices WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (u["rec_uid"],))
                rows = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "seen": bool(n["seen_flag"]), "createdAt": n["created_at"]} for n in cur.fetchall()]
                return _json_ok({"notices": rows})

    return await run_db(_work)


async def api_notices_mark_seen(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("UPDATE carbonup_user_notices SET seen_flag=TRUE WHERE user_id=%s", (u["rec_uid"],))
                return _json_ok({"ok": True})

    return await run_db(_work)


async def api_notices_ack(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    ids = b.get("ids") if isinstance(b.get("ids"), list) else None

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                if ids:
                    clean_ids = [int(x) for x in ids if str(x).isdigit()]
                    if clean_ids:
                        cur.execute("UPDATE carbonup_user_notices SET seen_flag=TRUE WHERE user_id=%s AND id = ANY(%s)", (u["rec_uid"], clean_ids))
                else:
                    cur.execute("UPDATE carbonup_user_notices SET seen_flag=TRUE WHERE user_id=%s", (u["rec_uid"],))
                return _json_ok({"ok": True})

    return await run_db(_work)


async def api_calendar_claim(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _active_ban_check(u)
                _check_maintenance(cur, u)
                uid = int(u["rec_uid"])
                sc = get_sys_config(cur)
                cal_cfg = normalize_calendar_config(sc.get("calendar_config_json"))
                if not cal_cfg.get("enabled", True):
                    return _json_err("Календарь наград сейчас отключён")
                days = cal_cfg.get("days") or []
                if not days:
                    return _json_err("Награды календаря ещё не настроены")
                prog = normalize_calendar_progress(u, cal_cfg)
                if prog["claimedToday"]:
                    return _json_err("Сегодняшняя награда уже получена")
                next_idx = prog["claimedStep"]
                if next_idx >= len(days):
                    next_idx = 0
                step = days[next_idx]
                missing = []
                if prog["todayActiveSec"] < int(step["minTimeSec"]):
                    missing.append(f"время {prog['todayActiveSec']}/{int(step['minTimeSec'])} сек.")
                if prog["todayTopupRub"] < float(step["minTopupRub"]):
                    missing.append(f"пополнение {prog['todayTopupRub']}/{float(step['minTopupRub'])} ₽")
                if prog["todayGamesCount"] < int(step["minGamesCount"]):
                    missing.append(f"игр {prog['todayGamesCount']}/{int(step['minGamesCount'])}")
                if prog["todayGameBetStars"] < float(step["minGameBetStars"]):
                    missing.append(f"оборот {prog['todayGameBetStars']}/{float(step['minGameBetStars'])} ⭐")
                if missing:
                    return _json_err("Условия не выполнены: " + ", ".join(missing))

                rt = str(step.get("rewardType") or "STARS").upper()
                sval = floor_quarter(max(0.0, float(step.get("starsValue") or 0.0)))
                pdays = int(step.get("premDays") or 0)
                gslug = str(step.get("giftSlug") or "").strip()
                ts = now_ms()
                today = msk_today_str()

                if rt == "PREMIUM":
                    grant_premium_days(cur, uid, -1 if pdays < 0 else max(1, pdays))
                    apply_economy_outflow(cur, sval, "CALENDAR", uid, f"Календарь День {step['day']}")
                elif rt == "GIFT":
                    preset = ALL_GIFT_PRESETS.get(gslug) or {}
                    ptype = "NFT_GIFT" if any(g["slug"] == gslug for g in TG_NFT_GIFTS) else "REGULAR_GIFT"
                    img_u = str(step.get("imageUrl") or "") or (f"/api/gift-art/{gslug}" if gslug else "/api/gift-art/reg_bear")
                    rarity = str(preset.get("rarity") or "COMMON")
                    gift_title = str(preset.get("title") or step.get("title") or "Подарок")
                    cur.execute(
                        """INSERT INTO carbonup_user_inventory
                        (user_id, case_id, prize_id, prize_type, gift_slug, title, rarity, stars_value, locked_stars, unlock_at_ms, image_url, status, created_at, updated_at)
                        VALUES (%s,0,0,%s,%s,%s,%s,%s,%s,%s,%s,'HELD',%s,%s)""",
                        (uid, ptype, gslug, gift_title, rarity, sval, sval, hour_unlock_ms(ts), img_u, ts, ts),
                    )
                    cache_del("inv_liability_stars")
                else:
                    cur.execute(
                        "UPDATE carbonup_profiles SET stars_balance=stars_balance+%s, wager_locked_stars=wager_locked_stars+%s WHERE rec_uid=%s",
                        (sval, sval, uid),
                    )
                    apply_economy_inflow(cur, sval, "CALENDAR_BONUS", uid, f"Календарь День {step['day']}")

                new_prog = {"claimedStep": next_idx + 1, "lastClaimDate": today}
                cur.execute(
                    f"UPDATE carbonup_profiles SET calendar_progress_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
                    (json.dumps(new_prog), uid),
                )
                u_fresh = cur.fetchone()
                return _json_ok({"reward": step, "user": serialize_user(cur, u_fresh)})

    return await run_db(_work)


# ---- In-App Mini-Admin Handlers ----
_MINI_USERS_COLS = (
    "rec_uid, entry_tag, title_first, rank_badge, hide_role_prefix, perms_json, "
    "vip_flag, premium_until_ms, stars_balance, has_avatar_flag, avatar_accent, "
    "nick_color_1, nick_color_2, tg_username, ban_flag, ban_until_ms, "
    "online_flag, last_seen_at, tg_last_seen_at"
)


async def api_ma_users(request: web.Request) -> web.Response:
    q = str(request.query.get("q") or "").strip().lower()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageUsers")
                if q:
                    cur.execute(
                        f"""SELECT {_MINI_USERS_COLS} FROM carbonup_profiles
                        WHERE LOWER(entry_tag) LIKE %s OR LOWER(title_first) LIKE %s
                           OR LOWER(COALESCE(tg_username,'')) LIKE %s OR CAST(rec_uid AS TEXT)=%s OR UPPER(guard_code)=%s
                        ORDER BY online_flag DESC, last_seen_at DESC, rec_uid DESC LIMIT 60""",
                        (f"%{q}%", f"%{q}%", f"%{q.lstrip('@')}%", q, q.upper()),
                    )
                else:
                    cur.execute(f"SELECT {_MINI_USERS_COLS} FROM carbonup_profiles ORDER BY online_flag DESC, last_seen_at DESC, rec_uid DESC LIMIT 60")
                rows = cur.fetchall()
                if not rows:
                    return _json_ok({"users": []})

                ts_now = now_ms()
                out_users: list[dict[str, Any]] = []
                for r in rows:
                    uid_r = int(r["rec_uid"])
                    role = str(r.get("rank_badge") or "USER").upper()
                    is_adm = role == "ADMIN"
                    is_mod = role == "MODERATOR"
                    perms = parse_user_perms(r)
                    fn = str(r.get("title_first") or "").strip()
                    ban_until = r.get("ban_until_ms")
                    is_banned = bool(r.get("ban_flag")) and (not ban_until or int(ban_until) > ts_now)
                    has_av = bool(r.get("has_avatar_flag"))
                    last_seen = int(r.get("last_seen_at") or 0)
                    cp_cnt = (
                        len([k for k in DEFAULT_PERMS if isinstance(DEFAULT_PERMS.get(k), bool) and k not in ("canBypassMaintenance", "muteUsers")])
                        if is_adm
                        else sum(1 for k, v in perms.items() if isinstance(DEFAULT_PERMS.get(k), bool) and k not in ("canBypassMaintenance", "muteUsers") and bool(v))
                    )
                    out_users.append({
                        "id": uid_r,
                        "login": r["entry_tag"],
                        "firstName": fn,
                        "fullName": fn or r["entry_tag"],
                        "role": role,
                        "isAdmin": is_adm,
                        "isModerator": is_mod,
                        "hideRolePrefix": bool(r.get("hide_role_prefix")),
                        "permissions": {
                            "fastConnect": bool(perms.get("fastConnect")),
                            "canBypassMaintenance": bool(perms.get("canBypassMaintenance")),
                        },
                        "customPermsCount": cp_cnt,
                        "isPremium": is_user_premium_active(r),
                        "isPremiumLifetime": is_user_prem_lifetime(r),
                        "stars": floor_quarter(r.get("stars_balance") or 0.0),
                        "avatarUrl": f"/api/media/avatar/{uid_r}" if has_av else "",
                        "hasAvatar": has_av,
                        "avatarAccent": r.get("avatar_accent") or "cyan",
                        "nickColor1": r.get("nick_color_1") or "",
                        "nickColor2": r.get("nick_color_2") or "",
                        "tgUsername": str(r.get("tg_username") or "").strip(),
                        "tgLastSeenAt": int(r.get("tg_last_seen_at") or 0),
                        "isBanned": is_banned,
                        "online": bool(r.get("online_flag")) and (ts_now - last_seen < 90_000),
                        "lastSeenAt": last_seen,
                    })
                return _json_ok({"users": out_users})

    return await run_db(_work)


async def api_ma_user_audit(request: web.Request) -> web.Response:
    target_uid = int(request.match_info.get("uid", 0))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageUsers")
                can_logs = has_admin_perm(u, "viewUserLogs")
                can_wifi = has_admin_perm(u, "viewWifiLogs")
                cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
                tu_row = cur.fetchone()
                if not tu_row:
                    return _json_err("Пользователь не найден", 404)
                tu = dict(tu_row)

                tg_uid_val = tu.get("tg_user_id")
                if tg_uid_val:
                    cur.execute(
                        "SELECT tg_user_id, username, first_name, last_name, first_seen_at, last_seen_at FROM carbonup_bot_users WHERE tg_user_id=%s OR linked_uid=%s ORDER BY last_seen_at DESC LIMIT 1",
                        (int(tg_uid_val), target_uid),
                    )
                else:
                    cur.execute(
                        "SELECT tg_user_id, username, first_name, last_name, first_seen_at, last_seen_at FROM carbonup_bot_users WHERE linked_uid=%s ORDER BY last_seen_at DESC LIMIT 1",
                        (target_uid,),
                    )
                bu = cur.fetchone() or {}
                eff_tg_uid = int(tu.get("tg_user_id") or bu.get("tg_user_id") or 0)
                tg_msg_cnt = 0
                if eff_tg_uid:
                    cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_bot_messages WHERE tg_user_id=%s", (eff_tg_uid,))
                    tg_msg_cnt = int((cur.fetchone() or {}).get("cnt") or 0)
                if int(bu.get("last_seen_at") or 0) > int(tu.get("tg_last_seen_at") or 0):
                    tu["tg_last_seen_at"] = int(bu["last_seen_at"])
                if not int(tu.get("tg_first_seen_at") or 0) and int(bu.get("first_seen_at") or 0):
                    tu["tg_first_seen_at"] = int(bu["first_seen_at"])
                if not str(tu.get("tg_username") or "").strip() and str(bu.get("username") or "").strip():
                    tu["tg_username"] = str(bu["username"]).strip()

                sc = get_sys_config(cur)
                spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
                s_xtr = max(0.0001, float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR))
                pm = _compute_users_profit_map(cur, [target_uid], spr, s_xtr).get(target_uid, {})

                cur.execute("SELECT COUNT(*) AS batches, COALESCE(SUM(qty),0) AS opened, COALESCE(SUM(total_cost),0) AS spent, COALESCE(SUM(total_value),0) AS won_val FROM carbonup_case_openings WHERE user_id=%s", (target_uid,))
                c_agg = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(bet_stars),0) AS bet_sum, COALESCE(SUM(payout_stars),0) AS pay_sum, SUM(CASE WHEN payout_stars > bet_stars THEN 1 ELSE 0 END) AS wins_cnt FROM carbonup_game_rounds WHERE user_id=%s AND status='FINISHED'", (target_uid,))
                g_agg = cur.fetchone() or {}
                cur.execute(
                    """SELECT
                        COUNT(*) FILTER (WHERE status='HELD') AS held_cnt,
                        COALESCE(SUM(stars_value) FILTER (WHERE status='HELD'), 0) AS held_val,
                        COUNT(*) FILTER (WHERE status='SOLD') AS sold_cnt,
                        COUNT(*) FILTER (WHERE status='WITHDRAWN') AS wd_cnt
                    FROM carbonup_user_inventory WHERE user_id=%s""",
                    (target_uid,),
                )
                i_agg = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(stars_amount),0) AS amt FROM carbonup_withdrawals WHERE user_id=%s AND status='PENDING'", (target_uid,))
                w_pend = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_profiles WHERE referred_by_uid=%s", (target_uid,))
                inv_refs = int((cur.fetchone() or {}).get("cnt") or 0)
                ref_by_info = None
                if tu.get("referred_by_uid"):
                    cur.execute("SELECT rec_uid, entry_tag, title_first FROM carbonup_profiles WHERE rec_uid=%s", (int(tu["referred_by_uid"]),))
                    rb = cur.fetchone()
                    if rb:
                        ref_by_info = {"id": int(rb["rec_uid"]), "login": rb["entry_tag"], "firstName": rb.get("title_first") or ""}
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_user_sessions WHERE user_id=%s AND expires_at > %s", (target_uid, now_ms()))
                sess_cnt = int((cur.fetchone() or {}).get("cnt") or 0)

                if can_logs:
                    cur.execute("SELECT id, title, prize_type, stars_value, status, created_at FROM carbonup_user_inventory WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
                    inv = [{"id": r["id"], "title": r["title"], "prizeType": r["prize_type"], "starsValue": float(r["stars_value"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT id, game_key, bet_stars, multiplier, payout_stars, result_summary, created_at FROM carbonup_game_rounds WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
                    games = [{"id": r["id"], "gameKey": r["game_key"], "bet": float(r["bet_stars"]), "multiplier": float(r["multiplier"]), "payout": float(r["payout_stars"]), "summary": r["result_summary"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT id, kind, gift_title, stars_amount, target_address, status, created_at FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
                    wds = [{"id": r["id"], "kind": r["kind"], "giftTitle": r["gift_title"], "starsAmount": float(r["stars_amount"]), "targetAddress": r["target_address"], "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT id, reason, created_at FROM carbonup_user_warnings WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (target_uid,))
                    warns = [{"id": r["id"], "reason": r["reason"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT field_name, old_val, new_val, changed_at FROM carbonup_profile_changes WHERE user_id=%s ORDER BY changed_at DESC LIMIT 25", (target_uid,))
                    changes = [{"field": r["field_name"], "oldVal": r["old_val"], "newVal": r["new_val"], "changedAt": r["changed_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT pay_code, item_kind, stars_amount, credited_stars, status, created_at FROM carbonup_stars_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 25", (target_uid,))
                    stars_ords = [{"payCode": r["pay_code"], "itemKind": r["item_kind"], "starsAmount": r["stars_amount"], "creditedStars": float(r["credited_stars"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT id, item_kind, gram_amount, rub_amount, credited_stars, status, created_at FROM carbonup_crypto_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 25", (target_uid,))
                    gram_ords = [{"id": r["id"], "itemKind": r["item_kind"], "gramAmount": float(r["gram_amount"]), "rubAmount": float(r["rub_amount"]), "creditedStars": float(r["credited_stars"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
                    cur.execute("SELECT id, case_id, case_title, qty, total_cost, total_value, drops_json, created_at FROM carbonup_case_openings WHERE user_id=%s ORDER BY created_at DESC LIMIT 35", (target_uid,))
                    case_openings = [
                        {
                            "id": int(r["id"]), "caseId": int(r["case_id"]), "caseTitle": r["case_title"],
                            "qty": int(r["qty"]), "totalCost": round(float(r["total_cost"] or 0.0), 2),
                            "totalValue": round(float(r["total_value"] or 0.0), 2),
                            "drops": safe_json_loads(r.get("drops_json"), []), "createdAt": r["created_at"],
                        }
                        for r in cur.fetchall()
                    ]
                else:
                    inv, games, wds, warns, changes, stars_ords, gram_ords, case_openings = [], [], [], [], [], [], [], []

                u_ser = serialize_user(cur, tu, include_admin_meta=True)
                if not can_wifi:
                    u_ser["lastIp"] = ""
                    u_ser["lastWifi"] = ""
                return _json_ok({
                    "user": u_ser,
                    "logsRestricted": not can_logs,
                    "wifiRestricted": not can_wifi,
                    "stats": {
                        "topupRub": float(pm.get("topupRub") or 0.0),
                        "topupStars": float(pm.get("topupStars") or 0.0),
                        "approvedWdStars": float(pm.get("approvedWdStars") or 0.0),
                        "pendingWdCount": int(w_pend.get("cnt") or 0),
                        "pendingWdStars": round(float(w_pend.get("amt") or 0.0), 2),
                        "profitScoreStars": float(pm.get("profitScoreStars") or 0.0),
                        "profitScoreRub": float(pm.get("profitScoreRub") or 0.0),
                        "casesOpened": int(c_agg.get("opened") or 0),
                        "caseBatches": int(c_agg.get("batches") or 0),
                        "casesSpentStars": round(float(c_agg.get("spent") or 0.0), 2),
                        "casesWonStars": round(float(c_agg.get("won_val") or 0.0), 2),
                        "gamesCount": int(g_agg.get("cnt") or 0),
                        "gamesWins": int(g_agg.get("wins_cnt") or 0),
                        "gamesBetStars": round(float(g_agg.get("bet_sum") or 0.0), 2),
                        "gamesPayoutStars": round(float(g_agg.get("pay_sum") or 0.0), 2),
                        "invHeldCount": int(i_agg.get("held_cnt") or 0),
                        "invHeldStars": round(float(i_agg.get("held_val") or 0.0), 2),
                        "invSoldCount": int(i_agg.get("sold_cnt") or 0),
                        "invWithdrawnCount": int(i_agg.get("wd_cnt") or 0),
                        "invitedCount": inv_refs,
                        "referredBy": ref_by_info,
                        "sessionsCount": sess_cnt,
                    },
                    "telegram": {
                        "linked": bool(tu.get("tg_user_id") or bu.get("tg_user_id")),
                        "tgUserId": tu.get("tg_user_id") or bu.get("tg_user_id"),
                        "tgUsername": str(tu.get("tg_username") or bu.get("username") or "").strip(),
                        "tgFirstName": str(bu.get("first_name") or "").strip(),
                        "tgLastName": str(bu.get("last_name") or "").strip(),
                        "tgFirstSeenAt": int(tu.get("tg_first_seen_at") or bu.get("first_seen_at") or 0),
                        "tgLastSeenAt": int(tu.get("tg_last_seen_at") or bu.get("last_seen_at") or 0),
                        "messagesCount": tg_msg_cnt,
                    },
                    "inventory": inv,
                    "games": games,
                    "caseOpenings": case_openings,
                    "withdrawals": wds,
                    "warnings": warns,
                    "changes": changes,
                    "network": {
                        "deviceModel": tu.get("device_model") or "",
                        "deviceOs": tu.get("device_os") or "",
                        "lastIp": (tu.get("last_ip") or "") if can_wifi else "",
                        "lastWifi": (tu.get("last_wifi_ssid") or "") if can_wifi else "",
                        "wifiHistory": safe_json_loads(tu.get("wifi_history_json"), []) if can_wifi else [],
                        "sessionsCount": sess_cnt,
                        "lastLoginAt": int(tu.get("last_login_at") or 0),
                        "miniAppLastSeenAt": int(tu.get("last_seen_at") or 0),
                        "miniAppOnline": bool(tu.get("online_flag")) and (now_ms() - int(tu.get("last_seen_at") or 0) < 90_000),
                        "todayActiveSec": int(tu.get("today_active_sec") or 0) if str(tu.get("today_active_date") or "") == msk_today_str() else 0,
                    },
                    "starsOrders": stars_ords,
                    "gramOrders": gram_ords,
                })

    return await run_db(_work)


async def api_ma_user_action(request: web.Request) -> web.Response:
    target_uid = int(request.match_info.get("uid", 0))
    b = safe_json_loads(await request.text(), {})
    action = str(b.get("action") or "")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                cur.execute("SELECT rec_uid, rank_badge, perms_json FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
                target_row = cur.fetchone()
                if not target_row:
                    return _json_err("Пользователь не найден", 404)
                is_adm = str(u.get("rank_badge") or "").upper() == "ADMIN"
                target_is_adm = str(target_row.get("rank_badge") or "").upper() == "ADMIN"
                perms = parse_user_perms(u)

                if not is_adm and target_is_adm:
                    return _json_err("Изменять аккаунт Администратора может только Администратор", 403)

                tu_fresh = None
                if action == "stars":
                    _require_admin_perm(u, "grantStars")
                    raw_d = float(b.get("delta") or 0.0)
                    delta = floor_quarter(raw_d) if raw_d >= 0 else -floor_quarter(abs(raw_d))
                    if not is_adm and abs(delta) > float(perms.get("maxGrantStars") or 500):
                        return _json_err("Превышен лимит выдачи/списания ⭐")
                    cur.execute("SELECT stars_balance, wager_locked_stars, win_hold_buckets_json FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (target_uid,))
                    pr_t = cur.fetchone() or {}
                    ts = now_ms()
                    bal_t = floor_quarter(pr_t.get("stars_balance") or 0.0)
                    locked_t = min(bal_t, floor_quarter(pr_t.get("wager_locked_stars") or 0.0))
                    new_bal_t = floor_quarter(max(0.0, bal_t + delta))
                    if delta > 0:
                        new_locked_t = min(new_bal_t, floor_quarter(locked_t + delta))
                    else:
                        new_locked_t = min(new_bal_t, locked_t)
                    free_t = floor_quarter(max(0.0, new_bal_t - new_locked_t))
                    buckets_t = trim_hold_buckets(parse_hold_buckets(pr_t.get("win_hold_buckets_json"), ts), free_t)
                    cur.execute(
                        f"UPDATE carbonup_profiles SET stars_balance=%s, wager_locked_stars=%s, win_hold_buckets_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}",
                        (new_bal_t, new_locked_t, json.dumps(buckets_t), target_uid),
                    )
                    tu_fresh = cur.fetchone()
                    if delta > 0:
                        apply_economy_inflow(
                            cur,
                            delta,
                            "ADMIN_ADJUST",
                            target_uid,
                            f"Выдача админом @{u['entry_tag']}",
                        )
                    elif delta < 0:
                        log_economy_ledger(
                            cur,
                            "ADMIN_ADJUST",
                            "OUTFLOW",
                            abs(delta),
                            0.0,
                            target_uid,
                            f"Списание админом @{u['entry_tag']}",
                        )
                elif action == "premium":
                    _require_admin_perm(u, "grantPremium")
                    days = int(b.get("days") or 0)
                    if days == 0:
                        cur.execute(f"UPDATE carbonup_profiles SET vip_flag=FALSE, premium_until_ms=NULL WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (target_uid,))
                        tu_fresh = cur.fetchone()
                    else:
                        if not is_adm and (days < 0 or days > int(perms.get("maxGrantPremDays") or 30)):
                            return _json_err("Превышен лимит дней Premium")
                        grant_premium_days(cur, target_uid, days)
                elif action == "role":
                    _require_admin_perm(u, "manageRoles")
                    new_role = str(b.get("role") or "USER").upper()
                    if new_role not in ("USER", "MODERATOR", "ADMIN"):
                        new_role = "USER"
                    if not is_adm and new_role == "ADMIN":
                        return _json_err("Назначать роль ADMIN может только Администратор", 403)
                    cur.execute(f"UPDATE carbonup_profiles SET rank_badge=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (new_role, target_uid))
                    tu_fresh = cur.fetchone()
                    cache_del("admin_claimable")
                elif action == "perms":
                    _require_admin_perm(u, "managePermissions")
                    raw_p = b.get("permissions") if isinstance(b.get("permissions"), dict) else {}
                    p = normalize_perms_dict(raw_p)
                    if not is_adm:
                        old_p = parse_user_perms(target_row)
                        for protected_k in ("manageRoles", "managePermissions", "manageSpecial"):
                            if bool(p.get(protected_k)) != bool(old_p.get(protected_k)):
                                return _json_err("Выдавать права на роли, доступ и спец.действия может только Администратор", 403)
                            p[protected_k] = bool(old_p.get(protected_k))
                    cur.execute(f"UPDATE carbonup_profiles SET perms_json=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (json.dumps(p), target_uid))
                    tu_fresh = cur.fetchone()
                    cache_del("admin_claimable")
                elif action == "warn":
                    _require_admin_perm(u, "warnUsers")
                    reason = str(b.get("reason") or "Нарушение правил").strip()[:240]
                    cur.execute("INSERT INTO carbonup_user_warnings (user_id, admin_id, reason, created_at) VALUES (%s,%s,%s,%s)", (target_uid, u["rec_uid"], reason, now_ms()))
                    create_notice(cur, target_uid, "Предупреждение", reason, "WARN")
                    cur.execute(f"UPDATE carbonup_profiles SET warnings_count=warnings_count+1 WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (target_uid,))
                    tu_fresh = cur.fetchone()
                elif action == "ban":
                    _require_admin_perm(u, "banUsers")
                    hours = int(b.get("hours") or 0)
                    reason = str(b.get("reason") or "Блокировка").strip()[:240]
                    if hours < 0:
                        cur.execute(f"UPDATE carbonup_profiles SET ban_flag=FALSE, ban_reason=NULL, ban_until_ms=NULL WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (target_uid,))
                    else:
                        max_bh = int(perms.get("maxBanHours") or 168)
                        if not is_adm and (hours == 0 or hours > max_bh):
                            return _json_err(f"Ваш лимит бана — до {max_bh} ч.")
                        until = None if hours == 0 else (now_ms() + hours * 3_600_000)
                        cur.execute(f"UPDATE carbonup_profiles SET ban_flag=TRUE, ban_reason=%s, ban_until_ms=%s WHERE rec_uid=%s RETURNING {PROFILE_COLS}", (reason, until, target_uid))
                    tu_fresh = cur.fetchone()
                if tu_fresh is None:
                    cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
                    tu_fresh = cur.fetchone()
                return _json_ok({"user": serialize_user(cur, tu_fresh, include_admin_meta=has_admin_perm(u, "viewWifiLogs"))})

    return await run_db(_work)


async def api_ma_case_save(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    cid = int(b.get("id") or 0)
    title = str(b.get("title") or "").strip()[:60]
    subtitle = str(b.get("subtitle") or "").strip()[:140]
    badge = str(b.get("badgeText") or "").strip()[:16]
    badge_color = clean_hex(b.get("badgeColor")) or "#FFC107"
    price = max(0.25, floor_quarter(b.get("priceStars") or 25.0))
    price_disc = max(0.0, min(60.0, float(b.get("priceDiscountPct") if b.get("priceDiscountPct") is not None else DEFAULT_GIFT_CASE_DISCOUNT_PCT)))
    accent = clean_hex(b.get("accentColor")) or "#22D3EE"
    img_url = str(b.get("imageUrl") or "").strip() or "/api/gift-art/case_neon_start"
    is_active = bool(b.get("isActive", True))
    sort_order = int(b.get("sortOrder") or 10)
    prizes = b.get("prizes") if isinstance(b.get("prizes"), list) else []
    if not title:
        return _json_err("Укажите название кейса")

    def _work() -> web.Response:
        nonlocal cid
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageCases")
                if cid > 0:
                    cur.execute(
                        """UPDATE carbonup_cases SET title=%s, subtitle=%s, badge_text=%s, badge_color=%s, price_stars=%s, accent_color=%s, image_url=%s, price_discount_pct=%s, is_active=%s, sort_order=%s WHERE id=%s""",
                        (title, subtitle, badge, badge_color, price, accent, img_url, price_disc, is_active, sort_order, cid),
                    )
                    cur.execute("DELETE FROM carbonup_case_prizes WHERE case_id=%s", (cid,))
                else:
                    cur.execute(
                        """INSERT INTO carbonup_cases (title, subtitle, badge_text, badge_color, price_stars, accent_color, image_url, price_discount_pct, is_active, sort_order, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                        (title, subtitle, badge, badge_color, price, accent, img_url, price_disc, is_active, sort_order, now_ms()),
                    )
                    cid = int(cur.fetchone()["id"])
                for p in prizes:
                    pt = str(p.get("prizeType") or "REGULAR_GIFT").upper()
                    gslug = str(p.get("giftSlug") or "").strip()
                    ptitle = str(p.get("title") or "Приз").strip()[:80]
                    prarity = str(p.get("rarity") or "COMMON").upper()
                    manual_val = floor_quarter(max(0.0, float(p.get("starsValue") or 15.0)))
                    psval = floor_quarter(compute_case_prize_stars(pt, gslug, manual_val, price_disc))
                    pprem = int(p.get("premDays") or 0)
                    pw = max(0.000001, float(p.get("weight") if p.get("weight") is not None else 100.0))
                    pdd = bool(p.get("dropDisabled", False))
                    pimg = str(p.get("imageUrl") or "").strip() or (f"/api/gift-art/{gslug}" if gslug else "/api/gift-art/stars_pack")
                    cur.execute(
                        """INSERT INTO carbonup_case_prizes (case_id, prize_type, gift_slug, title, rarity, stars_value, prem_days, weight, drop_disabled, image_url)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (cid, pt, gslug, ptitle, prarity, psval, pprem, pw, pdd, pimg),
                    )
                cache_del("cases_bundle")
                return _json_ok({"caseId": cid})

    return await run_db(_work)


async def api_ma_case_delete(request: web.Request) -> web.Response:
    cid = int(request.match_info.get("case_id", 0))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageCases")
                cur.execute("DELETE FROM carbonup_cases WHERE id=%s", (cid,))
                cache_del("cases_bundle")
                return _json_ok({"ok": True})

    return await run_db(_work)


async def api_ma_game_update(request: web.Request) -> web.Response:
    gkey = str(request.match_info.get("game_key", "")).strip()
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageGames")
                st = str(b.get("statusTag") or "ENABLED").upper()
                if st not in ("ENABLED", "RESTRICTED", "HIDDEN"):
                    st = "ENABLED"
                min_b = max(0.25, floor_quarter(b.get("minBet") or 5.0))
                max_b = max(min_b, floor_quarter(b.get("maxBet") or 5000.0))
                cur.execute(
                    """UPDATE carbonup_games SET title=%s, subtitle=%s, status_tag=%s, min_bet=%s, max_bet=%s, house_edge_pct=%s, accent_color=%s, image_url=%s WHERE game_key=%s""",
                    (
                        str(b.get("title") or gkey)[:50],
                        str(b.get("subtitle") or "")[:140],
                        st,
                        min_b,
                        max_b,
                        max(0.0, min(60.0, float(b.get("houseEdgePct") or 8.0))),
                        clean_hex(b.get("accentColor")) or "#22D3EE",
                        str(b.get("imageUrl") or "").strip() or f"/api/gift-art/game_{gkey}",
                        gkey,
                    ),
                )
                cache_del("games_list")
                return _json_ok({"ok": True})

    return await run_db(_work)


async def api_ma_withdrawals_list(request: web.Request) -> web.Response:
    status_filter = str(request.query.get("status") or "PENDING").upper()
    bot_stars = await get_cached_bot_stars()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageWithdrawals")
                sc = get_sys_config(cur)
                spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
                s_xtr = max(0.0001, float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR))
                cur.execute(
                    """SELECT COUNT(*) AS cnt,
                        COALESCE(SUM(stars_amount),0) AS tot_stars,
                        COALESCE(SUM(rub_equiv),0) AS tot_rub,
                        COALESCE(SUM(gram_equiv),0) AS tot_ton
                    FROM carbonup_withdrawals WHERE status='PENDING'"""
                )
                pend_row = cur.fetchone() or {}
                cur.execute(
                    """SELECT kind, COUNT(*) AS cnt,
                        COALESCE(SUM(stars_amount),0) AS st_sum,
                        COALESCE(SUM(rub_equiv),0) AS rub_sum,
                        COALESCE(SUM(gram_equiv),0) AS ton_sum
                    FROM carbonup_withdrawals WHERE status='PENDING' GROUP BY kind"""
                )
                by_kind: dict[str, dict[str, Any]] = {}
                for kr in cur.fetchall():
                    kk = "TON" if str(kr["kind"] or "").upper() in ("TON", "GRAM") else str(kr["kind"] or "").upper()
                    prev = by_kind.get(kk, {"count": 0, "stars": 0.0, "rub": 0.0, "ton": 0.0})
                    by_kind[kk] = {
                        "count": int(prev["count"]) + int(kr["cnt"] or 0),
                        "stars": round(float(prev["stars"]) + float(kr["st_sum"] or 0.0), 6),
                        "rub": round(float(prev["rub"]) + float(kr["rub_sum"] or 0.0), 6),
                        "ton": round(float(prev["ton"]) + float(kr["ton_sum"] or 0.0), 6),
                    }

                if status_filter == "ALL":
                    cur.execute(
                        """SELECT w.id, w.user_id, w.kind, w.gift_slug, w.gift_title, w.stars_amount, w.rub_equiv, w.gram_equiv,
                            w.target_address, w.user_note, w.status, w.admin_note, w.auto_tx_ref, w.created_at, w.processed_at,
                            p.entry_tag, p.title_first
                        FROM carbonup_withdrawals w
                        LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id ORDER BY w.created_at DESC LIMIT 120"""
                    )
                else:
                    cur.execute(
                        """SELECT w.id, w.user_id, w.kind, w.gift_slug, w.gift_title, w.stars_amount, w.rub_equiv, w.gram_equiv,
                            w.target_address, w.user_note, w.status, w.admin_note, w.auto_tx_ref, w.created_at, w.processed_at,
                            p.entry_tag, p.title_first
                        FROM carbonup_withdrawals w
                        LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id WHERE w.status=%s ORDER BY w.created_at ASC LIMIT 120""",
                        (status_filter,),
                    )
                raw_rows = cur.fetchall()
                profit_map = _compute_users_profit_map(cur, [int(r["user_id"]) for r in raw_rows], spr, s_xtr)
                rows = []
                for r in raw_rows:
                    uid_r = int(r["user_id"])
                    pm = profit_map.get(uid_r, {"topupRub": 0.0, "topupStars": 0.0, "approvedWdStars": 0.0, "profitScoreStars": 0.0, "profitScoreRub": 0.0})
                    rows.append({
                        "id": int(r["id"]), "userId": uid_r, "userLogin": r.get("entry_tag") or "",
                        "userName": r.get("title_first") or "", "kind": r["kind"],
                        "giftSlug": r.get("gift_slug") or "",
                        "giftTitle": r["gift_title"], "starsAmount": float(r["stars_amount"]),
                        "rubEquiv": float(r["rub_equiv"]), "tonEquiv": float(r["gram_equiv"]), "gramEquiv": float(r["gram_equiv"]),
                        "targetAddress": r["target_address"], "userNote": r["user_note"],
                        "status": r["status"], "adminNote": r["admin_note"], "autoTxRef": r.get("auto_tx_ref") or "",
                        "createdAt": r["created_at"], "processedAt": r["processed_at"],
                        "profitScoreStars": pm["profitScoreStars"],
                        "profitScoreRub": pm["profitScoreRub"],
                        "topupRub": pm["topupRub"],
                    })
                return _json_ok({
                    "withdrawals": rows,
                    "totals": {
                        "pendingCount": int(pend_row.get("cnt") or 0),
                        "pendingStars": round(float(pend_row.get("tot_stars") or 0.0), 6),
                        "pendingRub": round(float(pend_row.get("tot_rub") or 0.0), 6),
                        "pendingTon": round(float(pend_row.get("tot_ton") or 0.0), 6),
                        "byKind": by_kind,
                    },
                    "gatewayStatus": get_gateway_status(bot_stars),
                })

    return await run_db(_work)


async def api_ma_withdrawal_resolve(request: web.Request) -> web.Response:
    wid = int(request.match_info.get("wid", 0))
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    admin_note = str(b.get("adminNote") or "").strip()[:240]
    if decision not in ("APPROVED", "REJECTED", "AUTO"):
        return _json_err("Неверное решение")

    auto_tx_ref = ""
    if decision == "AUTO":
        def _load_w() -> tuple[Optional[web.Response], Optional[dict[str, Any]], Optional[int]]:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    u = _require_auth(request, cur)
                    _require_admin_perm(u, "manageWithdrawals")
                    cur.execute("SELECT w.*, p.tg_user_id FROM carbonup_withdrawals w LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id WHERE w.id=%s", (wid,))
                    w = cur.fetchone()
                    if not w or w["status"] != "PENDING":
                        return _json_err("Заявка уже обработана"), None, None
                    return None, dict(w), int(w["tg_user_id"]) if w.get("tg_user_id") else None

        err_l, w_obj, w_tg = await run_db(_load_w)
        if err_l is not None:
            return err_l
        ok_a, ref_a, msg_a = await try_auto_execute_withdrawal(wid, w_obj or {}, w_tg)
        if not ok_a:
            return _json_err(f"Авто-выплата не выполнена: {msg_a}", 400)
        decision = "APPROVED"
        auto_tx_ref = ref_a
        admin_note = admin_note or msg_a[:240]

    def _work() -> tuple[Optional[web.Response], Optional[int], str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageWithdrawals")
                cur.execute("SELECT id, user_id, status, inventory_id, gift_title, stars_amount FROM carbonup_withdrawals WHERE id=%s FOR UPDATE", (wid,))
                w = cur.fetchone()
                if not w or w["status"] != "PENDING":
                    return _json_err("Заявка уже обработана"), None, ""
                uid = int(w["user_id"])
                ts = now_ms()
                cur.execute(
                    "UPDATE carbonup_withdrawals SET status=%s, admin_id=%s, admin_note=%s, auto_tx_ref=%s, processed_at=%s WHERE id=%s",
                    (decision, u["rec_uid"], admin_note, auto_tx_ref[:160], ts, wid),
                )
                if decision == "APPROVED":
                    if w["inventory_id"]:
                        cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                        cache_del("inv_liability_stars")
                    apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
                    cache_del("real_cashflow_stars")
                    n_body = f"Заявка #{wid} ({w['gift_title'] or fmt_stars(w['stars_amount']) + ' ⭐'}) одобрена! {admin_note}".strip()
                    create_notice(cur, uid, "Вывод одобрен", n_body, "SUCCESS")
                    tg_msg = f"<b>Заявка на вывод #{wid} одобрена!</b>\n{html_lib.escape(n_body)}"
                else:
                    if w["inventory_id"]:
                        cur.execute("UPDATE carbonup_user_inventory SET status='HELD', withdrawal_id=NULL, updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                    else:
                        cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (float(w["stars_amount"] or 0.0), uid))
                    n_body = f"Заявка #{wid} отклонена, средства возвращены. {admin_note}".strip()
                    create_notice(cur, uid, "Вывод отклонён", n_body, "WARN")
                    tg_msg = f"<b>Заявка на вывод #{wid} отклонена</b>\n{html_lib.escape(n_body)}"
                cur.execute("SELECT tg_user_id, notify_withdrawals_tg FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                pr = cur.fetchone()
                tg_uid = int(pr["tg_user_id"]) if (pr and pr.get("tg_user_id") and pr.get("notify_withdrawals_tg", True)) else None
                return None, tg_uid, tg_msg

    err_resp, tg_uid_notify, tg_msg = await run_db(_work)
    if err_resp is not None:
        return err_resp
    if tg_uid_notify:
        _schedule_tg_notify(tg_uid_notify, tg_msg)
    return _json_ok({"ok": True, "autoTxRef": auto_tx_ref})


async def api_ma_withdrawals_bulk_resolve(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    admin_note = str(b.get("adminNote") or "").strip()[:240]
    if decision not in ("APPROVED", "REJECTED", "AUTO_BATCH"):
        return _json_err("Неверное массовое действие")

    if decision in ("APPROVED", "REJECTED"):
        target_ids = [int(x) for x in (b.get("withdrawalIds") or []) if int(x or 0) > 0]

        def _bulk_manual() -> tuple[Optional[web.Response], int, list[tuple[int, str]]]:
            notifs: list[tuple[int, str]] = []
            with db_conn() as conn:
                with conn.cursor() as cur:
                    u = _require_auth(request, cur)
                    _require_admin_perm(u, "manageWithdrawals")
                    if target_ids:
                        cur.execute(
                            "SELECT id, user_id, status, inventory_id, gift_title, stars_amount FROM carbonup_withdrawals WHERE status='PENDING' AND id = ANY(%s) FOR UPDATE",
                            (target_ids,),
                        )
                    else:
                        cur.execute(
                            "SELECT id, user_id, status, inventory_id, gift_title, stars_amount FROM carbonup_withdrawals WHERE status='PENDING' FOR UPDATE"
                        )
                    rows = cur.fetchall()
                    if not rows:
                        return _json_err("Нет ожидающих заявок"), 0, []
                    ts = now_ms()
                    for w in rows:
                        wid = int(w["id"])
                        uid = int(w["user_id"])
                        cur.execute(
                            "UPDATE carbonup_withdrawals SET status=%s, admin_id=%s, admin_note=%s, processed_at=%s WHERE id=%s",
                            (decision, u["rec_uid"], admin_note, ts, wid),
                        )
                        if decision == "APPROVED":
                            if w["inventory_id"]:
                                cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                                cache_del("inv_liability_stars")
                            apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
                            cache_del("real_cashflow_stars")
                            n_body = f"Заявка #{wid} ({w['gift_title'] or fmt_stars(w['stars_amount']) + ' ⭐'}) одобрена! {admin_note}".strip()
                            create_notice(cur, uid, "Вывод одобрен", n_body, "SUCCESS")
                            tg_msg = f"<b>Заявка на вывод #{wid} одобрена!</b>\n{html_lib.escape(n_body)}"
                        else:
                            if w["inventory_id"]:
                                cur.execute("UPDATE carbonup_user_inventory SET status='HELD', withdrawal_id=NULL, updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                            else:
                                cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (float(w["stars_amount"] or 0.0), uid))
                            n_body = f"Заявка #{wid} отклонена, средства возвращены. {admin_note}".strip()
                            create_notice(cur, uid, "Вывод отклонён", n_body, "WARN")
                            tg_msg = f"<b>Заявка на вывод #{wid} отклонена</b>\n{html_lib.escape(n_body)}"
                        cur.execute("SELECT tg_user_id, notify_withdrawals_tg FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                        pr = cur.fetchone()
                        if pr and pr.get("tg_user_id") and pr.get("notify_withdrawals_tg", True):
                            notifs.append((int(pr["tg_user_id"]), tg_msg))
                    return None, len(rows), notifs

        err_r, cnt, notifs = await run_db(_bulk_manual)
        if err_r is not None:
            return err_r
        for tg_u, msg in notifs:
            _schedule_tg_notify(tg_u, msg)
        return _json_ok({"ok": True, "processedCount": cnt, "decision": decision})

    # AUTO_BATCH: Budgeted auto-payout prioritized by player profit contribution
    budget_stars = float(b.get("budgetStars") or 0.0)
    allow_partial = bool(b.get("allowPartial", False))
    allowed_kinds_raw = b.get("kinds") or ["STARS", "TON", "NFT_GIFT", "REGULAR_GIFT"]
    allowed_kinds = {str(k).upper() for k in allowed_kinds_raw}
    if "TON" in allowed_kinds:
        allowed_kinds.add("GRAM")
    explicit_items = b.get("items") or []  # optional [{id, starsAmount}]

    def _plan_batch() -> tuple[Optional[web.Response], int, list[dict[str, Any]], float, float]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageWithdrawals")
                sc = get_sys_config(cur)
                spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
                s_xtr = max(0.0001, float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR))
                cur.execute(
                    """SELECT w.*, p.tg_user_id, p.entry_tag
                    FROM carbonup_withdrawals w
                    LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id
                    WHERE w.status='PENDING' ORDER BY w.created_at ASC"""
                )
                all_pend = cur.fetchall()
                if not all_pend:
                    return _json_err("Нет ожидающих заявок на вывод"), 0, [], spr, 0.0
                pmap = _compute_users_profit_map(cur, [int(r["user_id"]) for r in all_pend], spr, s_xtr)
                by_id = {int(r["id"]): dict(r) for r in all_pend}
                plan: list[dict[str, Any]] = []
                if explicit_items:
                    for it in explicit_items:
                        wid_i = int(it.get("id") or 0)
                        if wid_i in by_id:
                            row = by_id[wid_i]
                            orig_s = float(row["stars_amount"] or 0.0)
                            pay_s = float(it.get("starsAmount") or orig_s)
                            if pay_s <= 0:
                                continue
                            pay_s = min(orig_s, round(pay_s, 6))
                            is_part = pay_s + 0.00001 < orig_s and str(row["kind"] or "").upper() in ("STARS", "TON", "GRAM")
                            if not is_part:
                                pay_s = orig_s
                            row["_payStars"] = pay_s
                            row["_isPartial"] = is_part
                            row["_profitScoreStars"] = pmap.get(int(row["user_id"]), {}).get("profitScoreStars", 0.0)
                            plan.append(row)
                else:
                    filtered = [dict(r) for r in all_pend if str(r.get("kind") or "").upper() in allowed_kinds]
                    for r in filtered:
                        r["_profitScoreStars"] = pmap.get(int(r["user_id"]), {}).get("profitScoreStars", 0.0)
                    filtered.sort(key=lambda x: (-float(x["_profitScoreStars"]), int(x.get("created_at") or 0), int(x["id"])))
                    rem = max(0.0, budget_stars) if budget_stars > 0 else sum(float(x["stars_amount"] or 0.0) for x in filtered)
                    for r in filtered:
                        amt = float(r["stars_amount"] or 0.0)
                        k = str(r.get("kind") or "").upper()
                        if rem + 1e-8 >= amt:
                            r["_payStars"] = amt
                            r["_isPartial"] = False
                            rem = max(0.0, rem - amt)
                            plan.append(r)
                        elif allow_partial and rem >= 0.00001 and k in ("STARS", "TON", "GRAM"):
                            r["_payStars"] = round(rem, 6)
                            r["_isPartial"] = True
                            rem = 0.0
                            plan.append(r)
                            break
                ton_rub = max(1.0, float(sc.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                return None, int(u["rec_uid"]), plan, spr, ton_rub

    err_p, adm_uid, plan_rows, spr_val, ton_rub_val = await run_db(_plan_batch)
    if err_p is not None:
        return err_p
    if not plan_rows:
        return _json_err("При заданном бюджете и фильтрах не выбрано ни одной заявки")

    succeeded: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    tg_notifs: list[tuple[int, str]] = []

    for row in plan_rows:
        wid = int(row["id"])
        orig_stars = max(0.000001, float(row["stars_amount"] or 0.0))
        pay_stars = float(row.get("_payStars") or orig_stars)
        is_partial = bool(row.get("_isPartial"))
        ratio = pay_stars / orig_stars
        pay_rub = round(float(row.get("rub_equiv") or 0.0) * ratio, 6) if is_partial else float(row.get("rub_equiv") or 0.0)
        pay_ton = round(float(row.get("gram_equiv") or 0.0) * ratio, 8) if is_partial else float(row.get("gram_equiv") or 0.0)
        u_tg = int(row["tg_user_id"]) if row.get("tg_user_id") else None

        ok_a, ref_a, msg_a = await try_auto_execute_withdrawal(
            wid, row, u_tg,
            stars_override=pay_stars if is_partial else None,
            rub_override=pay_rub if is_partial else None,
            ton_override=pay_ton if is_partial else None,
        )
        if not ok_a:
            failed.append({
                "id": wid,
                "userLogin": row.get("entry_tag") or "",
                "kind": row.get("kind") or "",
                "starsAmount": pay_stars,
                "reason": msg_a,
            })
            continue

        def _commit_one(
            _wid: int = wid,
            _pay_stars: float = pay_stars,
            _pay_rub: float = pay_rub,
            _pay_ton: float = pay_ton,
            _is_part: bool = is_partial,
            _ref: str = ref_a,
            _msg: str = msg_a,
        ) -> Optional[tuple[int, str]]:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM carbonup_withdrawals WHERE id=%s FOR UPDATE", (_wid,))
                    w = cur.fetchone()
                    if not w or w["status"] != "PENDING":
                        return None
                    ts = now_ms()
                    uid_w = int(w["user_id"])
                    orig_s = float(w["stars_amount"] or 0.0)
                    note_txt = (admin_note or _msg)[:240]
                    if _is_part and orig_s - _pay_stars >= 0.00001 and not w.get("inventory_id"):
                        rem_s = round(orig_s - _pay_stars, 6)
                        rem_rub = round(max(0.0, float(w.get("rub_equiv") or 0.0) - _pay_rub), 6)
                        rem_ton = round(max(0.0, float(w.get("gram_equiv") or 0.0) - _pay_ton), 8)
                        cur.execute(
                            "UPDATE carbonup_withdrawals SET stars_amount=%s, rub_equiv=%s, gram_equiv=%s WHERE id=%s",
                            (rem_s, rem_rub, rem_ton, _wid),
                        )
                        cur.execute(
                            """INSERT INTO carbonup_withdrawals
                            (user_id, kind, gift_slug, gift_title, stars_amount, rub_equiv, gram_equiv, target_address, user_note, status, admin_id, admin_note, auto_tx_ref, created_at, processed_at)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'APPROVED',%s,%s,%s,%s,%s)""",
                            (
                                uid_w, w["kind"], w.get("gift_slug") or "", w.get("gift_title") or "",
                                _pay_stars, _pay_rub, _pay_ton, w.get("target_address") or "",
                                f"Частичный авто-вывод по заявке #{_wid}", adm_uid, note_txt, _ref[:160], ts, ts,
                            ),
                        )
                        apply_economy_outflow(cur, _pay_stars)
                        cache_del("real_cashflow_stars")
                        n_body = f"По заявке #{_wid} автоматически отправлено {fmt_stars(_pay_stars)} ⭐ (остаток {fmt_stars(rem_s)} ⭐ ждёт очереди)."
                        create_notice(cur, uid_w, f"Частичный авто-вывод #{_wid}", n_body, "SUCCESS")
                        tg_m = f"<b>Частичный авто-вывод по заявке #{_wid}</b>\nОтправлено: {fmt_stars(_pay_stars)} ⭐. Остаток в очереди: {fmt_stars(rem_s)} ⭐."
                    else:
                        cur.execute(
                            "UPDATE carbonup_withdrawals SET status='APPROVED', admin_id=%s, admin_note=%s, auto_tx_ref=%s, processed_at=%s WHERE id=%s",
                            (adm_uid, note_txt, _ref[:160], ts, _wid),
                        )
                        if w.get("inventory_id"):
                            cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                            cache_del("inv_liability_stars")
                        apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
                        cache_del("real_cashflow_stars")
                        n_body = f"Заявка #{_wid} ({w['gift_title'] or fmt_stars(w['stars_amount']) + ' ⭐'}) отправлена автоматически! {note_txt}".strip()
                        create_notice(cur, uid_w, f"Авто-вывод #{_wid}", n_body, "SUCCESS")
                        tg_m = f"<b>Авто-вывод #{_wid} выполнен!</b>\n{html_lib.escape(n_body)}"
                    cur.execute("SELECT tg_user_id, notify_withdrawals_tg FROM carbonup_profiles WHERE rec_uid=%s", (uid_w,))
                    pr = cur.fetchone()
                    if pr and pr.get("tg_user_id") and pr.get("notify_withdrawals_tg", True):
                        return (int(pr["tg_user_id"]), tg_m)
                    return None

        ntf = await run_db(_commit_one)
        if ntf:
            tg_notifs.append(ntf)
        succeeded.append({
            "id": wid,
            "userLogin": row.get("entry_tag") or "",
            "starsAmount": pay_stars,
            "autoTxRef": ref_a,
            "partial": is_partial,
        })

    for tg_u, msg in tg_notifs:
        _schedule_tg_notify(tg_u, msg)

    paid_stars_sum = round(sum(float(x["starsAmount"]) for x in succeeded), 6)
    return _json_ok({
        "ok": True,
        "decision": "AUTO_BATCH",
        "succeededCount": len(succeeded),
        "failedCount": len(failed),
        "paidStarsSum": paid_stars_sum,
        "succeeded": succeeded,
        "failed": failed,
    })


async def api_ma_economy_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageEconomy")
                updates = []
                vals: list[Any] = []
                if "masterBiasPct" in b and "luckyWinBoostPct" not in b:
                    bias = max(-50.0, min(50.0, float(b["masterBiasPct"])))
                    b["luckyWinBoostPct"] = round(bias, 2)
                    b["houseEdgePct"] = round(max(1.0, min(35.0, 12.0 - bias * 0.18)), 2)
                    b["maxPayoutRatio"] = round(max(0.15, min(0.85, 0.40 + bias * 0.004)), 2)
                mapping = {
                    "houseEdgePct": ("house_edge_pct", 0.0, 60.0),
                    "maxPayoutRatio": ("max_payout_ratio", 0.10, 0.95),
                    "minReserveStars": ("min_reserve_stars", 0.0, 1_000_000.0),
                    "luckyWinBoostPct": ("lucky_win_boost_pct", -50.0, 50.0),
                    "starsPerRub": ("stars_per_rub", 0.0001, 100_000.0),
                    "starsPerXtr": ("stars_per_xtr", 0.0001, 100_000.0),
                    "gramRubRate": ("gram_rub_rate", 0.0001, 100_000.0),
                    "tonRubRate": ("ton_rub_rate", 1.0, 100_000.0),
                    "minWithdrawStars": ("min_withdraw_stars", 0.00001, 100_000.0),
                    "minWithdrawTon": ("min_withdraw_ton", 0.00001, 100_000.0),
                    "premStars10d": ("prem_stars_10d", 1.0, 100_000.0),
                    "premStars30d": ("prem_stars_30d", 1.0, 100_000.0),
                    "prem10dRub": ("prem_10d_rub", 1.0, 100_000.0),
                    "prem30dRub": ("prem_30d_rub", 1.0, 100_000.0),
                    "economyReserve": ("economy_reserve_stars", 0.0, 100_000_000.0),
                    "smartHouseMarginPct": ("smart_house_margin_pct", 1.0, 50.0),
                    "smartPoolStars": ("smart_pool_stars", 0.0, 100_000_000.0),
                    "smartBaitChancePct": ("smart_bait_chance_pct", 0.0, 80.0),
                    "upgraderPenaltyPct": ("upgrader_penalty_pct", 0.0, 90.0),
                }
                for js_k, (col, lo, hi) in mapping.items():
                    if js_k in b and b[js_k] is not None:
                        updates.append(f"{col}=%s")
                        vals.append(max(lo, min(hi, float(b[js_k]))))
                if "stars10dPrice" in b and b["stars10dPrice"] is not None:
                    updates.append("stars_10d_price=%s"); vals.append(max(1, int(b["stars10dPrice"])))
                if "stars30dPrice" in b and b["stars30dPrice"] is not None:
                    updates.append("stars_30d_price=%s"); vals.append(max(1, int(b["stars30dPrice"])))
                if "premDiscountPct" in b and b["premDiscountPct"] is not None:
                    updates.append("prem_discount_pct=%s"); vals.append(max(0, min(90, int(b["premDiscountPct"]))))
                if "gramAutoRate" in b:
                    updates.append("gram_auto_rate_flag=%s"); vals.append(bool(b["gramAutoRate"]))
                if "smartEconomyEnabled" in b:
                    updates.append("smart_economy_flag=%s"); vals.append(bool(b["smartEconomyEnabled"]))
                if "autoWithdrawalsEnabled" in b:
                    updates.append("auto_withdrawals_flag=%s"); vals.append(bool(b["autoWithdrawalsEnabled"]))
                if "fakeFeed" in b and isinstance(b["fakeFeed"], dict):
                    ff_clean = normalize_fake_feed_config(b["fakeFeed"])
                    updates.append("fake_feed_config_json=%s"); vals.append(json.dumps(ff_clean, ensure_ascii=False))
                if ("tonRubRate" in b or "gramRubRate" in b) and not bool(b.get("gramAutoRate", False)):
                    updates.append("rates_source=%s"); vals.append("Вручную")
                    updates.append("rates_updated_at=%s"); vals.append(now_ms())
                sc_before = get_sys_config(cur) if ("tonRubRate" in b and updates) else None
                if updates:
                    cur.execute(f"UPDATE carbonup_system_config SET {', '.join(updates)} WHERE cfg_uid=1", tuple(vals))
                    cache_del("sys_config", "cases_bundle")
                    if "tonRubRate" in b and sc_before is not None:
                        tr_prev = max(10.0, float(sc_before.get("ton_rub_rate") or DEFAULT_TON_RUB_RATE))
                        tu_prev = max(0.05, float(sc_before.get("ton_usd_rate") or DEFAULT_TON_USD_RATE))
                        tr_now = max(10.0, float(b["tonRubRate"]))
                        tu_now = max(0.05, float(b.get("tonUsdRate") or (tu_prev * (tr_now / tr_prev))))
                        cur.execute("UPDATE carbonup_system_config SET ton_usd_rate=%s WHERE cfg_uid=1", (round(tu_now, 4),))
                        cache_del("sys_config", "cases_bundle")
                        for g in TG_NFT_GIFTS:
                            sl = g["slug"]
                            if sl in LIVE_GIFT_MARKET_TON and LIVE_GIFT_MARKET_TON[sl] > 0:
                                LIVE_GIFT_MARKET_STARS[sl] = ton_to_tg_stars(LIVE_GIFT_MARKET_TON[sl], tr_now, tu_now)
                        gm_now = safe_json_loads(sc_before.get("gift_market_json"), {})
                        if isinstance(gm_now, dict) and LIVE_GIFT_MARKET_TON:
                            gm_now["stars"] = dict(LIVE_GIFT_MARKET_STARS)
                            gm_now["tonUsd"] = round(tu_now, 4)
                            gm_now["priceModel"] = "tg_usd_v2"
                            cur.execute(
                                "UPDATE carbonup_system_config SET gift_market_json=%s WHERE cfg_uid=1",
                                (json.dumps(gm_now, ensure_ascii=False),),
                            )
                            cache_del("sys_config", "cases_bundle")
                if b.get("syncAllGamesEdge") and "houseEdgePct" in b:
                    edge_v = max(1.0, min(35.0, float(b["houseEdgePct"])))
                    cur.execute("UPDATE carbonup_games SET house_edge_pct=%s", (edge_v,))
                    cache_del("games_list")
                return _json_ok({"settings": serialize_settings(get_sys_config(cur))})

    return await run_db(_work)


async def api_ma_rates_refresh(request: web.Request) -> web.Response:
    def _auth() -> None:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageEconomy")

    await run_db(_auth)
    res_c = await fetch_live_crypto_rates(True)
    res_g = await fetch_live_gift_prices(True)

    def _reload_cfg() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cache_del("sys_config", "cases_bundle")
                return serialize_settings(get_sys_config(cur))

    if not res_c.get("ok") and not res_g.get("ok"):
        return _json_err("Не удалось обновить курсы и цены подарков")
    return _json_ok({"settings": await run_db(_reload_cfg)})


async def api_ma_support_list(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageSupport")
                ts_now = now_ms()
                cur.execute(
                    """SELECT t.id, t.user_id, t.ticket_kind, t.subject, t.message_text, t.status,
                        t.reply_text, t.admin_name, t.hide_admin_nick, t.has_media_flag, t.media_name,
                        t.created_at, t.updated_at,
                        p.entry_tag, p.title_first, p.vip_flag, p.premium_until_ms, p.rank_badge, p.perms_json,
                        p.ban_flag, p.ban_reason, p.ban_until_ms, p.warnings_count
                    FROM carbonup_support_tickets t
                    LEFT JOIN carbonup_profiles p ON p.rec_uid=t.user_id ORDER BY t.updated_at DESC LIMIT 80"""
                )
                rows = []
                for t in cur.fetchall():
                    bu = t.get("ban_until_ms")
                    is_b = bool(t.get("ban_flag")) and (not bu or int(bu) > ts_now)
                    rows.append({
                        "id": int(t["id"]), "userId": int(t["user_id"]), "userLogin": t.get("entry_tag") or "",
                        "userName": t.get("title_first") or "", "ticketKind": t["ticket_kind"],
                        "subject": t["subject"], "messageText": t["message_text"], "status": t["status"],
                        "replyText": t["reply_text"], "adminName": t["admin_name"],
                        "hideAdminNick": bool(t["hide_admin_nick"]),
                        "hasMedia": bool(t.get("has_media_flag")), "mediaName": t.get("media_name") or "",
                        "priority": is_user_premium_active(t) or bool(parse_user_perms(t).get("vipSupportPriority")),
                        "userIsBanned": is_b,
                        "userBanReason": t.get("ban_reason") or "",
                        "userBanUntilMs": bu,
                        "userWarningsCount": int(t.get("warnings_count") or 0),
                        "createdAt": t["created_at"], "updatedAt": t["updated_at"],
                    })
                return _json_ok({"tickets": rows})

    return await run_db(_work)


async def api_ma_support_reply(request: web.Request) -> web.Response:
    tid = int(request.match_info.get("tid", 0))
    b = safe_json_loads(await request.text(), {})
    status = str(b.get("status") or "APPROVED").upper()
    reply_text = str(b.get("replyText") if "replyText" in b else (b.get("reply") or "")).strip()[:2000]
    hide_nick = bool(b.get("hideAdminNick") if "hideAdminNick" in b else b.get("hideNickname", False))
    if status not in ("PENDING", "IN_REVIEW", "APPROVED", "REJECTED", "TECH_SECTION"):
        status = "IN_REVIEW"

    def _work() -> tuple[Optional[web.Response], Optional[int], str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageSupport")
                cur.execute("SELECT user_id FROM carbonup_support_tickets WHERE id=%s", (tid,))
                t = cur.fetchone()
                if not t:
                    return _json_err("Тикет не найден", 404), None, ""
                aname = (f"{u.get('title_first') or ''} {u.get('title_last') or ''}").strip() or u["entry_tag"]
                cur.execute(
                    "UPDATE carbonup_support_tickets SET status=%s, reply_text=%s, admin_id=%s, admin_name=%s, hide_admin_nick=%s, updated_at=%s WHERE id=%s",
                    (status, reply_text, u["rec_uid"], aname, hide_nick, now_ms(), tid),
                )
                uid = int(t["user_id"])
                cur.execute("SELECT tg_user_id, notify_support_tg, notify_support_app FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                pr = cur.fetchone()
                if pr and pr.get("notify_support_app", True):
                    create_notice(cur, uid, f"Поддержка #{tid}: {status}", reply_text or f"Статус обращения обновлён: {status}", "SUPPORT_REPLY")
                tg_uid = None
                tg_msg = ""
                if pr and pr.get("tg_user_id") and pr.get("notify_support_tg", True):
                    tg_uid = int(pr["tg_user_id"])
                    tg_msg = f"<b>Ответ поддержки #{tid} ({status})</b>\n{html_lib.escape(reply_text or 'Статус обращения обновлён.')}"
                return None, tg_uid, tg_msg

    err_resp, tg_uid, tg_msg = await run_db(_work)
    if err_resp is not None:
        return err_resp
    if tg_uid:
        _schedule_tg_notify(tg_uid, tg_msg)
    return _json_ok({"ok": True})


async def api_ma_security_lookup(request: web.Request) -> web.Response:
    code = str(request.query.get("code") or "").strip().upper()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageSecurity")
                cur.execute(f"SELECT {PROFILE_COLS} FROM carbonup_profiles WHERE UPPER(guard_code)=%s", (code,))
                return _json_ok({"users": [serialize_user(cur, r) for r in cur.fetchall()]})

    return await run_db(_work)


async def api_ma_lip_accounts(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "viewLipAccounts")
                cur.execute("SELECT rec_uid, entry_tag, title_first, last_wifi_ssid, device_model, device_os FROM carbonup_profiles WHERE last_wifi_ssid IS NOT NULL AND last_wifi_ssid <> '' ORDER BY last_seen_at DESC")
                groups: dict[str, list[dict[str, Any]]] = {}
                for r in cur.fetchall():
                    k = str(r["last_wifi_ssid"] or "").strip()
                    groups.setdefault(k, []).append({
                        "id": int(r["rec_uid"]), "login": r["entry_tag"], "firstName": r["title_first"],
                        "deviceModel": r["device_model"] or "", "deviceOs": r["device_os"] or "",
                    })
                clusters = [{"ssid": k, "accounts": v} for k, v in groups.items() if len(v) >= 2]
                return _json_ok({"clusters": clusters, "allTagged": [{"ssid": k, "accounts": v} for k, v in groups.items()]})

    return await run_db(_work)


async def api_ma_settings_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                wd_only_keys = {"wdNftDisabledTg", "wdRegGiftDisabledTg", "wdStarsDisabledTg", "wdTonDisabledTg"}
                if not has_admin_perm(u, "manageSpecial"):
                    if not set(b.keys()).issubset(wd_only_keys):
                        return _json_err("Недостаточно прав (требуется право «Спец. действия»)", 403)
                    _require_admin_perm(u, "manageWithdrawals")
                bool_map = {
                    "maintenanceEnabled": "maint_flag",
                    "maintenanceAllowModerators": "maint_mod_flag",
                    "maintenanceAllowFastConnect": "maint_fc_flag",
                    "snowEnabled": "snow_flag",
                    "halloweenEnabled": "halloween_flag",
                    "summerEnabled": "summer_flag",
                    "springEnabled": "spring_flag",
                    "autumnEnabled": "autumn_flag",
                    "forceDisableGlassMiniApp": "force_disable_glass_miniapp",
                    "forceDisableFloatingMiniApp": "force_disable_floating_controls_miniapp",
                    "tgAuthDisabledMiniApp": "tg_auth_disabled_miniapp",
                    "payStarsDisabledTg": "pay_stars_disabled_tg",
                    "payGramDisabledTg": "pay_gram_disabled_tg",
                    "wdNftDisabledTg": "wd_nft_disabled",
                    "wdRegGiftDisabledTg": "wd_reg_gift_disabled",
                    "wdStarsDisabledTg": "wd_stars_disabled",
                    "wdTonDisabledTg": "wd_ton_disabled",
                    "paymentSandbox": "payment_sandbox_flag",
                    "smartEconomyEnabled": "smart_economy_flag",
                    "autoWithdrawalsEnabled": "auto_withdrawals_flag",
                }
                updates = []
                vals = []
                for js_k, col in bool_map.items():
                    if js_k in b:
                        updates.append(f"{col}=%s"); vals.append(bool(b[js_k]))
                if "starsBotUsername" in b:
                    updates.append("stars_bot_username=%s"); vals.append(str(b["starsBotUsername"] or "").strip().lstrip("@"))
                if "stars10dPrice" in b:
                    updates.append("stars_10d_price=%s"); vals.append(max(1, int(b["stars10dPrice"])))
                if "stars30dPrice" in b:
                    updates.append("stars_30d_price=%s"); vals.append(max(1, int(b["stars30dPrice"])))
                if "starsPerRub" in b:
                    updates.append("stars_per_rub=%s"); vals.append(max(0.0001, min(100_000.0, float(b["starsPerRub"]))))
                if "starsPerXtr" in b:
                    updates.append("stars_per_xtr=%s"); vals.append(max(0.0001, min(100_000.0, float(b["starsPerXtr"]))))
                if "gramRubRate" in b:
                    updates.append("gram_rub_rate=%s"); vals.append(max(0.0001, float(b["gramRubRate"])))
                if "tonRubRate" in b:
                    updates.append("ton_rub_rate=%s"); vals.append(max(1.0, float(b["tonRubRate"])))
                if "minWithdrawStars" in b and b["minWithdrawStars"] is not None:
                    updates.append("min_withdraw_stars=%s"); vals.append(max(0.00001, min(100_000.0, float(b["minWithdrawStars"]))))
                if "minWithdrawTon" in b and b["minWithdrawTon"] is not None:
                    updates.append("min_withdraw_ton=%s"); vals.append(max(0.00001, min(100_000.0, float(b["minWithdrawTon"]))))
                if "smartHouseMarginPct" in b:
                    updates.append("smart_house_margin_pct=%s"); vals.append(max(1.0, min(50.0, float(b["smartHouseMarginPct"]))))
                if "referralCommissionPct" in b and b["referralCommissionPct"] is not None:
                    updates.append("referral_commission_pct=%s"); vals.append(max(0.0, min(100.0, float(b["referralCommissionPct"]))))
                if "tonWalletAddress" in b:
                    updates.append("ton_wallet_addr=%s"); vals.append(str(b["tonWalletAddress"] or "").strip())
                if updates:
                    cur.execute(f"UPDATE carbonup_system_config SET {', '.join(updates)} WHERE cfg_uid=1", tuple(vals))
                    cache_del("sys_config")
                return _json_ok({"settings": serialize_settings(get_sys_config(cur))})

    return await run_db(_work)


async def api_ma_calendar_save(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageShop")
                cal_clean = normalize_calendar_config(b)
                cur.execute("UPDATE carbonup_system_config SET calendar_config_json=%s WHERE cfg_uid=1", (json.dumps(cal_clean, ensure_ascii=False),))
                cache_del("sys_config")
                return _json_ok({"calendar": cal_clean, "settings": serialize_settings(get_sys_config(cur))})

    return await run_db(_work)


async def api_ma_calendar_autofill(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    days_count = max(3, min(30, int(b.get("daysCount") or 7)))
    profit_pct = max(10.0, min(90.0, float(b.get("targetHouseProfitPct") or 35.0)))
    enabled = bool(b.get("enabled", True))
    reset_miss = bool(b.get("resetOnMiss", True))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageShop")
                sc = get_sys_config(cur)
                spr = max(0.0001, float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB))
                house_edge = max(5.0, float(sc.get("house_edge_pct") or 12.0)) / 100.0
                # Ensure required turnover / topup guarantees target profit % after gift/star reward cost
                profit_mult = 1.0 / max(0.10, 1.0 - (profit_pct / 100.0))
                gifts_pool = sorted(
                    TG_REGULAR_GIFTS + [g for g in TG_NFT_GIFTS if float(g["stars"]) <= 980],
                    key=lambda x: get_gift_market_stars(x["slug"], float(x["stars"])),
                )
                gen_days = []
                for idx in range(days_count):
                    dnum = idx + 1
                    prog_f = dnum / max(1, days_count)
                    if dnum == days_count:
                        sval = round(stars_from_rub(120.0, spr), 1)
                        req_rub = round(rub_from_stars(sval, spr) * profit_mult * 0.8, 0)
                        req_bet = round(sval / max(0.08, house_edge) * profit_mult * 0.45, 0)
                        gen_days.append({
                            "day": dnum, "title": "Premium 10 дн.", "rewardType": "PREMIUM",
                            "starsValue": sval, "premDays": 10, "giftSlug": "",
                            "imageUrl": "/api/gift-art/premium_crown",
                            "minTimeSec": 240, "minTopupRub": req_rub, "minGamesCount": min(12, 2 + dnum), "minGameBetStars": req_bet,
                        })
                    elif dnum % 2 == 0 and gifts_pool:
                        g_idx = min(len(gifts_pool) - 1, int(prog_f * len(gifts_pool) * 0.65))
                        g = gifts_pool[g_idx]
                        sval = float(g["stars"])
                        req_bet = round((sval / max(0.08, house_edge)) * profit_mult * 0.35, 0)
                        req_rub = round(rub_from_stars(sval, spr) * profit_mult * 0.55, 0) if dnum >= 4 else 0
                        gen_days.append({
                            "day": dnum, "title": g["title"], "rewardType": "GIFT",
                            "starsValue": sval, "premDays": 0, "giftSlug": g["slug"],
                            "imageUrl": f"/api/gift-art/{g['slug']}",
                            "minTimeSec": min(300, 60 + dnum * 25), "minTopupRub": req_rub, "minGamesCount": max(1, dnum // 2), "minGameBetStars": req_bet,
                        })
                    else:
                        sval = round(5.0 + dnum * 4.5, 1)
                        req_bet = round((sval / max(0.08, house_edge)) * profit_mult * 0.35, 0)
                        gen_days.append({
                            "day": dnum, "title": f"Бонус {fmt_stars(sval)} ⭐", "rewardType": "STARS",
                            "starsValue": sval, "premDays": 0, "giftSlug": "",
                            "imageUrl": "/api/gift-art/stars_pack",
                            "minTimeSec": min(240, 45 + dnum * 20), "minTopupRub": 0 if dnum <= 2 else round(rub_from_stars(sval, spr) * 1.4, 0),
                            "minGamesCount": max(0, dnum - 1), "minGameBetStars": req_bet,
                        })
                cal_clean = normalize_calendar_config({"enabled": enabled, "resetOnMiss": reset_miss, "days": gen_days})
                cur.execute("UPDATE carbonup_system_config SET calendar_config_json=%s WHERE cfg_uid=1", (json.dumps(cal_clean, ensure_ascii=False),))
                cache_del("sys_config")
                return _json_ok({"calendar": cal_clean, "settings": serialize_settings(get_sys_config(cur))})

    return await run_db(_work)


def _build_economy_chart_payload(cur, days: int = 14) -> dict[str, Any]:
    days = max(3, min(30, int(days or 14)))
    since_ms = now_ms() - days * 86_400_000
    cur.execute(
        """SELECT
            TO_CHAR(TO_TIMESTAMP(created_at / 1000.0) AT TIME ZONE 'Europe/Moscow', 'YYYY-MM-DD') AS day_key,
            COALESCE(SUM(CASE WHEN direction='INFLOW' THEN stars_amount ELSE 0 END), 0) AS inflow,
            COALESCE(SUM(CASE WHEN direction='OUTFLOW' THEN stars_amount ELSE 0 END), 0) AS outflow,
            COUNT(*) AS events_cnt
        FROM carbonup_economy_ledger
        WHERE created_at >= %s
        GROUP BY day_key
        ORDER BY day_key ASC""",
        (since_ms,),
    )
    by_day = {str(r["day_key"]): r for r in cur.fetchall()}
    points = []
    now_dt = datetime.fromtimestamp(time.time() + 3 * 3600, tz=timezone.utc)
    from datetime import timedelta
    for i in range(days - 1, -1, -1):
        d_str = (now_dt - timedelta(days=i)).strftime("%Y-%m-%d")
        row = by_day.get(d_str) or {}
        inf = round(float(row.get("inflow") or 0.0), 2)
        outf = round(float(row.get("outflow") or 0.0), 2)
        points.append({
            "date": d_str,
            "label": d_str[8:10] + "." + d_str[5:7],
            "inflow": inf,
            "outflow": outf,
            "net": round(inf - outf, 2),
            "events": int(row.get("events_cnt") or 0),
        })
    cur.execute(
        """SELECT l.id, l.user_id, l.source_type, l.direction, l.stars_amount, l.note, l.created_at, p.entry_tag
        FROM carbonup_economy_ledger l
        LEFT JOIN carbonup_profiles p ON p.rec_uid=l.user_id
        ORDER BY l.created_at DESC LIMIT 30"""
    )
    recent = [
        {
            "id": int(r["id"]),
            "userId": r["user_id"],
            "userLogin": r.get("entry_tag") or "",
            "sourceType": r["source_type"],
            "direction": r["direction"],
            "starsAmount": round(float(r["stars_amount"] or 0.0), 2),
            "note": r.get("note") or "",
            "createdAt": r["created_at"],
        }
        for r in cur.fetchall()
    ]
    return {"days": days, "points": points, "recent": recent}


async def api_ma_economy_chart(request: web.Request) -> web.Response:
    days = max(3, min(30, int(request.query.get("days") or 14)))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageEconomy")
                return _json_ok(_build_economy_chart_payload(cur, days))

    return await run_db(_work)


async def api_ma_economy_clear(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    reset_totals = bool(b.get("resetTotals", True))
    reset_pool_reserve = bool(b.get("resetPoolReserve", True))
    days = max(3, min(30, int(b.get("days") or 14)))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageEconomy")
                cur.execute(
                    """SELECT economy_total_in_stars, economy_total_out_stars,
                              economy_reserve_stars, smart_pool_stars, economy_backup_json
                       FROM carbonup_system_config WHERE cfg_uid=1"""
                )
                sc_row = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_economy_ledger")
                ledger_cnt = int((cur.fetchone() or {}).get("cnt") or 0)
                cur_in = float(sc_row.get("economy_total_in_stars") or 0.0)
                cur_out = float(sc_row.get("economy_total_out_stars") or 0.0)
                cur_res = float(sc_row.get("economy_reserve_stars") or 0.0)
                cur_pool = float(sc_row.get("smart_pool_stars") or 0.0)
                prev_backup = safe_json_loads(sc_row.get("economy_backup_json"), {})
                has_any_data = (
                    ledger_cnt > 0
                    or abs(cur_in) > 1e-6
                    or abs(cur_out) > 1e-6
                    or abs(cur_res) > 1e-6
                    or abs(cur_pool) > 1e-6
                )
                save_new_backup = has_any_data or not (isinstance(prev_backup, dict) and prev_backup.get("exists"))
                set_parts: list[str] = []
                params: list[Any] = []
                if save_new_backup:
                    cur.execute("DELETE FROM carbonup_economy_ledger_backup")
                    cur.execute(
                        """INSERT INTO carbonup_economy_ledger_backup
                           (id, user_id, source_type, direction, stars_amount, rub_amount, note, created_at)
                           SELECT id, user_id, source_type, direction, stars_amount, rub_amount, note, created_at
                           FROM carbonup_economy_ledger"""
                    )
                    backup_meta = {
                        "exists": True,
                        "savedAt": now_ms(),
                        "totalIn": round(cur_in if reset_totals else 0.0, 4),
                        "totalOut": round(cur_out if reset_totals else 0.0, 4),
                        "reserve": round(cur_res if reset_pool_reserve else 0.0, 4),
                        "smartPool": round(cur_pool if reset_pool_reserve else 0.0, 4),
                        "ledgerCount": ledger_cnt,
                        "resetTotals": bool(reset_totals),
                        "resetPoolReserve": bool(reset_pool_reserve),
                    }
                    set_parts.append("economy_backup_json = %s")
                    params.append(json.dumps(backup_meta, ensure_ascii=False))
                cur.execute("DELETE FROM carbonup_economy_ledger")
                if reset_totals:
                    set_parts.extend(["economy_total_in_stars = 0", "economy_total_out_stars = 0"])
                if reset_pool_reserve:
                    set_parts.extend(["economy_reserve_stars = 0", "smart_pool_stars = 0"])
                if set_parts:
                    cur.execute(f"UPDATE carbonup_system_config SET {', '.join(set_parts)} WHERE cfg_uid = 1", tuple(params))
                cache_del("sys_config", "real_cashflow_stars")
                return _json_ok({
                    "cleared": True,
                    "settings": serialize_settings(get_sys_config(cur)),
                    "chart": _build_economy_chart_payload(cur, days),
                })

    return await run_db(_work)


async def api_ma_economy_restore(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    days = max(3, min(30, int(b.get("days") or 14)))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageEconomy")
                cur.execute("SELECT economy_backup_json FROM carbonup_system_config WHERE cfg_uid=1")
                sc_row = cur.fetchone() or {}
                bk = safe_json_loads(sc_row.get("economy_backup_json"), {})
                if not isinstance(bk, dict) or not bk.get("exists"):
                    return _json_err("Нет сохранённой резервной копии экономики", 400)
                cur.execute(
                    """INSERT INTO carbonup_economy_ledger
                       (user_id, source_type, direction, stars_amount, rub_amount, note, created_at)
                       SELECT user_id, source_type, direction, stars_amount, rub_amount, note, created_at
                       FROM carbonup_economy_ledger_backup
                       ORDER BY id ASC"""
                )
                cur.execute(
                    """UPDATE carbonup_system_config
                       SET economy_total_in_stars = COALESCE(economy_total_in_stars, 0) + %s,
                           economy_total_out_stars = COALESCE(economy_total_out_stars, 0) + %s,
                           economy_reserve_stars = COALESCE(economy_reserve_stars, 0) + %s,
                           smart_pool_stars = COALESCE(smart_pool_stars, 0) + %s,
                           economy_backup_json = '{}'
                       WHERE cfg_uid = 1""",
                    (
                        float(bk.get("totalIn") or 0.0),
                        float(bk.get("totalOut") or 0.0),
                        float(bk.get("reserve") or 0.0),
                        float(bk.get("smartPool") or 0.0),
                    ),
                )
                cur.execute("DELETE FROM carbonup_economy_ledger_backup")
                cache_del("sys_config", "real_cashflow_stars")
                return _json_ok({
                    "restored": True,
                    "settings": serialize_settings(get_sys_config(cur)),
                    "chart": _build_economy_chart_payload(cur, days),
                })

    return await run_db(_work)


async def api_ma_reset_superadmin(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    uname = str(b.get("username") or "").strip()[:40]
    pw = str(b.get("password") or "").strip()
    if len(uname) < 3 or len(pw) < 4:
        return _json_err("Логин от 3 символов, пароль от 4 символов")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u)
                if str(u.get("rank_badge") or "").upper() != "ADMIN":
                    return _json_err("Только для Администратора", 403)
                cur.execute("DELETE FROM carbonup_bot_web_admins WHERE role='SUPERADMIN'")
                cur.execute(
                    "INSERT INTO carbonup_bot_web_admins (username, password_hash, role, perms_json, created_at) VALUES (%s,%s,'SUPERADMIN',%s,%s)",
                    (uname, hash_password(pw), json.dumps(ALL_WEB_PERMS), now_ms()),
                )
                return _json_ok({"ok": True})

    return await run_db(_work)


_DEFAULT_AD_STYLE: dict[str, Any] = {
    "radiusTL": 18,
    "radiusTR": 18,
    "radiusBR": 18,
    "radiusBL": 18,
    "widthMode": "full",
    "heightPx": 0,
    "paddingPx": 12,
    "gapPx": 10,
    "bgColor": "#1A233A",
    "bgGradEnd": "#0F172A",
    "gradAngle": 135,
    "borderColor": "#22D3EE",
    "borderWidth": 1,
    "borderStyle": "solid",
    "textColor": "#F8FAFC",
    "accentColor": "#22D3EE",
    "opacityPct": 100,
    "glassBlur": True,
    "shadowLevel": "soft",
    "textAlign": "left",
    "imgFit": "cover",
    "imgLayout": "left",
    "surroundLayout": "auto",
    "neighborScalePct": 100,
    "pushGridCols": 0,
}

_VALID_AD_PAGES = ("cases", "case_detail", "games", "game_play", "settings", "admin")
_VALID_AD_POS = ("TOP", "AFTER_HEADER", "BETWEEN", "LEFT_SPLIT", "RIGHT_SPLIT", "BOTTOM")


def _clean_ad_style(raw: Any) -> dict[str, Any]:
    d = dict(_DEFAULT_AD_STYLE)
    if not isinstance(raw, dict):
        return d
    for rk in ("radiusTL", "radiusTR", "radiusBR", "radiusBL"):
        if rk in raw:
            d[rk] = max(0, min(64, int(raw.get(rk) or 0)))
    wm = str(raw.get("widthMode") or d["widthMode"]).lower()
    d["widthMode"] = wm if wm in ("full", "wide", "half", "third") else "full"
    d["heightPx"] = max(0, min(420, int(raw.get("heightPx") or 0)))
    d["paddingPx"] = max(4, min(36, int(raw.get("paddingPx") or 12)))
    d["gapPx"] = max(0, min(32, int(raw.get("gapPx") if raw.get("gapPx") is not None else 10)))
    d["gradAngle"] = max(0, min(360, int(raw.get("gradAngle") or 135)))
    d["borderWidth"] = max(0, min(6, int(raw.get("borderWidth") if raw.get("borderWidth") is not None else 1)))
    bs = str(raw.get("borderStyle") or "solid").lower()
    d["borderStyle"] = bs if bs in ("solid", "dashed", "dotted") else "solid"
    d["opacityPct"] = max(20, min(100, int(raw.get("opacityPct") or 100)))
    d["glassBlur"] = bool(raw.get("glassBlur", True))
    sh = str(raw.get("shadowLevel") or "soft").lower()
    d["shadowLevel"] = sh if sh in ("none", "soft", "glow") else "soft"
    ta = str(raw.get("textAlign") or "left").lower()
    d["textAlign"] = ta if ta in ("left", "center", "right") else "left"
    fit = str(raw.get("imgFit") or "cover").lower()
    d["imgFit"] = fit if fit in ("cover", "contain") else "cover"
    il = str(raw.get("imgLayout") or "left").lower()
    d["imgLayout"] = il if il in ("left", "top", "bg") else "left"
    sl = str(raw.get("surroundLayout") or "auto").lower()
    d["surroundLayout"] = sl if sl in ("auto", "row_side", "compact", "stack") else "auto"
    d["neighborScalePct"] = max(70, min(115, int(raw.get("neighborScalePct") or 100)))
    d["pushGridCols"] = max(0, min(2, int(raw.get("pushGridCols") or 0)))
    for ck in ("bgColor", "bgGradEnd", "borderColor", "textColor", "accentColor"):
        if ck in raw:
            val = str(raw.get(ck) or "").strip()
            if val == "" and ck == "bgGradEnd":
                d[ck] = ""
            else:
                hx = clean_hex(val)
                if hx:
                    d[ck] = hx
    return d


def _serialize_ad_slot(r: dict[str, Any]) -> dict[str, Any]:
    st_raw = safe_json_loads(r.get("style_json"), {})
    return {
        "id": int(r["id"]),
        "pageKey": str(r.get("page_key") or "cases"),
        "slotPos": str(r.get("slot_pos") or "TOP"),
        "sortOrder": int(r.get("sort_order") or 0),
        "isActive": bool(r.get("is_active", True)),
        "hasAd": bool(r.get("has_ad", False)),
        "adTitle": str(r.get("ad_title") or ""),
        "adText": str(r.get("ad_text") or ""),
        "adCta": str(r.get("ad_cta") or "Перейти"),
        "adImageUrl": str(r.get("ad_image_url") or ""),
        "adTargetUrl": str(r.get("ad_target_url") or ""),
        "style": _clean_ad_style(st_raw),
        "createdAt": int(r.get("created_at") or 0),
        "updatedAt": int(r.get("updated_at") or 0),
    }


def get_ad_slots(cur, include_inactive: bool = False) -> list[dict[str, Any]]:
    cached = cache_get("ad_slots_all")
    if cached is None:
        cur.execute("SELECT * FROM carbonup_ad_slots ORDER BY page_key ASC, slot_pos ASC, sort_order ASC, id ASC")
        cached = [_serialize_ad_slot(r) for r in cur.fetchall()]
        cache_set("ad_slots_all", cached, 30.0)
    if include_inactive:
        return list(cached)
    return sorted((s for s in cached if s["isActive"]), key=lambda s: (s["sortOrder"], s["id"]))


async def api_ads_list(request: web.Request) -> web.Response:
    inc_all = str(request.query.get("all") or "") in ("1", "true")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                is_priv = has_admin_perm(u, "manageAds")
                return _json_ok({"ads": get_ad_slots(cur, include_inactive=(inc_all and is_priv))})

    return await run_db(_work)


async def api_ma_ad_save(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    aid = int(b.get("id") or 0)
    page_key = str(b.get("pageKey") or "cases").strip()
    if page_key not in _VALID_AD_PAGES:
        page_key = "cases"
    slot_pos = str(b.get("slotPos") or "TOP").strip().upper()
    if slot_pos not in _VALID_AD_POS:
        slot_pos = "TOP"
    sort_order = int(b.get("sortOrder") or 0)
    is_active = bool(b.get("isActive", True))
    has_ad = bool(b.get("hasAd", False))
    ad_title = str(b.get("adTitle") or "").strip()[:120]
    ad_text = str(b.get("adText") or "").strip()[:500]
    ad_cta = str(b.get("adCta") or "Перейти").strip()[:40]
    ad_img = str(b.get("adImageUrl") or "").strip()
    ad_url = str(b.get("adTargetUrl") or "").strip()[:400]
    style = _clean_ad_style(b.get("style"))
    ts = now_ms()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageAds")
                if aid > 0:
                    cur.execute(
                        """UPDATE carbonup_ad_slots
                        SET page_key=%s, slot_pos=%s, sort_order=%s, is_active=%s, has_ad=%s,
                            ad_title=%s, ad_text=%s, ad_cta=%s, ad_image_url=%s, ad_target_url=%s,
                            style_json=%s, updated_at=%s
                        WHERE id=%s RETURNING *""",
                        (page_key, slot_pos, sort_order, is_active, has_ad, ad_title, ad_text, ad_cta, ad_img, ad_url, json.dumps(style), ts, aid),
                    )
                    row = cur.fetchone()
                    if not row:
                        return _json_err("Рекламный блок не найден", 404)
                else:
                    cur.execute(
                        """INSERT INTO carbonup_ad_slots
                        (page_key, slot_pos, sort_order, is_active, has_ad, ad_title, ad_text, ad_cta, ad_image_url, ad_target_url, style_json, created_at, updated_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                        (page_key, slot_pos, sort_order, is_active, has_ad, ad_title, ad_text, ad_cta, ad_img, ad_url, json.dumps(style), ts, ts),
                    )
                    row = cur.fetchone()
                cache_del("ad_slots_all")
                return _json_ok({"ad": _serialize_ad_slot(row), "ads": get_ad_slots(cur, True)})

    return await run_db(_work)


async def api_ma_ad_delete(request: web.Request) -> web.Response:
    aid = int(request.match_info.get("ad_id", 0))

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                u = _require_auth(request, cur)
                _require_admin_perm(u, "manageAds")
                cur.execute("DELETE FROM carbonup_ad_slots WHERE id=%s", (aid,))
                cache_del("ad_slots_all")
                return _json_ok({"ok": True, "ads": get_ad_slots(cur, True)})

    return await run_db(_work)


# ==============================================================================
# 9. /admin WEB CONSOLE APIs & HTML
# ==============================================================================
def get_web_admin(request: web.Request, cur) -> Optional[dict[str, Any]]:
    tok = request.cookies.get("carbonup_adm_tok", "").strip() or request.headers.get("X-Admin-Token", "").strip()
    if not tok:
        return None
    cur.execute(
        """SELECT a.* FROM carbonup_bot_web_sessions s
        JOIN carbonup_bot_web_admins a ON a.id = s.admin_id
        WHERE s.token=%s AND s.expires_at > %s""",
        (tok, now_ms()),
    )
    return cur.fetchone()


async def api_web_adm_login(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    uname = str(b.get("username") or "").strip()
    pw = str(b.get("password") or "")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM carbonup_bot_web_admins WHERE LOWER(username)=LOWER(%s)", (uname,))
                adm = cur.fetchone()
                if not adm or not verify_password(pw, adm["password_hash"]):
                    return _json_err("Неверный логин или пароль", 401)
                tok = secrets.token_urlsafe(32)
                ts = now_ms()
                cur.execute("INSERT INTO carbonup_bot_web_sessions (token, admin_id, expires_at, created_at) VALUES (%s,%s,%s,%s)", (tok, adm["id"], ts + ADMIN_SESSION_TTL_SEC * 1000, ts))
                resp = _json_ok({"token": tok, "admin": {"id": adm["id"], "username": adm["username"], "role": adm["role"], "perms": safe_json_loads(adm["perms_json"], [])}})
                resp.set_cookie("carbonup_adm_tok", tok, max_age=ADMIN_SESSION_TTL_SEC, httponly=True, samesite="Lax")
                return resp

    return await run_db(_work)


async def api_web_adm_logout(request: web.Request) -> web.Response:
    tok = request.cookies.get("carbonup_adm_tok", "").strip() or request.headers.get("X-Admin-Token", "").strip()

    def _work() -> web.Response:
        if tok:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM carbonup_bot_web_sessions WHERE token=%s", (tok,))
        resp = _json_ok({"ok": True})
        resp.del_cookie("carbonup_adm_tok")
        return resp

    return await run_db(_work)


async def api_web_adm_update_account(request: web.Request) -> web.Response:
    tok = request.cookies.get("carbonup_adm_tok", "").strip() or request.headers.get("X-Admin-Token", "").strip()
    b = safe_json_loads(await request.text(), {})
    cur_pw = str(b.get("currentPassword") or "")
    new_uname = str(b.get("newUsername") or "").strip()[:40]
    new_pw = str(b.get("newPassword") or "")
    if not cur_pw:
        return _json_err("Введите текущий пароль")
    if new_uname and len(new_uname) < 3:
        return _json_err("Логин должен быть от 3 символов")
    if new_pw and len(new_pw) < 4:
        return _json_err("Новый пароль должен быть от 4 символов")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401)
                if not verify_password(cur_pw, adm["password_hash"]):
                    return _json_err("Текущий пароль указан неверно", 403)
                aid = int(adm["id"])
                target_uname = new_uname or str(adm["username"])
                if target_uname.lower() != str(adm["username"]).lower():
                    cur.execute(
                        "SELECT id FROM carbonup_bot_web_admins WHERE LOWER(username)=LOWER(%s) AND id<>%s",
                        (target_uname, aid),
                    )
                    if cur.fetchone():
                        return _json_err("Такой логин уже занят")
                if not new_pw and target_uname == str(adm["username"]):
                    return _json_err("Укажите новый логин или новый пароль")
                if new_pw:
                    cur.execute(
                        "UPDATE carbonup_bot_web_admins SET username=%s, password_hash=%s WHERE id=%s RETURNING id, username, role",
                        (target_uname, hash_password(new_pw), aid),
                    )
                    if tok:
                        cur.execute("DELETE FROM carbonup_bot_web_sessions WHERE admin_id=%s AND token<>%s", (aid, tok))
                else:
                    cur.execute(
                        "UPDATE carbonup_bot_web_admins SET username=%s WHERE id=%s RETURNING id, username, role",
                        (target_uname, aid),
                    )
                fresh = cur.fetchone() or {}
                return _json_ok({
                    "ok": True,
                    "admin": {"id": fresh.get("id", aid), "username": fresh.get("username", target_uname), "role": fresh.get("role", adm["role"])},
                })

    return await run_db(_work)


def _fetch_web_adm_bot_users(cur: Any, q: str = "", limit: int = 80) -> list[dict[str, Any]]:
    q_clean = str(q or "").strip().lower()
    q_tag = q_clean.lstrip("@")
    lim = max(1, min(200, int(limit or 80)))
    where_sql = ""
    params: list[Any] = []
    if q_clean:
        where_sql = """WHERE CAST(b.tg_user_id AS TEXT)=%s
            OR LOWER(COALESCE(b.username,'')) LIKE %s
            OR LOWER(COALESCE(b.first_name,'')) LIKE %s
            OR LOWER(COALESCE(p.entry_tag,'')) LIKE %s
            OR LOWER(COALESCE(p.title_first,'')) LIKE %s
            OR CAST(COALESCE(b.linked_uid, p.rec_uid, 0) AS TEXT)=%s"""
        params.extend([q_clean, f"%{q_tag}%", f"%{q_clean}%", f"%{q_tag}%", f"%{q_clean}%", q_clean])
    params.append(lim)
    cur.execute(
        f"""SELECT b.tg_user_id, b.username, b.first_name, b.last_name,
               COALESCE(b.linked_uid, p.rec_uid) AS linked_uid,
               b.first_seen_at AS tg_first_seen_at, b.last_seen_at AS tg_last_seen_at,
               COALESCE((SELECT COUNT(*) FROM carbonup_bot_messages m WHERE m.tg_user_id=b.tg_user_id), 0) AS messages_count,
               lm.text AS last_msg_text, lm.direction AS last_msg_dir, lm.created_at AS last_msg_at,
               p.entry_tag AS app_login, p.stars_balance AS app_stars,
               p.last_seen_at AS app_last_seen_at, p.online_flag AS app_online_flag
        FROM carbonup_bot_users b
        LEFT JOIN carbonup_profiles p ON (p.rec_uid=b.linked_uid OR (b.linked_uid IS NULL AND p.tg_user_id=b.tg_user_id))
        LEFT JOIN LATERAL (
            SELECT text, direction, created_at FROM carbonup_bot_messages m2
            WHERE m2.tg_user_id=b.tg_user_id ORDER BY m2.created_at DESC, m2.id DESC LIMIT 1
        ) lm ON TRUE
        {where_sql}
        ORDER BY GREATEST(COALESCE(lm.created_at,0), COALESCE(b.last_seen_at,0), COALESCE(p.last_seen_at,0)) DESC
        LIMIT %s""",
        tuple(params),
    )
    now_t = now_ms()
    return [
        {
            "tgUserId": r.get("tg_user_id"),
            "username": r.get("username") or "",
            "firstName": r.get("first_name") or "",
            "lastName": r.get("last_name") or "",
            "linkedUid": r.get("linked_uid"),
            "appLogin": r.get("app_login") or "",
            "appStars": floor_quarter(r.get("app_stars") or 0.0) if r.get("app_login") else None,
            "tgFirstSeenAt": int(r.get("tg_first_seen_at") or 0),
            "tgLastSeenAt": int(r.get("tg_last_seen_at") or 0),
            "last_seen_at": int(r.get("tg_last_seen_at") or 0),
            "miniAppLastSeenAt": int(r.get("app_last_seen_at") or 0),
            "miniAppOnline": bool(r.get("app_online_flag")) and (now_t - int(r.get("app_last_seen_at") or 0) < 90_000),
            "messagesCount": int(r.get("messages_count") or 0),
            "lastMsgText": str(r.get("last_msg_text") or ""),
            "lastMsgDir": str(r.get("last_msg_dir") or ""),
            "lastMsgAt": int(r.get("last_msg_at") or 0),
        }
        for r in cur.fetchall()
    ]


async def api_web_adm_dashboard(request: web.Request) -> web.Response:
    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401)
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(stars_balance),0) AS tot_stars FROM carbonup_profiles")
                pr = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_withdrawals WHERE status='PENDING'")
                pend_w = int((cur.fetchone() or {}).get("cnt") or 0)
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(opened_count),0) AS tot_open FROM carbonup_cases")
                cr = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(bet_stars),0) AS tot_bet, COALESCE(SUM(payout_stars),0) AS tot_pay FROM carbonup_game_rounds WHERE status='FINISHED'")
                gr = cur.fetchone() or {}
                cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(stars_amount),0) AS xtr_sum FROM carbonup_stars_orders WHERE status='PAID'")
                sr = cur.fetchone() or {}
                sc = get_sys_config(cur)
                cur.execute("SELECT w.id, w.kind, w.gift_title, w.stars_amount, w.target_address, w.status, w.created_at, p.entry_tag FROM carbonup_withdrawals w LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id ORDER BY CASE WHEN w.status='PENDING' THEN 0 ELSE 1 END, w.created_at DESC LIMIT 30")
                wds = [{"id": w["id"], "login": w.get("entry_tag") or "", "kind": w["kind"], "giftTitle": w["gift_title"], "starsAmount": float(w["stars_amount"]), "targetAddress": w["target_address"], "status": w["status"], "createdAt": w["created_at"]} for w in cur.fetchall()]
                bu = _fetch_web_adm_bot_users(cur, "", 80)
                return _json_ok({
                    "admin": {"id": adm["id"], "username": adm["username"], "role": adm["role"]},
                    "kpis": {
                        "usersCount": int(pr.get("cnt") or 0),
                        "usersStarsSum": round(float(pr.get("tot_stars") or 0), 2),
                        "pendingWithdrawals": pend_w,
                        "casesOpened": int(cr.get("tot_open") or 0),
                        "gamesPlayed": int(gr.get("cnt") or 0),
                        "gamesVolume": round(float(gr.get("tot_bet") or 0), 2),
                        "starsPaidCount": int(sr.get("cnt") or 0),
                        "xtrTotal": int(sr.get("xtr_sum") or 0),
                    },
                    "settings": serialize_settings(sc),
                    "withdrawals": wds,
                    "botUsers": bu,
                })

    return await run_db(_work)


async def api_web_adm_bot_users(request: web.Request) -> web.Response:
    q = str(request.query.get("q") or "").strip()

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401)
                return _json_ok({"botUsers": _fetch_web_adm_bot_users(cur, q, 150)})

    return await run_db(_work)


async def api_web_adm_bot_messages(request: web.Request) -> web.Response:
    try:
        tg_uid = int(request.match_info.get("tg_uid", 0))
    except Exception:
        tg_uid = 0
    if tg_uid <= 0:
        return _json_err("Неверный Telegram ID")

    def _work() -> web.Response:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401)
                cur.execute(
                    """SELECT b.tg_user_id, b.username, b.first_name, b.last_name,
                           COALESCE(b.linked_uid, p.rec_uid) AS linked_uid,
                           b.first_seen_at AS tg_first_seen_at, b.last_seen_at AS tg_last_seen_at,
                           p.entry_tag AS app_login, p.title_first AS app_first_name,
                           p.stars_balance AS app_stars, p.rank_badge AS app_role,
                           p.ban_flag AS app_ban_flag, p.ban_until_ms AS app_ban_until,
                           p.last_seen_at AS app_last_seen_at, p.online_flag AS app_online_flag
                    FROM carbonup_bot_users b
                    LEFT JOIN carbonup_profiles p ON (p.rec_uid=b.linked_uid OR (b.linked_uid IS NULL AND p.tg_user_id=b.tg_user_id))
                    WHERE b.tg_user_id=%s
                    LIMIT 1""",
                    (tg_uid,),
                )
                u_row = cur.fetchone()
                if not u_row:
                    cur.execute(
                        """SELECT rec_uid AS linked_uid, tg_user_id, tg_username AS username, title_first AS first_name, '' AS last_name,
                               tg_first_seen_at, tg_last_seen_at, entry_tag AS app_login, title_first AS app_first_name,
                               stars_balance AS app_stars, rank_badge AS app_role, ban_flag AS app_ban_flag, ban_until_ms AS app_ban_until,
                               last_seen_at AS app_last_seen_at, online_flag AS app_online_flag
                        FROM carbonup_profiles WHERE tg_user_id=%s LIMIT 1""",
                        (tg_uid,),
                    )
                    u_row = cur.fetchone()
                cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_bot_messages WHERE tg_user_id=%s", (tg_uid,))
                total_cnt = int((cur.fetchone() or {}).get("cnt") or 0)
                cur.execute(
                    """SELECT id, direction, text, msg_type, created_at FROM (
                        SELECT id, direction, text, msg_type, created_at
                        FROM carbonup_bot_messages
                        WHERE tg_user_id=%s
                        ORDER BY created_at DESC, id DESC
                        LIMIT 1000
                    ) sub ORDER BY created_at ASC, id ASC""",
                    (tg_uid,),
                )
                msgs = [
                    {
                        "id": int(m["id"]),
                        "direction": str(m.get("direction") or "IN"),
                        "text": str(m.get("text") or ""),
                        "msgType": str(m.get("msg_type") or "text"),
                        "createdAt": int(m.get("created_at") or 0),
                    }
                    for m in cur.fetchall()
                ]
                now_t = now_ms()
                u_info = {
                    "tgUserId": tg_uid,
                    "username": str((u_row or {}).get("username") or ""),
                    "firstName": str((u_row or {}).get("first_name") or ""),
                    "lastName": str((u_row or {}).get("last_name") or ""),
                    "linkedUid": (u_row or {}).get("linked_uid"),
                    "appLogin": str((u_row or {}).get("app_login") or ""),
                    "appFirstName": str((u_row or {}).get("app_first_name") or ""),
                    "appStars": floor_quarter((u_row or {}).get("app_stars") or 0.0) if (u_row and u_row.get("app_login")) else None,
                    "appRole": str((u_row or {}).get("app_role") or ""),
                    "tgFirstSeenAt": int((u_row or {}).get("tg_first_seen_at") or 0),
                    "tgLastSeenAt": int((u_row or {}).get("tg_last_seen_at") or 0),
                    "miniAppLastSeenAt": int((u_row or {}).get("app_last_seen_at") or 0),
                    "miniAppOnline": bool((u_row or {}).get("app_online_flag")) and (now_t - int((u_row or {}).get("app_last_seen_at") or 0) < 90_000),
                    "messagesCount": total_cnt,
                }
                return _json_ok({"user": u_info, "messages": msgs, "totalCount": total_cnt})

    return await run_db(_work)


async def api_web_adm_bot_send(request: web.Request) -> web.Response:
    try:
        tg_uid = int(request.match_info.get("tg_uid", 0))
    except Exception:
        tg_uid = 0
    if tg_uid <= 0:
        return _json_err("Неверный Telegram ID")
    b = safe_json_loads(await request.text(), {})
    txt = str(b.get("text") or "").strip()[:4000]
    if not txt:
        return _json_err("Введите текст сообщения")

    def _auth_only() -> Optional[web.Response]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401)
                return None

    err = await run_db(_auth_only)
    if err is not None:
        return err

    res = await tg_send_message(tg_uid, txt, log_out=False)
    if not res.get("ok"):
        return _json_err(str(res.get("description") or "Не удалось отправить сообщение в Telegram"))

    ts = now_ms()

    def _save_msg() -> dict[str, Any]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO carbonup_bot_messages (tg_user_id, direction, text, msg_type, created_at) VALUES (%s,'OUT',%s,'admin_dm',%s) RETURNING id, direction, text, msg_type, created_at",
                    (tg_uid, txt, ts),
                )
                row = cur.fetchone() or {}
                cur.execute(
                    "INSERT INTO carbonup_bot_users (tg_user_id, username, first_name, last_name, first_seen_at, last_seen_at) VALUES (%s,'','','',%s,0) ON CONFLICT (tg_user_id) DO NOTHING",
                    (tg_uid, ts),
                )
                return {
                    "id": int(row.get("id") or 0),
                    "direction": "OUT",
                    "text": txt,
                    "msgType": "admin_dm",
                    "createdAt": int(row.get("created_at") or ts),
                }

    saved = await run_db(_save_msg)
    return _json_ok({"ok": True, "message": saved})


async def api_web_adm_wd_resolve(request: web.Request) -> web.Response:
    wid = int(request.match_info.get("wid", 0))
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    note = str(b.get("adminNote") or "").strip()[:240]

    def _work() -> tuple[Optional[web.Response], Optional[int], str]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401), None, ""
                cur.execute("SELECT id, user_id, status, inventory_id, stars_amount FROM carbonup_withdrawals WHERE id=%s FOR UPDATE", (wid,))
                w = cur.fetchone()
                if not w or w["status"] != "PENDING":
                    return _json_err("Заявка уже обработана"), None, ""
                uid = int(w["user_id"])
                ts = now_ms()
                cur.execute("UPDATE carbonup_withdrawals SET status=%s, admin_note=%s, processed_at=%s WHERE id=%s", (decision, note, ts, wid))
                if decision == "APPROVED":
                    if w["inventory_id"]:
                        cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                        cache_del("inv_liability_stars")
                    apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
                    cache_del("real_cashflow_stars")
                    create_notice(cur, uid, "Вывод одобрен", f"Заявка #{wid} одобрена! {note}".strip(), "SUCCESS")
                    tg_msg = f"<b>Вывод #{wid} одобрен!</b> {html_lib.escape(note)}"
                else:
                    if w["inventory_id"]:
                        cur.execute("UPDATE carbonup_user_inventory SET status='HELD', withdrawal_id=NULL, updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                    else:
                        cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (float(w["stars_amount"] or 0.0), uid))
                    create_notice(cur, uid, "Вывод отклонён", f"Заявка #{wid} отклонена, баланс возвращён. {note}".strip(), "WARN")
                    tg_msg = f"<b>Вывод #{wid} отклонён</b>, средства возвращены. {html_lib.escape(note)}"
                cur.execute("SELECT tg_user_id, notify_withdrawals_tg FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                pr = cur.fetchone()
                tg_uid = int(pr["tg_user_id"]) if (pr and pr.get("tg_user_id") and pr.get("notify_withdrawals_tg", True)) else None
                return None, tg_uid, tg_msg

    err_resp, tg_uid, tg_msg = await run_db(_work)
    if err_resp is not None:
        return err_resp
    if tg_uid:
        _schedule_tg_notify(tg_uid, tg_msg)
    return _json_ok({"ok": True})


async def api_web_adm_wd_bulk_resolve(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    note = str(b.get("adminNote") or "").strip()[:240]
    if decision not in ("APPROVED", "REJECTED"):
        return _json_err("Неверное решение")

    def _work() -> tuple[Optional[web.Response], int, list[tuple[int, str]]]:
        notifs: list[tuple[int, str]] = []
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401), 0, []
                cur.execute("SELECT id, user_id, status, inventory_id, stars_amount FROM carbonup_withdrawals WHERE status='PENDING' FOR UPDATE")
                rows = cur.fetchall()
                if not rows:
                    return _json_err("Нет ожидающих заявок"), 0, []
                ts = now_ms()
                for w in rows:
                    wid = int(w["id"])
                    uid = int(w["user_id"])
                    cur.execute("UPDATE carbonup_withdrawals SET status=%s, admin_note=%s, processed_at=%s WHERE id=%s", (decision, note, ts, wid))
                    if decision == "APPROVED":
                        if w["inventory_id"]:
                            cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                            cache_del("inv_liability_stars")
                        apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
                        cache_del("real_cashflow_stars")
                        create_notice(cur, uid, "Вывод одобрен", f"Заявка #{wid} одобрена! {note}".strip(), "SUCCESS")
                        tg_msg = f"<b>Вывод #{wid} одобрен!</b> {html_lib.escape(note)}"
                    else:
                        if w["inventory_id"]:
                            cur.execute("UPDATE carbonup_user_inventory SET status='HELD', withdrawal_id=NULL, updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                        else:
                            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (float(w["stars_amount"] or 0.0), uid))
                        create_notice(cur, uid, "Вывод отклонён", f"Заявка #{wid} отклонена, баланс возвращён. {note}".strip(), "WARN")
                        tg_msg = f"<b>Вывод #{wid} отклонён</b>, средства возвращены. {html_lib.escape(note)}"
                    cur.execute("SELECT tg_user_id, notify_withdrawals_tg FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                    pr = cur.fetchone()
                    if pr and pr.get("tg_user_id") and pr.get("notify_withdrawals_tg", True):
                        notifs.append((int(pr["tg_user_id"]), tg_msg))
                return None, len(rows), notifs

    err_resp, cnt, notifs = await run_db(_work)
    if err_resp is not None:
        return err_resp
    for tg_u, msg in notifs:
        _schedule_tg_notify(tg_u, msg)
    return _json_ok({"ok": True, "processedCount": cnt})


async def api_web_adm_broadcast(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    txt = str(b.get("text") or "").strip()
    if not txt:
        return _json_err("Введите текст рассылки")

    def _load_targets() -> tuple[Optional[web.Response], str, list[int]]:
        with db_conn() as conn:
            with conn.cursor() as cur:
                adm = get_web_admin(request, cur)
                if not adm:
                    return _json_err("Не авторизован", 401), "", []
                cur.execute("SELECT tg_user_id FROM carbonup_bot_users")
                return None, str(adm["username"]), [int(r["tg_user_id"]) for r in cur.fetchall()]

    err_resp, adm_uname, targets = await run_db(_load_targets)
    if err_resp is not None:
        return err_resp
    sent, fail = 0, 0
    for tid in targets:
        res = await tg_send_message(tid, txt)
        if res.get("ok"):
            sent += 1
        else:
            fail += 1
        await asyncio.sleep(0.04)

    def _log_bc() -> None:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO carbonup_bot_broadcasts (admin_username, text, sent_count, failed_count, created_at) VALUES (%s,%s,%s,%s,%s)",
                    (adm_uname, txt[:2000], sent, fail, now_ms()),
                )

    await run_db(_log_bc)
    return _json_ok({"sent": sent, "failed": fail})


ADMIN_PORTAL_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>URBAN GIFTS — Админ-панель</title>
<style>
:root{--bg:#050608;--card:#141720;--border:#262B38;--cyan:#4D7CFF;--gold:#FFC107;--green:#00E676;--red:#EF4444;--txt:#F8FAFC;--muted:#94A3B8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:14px}
.wrap{max-width:1160px;margin:0 auto;padding:18px}
.card{background:var(--card);border:1px solid var(--border);border-radius:18px;padding:16px;margin-bottom:14px;box-shadow:0 8px 24px rgba(0,0,0,.45)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.btn{padding:9px 14px;border-radius:12px;border:none;cursor:pointer;font-weight:700;font-size:13px;transition:transform .16s cubic-bezier(.34,1.5,.64,1),filter .16s ease,box-shadow .18s ease}
.btn:active{transform:scale(.94)}
.btn-sm{padding:6px 11px;font-size:12px;border-radius:10px}
.btn-cyan{background:linear-gradient(135deg,#091D54,#163896);color:#EEF4FF;border:1px solid rgba(91,135,255,.45);box-shadow:0 4px 14px rgba(9,29,84,.5)}
.btn-ghost{background:#1B2030;color:#CBD5E1;border:1px solid var(--border)}
.btn-ok{background:#00E676;color:#04150A}.btn-no{background:#EF4444;color:#fff}
.inp{width:100%;padding:10px 12px;border-radius:12px;border:1px solid var(--border);background:#0B0D12;color:var(--txt);margin-bottom:8px;transition:border-color .18s ease,box-shadow .18s ease;font-family:inherit;font-size:13.5px}
.inp:focus{outline:none;border-color:#3B68E8;box-shadow:0 0 0 3px rgba(22,56,150,.32)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid rgba(148,163,184,.16);text-align:left;vertical-align:middle}
th{color:#8CB0FF}
.pill{display:inline-block;padding:2px 8px;border-radius:8px;font-size:11px;font-weight:800;background:rgba(16,42,118,.52);color:#C7DCFF;border:1px solid rgba(62,108,232,.42)}
.modal-bg{position:fixed;inset:0;background:rgba(3,5,10,.78);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px;z-index:1000}
.modal-box{width:100%;max-width:680px;max-height:90vh;display:flex;flex-direction:column;background:#111520;border:1px solid #2A3550;border-radius:20px;box-shadow:0 20px 50px rgba(0,0,0,.7);overflow:hidden}
.modal-hd{padding:14px 16px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;gap:10px;background:#0C101A}
.modal-bd{padding:14px 16px;overflow-y:auto;flex:1}
.chat-feed{display:flex;flex-direction:column;gap:8px;min-height:260px;max-height:48vh;overflow-y:auto;padding:12px;background:#07090F;border:1px solid var(--border);border-radius:14px}
.msg-row{display:flex;flex-direction:column;max-width:84%}
.msg-row.in{align-self:flex-start;align-items:flex-start}
.msg-row.out{align-self:flex-end;align-items:flex-end}
.msg-bub{padding:9px 12px;border-radius:14px;white-space:pre-wrap;word-break:break-word;line-height:1.4;font-size:13px}
.msg-row.in .msg-bub{background:#192033;border:1px solid rgba(148,163,184,.22);color:#F1F5F9;border-bottom-left-radius:4px}
.msg-row.out .msg-bub{background:linear-gradient(135deg,#0B2466,#163B9E);border:1px solid rgba(91,135,255,.45);color:#EEF4FF;border-bottom-right-radius:4px}
.msg-meta{font-size:11px;color:var(--muted);margin-top:3px;display:flex;gap:6px;align-items:center}
.msg-preview{max-width:240px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#CBD5E1;font-size:12px}
</style>
</head>
<body>
<div class="wrap" id="admRoot"></div>
<div id="admModalRoot"></div>
<script>
const root = document.getElementById('admRoot');
const modalRoot = document.getElementById('admModalRoot');
const STATUS_RU = {
  PENDING:'В обработке', APPROVED:'Одобрено', REJECTED:'Отклонено', PAID:'Оплачено',
  HELD:'В инвентаре', SOLD:'Продано', WITHDRAWN:'Выведено', WITHDRAW_PENDING:'На выводе',
  NFT_GIFT:'NFT-подарок', REGULAR_GIFT:'Подарок', STARS:'Звёзды', TON:'TON / GRAM', GRAM:'TON / GRAM'
};
const MSG_TYPE_RU = {
  text:'Текст', callback:'Кнопка', payment:'Оплата', invoice:'Счёт Stars', admin_dm:'Личное от админа',
  photo:'Фото', sticker:'Стикер', voice:'Голосовое', video_note:'Кружок', video:'Видео',
  animation:'GIF', document:'Файл', audio:'Аудио', gift:'Подарок', contact:'Контакт', location:'Гео', media:'Медиа'
};
let CURRENT_ADMIN = null;
let BOT_USERS_CACHE = [];
let BOT_QUERY = '';
let ACTIVE_CHAT_TG_ID = 0;

function ruStatus(v){ return STATUS_RU[String(v||'').toUpperCase()] || String(v||''); }
async function admApi(p, o={}){
  const r = await fetch(p, Object.assign({headers:{'Content-Type':'application/json'}, credentials:'include'}, o));
  const d = await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(d.error || ('HTTP '+r.status));
  return d;
}
function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
function fmtTs(ms){ const n=Number(ms||0); return n ? new Date(n).toLocaleString('ru-RU') : '—'; }

function renderBotUsersRows(list){
  const tb = document.getElementById('botUsersTbody');
  if(!tb) return;
  if(!list || !list.length){
    tb.innerHTML = '<tr><td colspan="7" style="color:var(--muted)">Пользователи не найдены</td></tr>';
    return;
  }
  tb.innerHTML = list.map(u=>{
    const dirLbl = u.lastMsgDir === 'OUT' ? 'Бот: ' : (u.lastMsgDir === 'IN' ? 'Юзер: ' : '');
    const preview = u.lastMsgText ? (dirLbl + u.lastMsgText) : '—';
    return `<tr>
      <td>${u.appLogin ? '<b>@'+esc(u.appLogin)+'</b>' : '<span style="color:var(--muted)">Не привязан</span>'}${u.appStars!=null?`<div style="color:var(--gold);font-size:11.5px">${u.appStars} ⭐</div>`:''}</td>
      <td><div>${esc(u.firstName||'Пользователь')}${u.username ? ' (@'+esc(u.username)+')' : ''}</div><div style="color:var(--muted);font-size:11px">TG ID: <code>${u.tgUserId}</code></div></td>
      <td><div class="msg-preview" title="${esc(preview)}">${esc(preview)}</div><div style="color:var(--muted);font-size:11px">${u.lastMsgAt ? fmtTs(u.lastMsgAt) : ''}</div></td>
      <td>${fmtTs(u.tgLastSeenAt)}</td>
      <td>${u.miniAppOnline ? '<span class="pill" style="background:rgba(0,230,118,.18);color:#6EE7B7;border-color:rgba(0,230,118,.4)">В сети сейчас</span>' : fmtTs(u.miniAppLastSeenAt)}</td>
      <td><b>${Number(u.messagesCount||0)}</b></td>
      <td><button class="btn btn-cyan btn-sm" onclick="openBotChat(${u.tgUserId})">Чат / Написать</button></td>
    </tr>`;
  }).join('');
}

async function loadPortal(){
  try{
    const d = await admApi('/api/web-admin/dashboard');
    CURRENT_ADMIN = d.admin;
    BOT_USERS_CACHE = d.botUsers || [];
    const k = d.kpis, s = d.settings;
    root.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px">
        <div><h2 style="margin:0">URBAN GIFTS — Веб-консоль</h2><div style="color:var(--muted)">Оператор: <b id="admOpName">${esc(d.admin.username)}</b> (${esc(d.admin.role)})</div></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-ghost" onclick="openCredsModal()">Сменить ник / пароль</button>
          <button class="btn btn-cyan" onclick="loadPortal()">Обновить</button>
          <button class="btn btn-no" onclick="doAdmLogout()">Выйти</button>
        </div>
      </div>
      <div class="grid">
        <div class="card"><div style="color:var(--muted)">Игроков</div><div style="font-size:24px;font-weight:900">${k.usersCount}</div><div style="color:var(--gold)">Балансы: ${k.usersStarsSum} ⭐</div></div>
        <div class="card"><div style="color:var(--muted)">Резерв экономики</div><div style="font-size:24px;font-weight:900;color:var(--green)">${s.economyReserve} ⭐</div><div style="color:var(--muted)">Вход ${s.economyTotalIn} / Выход ${s.economyTotalOut}</div></div>
        <div class="card"><div style="color:var(--muted)">Касса (Пополнено − Выведено)</div><div style="font-size:24px;font-weight:900;color:${Number(s.realCashflowDiffStars||0)>=0?'var(--green)':'#EF4444'}">${Number(s.realCashflowDiffStars||0)>=0?'+':''}${Number(s.realCashflowDiffStars||0)} ⭐</div><div style="color:var(--muted)">Пополнено ${s.realTopupStars||0} / Выведено ${s.realWithdrawStars||0}</div></div>
        <div class="card"><div style="color:var(--muted)">Кейсы / Игры</div><div style="font-size:24px;font-weight:900">${k.casesOpened} / ${k.gamesPlayed}</div><div style="color:var(--cyan)">Оборот игр: ${k.gamesVolume} ⭐</div></div>
        <div class="card"><div style="color:var(--muted)">Ожидают вывода</div><div style="font-size:24px;font-weight:900;color:var(--gold)">${k.pendingWithdrawals}</div><div style="color:var(--muted)">Оплат Stars: ${k.starsPaidCount} (${k.xtrTotal} stars)</div></div>
      </div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
          <h3 style="margin:0">Заявки на вывод</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ok" onclick="bulkResWd('APPROVED')">Одобрить все</button>
            <button class="btn btn-no" onclick="bulkResWd('REJECTED')">Отклонить все</button>
          </div>
        </div>
        <div style="overflow-x:auto">
        <table>
          <thead><tr><th>#</th><th>Игрок</th><th>Тип / Предмет</th><th>Сумма</th><th>Куда</th><th>Статус</th><th>Действия</th></tr></thead>
          <tbody>
            ${(d.withdrawals||[]).map(w=>`<tr>
              <td>#${w.id}</td>
              <td>@${esc(w.login)}</td>
              <td>${esc(w.giftTitle || ruStatus(w.kind))}</td>
              <td>${w.starsAmount} ⭐</td>
              <td><code>${esc(w.targetAddress)}</code></td>
              <td><span class="pill">${esc(ruStatus(w.status))}</span></td>
              <td>${w.status==='PENDING'?`<button class="btn btn-ok btn-sm" onclick="resWd(${w.id},'APPROVED')">Одобрить</button> <button class="btn btn-no btn-sm" onclick="resWd(${w.id},'REJECTED')">Отклонить</button>`:'—'}</td>
            </tr>`).join('')}
          </tbody>
        </table></div>
      </div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
          <div>
            <h3 style="margin:0">Диалоги с пользователями (TG Бот и Mini App)</h3>
            <div style="color:var(--muted);font-size:12px">Просмотр полной переписки с ботом (включая старые сообщения) и отправка личных сообщений</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <input id="directTgIdInp" class="inp" style="width:170px;margin:0;padding:7px 10px" placeholder="TG ID для чата"/>
            <button class="btn btn-ghost btn-sm" onclick="openChatByInput()">Открыть по ID</button>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
          <input id="botSearchInp" class="inp" style="flex:1;min-width:220px;margin:0" placeholder="Поиск: @tg_username, имя, @логин, TG ID..." value="${esc(BOT_QUERY)}" onkeydown="if(event.key==='Enter')searchBotUsers()"/>
          <button class="btn btn-cyan" onclick="searchBotUsers()">Найти</button>
          <button class="btn btn-ghost" onclick="resetBotSearch()">Сбросить</button>
        </div>
        <div style="overflow-x:auto">
        <table>
          <thead><tr><th>Mini App</th><th>Telegram / ID</th><th>Последнее сообщение</th><th>Был в TG боте</th><th>Был в Mini App</th><th>Сообщений</th><th>Действие</th></tr></thead>
          <tbody id="botUsersTbody"></tbody>
        </table></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0">Рассылка в Telegram-бот</h3>
        <textarea id="bcTxt" class="inp" rows="3" placeholder="HTML-сообщение всем пользователям бота..."></textarea>
        <button class="btn btn-cyan" onclick="sendBc()">Отправить рассылку</button>
      </div>
    `;
    renderBotUsersRows(BOT_USERS_CACHE);
  }catch(_){
    root.innerHTML = `<div class="card" style="max-width:400px;margin:60px auto">
      <h2 style="margin-top:0">Вход в URBAN GIFTS /admin</h2>
      <input id="al" class="inp" placeholder="Логин" value="admin"/>
      <input id="ap" type="password" class="inp" placeholder="Пароль" onkeydown="if(event.key==='Enter')doAdmLogin()"/>
      <button class="btn btn-cyan" style="width:100%" onclick="doAdmLogin()">Войти</button>
      <div id="aerr" style="color:var(--red);margin-top:8px"></div>
    </div>`;
  }
}

async function searchBotUsers(){
  BOT_QUERY = (document.getElementById('botSearchInp')?.value || '').trim();
  const r = await admApi('/api/web-admin/bot-users?q=' + encodeURIComponent(BOT_QUERY));
  BOT_USERS_CACHE = r.botUsers || [];
  renderBotUsersRows(BOT_USERS_CACHE);
}
async function resetBotSearch(){
  BOT_QUERY = '';
  const el = document.getElementById('botSearchInp');
  if(el) el.value = '';
  await searchBotUsers();
}
function openChatByInput(){
  const val = Number((document.getElementById('directTgIdInp')?.value || '').trim());
  if(!val || val <= 0){ alert('Укажите корректный числовой Telegram ID'); return; }
  openBotChat(val);
}

function closeAdmModal(){
  ACTIVE_CHAT_TG_ID = 0;
  modalRoot.innerHTML = '';
}

function renderChatMessagesHtml(msgs){
  if(!msgs || !msgs.length){
    return '<div style="color:var(--muted);text-align:center;padding:30px">Сообщений в базе пока нет. Вы можете написать пользователю первым ниже.</div>';
  }
  return msgs.map(m=>{
    const isOut = String(m.direction||'IN').toUpperCase() === 'OUT';
    const who = isOut ? (m.msgType==='admin_dm' ? 'Админ (вы)' : 'Бот') : 'Пользователь';
    const tLbl = MSG_TYPE_RU[m.msgType] || m.msgType || '';
    return `<div class="msg-row ${isOut?'out':'in'}">
      <div class="msg-bub">${esc(m.text)}</div>
      <div class="msg-meta"><span>${who}</span>${tLbl?`<span>• ${esc(tLbl)}</span>`:''}<span>• ${fmtTs(m.createdAt)}</span></div>
    </div>`;
  }).join('');
}

async function openBotChat(tgUid){
  ACTIVE_CHAT_TG_ID = Number(tgUid);
  modalRoot.innerHTML = `<div class="modal-bg" onclick="if(event.target===this)closeAdmModal()">
    <div class="modal-box"><div class="modal-hd"><b>Загрузка переписки...</b><button class="btn btn-ghost btn-sm" onclick="closeAdmModal()">Закрыть</button></div><div class="modal-bd" style="color:var(--muted);padding:30px;text-align:center">Загружаем историю сообщений...</div></div>
  </div>`;
  try{
    const d = await admApi(`/api/web-admin/bot-users/${tgUid}/messages`);
    if(ACTIVE_CHAT_TG_ID !== Number(tgUid)) return;
    const u = d.user || {};
    const titleName = `${u.firstName||'Пользователь'}${u.username?' (@'+u.username+')':''}`;
    modalRoot.innerHTML = `<div class="modal-bg" onclick="if(event.target===this)closeAdmModal()">
      <div class="modal-box">
        <div class="modal-hd">
          <div style="min-width:0">
            <div style="font-weight:800;font-size:15px">${esc(titleName)}</div>
            <div style="color:var(--muted);font-size:12px">TG ID: <code>${u.tgUserId}</code> • ${u.appLogin ? 'Mini App: <b>@'+esc(u.appLogin)+'</b> ('+(u.appStars??0)+' ⭐)' : 'Mini App не привязан'} • Сообщений: <b>${d.totalCount||0}</b></div>
            <div style="color:var(--muted);font-size:11.5px;margin-top:2px">TG бот: ${fmtTs(u.tgLastSeenAt)} • Mini App: ${u.miniAppOnline?'<span style="color:#6EE7B7">В сети сейчас</span>':fmtTs(u.miniAppLastSeenAt)}</div>
          </div>
          <div style="display:flex;gap:6px;flex-shrink:0">
            <button class="btn btn-ghost btn-sm" onclick="openBotChat(${tgUid})">Обновить</button>
            <button class="btn btn-ghost btn-sm" onclick="closeAdmModal()">Закрыть</button>
          </div>
        </div>
        <div class="modal-bd" style="display:flex;flex-direction:column;gap:10px">
          <div class="chat-feed" id="admChatFeed">${renderChatMessagesHtml(d.messages||[])}</div>
          <div style="display:flex;flex-direction:column;gap:8px">
            <textarea id="dmMsgTxt" class="inp" rows="3" style="margin:0" placeholder="Написать сообщение лично этому пользователю в Telegram (поддерживается HTML, Ctrl+Enter для отправки)..." onkeydown="if((event.ctrlKey||event.metaKey)&&event.key==='Enter')sendDirectMsg(${tgUid})"></textarea>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <span id="dmErr" style="color:var(--red);font-size:12px"></span>
              <button id="dmSendBtn" class="btn btn-cyan" onclick="sendDirectMsg(${tgUid})">Отправить пользователю</button>
            </div>
          </div>
        </div>
      </div>
    </div>`;
    const feed = document.getElementById('admChatFeed');
    if(feed) feed.scrollTop = feed.scrollHeight;
  }catch(e){
    modalRoot.innerHTML = `<div class="modal-bg" onclick="if(event.target===this)closeAdmModal()">
      <div class="modal-box"><div class="modal-hd"><b>Ошибка</b><button class="btn btn-ghost btn-sm" onclick="closeAdmModal()">Закрыть</button></div><div class="modal-bd" style="color:var(--red)">${esc(e.message)}</div></div>
    </div>`;
  }
}

async function sendDirectMsg(tgUid){
  const ta = document.getElementById('dmMsgTxt');
  const errEl = document.getElementById('dmErr');
  const btn = document.getElementById('dmSendBtn');
  const txt = (ta?.value || '').trim();
  if(!txt){ if(errEl) errEl.textContent='Введите сообщение'; return; }
  if(errEl) errEl.textContent = '';
  if(btn) btn.disabled = true;
  try{
    await admApi(`/api/web-admin/bot-users/${tgUid}/send`, {method:'POST', body:JSON.stringify({text:txt})});
    if(ta) ta.value = '';
    await openBotChat(tgUid);
    if(BOT_QUERY) await searchBotUsers(); else loadPortal();
  }catch(e){
    if(errEl) errEl.textContent = e.message;
  }finally{
    if(btn) btn.disabled = false;
  }
}

function openCredsModal(){
  const curName = (CURRENT_ADMIN && CURRENT_ADMIN.username) || 'admin';
  modalRoot.innerHTML = `<div class="modal-bg" onclick="if(event.target===this)closeAdmModal()">
    <div class="modal-box" style="max-width:440px">
      <div class="modal-hd"><b>Смена ника и пароля админки</b><button class="btn btn-ghost btn-sm" onclick="closeAdmModal()">Закрыть</button></div>
      <div class="modal-bd">
        <div style="color:var(--muted);font-size:12px;margin-bottom:10px">Оставьте поле «Новый пароль» пустым, если хотите изменить только логин (ник).</div>
        <label style="font-size:12px;color:var(--muted)">Текущий пароль *</label>
        <input id="credCurPw" type="password" class="inp" placeholder="Введите текущий пароль"/>
        <label style="font-size:12px;color:var(--muted)">Новый логин (ник)</label>
        <input id="credNewU" class="inp" value="${esc(curName)}" placeholder="От 3 символов"/>
        <label style="font-size:12px;color:var(--muted)">Новый пароль (необязательно)</label>
        <input id="credNewPw" type="password" class="inp" placeholder="От 4 символов"/>
        <label style="font-size:12px;color:var(--muted)">Повторите новый пароль</label>
        <input id="credNewPw2" type="password" class="inp" placeholder="Повторите новый пароль"/>
        <div id="credErr" style="color:var(--red);font-size:12.5px;margin-bottom:8px"></div>
        <button class="btn btn-ok" style="width:100%" onclick="saveAdminCreds()">Сохранить изменения</button>
      </div>
    </div>
  </div>`;
}

async function saveAdminCreds(){
  const curPw = document.getElementById('credCurPw')?.value || '';
  const newU = (document.getElementById('credNewU')?.value || '').trim();
  const newPw = document.getElementById('credNewPw')?.value || '';
  const newPw2 = document.getElementById('credNewPw2')?.value || '';
  const errEl = document.getElementById('credErr');
  if(newPw && newPw !== newPw2){ errEl.textContent = 'Новые пароли не совпадают'; return; }
  errEl.textContent = '';
  try{
    const r = await admApi('/api/web-admin/account', {method:'POST', body:JSON.stringify({currentPassword:curPw, newUsername:newU, newPassword:newPw})});
    CURRENT_ADMIN = r.admin;
    closeAdmModal();
    alert('Данные входа обновлены! Текущий логин: ' + (r.admin?.username || newU));
    loadPortal();
  }catch(e){
    errEl.textContent = e.message;
  }
}

async function doAdmLogout(){
  await admApi('/api/web-admin/logout', {method:'POST'}).catch(()=>{});
  closeAdmModal();
  loadPortal();
}

async function doAdmLogin(){
  try{
    await admApi('/api/web-admin/login',{method:'POST',body:JSON.stringify({username:document.getElementById('al').value,password:document.getElementById('ap').value})});
    loadPortal();
  }catch(e){ document.getElementById('aerr').textContent = e.message; }
}
async function resWd(id, decision){
  const note = prompt(decision==='APPROVED' ? 'Комментарий к отправке (необязательно):' : 'Причина отказа (средства вернутся игроку):', '') || '';
  await admApi('/api/web-admin/withdrawals/'+id+'/resolve', {method:'POST', body:JSON.stringify({decision, adminNote:note})});
  loadPortal();
}
async function bulkResWd(decision){
  const msg = decision==='APPROVED' ? 'Одобрить ВСЕ ожидающие заявки?' : 'Отклонить ВСЕ ожидающие заявки и вернуть средства игрокам?';
  if(!confirm(msg)) return;
  const note = prompt('Комментарий к массовой обработке (необязательно):', '') || '';
  const r = await admApi('/api/web-admin/withdrawals/bulk-resolve', {method:'POST', body:JSON.stringify({decision, adminNote:note})});
  alert('Обработано заявок: '+(r.processedCount||0));
  loadPortal();
}
async function sendBc(){
  const t = document.getElementById('bcTxt').value.trim();
  if(!t) return;
  const r = await admApi('/api/web-admin/broadcast',{method:'POST',body:JSON.stringify({text:t})});
  alert('Отправлено: '+r.sent+', ошибок: '+r.failed);
}
loadPortal();
</script>
</body>
</html>"""


# ==============================================================================
# 10. MINI APP HTML / CSS / JS (URBAN GIFTS)
# ==============================================================================
MINI_APP_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"/>
<title>URBAN GIFTS</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="https://unpkg.com/@tonconnect/ui@2.0.9/dist/tonconnect-ui.min.js" async></script>
<style>
:root{
  --void:#050608; --obsidian:#0B0D12; --navy:#11141C; --card:#161A24; --border:#272D3D;
  --cyan:#4D7CFF; --blue:#2952CC; --deepblue:#0A1E56; --deepblue2:#163896;
  --indigo:#818CF8; --violet:#A78BFA; --pink:#F472B6;
  --emerald:#00E676; --orange:#FF7A45; --gold:#FFC107; --gold2:#FFD54F; --red:#EF4444;
  --txt:#F8FAFC; --txt2:#94A3B8; --txt3:#64748B;
  --radius:22px; --radius-sm:15px;
  --safe-b: env(safe-area-inset-bottom, 0px);
  --safe-t: env(safe-area-inset-top, 0px);
}
body.light-theme{
  --void:#F1F5F9; --obsidian:#FFFFFF; --navy:#E2E8F0; --card:#FFFFFF; --border:#CBD5E1;
  --cyan:#14389E; --blue:#0B2163;
  --txt:#0F172A; --txt2:#475569; --txt3:#64748B;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;min-width:0}
html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:var(--void);color:var(--txt);
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Roboto,Inter,sans-serif;font-size:14px;
  transition:background-color .28s ease,color .22s ease}
button,input,textarea,select{font:inherit;color:inherit}
button{cursor:pointer;border:none;background:none}
a{color:var(--cyan);text-decoration:none}

.aurora-bg{position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(620px 440px at 12% 8%,rgba(18,48,132,.22),transparent 72%),
             radial-gradient(520px 380px at 90% 18%,rgba(10,30,86,.18),transparent 72%),
             radial-gradient(500px 420px at 50% 96%,rgba(0,230,118,.045),transparent 72%)}
body.light-theme .aurora-bg{opacity:.38}

/* Centered Cartoon Dark-Blue Stretching Slime Preloader */
.splash-loader-fs{position:fixed;inset:0;z-index:320;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;
  background:radial-gradient(circle at 50% 42%,rgba(13,38,108,.26),#050608 70%);
  transition:opacity .34s ease,transform .34s cubic-bezier(.22,1,.36,1)}
body.light-theme .splash-loader-fs{background:radial-gradient(circle at 50% 42%,rgba(22,56,150,.14),#F1F5F9 72%)}
.splash-loader-fs.hide{opacity:0;transform:scale(1.04);pointer-events:none}
.slime-stage{position:relative;width:136px;height:142px;display:flex;align-items:flex-end;justify-content:center}
.slime-body-anim{width:110px;height:106px;transform-origin:50% 88%;animation:slimeStretch 1.28s cubic-bezier(.42,0,.22,1) infinite;will-change:transform}
.slime-shadow{position:absolute;bottom:4px;left:50%;width:82px;height:14px;border-radius:50%;transform:translateX(-50%);
  background:radial-gradient(ellipse at center,rgba(10,30,90,.65),rgba(0,0,0,.55) 55%,transparent 75%);
  animation:slimeShadow 1.28s cubic-bezier(.42,0,.22,1) infinite}
.slime-drops{position:absolute;inset:0;pointer-events:none}
.slime-drop{position:absolute;border-radius:50%;background:radial-gradient(circle at 35% 30%,#4D7CFF,#091B52);box-shadow:0 0 10px rgba(22,56,150,.55)}
.slime-drop.d1{width:11px;height:11px;left:14px;top:38px;animation:slimeDropA 1.28s ease-in-out infinite}
.slime-drop.d2{width:8px;height:8px;right:16px;top:30px;animation:slimeDropB 1.28s ease-in-out infinite}
.slime-txt{font-size:13px;font-weight:800;letter-spacing:.3px;color:#A8C2FF;animation:slimeTextPulse 1.28s ease-in-out infinite}
body.light-theme .slime-txt{color:#0E2870}
@keyframes slimeStretch{
  0%,100%{transform:translateY(4px) scaleX(1.16) scaleY(0.82)}
  28%{transform:translateY(-22px) scaleX(0.82) scaleY(1.26)}
  52%{transform:translateY(-6px) scaleX(0.95) scaleY(1.06)}
  74%{transform:translateY(5px) scaleX(1.12) scaleY(0.86)}
}
@keyframes slimeShadow{
  0%,100%{transform:translateX(-50%) scaleX(1.16) scaleY(1);opacity:.85}
  28%{transform:translateX(-50%) scaleX(0.72) scaleY(0.85);opacity:.42}
  52%{transform:translateX(-50%) scaleX(0.92) scaleY(0.95);opacity:.65}
  74%{transform:translateX(-50%) scaleX(1.1) scaleY(1);opacity:.8}
}
@keyframes slimeDropA{0%,100%{transform:translateY(6px) scale(.85);opacity:.45}35%{transform:translateY(-14px) scale(1.1);opacity:.95}}
@keyframes slimeDropB{0%,100%{transform:translateY(8px) scale(.8);opacity:.4}45%{transform:translateY(-16px) scale(1.15);opacity:.95}}
@keyframes slimeTextPulse{0%,100%{opacity:.58}50%{opacity:1}}

#appRoot{position:relative;z-index:2;width:100%;height:100%;display:flex;flex-direction:column;overflow:hidden}
#tabStage{flex:1 1 0%;min-height:0;display:flex;flex-direction:column;overflow:hidden;width:100%;max-width:100%}
.screen-scroll{display:block;flex:1 1 0%;min-height:0;height:100%;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch;width:100%;max-width:100%;
  padding:calc(12px + var(--safe-t)) 14px calc(128px + var(--safe-b)) 14px}
.screen-scroll > * + *{margin-top:var(--scr-gap,12px)}
.screen-scroll > *,.ad-split-main > *,.col > .gcard,.col > .game-stage{flex-shrink:0}
.screen-scroll.with-top-banner{padding-top:calc(94px + var(--safe-t))}
.screen-scroll.with-settings-header{padding-top:calc(86px + var(--safe-t))}
.tab-enter .screen-anim{animation:screenIn .28s cubic-bezier(.22,1,.36,1)}
@keyframes screenIn{from{opacity:0;transform:translateY(10px) scale(.982)}to{opacity:1;transform:none}}

/* Floating Top Greeting Banner + Settings Compressed Mode + Dynamic Island Black Circle */
.floating-user-banner{
  position:fixed;left:12px;right:12px;top:calc(8px + var(--safe-t));z-index:45;
  border-radius:22px;background:var(--card);border:1px solid var(--border);
  padding:10px 13px;overflow:hidden;
  box-shadow:0 12px 32px rgba(0,0,0,.6);
  transition:left .34s cubic-bezier(.22,1,.36,1),right .34s cubic-bezier(.22,1,.36,1),width .34s cubic-bezier(.22,1,.36,1),height .34s cubic-bezier(.22,1,.36,1),border-radius .34s cubic-bezier(.22,1,.36,1),transform .34s cubic-bezier(.22,1,.36,1),padding .26s ease,opacity .22s ease,background .28s ease;
  will-change:transform,opacity,left,right;
}
body.glass-on .floating-user-banner{
  background:linear-gradient(155deg,rgba(24,28,39,.88),rgba(10,12,17,.94));
  backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);
  border:1px solid rgba(255,255,255,.15);
  box-shadow:0 14px 34px rgba(0,0,0,.62),inset 0 1px 0 rgba(255,255,255,.14);
}
body.light-theme.glass-on .floating-user-banner{background:rgba(255,255,255,.92);border:1px solid rgba(15,23,42,.12)}
.floating-user-banner.in-settings{
  left:60px;right:60px;padding:7px 10px;border-radius:18px;
}
.floating-user-banner.in-settings .banner-stars-val{font-size:15px}
.floating-user-banner.island-collapsed{
  left:50%!important;right:auto!important;width:36px;height:36px;padding:0!important;
  transform:translateX(-50%) scale(1)!important;border-radius:50%!important;
  background:#030406!important;border:1.5px solid rgba(255,255,255,.2)!important;
  box-shadow:0 6px 20px rgba(0,0,0,.84),inset 0 0 8px rgba(41,82,204,.35)!important;
  cursor:pointer;backdrop-filter:none!important;-webkit-backdrop-filter:none!important;
}
.floating-user-banner.island-collapsed .banner-inner{opacity:0;pointer-events:none;position:absolute;inset:0}
.island-dot{display:none;width:100%;height:100%;align-items:center;justify-content:center;position:relative}
.floating-user-banner.island-collapsed .island-dot{display:flex}
.island-lens{width:14px;height:14px;border-radius:50%;background:radial-gradient(circle at 38% 35%,#14234E,#03050B 72%);border:1.5px solid rgba(77,124,255,.5)}
.settings-side-nav{position:fixed;top:calc(14px + var(--safe-t));left:12px;right:12px;z-index:46;display:flex;align-items:center;justify-content:space-between;pointer-events:none}
.settings-side-nav .icon-circle{pointer-events:auto;background:var(--card);box-shadow:0 8px 22px rgba(0,0,0,.5)}
.gear-spin{transition:transform .42s cubic-bezier(.34,1.35,.64,1)}
.gear-spin.rotated{transform:rotate(120deg)}
.floating-user-banner.banner-hidden{
  transform:translateY(calc(-165% - var(--safe-t)));
  opacity:0;visibility:hidden;pointer-events:none;
}
.banner-stars-val{min-height:20px;font-size:18px;font-weight:900;color:var(--gold2);letter-spacing:-.2px;display:inline-flex;align-items:center;gap:4px}
.banner-swap-in{display:inline-flex;align-items:center;gap:5px;animation:bannerSwapIn .36s cubic-bezier(.22,1,.36,1) both}
.banner-cal-msg{font-size:12.5px;font-weight:800;color:var(--cyan);cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
@keyframes bannerSwapIn{from{opacity:0;transform:translateY(3px)}to{opacity:1;transform:none}}
.ban-gate-fs{position:fixed;inset:0;z-index:180;overflow-y:auto;display:flex;align-items:center;justify-content:center;padding:20px;
  background:radial-gradient(circle at 50% 22%,rgba(239,68,68,.38),rgba(38,6,14,.97) 58%,#050304 100%);animation:fadeIn .25s ease}
.ban-card-red{width:100%;max-width:410px;border-radius:24px;padding:20px;background:rgba(24,7,12,.94);border:1.5px solid rgba(248,113,113,.55);
  box-shadow:0 20px 54px rgba(185,28,28,.45);display:flex;flex-direction:column;align-items:center;text-align:center;gap:12px;animation:popIn .26s cubic-bezier(.34,1.3,.64,1)}

.gcard{position:relative;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);
  padding:14px;max-width:100%;flex-shrink:0;
  transition:transform .2s cubic-bezier(.34,1.5,.64,1),border-color .22s ease,box-shadow .22s ease,background .22s ease}
body.glass-on .gcard{background:linear-gradient(155deg,rgba(24,28,38,.86),rgba(11,13,18,.93));
  backdrop-filter:blur(10px) saturate(130%);-webkit-backdrop-filter:blur(10px) saturate(130%);
  border:1px solid rgba(255,255,255,.13);box-shadow:0 8px 24px rgba(0,0,0,.46),inset 0 1px 0 rgba(255,255,255,.12)}
body.light-theme.glass-on .gcard{background:rgba(255,255,255,.86);border:1px solid rgba(15,23,42,.1);
  box-shadow:0 6px 20px rgba(15,23,42,.08),inset 0 1px 0 rgba(255,255,255,.85)}
.gcard.pressable{cursor:pointer}
.gcard.pressable:active{transform:scale(.968);border-color:rgba(77,124,255,.45)}

.h1{font-size:21px;font-weight:800;letter-spacing:-.3px}
.h2{font-size:17px;font-weight:700}
.muted{color:var(--txt2);font-size:12px}
.row{display:flex;align-items:center;gap:8px;min-width:0}
.between{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}
.col{display:flex;flex-direction:column;gap:8px;min-width:0}
.wrap{display:flex;flex-wrap:wrap;gap:6px;min-width:0}

.icon-circle{width:40px;height:40px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;
  background:rgba(255,255,255,.06);border:1px solid var(--border);
  transition:transform .18s cubic-bezier(.34,1.56,.64,1),border-color .2s,background-color .2s,box-shadow .2s;position:relative}
.icon-circle:active{transform:scale(.88);background:rgba(22,56,150,.28);border-color:rgba(77,124,255,.55)}
.icon-badge-dot{position:absolute;top:-2px;right:-2px;min-width:17px;height:17px;padding:0 4px;border-radius:9px;
  background:var(--gold);color:#110D00;font-size:10px;font-weight:900;display:flex;align-items:center;justify-content:center;
  border:2px solid var(--void);box-shadow:0 2px 8px rgba(255,193,7,.45)}

.btn{position:relative;overflow:hidden;display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:0 15px;
  border-radius:15px;font-weight:700;font-size:13.5px;
  transition:transform .18s cubic-bezier(.34,1.56,.64,1),opacity .16s,box-shadow .22s ease,filter .18s ease,background-color .2s ease;max-width:100%}
.btn::after{content:"";position:absolute;inset:0;background:radial-gradient(circle at 50% 0%,rgba(255,255,255,.22),transparent 72%);opacity:0;pointer-events:none;transition:opacity .18s ease}
.btn:active{transform:scale(.935);filter:brightness(1.08)}
.btn:active::after{opacity:1}
.btn:disabled{opacity:.45;pointer-events:none}
.btn-cyan{background:linear-gradient(135deg,#091D54,#163896);color:#EEF4FF;border:1px solid rgba(91,135,255,.46);
  box-shadow:0 6px 20px rgba(9,29,84,.55),inset 0 1px 0 rgba(255,255,255,.16)}
.btn-gold{background:linear-gradient(135deg,#FFC107,#FF8F00);color:#110D00;box-shadow:0 6px 18px rgba(255,193,7,.26),inset 0 1px 0 rgba(255,255,255,.35)}
.btn-emerald{background:linear-gradient(135deg,#00E676,#10B981);color:#03150B;box-shadow:0 6px 18px rgba(0,230,118,.24),inset 0 1px 0 rgba(255,255,255,.3)}
.btn-danger{background:rgba(239,68,68,.18);border:1px solid rgba(239,68,68,.48);color:#FCA5A5}
.btn-ghost{background:rgba(255,255,255,.06);border:1px solid var(--border);color:var(--txt)}
.btn-ghost:active{background:rgba(255,255,255,.12)}
.btn-sm{min-height:34px;padding:0 11px;border-radius:11px;font-size:12px}

.inp, .sel, .txtarea{width:100%;max-width:100%;background:var(--obsidian);border:1px solid var(--border);border-radius:14px;
  padding:11px 13px;outline:none;color:var(--txt);transition:border-color .2s,box-shadow .2s,background-color .2s}
.inp:focus, .sel:focus, .txtarea:focus{border-color:#3B68E8;box-shadow:0 0 0 3px rgba(22,56,150,.32)}
.inp-lbl{font-size:11.5px;font-weight:700;color:var(--txt2);margin:2px 0 3px 2px;display:block}
.field-col{display:flex;flex-direction:column;gap:2px;min-width:0}
.chip{display:inline-flex;align-items:center;gap:5px;padding:7px 12px;border-radius:999px;font-size:12px;font-weight:600;
  background:rgba(255,255,255,.06);border:1px solid var(--border);color:var(--txt2);white-space:nowrap;
  transition:transform .18s cubic-bezier(.34,1.56,.64,1),background-color .22s ease,border-color .22s ease,color .22s ease,box-shadow .22s ease;flex-shrink:0}
.chip:active{transform:scale(.92)}
.chip.active{background:rgba(16,42,118,.56);border-color:#3B68E8;color:#DCE9FF;box-shadow:0 4px 14px rgba(10,30,86,.42)}
body.light-theme .chip.active{background:#0D276E;border-color:#1E42A8;color:#EEF4FF}
.badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:8px;font-size:10.5px;font-weight:800;white-space:nowrap}
.b-admin{background:rgba(239,68,68,.24);color:#FCA5A5;border:1px solid rgba(239,68,68,.55)}
.b-mod{background:rgba(0,230,118,.22);color:#6EE7B7;border:1px solid rgba(0,230,118,.52)}
.b-prem{background:rgba(255,193,7,.18);color:#FFD54F;border:1px solid rgba(255,193,7,.45)}
.b-gold{background:rgba(255,193,7,.2);color:var(--gold)}
.b-green{background:rgba(16,185,129,.22);color:#6EE7B7;border:1px solid rgba(16,185,129,.45)}
.b-red{background:rgba(239,68,68,.2);color:#FCA5A5;border:1px solid rgba(239,68,68,.45)}
.b-cyan{background:rgba(16,42,118,.52);color:#C7DCFF;border:1px solid rgba(77,124,255,.5)}
body.light-theme .b-cyan{background:rgba(16,42,118,.12);color:#0D276E;border:1px solid rgba(22,56,150,.35)}
.b-purple{background:rgba(167,139,250,.2);color:#C4B5FD;border:1px solid rgba(167,139,250,.45)}

.seg-box{position:relative;display:flex;background:var(--obsidian);padding:4px;border-radius:16px;border:1px solid var(--border);overflow:hidden;touch-action:manipulation}
.seg-thumb{position:absolute;top:4px;bottom:4px;left:4px;border-radius:12px;
  background:linear-gradient(135deg,rgba(10,30,86,.92),rgba(22,56,150,.78));
  border:1px solid rgba(77,124,255,.55);box-shadow:0 3px 14px rgba(10,30,86,.45);
  transition:transform .28s cubic-bezier(.34,1.35,.64,1);will-change:transform;pointer-events:none}
.seg-btn{position:relative;z-index:1;flex:1;min-height:34px;border-radius:12px;font-size:12.5px;font-weight:700;color:var(--txt2);
  display:flex;align-items:center;justify-content:center;gap:5px;transition:color .22s ease,transform .16s cubic-bezier(.34,1.5,.64,1)}
.seg-btn:active{transform:scale(.95)}
.seg-btn.active{color:#E2ECFF}

.bottom-bar-wrap{position:fixed;left:12px;right:12px;bottom:calc(10px + var(--safe-b));z-index:40;pointer-events:none}
.bottom-bar{pointer-events:auto;position:relative;display:flex;align-items:center;height:62px;padding:5px;
  border-radius:30px;background:rgba(10,12,17,.96);border:1px solid var(--border);box-shadow:0 12px 34px rgba(0,0,0,.68)}
body.glass-on .bottom-bar{background:linear-gradient(180deg,rgba(22,26,36,.88),rgba(8,10,15,.95));
  backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);
  border:1px solid rgba(255,255,255,.16);box-shadow:0 12px 32px rgba(0,0,0,.62),inset 0 1px 0 rgba(255,255,255,.14)}
body.light-theme .bottom-bar{background:rgba(255,255,255,.92);border-color:#CBD5E1;box-shadow:0 10px 28px rgba(15,23,42,.12)}
.nav-pill{position:absolute;top:5px;bottom:5px;left:5px;border-radius:25px;
  background:linear-gradient(135deg,rgba(10,30,86,.92),rgba(22,56,150,.78));
  border:1px solid rgba(77,124,255,.55);box-shadow:0 0 18px rgba(16,44,128,.45);
  transition:transform .38s cubic-bezier(.34,1.38,.64,1),width .28s ease;pointer-events:none;z-index:0}
.nav-item{position:relative;z-index:1;flex:1;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;
  color:var(--txt2);font-size:10.5px;font-weight:700;transition:color .2s,transform .16s cubic-bezier(.34,1.5,.64,1)}
.nav-item:active{transform:scale(.9)}
.nav-item.active{color:#E2ECFF}
.nav-item svg{width:21px;height:21px;transition:transform .22s cubic-bezier(.34,1.5,.64,1)}
.nav-item.active svg{transform:translateY(-1px) scale(1.06)}

.av-wrap{position:relative;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0}
.av-circle{border-radius:50%;overflow:hidden;display:flex;align-items:center;justify-content:center;font-weight:800;color:#fff;
  background:linear-gradient(135deg,#091D54,#1A40A3);border:2px solid rgba(77,124,255,.55);object-fit:cover}
.online-dot{position:absolute;bottom:1px;right:1px;width:11px;height:11px;border-radius:50%;background:#00E676;border:2px solid var(--void)}

.daily-bubble-btn{display:inline-flex;align-items:center;gap:5px;padding:7px 12px;border-radius:999px;font-size:12px;font-weight:800;
  background:linear-gradient(135deg,rgba(255,193,7,.26),rgba(22,56,150,.36));border:1px solid rgba(255,213,79,.65);color:#FFD54F;
  animation:bubblePulse 2s ease-in-out infinite;transition:transform .16s ease}
.daily-bubble-btn:active{transform:scale(.92)}
@keyframes bubblePulse{0%,100%{transform:scale(1);box-shadow:0 0 0 0 rgba(255,193,7,.45)}50%{transform:scale(1.05);box-shadow:0 0 18px 2px rgba(255,193,7,.35)}}
.droplet{position:fixed;width:8px;height:8px;border-radius:50%;pointer-events:none;z-index:240;animation:dropFly .72s cubic-bezier(.16,1,.3,1) forwards}
@keyframes dropFly{0%{transform:translate(0,0) scale(1);opacity:1}100%{transform:translate(var(--dx),var(--dy)) scale(0);opacity:0}}
.float-plus{position:fixed;font-weight:900;font-size:16px;color:#FFD54F;pointer-events:none;z-index:241;text-shadow:0 2px 10px rgba(0,0,0,.75);animation:floatUp .88s ease-out forwards}
@keyframes floatUp{0%{transform:translateY(0) scale(.85);opacity:1}100%{transform:translateY(-48px) scale(1.18);opacity:0}}

.modal-backdrop{position:fixed;inset:0;z-index:145;background:rgba(3,4,6,.82);backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px);
  display:flex;align-items:flex-end;justify-content:center;animation:fadeIn .22s ease forwards}
.modal-backdrop.closing{animation:fadeOut .2s ease forwards;pointer-events:none}
.modal-backdrop.closing .modal-sheet{animation:sheetDown .2s cubic-bezier(.4,0,.2,1) forwards}
.modal-backdrop.closing .modal-dialog{animation:popOut .18s ease forwards}
.modal-sheet{width:100%;max-width:640px;max-height:92vh;background:var(--obsidian);border:1px solid var(--border);
  border-radius:26px 26px 0 0;display:flex;flex-direction:column;overflow:hidden;
  padding-bottom:calc(12px + var(--safe-b));box-shadow:0 -14px 48px rgba(0,0,0,.75);animation:sheetUp .3s cubic-bezier(.22,1.14,.36,1) forwards}
.modal-sheet.half-notice{max-height:56vh;border-color:rgba(255,193,7,.5)}
.modal-dialog{margin:auto;width:calc(100% - 28px);max-width:520px;max-height:88vh;background:var(--obsidian);border:1px solid var(--border);
  border-radius:24px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 22px 60px rgba(0,0,0,.8);animation:popIn .26s cubic-bezier(.34,1.34,.64,1) forwards}
.modal-hdr{padding:14px 16px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:8px;flex-shrink:0}
.modal-body{padding:14px 16px;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch;flex:1}
.sheet-handle{width:38px;height:4px;border-radius:2px;background:rgba(148,163,184,.45);margin:8px auto 0;flex-shrink:0}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes fadeOut{from{opacity:1}to{opacity:0}}
@keyframes sheetUp{from{transform:translateY(64px) scale(.98);opacity:.2}to{transform:translateY(0) scale(1);opacity:1}}
@keyframes sheetDown{from{transform:translateY(0);opacity:1}to{transform:translateY(64px);opacity:0}}
@keyframes popIn{from{transform:scale(.88) translateY(8px);opacity:0}to{transform:scale(1) translateY(0);opacity:1}}
@keyframes popOut{from{transform:scale(1);opacity:1}to{transform:scale(.9);opacity:0}}

.admin-subscreen{display:flex;flex-direction:column;flex:1;min-height:0;border-radius:26px 26px 0 0;background:var(--obsidian);border-top:1px solid var(--border);overflow:hidden;animation:sheetUp .26s cubic-bezier(.22,1,.36,1)}
.support-fs{position:fixed;inset:0;z-index:155;display:flex;flex-direction:column;padding-top:var(--safe-t);padding-bottom:var(--safe-b);overflow:hidden;color:#F8FAFC;animation:sheetUp .26s cubic-bezier(.22,1,.36,1)}
.support-aurora{display:none;position:absolute;inset:0;pointer-events:none;z-index:0;overflow:hidden}
body.glass-on .support-aurora{display:block}
.support-aurora .sup-orb{position:absolute;border-radius:50%;filter:blur(28px);opacity:.48}
.support-aurora .sup-orb.o1{width:76vw;height:76vw;max-width:420px;max-height:420px;left:-14vw;top:-8vh;background:radial-gradient(circle,var(--st-c1),transparent 70%)}
.support-aurora .sup-orb.o2{width:82vw;height:82vw;max-width:460px;max-height:460px;right:-16vw;bottom:-10vh;background:radial-gradient(circle,var(--st-c2),transparent 70%)}
.support-fs > :not(.support-aurora){position:relative;z-index:1}

/* Click-only Toggle Switch with fluid knob transition (no drag/slider) */
.tg-sw{position:relative;display:inline-flex;align-items:center;width:52px;height:30px;flex-shrink:0;cursor:pointer;user-select:none;touch-action:manipulation}
.tg-sw input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer;z-index:2}
.tg-sw-track{position:relative;width:52px;height:30px;border-radius:999px;background-color:rgba(148,163,184,.22);border:1px solid var(--border);overflow:hidden;transition:border-color .26s ease,background-color .26s ease,box-shadow .26s ease}
.tg-sw-track::after{content:"";position:absolute;inset:0;border-radius:999px;background:linear-gradient(135deg,#091D54,#163896);opacity:0;transition:opacity .26s ease;pointer-events:none}
.tg-sw-knob{position:absolute;z-index:1;top:3px;left:3px;width:22px;height:22px;border-radius:999px;background-color:#FFFFFF;box-shadow:0 2px 6px rgba(0,0,0,.4);transition:transform .28s cubic-bezier(.34,1.52,.64,1),width .18s ease,background-color .22s ease,box-shadow .22s ease}
.tg-sw:active .tg-sw-knob{width:26px}
.tg-sw input:checked + .tg-sw-track{border-color:rgba(77,124,255,.78);box-shadow:0 0 12px rgba(22,56,150,.45)}
.tg-sw input:checked + .tg-sw-track::after{opacity:1}
.tg-sw input:checked + .tg-sw-track .tg-sw-knob{transform:translateX(22px);background-color:#EEF4FF}
.tg-sw:active input:checked + .tg-sw-track .tg-sw-knob{transform:translateX(18px)}

.ios-file-btn{position:relative;overflow:hidden;display:inline-flex;align-items:center;justify-content:center;cursor:pointer}
.ios-file-inp{position:absolute;inset:0;width:100%;height:100%;opacity:0.001;font-size:16px;margin:0;padding:0;cursor:pointer;z-index:2}
.ic-svg{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;flex-shrink:0;line-height:0}
.ic-svg svg{display:block;width:100%;height:100%}

.menu-pop{position:absolute;right:14px;bottom:52px;z-index:75;min-width:240px;border-radius:18px;background:var(--obsidian);border:1px solid var(--border);box-shadow:0 16px 40px rgba(0,0,0,.75);padding:6px;animation:popIn .2s cubic-bezier(.34,1.3,.64,1)}
.menu-pop.compact{min-width:215px}
.menu-item{width:100%;display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:12px;text-align:left;font-size:13px;font-weight:600;transition:transform .14s ease,background-color .16s ease}
.menu-item:active{transform:scale(.97);background:rgba(22,56,150,.28);color:#DCE9FF}

#toastBox{position:fixed;top:calc(14px + var(--safe-t));left:50%;transform:translateX(-50%);z-index:250;display:flex;flex-direction:column;gap:6px;pointer-events:none;width:calc(100% - 32px);max-width:420px}
.toast{padding:11px 14px;border-radius:15px;background:#0D1018;border:1px solid rgba(77,124,255,.65);color:#F8FAFC;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:8px;text-align:center;box-shadow:0 12px 34px rgba(0,0,0,.68);animation:popIn .24s cubic-bezier(.34,1.3,.64,1)}
.toast.err{border-color:var(--red);color:#FCA5A5}
.toast.gold{border-color:var(--gold);color:#FFD54F}

.vortex-overlay{position:fixed;inset:0;z-index:220;background:radial-gradient(circle at center,rgba(0,230,118,.24),rgba(4,5,8,.97));display:flex;flex-direction:column;align-items:center;justify-content:center;padding:24px;text-align:center;animation:fadeIn .24s ease}
.vortex-canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.vortex-inner{position:relative;z-index:2;display:flex;flex-direction:column;align-items:center;max-width:360px;animation:popIn .3s cubic-bezier(.34,1.3,.64,1)}
#seasonCanvas{position:fixed;inset:0;pointer-events:none;z-index:60}
.spring-grass{position:fixed;left:0;right:0;bottom:0;height:28px;pointer-events:none;z-index:59;opacity:.52}
.summer-waves{position:fixed;left:0;right:0;bottom:0;height:36px;pointer-events:none;z-index:59;opacity:.45}

/* Cases Grid, Fullscreen Case Theater & Synchronized Roulette Reels */
.cases-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.case-card{display:flex;flex-direction:column;gap:8px;padding:11px;border-radius:20px;background:var(--card);border:1px solid var(--border);position:relative;overflow:hidden;contain:layout style paint;cursor:pointer;
  transition:transform .2s cubic-bezier(.34,1.5,.64,1),border-color .22s ease,box-shadow .22s ease}
.case-card:active{transform:scale(.958);box-shadow:0 6px 20px rgba(10,30,86,.38)}
body.glass-on .case-card{background:linear-gradient(155deg,rgba(24,28,38,.86),rgba(11,13,18,.93));backdrop-filter:blur(10px) saturate(130%);-webkit-backdrop-filter:blur(10px) saturate(130%);border-color:rgba(255,255,255,.13)}
.case-art{width:100%;height:106px;object-fit:cover;border-radius:14px;background:#080A0F}
.case-theater{position:fixed;inset:0;z-index:215;background:radial-gradient(circle at 50% 25%,rgba(16,42,118,.32),rgba(4,5,8,.98) 72%);
  display:flex;flex-direction:column;padding:calc(16px + var(--safe-t)) 14px calc(18px + var(--safe-b)) 14px;overflow-y:auto;animation:fadeIn .24s ease}
.roulette-reel{position:relative;height:90px;overflow:hidden;border-radius:16px;background:var(--obsidian);border:1px solid rgba(77,124,255,.32);box-shadow:inset 0 0 22px rgba(0,0,0,.78),0 6px 18px rgba(0,0,0,.35)}
.roulette-reel::before{content:"";position:absolute;top:0;left:50%;transform:translateX(-50%);z-index:6;width:0;height:0;
  border-left:9px solid transparent;border-right:9px solid transparent;border-top:12px solid #4D7CFF;
  filter:drop-shadow(0 2px 6px rgba(77,124,255,.95))}
.roulette-reel::after{content:"";position:absolute;bottom:0;left:50%;transform:translateX(-50%);z-index:6;width:0;height:0;
  border-left:9px solid transparent;border-right:9px solid transparent;border-bottom:12px solid #4D7CFF;
  filter:drop-shadow(0 -2px 6px rgba(77,124,255,.95))}
.roulette-track{display:flex;align-items:center;height:100%;gap:6px;will-change:transform;transform:translate3d(0,0,0)}
.reel-item{width:76px;height:66px;flex-shrink:0;border-radius:12px;background:var(--card);border:1px solid var(--border);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:4px;text-align:center}
.reel-item img{width:38px;height:38px;border-radius:9px;object-fit:cover}
@keyframes dropPopIn{from{opacity:0;transform:scale(.82) translateY(14px)}to{opacity:1;transform:none}}
.drop-offer-card{animation:dropPopIn .36s cubic-bezier(.34,1.35,.64,1) both}

/* Games Hub Splash & Mini-Games Rich Atmospheric Stages */
.games-hero{position:relative;overflow:hidden;flex:0 0 auto;width:100%;max-width:100%;height:auto;border-radius:22px;padding:15px 16px;
  background:radial-gradient(circle at 86% 18%,rgba(77,124,255,.28),transparent 54%),radial-gradient(circle at 14% 92%,rgba(22,56,150,.38),transparent 56%),linear-gradient(145deg,#0C1224,#07090E 68%);
  border:1px solid rgba(77,124,255,.42);box-shadow:0 12px 30px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.08)}
.games-hero::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.22;
  background-image:linear-gradient(rgba(77,124,255,.26) 1px,transparent 1px),linear-gradient(90deg,rgba(77,124,255,.26) 1px,transparent 1px);
  background-size:24px 24px;mask-image:radial-gradient(circle at 80% 40%,black 25%,transparent 78%);-webkit-mask-image:radial-gradient(circle at 80% 40%,black 25%,transparent 78%)}
.games-hero::after{content:"";position:absolute;top:-40%;right:-15%;width:160px;height:160px;border-radius:50%;pointer-events:none;
  background:radial-gradient(circle,rgba(77,124,255,.32),transparent 70%);animation:heroOrb 4.8s ease-in-out infinite}
@keyframes heroOrb{0%,100%{transform:translate(0,0) scale(1);opacity:.72}50%{transform:translate(-18px,14px) scale(1.16);opacity:1}}
.game-hub-card{position:relative;overflow:hidden;min-width:0;max-width:100%;height:auto;border-radius:20px;
  background:radial-gradient(circle at 85% 12%,var(--gc-soft,rgba(77,124,255,.16)),transparent 62%),linear-gradient(155deg,#121622,#090B10);
  border:1px solid var(--gc-border,rgba(77,124,255,.34));box-shadow:0 8px 22px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.06);
  transition:transform .2s cubic-bezier(.34,1.5,.64,1),border-color .2s,box-shadow .2s}
.game-hub-card:active{transform:scale(.955);box-shadow:0 4px 14px rgba(10,30,86,.45)}
.game-stage{position:relative;flex:0 0 auto;width:100%;max-width:100%;height:auto!important;min-height:0!important;max-height:none!important;overflow:visible!important;box-sizing:border-box;min-width:0;border-radius:22px;padding:14px;border:1px solid rgba(77,124,255,.28);
  box-shadow:inset 0 0 40px rgba(0,0,0,.62),0 14px 34px rgba(0,0,0,.5)}
.game-stage>*{position:relative;z-index:2;max-width:100%;flex-shrink:0}
.game-stage .chip{min-width:0;max-width:100%;flex-shrink:1}
.game-stage .btn{min-width:0;max-width:100%}
.game-bg-crash{background:radial-gradient(circle at 50% 18%,rgba(77,124,255,.26),transparent 58%),radial-gradient(circle at 85% 88%,rgba(22,56,150,.28),transparent 52%),linear-gradient(170deg,#091022,#06080D)}
.game-bg-crash.crashed-flash{animation:crashShake .42s cubic-bezier(.36,.07,.19,.97) both;box-shadow:inset 0 0 46px rgba(239,68,68,.38),0 14px 34px rgba(239,68,68,.24)}
@keyframes crashShake{0%,100%{transform:translate3d(0,0,0)}18%{transform:translate3d(-5px,3px,0)}36%{transform:translate3d(5px,-3px,0)}54%{transform:translate3d(-4px,-2px,0)}72%{transform:translate3d(3px,2px,0)}}
.game-bg-mines{background:radial-gradient(circle at 50% 24%,rgba(0,230,118,.15),transparent 56%),repeating-linear-gradient(0deg,rgba(77,124,255,.045) 0 1px,transparent 1px 22px),repeating-linear-gradient(90deg,rgba(77,124,255,.045) 0 1px,transparent 1px 22px),linear-gradient(170deg,#080F1D,#06080D)}
.game-bg-coinflip{background:radial-gradient(ellipse at 50% 16%,rgba(255,193,7,.24),transparent 54%),radial-gradient(circle at 50% 42%,rgba(22,56,150,.32),transparent 62%),linear-gradient(175deg,#0B1122,#06080D)}
.game-bg-dice{background:radial-gradient(circle at 50% 22%,rgba(129,140,248,.24),transparent 58%),radial-gradient(circle at 50% 80%,rgba(22,56,150,.22),transparent 58%),linear-gradient(170deg,#0B0E1D,#06080D)}
.game-bg-wheel{background:radial-gradient(circle at 50% 24%,rgba(244,114,182,.2),transparent 52%),radial-gradient(circle at 50% 42%,rgba(59,104,232,.26),transparent 62%),linear-gradient(170deg,#0C1022,#06080D)}
.game-bg-upgrader{background:radial-gradient(circle at 50% 28%,rgba(0,230,118,.16),transparent 52%),radial-gradient(circle at 50% 35%,rgba(77,124,255,.22),transparent 64%),linear-gradient(170deg,#070F1E,#06080D)}
.stage-top-pill{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;font-size:10.5px;font-weight:800;letter-spacing:.2px;
  background:rgba(10,16,34,.78);border:1px solid rgba(77,124,255,.38);color:#DCE9FF;backdrop-filter:blur(6px)}

.mines-progress-bar{height:6px;width:100%;border-radius:999px;background:rgba(255,255,255,.07);overflow:hidden;border:1px solid rgba(255,255,255,.06)}
.mines-progress-fill{height:100%;border-radius:999px;background:linear-gradient(90deg,#163896,#00E676);transition:width .28s cubic-bezier(.34,1.2,.64,1)}
.mines-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;width:100%;max-width:296px;margin:0 auto}
.mine-cell{aspect-ratio:1/1;border-radius:14px;background:linear-gradient(155deg,#181F34,#0B0E17);border:1px solid rgba(77,124,255,.24);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 4px 10px rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;font-weight:900;
  transition:transform .22s cubic-bezier(.34,1.4,.64,1),background .2s,box-shadow .2s,border-color .2s}
.mine-cell:active{transform:scale(.88)}
.mine-cell.revealing{transform:scale(.84) rotateY(90deg);border-color:#4D7CFF}
.mine-cell.safe{background:radial-gradient(circle at 50% 38%,rgba(0,230,118,.34),rgba(6,78,59,.36));border-color:#00E676;box-shadow:0 0 16px rgba(0,230,118,.34),inset 0 1px 0 rgba(255,255,255,.22);animation:gemPop .32s cubic-bezier(.34,1.5,.64,1)}
@keyframes gemPop{0%{transform:scale(.76)}60%{transform:scale(1.08)}100%{transform:scale(1)}}
.mine-cell.bomb{background:radial-gradient(circle at 50% 42%,rgba(239,68,68,.4),rgba(127,29,29,.34));border-color:#EF4444;box-shadow:0 0 18px rgba(239,68,68,.38);animation:bombShake .36s ease}
@keyframes bombShake{0%,100%{transform:scale(1)}25%{transform:scale(1.1) rotate(-6deg)}55%{transform:scale(.95) rotate(6deg)}}

.coin-stage{perspective:840px;width:132px;height:126px;display:flex;flex-direction:column;align-items:center;justify-content:center;position:relative}
.coin-toss-wrap{transform-style:preserve-3d;will-change:transform}
.coin-toss-wrap.tossing{animation:coinTossArc 1.15s cubic-bezier(.33,.02,.2,1) forwards}
@keyframes coinTossArc{
  0%{transform:translateY(0) scale(1)}
  38%{transform:translateY(-48px) scale(1.24)}
  76%{transform:translateY(-10px) scale(1.06)}
  88%{transform:translateY(3px) scale(.97)}
  100%{transform:translateY(0) scale(1)}
}
.coin-3d{width:102px;height:102px;border-radius:50%;position:relative;transform-style:preserve-3d;transition:transform 1.12s cubic-bezier(.16,.84,.24,1)}
.coin-face{position:absolute;inset:0;border-radius:50%;backface-visibility:hidden;display:flex;flex-direction:column;align-items:center;justify-content:center;
  background:radial-gradient(circle at 30% 24%,#FFF7C2,#FFC107 48%,#B45309 92%);border:4px solid #FDE68A;color:#1F1300;font-weight:900;
  box-shadow:inset 0 0 0 4px rgba(180,83,9,.28),0 10px 28px rgba(255,193,7,.36)}
.coin-face.back{transform:rotateY(180deg);background:radial-gradient(circle at 30% 24%,#4D7CFF,#163896 52%,#050E2E 94%);border-color:#7EA6FF;color:#EEF4FF;
  box-shadow:inset 0 0 0 4px rgba(5,14,46,.38),0 10px 28px rgba(77,124,255,.34)}
.coin-shadow{width:80px;height:13px;border-radius:50%;background:radial-gradient(circle,rgba(0,0,0,.72),transparent 72%);margin-top:5px;transition:transform .25s ease,opacity .25s ease}
.coin-shadow.tossing{animation:coinShadowArc 1.15s cubic-bezier(.33,.02,.2,1) forwards}
@keyframes coinShadowArc{0%,100%{transform:scale(1);opacity:.78}42%{transform:scale(.52);opacity:.26}}

.dice-stage{perspective:720px;width:120px;height:112px;display:flex;flex-direction:column;align-items:center;justify-content:center}
.dice-cube{width:86px;height:86px;border-radius:22px;background:linear-gradient(155deg,#1A223B,#090D18);border:2px solid rgba(129,140,248,.68);
  box-shadow:0 12px 30px rgba(77,124,255,.3),inset 0 2px 0 rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;
  transition:transform .38s cubic-bezier(.34,1.4,.64,1),border-color .22s,box-shadow .22s}
.dice-cube.rolling{animation:diceTossSpin .52s cubic-bezier(.45,.05,.55,.95) infinite}
@keyframes diceTossSpin{
  0%{transform:translateY(0) rotate(0deg) scale(1)}
  25%{transform:translateY(-22px) rotate(-14deg) scale(1.1)}
  55%{transform:translateY(-10px) rotate(196deg) scale(1.04)}
  85%{transform:translateY(2px) rotate(342deg) scale(.96)}
  100%{transform:translateY(0) rotate(360deg) scale(1)}
}
.dice-shadow{width:74px;height:12px;border-radius:50%;background:radial-gradient(circle,rgba(0,0,0,.75),transparent 72%);margin-top:6px}

.wheel-wrap{position:relative;width:min(230px,100%);max-width:100%;aspect-ratio:1/1;height:auto;display:flex;align-items:center;justify-content:center}
.wheel-pointer{position:absolute;top:-8px;left:50%;transform:translateX(-50%);transform-origin:50% 3px;z-index:5;width:0;height:0;
  border-left:11px solid transparent;border-right:11px solid transparent;border-top:22px solid #FFD54F;
  filter:drop-shadow(0 4px 8px rgba(0,0,0,.85));transition:transform .09s cubic-bezier(.22,1,.36,1)}
.wheel-pointer.kick{transform:translateX(-50%) rotate(-26deg)}
.wheel-rotor{width:94.5%;height:94.5%;aspect-ratio:1/1;border-radius:50%;box-shadow:0 0 34px rgba(22,56,150,.48),0 12px 28px rgba(0,0,0,.6);will-change:transform}

/* Win Celebration Burst Layer */
.win-burst-layer{position:fixed;inset:0;z-index:235;pointer-events:none}
.win-banner-toast{position:fixed;top:calc(54px + var(--safe-t));left:50%;transform:translateX(-50%);z-index:236;pointer-events:none;
  padding:12px 20px;border-radius:20px;background:linear-gradient(135deg,rgba(11,13,18,.96),rgba(6,78,59,.94));border:1.5px solid #00E676;
  box-shadow:0 14px 40px rgba(0,230,118,.35);display:flex;align-items:center;gap:10px;animation:dropPopIn .3s cubic-bezier(.34,1.35,.64,1)}

.rar-COMMON{border-color:#64748B!important}
.rar-UNCOMMON{border-color:#2B57D4!important}
.rar-RARE{border-color:#818CF8!important}
.rar-EPIC{border-color:#F472B6!important}
.rar-LEGENDARY{border-color:#FFC107!important}
.rar-MYTHIC{border-color:#00E676!important;box-shadow:0 0 16px rgba(0,230,118,.28)}
.sec-box-inp{width:44px;height:48px;text-align:center;border-radius:14px;border:1.5px solid var(--border);background:var(--obsidian);font-size:19px;font-weight:900;color:var(--cyan);font-family:monospace;text-transform:uppercase;outline:none}
.digit-boxes{display:flex;gap:6px;justify-content:center;width:100%}
.digit-box{flex:1;max-width:44px;height:46px;border-radius:14px;border:1.5px solid var(--border);background:var(--navy);display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:900;color:var(--cyan);font-family:monospace}

/* Adaptive Visual Ad Slots & Layout Edit Mode */
.layout-edit-fab{position:fixed;right:14px;bottom:calc(82px + var(--safe-b));z-index:46;display:inline-flex;align-items:center;gap:6px;
  padding:8px 13px;border-radius:999px;font-size:12px;font-weight:800;border:1px solid rgba(77,124,255,.55);
  background:rgba(11,13,18,.94);color:#DCE9FF;box-shadow:0 8px 24px rgba(0,0,0,.6);
  transition:transform .18s cubic-bezier(.34,1.5,.64,1),background .2s,bottom .25s}
.layout-edit-fab:active{transform:scale(.92)}
.layout-edit-fab.editing{background:linear-gradient(135deg,#091D54,#163896);color:#EEF4FF;border-color:#5B87FF}
.layout-edit-fab.no-nav{bottom:calc(16px + var(--safe-b))}
.ad-edit-banner{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-radius:16px;
  background:linear-gradient(135deg,rgba(16,42,118,.34),rgba(129,140,248,.16));border:1.5px dashed var(--cyan)}
.ad-zone-wrap{display:flex;flex-wrap:wrap;align-items:stretch;width:100%;max-width:100%}
.ad-split-wrap{display:flex;flex-wrap:wrap;align-items:stretch;width:100%;max-width:100%}
.ad-split-main{display:block;flex:1 1 200px;min-width:0}
.ad-split-main > * + *{margin-top:var(--scr-gap,10px)}
.ad-slot-card{position:relative;overflow:hidden;max-width:100%;display:flex;flex-direction:column;justify-content:center;
  transition:transform .2s cubic-bezier(.34,1.5,.64,1),box-shadow .2s,opacity .2s;cursor:pointer}
.ad-slot-card:active{transform:scale(.975)}
.ad-slot-card.is-inactive{opacity:.52!important;filter:grayscale(.45)}
.ad-drop-zone{width:100%;min-height:48px;padding:10px 12px;border-radius:16px;border:1.5px dashed rgba(77,124,255,.6);
  background:rgba(16,42,118,.22);color:#DCE9FF;display:flex;align-items:center;justify-content:center;gap:7px;
  font-size:12px;font-weight:700;text-align:center;transition:background .18s,transform .16s cubic-bezier(.34,1.5,.64,1)}
.ad-drop-zone:active{transform:scale(.97);background:rgba(22,56,150,.36)}
.ad-edit-bar{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:5px;margin-top:8px;padding-top:7px;
  border-top:1px dashed rgba(255,255,255,.22);position:relative;z-index:3}
.ad-pill-tag{display:inline-flex;align-items:center;gap:4px;padding:2px 7px;border-radius:999px;font-size:10px;font-weight:800;
  background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.2)}
.ad-studio-preview{padding:10px;border-radius:18px;background:repeating-linear-gradient(45deg,rgba(255,255,255,.03) 0 10px,transparent 10px 20px);
  border:1px solid var(--border)}

/* Fullscreen Settings Hub + Droplet Origin Reveal + Calendar + GDZgo Checkout */
.settings-hub-fs{position:fixed;inset:0;z-index:80;background:var(--void);display:flex;flex-direction:column;
  padding-top:var(--safe-t);padding-bottom:var(--safe-b);overflow:hidden;animation:fadeIn .22s ease forwards}
.droplet-stage{animation:dropletExpand .38s cubic-bezier(.22,1,.36,1) both;transform-origin:var(--ox,50%) var(--oy,0%)}
@keyframes dropletExpand{
  0%{opacity:.2;clip-path:circle(12px at var(--ox,50%) var(--oy,8%));transform:scale(.96)}
  100%{opacity:1;clip-path:circle(150% at var(--ox,50%) var(--oy,8%));transform:scale(1)}
}
.checkout-fs{position:fixed;inset:0;z-index:165;background:linear-gradient(165deg,#12151E 0%,#07090D 100%);
  color:#F8FAFC;display:flex;flex-direction:column;padding-top:var(--safe-t);padding-bottom:var(--safe-b);
  overflow:hidden;transition:background .55s ease;animation:sheetUp .26s cubic-bezier(.22,1,.36,1) forwards}
.checkout-fs.paid{background:linear-gradient(165deg,#064E3B 0%,#047857 100%)}
.checkout-card{background:rgba(20,24,34,.75);border:1px solid rgba(255,255,255,.12);border-radius:18px;padding:13px}
.cal-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:8px}
.cal-day{border-radius:16px;padding:9px;background:var(--obsidian);border:1px solid var(--border);display:flex;flex-direction:column;gap:4px;align-items:center;text-align:center;transition:transform .16s ease,border-color .2s}
.cal-day.done{border-color:rgba(0,230,118,.5);background:rgba(0,230,118,.08)}
.cal-day.current{border-color:#3B68E8;background:rgba(16,42,118,.34);box-shadow:0 0 14px rgba(22,56,150,.32)}

/* Stylized Withdrawal Dropdown Table, Fake Wins Feed & Upgrader */
.wd-drop-wrap{position:relative;display:flex;flex-direction:column;gap:6px}
.wd-drop-trigger{width:100%;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:14px;
  background:var(--obsidian);border:1px solid var(--border);text-align:left;transition:border-color .2s,box-shadow .2s,transform .15s ease}
.wd-drop-trigger:active{transform:scale(.985)}
.wd-drop-trigger.open{border-color:#3B68E8;box-shadow:0 0 0 3px rgba(22,56,150,.32)}
.wd-drop-menu{display:none;flex-direction:column;border-radius:15px;overflow:hidden;border:1px solid rgba(77,124,255,.45);
  background:var(--obsidian);box-shadow:0 14px 32px rgba(0,0,0,.65);animation:popIn .2s cubic-bezier(.34,1.25,.64,1)}
.wd-drop-menu.open{display:flex}
.wd-drop-row{width:100%;display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:10px;padding:10px 12px;text-align:left;
  border-bottom:1px solid rgba(148,163,184,.14);transition:background .15s,transform .14s}
.wd-drop-row:last-child{border-bottom:none}
.wd-drop-row:active,.wd-drop-row.selected{background:rgba(16,42,118,.38)}

.live-feed-strip{position:relative;overflow:hidden;border-radius:18px;background:var(--card);border:1px solid var(--border);padding:8px 10px}
.live-feed-track{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;-ms-overflow-style:none}
.live-feed-track::-webkit-scrollbar{display:none}
.live-feed-card{flex:0 0 auto;min-width:158px;max-width:186px;display:flex;align-items:center;gap:8px;padding:7px 9px;border-radius:14px;
  background:var(--obsidian);border:1px solid var(--border);animation:feedSlideIn .38s cubic-bezier(.22,1,.36,1)}
@keyframes feedSlideIn{from{opacity:0;transform:translateX(-18px) scale(.94)}to{opacity:1;transform:none}}

.upgrader-wheel-wrap{position:relative;width:min(220px,100%);max-width:100%;aspect-ratio:1/1;height:auto;display:flex;align-items:center;justify-content:center}
.upgrader-scanner{position:absolute;inset:10px;border-radius:50%;background:conic-gradient(from 0deg,rgba(0,230,118,.18),transparent 26%,transparent 100%);pointer-events:none;animation:radarSpin 4.2s linear infinite}
@keyframes radarSpin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
.upgrader-needle{position:absolute;inset:0;pointer-events:none;will-change:transform}
</style>
</head>
<body class="glass-on">
<div class="aurora-bg"></div>
<canvas id="seasonCanvas"></canvas>
<div id="seasonBottom"></div>
<div id="toastBox"></div>
<div id="appSplashLoader" class="splash-loader-fs" aria-label="Загрузка">
  <div class="slime-stage">
    <div class="slime-drops">
      <div class="slime-drop d1"></div>
      <div class="slime-drop d2"></div>
    </div>
    <div class="slime-shadow"></div>
    <svg class="slime-body-anim" viewBox="0 0 120 116" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <radialGradient id="slimeGrad" cx="38%" cy="28%" r="68%">
          <stop offset="0%" stop-color="#2954D1"/>
          <stop offset="48%" stop-color="#0E2873"/>
          <stop offset="100%" stop-color="#051138"/>
        </radialGradient>
        <linearGradient id="slimeRim" x1="20" y1="14" x2="100" y2="106" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#7EA6FF" stop-opacity=".85"/>
          <stop offset="100%" stop-color="#1A3C9E" stop-opacity=".2"/>
        </linearGradient>
      </defs>
      <path d="M60 12C82 12 103 31 108 58C113 82 104 103 82 106C68 108 52 108 38 106C16 103 7 82 12 58C17 31 38 12 60 12Z" fill="url(#slimeGrad)" stroke="url(#slimeRim)" stroke-width="2.5"/>
      <ellipse cx="42" cy="34" rx="14" ry="7" transform="rotate(-24 42 34)" fill="#8CB3FF" fill-opacity=".38"/>
      <circle cx="30" cy="46" r="4" fill="#9EC0FF" fill-opacity=".35"/>
      <ellipse cx="44" cy="60" rx="6.5" ry="7.8" fill="#030714"/>
      <ellipse cx="76" cy="60" rx="6.5" ry="7.8" fill="#030714"/>
      <circle cx="46" cy="57.2" r="2.4" fill="#EEF4FF"/>
      <circle cx="78" cy="57.2" r="2.4" fill="#EEF4FF"/>
      <path d="M51 74C54 79 66 79 69 74" stroke="#EEF4FF" stroke-width="3" stroke-linecap="round"/>
      <ellipse cx="34" cy="68" rx="4.8" ry="2.6" fill="#4D7CFF" fill-opacity=".42"/>
      <ellipse cx="86" cy="68" rx="4.8" ry="2.6" fill="#4D7CFF" fill-opacity=".42"/>
    </svg>
  </div>
  <div class="slime-txt">Загрузка URBAN GIFTS...</div>
</div>
<div id="appRoot"></div>
<div id="modalRoot"></div>
<div id="overlayRoot"></div>

<script>
const S = {
  token: localStorage.getItem('carbonup_ma_token') || '',
  user: null,
  settings: {},
  adminClaimable: false,
  tab: 'cases', // cases | games | admin | settings
  cases: [],
  activeCaseId: 0,
  caseQty: 1,
  caseOpening: false,
  _preSpinRaf: 0,
  _glideRaf: 0,
  caseSpinResult: null,
  inventory: [],
  withdrawals: [],
  games: [],
  gameHistory: [],
  activeGameKey: '',
  minesRound: null,
  crashRound: null,
  crashTimer: 0,
  crashRaf: 0,
  wheelAngle: 0,
  coinAngle: 0,
  settingsTab: 'appearance', // appearance | shop
  referrals: null,
  starsOrders: [],
  supportTickets: [],
  noticesCache: [],
  unseenNoticeCount: 0,
  pendingTicketsCount: 0,
  adminSection: 'menu',
  adminUsers: [],
  adminSelectedUser: null,
  adminAuditTab: 'info',
  adminAuditData: null,
  adminWithdrawals: [],
  adminWithdrawalTotals: null,
  adminSupport: [],
  adminSupportTab: 'TICKETS',
  secBoxes: ['', '', '', '', ''],
  editDropdownOpen: false,
  localGlassOn: localStorage.getItem('carbonup_glass') !== '0',
  localTheme: localStorage.getItem('carbonup_theme') || 'dark',
  localFloatingControls: localStorage.getItem('carbonup_floating') !== '0',
  localSeasons: JSON.parse(localStorage.getItem('carbonup_seasons') || '{"snow":true,"halloween":true,"summer":true,"spring":true,"autumn":true}'),
  _pickingFileUntil: 0,
  _activeDragCount: 0,
  _hideSupportNick: false,
  _animateTab: false,
  _invLoading: false,
  _admLoading: false,
  _tonAutoTimer: null,
  ads: [],
  layoutEditMode: false,
  _pendingSupportPrefill: null,
  activePollTimer: null,
  caseOpenings: [],
  adminEconChart: null,
  adminEconDays: 14,
  settingsHubSection: '',
  islandCollapsed: false,
  islandExpandedAtScroll: -1,
};

function _cacheKey(uid, k){ return `cu_ma_c_${uid}_${k}`; }
function saveUserCache(){
  try{
    if (!S.user || !S.user.id) return;
    const uid = S.user.id;
    const payload = {
      cases: S.cases || [],
      caseOpenings: S.caseOpenings || [],
      games: S.games || [],
      gameHistory: S.gameHistory || [],
      inventory: S.inventory || [],
      withdrawals: S.withdrawals || [],
      referrals: S.referrals || null,
      starsOrders: S.starsOrders || [],
      ads: S.ads || [],
    };
    localStorage.setItem(_cacheKey(uid, 'bundle'), JSON.stringify(payload));
  }catch(_){}
}
function hydrateUserCache(){
  try{
    if (!S.user || !S.user.id) return false;
    const raw = localStorage.getItem(_cacheKey(S.user.id, 'bundle'));
    if (!raw) return false;
    const p = JSON.parse(raw);
    if (!S.cases.length && Array.isArray(p.cases)) S.cases = p.cases;
    if (!S.caseOpenings.length && Array.isArray(p.caseOpenings)) S.caseOpenings = p.caseOpenings;
    if (!S.games.length && Array.isArray(p.games)) S.games = p.games;
    if (!S.gameHistory.length && Array.isArray(p.gameHistory)) S.gameHistory = p.gameHistory;
    if (!S.inventory.length && Array.isArray(p.inventory)) S.inventory = p.inventory;
    if (!S.withdrawals.length && Array.isArray(p.withdrawals)) S.withdrawals = p.withdrawals;
    if (!S.referrals && p.referrals) S.referrals = p.referrals;
    if (!S.starsOrders.length && Array.isArray(p.starsOrders)) S.starsOrders = p.starsOrders;
    if (!S.ads.length && Array.isArray(p.ads)) S.ads = p.ads;
    return true;
  }catch(_){ return false; }
}
function applyBundle(b){
  if (!b) return;
  if (b.user) S.user = b.user;
  if (b.settings) S.settings = b.settings;
  if (typeof b.adminClaimable === 'boolean') S.adminClaimable = b.adminClaimable;
  if (Array.isArray(b.ads)) S.ads = b.ads;
  if (Array.isArray(b.cases)) S.cases = b.cases;
  if (Array.isArray(b.caseOpenings)) S.caseOpenings = b.caseOpenings;
  if (Array.isArray(b.games)) S.games = b.games;
  if (Array.isArray(b.gameHistory)) S.gameHistory = b.gameHistory;
  if (Array.isArray(b.inventory)) S.inventory = b.inventory;
  if (Array.isArray(b.withdrawals)) S.withdrawals = b.withdrawals;
  if (b.referrals) S.referrals = b.referrals;
  if (Array.isArray(b.starsOrders)) S.starsOrders = b.starsOrders;
  if (Array.isArray(b.notices)) S.noticesCache = b.notices;
  if (b.unseenNoticeCount != null) S.unseenNoticeCount = b.unseenNoticeCount;
  saveUserCache();
}

const NICK_SWATCHES = [
  ['','Обычный'],['#4D7CFF','Тёмно-синий'],['#FACC15','Золото'],['#34D399','Изумруд'],
  ['#F472B6','Розовый'],['#A78BFA','Фиолетовый'],['#FB923C','Оранжевый'],['#F87171','Алый']
];
const RARITY_RU = { COMMON:'Обычный', UNCOMMON:'Необычный', RARE:'Редкий', EPIC:'Эпический', LEGENDARY:'Легендарный', MYTHIC:'Мифический' };
const GIFT_PRESETS = __GIFT_PRESETS_JSON__;
function getGiftLiveStars(g, disc=0){
  if (!g) return 0;
  const mktMap = (S.settings && S.settings.giftMarketStars) || {};
  const raw = Number(mktMap[g.slug] || g.stars || 15);
  const d = Math.max(0, Math.min(60, Number(disc || 0)));
  return Math.max(0.25, floorQuarter(raw * (1 - d / 100)) || 0.25);
}
function getGiftLiveTon(g){
  if (!g || (g.slug && g.slug.startsWith('reg_'))) return 0;
  const tonMap = (S.settings && S.settings.giftMarketTon) || {};
  return Number(tonMap[g.slug] || g.ton || 0);
}
function getSortedGiftPresets(disc=0, order='asc'){
  const list = [...(GIFT_PRESETS || [])];
  list.sort((a,b)=>{
    const pa = getGiftLiveStars(a, disc);
    const pb = getGiftLiveStars(b, disc);
    if (pa !== pb) return order === 'desc' ? (pb - pa) : (pa - pb);
    return String(a.title||'').localeCompare(String(b.title||''), 'ru');
  });
  return list;
}
function openGiftsCatalogModal(opts){
  const cfg = opts || {};
  window._giftCatState = {
    q: '',
    kind: cfg.kind || 'ALL',
    order: 'asc',
    disc: Number(cfg.disc || 0),
    onPick: typeof cfg.onPick === 'function' ? cfg.onPick : null,
    onCancel: typeof cfg.onCancel === 'function' ? cfg.onCancel : null,
  };
  const renderRows = ()=>{
    const st = window._giftCatState || {};
    const q = String(st.q || '').trim().toLowerCase();
    const all = getSortedGiftPresets(st.disc, st.order);
    const items = all.filter(g=>{
      const isReg = String(g.slug||'').startsWith('reg_');
      if (st.kind === 'NFT' && isReg) return false;
      if (st.kind === 'REG' && !isReg) return false;
      if (q){
        const hay = `${g.title||''} ${g.slug||''} ${g.rarity||''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    const host = document.getElementById('giftCatalogList');
    const cntEl = document.getElementById('giftCatalogCount');
    if (cntEl) cntEl.textContent = `Найдено: ${items.length} из ${all.length}`;
    if (!host) return;
    if (!items.length){
      host.innerHTML = `<div class="muted" style="text-align:center;padding:24px 8px">Ничего не найдено</div>`;
      return;
    }
    host.innerHTML = items.map(g=>{
      const isReg = String(g.slug||'').startsWith('reg_');
      const stars = getGiftLiveStars(g, st.disc);
      const ton = getGiftLiveTon(g);
      const rar = RARITY_RU[g.rarity] || g.rarity || 'Редкий';
      return `<div class="gcard between ${st.onPick?'pressable':''}" style="padding:8px 10px;gap:10px;${st.onPick?'cursor:pointer':''}" ${st.onPick?`onclick="window._pickCatalogGift('${esc(g.slug)}')"`:''}>
        <div class="row" style="gap:10px;min-width:0;flex:1">
          <img loading="lazy" decoding="async" src="/api/gift-art/${esc(g.slug)}" style="width:42px;height:42px;border-radius:11px;object-fit:cover;flex-shrink:0;background:rgba(15,23,42,.6)" alt=""/>
          <div class="col" style="gap:2px;min-width:0">
            <div style="font-weight:800;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.title)}</div>
            <div class="row muted" style="gap:5px;font-size:10.5px">
              <span class="badge ${isReg?'':'b-cyan'}" style="font-size:9.5px;padding:1px 6px">${isReg?'Обычный':'NFT'}</span>
              <span>${esc(rar)}</span>
            </div>
          </div>
        </div>
        <div class="col" style="align-items:flex-end;gap:1px;flex-shrink:0">
          <div class="row" style="gap:3px;font-weight:900;color:var(--gold2);font-size:13px">${ic('star',12,'#FFD54F')}${fmtStars(stars)}</div>
          ${(!isReg && ton > 0) ? `<div class="muted" style="font-size:10.5px">${fmtDec(ton, ton >= 100 ? 0 : 2)} TON</div>` : '<div class="muted" style="font-size:10.5px">TG Shop</div>'}
        </div>
      </div>`;
    }).join('');
  };
  window._giftCatalogSetKind = (k)=>{
    window._giftCatState.kind = k;
    ['ALL','NFT','REG'].forEach(x=>{
      const b = document.getElementById('gcKind_'+x);
      if (b) b.className = 'chip ' + (x===k ? 'active' : '');
    });
    renderRows();
  };
  window._giftCatalogToggleOrder = ()=>{
    window._giftCatState.order = window._giftCatState.order === 'asc' ? 'desc' : 'asc';
    const b = document.getElementById('gcSortBtn');
    if (b) b.textContent = window._giftCatState.order === 'asc' ? 'Сначала дешёвые' : 'Сначала дорогие';
    renderRows();
  };
  window._giftCatalogSearch = (v)=>{
    window._giftCatState.q = v || '';
    renderRows();
  };
  window._closeGiftCatalog = ()=>{
    const cb = window._giftCatState && window._giftCatState.onCancel;
    window._giftCatState = null;
    if (typeof cb === 'function') cb();
    else closeModal();
  };
  window._pickCatalogGift = (slug)=>{
    const cb = window._giftCatState && window._giftCatState.onPick;
    window._giftCatState = null;
    if (typeof cb === 'function') cb(slug);
    else closeModal();
  };
  const allCnt = (GIFT_PRESETS||[]).length;
  const regCnt = (GIFT_PRESETS||[]).filter(g=>String(g.slug||'').startsWith('reg_')).length;
  const nftCnt = allCnt - regCnt;
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr">
      <b>${window._giftCatState.onPick?'Выбор подарка':'Каталог подарков TG'} (${allCnt})</b>
      <button class="icon-circle" onclick="window._closeGiftCatalog()">${ic('close',16)}</button>
    </div>
    <div class="modal-body col" style="gap:8px">
      <input class="inp" placeholder="Поиск по названию (Pepe, Bear, Watch...)" oninput="window._giftCatalogSearch(this.value)"/>
      <div class="between" style="gap:6px;flex-wrap:wrap">
        <div class="row" style="gap:5px">
          <button type="button" id="gcKind_ALL" class="chip active" style="min-height:30px;padding:4px 9px" onclick="window._giftCatalogSetKind('ALL')">Все (${allCnt})</button>
          <button type="button" id="gcKind_NFT" class="chip" style="min-height:30px;padding:4px 9px" onclick="window._giftCatalogSetKind('NFT')">NFT (${nftCnt})</button>
          <button type="button" id="gcKind_REG" class="chip" style="min-height:30px;padding:4px 9px" onclick="window._giftCatalogSetKind('REG')">Обычные (${regCnt})</button>
        </div>
        <button type="button" id="gcSortBtn" class="chip active" style="min-height:30px;padding:4px 9px" onclick="window._giftCatalogToggleOrder()">Сначала дешёвые</button>
      </div>
      <div id="giftCatalogCount" class="muted" style="font-size:11px">Найдено: ${allCnt} из ${allCnt}</div>
      <div id="giftCatalogList" class="col" style="gap:6px;max-height:56vh;overflow-y:auto;padding-right:2px"></div>
    </div>
  </div>`, window._closeGiftCatalog);
  renderRows();
}

const tgApp = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
if (tgApp) {
  try { tgApp.ready(); tgApp.expand(); tgApp.setHeaderColor('#050608'); tgApp.setBackgroundColor('#050608'); } catch(e) {}
}

function ic(name, size=18, col=''){
  const s = Number(size) || 18;
  const P = {
    star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" fill="currentColor" fill-opacity=".28"/><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    gift: '<rect x="3" y="8" width="18" height="4" rx="1" fill="currentColor" fill-opacity=".2"/><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v8a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-8M12 8v13"/><path d="M12 8H7.5a2.5 2.5 0 0 1 0-5C11 3 12 8 12 8zM12 8h4.5a2.5 2.5 0 0 0 0-5C13 3 12 8 12 8z"/>',
    gamepad: '<rect x="2" y="6" width="20" height="12" rx="5" fill="currentColor" fill-opacity=".16"/><rect x="2" y="6" width="20" height="12" rx="5"/><path d="M6 12h4M8 10v4"/><circle cx="15.5" cy="10.5" r="1" fill="currentColor"/><circle cx="17.5" cy="13.5" r="1" fill="currentColor"/>',
    crown: '<path d="M2 7l4.5 5L12 5l5.5 7L22 7l-2 11H4L2 7z" fill="currentColor" fill-opacity=".24"/><path d="M2 7l4.5 5L12 5l5.5 7L22 7l-2 11H4L2 7z"/>',
    bolt: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" fill="currentColor" fill-opacity=".24"/><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    shield: '<path d="M12 2l8 4v6c0 5.3-3.4 9.7-8 11-4.6-1.3-8-5.7-8-11V6l8-4z" fill="currentColor" fill-opacity=".16"/><path d="M12 2l8 4v6c0 5.3-3.4 9.7-8 11-4.6-1.3-8-5.7-8-11V6l8-4z"/>',
    user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4" fill="currentColor" fill-opacity=".16"/><circle cx="12" cy="7" r="4"/>',
    users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    wallet: '<rect x="2" y="5" width="20" height="14" rx="3" fill="currentColor" fill-opacity=".14"/><rect x="2" y="5" width="20" height="14" rx="3"/><path d="M16 12h4"/>',
    gem: '<polygon points="6 3 18 3 22 9 12 21 2 9 6 3" fill="currentColor" fill-opacity=".18"/><polygon points="6 3 18 3 22 9 12 21 2 9 6 3"/>',
    bell: '<path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" fill="currentColor" fill-opacity=".14"/><path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    headphones: '<path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/>',
    sliders: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><circle cx="4" cy="12" r="2"/><circle cx="12" cy="10" r="2"/><circle cx="20" cy="14" r="2"/>',
    palette: '<circle cx="13.5" cy="6.5" r="1" fill="currentColor"/><circle cx="17.5" cy="10.5" r="1" fill="currentColor"/><circle cx="8.5" cy="7.5" r="1" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.9 0 1.6-.7 1.6-1.6 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1 0-.9.7-1.6 1.6-1.6H16c3.3 0 6-2.7 6-6 0-4.9-4.5-8.6-10-8.6z"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="3" fill="currentColor" fill-opacity=".16"/><rect x="4" y="11" width="16" height="10" rx="3"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.8 12.2L20 3M17 6l3 3"/>',
    plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    close: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
    check: '<circle cx="12" cy="12" r="9" fill="currentColor" fill-opacity=".18"/><circle cx="12" cy="12" r="9"/><polyline points="8.5 12.5 11 15 15.5 9.5"/>',
    alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" fill="currentColor" fill-opacity=".16"/><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    trash: '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>',
    arrowL: '<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>',
    arrowR: '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
    chevD: '<polyline points="6 9 12 15 18 9"/>',
    copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    telegram: '<path d="M21.5 3.5L2.5 11l6.5 2.5L18 7l-6.8 8.2L17 20l4.5-16.5z" fill="currentColor" fill-opacity=".18"/><path d="M21.5 3.5L2.5 11l6.5 2.5L18 7l-6.8 8.2L17 20l4.5-16.5z"/>',
    wifi: '<path d="M5 12.55a11 11 0 0 1 14.08 0"/><path d="M1.42 9a16 16 0 0 1 21.16 0"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><circle cx="12" cy="20" r="1" fill="currentColor"/>',
    wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    sparkles: '<path d="M12 3l1.9 4.7L18.6 9.6l-4.7 1.9L12 16.2l-1.9-4.7L5.4 9.6l4.7-1.9L12 3z" fill="currentColor" fill-opacity=".2"/><path d="M12 3l1.9 4.7L18.6 9.6l-4.7 1.9L12 16.2l-1.9-4.7L5.4 9.6l4.7-1.9L12 3z"/>',
    scale: '<line x1="12" y1="3" x2="12" y2="21"/><path d="M5 7h14M3 14h4l-2-5-2 5zm14 0h4l-2-5-2 5z"/>',
    crop: '<path d="M6 2v14a2 2 0 0 0 2 2h14"/><path d="M18 22V8a2 2 0 0 0-2-2H2"/>',
    ban: '<circle cx="12" cy="12" r="9"/><line x1="5.6" y1="5.6" x2="18.4" y2="18.4"/>',
    eye: '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/>',
    bomb: '<circle cx="11" cy="13" r="7" fill="currentColor" fill-opacity=".22"/><circle cx="11" cy="13" r="7"/><path d="M16 8l3-3M19 5l1.5-1.5"/>',
    rocket: '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="M12 15l-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z" fill="currentColor" fill-opacity=".18"/>',
    cam: '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
    refresh: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1.02 1.4 1.09H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="3" fill="currentColor" fill-opacity=".14"/><rect x="3" y="4" width="18" height="18" rx="3"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    history: '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 15"/>',
    chart: '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    minus: '<line x1="5" y1="12" x2="19" y2="12"/>',
  };
  return `<span class="ic-svg" style="width:${s}px;height:${s}px${col?`;color:${col}`:''}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${P[name]||P.sparkles}</svg></span>`;
}
function heroArt(name){
  const H = {
    logo: `<svg width="48" height="48" viewBox="0 0 48 48" fill="none"><defs><linearGradient id="hgLogo" x1="0" y1="0" x2="48" y2="48"><stop stop-color="#0A1E56"/><stop offset="1" stop-color="#2952CC"/></linearGradient></defs><rect width="48" height="48" rx="16" fill="url(#hgLogo)" stroke="rgba(91,135,255,.55)"/><polygon points="24,10 28,19 38,20 30,27 32,37 24,32 16,37 18,27 10,20 20,19" fill="#EEF4FF"/></svg>`,
    paid: `<svg width="92" height="92" viewBox="0 0 92 92" fill="none"><circle cx="46" cy="46" r="44" fill="#00E676"/><polyline points="28 47 41 60 65 33" stroke="#03150B" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    ban: `<svg width="58" height="58" viewBox="0 0 58 58" fill="none"><circle cx="29" cy="29" r="26" fill="#EF4444" fill-opacity=".16" stroke="#EF4444" stroke-width="1.8"/><circle cx="29" cy="29" r="14" stroke="#FCA5A5" stroke-width="2.4"/><line x1="19" y1="19" x2="39" y2="39" stroke="#FCA5A5" stroke-width="2.4"/></svg>`,
    wrench: `<svg width="58" height="58" viewBox="0 0 58 58" fill="none"><circle cx="29" cy="29" r="26" fill="#163896" fill-opacity=".28" stroke="#4D7CFF" stroke-width="1.8"/><path d="M34 18a6.5 6.5 0 0 0-8.6 8.6l-8 8a2.3 2.3 0 0 0 3.3 3.3l8-8a6.5 6.5 0 0 0 8.6-8.6l-3.8 3.8-3.3-3.3z" stroke="#8CB3FF" stroke-width="2"/></svg>`,
  };
  return H[name] || H.logo;
}

const STATUS_RU = {
  HELD: 'В инвентаре',
  SOLD: 'Продано',
  WITHDRAW_PENDING: 'Ожидает вывода',
  WITHDRAWN: 'Выведено',
  PENDING: 'Ожидает',
  APPROVED: 'Выполнено',
  REJECTED: 'Отклонено',
  PAID: 'Оплачено',
  CREATED: 'Создан',
  OPEN: 'Открыто',
  IN_REVIEW: 'На рассмотрении',
  TECH_SECTION: 'Тех. раздел',
  STARS: 'Звёзды',
  TON: 'TON / GRAM',
  GRAM: 'TON / GRAM',
  NFT_GIFT: 'NFT подарок',
  REGULAR_GIFT: 'Обычный подарок',
  PREMIUM: 'Premium',
  GIFT: 'Подарок',
  INFLOW: 'Приход',
  OUTFLOW: 'Расход',
  CASE: 'Кейс',
  GAME: 'Игра',
  SELL_GIFT: 'Продажа подарка',
  TOPUP: 'Пополнение',
  CALENDAR: 'Календарь',
  ADMIN_ADJUST: 'Правка админа',
  WITHDRAWAL: 'Вывод',
};
function ruStatus(v){
  const k = String(v || '').trim().toUpperCase();
  return STATUS_RU[k] || String(v || '');
}
function fmtDateTime(ms){
  const n = Number(ms || 0);
  if (!n) return '—';
  const d = new Date(n);
  const pad = x => String(x).padStart(2, '0');
  return `${pad(d.getDate())}.${pad(d.getMonth()+1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
function fmtRelTime(ms){
  const n = Number(ms || 0);
  if (!n) return 'не заходил';
  const diff = Math.max(0, Date.now() - n);
  if (diff < 60000) return 'только что';
  const mins = Math.floor(diff / 60000);
  if (mins < 60) return `${mins} мин. назад`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} ч. назад`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days} дн. назад`;
  return fmtDateTime(n);
}
function fmtSeenLine(ms, isOnline=false){
  if (isOnline) return 'В сети сейчас';
  const n = Number(ms || 0);
  if (!n) return 'Никогда';
  return `${fmtDateTime(n)} (${fmtRelTime(n)})`;
}
function fmtDurSec(sec){
  const s = Math.max(0, Math.floor(Number(sec || 0)));
  if (s < 60) return `${s} сек.`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} мин.`;
  const h = Math.floor(m / 60);
  return `${h} ч. ${m % 60} м.`;
}
function renderFieldLabel(lbl){ return `<span class="inp-lbl">${esc(lbl)}</span>`; }

function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function floorQuarter(v){
  const n = Number(v||0);
  if (!isFinite(n) || n <= 0) return 0;
  return Math.floor(n * 4 + 1e-9) / 4;
}
function fmtStars(v){
  const q = floorQuarter(v);
  if (q <= 0) return '0';
  return Math.abs(q - Math.round(q)) < 1e-9 ? String(Math.round(q)) : q.toFixed(2);
}
function fmtDec(v, decimals=4){
  const n = Number(v||0);
  if (!isFinite(n) || Math.abs(n) < 1e-9) return '0';
  const f = Math.pow(10, decimals);
  const r = Math.round(n * f) / f;
  return r.toFixed(decimals).replace(/\.?0+$/,'');
}
function _badgeTextColor(hex){
  const m = String(hex||'').replace('#','');
  if (m.length !== 6) return '#0B1120';
  const r = parseInt(m.slice(0,2),16), g = parseInt(m.slice(2,4),16), b = parseInt(m.slice(4,6),16);
  return (r*0.299 + g*0.587 + b*0.114) > 150 ? '#0B1120' : '#FFFFFF';
}
function mskTodayStr(){ return new Date(Date.now() + 3*3600*1000).toISOString().slice(0,10); }
function toast(msg, kind=''){
  const box = document.getElementById('toastBox');
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.innerHTML = (kind==='err'?ic('alert',16,'#FCA5A5'):(kind==='gold'?ic('star',16,'#FFD54F'):ic('check',16,'#4D7CFF'))) + `<span>${esc(msg)}</span>`;
  box.appendChild(el);
  setTimeout(()=>{ el.style.opacity='0'; el.style.transition='opacity .25s'; setTimeout(()=>el.remove(),260); }, 2800);
}
function blobUrl(path){
  if (!path) return '';
  if (path.startsWith('data:') || path.startsWith('http') || path.startsWith('blob:')) return path;
  if (path.startsWith('/api/gift-art/')){
    const sep = path.includes('?') ? '&' : '?';
    return `${path}${sep}v=6`;
  }
  if (path.startsWith('/api/media/') || path.startsWith('/api/support/')){
    const sep = path.includes('?') ? '&' : '?';
    return S.token ? `${path}${sep}t=${encodeURIComponent(S.token)}` : path;
  }
  return path;
}
async function api(path, opts={}){
  const headers = Object.assign({'Content-Type':'application/json'}, opts.headers || {});
  if (S.token) headers['Authorization'] = 'Bearer ' + S.token;
  const res = await fetch(path, Object.assign({}, opts, { headers, credentials:'include' }));
  const txt = await res.text();
  let data = {};
  try { data = txt ? JSON.parse(txt) : {}; } catch(e) { data = { raw: txt }; }
  if (!res.ok) throw new Error(data.error || ('Ошибка HTTP ' + res.status));
  return data;
}
function openModal(html, onBackdropClose=null){
  const mr = document.getElementById('modalRoot');
  mr.innerHTML = `<div class="modal-backdrop" id="activeBackdrop">${html}</div>`;
  const bd = document.getElementById('activeBackdrop');
  if (bd) bd.addEventListener('click', e=>{ if (e.target === bd){ if (typeof onBackdropClose === 'function') onBackdropClose(); else closeModal(); } });
  syncTgBackButton();
  bindFloatingInteractiveControls(mr);
}
function closeModal(immediate=false){
  if (S._tonAutoTimer){ clearInterval(S._tonAutoTimer); S._tonAutoTimer = null; }
  const mr = document.getElementById('modalRoot');
  if (!mr || !mr.innerHTML) return;
  if (immediate){ mr.innerHTML=''; syncTgBackButton(); return; }
  const bd = mr.querySelector('.modal-backdrop');
  if (bd){ bd.classList.add('closing'); setTimeout(()=>{ if(mr.contains(bd)) mr.innerHTML=''; syncTgBackButton(); }, 185); }
}
function closeSupportFullscreen(){ const fs=document.getElementById('supportFsOverlay'); if(fs) fs.remove(); syncTgBackButton(); }
function closeSettingsHubOverlay(){ const el=document.getElementById('settingsHubOverlay'); if(el) el.remove(); S.settingsHubSection=''; const gr=document.getElementById('settingsGearBtn'); if(gr) gr.classList.remove('rotated'); syncTgBackButton(); }
function closeCheckoutOverlay(){ if(S._tonAutoTimer){clearInterval(S._tonAutoTimer);S._tonAutoTimer=null;} const el=document.getElementById('checkoutFsOverlay'); if(el) el.remove(); syncTgBackButton(); }
function syncTgBackButton(){
  if (!tgApp || !tgApp.BackButton) return;
  const hasFs = !!(document.getElementById('supportFsOverlay') || document.getElementById('settingsHubOverlay') || document.getElementById('checkoutFsOverlay'));
  const hasModal = !!(document.getElementById('modalRoot')?.innerHTML);
  const canBack = hasFs || hasModal || !!S.activeCaseId || !!S.activeGameKey || (S.tab==='admin' && S.adminSection!=='menu');
  try{ if(canBack) tgApp.BackButton.show(); else tgApp.BackButton.hide(); }catch(_){}
}
if (tgApp && tgApp.BackButton){
  tgApp.BackButton.onClick(()=>{
    const ov = document.getElementById('caseOpenOverlay');
    if (ov && !S.caseOpening) { ov.remove(); return; }
    if (document.getElementById('checkoutFsOverlay')) return closeCheckoutOverlay();
    if (document.getElementById('settingsHubOverlay')) return closeSettingsHubOverlay();
    if (document.getElementById('supportFsOverlay')) return closeSupportFullscreen();
    if (document.getElementById('modalRoot')?.innerHTML) return closeModal();
    if (S.tab==='cases' && S.activeCaseId){ S.activeCaseId=0; S.caseSpinResult=null; render(); return; }
    if (S.tab==='games' && S.activeGameKey){ S.activeGameKey=''; render(); return; }
    if (S.tab==='admin' && S.adminSection!=='menu'){ S.adminSection='menu'; render(); return; }
  });
}

let _sharedAudioCtx = null;
let _lastTickSoundTs = 0;
function _getAudioCtx(){
  try{
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!_sharedAudioCtx) _sharedAudioCtx = new AC();
    if (_sharedAudioCtx.state === 'suspended') _sharedAudioCtx.resume().catch(()=>{});
    return _sharedAudioCtx;
  }catch(_){ return null; }
}
function unlockAudio(){
  _getAudioCtx();
}
function playReelTickSound(pitch=1.0, vol=0.055){
  try{
    const nowMs = performance.now();
    if (nowMs - _lastTickSoundTs < 24) return;
    _lastTickSoundTs = nowMs;
    const ctx = _getAudioCtx();
    if (!ctx) return;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(Math.max(220, 880 * pitch), t);
    osc.frequency.exponentialRampToValueAtTime(Math.max(120, 290 * pitch), t + 0.024);
    g.gain.setValueAtTime(Math.max(0.01, Math.min(0.11, vol)), t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.026);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(t); osc.stop(t + 0.028);
  }catch(_){}
}
function playGameEffectSound(kind){
  try{
    const ctx = _getAudioCtx();
    if (!ctx) return;
    const t = ctx.currentTime;
    const osc = ctx.createOscillator(), g = ctx.createGain();
    if (kind === 'gem'){
      osc.type = 'sine';
      osc.frequency.setValueAtTime(660, t);
      osc.frequency.exponentialRampToValueAtTime(1180, t + 0.09);
      g.gain.setValueAtTime(0.05, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.14);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(t); osc.stop(t + 0.15);
    } else if (kind === 'bomb' || kind === 'boom'){
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(175, t);
      osc.frequency.exponentialRampToValueAtTime(42, t + 0.24);
      g.gain.setValueAtTime(0.08, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.26);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(t); osc.stop(t + 0.27);
    } else if (kind === 'coin' || kind === 'dice'){
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(kind==='coin'?920:460, t);
      osc.frequency.exponentialRampToValueAtTime(kind==='coin'?520:260, t + 0.05);
      g.gain.setValueAtTime(0.045, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.06);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(t); osc.stop(t + 0.065);
    }
  }catch(_){}
}
function playSuccessChime(){
  try{
    const ctx = _getAudioCtx();
    if (!ctx) return;
    [523.25, 659.25, 783.99, 1046.5].forEach((freq, i)=>{
      const osc = ctx.createOscillator(), g = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.value = freq;
      const t = ctx.currentTime + i * 0.08;
      g.gain.setValueAtTime(0.001, t);
      g.gain.exponentialRampToValueAtTime(0.085, t + 0.025);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.24);
      osc.connect(g); g.connect(ctx.destination);
      osc.start(t); osc.stop(t + 0.26);
    });
  }catch(_){}
}
function triggerWinCelebration(title, sub='', intensity=1){
  try{
    playSuccessChime();
    try{ if(tgApp && tgApp.HapticFeedback) tgApp.HapticFeedback.notificationOccurred('success'); }catch(_){}
    const cv = document.createElement('canvas');
    cv.className = 'win-burst-layer';
    cv.width = window.innerWidth; cv.height = window.innerHeight;
    document.body.appendChild(cv);
    const ctx = cv.getContext('2d');
    const cols = ['#00E676','#2952CC','#FFD54F','#F472B6','#A78BFA','#4D7CFF'];
    const cx = cv.width / 2, cy = cv.height * 0.36;
    const count = Math.min(72, Math.round(34 * Math.max(1, intensity)));
    const pts = Array.from({length:count}, (_,i)=>{
      const a = Math.random()*Math.PI*2, sp = 3 + Math.random()*7*intensity;
      return { x:cx, y:cy, vx:Math.cos(a)*sp, vy:Math.sin(a)*sp - 3, r:3+Math.random()*4, c:cols[i%cols.length], life:1 };
    });
    let frame = 0;
    const step = ()=>{
      frame++; ctx.clearRect(0,0,cv.width,cv.height);
      let alive = false;
      for (const p of pts){
        p.x += p.vx; p.y += p.vy; p.vy += 0.18; p.life -= 0.02;
        if (p.life > 0){
          alive = true; ctx.globalAlpha = Math.max(0, p.life);
          ctx.fillStyle = p.c; ctx.beginPath(); ctx.arc(p.x,p.y,p.r,0,Math.PI*2); ctx.fill();
        }
      }
      if (alive && frame < 75) requestAnimationFrame(step);
      else cv.remove();
    };
    requestAnimationFrame(step);
    if (title){
      const old = document.getElementById('winBannerToast'); if (old) old.remove();
      const bn = document.createElement('div'); bn.id = 'winBannerToast'; bn.className = 'win-banner-toast';
      bn.innerHTML = `${ic('sparkles',22,'#FFD54F')}<div><div style="font-weight:900;font-size:14.5px;color:#fff">${esc(title)}</div>${sub?`<div style="font-size:12px;color:#6EE7B7">${esc(sub)}</div>`:''}</div>`;
      document.body.appendChild(bn);
      setTimeout(()=>{ bn.style.opacity='0'; bn.style.transition='opacity .25s'; setTimeout(()=>bn.remove(),260); }, 2300);
    }
  }catch(_){}
}
function showPaymentSuccessOverlay(title, subtitle){
  const or = document.getElementById('overlayRoot');
  or.innerHTML = `<div class="vortex-overlay" id="vortexPay"><canvas class="vortex-canvas" id="vortexCv"></canvas>
    <div class="vortex-inner">${heroArt('paid')}<h2 style="margin:14px 0 6px;color:#00E676">${esc(title)}</h2>
      <p style="color:#E2E8F0;margin:0 0 18px">${esc(subtitle)}</p>
      <button class="btn btn-emerald" style="width:100%" onclick="document.getElementById('overlayRoot').innerHTML=''">Отлично</button>
    </div></div>`;
  playSuccessChime();
  const cv = document.getElementById('vortexCv');
  if (cv){
    cv.width = window.innerWidth; cv.height = window.innerHeight;
    const ctx = cv.getContext('2d');
    const cols = ['#00E676','#2952CC','#FFD54F','#A78BFA','#4D7CFF'];
    const pts = Array.from({length:65}, (_,i)=>({ ang:Math.random()*Math.PI*2, rad:20+Math.random()*280, sp:0.015+Math.random()*0.02, r:2+Math.random()*4, c:cols[i%5] }));
    const draw = ()=>{
      if (!document.getElementById('vortexPay')) return;
      ctx.clearRect(0,0,cv.width,cv.height);
      const cx=cv.width/2, cy=cv.height/2;
      for(const p of pts){ p.ang+=p.sp; ctx.fillStyle=p.c; ctx.globalAlpha=0.7; ctx.beginPath(); ctx.arc(cx+Math.cos(p.ang)*p.rad, cy+Math.sin(p.ang)*p.rad, p.r, 0, Math.PI*2); ctx.fill(); }
      requestAnimationFrame(draw);
    };
    draw();
  }
}

function bindIosFileInput(id, onFiles){
  const attach = (inp)=>{
    if (!inp || inp.getAttribute('data-ios-bound') === '1') return;
    inp.setAttribute('data-ios-bound', '1');
    const mark = ()=>{ S._pickingFileUntil = Date.now() + 90000; };
    inp.addEventListener('pointerdown', mark, { passive: true });
    inp.addEventListener('touchstart', mark, { passive: true });
    inp.addEventListener('change', async ()=>{
      const files = Array.from(inp.files || []);
      S._pickingFileUntil = 0;
      if (inp.isConnected){
        const fresh = inp.cloneNode(true);
        fresh.removeAttribute('data-ios-bound');
        fresh.value = '';
        inp.replaceWith(fresh);
        attach(fresh);
      }
      if (files.length){
        try{ await onFiles(files); }catch(e){ toast((e&&e.message)||'Ошибка файла','err'); }
      }
    });
  };
  attach(document.getElementById(id));
}
function fileToBase64(file){
  return new Promise((resolve,reject)=>{
    const r = new FileReader();
    r.onload = ()=>{
      const rawUrl = String(r.result || '');
      if (!rawUrl.startsWith('data:image/')) return resolve(rawUrl);
      const img = new Image();
      img.onload = ()=>{
        const w = img.naturalWidth || img.width, h = img.naturalHeight || img.height;
        if (!w || !h || rawUrl.length <= 1800000) return resolve(rawUrl);
        const k = Math.min(1, 1600 / Math.max(w, h));
        const cv = document.createElement('canvas');
        cv.width = Math.max(1, Math.round(w*k)); cv.height = Math.max(1, Math.round(h*k));
        cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
        resolve(cv.toDataURL('image/jpeg', 0.9));
      };
      img.onerror = ()=> resolve(rawUrl);
      img.src = rawUrl;
    };
    r.onerror = ()=> reject(new Error('Не удалось прочитать фото'));
    r.readAsDataURL(file);
  });
}

function renderNickHtml(name, c1, c2, cls=''){
  const txt = esc(name || '');
  if (c1 && c2) return `<span class="${cls}" style="background:linear-gradient(90deg,${esc(c1)},${esc(c2)});-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-weight:800">${txt}</span>`;
  if (c1) return `<span class="${cls}" style="color:${esc(c1)};font-weight:800">${txt}</span>`;
  return `<span class="${cls}" style="font-weight:700">${txt}</span>`;
}
function renderRoleBadgeHtml(u, forceShow=false){
  const role = String(u.role || 'USER').toUpperCase();
  if (u.hideRolePrefix && !forceShow && !(S.user && S.user.isAdmin)) return '';
  if (role === 'ADMIN') return `<span class="badge b-admin">ADMIN</span>`;
  if (role === 'MODERATOR') return `<span class="badge b-mod">MODERATOR</span>`;
  return '';
}
function renderAvatarHtml(u, size=42, showOnline=false){
  const url = u.avatarUrl ? blobUrl(u.avatarUrl) : '';
  const name = u.firstName || u.fullName || u.login || 'U';
  const init = esc(name.trim().slice(0,2).toUpperCase());
  const accMap = {cyan:'#091D54,#1A40A3',gold:'#D97706,#F59E0B',violet:'#7C3AED,#EC4899',emerald:'#059669,#10B981',rose:'#E11D48,#FB7185'};
  const grad = accMap[u.avatarAccent || 'cyan'] || accMap.cyan;
  return `<div class="av-wrap" style="width:${size}px;height:${size}px">
    ${url ? `<img class="av-circle" loading="lazy" decoding="async" src="${url}" style="width:${size}px;height:${size}px" alt="avatar" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'"/>` : ''}
    <div class="av-circle" style="width:${size}px;height:${size}px;background:linear-gradient(135deg,${grad});font-size:${Math.round(size*.36)}px;${url?'display:none':''}">${init}</div>
    ${showOnline && u.online ? `<div class="online-dot"></div>` : ''}
  </div>`;
}
function renderToggleHtml(attrsStr, checked, disabled=false){
  return `<span class="tg-sw"><input type="checkbox" ${attrsStr||''} ${checked?'checked':''} ${disabled?'disabled':''}/><span class="tg-sw-track"><span class="tg-sw-knob"></span></span></span>`;
}
function isFloatingActive(){ return false; }
function applyFloatingMode(){
  document.body.classList.remove('floating-on');
}
function bindFloatingInteractiveControls(){ }
function animateSegSwitch(btnEl, idx, onAfter, delayMs=240){
  try{
    const box = btnEl && btnEl.closest ? btnEl.closest('.seg-box') : null;
    if (box){
      const th = box.querySelector('.seg-thumb');
      if (th) th.style.transform = `translateX(${idx*100}%)`;
      const btns = Array.from(box.querySelectorAll('.seg-btn'));
      btns.forEach((b, i)=>b.classList.toggle('active', b === btnEl || i === idx));
    }
  }catch(_){}
  if (typeof onAfter === 'function'){
    if (delayMs > 0) setTimeout(onAfter, delayMs);
    else onAfter();
  }
}
function applyThemeAndGlass(){
  const forcedOff = !!(S.settings && S.settings.forceDisableGlassMiniApp);
  document.body.classList.toggle('glass-on', !forcedOff && S.localGlassOn);
  document.body.classList.toggle('light-theme', S.localTheme === 'light');
  document.body.classList.remove('floating-on');
}

function spawnBubbleDroplets(el, labelText='+3'){
  try{
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width/2, cy = rect.top + rect.height/2;
    const cols = ['#2952CC','#FFD54F','#00E676','#4D7CFF','#A78BFA'];
    for (let i=0;i<14;i++){
      const d = document.createElement('div'); d.className = 'droplet';
      const ang = (Math.PI*2*i)/14, dist = 34 + Math.random()*46;
      d.style.left = cx+'px'; d.style.top = cy+'px'; d.style.background = cols[i%cols.length];
      d.style.setProperty('--dx',(Math.cos(ang)*dist)+'px'); d.style.setProperty('--dy',(Math.sin(ang)*dist)+'px');
      document.body.appendChild(d); setTimeout(()=>d.remove(),750);
    }
    const fl = document.createElement('div'); fl.className = 'float-plus'; fl.textContent = labelText;
    fl.style.left = (cx-12)+'px'; fl.style.top = (cy-14)+'px';
    document.body.appendChild(fl); setTimeout(()=>fl.remove(),900);
  }catch(_){}
}

let _seasonRaf = 0;
function startSeasonalRenderer(){
  if (_seasonRaf) cancelAnimationFrame(_seasonRaf);
  const canvas = document.getElementById('seasonCanvas');
  const bottom = document.getElementById('seasonBottom');
  const st = S.settings || {};
  const snow = st.snowEnabled && S.localSeasons.snow !== false;
  const hall = st.halloweenEnabled && S.localSeasons.halloween !== false;
  const aut = st.autumnEnabled && S.localSeasons.autumn !== false;
  const spr = st.springEnabled && S.localSeasons.spring !== false;
  const sum = st.summerEnabled && S.localSeasons.summer !== false;
  let bHtml = '';
  if (spr) bHtml += `<svg class="spring-grass" viewBox="0 0 400 28" preserveAspectRatio="none"><path d="M0,28 L0,16 Q25,4 50,18 T100,14 T150,18 T200,12 T250,18 T300,14 T350,18 T400,12 L400,28 Z" fill="#22C55E"/></svg>`;
  if (sum) bHtml += `<svg class="summer-waves" viewBox="0 0 400 36" preserveAspectRatio="none"><path d="M0,36 L0,18 Q50,6 100,18 T200,18 T300,18 T400,18 L400,36 Z" fill="#163896"/></svg>`;
  bottom.innerHTML = bHtml;
  const ctx = canvas.getContext('2d');
  if (!snow && !hall && !aut && !spr){ ctx.clearRect(0,0,canvas.width,canvas.height); return; }
  canvas.width = window.innerWidth; canvas.height = window.innerHeight;
  const autColors = ['#FACC15','#FB923C','#F59E0B','#EF4444'];
  const parts = Array.from({length:24}, (_,i)=>({ x:Math.random()*canvas.width, y:Math.random()*canvas.height, vy:0.6+Math.random(), vx:(Math.random()-.5)*0.4, r:6+Math.random()*5, rot:Math.random()*6, color:autColors[i%4], kind:snow?'snow':(aut?'aut':(spr?'spr':'hall')) }));
  const tick = ()=>{
    ctx.clearRect(0,0,canvas.width,canvas.height);
    for(const p of parts){
      p.y+=p.vy; p.x+=p.vx+Math.sin(p.y*0.02)*0.25; p.rot+=0.015;
      if(p.y>canvas.height+20){ p.y=-15; p.x=Math.random()*canvas.width; }
      ctx.save(); ctx.translate(p.x,p.y); ctx.rotate(p.rot); ctx.globalAlpha=0.42;
      if(p.kind==='snow'){ ctx.fillStyle='#E0F2FE'; ctx.beginPath(); ctx.arc(0,0,p.r*0.35,0,Math.PI*2); ctx.fill(); }
      else { ctx.fillStyle=p.kind==='spr'?'#4ADE80':p.color; ctx.beginPath(); ctx.ellipse(0,0,p.r*0.6,p.r*0.3,0,0,Math.PI*2); ctx.fill(); }
      ctx.restore();
    }
    _seasonRaf = requestAnimationFrame(tick);
  };
  tick();
}

// ============================================================================
// FLOATING TOP GREETING BANNER + DYNAMIC ISLAND + SETTINGS SIDE HEADER
// ============================================================================
function _toggleIslandExpand(e){
  if (!S.islandCollapsed) return;
  if (e) e.stopPropagation();
  const scroller = document.querySelector('#tabStage .screen-scroll');
  S.islandExpandedAtScroll = scroller ? scroller.scrollTop : 0;
  S.islandCollapsed = false;
  syncTopGreetingBanner();
}
function handleStageScroll(el){
  if (!el) return;
  const st = el.scrollTop || 0;
  if (S.islandExpandedAtScroll >= 0){
    if (st - S.islandExpandedAtScroll >= 60){
      S.islandExpandedAtScroll = -1;
      S.islandCollapsed = true;
      syncTopGreetingBanner();
    } else if (st <= 16){
      S.islandExpandedAtScroll = -1;
    }
    return;
  }
  const shouldCollapse = st >= 72;
  if (shouldCollapse !== S.islandCollapsed){
    S.islandCollapsed = shouldCollapse;
    syncTopGreetingBanner();
  }
}
function goToCalendarSection(){
  S.tab = 'settings';
  S.settingsTab = 'shop';
  S.activeCaseId = 0;
  S.activeGameKey = '';
  S.islandCollapsed = false;
  S.islandExpandedAtScroll = -1;
  render();
  setTimeout(()=>{
    const el = document.getElementById('calendarCard');
    if (el) el.scrollIntoView({ behavior:'smooth', block:'center' });
  }, 120);
}
function syncTopGreetingBanner(){
  const host = document.getElementById('topBannerHost');
  if (!host || !S.user) return;
  const u = S.user;
  const inSettings = (S.tab === 'settings' && !S.activeCaseId && !S.activeGameKey);
  const inAdminSub = (S.tab === 'admin' && S.adminSection !== 'menu');
  const hidden = inAdminSub;
  const showDaily = u.isPremium && u.lastBonusDay !== mskTodayStr();
  const premLabel = u.isPremium ? (u.isPremiumLifetime ? 'VIP Навсегда' : 'Premium') : '';
  const sig = `${u.id}|${u.avatarUrl||''}|${u.avatarAccent||''}|${inSettings?'s':'n'}`;

  let banner = document.getElementById('floatingUserBanner');
  if (!banner){
    host.innerHTML = `<div id="settingsSideNav" class="settings-side-nav" style="display:none">
        <button class="icon-circle" title="Поддержка и жалобы" onclick="openSupportWindow()">${ic('headphones',18)}</button>
        <button id="settingsGearBtn" class="icon-circle" title="Настройки" onclick="triggerGearSettingsHub()">${ic('settings',18,'#4D7CFF')}</button>
      </div>
      <div id="floatingUserBanner" class="floating-user-banner ${hidden?'banner-hidden':''}">
        <div class="island-dot" title="Развернуть панель"><div class="island-lens"></div></div>
        <div class="between banner-inner" style="position:relative;z-index:1;gap:8px">
          <div class="row" style="gap:9px;flex:1;min-width:0">
            <div id="flBannerAv" data-sig="${esc(sig)}">${renderAvatarHtml(u, inSettings?36:44, true)}</div>
            <div class="col" style="gap:1px;min-width:0">
              <div id="flBannerNickRow" class="row" style="gap:5px;flex-wrap:wrap"></div>
              <div id="flBannerStars" class="banner-stars-val"></div>
            </div>
          </div>
          <div id="flBannerAction" class="row" style="gap:6px;flex-shrink:0"></div>
        </div>
      </div>`;
    banner = document.getElementById('floatingUserBanner');
    banner.addEventListener('click', _toggleIslandExpand);
  }

  const sNav = document.getElementById('settingsSideNav');
  if (sNav) sNav.style.display = inSettings ? 'flex' : 'none';
  const gBtn = document.getElementById('settingsGearBtn');
  if (gBtn) gBtn.classList.add('gear-spin');

  banner.classList.toggle('banner-hidden', !!hidden);
  banner.classList.toggle('in-settings', !!inSettings && !S.islandCollapsed);
  banner.classList.toggle('island-collapsed', !!S.islandCollapsed && !hidden);

  const avHost = document.getElementById('flBannerAv');
  if (avHost && avHost.getAttribute('data-sig') !== sig){
    avHost.setAttribute('data-sig', sig);
    avHost.innerHTML = renderAvatarHtml(u, inSettings?36:44, true);
  }
  const nr = document.getElementById('flBannerNickRow');
  const nextNick = `<span style="font-size:${inSettings?'12.5px':'13.5px'};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Привет, ${renderNickHtml(u.firstName||u.login, u.nickColor1, u.nickColor2)}</span>${premLabel?`<span class="badge b-prem">${esc(premLabel)}</span>`:''}`;
  if (nr && nr.innerHTML !== nextNick) nr.innerHTML = nextNick;

  const curFmt = fmtStars(u.stars);
  if (S._lastBannerStars === undefined) S._lastBannerStars = curFmt;
  else if (S._lastBannerStars !== curFmt){
    S._lastBannerStars = curFmt;
    S._bannerFlashUntil = Date.now() + 4500;
    if (S._bannerFlashTimer) clearTimeout(S._bannerFlashTimer);
    S._bannerFlashTimer = setTimeout(()=>{
      S._bannerFlashUntil = 0;
      syncTopGreetingBanner();
    }, 4550);
  }
  const cal = S.settings?.calendar || {};
  const calActive = cal.enabled !== false && Array.isArray(cal.days) && cal.days.length > 0;
  const calUnclaimed = calActive && !(u.calendarProgress && u.calendarProgress.claimedToday);
  const showCalPrompt = calUnclaimed && Date.now() >= (S._bannerFlashUntil || 0);
  const bKey = (showCalPrompt ? 'cal' : ('bal:' + curFmt)) + (inSettings ? '_s' : '_n');

  const stEl = document.getElementById('flBannerStars');
  if (stEl && stEl.getAttribute('data-bkey') !== bKey){
    stEl.setAttribute('data-bkey', bKey);
    stEl.innerHTML = showCalPrompt
      ? `<span class="banner-swap-in banner-cal-msg" onclick="event.stopPropagation();goToCalendarSection()">${ic('calendar',13,'#4D7CFF')}<span>Не забрали награду календаря!</span></span>`
      : `<span class="banner-swap-in">${ic('star',inSettings?15:17,'#FFD54F')}<span>${curFmt}</span></span>`;
  }

  const actHost = document.getElementById('flBannerAction');
  const modeKey = (showDaily ? 'daily' : 'topup') + (inSettings ? '_s' : '');
  if (actHost && actHost.getAttribute('data-mode') !== modeKey){
    actHost.setAttribute('data-mode', modeKey);
    actHost.innerHTML = showDaily
      ? `<button class="daily-bubble-btn" id="bannerDailyBtn" onclick="event.stopPropagation();claimDailyStarsBanner(this)">${ic('star',13,'#FFD54F')}+3</button>`
      : `<button class="btn btn-gold btn-sm" onclick="event.stopPropagation();openShopStarsWindow()">${ic('plus',13,'#110D00')}${inSettings?'':`<span>Пополнить</span>`}</button>`;
  }
}
async function claimDailyStarsBanner(btn){
  try{
    btn.disabled = true;
    spawnBubbleDroplets(btn, '+3');
    const r = await api('/api/shop/claim-daily', { method:'POST' });
    S.user = r.user;
    toast('+3 зв. зачислено по подписке Premium!', 'gold');
    syncTopGreetingBanner();
  }catch(e){ btn.disabled = false; toast(e.message, 'err'); }
}

// ============================================================================
// AUTH GATE & BLOCKED GATE
// ============================================================================
function renderAuthGate(){
  const root = document.getElementById('appRoot');
  const disTg = !!(S.settings && S.settings.tgAuthDisabledMiniApp);
  const admHint = S.adminClaimable
    ? `<div class="gcard" style="padding:10px 12px;border-color:rgba(255,193,7,.5);background:rgba(255,193,7,.08)">
        <div class="row" style="gap:8px">${ic('crown',17,'#FFD54F')}<div style="font-size:12px"><b>Первый @admin свободен:</b> зарегистрируйте логин <code>admin</code>, чтобы получить права Главного Администратора.</div></div>
      </div>`
    : '';
  root.innerHTML = `<div class="screen-scroll"><div style="min-height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center">
    <div class="gcard col" style="width:100%;max-width:400px;gap:12px">
      <div class="row" style="gap:12px">${heroArt('logo')}<div><div class="h1">URBAN GIFTS</div><div class="muted">Кейсы, Telegram-подарки и мини-игры</div></div></div>
      ${admHint}
      <div class="seg-box" id="authSeg">
        <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(0)"></div>
        <button class="seg-btn active" onclick="switchAuthMode('login',this)">Вход</button>
        <button class="seg-btn" onclick="switchAuthMode('reg',this)">Регистрация</button>
      </div>
      <div id="authFormBody" class="col" style="gap:8px">
        <div class="field-col">${renderFieldLabel('Логин')}<input id="auLogin" class="inp" placeholder="Введите логин"/></div>
        <div class="field-col">${renderFieldLabel('Пароль')}<input id="auPass" type="password" class="inp" placeholder="Введите пароль"/></div>
        <button class="btn btn-cyan" onclick="submitAuth('login')">Войти</button>
      </div>
      ${!disTg ? `<button class="btn btn-ghost" onclick="startTgTwoCodeAuth('LOGIN')">${ic('telegram',17,'#4D7CFF')}<span>Войти через Telegram (по коду)</span></button>` : ''}
    </div>
  </div></div>`;
  applyFloatingMode();
}
function switchAuthMode(m, btn){
  const seg = document.getElementById('authSeg');
  seg.querySelectorAll('.seg-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  seg.querySelector('.seg-thumb').style.transform = m==='reg' ? 'translateX(100%)' : 'translateX(0)';
  document.getElementById('authFormBody').innerHTML = m==='login'
    ? `<div class="field-col">${renderFieldLabel('Логин')}<input id="auLogin" class="inp" placeholder="Введите логин"/></div><div class="field-col">${renderFieldLabel('Пароль')}<input id="auPass" type="password" class="inp" placeholder="Введите пароль"/></div><button class="btn btn-cyan" onclick="submitAuth('login')">Войти</button>`
    : `<div class="field-col">${renderFieldLabel('Придумайте логин')}<input id="auLogin" class="inp" placeholder="Например: admin"/></div><div class="field-col">${renderFieldLabel('Пароль')}<input id="auPass" type="password" class="inp" placeholder="Минимум 4 символа"/></div><div class="field-col">${renderFieldLabel('Ваше имя')}<input id="auFirst" class="inp" placeholder="Как к вам обращаться"/></div><div class="field-col">${renderFieldLabel('Реферальный код (если есть)')}<input id="auRef" class="inp" placeholder="7 цифр"/></div><button class="btn btn-cyan" onclick="submitAuth('reg')">Создать аккаунт</button>`;
}
async function submitAuth(m){
  try{
    const url = m==='login' ? '/api/login' : '/api/register';
    const body = m==='login'
      ? { login:document.getElementById('auLogin').value, password:document.getElementById('auPass').value, device:{os:'Mini App'} }
      : { login:document.getElementById('auLogin').value, password:document.getElementById('auPass').value, firstName:document.getElementById('auFirst').value, referralCode:document.getElementById('auRef').value };
    const r = await api(url, { method:'POST', body:JSON.stringify(body) });
    S.token = r.token; localStorage.setItem('carbonup_ma_token', S.token);
    applyBundle(r);
    await onUserReady(r);
  }catch(e){ toast(e.message,'err'); }
}
async function startTgTwoCodeAuth(kind){
  try{
    const r = await api('/api/tg-auth/request', { method:'POST', body:JSON.stringify({ kind }) });
    openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>${kind==='LINK'?'Привязка Telegram':'Вход по коду в Telegram'}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="align-items:center;text-align:center;gap:12px">
        <div class="muted">Отправьте этот код боту или перейдите по кнопке ниже:</div>
        <div style="font-size:28px;font-weight:900;letter-spacing:4px;color:var(--cyan);font-family:monospace">${esc(r.confirmCode)}</div>
        ${r.botUrl ? `<a class="btn btn-cyan" href="${esc(r.botUrl)}" target="_blank">${ic('telegram',16,'#EEF4FF')}<span>Открыть бота и подтвердить</span></a>` : ''}
        <div class="muted" id="tgAuthWaitLbl">Ожидаем подтверждения...</div>
      </div></div>`);
    const timer = setInterval(async ()=>{
      if (!document.getElementById('tgAuthWaitLbl')) return clearInterval(timer);
      try{
        const p = await api('/api/tg-auth/poll/'+encodeURIComponent(r.reqCode));
        if (p.status === 'CONFIRMED'){
          clearInterval(timer); closeModal();
          if (kind === 'LOGIN' && p.token){ S.token = p.token; localStorage.setItem('carbonup_ma_token', S.token); await bootstrapApp(); }
          else { await bootstrapApp(); toast('Telegram привязан!'); }
        } else if (p.status === 'REJECTED'){ clearInterval(timer); closeModal(); toast('Запрос отклонён','err'); }
      }catch(_){}
    }, 2200);
  }catch(e){ toast(e.message,'err'); }
}
function renderBlockedGate(kind){
  const root = document.getElementById('appRoot');
  const isBan = kind === 'ban';
  if (isBan){
    const u = S.user || {};
    const termTxt = u.banUntilMs ? ('до ' + fmtDateTime(u.banUntilMs)) : 'Навсегда';
    root.innerHTML = `<div class="ban-gate-fs">
      <div class="ban-card-red">
        ${heroArt('ban')}
        <div class="h1" style="color:#FCA5A5">Вы были заблокированы</div>
        <div class="badge b-red" style="font-size:12px;padding:4px 10px">Срок: ${esc(termTxt)}</div>
        <div class="gcard" style="width:100%;padding:10px 12px;background:rgba(127,29,29,.26);border-color:rgba(248,113,113,.38);text-align:left">
          <div style="font-size:11px;color:#FCA5A5;font-weight:700;margin-bottom:3px">Причина блокировки</div>
          <div style="font-size:13px;color:#FEF2F2;white-space:pre-wrap">${esc(u.banReason || 'Нарушение правил платформы')}</div>
        </div>
        <button class="btn btn-cyan" style="width:100%" onclick="openSupportWindow('BAN_APPEAL')">${ic('headphones',16,'#EEF4FF')}<span>Подать апелляцию</span></button>
        <button class="btn btn-ghost btn-sm" style="width:100%;border-color:rgba(248,113,113,.35);color:#FECACA" onclick="doLogout()">Выйти из аккаунта</button>
      </div>
    </div>`;
    applyFloatingMode();
    return;
  }
  root.innerHTML = `<div class="screen-scroll"><div style="min-height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center">
    <div class="gcard col" style="max-width:390px;align-items:center;text-align:center;gap:12px">
      ${heroArt('wrench')}
      <div class="h2">Технические работы</div>
      <div class="muted">Сервер обновляется. Попробуйте чуть позже.</div>
      <button class="btn btn-ghost" onclick="bootstrapApp()">Обновить</button>
    </div>
  </div></div>`;
  applyFloatingMode();
}

// ============================================================================
// VISUAL AD & LAYOUT SLOTS ENGINE (Edit Mode on Every Screen + Ad Studio)
// ============================================================================
const AD_PAGES = [
  { key:'cases', title:'Кейсы (главная)' },
  { key:'case_detail', title:'Открытие кейса' },
  { key:'games', title:'Мини-игры (список)' },
  { key:'game_play', title:'Экран игры' },
  { key:'settings', title:'Настройки / Профиль' },
  { key:'admin', title:'Админ-панель' },
];
const AD_POSITIONS = [
  { key:'TOP', title:'Самый верх экрана' },
  { key:'AFTER_HEADER', title:'Под шапкой' },
  { key:'LEFT_SPLIT', title:'Слева от блоков' },
  { key:'RIGHT_SPLIT', title:'Справа от блоков' },
  { key:'BETWEEN', title:'Между блоками' },
  { key:'BOTTOM', title:'Низ страницы' },
];
const DEFAULT_AD_STYLE = {
  radiusTL:18, radiusTR:18, radiusBR:18, radiusBL:18,
  widthMode:'full', heightPx:0, paddingPx:12, gapPx:10,
  bgColor:'#161A24', bgGradEnd:'#0B0D12', gradAngle:135,
  borderColor:'#3B68E8', borderWidth:1, borderStyle:'solid',
  textColor:'#F8FAFC', accentColor:'#163896', opacityPct:100,
  glassBlur:true, shadowLevel:'soft', textAlign:'left',
  imgFit:'cover', imgLayout:'left', surroundLayout:'auto',
  neighborScalePct:100, pushGridCols:0,
};

function canEditAds(){
  return !!(S.user && (S.user.isAdmin || (S.user.permissions && S.user.permissions.manageAds)));
}
function getCurrentPageKey(){
  if (S.tab === 'cases') return S.activeCaseId ? 'case_detail' : 'cases';
  if (S.tab === 'games') return S.activeGameKey ? 'game_play' : 'games';
  if (S.tab === 'admin') return 'admin';
  return 'settings';
}
function adPageTitle(k){ return (AD_PAGES.find(x=>x.key===k)||{}).title || k; }
function adPosTitle(k){ return (AD_POSITIONS.find(x=>x.key===k)||{}).title || k; }
async function loadAdsData(includeAll=false){
  try{
    const r = await api('/api/ads' + (includeAll ? '?all=1' : ''));
    S.ads = r.ads || [];
  }catch(_){}
}
async function toggleLayoutEditMode(){
  if (!canEditAds()) return;
  S.layoutEditMode = !S.layoutEditMode;
  await loadAdsData(S.layoutEditMode);
  render();
  toast(S.layoutEditMode ? 'Режим редактирования рекламы включён' : 'Режим редактирования выключен');
}
function getPageSurroundMeta(pageKey){
  const active = (S.ads||[]).filter(a=>a.pageKey===pageKey && a.isActive);
  let gap = 12, cols = 2, compact = false, scale = 1, hasSplit = false;
  let customCols = 0;
  for (const a of active){
    const s = Object.assign({}, DEFAULT_AD_STYLE, a.style || {});
    if (a.slotPos === 'LEFT_SPLIT' || a.slotPos === 'RIGHT_SPLIT') hasSplit = true;
    if (s.surroundLayout === 'compact') compact = true;
    if (s.surroundLayout === 'row_side') hasSplit = true;
    if (Number(s.pushGridCols) > 0) customCols = Number(s.pushGridCols);
    if (Number(s.neighborScalePct) && Number(s.neighborScalePct) !== 100) scale = Number(s.neighborScalePct)/100;
    if (s.gapPx != null) gap = Math.max(4, Number(s.gapPx));
  }
  if (customCols > 0) cols = customCols;
  else if (hasSplit) cols = 1;
  return { gap, cols, compact, scale, hasSplit };
}
function adWidthStyle(wm){
  if (wm === 'wide') return 'width:min(100%,75%);flex:1 1 66%';
  if (wm === 'half') return 'width:calc(50% - 5px);flex:1 1 calc(48% - 6px);min-width:146px';
  if (wm === 'third') return 'width:calc(35% - 5px);flex:0 1 142px;min-width:128px';
  return 'width:100%;flex:1 1 100%';
}
function buildAdInlineCss(ad){
  const s = Object.assign({}, DEFAULT_AD_STYLE, ad.style || {});
  const br = `${s.radiusTL}px ${s.radiusTR}px ${s.radiusBR}px ${s.radiusBL}px`;
  const bg = s.bgGradEnd
    ? `linear-gradient(${s.gradAngle||135}deg,${esc(s.bgColor)},${esc(s.bgGradEnd)})`
    : esc(s.bgColor);
  const sh = s.shadowLevel === 'glow'
    ? `0 0 24px ${esc(s.accentColor||'#163896')}66`
    : (s.shadowLevel === 'soft' ? '0 10px 28px rgba(0,0,0,.45)' : 'none');
  const bStyle = ad.hasAd ? (s.borderStyle || 'solid') : 'dashed';
  const bWidth = ad.hasAd ? Number(s.borderWidth ?? 1) : Math.max(1.5, Number(s.borderWidth ?? 1));
  const blur = s.glassBlur ? 'backdrop-filter:blur(18px) saturate(160%);-webkit-backdrop-filter:blur(18px) saturate(160%);' : '';
  const h = Number(s.heightPx) > 0 ? `min-height:${Number(s.heightPx)}px;` : '';
  const op = Math.max(0.2, Math.min(1, Number(s.opacityPct ?? 100)/100));
  return `${adWidthStyle(s.widthMode)};border-radius:${br};background:${bg};border:${bWidth}px ${bStyle} ${esc(s.borderColor||'#3B68E8')};color:${esc(s.textColor||'#F8FAFC')};padding:${s.paddingPx||12}px;box-shadow:${sh};opacity:${op};text-align:${esc(s.textAlign||'left')};${blur}${h}`;
}
function renderAdCardHtml(ad, isPreview=false){
  const s = Object.assign({}, DEFAULT_AD_STYLE, ad.style || {});
  const css = buildAdInlineCss(ad);
  const imgSrc = ad.adImageUrl ? blobUrl(ad.adImageUrl) : '';
  const isBgImg = imgSrc && s.imgLayout === 'bg';
  const isTopImg = imgSrc && s.imgLayout === 'top';
  const isLeftImg = imgSrc && s.imgLayout === 'left';
  const alignCls = s.textAlign === 'center' ? 'align-items:center' : (s.textAlign === 'right' ? 'align-items:flex-end' : 'align-items:flex-start');
  const clickAttr = isPreview ? '' : `onclick="handleAdSlotClick(${ad.id})"`;
  const inactiveCls = (!ad.isActive && !isPreview) ? 'is-inactive' : '';

  let inner = '';
  if (!ad.hasAd){
    inner = `<div class="col" style="position:relative;z-index:2;gap:5px;${alignCls}">
      <div class="row" style="gap:6px;flex-wrap:wrap">
        <span class="ad-pill-tag" style="border-color:${esc(s.accentColor)}88;color:${esc(s.accentColor)}">${ic('sparkles',11,s.accentColor)}<span>Реклама</span></span>
        ${!ad.isActive?`<span class="badge b-admin">СКРЫТА</span>`:''}
      </div>
      <div style="font-weight:800;font-size:14.5px">Тут может быть ваша реклама</div>
      <div style="font-size:12px;opacity:.78">Нажмите, чтобы написать в поддержку о сотрудничестве</div>
    </div>`;
  } else {
    inner = `${isBgImg ? `<img src="${imgSrc}" alt="ad" style="position:absolute;inset:0;width:100%;height:100%;object-fit:${esc(s.imgFit)};z-index:0"/><div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(7,10,17,.42),rgba(7,10,17,.82));z-index:1"></div>` : ''}
      ${isTopImg ? `<img src="${imgSrc}" alt="ad" style="position:relative;z-index:2;width:100%;height:110px;border-radius:12px;object-fit:${esc(s.imgFit)};margin-bottom:8px"/>` : ''}
      <div class="row" style="position:relative;z-index:2;gap:10px;align-items:center;${s.textAlign==='right'?'flex-direction:row-reverse':''}">
        ${isLeftImg ? `<img src="${imgSrc}" alt="ad" style="width:54px;height:54px;border-radius:12px;object-fit:${esc(s.imgFit)};flex-shrink:0"/>` : ''}
        <div class="col" style="flex:1;min-width:0;gap:3px;${alignCls}">
          <div class="row" style="gap:5px;flex-wrap:wrap">
            <span class="ad-pill-tag" style="color:${esc(s.accentColor)};border-color:${esc(s.accentColor)}66">Партнёр</span>
            ${!ad.isActive?`<span class="badge b-admin">СКРЫТА</span>`:''}
          </div>
          <div style="font-weight:800;font-size:14.5px">${esc(ad.adTitle || 'Рекламное предложение')}</div>
          ${ad.adText ? `<div style="font-size:12px;opacity:.85">${esc(ad.adText)}</div>` : ''}
        </div>
        ${ad.adCta ? `<span class="btn btn-sm" style="background:${esc(s.accentColor)};color:#EEF4FF;flex-shrink:0">${esc(ad.adCta)}</span>` : ''}
      </div>`;
  }
  const editBar = (S.layoutEditMode && !isPreview) ? `<div class="ad-edit-bar" onclick="event.stopPropagation()">
    <button class="btn btn-cyan btn-sm" onclick="openAdEditorModal(${ad.id})">${ic('edit',12,'#EEF4FF')}<span>Настроить</span></button>
    <button class="btn btn-ghost btn-sm" onclick="quickToggleAdActive(${ad.id})">${ad.isActive?'Скрыть':'Показать'}</button>
    <button class="btn btn-danger btn-sm" onclick="deleteAdSlot(${ad.id})">${ic('trash',12)}</button>
  </div>` : '';
  return `<div class="ad-slot-card ${inactiveCls}" style="${css}" ${clickAttr}>${inner}${editBar}</div>`;
}
function renderAdZone(pageKey, pos, inlineWrap=true){
  const list = (S.ads||[]).filter(a=>a.pageKey===pageKey && a.slotPos===pos && (S.layoutEditMode || a.isActive));
  if (!list.length && !S.layoutEditMode) return '';
  const gap = list.length ? Math.max(6, Number((list[0].style||{}).gapPx ?? 10)) : 8;
  const cards = list.map(a=>renderAdCardHtml(a, false)).join('');
  const drop = S.layoutEditMode
    ? `<button class="ad-drop-zone" onclick="openNewAdAt('${esc(pageKey)}','${esc(pos)}')">${ic('plus',14,'#4D7CFF')}<span>Выделить место: ${esc(adPosTitle(pos))}</span></button>`
    : '';
  if (!inlineWrap) return cards + drop;
  return `<div class="ad-zone-wrap" style="gap:${gap}px">${cards}${drop}</div>`;
}
function renderAdAwareBody(pageKey, mainHtml){
  const left = renderAdZone(pageKey, 'LEFT_SPLIT', false);
  const right = renderAdZone(pageKey, 'RIGHT_SPLIT', false);
  if (!left && !right) return mainHtml;
  const meta = getPageSurroundMeta(pageKey);
  const scaleCss = meta.scale !== 1 ? `font-size:${Math.round(meta.scale*100)}%;` : '';
  return `<div class="ad-split-wrap" style="gap:${meta.gap}px">
    ${left ? `<div class="col" style="gap:${meta.gap}px;flex:0 1 168px;min-width:142px;max-width:100%">${left}</div>` : ''}
    <div class="ad-split-main" style="--scr-gap:${meta.gap}px;${scaleCss}">${mainHtml}</div>
    ${right ? `<div class="col" style="gap:${meta.gap}px;flex:0 1 168px;min-width:142px;max-width:100%">${right}</div>` : ''}
  </div>`;
}
function renderEditModeHeaderBanner(pageKey){
  if (!S.layoutEditMode || !canEditAds()) return '';
  const cnt = (S.ads||[]).filter(a=>a.pageKey===pageKey).length;
  return `<div class="ad-edit-banner">
    <div class="col" style="gap:2px">
      <b style="font-size:13px;color:var(--cyan)">Режим редактирования: ${esc(adPageTitle(pageKey))}</b>
      <span class="muted">Областей на странице: ${cnt}. Нажмите на любую зону ниже.</span>
    </div>
    <button class="btn btn-cyan btn-sm" onclick="openNewAdAt('${esc(pageKey)}','TOP')">+ Область</button>
  </div>`;
}
function syncLayoutEditFab(){
  let el = document.getElementById('layoutEditFab');
  if (!S.user || !canEditAds()){ if (el) el.remove(); return; }
  if (!el){ el = document.createElement('button'); el.id = 'layoutEditFab'; document.body.appendChild(el); }
  const noNav = !_getNavTabs().length;
  el.className = `layout-edit-fab ${S.layoutEditMode?'editing':''} ${noNav?'no-nav':''}`;
  el.onclick = toggleLayoutEditMode;
  el.innerHTML = S.layoutEditMode
    ? `${ic('check',14,'#EEF4FF')}<span>Готово</span>`
    : `${ic('edit',14,'#4D7CFF')}<span>Ред. рекламу</span>`;
}
function handleAdSlotClick(adId){
  const ad = (S.ads||[]).find(x=>x.id===adId);
  if (!ad) return;
  if (S.layoutEditMode && canEditAds()) return openAdEditorModal(ad.id);
  if (!ad.hasAd){
    openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>Рекламное место</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:10px;text-align:center">
        ${ic('sparkles',34,'#4D7CFF')}
        <div class="h2">Тут может быть ваша реклама</div>
        <div class="muted">Зона: ${esc(adPageTitle(ad.pageKey))} • ${esc(adPosTitle(ad.slotPos))}. Напишите в поддержку, чтобы обсудить размещение и сотрудничество.</div>
        <button class="btn btn-cyan" onclick="closeModal(true);openSupportWindow('AD_COOP', ${ad.id})">Написать в поддержку</button>
      </div></div>`);
    return;
  }
  const url = String(ad.adTargetUrl || '').trim();
  if (!url) return;
  if (tgApp && url.includes('t.me/') && tgApp.openTelegramLink) tgApp.openTelegramLink(url);
  else if (tgApp && tgApp.openLink) tgApp.openLink(url);
  else window.open(url, '_blank');
}
async function quickToggleAdActive(adId){
  const ad = (S.ads||[]).find(x=>x.id===adId);
  if (!ad) return;
  const copy = JSON.parse(JSON.stringify(ad));
  copy.isActive = !copy.isActive;
  const r = await api('/api/mini-admin/ads/save', { method:'POST', body:JSON.stringify(copy) });
  S.ads = r.ads || S.ads;
  render();
}
async function deleteAdSlot(adId){
  if (!confirm('Удалить эту рекламную область?')) return;
  const r = await api('/api/mini-admin/ads/' + adId, { method:'DELETE' });
  S.ads = r.ads || [];
  render();
  toast('Область удалена');
}
function openNewAdAt(pageKey, slotPos){
  openAdEditorModal({
    id: 0, pageKey, slotPos, sortOrder: 10, isActive: true, hasAd: false,
    adTitle: '', adText: '', adCta: 'Перейти', adImageUrl: '', adTargetUrl: '',
    style: Object.assign({}, DEFAULT_AD_STYLE),
  });
}
function openAdEditorModal(idOrObj){
  const src = typeof idOrObj === 'number'
    ? (S.ads||[]).find(x=>x.id===idOrObj)
    : idOrObj;
  if (!src) return;
  window._editAd = JSON.parse(JSON.stringify(src));
  window._editAd.style = Object.assign({}, DEFAULT_AD_STYLE, window._editAd.style || {});

  const refreshPrev = ()=>{
    const pr = document.getElementById('adStudioPreview');
    if (pr) pr.innerHTML = renderAdCardHtml(window._editAd, true);
  };
  window._adUpd = (k, v, redrawAll=false)=>{
    window._editAd[k] = v;
    if (redrawAll) drawModal(); else refreshPrev();
  };
  window._adStyleUpd = (k, v, redrawAll=false)=>{
    window._editAd.style[k] = v;
    if (redrawAll) drawModal(); else refreshPrev();
  };
  window._adRadiusAll = (v)=>{
    const r = Number(v)||0;
    ['radiusTL','radiusTR','radiusBR','radiusBL'].forEach(k=>{
      window._editAd.style[k] = r;
      const inp = document.getElementById('ad_'+k); if (inp) inp.value = r;
    });
    refreshPrev();
  };
  window._adRadiusPreset = (tl,tr,br,bl)=>{
    const s = window._editAd.style;
    s.radiusTL=tl; s.radiusTR=tr; s.radiusBR=br; s.radiusBL=bl;
    drawModal();
  };
  window._saveEditAd = async ()=>{
    try{
      const r = await api('/api/mini-admin/ads/save', { method:'POST', body:JSON.stringify(window._editAd) });
      S.ads = r.ads || S.ads;
      closeModal();
      render();
      toast('Рекламный блок сохранён!');
    }catch(e){ toast(e.message,'err'); }
  };

  const drawModal = ()=>{
    const ea = window._editAd, s = ea.style;
    openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
      <div class="modal-hdr"><b>${ea.id?'Настройка рекламы #'+ea.id:'Новая рекламная область'}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:10px">
        <div class="muted">Предпросмотр:</div>
        <div id="adStudioPreview" class="ad-studio-preview">${renderAdCardHtml(ea, true)}</div>

        <div class="gcard col" style="gap:8px">
          <b>1. Расположение и режим</b>
          <div class="row">
            <div class="field-col" style="flex:1">${renderFieldLabel('Страница')}<select class="sel" onchange="window._adUpd('pageKey',this.value)">${AD_PAGES.map(p=>`<option value="${p.key}" ${ea.pageKey===p.key?'selected':''}>${esc(p.title)}</option>`).join('')}</select></div>
            <div class="field-col" style="flex:1">${renderFieldLabel('Позиция')}<select class="sel" onchange="window._adUpd('slotPos',this.value)">${AD_POSITIONS.map(p=>`<option value="${p.key}" ${ea.slotPos===p.key?'selected':''}>${esc(p.title)}</option>`).join('')}</select></div>
          </div>
          <label class="between"><span>Реклама найдена (иначе: «Тут может быть ваша реклама»)</span>${renderToggleHtml(`onchange="window._adUpd('hasAd',this.checked,true)"`, ea.hasAd)}</label>
          <label class="between"><span>Показывать блок на странице</span>${renderToggleHtml(`onchange="window._adUpd('isActive',this.checked,true)"`, ea.isActive)}</label>
        </div>

        ${ea.hasAd ? `<div class="gcard col" style="gap:8px">
          <b>2. Контент рекламы</b>
          <div class="field-col">${renderFieldLabel('Заголовок рекламы')}<input class="inp" placeholder="Например: Партнёр URBAN GIFTS" value="${esc(ea.adTitle)}" oninput="window._adUpd('adTitle',this.value)"/></div>
          <div class="field-col">${renderFieldLabel('Описание / текст')}<textarea class="txtarea" rows="2" placeholder="Краткий текст предложения" oninput="window._adUpd('adText',this.value)">${esc(ea.adText)}</textarea></div>
          <div class="row"><div class="field-col" style="flex:1">${renderFieldLabel('Текст кнопки')}<input class="inp" placeholder="Перейти" value="${esc(ea.adCta)}" oninput="window._adUpd('adCta',this.value)"/></div><div class="field-col" style="flex:1">${renderFieldLabel('Ссылка (https:// или t.me/)')}<input class="inp" placeholder="https://..." value="${esc(ea.adTargetUrl)}" oninput="window._adUpd('adTargetUrl',this.value)"/></div></div>
          <div class="row" style="align-items:flex-end"><div class="field-col" style="flex:1">${renderFieldLabel('Картинка (URL или загрузка)')}<input class="inp" placeholder="https://..." value="${esc(ea.adImageUrl)}" oninput="window._adUpd('adImageUrl',this.value)"/></div><label class="ios-file-btn btn btn-ghost btn-sm" style="margin-bottom:2px">Фото<input id="adStudioImgInp" class="ios-file-inp" type="file" accept="image/*"/></label></div>
          <div class="row">
            <div class="field-col" style="flex:1">${renderFieldLabel('Макет фото')}<select class="sel" onchange="window._adStyleUpd('imgLayout',this.value)"><option value="left" ${s.imgLayout==='left'?'selected':''}>Фото слева</option><option value="top" ${s.imgLayout==='top'?'selected':''}>Баннер сверху</option><option value="bg" ${s.imgLayout==='bg'?'selected':''}>Фон на весь блок</option></select></div>
            <div class="field-col" style="flex:1">${renderFieldLabel('Масштаб фото')}<select class="sel" onchange="window._adStyleUpd('imgFit',this.value)"><option value="cover" ${s.imgFit==='cover'?'selected':''}>Cover (заполнить)</option><option value="contain" ${s.imgFit==='contain'?'selected':''}>Contain (целиком)</option></select></div>
          </div>
        </div>` : ''}

        <div class="gcard col" style="gap:8px">
          <b>3. Закругления и размеры</b>
          <div class="wrap">
            <button class="chip" onclick="window._adRadiusPreset(0,0,0,0)">Острые 0</button>
            <button class="chip" onclick="window._adRadiusPreset(14,14,14,14)">Мягкие 14</button>
            <button class="chip" onclick="window._adRadiusPreset(28,28,28,28)">Капсула 28</button>
            <button class="chip" onclick="window._adRadiusPreset(28,6,28,6)">Лепесток</button>
          </div>
          <label class="between muted"><span>Все углы сразу</span><input type="range" min="0" max="48" value="${s.radiusTL}" oninput="window._adRadiusAll(this.value)"/></label>
          <div class="row"><label style="flex:1" class="muted">Верх-Лево<input id="ad_radiusTL" type="range" min="0" max="48" value="${s.radiusTL}" oninput="window._adStyleUpd('radiusTL',Number(this.value))"/></label>
            <label style="flex:1" class="muted">Верх-Право<input id="ad_radiusTR" type="range" min="0" max="48" value="${s.radiusTR}" oninput="window._adStyleUpd('radiusTR',Number(this.value))"/></label></div>
          <div class="row"><label style="flex:1" class="muted">Низ-Лево<input id="ad_radiusBL" type="range" min="0" max="48" value="${s.radiusBL}" oninput="window._adStyleUpd('radiusBL',Number(this.value))"/></label>
            <label style="flex:1" class="muted">Низ-Право<input id="ad_radiusBR" type="range" min="0" max="48" value="${s.radiusBR}" oninput="window._adStyleUpd('radiusBR',Number(this.value))"/></label></div>
          <div class="row">
            <select class="sel" onchange="window._adStyleUpd('widthMode',this.value)"><option value="full" ${s.widthMode==='full'?'selected':''}>Ширина 100%</option><option value="wide" ${s.widthMode==='wide'?'selected':''}>Ширина 75%</option><option value="half" ${s.widthMode==='half'?'selected':''}>Ширина 50%</option><option value="third" ${s.widthMode==='third'?'selected':''}>Ширина 35%</option></select>
            <select class="sel" onchange="window._adStyleUpd('textAlign',this.value)"><option value="left" ${s.textAlign==='left'?'selected':''}>Текст слева</option><option value="center" ${s.textAlign==='center'?'selected':''}>По центру</option><option value="right" ${s.textAlign==='right'?'selected':''}>Справа</option></select>
          </div>
          <label class="between muted"><span>Мин. высота (${s.heightPx?s.heightPx+'px':'Авто'})</span><input type="range" min="0" max="260" step="10" value="${s.heightPx}" oninput="window._adStyleUpd('heightPx',Number(this.value))"/></label>
          <label class="between muted"><span>Внутр. отступ (${s.paddingPx}px)</span><input type="range" min="6" max="28" value="${s.paddingPx}" oninput="window._adStyleUpd('paddingPx',Number(this.value))"/></label>
        </div>

        <div class="gcard col" style="gap:8px">
          <b>4. Цвета, рамка и стекло</b>
          <div class="row">
            <label style="flex:1" class="muted">Фон 1<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.bgColor||'#161A24')}" oninput="window._adStyleUpd('bgColor',this.value)"/></label>
            <label style="flex:1" class="muted">Градиент 2<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.bgGradEnd||s.bgColor||'#0B0D12')}" oninput="window._adStyleUpd('bgGradEnd',this.value)"/></label>
            <label style="flex:1" class="muted">Акцент<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.accentColor||'#163896')}" oninput="window._adStyleUpd('accentColor',this.value)"/></label>
          </div>
          <div class="row">
            <label style="flex:1" class="muted">Текст<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.textColor||'#F8FAFC')}" oninput="window._adStyleUpd('textColor',this.value)"/></label>
            <label style="flex:1" class="muted">Рамка<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.borderColor||'#3B68E8')}" oninput="window._adStyleUpd('borderColor',this.value)"/></label>
            <select class="sel" style="flex:1" onchange="window._adStyleUpd('borderStyle',this.value)"><option value="solid" ${s.borderStyle==='solid'?'selected':''}>Сплошная</option><option value="dashed" ${s.borderStyle==='dashed'?'selected':''}>Пунктир</option><option value="dotted" ${s.borderStyle==='dotted'?'selected':''}>Точки</option></select>
          </div>
          <div class="row">
            <label style="flex:1" class="muted">Рамка px<input type="range" min="0" max="5" value="${s.borderWidth}" oninput="window._adStyleUpd('borderWidth',Number(this.value))"/></label>
            <label style="flex:1" class="muted">Прозрачность<input type="range" min="25" max="100" value="${s.opacityPct}" oninput="window._adStyleUpd('opacityPct',Number(this.value))"/></label>
          </div>
          <div class="row">
            <label style="flex:1" class="between"><span>Жидкое стекло</span>${renderToggleHtml(`onchange="window._adStyleUpd('glassBlur',this.checked)"`, s.glassBlur)}</label>
            <select class="sel" style="max-width:140px" onchange="window._adStyleUpd('shadowLevel',this.value)"><option value="none" ${s.shadowLevel==='none'?'selected':''}>Без тени</option><option value="soft" ${s.shadowLevel==='soft'?'selected':''}>Мягкая тень</option><option value="glow" ${s.shadowLevel==='glow'?'selected':''}>Неон свечение</option></select>
          </div>
        </div>

        <div class="gcard col" style="gap:8px">
          <b>5. Вид элементов вокруг рекламы</b>
          <div class="row">
            <select class="sel" onchange="window._adStyleUpd('surroundLayout',this.value)"><option value="auto" ${s.surroundLayout==='auto'?'selected':''}>Авто-адаптация</option><option value="row_side" ${s.surroundLayout==='row_side'?'selected':''}>Сжимать соседей рядом</option><option value="compact" ${s.surroundLayout==='compact'?'selected':''}>Компактные карточки</option><option value="stack" ${s.surroundLayout==='stack'?'selected':''}>В одну колонку</option></select>
            <select class="sel" onchange="window._adStyleUpd('pushGridCols',Number(this.value))"><option value="0" ${!s.pushGridCols?'selected':''}>Сетка: Авто</option><option value="1" ${s.pushGridCols===1?'selected':''}>1 колонка рядом</option><option value="2" ${s.pushGridCols===2?'selected':''}>2 колонки рядом</option></select>
          </div>
          <label class="between muted"><span>Масштаб соседних блоков (${s.neighborScalePct}%)</span><input type="range" min="75" max="105" value="${s.neighborScalePct}" oninput="window._adStyleUpd('neighborScalePct',Number(this.value))"/></label>
          <label class="between muted"><span>Отступ до соседей (${s.gapPx}px)</span><input type="range" min="4" max="28" value="${s.gapPx}" oninput="window._adStyleUpd('gapPx',Number(this.value))"/></label>
        </div>

        <button class="btn btn-emerald" onclick="window._saveEditAd()">Сохранить рекламную область</button>
      </div></div>`);
    bindIosFileInput('adStudioImgInp', async (files)=>{ window._editAd.adImageUrl = await fileToBase64(files[0]); drawModal(); });
  };
  drawModal();
}

// ============================================================================
// TAB 1: CASES, FULLSCREEN CASE THEATER (1..6), INSTANT INVENTORY & WITHDRAWALS
// ============================================================================
const _prefetchedArt = new Set();
function prefetchCaseImages(c){
  if (!c) return;
  const urls = [];
  if (c.imageUrl) urls.push(c.imageUrl);
  (c.prizes || []).forEach(p=>{ if (p && p.imageUrl) urls.push(p.imageUrl); });
  urls.slice(0, 22).forEach(u=>{
    const nu = blobUrl(u);
    if (!nu || _prefetchedArt.has(nu)) return;
    _prefetchedArt.add(nu);
    const im = new Image();
    im.decoding = 'async';
    im.src = nu;
  });
}

async function loadCasesData(){
  S._invLoading = true;
  try{
    const [cr, ir, wr, or] = await Promise.all([
      api('/api/cases'), api('/api/inventory'), api('/api/withdrawals/my'),
      api('/api/cases/openings/my').catch(()=>({openings:S.caseOpenings||[]}))
    ]);
    S.cases = cr.cases || [];
    S.inventory = ir.items || [];
    S.withdrawals = wr.withdrawals || [];
    if (Array.isArray(or.openings)) S.caseOpenings = or.openings;
    S.cases.slice(0, 6).forEach(prefetchCaseImages);
    saveUserCache();
  }finally{ S._invLoading = false; }
}
async function refreshInventorySilently(){
  S._invLoading = true;
  try{
    const [ir, wr, or] = await Promise.all([
      api('/api/inventory'), api('/api/withdrawals/my'),
      api('/api/cases/openings/my').catch(()=>({openings:S.caseOpenings||[]}))
    ]);
    S.inventory = ir.items || [];
    S.withdrawals = wr.withdrawals || [];
    if (Array.isArray(or.openings)) S.caseOpenings = or.openings;
    saveUserCache();
    if (document.getElementById('invModalSheet')){
      const held = (S.inventory||[]).filter(x=>x.status==='HELD');
      const hc = document.getElementById('invHeldCount'); if (hc) hc.textContent = String(held.length);
      const ib = document.getElementById('invListBody'); if (ib) ib.innerHTML = _renderInvHeldHtml(held);
      const hb = document.getElementById('wdHistBody'); if (hb) hb.innerHTML = _renderWdHistHtml();
      const sa = document.getElementById('invSellAllBtn'); if (sa) sa.style.display = held.length ? '' : 'none';
    }
  }catch(_){}
  finally{ S._invLoading = false; }
}

function renderCaseOpeningsHistoryHtml(limit=12, filterCaseId=0){
  let src = S.caseOpenings || [];
  if (filterCaseId) src = src.filter(o => Number(o.caseId) === Number(filterCaseId));
  const list = src.slice(0, limit);
  if (!list.length) return `<div class="muted">${filterCaseId ? 'Открытий этого кейса пока не было' : 'Открытий кейсов пока не было'}</div>`;
  return list.map(o=>{
    const drops = Array.isArray(o.drops) ? o.drops : [];
    const profit = floorQuarter(Number(o.totalValue||0) - Number(o.totalCost||0));
    return `<details class="gcard" style="padding:10px">
      <summary style="list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:8px">
        <div style="min-width:0">
          <div style="font-weight:800;font-size:13px">${esc(o.caseTitle)} (${o.qty}x)</div>
          <div class="muted" style="font-size:11px">${fmtDateTime(o.createdAt)} • Потрачено ${fmtStars(o.totalCost)} зв.</div>
        </div>
        <div class="col" style="align-items:flex-end;gap:2px;flex-shrink:0">
          <span style="font-weight:900;color:${Number(o.totalValue||0)>=Number(o.totalCost||0)?'#00E676':'#F8FAFC'}">+${fmtStars(o.totalValue)} зв.</span>
          <span class="muted" style="font-size:10.5px">${drops.length} дропов</span>
        </div>
      </summary>
      <div class="wrap" style="margin-top:8px;padding-top:8px;border-top:1px dashed var(--border)">
        ${drops.map(d=>`<span class="badge rar-${esc(d.rarity||'COMMON')}" style="background:rgba(255,255,255,.05);border:1px solid var(--border)">${esc(d.title)} • ${fmtStars(d.starsValue)} зв.</span>`).join('')}
      </div>
    </details>`;
  }).join('');
}

const _FF_RU_NAMES = [
  'korsar','неон','vortex.ru','тихий','белый_шум','kometka','skif_off','лунатик','мираж','карат',
  'moscow_drift','север','вспышка','zenit_x','гроза','метеор','самурай','призрак','xolod','ветер',
  'кайзер','тайфун','сокол','ворон','атом','квантум','немо','кристалл','импульс','вектор',
  'орион','сигма','лютый','арктик','феникс','шторм','каспий','бастион','тайга','норд',
  'байкал','гранит','квант','рикошет','блиц','матрикс','астрал','тритон','сатурн','буран',
  'фотон','омега','эхо','тень','пламя','искра','маяк','сириус','амур','сибиряк',
  'закат','рассвет','полночь','мистика','кракен','магнат','титан','фартовый','легион','алтай',
  'сокол_x','ночной_волк','неон.тг','кибер.лис','темный_кот','ледяной','волна','бриз','огниво','зенит',
  'вегас','каньон','стелс','драйв','турбо','уран','кобальт','рубин','сапфир','оникс',
  'Артём','Данил','Никита','Алина','Егор','София','Кирилл','Тимур','Лера','Марк'
];
const _FF_EN_NAMES = [
  'kairo','nyx.tg','vortex','zenx','velvet','zephyr','kyoto.dev','voidwalker','lumix','drifter',
  'solaris','noxis','phantom.x','astra','kael','soren','cypher','koda','nexon','oryx',
  'talon','aether','pulse','spectra','maverick','cobalt','onyx','kronos','prism','flare',
  'mirage.gg','glitch','vertex','horizon','apex','rogue','shift','nimbus','cipher','vibe.tg',
  'echo','orbit','lumen','frost','ember','ashx','ryzen','axel','jinx','raven',
  'kestrel','halcyon','stray','valkyrie','monarch','velox','obsidian','quartz','nyxie','kuro',
  'shoto','renji','akai','haru','sora','yuto','kenji','zane','cruz','finn',
  'levi','kian','strix','kaizen','sable','valen','draco','verge','polar','arctic',
  'drift.io','zero.day','hyperion','astral.tg','nightowl','silverfox','blizz','skye','flux','nova',
  'milo','theo','chloe','nora','freya','sienna','luka','nico'
];
function _pickFakeWinItem(){
  const cfg = (S.settings && S.settings.fakeFeed) || {};
  const ruPct = Math.max(0, Math.min(100, Number(cfg.ruPct ?? 60)));
  const useRu = (Math.random() * 100) < ruPct;
  const pool = useRu ? _FF_RU_NAMES : _FF_EN_NAMES;
  if (!Array.isArray(S._ffRecentNicks)) S._ffRecentNicks = [];
  const histCap = Math.min(75, Math.floor((_FF_RU_NAMES.length + _FF_EN_NAMES.length) * 0.48));
  let avail = pool.filter(n => !S._ffRecentNicks.includes(n));
  if (!avail.length){
    const altPool = useRu ? _FF_EN_NAMES : _FF_RU_NAMES;
    avail = altPool.filter(n => !S._ffRecentNicks.includes(n));
    if (!avail.length){
      S._ffRecentNicks = S._ffRecentNicks.slice(-15);
      avail = pool.filter(n => !S._ffRecentNicks.includes(n));
    }
  }
  const srcList = avail.length ? avail : pool;
  const nick = srcList[Math.floor(Math.random() * srcList.length)];
  S._ffRecentNicks.push(nick);
  if (S._ffRecentNicks.length > histCap) S._ffRecentNicks.splice(0, S._ffRecentNicks.length - histCap);
  const gMin = Math.max(1, Number(cfg.minStars ?? 100));
  const gMax = Math.max(gMin, Number(cfg.maxStars ?? 200));
  const tiers = Array.isArray(cfg.tiers) && cfg.tiers.length ? cfg.tiers : [{min:100,max:150,pct:98},{min:150,max:190,pct:1},{min:190,max:200,pct:1}];
  const totW = tiers.reduce((a,t)=>a+Math.max(0, Number(t.pct||0)), 0);
  let chosen = tiers[0];
  if (totW > 0){
    let r = Math.random() * totW;
    for (const t of tiers){
      r -= Math.max(0, Number(t.pct||0));
      if (r <= 0){ chosen = t; break; }
    }
  }
  const lo = Math.max(gMin, Number(chosen.min ?? gMin));
  const hi = Math.max(lo, Math.min(gMax, Number(chosen.max ?? gMax)));
  const target = floorQuarter(lo + Math.random() * Math.max(0, hi - lo)) || lo;
  const mkt = (S.settings && S.settings.giftMarketStars) || {};
  const gifts = (GIFT_PRESETS || []).map(g=>({ slug:g.slug, title:g.title, rarity:g.rarity||'RARE', stars:Number(mkt[g.slug] || g.stars || 15) }));
  let cand = gifts.filter(g=>g.stars >= lo * 0.7 && g.stars <= hi * 1.35);
  if (!cand.length) cand = gifts;
  const g = cand[Math.floor(Math.random() * cand.length)] || { slug:'stars_pack', title:'Подарок', rarity:'RARE', stars:target };
  const val = (g.stars >= lo && g.stars <= hi) ? floorQuarter(g.stars) : target;
  return { id: Math.random().toString(36).slice(2,9), nick, giftTitle: g.title, imageUrl: '/api/gift-art/' + g.slug, rarity: g.rarity, stars: val };
}
function _renderFakeFeedCardHtml(it){
  return `<div class="live-feed-card rar-${esc(it.rarity||'RARE')}">
    <img src="${blobUrl(it.imageUrl)}" style="width:34px;height:34px;border-radius:9px;object-fit:cover;flex-shrink:0" alt=""/>
    <div class="col" style="gap:1px;min-width:0">
      <div style="font-size:11.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(it.nick)}</div>
      <div class="muted" style="font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(it.giftTitle)}</div>
      <div class="row" style="gap:3px;font-size:11px;font-weight:900;color:var(--gold2)">${ic('star',10,'#FFD54F')}${fmtStars(it.stars)}</div>
    </div>
  </div>`;
}
function catchUpFakeFeed(){
  const cfg = (S.settings && S.settings.fakeFeed) || {};
  if (cfg.enabled === false) return;
  const sec = Math.max(2, Math.min(30, Number(cfg.intervalSec ?? 4)));
  const now = Date.now();
  if (!Array.isArray(S._fakeFeedItems) || !S._fakeFeedItems.length){
    S._fakeFeedItems = Array.from({length:6}, ()=>_pickFakeWinItem());
    S._ffLastTickAt = now;
    return;
  }
  if (!S._ffLastTickAt){ S._ffLastTickAt = now; return; }
  const missed = Math.floor((now - S._ffLastTickAt) / (sec * 1000));
  if (missed <= 0) return;
  const steps = Math.min(12, missed);
  const added = [];
  for (let i=0; i<steps; i++){
    const it = _pickFakeWinItem();
    added.push(it);
    S._fakeFeedItems = [it, ...(S._fakeFeedItems || [])].slice(0, 12);
  }
  S._ffLastTickAt = now;
  const tr = document.getElementById('fakeFeedTrack');
  if (tr && added.length){
    for (let i=0; i<added.length; i++){
      const wrap = document.createElement('div');
      wrap.innerHTML = _renderFakeFeedCardHtml(added[i]);
      const card = wrap.firstElementChild;
      if (card) tr.prepend(card);
    }
    while (tr.children.length > 12) tr.removeChild(tr.lastElementChild);
  }
}
function ensureFakeFeedTimer(){
  const cfg = (S.settings && S.settings.fakeFeed) || {};
  if (cfg.enabled === false){
    if (S._ffTimer){ clearInterval(S._ffTimer); S._ffTimer = null; }
    return;
  }
  if (!Array.isArray(S._fakeFeedItems) || !S._fakeFeedItems.length){
    S._fakeFeedItems = Array.from({length:6}, ()=>_pickFakeWinItem());
    S._ffLastTickAt = Date.now();
  }
  const sec = Math.max(2, Math.min(30, Number(cfg.intervalSec ?? 4)));
  if (S._ffTimer && S._ffIntervalSec === sec) return;
  if (S._ffTimer) clearInterval(S._ffTimer);
  S._ffIntervalSec = sec;
  S._ffTimer = setInterval(()=>{
    const item = _pickFakeWinItem();
    S._fakeFeedItems = [item, ...(S._fakeFeedItems || [])].slice(0, 12);
    S._ffLastTickAt = Date.now();
    const tr = document.getElementById('fakeFeedTrack');
    if (!tr) return;
    const wrap = document.createElement('div');
    wrap.innerHTML = _renderFakeFeedCardHtml(item);
    const card = wrap.firstElementChild;
    if (card){
      tr.prepend(card);
      while (tr.children.length > 12) tr.removeChild(tr.lastElementChild);
    }
  }, sec * 1000);
}
function renderFakeFeedStripHtml(){
  const cfg = (S.settings && S.settings.fakeFeed) || {};
  if (cfg.enabled === false) return '';
  ensureFakeFeedTimer();
  catchUpFakeFeed();
  const list = S._fakeFeedItems || [];
  return `<div class="live-feed-strip col" style="gap:5px">
    <div class="between" style="font-size:11px"><span class="row" style="gap:5px;font-weight:800;color:#00E676"><span style="width:7px;height:7px;border-radius:50%;background:#00E676;display:inline-block"></span><span>Последние выигрыши</span></span><span class="muted" style="font-size:10.5px">Live</span></div>
    <div id="fakeFeedTrack" class="live-feed-track">${list.map(_renderFakeFeedCardHtml).join('')}</div>
  </div>`;
}

function renderCasesScreen(stage){
  if (S.activeCaseId){ return renderCaseDetailView(stage); }
  const heldCount = (S.inventory||[]).filter(x=>x.status==='HELD').length;
  const sm = getPageSurroundMeta('cases');
  const gridHtml = `<div class="cases-grid" style="grid-template-columns:repeat(${sm.cols},minmax(0,1fr));gap:${sm.gap}px">
    ${(S.cases||[]).map(c=>{
      const subTxt = (c.subtitle||'').trim();
      const bCol = c.badgeColor || '#FFC107';
      const bTxt = _badgeTextColor(bCol);
      return `
      <div class="case-card pressable" style="border-color:${esc(c.accentColor||'#2952CC')}44;padding:${sm.compact?'8px':'11px'}" onclick="openCaseDetail(${c.id})">
        ${c.badgeText?`<span class="badge" style="position:absolute;top:10px;right:10px;z-index:2;background:${esc(bCol)};color:${bTxt}">${esc(c.badgeText)}</span>`:''}
        <img class="case-art" loading="lazy" decoding="async" style="${sm.compact?'height:84px':''}" src="${blobUrl(c.imageUrl)}" alt="${esc(c.title)}"/>
        <div style="font-weight:800;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.title)}</div>
        ${subTxt?`<div class="muted" style="font-size:11px">${esc(subTxt)}</div>`:''}
        <div class="between" style="margin-top:auto">
          <span class="row" style="gap:4px;font-weight:900;color:var(--gold2)">${ic('star',14,'#FFD54F')}${fmtStars(c.priceStars)}</span>
          <span class="muted" style="font-size:11px">${(c.prizes||[]).length} дропов</span>
        </div>
      </div>`;
    }).join('')}
  </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('cases')}
    ${renderFakeFeedStripHtml()}
    <div class="between" style="gap:6px;flex-wrap:wrap">
      <div class="h2">Кейсы</div>
      <div class="row" style="gap:6px">
        <button class="btn btn-ghost btn-sm" onclick="openGiftsCatalogModal()">${ic('gift',14,'#4D7CFF')}<span>Подарки (${(GIFT_PRESETS||[]).length})</span></button>
        <button class="btn btn-cyan btn-sm" onclick="openInventoryModal()">${ic('wallet',14,'#EEF4FF')}<span>Инвентарь (${heldCount})</span></button>
      </div>
    </div>
    ${renderAdZone('cases','TOP')}
    ${renderAdZone('cases','AFTER_HEADER')}
    ${renderAdAwareBody('cases', gridHtml)}
    ${renderAdZone('cases','BETWEEN')}
    ${renderAdZone('cases','BOTTOM')}
  </div>`;
}

function openCaseDetail(cid){
  S.activeCaseId = cid;
  S.caseQty = 1;
  S.caseSpinResult = null;
  S.caseOpening = false;
  S.islandCollapsed = false;
  S.islandExpandedAtScroll = -1;
  const c = (S.cases||[]).find(x=>x.id===cid);
  if (c) prefetchCaseImages(c);
  render();
}

function renderCaseDetailView(stage){
  const c = (S.cases||[]).find(x=>x.id===S.activeCaseId);
  if (!c){ S.activeCaseId = 0; return renderCasesScreen(stage); }
  const totalCost = roundStars(c.priceStars * S.caseQty);
  const sm = getPageSurroundMeta('case_detail');
  const heldCount = (S.inventory||[]).filter(x=>x.status==='HELD').length;
  const subTxt = (c.subtitle||'').trim();
  const mainBlock = `<div class="gcard col" style="gap:10px;border-color:${esc(c.accentColor||'#2952CC')}55">
      <div class="row" style="gap:12px">
        <img loading="lazy" decoding="async" src="${blobUrl(c.imageUrl)}" style="width:74px;height:74px;border-radius:16px;object-fit:cover" alt="case"/>
        <div class="col" style="gap:3px;flex:1">
          <div class="h2">${esc(c.title)}</div>
          ${subTxt?`<div class="muted">${esc(subTxt)}</div>`:''}
          <div class="row" style="gap:4px;color:var(--gold2);font-weight:900">${ic('star',15,'#FFD54F')}<span>${fmtStars(c.priceStars)} за 1 открытие</span></div>
        </div>
      </div>

      <div class="col" style="gap:6px">
        <div class="muted">Количество открытий:</div>
        <div class="row" style="gap:6px">
          ${[1,2,3,4,5,6].map(n=>`<button class="chip ${S.caseQty===n?'active':''}" style="flex:1;justify-content:center" ${S.caseOpening?'disabled':''} onclick="S.caseQty=${n};render()">${n}x</button>`).join('')}
        </div>
      </div>

      <button class="btn btn-gold" ${S.caseOpening?'disabled':''} onclick="spinSelectedCase()">
        ${ic('gift',17,'#110D00')}
        <span>${S.caseOpening?'Открытие...':`Открыть ${S.caseQty}x за ${fmtStars(totalCost)} зв.`}</span>
      </button>
    </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('case_detail')}
    ${renderAdZone('case_detail','TOP')}
    <div class="between">
      <button class="btn btn-ghost btn-sm" onclick="S.activeCaseId=0;S.caseSpinResult=null;render()">${ic('arrowL',15)}<span>Все кейсы</span></button>
      <button class="btn btn-cyan btn-sm" onclick="openInventoryModal()">${ic('wallet',14,'#EEF4FF')}<span>Вывод / Инвентарь (${heldCount})</span></button>
    </div>
    ${renderAdZone('case_detail','AFTER_HEADER')}
    ${renderAdAwareBody('case_detail', mainBlock)}
    ${renderAdZone('case_detail','BETWEEN')}

    <div class="gcard col" style="gap:8px">
      <b>Содержимое кейса (${(c.prizes||[]).length})</b>
      <div style="display:grid;grid-template-columns:repeat(${sm.cols},minmax(0,1fr));gap:8px">
        ${(c.prizes||[]).map(p=>`
          <div class="gcard rar-${esc(p.rarity)}" style="padding:9px;display:flex;align-items:center;gap:8px">
            <img loading="lazy" decoding="async" src="${blobUrl(p.imageUrl)}" style="width:42px;height:42px;border-radius:10px;object-fit:cover;flex-shrink:0" alt="p"/>
            <div class="col" style="gap:2px;min-width:0">
              <div style="font-size:12px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.title)}</div>
              <div class="row" style="gap:3px;font-size:11px;color:var(--gold2)">${ic('star',11,'#FFD54F')}${fmtStars(p.starsValue)}</div>
            </div>
          </div>
        `).join('')}
      </div>
    </div>

    <div class="gcard col" style="gap:8px">
      <div class="between"><b class="row" style="gap:6px">${ic('history',15,'#4D7CFF')}<span>История открытий этого кейса</span></b></div>
      ${renderCaseOpeningsHistoryHtml(12, c.id)}
    </div>
    ${renderAdZone('case_detail','BOTTOM')}
  </div>`;
}
function roundStars(v){ return floorQuarter(v); }
function _stopPreSpin(){
  if (S._preSpinRaf){
    cancelAnimationFrame(S._preSpinRaf);
    S._preSpinRaf = 0;
  }
  if (S._glideRaf){
    cancelAnimationFrame(S._glideRaf);
    S._glideRaf = 0;
  }
}
function closeCaseTheater(){
  if (S.caseOpening) return;
  _stopPreSpin();
  const ov = document.getElementById('caseOpenOverlay');
  if (ov) ov.remove();
  syncTgBackButton();
  render();
}
function _buildPlaceholderReelItems(prizes){
  const pool = (prizes && prizes.length) ? prizes : [{ title:'Звёзды', rarity:'COMMON', imageUrl:'' }];
  const out = [];
  for (let i=0;i<20;i++) out.push(pool[(i * 7 + Math.floor(Math.random()*pool.length)) % pool.length]);
  return out;
}
async function spinSelectedCase(){
  if (S.caseOpening) return;
  const c = (S.cases||[]).find(x=>x.id===S.activeCaseId);
  if (!c) return;
  unlockAudio();
  prefetchCaseImages(c);
  const qty = Math.max(1, Math.min(6, Number(S.caseQty)||1));
  S.caseOpening = true;
  S.caseSpinResult = null;
  _stopPreSpin();
  const or = document.getElementById('overlayRoot');
  const dummyReels = Array.from({length:qty}, ()=>_buildPlaceholderReelItems(c.prizes));
  const loopReels = dummyReels.map(items => items.concat(items));
  or.innerHTML = `<div class="case-theater" id="caseOpenOverlay">
    <div class="between" style="margin-bottom:12px">
      <div class="row" style="gap:8px">${ic('gift',20,'#4D7CFF')}<b>${esc(c.title)} (${qty}x)</b></div>
      <span id="theaterBalancePill" class="badge b-gold">${fmtStars(S.user.stars)} зв.</span>
    </div>
    <div id="theaterReels" class="col" style="gap:8px;flex:1;justify-content:center">
      ${loopReels.map((items, idx)=>`
        <div class="roulette-reel" id="thReel_${idx}">
          <div class="roulette-track" id="thTrack_${idx}" style="transform:translate3d(0,0,0)">
            ${items.map(it=>`<div class="reel-item rar-${esc(it.rarity||'COMMON')}">
              ${it.imageUrl?`<img src="${blobUrl(it.imageUrl)}" alt="it"/>`:ic('star',24,'#FFD54F')}
              <div style="font-size:10px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:68px">${esc(it.title)}</div>
            </div>`).join('')}
          </div>
        </div>
      `).join('')}
    </div>
    <div id="theaterFooter" style="margin-top:12px;text-align:center" class="muted">Крутим барабан...</div>
  </div>`;
  syncTgBackButton();

  // Seamless infinite GPU pre-spin loop while API is in flight (with synced item crossing ticks)
  const itemW = 82;
  const loopWidth = (dummyReels[0]?.length || 20) * itemW;
  const trackEls = loopReels.map((_, idx)=>document.getElementById(`thTrack_${idx}`));
  const preSpinOffsets = loopReels.map((_, idx)=>(idx * 96) % loopWidth);
  let lastPreTickIdx = Math.floor(preSpinOffsets[0] / itemW);
  let lastTs = performance.now();
  const tickPreSpin = (now)=>{
    if (!S.caseOpening || !document.getElementById('caseOpenOverlay')){
      S._preSpinRaf = 0;
      return;
    }
    const dt = Math.min(0.05, Math.max(0, (now - lastTs) / 1000));
    lastTs = now;
    for (let i=0; i<trackEls.length; i++){
      const tr = trackEls[i];
      if (!tr) continue;
      preSpinOffsets[i] = (preSpinOffsets[i] + (880 + i * 45) * dt) % loopWidth;
      tr.style.transform = `translate3d(${-preSpinOffsets[i].toFixed(1)}px,0,0)`;
    }
    const curPreIdx = Math.floor(preSpinOffsets[0] / itemW);
    if (curPreIdx !== lastPreTickIdx){
      lastPreTickIdx = curPreIdx;
      playReelTickSound(1.12, 0.042);
    }
    S._preSpinRaf = requestAnimationFrame(tickPreSpin);
  };
  S._preSpinRaf = requestAnimationFrame(tickPreSpin);

  try{
    const r = await api(`/api/cases/${c.id}/open`, { method:'POST', body:JSON.stringify({ qty }) });
    _stopPreSpin();
    S.user = r.user;
    S.caseSpinResult = { caseId: c.id, drops: r.drops || [], reels: r.reels || [], done: false };
    syncTopGreetingBanner();
    const pb = document.getElementById('theaterBalancePill');
    if (pb) pb.textContent = `${fmtStars(S.user.stars)} зв.`;

    // Replace reels with server outcome reels & glide via smooth rAF easing with synced item ticks
    const host = document.getElementById('theaterReels');
    const glideCfg = [];
    if (host){
      host.innerHTML = (r.reels||[]).map((rl, idx)=>`
        <div class="roulette-reel" id="thReel_${idx}">
          <div class="roulette-track" id="thTrack_${idx}" style="transform:translate3d(0,0,0)">
            ${rl.items.map(it=>`<div class="reel-item rar-${esc(it.rarity||'COMMON')}">
              <img src="${blobUrl(it.imageUrl)}" alt="it"/>
              <div style="font-size:10px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:68px">${esc(it.title)}</div>
            </div>`).join('')}
          </div>
        </div>
      `).join('');
      (r.reels||[]).forEach((rl, idx)=>{
        const reelEl = document.getElementById(`thReel_${idx}`);
        const trackEl = document.getElementById(`thTrack_${idx}`);
        if (!reelEl || !trackEl) return;
        const centerOff = (reelEl.clientWidth || 300) / 2 - 38;
        const startOffset = -Math.max(0, (rl.winIndex - 14) * itemW);
        const jitter = (Math.random() - 0.5) * 18;
        const targetX = -(rl.winIndex * itemW - centerOff + jitter);
        const dur = 1650 + idx * 140;
        trackEl.style.transition = 'none';
        trackEl.style.transform = `translate3d(${startOffset}px,0,0)`;
        glideCfg.push({ idx, trackEl, startOffset, targetX, centerOff, dur, winIndex: Number(rl.winIndex || 0) });
      });
    }
    const maxDur = glideCfg.reduce((mx, g)=>Math.max(mx, g.dur), 1650);
    const glideStart = performance.now();
    let lastGlideTickCell = glideCfg[0] ? Math.floor((glideCfg[0].centerOff - glideCfg[0].startOffset + 38) / itemW) : -1;
    const finishSpin = ()=>{
      S._glideRaf = 0;
      S.caseOpening = false;
      if (S.caseSpinResult) S.caseSpinResult.done = true;
      (r.drops||[]).forEach(d=>{
        if (d.inventoryId && d.prize){
          const exists = (S.inventory||[]).some(x=>x.id===d.inventoryId);
          if (!exists){
            S.inventory.unshift({
              id: d.inventoryId, prizeId: d.prize.id, title: d.prize.title,
              prizeType: d.prize.prizeType, rarity: d.prize.rarity,
              starsValue: d.prize.starsValue, imageUrl: d.prize.imageUrl, status: d.status || 'HELD'
            });
          }
        }
      });
      saveUserCache();
      renderTheaterDropOffer(S.caseSpinResult, c);
      syncTopGreetingBanner();
      api('/api/inventory').then(ir=>{ if(ir && Array.isArray(ir.items)){ S.inventory=ir.items; saveUserCache(); } }).catch(()=>{});
      api('/api/cases/openings/my').then(or=>{ if(or && Array.isArray(or.openings)){ S.caseOpenings=or.openings; saveUserCache(); } }).catch(()=>{});
    };
    const tickGlide = (now)=>{
      if (!document.getElementById('caseOpenOverlay')){
        S._glideRaf = 0;
        return;
      }
      const elapsed = now - glideStart;
      let anyRunning = false;
      for (let i=0; i<glideCfg.length; i++){
        const g = glideCfg[i];
        const rawT = Math.min(1, Math.max(0, elapsed / g.dur));
        if (rawT < 1) anyRunning = true;
        const ease = 1 - Math.pow(1 - rawT, 3.7);
        const curX = g.startOffset + (g.targetX - g.startOffset) * ease;
        g.trackEl.style.transform = `translate3d(${curX.toFixed(1)}px,0,0)`;
        if (i === 0){
          const cellAtCenter = Math.floor((g.centerOff - curX + 38) / itemW);
          if (cellAtCenter !== lastGlideTickCell){
            lastGlideTickCell = cellAtCenter;
            const pitch = Math.max(0.82, 1.18 - rawT * 0.34);
            playReelTickSound(pitch, 0.056);
            if (rawT > 0.62){
              try{ if (tgApp && tgApp.HapticFeedback) tgApp.HapticFeedback.selectionChanged(); }catch(_){}
            }
          }
        }
      }
      if (anyRunning){
        S._glideRaf = requestAnimationFrame(tickGlide);
      } else {
        setTimeout(finishSpin, 110);
      }
    };
    S._glideRaf = requestAnimationFrame(tickGlide);
  }catch(e){
    _stopPreSpin();
    S.caseOpening = false;
    const ov = document.getElementById('caseOpenOverlay');
    if (ov) ov.remove();
    syncTgBackButton();
    toast(e.message, 'err');
    render();
  }
}

function renderTheaterDropOffer(res, c){
  const ov = document.getElementById('caseOpenOverlay');
  if (!ov || !res) return;
  const drops = res.drops || [];
  const sellable = drops.filter(d=>d.inventoryId && (d.status||'HELD')==='HELD');
  const sellIds = sellable.map(d=>d.inventoryId);
  const totalSell = roundStars(sellable.reduce((a,d)=>a+Number(d.prize?.starsValue||0), 0));
  const totalValue = roundStars(drops.reduce((a,d)=>a+Number(d.prize?.starsValue||0), 0));
  const spent = roundStars((c ? c.priceStars : 0) * drops.length);
  const hasHigh = drops.some(d=>['RARE','EPIC','LEGENDARY','MYTHIC'].includes(d.prize?.rarity) || d.prize?.prizeType==='NFT_GIFT');
  if (!res._celebrated && (hasHigh || totalValue >= spent)){
    res._celebrated = true;
    triggerWinCelebration(drops.length===1 ? drops[0].prize.title : `Выпало ${drops.length} дропов!`, `Ценность: ${fmtStars(totalValue)} зв.`, hasHigh ? 1.35 : 1);
  }

  const minNft = Number((S.settings && S.settings.minWithdrawNftStars) || 300);
  ov.innerHTML = `<div class="between" style="margin-bottom:10px">
      <div class="row" style="gap:8px">${ic('sparkles',20,'#00E676')}<b>Ваш выигрыш (${drops.length})</b></div>
      <button class="icon-circle" onclick="closeCaseTheater()">${ic('close',16)}</button>
    </div>
    <div class="col drop-offer-card" style="gap:9px;flex:1;overflow-y:auto;padding-bottom:10px">
      ${drops.map((d, di)=>{
        const isHeld = d.inventoryId && (d.status||'HELD')==='HELD';
        const isSold = d.status==='SOLD';
        const canWdNft = isHeld && d.prize.prizeType==='NFT_GIFT' && Number(d.prize.starsValue||0) >= minNft;
        return `<div class="gcard between rar-${esc(d.prize.rarity||'COMMON')}" style="padding:11px;gap:8px">
          <div class="row" style="gap:10px;min-width:0;flex:1">
            <img src="${blobUrl(d.prize.imageUrl)}" style="width:52px;height:52px;border-radius:12px;object-fit:cover;flex-shrink:0" alt="drop"/>
            <div style="min-width:0">
              <div style="font-weight:900;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(d.prize.title)}</div>
              <div class="muted" style="font-size:11.5px">${esc(RARITY_RU[d.prize.rarity]||d.prize.rarity)} • ${fmtStars(d.prize.starsValue)} зв.</div>
            </div>
          </div>
          <div class="row" style="gap:6px;flex-shrink:0">
            ${isHeld ? `<button class="btn btn-gold btn-sm" onclick="sellOneInv(${d.inventoryId}, ${di})">Продать</button>` : ''}
            ${canWdNft ? `<button class="btn btn-cyan btn-sm" onclick="closeCaseTheater();openWithdrawNftSheet(${d.inventoryId},'${esc(d.prize.title)}')">Вывести NFT</button>` : ''}
            ${!d.inventoryId ? `<span class="badge b-prem">Начислено</span>` : (isSold ? `<span class="badge b-mod">Продано</span>` : '')}
          </div>
        </div>`;
      }).join('')}
    </div>
    <div class="col" style="gap:8px;padding-top:10px;border-top:1px solid var(--border)">
      ${sellIds.length ? `<button class="btn btn-gold" onclick="sellDropsBulk([${sellIds.join(',')}], true)">${ic('star',16,'#110D00')}<span>Продать всё за ${fmtStars(totalSell)} зв.</span></button>` : ''}
      <div class="row" style="gap:8px">
        <button class="btn btn-ghost" style="flex:1" onclick="closeCaseTheater();toast('Подарки сохранены в инвентарь!')">Оставить себе</button>
        ${c ? `<button class="btn btn-cyan" style="flex:1" onclick="spinSelectedCase()">${ic('refresh',15,'#EEF4FF')}<span>Открыть ещё ${S.caseQty}x</span></button>` : ''}
      </div>
    </div>`;
}

async function sellOneInv(invId, theaterIdx=-1){
  try{
    const r = await api(`/api/inventory/${invId}/sell`, { method:'POST' });
    S.user = r.user;
    S.inventory = (S.inventory||[]).map(x=>x.id===invId ? Object.assign({},x,{status:'SOLD'}) : x);
    if (S.caseSpinResult && S.caseSpinResult.drops){
      S.caseSpinResult.drops.forEach(d=>{ if(d.inventoryId===invId) d.status='SOLD'; });
    }
    saveUserCache();
    toast(`+${fmtStars(r.credited)} зв. зачислено!`, 'gold');
    syncTopGreetingBanner();
    const ov = document.getElementById('caseOpenOverlay');
    if (ov && S.caseSpinResult){
      const c = (S.cases||[]).find(x=>x.id===S.caseSpinResult.caseId);
      renderTheaterDropOffer(S.caseSpinResult, c);
    } else if (document.getElementById('invModalSheet')){
      openInventoryModal();
    } else {
      render();
    }
    refreshInventorySilently();
  }catch(e){ toast(e.message,'err'); }
}
async function sellDropsBulk(ids, fromTheater=false){
  try{
    const r = await api('/api/inventory/sell-all', { method:'POST', body:JSON.stringify({ inventoryIds: ids }) });
    S.user = r.user;
    const idSet = ids ? new Set(ids) : null;
    S.inventory = (S.inventory||[]).map(x=>(x.status==='HELD' && (!idSet || idSet.has(x.id))) ? Object.assign({},x,{status:'SOLD'}) : x);
    if (S.caseSpinResult && S.caseSpinResult.drops){
      S.caseSpinResult.drops.forEach(d=>{ if(d.inventoryId && (!idSet || idSet.has(d.inventoryId))) d.status='SOLD'; });
    }
    saveUserCache();
    toast(`Продано ${r.soldCount} предм. на +${fmtStars(r.credited)} зв.`, 'gold');
    syncTopGreetingBanner();
    const ov = document.getElementById('caseOpenOverlay');
    if (fromTheater && ov && S.caseSpinResult){
      const c = (S.cases||[]).find(x=>x.id===S.caseSpinResult.caseId);
      renderTheaterDropOffer(S.caseSpinResult, c);
    } else if (document.getElementById('invModalSheet')){
      openInventoryModal();
    } else {
      render();
    }
    refreshInventorySilently();
  }catch(e){ toast(e.message,'err'); }
}

function _renderInvHeldHtml(held){
  if (!held.length) return `<div class="muted">${S._invLoading ? 'Синхронизация инвентаря...' : 'Инвентарь пуст — откройте кейс!'}</div>`;
  const st = S.settings || {};
  const minNft = Number(st.minWithdrawNftStars || 300);
  const nftOn = !st.wdNftDisabledTg;
  const regOn = !st.wdRegGiftDisabledTg;
  const nowMs = Date.now();
  return held.map(it=>{
    const isNft = it.prizeType === 'NFT_GIFT';
    const lockRem = floorQuarter(it.lockedStars || 0);
    const holdUntil = Number(it.unlockAtMs || 0);
    const isHeld12h = holdUntil > nowMs;
    const methodOk = isNft ? (nftOn && Number(it.starsValue || 0) >= minNft) : regOn;
    const subTxt = isNft
      ? (nftOn ? (Number(it.starsValue||0)>=minNft ? 'NFT-подарок' : `NFT (от ${minNft} зв.)`) : 'Вывод NFT отключён')
      : (regOn ? 'Обычный подарок' : 'Вывод подарков отключён');
    let wdBtn = '';
    if (!methodOk){
      if (isNft && nftOn){
        wdBtn = `<button class="btn btn-ghost btn-sm" style="opacity:.72" onclick="toast('Вывод NFT доступен от ${minNft} зв. Подарок можно продать за зв.','err')">От ${minNft} зв.</button>`;
      } else {
        const msg = isNft ? 'Вывод NFT-подарков временно недоступен' : 'Вывод обычных подарков временно недоступен';
        wdBtn = `<button class="btn btn-ghost btn-sm" style="border:1px solid rgba(239,68,68,.45);color:#FCA5A5" onclick="toast('${msg}','err')">Недоступно</button>`;
      }
    } else if (lockRem > 0){
      wdBtn = `<button class="btn btn-ghost btn-sm" style="border:1px solid rgba(255,193,7,.45);color:#FFD54F" onclick="toast('Сначала отыграйте ${fmtStars(lockRem)} зв. в играх или продайте подарок','err')">Отыграть</button>`;
    } else if (isHeld12h){
      wdBtn = `<button class="btn btn-ghost btn-sm" style="border:1px solid rgba(77,124,255,.5);color:#A8C2FF" onclick="toast('12ч холд после выигрыша до ${fmtDateTime(holdUntil)}','err')">Холд 12ч</button>`;
    } else {
      wdBtn = `<button class="btn btn-cyan btn-sm" onclick="openWithdrawNftSheet(${it.id})">Вывести</button>`;
    }
    return `
    <div class="between gcard rar-${esc(it.rarity)}" style="padding:9px">
      <div class="row" style="gap:8px;min-width:0">
        <img loading="lazy" decoding="async" src="${blobUrl(it.imageUrl)}" style="width:42px;height:42px;border-radius:10px;object-fit:cover;flex-shrink:0" alt="it"/>
        <div style="min-width:0">
          <div style="font-weight:800;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(it.title)}</div>
          <div class="muted">${subTxt} • ${fmtStars(it.starsValue)} зв.</div>
          ${(lockRem>0 || isHeld12h) ? `<div class="wrap" style="gap:4px;margin-top:3px">
            ${lockRem>0 ? `<span class="badge b-gold">Отыграть: ${fmtStars(lockRem)} зв.</span>` : ''}
            ${isHeld12h ? `<span class="badge b-cyan">До ${fmtDateTime(holdUntil)}</span>` : ''}
          </div>` : ''}
        </div>
      </div>
      <div class="row" style="gap:5px;flex-shrink:0">
        <button class="btn btn-gold btn-sm" onclick="sellOneInv(${it.id})">${fmtStars(it.starsValue)}</button>
        ${wdBtn}
      </div>
    </div>`;
  }).join('');
}
function _renderWdHistHtml(){
  const list = S.withdrawals || [];
  if (!list.length) return `<div class="muted">Заявок пока нет</div>`;
  return list.map(w=>{
    const kLbl = ruStatus(w.kind === 'GRAM' ? 'TON' : w.kind);
    return `
    <div class="between" style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,.14);gap:8px">
      <div style="min-width:0">
        <div style="font-weight:700;font-size:12.5px">${esc(w.giftTitle || (w.kind==='TON'||w.kind==='GRAM' ? `${fmtDec(w.gramEquiv||0, 4)} TON / ${fmtStars(w.starsAmount)} зв.` : `${fmtStars(w.starsAmount)} зв. (${kLbl})`))}</div>
        <div class="muted">${fmtDateTime(w.createdAt)} • ${esc(w.targetAddress)} ${w.adminNote?'• '+esc(w.adminNote):''}</div>
      </div>
      <span class="badge ${w.status==='APPROVED'?'b-mod':(w.status==='REJECTED'?'b-admin':'b-gold')}">${esc(ruStatus(w.status))}</span>
    </div>`;
  }).join('');
}
function openInventoryModal(){
  const u = S.user || {};
  const held = (S.inventory||[]).filter(x=>x.status==='HELD');
  const st = S.settings || {};
  const spr = Math.max(0.0001, Number(st.starsPerRub || 0.98));
  const tonRate = Math.max(1, Number(st.tonRubRate || 63.5));
  const minW = Math.max(0.25, floorQuarter(st.minWithdrawStars ?? 100) || 100);
  const minTon = Math.max(0.00001, Number(st.minWithdrawTon ?? 0.8));
  const minTonStars = floorQuarter(Math.ceil(minTon * tonRate * spr * 4) / 4) || 0.25;
  const minNft = Number(st.minWithdrawNftStars || 300);
  const starsWdOn = !st.wdStarsDisabledTg;
  const tonWdOn = !st.wdTonDisabledTg;
  const regWdOn = !st.wdRegGiftDisabledTg;
  const nftWdOn = !st.wdNftDisabledTg;
  const regReady = held.filter(x=>x.prizeType==='REGULAR_GIFT');
  const nftReady = held.filter(x=>x.prizeType==='NFT_GIFT' && Number(x.starsValue||0) >= minNft);
  const nftSum = floorQuarter(nftReady.reduce((a,x)=>a+Number(x.starsValue||0), 0));
  const invSum = floorQuarter(held.reduce((a,x)=>a+Number(x.starsValue||0), 0));
  const balStars = floorQuarter(u.stars || 0);
  const availStars = floorQuarter(u.availableStars != null ? u.availableStars : balStars);
  const wagerLocked = floorQuarter(u.wagerLockedStars || 0);
  const hold12h = floorQuarter(u.hold12hStars || 0);
  const holdBuckets = Array.isArray(u.holdBuckets) ? u.holdBuckets : [];
  const availRubDisp = availStars / spr;
  const availTon = availRubDisp / tonRate;
  const pendList = (S.withdrawals || []).filter(w=>w.status==='PENDING');
  const totalReadyStars = floorQuarter(availStars + nftSum);
  const linkedTg = u.tgUsername ? ('@' + u.tgUsername) : (u.tgUserId ? ('Telegram ID ' + u.tgUserId) : '');
  const methodsMeta = [
    { key:'STARS', icName:'star', icCol:'#FFD54F', title:'Звёзды Telegram', sub:`От ${fmtStars(minW)} зв. • На привязанный TG`, ok:starsWdOn },
    { key:'TON', icName:'wallet', icCol:'#4D7CFF', title:'TON / GRAM', sub:`От ${fmtDec(minTon, 4)} TON (~${fmtStars(minTonStars)} зв.) • Кошелёк`, ok:tonWdOn },
    { key:'REGULAR_GIFT', icName:'gift', icCol:'#5B87FF', title:'Обычные подарки', sub:`В инвентаре: ${regReady.length} шт.`, ok:regWdOn },
    { key:'NFT_GIFT', icName:'gem', icCol:'#A78BFA', title:'NFT-подарки', sub:`От ${minNft} зв. • Готово: ${nftReady.length} шт.`, ok:nftWdOn },
  ];
  const initMethod = starsWdOn ? 'STARS' : (tonWdOn ? 'TON' : (regWdOn ? 'REGULAR_GIFT' : (nftWdOn ? 'NFT_GIFT' : 'STARS')));

  openModal(`<div class="modal-sheet" id="invModalSheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Вывод / Инвентарь</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      <div class="gcard col" style="gap:6px;border-color:rgba(0,230,118,.42)">
        <div class="between"><b>Доступно к выводу</b><span class="badge b-mod">${fmtStars(totalReadyStars)} зв. экв.</span></div>
        <div class="between"><span class="muted">Отыгранный баланс (без холда)</span><b>${fmtStars(availStars)} зв. (${fmtDec(availRubDisp, 2)} ₽ / ${fmtDec(availTon, 4)} TON)</b></div>
        <div class="between"><span class="muted">Всего на балансе</span><span>${fmtStars(balStars)} зв.</span></div>
        ${wagerLocked > 0 ? `<div class="between"><span style="color:#FDE68A;font-size:12px">Нужно отыграть</span><b style="color:#FFC107">${fmtStars(wagerLocked)} зв.</b></div>` : ''}
        ${hold12h > 0 ? `<div class="col" style="gap:4px;padding:6px 8px;border-radius:10px;background:rgba(16,42,118,.26);border:1px solid rgba(77,124,255,.35)">
          <div class="between"><span style="color:#C7DCFF;font-size:12px">12ч холд после выигрыша</span><b style="color:#8FB2FF">${fmtStars(hold12h)} зв.</b></div>
          ${holdBuckets.length ? `<div class="wrap" style="gap:4px">${holdBuckets.map(b=>`<span class="badge b-cyan">${fmtDateTime(b.unlockAt)}: ${fmtStars(b.stars)} зв.</span>`).join('')}</div>` : ''}
        </div>` : ''}
        <div class="between"><span class="muted">NFT к выводу (от ${minNft} зв.)</span><b>${nftReady.length} шт. (${fmtStars(nftSum)} зв.)</b></div>
        <div class="between"><span class="muted">Весь инвентарь (${held.length} шт.)</span><span>${fmtStars(invSum)} зв.${pendList.length?` • В обработке: ${pendList.length}`:''}</span></div>
      </div>

      <div class="gcard col" style="gap:8px">
        <div class="between">
          <b>Мои подарки (<span id="invHeldCount">${held.length}</span>)</b>
          <button id="invSellAllBtn" class="btn btn-gold btn-sm" style="${held.length?'':'display:none'}" onclick="sellDropsBulk(null)">Продать все</button>
        </div>
        <div id="invListBody" class="col" style="gap:8px">${_renderInvHeldHtml(held)}</div>
      </div>

      <div class="gcard col" style="gap:8px">
        <b>Оформление вывода</b>
        <input type="hidden" id="wdKind" value="${initMethod}"/>
        <div class="field-col">
          ${renderFieldLabel('Способ вывода')}
          <div class="wd-drop-wrap">
            <button type="button" id="wdDropBtn" class="wd-drop-trigger" onclick="window._toggleWdMenu()"></button>
            <div id="wdDropMenu" class="wd-drop-menu">
              ${methodsMeta.map(m=>`<button type="button" class="wd-drop-row" data-mk="${m.key}" onclick="window._selectWdMethod('${m.key}')">
                ${ic(m.icName, 18, m.icCol)}
                <div class="col" style="gap:1px;min-width:0">
                  <b style="font-size:13px">${m.title}</b>
                  <span class="muted" style="font-size:11px">${m.sub}</span>
                </div>
                <span class="badge ${m.ok?'b-green':'b-red'}">${m.ok?'Доступен':'Откл.'}</span>
              </button>`).join('')}
            </div>
          </div>
        </div>
        <div id="wdDisabledNotice" class="gcard" style="display:none;padding:10px;border-color:rgba(239,68,68,.48);background:rgba(239,68,68,.09);color:#FCA5A5"></div>

        <div id="wdGiftPickerBox" class="col" style="display:none;gap:8px"></div>

        <div id="wdManualFields" class="col" style="gap:8px">
          <div id="wdTonAmtWrap" class="field-col" style="display:none">
            ${renderFieldLabel(`Сумма в TON (от ${fmtDec(minTon, 4)} TON)`)}
            <input id="wdTonAmt" type="number" min="0.00001" step="any" class="inp" placeholder="Минимум ${fmtDec(minTon, 4)}" value="${fmtDec(minTon, 4)}" oninput="window._syncWdFromTon()"/>
          </div>
          <div class="field-col">
            ${renderFieldLabel(`Сумма в звёздах (шаг 0.25 • доступно ${fmtStars(availStars)})`)}
            <input id="wdAmt" type="number" min="0.25" step="0.25" class="inp" placeholder="Минимум ${fmtStars(starsWdOn?minW:minTonStars)}" value="${fmtStars(starsWdOn?minW:minTonStars)}" oninput="window._syncWdFromStars()"/>
          </div>
          <div id="wdEquivPreview" class="muted" style="font-size:11.5px"></div>
          <div id="wdTgAutoBox" class="gcard" style="padding:10px;border-color:${linkedTg?'rgba(77,124,255,.5)':'rgba(239,68,68,.45)'}">
            <div class="between">
              <span class="muted">Получатель Telegram (авто):</span>
              <b>${linkedTg ? esc(linkedTg) : 'Не привязан'}</b>
            </div>
            ${!linkedTg ? `<button class="btn btn-cyan btn-sm" style="margin-top:8px;width:100%" onclick="closeModal(true);startTgTwoCodeAuth('LINK')">Привязать Telegram сейчас</button>` : ''}
          </div>
          <div id="wdTonAddrWrap" class="field-col" style="display:none">
            ${renderFieldLabel('Адрес кошелька TON / GRAM')}
            <input id="wdAddr" class="inp" placeholder="UQ... или EQ..."/>
          </div>
          <div class="field-col">
            ${renderFieldLabel('Комментарий (необязательно)')}
            <input id="wdNote" class="inp" placeholder="Примечание к заявке"/>
          </div>
          <button id="wdSubmitBtn" class="btn btn-emerald" onclick="submitManualWithdrawal()">Отправить заявку на вывод</button>
        </div>
      </div>

      <div class="gcard col" style="gap:6px">
        <b>История заявок (${(S.withdrawals||[]).length})</b>
        <div id="wdHistBody" class="col">${_renderWdHistHtml()}</div>
      </div>
    </div>
  </div>`);
  const _updWdPreview = ()=>{
    const prev = document.getElementById('wdEquivPreview');
    if (!prev) return;
    const k = document.getElementById('wdKind')?.value || 'STARS';
    const sv = floorQuarter(document.getElementById('wdAmt')?.value || 0);
    const tv = Math.max(0, Number(document.getElementById('wdTonAmt')?.value || 0));
    if (k === 'TON'){
      const rubV = tv * tonRate;
      prev.textContent = `К списанию: ${fmtStars(sv)} зв. = ${fmtDec(tv, 4)} TON (~${fmtDec(rubV, 2)} ₽)`;
    } else {
      const rubV = sv / spr;
      prev.textContent = `Эквивалент: ${fmtStars(sv)} зв. (~${fmtDec(rubV, 2)} ₽)`;
    }
  };
  window._syncWdFromTon = ()=>{
    const tonInp = document.getElementById('wdTonAmt');
    const amtInp = document.getElementById('wdAmt');
    if (!tonInp || !amtInp) return;
    const tv = Math.max(0, Number(tonInp.value || 0));
    amtInp.value = fmtStars(Math.ceil(tv * tonRate * spr * 4) / 4);
    _updWdPreview();
  };
  window._syncWdFromStars = ()=>{
    const tonInp = document.getElementById('wdTonAmt');
    const amtInp = document.getElementById('wdAmt');
    if (!amtInp) return;
    if (tonInp){
      const sv = Math.max(0, Number(amtInp.value || 0));
      tonInp.value = fmtDec(sv / (tonRate * spr), 4);
    }
    _updWdPreview();
  };
  window._toggleWdMenu = ()=>{
    const btn = document.getElementById('wdDropBtn');
    const menu = document.getElementById('wdDropMenu');
    if (!btn || !menu) return;
    const open = !menu.classList.contains('open');
    menu.classList.toggle('open', open);
    btn.classList.toggle('open', open);
  };
  window._selectWdMethod = (mk)=>{
    const kInp = document.getElementById('wdKind');
    if (kInp) kInp.value = mk;
    const btn = document.getElementById('wdDropBtn');
    const menu = document.getElementById('wdDropMenu');
    if (menu) menu.classList.remove('open');
    if (btn) btn.classList.remove('open');
    window._updWdKindUi();
  };
  window._updWdKindUi = ()=>{
    const k = document.getElementById('wdKind')?.value || 'STARS';
    const meta = methodsMeta.find(m=>m.key===k) || methodsMeta[0];
    const dropBtn = document.getElementById('wdDropBtn');
    if (dropBtn && meta){
      dropBtn.innerHTML = `<div class="row" style="gap:9px;min-width:0">${ic(meta.icName, 18, meta.icCol)}<div class="col" style="gap:1px;min-width:0"><b style="font-size:13px">${meta.title}</b><span class="muted" style="font-size:11px">${meta.sub}</span></div></div>
        <div class="row" style="gap:6px;flex-shrink:0"><span class="badge ${meta.ok?'b-green':'b-red'}">${meta.ok?'Доступен':'Откл.'}</span>${ic('chevD',16)}</div>`;
    }
    document.querySelectorAll('#wdDropMenu .wd-drop-row').forEach(r=>{
      r.classList.toggle('selected', r.getAttribute('data-mk') === k);
    });
    const manualBox = document.getElementById('wdManualFields');
    const giftBox = document.getElementById('wdGiftPickerBox');
    const amtInp = document.getElementById('wdAmt');
    const tonAmtInp = document.getElementById('wdTonAmt');
    const tonAmtWrap = document.getElementById('wdTonAmtWrap');
    const tgBox = document.getElementById('wdTgAutoBox');
    const tonWrap = document.getElementById('wdTonAddrWrap');
    const disBox = document.getElementById('wdDisabledNotice');
    const subBtn = document.getElementById('wdSubmitBtn');
    const isGiftMode = k === 'REGULAR_GIFT' || k === 'NFT_GIFT';
    const isTon = k === 'TON';
    const isOff = k === 'TON' ? !tonWdOn : (k === 'REGULAR_GIFT' ? !regWdOn : (k === 'NFT_GIFT' ? !nftWdOn : !starsWdOn));
    if (disBox){
      disBox.style.display = isOff ? 'block' : 'none';
      const offMap = {
        TON: 'Вывод TON / GRAM временно недоступен — отключён администратором.',
        STARS: 'Вывод Telegram Stars временно недоступен — отключён администратором.',
        REGULAR_GIFT: 'Вывод обычных подарков временно недоступен — отключён администратором.',
        NFT_GIFT: 'Вывод NFT-подарков временно недоступен — отключён администратором.',
      };
      disBox.textContent = offMap[k] || '';
    }
    if (isGiftMode){
      if (manualBox) manualBox.style.display = 'none';
      if (giftBox){
        giftBox.style.display = 'flex';
        const filtered = held.filter(x => x.prizeType === k);
        giftBox.innerHTML = filtered.length ? _renderInvHeldHtml(filtered) : `<div class="muted">В инвентаре нет подарков выбранного типа.</div>`;
      }
      return;
    }
    if (giftBox) giftBox.style.display = 'none';
    if (manualBox) manualBox.style.display = 'flex';
    if (isTon){
      if (tonAmtWrap) tonAmtWrap.style.display = 'flex';
      if (tonAmtInp){
        if (!(Number(tonAmtInp.value) >= minTon)) tonAmtInp.value = fmtDec(minTon, 4);
        window._syncWdFromTon();
      }
      if (tgBox) tgBox.style.display = 'none';
      if (tonWrap) tonWrap.style.display = 'flex';
    } else {
      if (tonAmtWrap) tonAmtWrap.style.display = 'none';
      if (amtInp && Number(amtInp.value) < minW) amtInp.value = fmtStars(minW);
      if (tgBox) tgBox.style.display = 'block';
      if (tonWrap) tonWrap.style.display = 'none';
    }
    _updWdPreview();
    if (subBtn){
      subBtn.disabled = isOff;
      subBtn.textContent = isOff ? 'Вывод временно недоступен' : 'Отправить заявку на вывод';
    }
  };
  window._updWdKindUi();
  refreshInventorySilently();
}
function openWithdrawNftSheet(invId, title='', kind=''){
  const item = (S.inventory||[]).find(x=>Number(x.id)===Number(invId));
  const useTitle = title || (item && item.title) || 'Подарок';
  const useKind = kind || (item && item.prizeType) || 'NFT_GIFT';
  const u = S.user || {};
  const st = S.settings || {};
  const gKind = useKind === 'REGULAR_GIFT' ? 'REGULAR_GIFT' : 'NFT_GIFT';
  const isDisabled = gKind === 'REGULAR_GIFT' ? !!st.wdRegGiftDisabledTg : !!st.wdNftDisabledTg;
  const hdrTxt = gKind === 'REGULAR_GIFT' ? `Вывод подарка: ${esc(useTitle)}` : `Вывод NFT: ${esc(useTitle)}`;
  const linkedTg = u.tgUsername ? ('@' + u.tgUsername) : (u.tgUserId ? ('Telegram ID ' + u.tgUserId) : '');
  openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>${hdrTxt}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:10px">
      ${isDisabled ? `<div class="gcard" style="padding:10px;border-color:rgba(239,68,68,.48);background:rgba(239,68,68,.09);color:#FCA5A5">Этот способ вывода временно недоступен — отключён администратором.</div>` : ''}
      <div class="gcard" style="padding:10px;border-color:${linkedTg?'rgba(77,124,255,.5)':'rgba(239,68,68,.45)'}">
        <div class="between"><span class="muted">Получатель (привязанный Telegram):</span><b>${linkedTg?esc(linkedTg):'Не привязан'}</b></div>
      </div>
      ${isDisabled
        ? `<button class="btn btn-ghost" disabled>Вывод временно недоступен</button>`
        : (!linkedTg
          ? `<div class="muted">Для отправки подарка привяжите Telegram к аккаунту.</div>
             <button class="btn btn-cyan" onclick="closeModal(true);startTgTwoCodeAuth('LINK')">${ic('telegram',16,'#EEF4FF')}<span>Привязать Telegram</span></button>`
          : `<div class="field-col">${renderFieldLabel('Примечание (необязательно)')}<input id="wdNftNote" class="inp" placeholder="Комментарий к выводу"/></div>
             <button class="btn btn-cyan" onclick="submitNftWithdrawal(${invId},'${gKind}')">Вывести на ${esc(linkedTg)}</button>`)}
    </div></div>`);
}
async function submitNftWithdrawal(invId, kind='NFT_GIFT'){
  try{
    const noteEl = document.getElementById('wdNftNote');
    const r = await api('/api/withdrawals/create', { method:'POST', body:JSON.stringify({ kind: kind||'NFT_GIFT', inventoryId:invId, note: noteEl ? noteEl.value : '' }) });
    S.user = r.user; toast(r.autoExecuted ? 'Подарок отправлен автоматически!' : 'Заявка на вывод подарка создана!');
    S.inventory = (S.inventory||[]).map(x=>x.id===invId ? Object.assign({},x,{status: r.autoExecuted ? 'WITHDRAWN' : 'WITHDRAW_PENDING'}) : x);
    saveUserCache();
    closeModal(); render();
    refreshInventorySilently();
  }catch(e){ toast(e.message,'err'); }
}
async function submitManualWithdrawal(){
  try{
    const kind = document.getElementById('wdKind').value;
    const targetAddress = kind === 'TON' ? (document.getElementById('wdAddr')?.value || '') : '';
    const tonAmount = kind === 'TON' ? Number(document.getElementById('wdTonAmt')?.value || 0) : 0;
    const r = await api('/api/withdrawals/create', { method:'POST', body:JSON.stringify({
      kind,
      starsAmount: Number(document.getElementById('wdAmt').value),
      tonAmount,
      targetAddress,
      note: document.getElementById('wdNote')?.value || '',
    }) });
    S.user = r.user; toast(r.autoExecuted ? 'Вывод выполнен автоматически!' : 'Заявка на вывод создана!');
    syncTopGreetingBanner(); openInventoryModal();
  }catch(e){ toast(e.message,'err'); }
}

// ============================================================================
// TAB 2: 5 INTERACTIVE MINI-GAMES (Crash, Mines, Coinflip, Dice, Wheel)
// ============================================================================
const WHEEL_TABLES_JS = {
  LOW: [0.0, 1.2, 0.5, 1.5, 0.0, 1.2, 1.8, 0.5, 1.2, 2.0, 0.0, 1.5],
  MEDIUM: [0.0, 1.5, 0.0, 2.2, 0.5, 0.0, 3.0, 0.0, 1.5, 0.0, 4.0, 1.2],
  HIGH: [0.0, 0.0, 3.5, 0.0, 0.0, 5.0, 0.0, 0.0, 2.5, 0.0, 0.0, 10.0],
};
function _dicePipsSvg(val, accent='#818CF8'){
  const v = Math.max(1, Math.min(6, Number(val)||0));
  const map = {
    1:[[50,50]], 2:[[28,28],[72,72]], 3:[[28,28],[50,50],[72,72]],
    4:[[28,28],[72,28],[28,72],[72,72]], 5:[[28,28],[72,28],[50,50],[28,72],[72,72]],
    6:[[28,24],[72,24],[28,50],[72,50],[28,76],[72,76]],
  };
  const pts = map[v] || [[50,50]];
  return `<svg viewBox="0 0 100 100" width="66" height="66">
    ${pts.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="11" fill="${accent}" fill-opacity=".22"/><circle cx="${x}" cy="${y}" r="8.2" fill="${accent}"/><circle cx="${x-2}" cy="${y-2}" r="2.2" fill="#FFFFFF" fill-opacity=".7"/>`).join('')}
  </svg>`;
}
function _wheelSvgHtml(risk='MEDIUM'){
  const vals = WHEEL_TABLES_JS[risk] || WHEEL_TABLES_JS.MEDIUM;
  const cols = ['#101524','#123084','#19223B','#10B981','#101524','#6366F1','#D97706','#101524','#1E46B8','#EC4899','#101524','#CA8A04'];
  let segs = '', pegs = '';
  for (let i=0;i<12;i++){
    const a0 = (-90 + i*30 - 15) * Math.PI/180;
    const a1 = (-90 + i*30 + 15) * Math.PI/180;
    const x1 = 122 + 112*Math.cos(a0), y1 = 122 + 112*Math.sin(a0);
    const x2 = 122 + 112*Math.cos(a1), y2 = 122 + 112*Math.sin(a1);
    const m = vals[i];
    const fill = m===0 ? '#090C14' : (m>=5 ? '#D97706' : (m>=3 ? '#7C3AED' : cols[i]));
    const tc = m===0 ? '#64748B' : '#FFFFFF';
    segs += `<path d="M122,122 L${x1.toFixed(1)},${y1.toFixed(1)} A112,112 0 0,1 ${x2.toFixed(1)},${y2.toFixed(1)} Z" fill="${fill}" stroke="#05070C" stroke-width="2"/>`;
    segs += `<text x="122" y="34" fill="${tc}" font-size="11.5" font-weight="900" text-anchor="middle" transform="rotate(${i*30} 122 122)">${m>0?'x'+m:'x0'}</text>`;
    const pegX = 122 + 113*Math.cos(a1), pegY = 122 + 113*Math.sin(a1);
    pegs += `<circle cx="${pegX.toFixed(1)}" cy="${pegY.toFixed(1)}" r="2.8" fill="#FFD54F" stroke="#06080D" stroke-width="1"/>`;
  }
  return `<svg viewBox="0 0 244 244" style="width:100%;height:100%;display:block">
    <circle cx="122" cy="122" r="120" fill="#070B14" stroke="#3B68E8" stroke-width="3"/>
    ${segs}
    <circle cx="122" cy="122" r="113" fill="none" stroke="rgba(255,213,79,.32)" stroke-width="1.2"/>
    ${pegs}
    <circle cx="122" cy="122" r="26" fill="#080D1B" stroke="#FFD54F" stroke-width="3.2"/>
    <circle cx="122" cy="122" r="16" fill="#122768" stroke="#4D7CFF" stroke-width="1.4"/>
    <circle cx="122" cy="122" r="7" fill="#FFD54F"/>
  </svg>`;
}
function _betPresetsHtml(g){
  const minB = Math.max(0.25, floorQuarter(g.minBet || 1) || 0.25);
  const maxB = Math.max(minB, floorQuarter(g.maxBet || 5000) || 5000);
  const bal = floorQuarter((S.user && S.user.stars) || 0);
  const capMax = Math.max(minB, Math.min(maxB, bal || minB));
  window._adjBet = (mode)=>{
    const inp = document.getElementById('gBet');
    if (!inp) return;
    let cur = Number(inp.value) || minB;
    if (mode==='min') cur = minB;
    else if (mode==='half') cur = Math.max(minB, floorQuarter(cur * 0.5) || minB);
    else if (mode==='dbl') cur = Math.min(capMax, floorQuarter(cur * 2) || minB);
    else if (mode==='max') cur = capMax;
    inp.value = fmtStars(cur);
    if (window._onUpBetChange) window._onUpBetChange();
  };
  return `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(54px,1fr));gap:6px;width:100%">
    <button type="button" class="chip" style="min-width:0;padding:7px 4px;justify-content:center" onclick="window._adjBet('min')">Min</button>
    <button type="button" class="chip" style="min-width:0;padding:7px 4px;justify-content:center" onclick="window._adjBet('half')">1/2</button>
    <button type="button" class="chip" style="min-width:0;padding:7px 4px;justify-content:center" onclick="window._adjBet('dbl')">x2</button>
    <button type="button" class="chip" style="min-width:0;padding:7px 4px;justify-content:center" onclick="window._adjBet('max')">Max</button>
  </div>`;
}
function _upgraderMath(chanceRaw){
  const maxChance = 85;
  const chance = Math.round(Math.max(1, Math.min(maxChance, Number(chanceRaw || 50))) * 100) / 100;
  const mult = Math.round((100 / chance) * 100) / 100;
  const greenDeg = Math.round(chance * 3.6 * 10000) / 10000;
  return { maxChance, chance, mult, greenDeg };
}
function _upgraderWheelSvg(chance){
  const { greenDeg } = _upgraderMath(chance);
  const r = 96;
  const C = 2 * Math.PI * r;
  const gLen = C * (greenDeg / 360);
  let ticks = '';
  for (let i=0;i<36;i++){
    const a = (i * 10) * Math.PI/180;
    const x1 = 122 + 110*Math.cos(a), y1 = 122 + 110*Math.sin(a);
    const x2 = 122 + 114*Math.cos(a), y2 = 122 + 114*Math.sin(a);
    ticks += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${i%3===0?'#4D7CFF':'#1E293B'}" stroke-width="${i%3===0?'1.8':'1'}"/>`;
  }
  return `<svg viewBox="0 0 244 244" style="width:100%;height:100%;display:block">
    <circle cx="122" cy="122" r="117" fill="#070B14" stroke="rgba(77,124,255,.35)" stroke-width="2"/>
    ${ticks}
    <circle cx="122" cy="122" r="${r}" fill="none" stroke="rgba(239,68,68,.26)" stroke-width="22"/>
    <circle id="upGreenArc" cx="122" cy="122" r="${r}" fill="none" stroke="#00E676" stroke-width="22" stroke-dasharray="${gLen.toFixed(2)} ${C.toFixed(2)}" transform="rotate(-90 122 122)"/>
    <circle cx="122" cy="122" r="73" fill="#0B1120" stroke="rgba(77,124,255,.48)" stroke-width="2.2"/>
    <circle cx="122" cy="122" r="65" fill="none" stroke="rgba(255,255,255,.06)" stroke-width="1"/>
  </svg>`;
}
function _gameBadgeTag(key){
  const M = {
    crash: ['до x100+', '#4D7CFF'],
    mines: ['5×5 Vault', '#00E676'],
    coinflip: ['x1.90', '#FFD54F'],
    dice: ['до x5.64', '#818CF8'],
    wheel: ['до x10', '#F472B6'],
    upgrader: ['до x85', '#00E676'],
  };
  return M[key] || ['Арена', '#4D7CFF'];
}
function _normGameAccent(key, rawAccent){
  const col = String(rawAccent || '').trim();
  if (!col || col.toUpperCase() === '#22D3EE') return _gameBadgeTag(key)[1];
  return col;
}

async function loadGamesData(){
  const r = await api('/api/games');
  S.games = r.games || [];
  S.gameHistory = r.history || [];
  saveUserCache();
}
function renderGamesScreen(stage){
  if (S.activeGameKey) return renderActiveGameView(stage);
  const sm = getPageSurroundMeta('games');
  const activeAds = (S.ads||[]).filter(a=>a.pageKey==='games' && a.isActive);
  const gCols = activeAds.some(a=>Number((a.style||{}).pushGridCols)===1) ? 1 : 2;
  const gamesListHtml = `<div style="${gCols===2?`display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:${sm.gap}px`:`display:flex;flex-direction:column;gap:${sm.gap}px`}">
    ${(S.games||[]).map(g=>{
      const restricted = g.statusTag === 'RESTRICTED';
      const acc = _normGameAccent(g.gameKey, g.accentColor);
      const [tagTxt, tagCol] = _gameBadgeTag(g.gameKey);
      if (gCols === 2){
        return `<div class="game-hub-card pressable col" style="padding:${sm.compact?'10px':'12px'};gap:8px;opacity:${restricted?'.52':'1'};--gc-soft:${esc(acc)}26;--gc-border:${esc(acc)}55" onclick="${restricted?`toast('Игра временно ограничена','err')`:`openGameView('${esc(g.gameKey)}')`}">
          <div style="position:relative;border-radius:14px;overflow:hidden;background:#06080D;border:1px solid rgba(255,255,255,.07)">
            <img loading="lazy" decoding="async" src="${blobUrl(g.imageUrl)}" style="width:100%;height:${sm.compact?'86px':'96px'};object-fit:cover;display:block" alt="${esc(g.title)}"/>
            <span class="badge" style="position:absolute;top:6px;left:6px;background:rgba(6,8,13,.84);color:${tagCol};border:1px solid ${tagCol}66;font-size:10px;padding:2px 6px">${esc(tagTxt)}</span>
            ${restricted?`<span class="badge b-admin" style="position:absolute;top:6px;right:6px">ОГРАН.</span>`:''}
          </div>
          <div class="between" style="gap:6px">
            <div style="font-weight:900;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.title)}</div>
            ${restricted?ic('lock',14,'#EF4444'):ic('arrowR',15,acc)}
          </div>
          <div class="muted" style="font-size:11px;line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">${esc(g.subtitle)}</div>
          <div class="row" style="gap:4px;font-size:10.5px;color:#9FB7EC;margin-top:auto">${ic('star',11,'#FFD54F')}<span>${fmtStars(g.minBet)} – ${fmtStars(g.maxBet)} зв.</span></div>
        </div>`;
      }
      return `<div class="game-hub-card pressable between" style="padding:${sm.compact?'10px 12px':'13px 14px'};opacity:${restricted?'.52':'1'};--gc-soft:${esc(acc)}24;--gc-border:${esc(acc)}55" onclick="${restricted?`toast('Игра временно ограничена','err')`:`openGameView('${esc(g.gameKey)}')`}">
        <div class="row" style="gap:${sm.compact?10:12}px;flex:1;min-width:0">
          <img loading="lazy" decoding="async" src="${blobUrl(g.imageUrl)}" style="width:${sm.compact?52:64}px;height:${sm.compact?52:64}px;border-radius:14px;object-fit:cover;flex-shrink:0;border:1px solid ${esc(acc)}44" alt="${esc(g.title)}"/>
          <div class="col" style="gap:3px;min-width:0">
            <div class="row" style="gap:6px"><b>${esc(g.title)}</b><span class="badge" style="background:rgba(6,8,13,.75);color:${tagCol};border:1px solid ${tagCol}55;font-size:10px">${esc(tagTxt)}</span>${restricted?`<span class="badge b-admin">ОГРАНИЧЕНА</span>`:''}</div>
            <div class="muted">${esc(g.subtitle)}</div>
            <div class="muted" style="font-size:11px">Ставка: ${fmtStars(g.minBet)} – ${fmtStars(g.maxBet)} зв.</div>
          </div>
        </div>
        ${restricted?ic('lock',18,'#EF4444'):ic('arrowR',18,acc)}
      </div>`;
    }).join('')}
  </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('games')}
    <div class="games-hero col" style="gap:7px">
      <div class="between">
        <span class="badge b-cyan">${ic('gamepad',12,'#8CB3FF')}<span>ИГРОВАЯ АРЕНА</span></span>
        <span class="badge b-gold">${ic('sparkles',11,'#FFD54F')}<span>${(S.games||[]).length} режимов</span></span>
      </div>
      <div style="font-size:19px;font-weight:900;letter-spacing:-.2px;color:#EEF4FF">Мгновенные иксы на звёздах</div>
      <div class="muted" style="font-size:12px;color:#A5B4D4">Честный расчёт на сервере и моментальное зачисление на баланс</div>
    </div>
    ${renderAdZone('games','TOP')}
    ${renderAdZone('games','AFTER_HEADER')}
    ${renderAdAwareBody('games', gamesListHtml)}
    ${renderAdZone('games','BETWEEN')}
    <div class="gcard col" style="gap:6px">
      <div class="between"><b>Последние раунды</b><span class="muted" style="font-size:11px">Топ 10</span></div>
      ${!(S.gameHistory||[]).length?`<div class="muted">Вы ещё не играли</div>`:S.gameHistory.slice(0,10).map(h=>`
        <div class="between" style="padding:6px 0;border-bottom:1px solid rgba(148,163,184,.12)">
          <div><div style="font-weight:700;font-size:12.5px">${esc(h.summary)}</div><div class="muted">${fmtDateTime(h.createdAt)} • Ставка: ${fmtStars(h.bet)} зв.</div></div>
          <span style="font-weight:900;color:${h.payout>0?'#00E676':'#94A3B8'}">${h.payout>0?'+'+fmtStars(h.payout):'0'} зв.</span>
        </div>
      `).join('')}
    </div>
    ${renderAdZone('games','BOTTOM')}
  </div>`;
}
function openGameView(key){
  S.activeGameKey = key;
  S.islandCollapsed = false;
  S.islandExpandedAtScroll = -1;
  if (!S._diceMode) S._diceMode = 'HIGH';
  if (!S._diceExact) S._diceExact = 6;
  if (!S._wheelRisk) S._wheelRisk = 'MEDIUM';
  if (!S._minesCount) S._minesCount = 5;
  if (!S._upChance) S._upChance = 50;
  render();
}

function renderActiveGameView(stage){
  const g = (S.games||[]).find(x=>x.gameKey===S.activeGameKey);
  if (!g){ S.activeGameKey=''; return renderGamesScreen(stage); }
  let bodyHtml = '';
  if (g.gameKey === 'crash'){
    bodyHtml = `<div id="crashStageBox" class="game-stage game-bg-crash col" style="gap:10px;align-items:center">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('rocket',12,'#4D7CFF')}<span>Космос • Ракетка</span></span>
        <span class="stage-top-pill" style="color:#FFD54F">до x100+</span>
      </div>
      <div id="crashDisplay" style="font-size:42px;font-weight:900;color:#4D7CFF;font-family:monospace;text-shadow:0 0 22px rgba(77,124,255,.45)">1.00x</div>
      <div id="crashStatus" class="muted" style="text-align:center">Готово к запуску ракеты</div>
      <svg id="crashSvg" viewBox="0 0 300 132" style="width:100%;height:auto;max-width:360px;display:block;background:radial-gradient(circle at 80% 25%,rgba(22,56,150,.28),#05070C 74%);border-radius:16px;border:1px solid rgba(77,124,255,.32);box-shadow:inset 0 0 24px rgba(0,0,0,.75)">
        <defs>
          <linearGradient id="crashFillG" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#3B68E8" stop-opacity=".55"/><stop offset="100%" stop-color="#091D54" stop-opacity="0"/></linearGradient>
        </defs>
        <g opacity=".85">
          <circle cx="42" cy="24" r="1.1" fill="#9EC0FF"/><circle cx="96" cy="18" r="1.4" fill="#DCE9FF"/><circle cx="156" cy="30" r="1" fill="#8CB3FF"/>
          <circle cx="212" cy="19" r="1.5" fill="#FFD54F"/><circle cx="268" cy="40" r="1.2" fill="#DCE9FF"/><circle cx="66" cy="58" r="1" fill="#7EA6FF"/>
          <circle cx="242" cy="76" r="1.1" fill="#8CB3FF"/><circle cx="182" cy="52" r="1.3" fill="#EEF4FF"/>
        </g>
        <path d="M12 30 H288 M12 68 H288 M12 106 H288" stroke="rgba(77,124,255,.16)" stroke-dasharray="3 4" stroke-width="1"/>
        <text x="286" y="27" text-anchor="end" fill="rgba(148,163,184,.5)" font-size="8.5" font-weight="700">3.5x</text>
        <text x="286" y="65" text-anchor="end" fill="rgba(148,163,184,.5)" font-size="8.5" font-weight="700">2.0x</text>
        <text x="286" y="103" text-anchor="end" fill="rgba(148,163,184,.5)" font-size="8.5" font-weight="700">1.0x</text>
        <path id="crashArea" d="M14 106 L14 106 Z" fill="url(#crashFillG)"/>
        <path id="crashCurve" d="M14 106 Q14 106 14 106" stroke="#4D7CFF" stroke-width="3.6" fill="none" stroke-linecap="round"/>
        <g id="crashRocket" transform="translate(14,106) rotate(-28)">
          <polygon id="crashFlame" points="-12,0 -21,-3.5 -18,0 -21,3.5" fill="#FF7A45" opacity=".9"/>
          <path d="M10,0 C4,-5 -5,-5 -11,-3.5 L-11,3.5 C-5,5 4,5 10,0 Z" fill="#EEF4FF" stroke="#4D7CFF" stroke-width="1.3"/>
          <path d="M-8,-3.5 L-13,-8 L-4,-3.5 M-8,3.5 L-13,8 L-4,3.5" fill="#3B68E8"/>
          <circle cx="1.5" cy="0" r="2.2" fill="#3B68E8"/>
        </g>
        <circle id="crashBoom" cx="14" cy="106" r="0" fill="#EF4444" fill-opacity="0" stroke="#FCA5A5" stroke-width="2" opacity="0"/>
      </svg>
      <div class="wrap" style="width:100%;gap:8px">
        <div class="col" style="flex:1 1 120px;min-width:0;gap:3px"><span class="muted" style="font-size:11px">Ставка</span><input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(g.minBet)}" min="${g.minBet}" max="${g.maxBet}"/></div>
        <div class="col" style="flex:1 1 104px;min-width:0;gap:3px"><span class="muted" style="font-size:11px">Авто-стоп (x)</span><input id="crashAutoStop" type="number" step="0.01" min="1.01" class="inp" placeholder="Напр. 2.0" value="${esc(S._crashAutoStop||'')}" oninput="S._crashAutoStop=this.value"/></div>
      </div>
      ${_betPresetsHtml(g)}
      <button id="crashBtn" class="btn btn-cyan" style="width:100%" onclick="playCrashToggle()">Старт полёта</button>
    </div>`;
  } else if (g.gameKey === 'mines'){
    const mr = S.minesRound;
    const mc = Math.max(1, Math.min(15, Number(S._minesCount)||5));
    const safeTotal = mr ? Math.max(1, 25 - (mr.minesCount || mc)) : Math.max(1, 25 - mc);
    const revCnt = mr && mr.revealed ? mr.revealed.length : 0;
    const pctDone = Math.min(100, Math.round((revCnt / safeTotal) * 100));
    bodyHtml = `<div class="game-stage game-bg-mines col" style="gap:10px">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('gem',12,'#00E676')}<span>Кибер-сейф 5×5</span></span>
        <span class="stage-top-pill" style="color:#6EE7B7">${mr ? `Кристаллы: ${revCnt}/${safeTotal}` : `Мин: ${mc}`}</span>
      </div>
      ${mr ? `<div class="col" style="gap:5px;width:100%">
        <div class="between"><span>Текущий: <b style="color:var(--emerald)">x${mr.currentMult}</b></span><span>Следующий: <b style="color:#8CB3FF">x${mr.nextMult}</b></span></div>
        <div class="mines-progress-bar"><div class="mines-progress-fill" style="width:${pctDone}%"></div></div>
      </div>` : ''}
      <div class="mines-grid">
        ${Array.from({length:25},(_,i)=>{
          const isRev = mr && mr.revealed && mr.revealed.includes(i);
          const isBomb = mr && mr.bombs && mr.bombs.includes(i);
          return `<button id="mineCell_${i}" class="mine-cell ${isRev?'safe':(isBomb?'bomb':'')}" onclick="minesTapCell(${i})">${isRev?ic('gem',21,'#00E676'):(isBomb?ic('bomb',21,'#EF4444'):ic('sparkles',14,'#3B4C73'))}</button>`;
        }).join('')}
      </div>
      ${mr && !mr.finished
        ? `<button class="btn btn-emerald" style="width:100%" onclick="minesCashout()">Забрать ${fmtStars(mr.bet * mr.currentMult)} зв. (x${mr.currentMult})</button>`
        : `<div class="col" style="gap:8px;width:100%">
            <div class="between" style="flex-wrap:wrap;gap:6px"><span class="muted">Количество мин (1–15): <b id="minesCntLbl">${mc}</b></span>
              <div class="row" style="gap:6px">
                <button type="button" class="chip" onclick="S._minesCount=Math.max(1,(S._minesCount||5)-1);render()">-</button>
                <button type="button" class="chip" onclick="S._minesCount=Math.min(15,(S._minesCount||5)+1);render()">+</button>
              </div>
            </div>
            <input id="minesCnt" type="range" min="1" max="15" value="${mc}" style="width:100%" oninput="S._minesCount=Number(this.value);document.getElementById('minesCntLbl').textContent=this.value"/>
            <div class="field-col" style="width:100%">${renderFieldLabel('Ставка (зв.)')}<input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(g.minBet)}"/></div>
            ${_betPresetsHtml(g)}
            <button class="btn btn-cyan" style="width:100%" onclick="minesStart()">Начать игру</button>
          </div>`}
    </div>`;
  } else if (g.gameKey === 'coinflip'){
    bodyHtml = `<div class="game-stage game-bg-coinflip col" style="gap:12px;align-items:center">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('star',12,'#FFD54F')}<span>Арена • Дуэль монеты</span></span>
        <span class="stage-top-pill" style="color:#FFD54F">x1.90</span>
      </div>
      <div class="coin-stage">
        <div id="coinTossWrap" class="coin-toss-wrap">
          <div id="coin3d" class="coin-3d" style="transform:rotateY(${S.coinAngle||0}deg)">
            <div id="coinFaceFront" class="coin-face">${ic('star',32,'#1F1300')}<span id="coinFrontLbl" style="font-size:12px;margin-top:2px;letter-spacing:.6px">ОРЁЛ</span></div>
            <div id="coinFaceBack" class="coin-face back">${ic('gem',30,'#EEF4FF')}<span style="font-size:12px;margin-top:2px;letter-spacing:.6px">РЕШКА</span></div>
          </div>
        </div>
        <div id="coinShadow" class="coin-shadow"></div>
      </div>
      <div id="coinRes" class="muted" style="text-align:center">Выберите сторону и подбросьте монету</div>
      <div class="field-col" style="width:100%">${renderFieldLabel('Ставка (зв.)')}<input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(g.minBet)}"/></div>
      ${_betPresetsHtml(g)}
      <div class="wrap" style="width:100%;gap:8px">
        <button class="btn btn-gold" style="flex:1 1 124px;min-width:0;padding:0 10px" onclick="playCoinflip('HEADS')">Орёл (x1.90)</button>
        <button class="btn btn-cyan" style="flex:1 1 124px;min-width:0;padding:0 10px" onclick="playCoinflip('TAILS')">Решка (x1.90)</button>
      </div>
    </div>`;
  } else if (g.gameKey === 'dice'){
    const dm = S._diceMode || 'HIGH';
    const ex = S._diceExact || 6;
    bodyHtml = `<div class="game-stage game-bg-dice col" style="gap:10px;align-items:center">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('sparkles',12,'#818CF8')}<span>Стол • Кости 1–6</span></span>
        <span class="stage-top-pill" style="color:#C7D2FE">до x5.64</span>
      </div>
      <div class="dice-stage">
        <div id="diceCube" class="dice-cube">${_dicePipsSvg(S._lastDiceRoll||6, '#818CF8')}</div>
        <div class="dice-shadow"></div>
      </div>
      <div id="diceResInfo" class="muted" style="text-align:center">Выберите исход кубика (1–6)</div>
      <div class="wrap" style="justify-content:center;width:100%">
        ${[['LOW','1–3 (x1.88)'],['HIGH','4–6 (x1.88)'],['EVEN','Чёт (x1.88)'],['ODD','Нечет (x1.88)'],['EXACT','Точное (x5.64)']].map(([k,lbl])=>`<button type="button" class="chip ${dm===k?'active':''}" onclick="S._diceMode='${k}';render()">${lbl}</button>`).join('')}
      </div>
      ${dm==='EXACT' ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(38px,1fr));gap:6px;width:100%">${[1,2,3,4,5,6].map(n=>`<button type="button" class="chip ${ex===n?'active':''}" style="min-width:0;padding:7px 4px;justify-content:center" onclick="S._diceExact=${n};render()">${n}</button>`).join('')}</div>` : ''}
      <div class="field-col" style="width:100%">${renderFieldLabel('Ставка (зв.)')}<input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(g.minBet)}"/></div>
      ${_betPresetsHtml(g)}
      <button class="btn btn-cyan" style="width:100%" onclick="playDiceMode()">Бросить кубик</button>
    </div>`;
  } else if (g.gameKey === 'upgrader'){
    const um = _upgraderMath(S._upChance || 50);
    S._upChance = um.chance;
    const defBet = Math.max(g.minBet, 10);
    const estWin = floorQuarter(defBet * um.mult);
    const _fmtUpCh = (v)=> (Math.round(Number(v||0)*100)/100).toFixed(2).replace(/\.00$/,'').replace(/(\.\d)0$/,'$1');
    window._setUpChance = (ch)=>{
      const m = _upgraderMath(ch);
      S._upChance = m.chance;
      const sl = document.getElementById('upChanceRange');
      if (sl) sl.value = String(m.chance);
      const cEl = document.getElementById('upCenterChance'), mEl = document.getElementById('upCenterMult');
      if (cEl) cEl.textContent = _fmtUpCh(m.chance) + '%';
      if (mEl) mEl.textContent = 'x' + m.mult.toFixed(2);
      const arc = document.getElementById('upGreenArc');
      if (arc){
        const C = 2 * Math.PI * 96;
        arc.setAttribute('stroke-dasharray', `${(C * (m.greenDeg / 360)).toFixed(2)} ${C.toFixed(2)}`);
      }
      document.querySelectorAll('[data-up-mult]').forEach(btn=>{
        const tm = Number(btn.getAttribute('data-up-mult') || 0);
        btn.classList.toggle('active', Math.abs(m.mult - tm) < 0.08);
      });
      if (window._onUpBetChange) window._onUpBetChange();
    };
    window._setUpMultPreset = (targetM)=>{
      window._setUpChance(100 / targetM);
    };
    window._onUpBetChange = ()=>{
      const b = Number(document.getElementById('gBet')?.value || 0);
      const m = _upgraderMath(S._upChance || 50);
      const pEl = document.getElementById('upWinPreview');
      if (pEl) pEl.textContent = fmtStars(floorQuarter(b * m.mult)) + ' зв.';
    };
    bodyHtml = `<div class="game-stage game-bg-upgrader col" style="gap:11px;align-items:center">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('sparkles',12,'#00E676')}<span>Реактор • Апгрейд</span></span>
        <span class="stage-top-pill" style="color:#6EE7B7">до x85</span>
      </div>
      <div class="upgrader-wheel-wrap">
        <div class="upgrader-scanner"></div>
        ${_upgraderWheelSvg(um.chance)}
        <div id="upgraderNeedle" class="upgrader-needle" style="transform:rotate(${S.upgraderAngle||0}deg)">
          <svg viewBox="0 0 244 244" style="width:100%;height:100%;display:block">
            <polygon points="122,4 114,22 130,22" fill="#FFD54F" stroke="#06080D" stroke-width="1.6"/>
            <circle cx="122" cy="14" r="2.2" fill="#FFFBEB"/>
          </svg>
        </div>
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none;gap:2px">
          <div id="upCenterChance" style="font-size:27px;font-weight:900;line-height:1.05;color:#00E676">${_fmtUpCh(um.chance)}%</div>
          <div id="upCenterMult" style="font-size:14px;font-weight:800;color:#FFD54F">x${um.mult.toFixed(2)}</div>
        </div>
      </div>
      <div id="upResInfo" class="muted" style="text-align:center">Остановите стрелку в зелёном секторе</div>
      <div class="col" style="width:100%;gap:7px">
        <div class="between" style="flex-wrap:wrap;gap:6px"><span class="muted">Шанс (1% – ${um.maxChance}%)</span><b id="upWinPreview" style="color:var(--emerald)">${fmtStars(estWin)} зв.</b></div>
        <input id="upChanceRange" type="range" min="1" max="${um.maxChance}" step="0.5" value="${um.chance}" style="width:100%" oninput="window._setUpChance(this.value)"/>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(46px,1fr));gap:6px;width:100%">
          ${[1.5, 2, 3, 5, 10, 20].map(m=>`<button type="button" data-up-mult="${m}" class="chip ${Math.abs(um.mult-m)<0.08?'active':''}" style="min-width:0;justify-content:center;padding:6px 4px" onclick="window._setUpMultPreset(${m})">x${m}</button>`).join('')}
        </div>
      </div>
      <div class="field-col" style="width:100%">${renderFieldLabel('Ставка (зв.)')}<input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(defBet)}" oninput="window._onUpBetChange()"/></div>
      ${_betPresetsHtml(g)}
      <button id="upPlayBtn" class="btn btn-emerald" style="width:100%" onclick="playUpgrader()">Апгрейд!</button>
    </div>`;
  } else {
    const wr = S._wheelRisk || 'MEDIUM';
    bodyHtml = `<div class="game-stage game-bg-wheel col" style="gap:12px;align-items:center">
      <div class="between" style="width:100%;flex-wrap:wrap;gap:6px">
        <span class="stage-top-pill">${ic('trophy',12,'#F472B6')}<span>Шоу-сцена • Колесо</span></span>
        <span class="stage-top-pill" style="color:#F9A8D4">до x10</span>
      </div>
      <div class="wheel-wrap">
        <div id="wheelPointer" class="wheel-pointer"></div>
        <div id="wheelRotor" class="wheel-rotor" style="transform:rotate(${S.wheelAngle||0}deg)">${_wheelSvgHtml(wr)}</div>
      </div>
      <div id="wheelResInfo" class="muted" style="text-align:center">Выберите риск и вращайте колесо (до x10)</div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(82px,1fr));gap:6px;width:100%">
        ${[['LOW','Низкий'],['MEDIUM','Средний'],['HIGH','Высокий']].map(([k,lbl])=>`<button type="button" class="chip ${wr===k?'active':''}" style="min-width:0;justify-content:center;padding:7px 6px" onclick="S._wheelRisk='${k}';render()">${lbl}</button>`).join('')}
      </div>
      <div class="field-col" style="width:100%">${renderFieldLabel('Ставка (зв.)')}<input id="gBet" type="number" step="0.25" class="inp" value="${fmtStars(Math.max(10, g.minBet))}"/></div>
      ${_betPresetsHtml(g)}
      <button id="wheelSpinBtn" class="btn btn-gold" style="width:100%" onclick="playWheel()">Крутить колесо</button>
    </div>`;
  }
  const sm = getPageSurroundMeta('game_play');
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('game_play')}
    ${renderAdZone('game_play','TOP')}
    <div class="between">
      <button class="btn btn-ghost btn-sm" onclick="if(S.crashRaf)cancelAnimationFrame(S.crashRaf);S.activeGameKey='';render()">${ic('arrowL',15)}<span>К играм</span></button>
      <b>${esc(g.title)}</b>
      <span class="muted">${fmtStars(g.minBet)}–${fmtStars(g.maxBet)}</span>
    </div>
    ${renderAdZone('game_play','AFTER_HEADER')}
    ${renderAdAwareBody('game_play', bodyHtml)}
    ${renderAdZone('game_play','BETWEEN')}
    ${renderAdZone('game_play','BOTTOM')}
  </div>`;
}

async function playCoinflip(choice){
  if (S._coinBusy) return;
  S._coinBusy = true;
  unlockAudio();
  try{
    const bet = Number(document.getElementById('gBet').value);
    const fl = document.getElementById('coinFrontLbl');
    if (fl) fl.textContent = 'ОРЁЛ';
    const r = await api('/api/games/coinflip/play', { method:'POST', body:JSON.stringify({ bet, choice }) });
    const c3d = document.getElementById('coin3d');
    const wrap = document.getElementById('coinTossWrap');
    const shd = document.getElementById('coinShadow');
    if (wrap){ wrap.classList.remove('tossing'); void wrap.offsetWidth; wrap.classList.add('tossing'); }
    if (shd){ shd.classList.remove('tossing'); void shd.offsetWidth; shd.classList.add('tossing'); }
    const targetMod = r.outcome === 'HEADS' ? 0 : 180;
    const baseSpin = (Math.floor((S.coinAngle||0) / 360) + 5) * 360;
    S.coinAngle = baseSpin + targetMod;
    if (c3d) c3d.style.transform = `rotateY(${S.coinAngle}deg) rotateX(12deg)`;
    playGameEffectSound('coin');
    setTimeout(()=>{
      S._coinBusy = false;
      if (c3d) c3d.style.transform = `rotateY(${S.coinAngle}deg)`;
      const resEl = document.getElementById('coinRes');
      if (resEl) resEl.innerHTML = r.won
        ? `<b style="color:#00E676">Выпал ${r.outcome==='HEADS'?'ОРЁЛ':'РЕШКА'} • Победа +${fmtStars(r.payout)} зв.!</b>`
        : `<span style="color:#EF4444">Выпал ${r.outcome==='HEADS'?'ОРЁЛ':'РЕШКА'} — мимо</span>`;
      if (r.won) triggerWinCelebration(`Орёл и Решка: +${fmtStars(r.payout)} зв.!`, 'Удачный бросок', 1);
      else playGameEffectSound('coin');
      S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
    }, 1150);
  }catch(e){ S._coinBusy = false; toast(e.message,'err'); }
}
async function playDiceMode(){
  if (S._diceBusy) return;
  S._diceBusy = true;
  unlockAudio();
  const cube = document.getElementById('diceCube');
  if (cube) cube.classList.add('rolling');
  playGameEffectSound('dice');
  let pipFlipTimer = setInterval(()=>{
    const c = document.getElementById('diceCube');
    if (c) c.innerHTML = _dicePipsSvg(1 + Math.floor(Math.random()*6), '#A5B4FC');
    playReelTickSound(1.28, 0.025);
  }, 85);
  try{
    const bet = Number(document.getElementById('gBet').value);
    const mode = S._diceMode || 'HIGH';
    const target = S._diceExact || 6;
    const r = await api('/api/games/dice/play', { method:'POST', body:JSON.stringify({ bet, mode, target }) });
    S._lastDiceRoll = r.roll;
    setTimeout(()=>{
      clearInterval(pipFlipTimer);
      S._diceBusy = false;
      if (cube){
        cube.classList.remove('rolling');
        cube.innerHTML = _dicePipsSvg(r.roll, r.won ? '#00E676' : '#EF4444');
        cube.style.borderColor = r.won ? '#00E676' : '#EF4444';
        cube.style.boxShadow = r.won ? '0 0 28px rgba(0,230,118,.38),inset 0 2px 0 rgba(255,255,255,.18)' : '0 0 24px rgba(239,68,68,.3),inset 0 2px 0 rgba(255,255,255,.12)';
      }
      const info = document.getElementById('diceResInfo');
      if (info) info.innerHTML = r.won
        ? `<b style="color:#00E676">Выпало ${r.roll} • +${fmtStars(r.payout)} зв. (x${r.multiplier})</b>`
        : `<span style="color:#EF4444">Выпало ${r.roll} — попробуйте ещё</span>`;
      if (r.won) triggerWinCelebration(`Кубик ${r.roll}: +${fmtStars(r.payout)} зв.!`, `Коэффициент x${r.multiplier}`, mode==='EXACT'?1.3:1);
      else playGameEffectSound('dice');
      S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
    }, 520);
  }catch(e){
    clearInterval(pipFlipTimer);
    S._diceBusy = false;
    if (cube) cube.classList.remove('rolling');
    toast(e.message,'err');
  }
}
async function playWheel(){
  if (S._wheelBusy) return;
  S._wheelBusy = true;
  unlockAudio();
  const btn = document.getElementById('wheelSpinBtn'); if (btn) btn.disabled = true;
  try{
    const bet = Number(document.getElementById('gBet').value);
    const risk = S._wheelRisk || 'MEDIUM';
    const r = await api('/api/games/wheel/play', { method:'POST', body:JSON.stringify({ bet, risk }) });
    const wb = document.getElementById('wheelRotor');
    const ptr = document.getElementById('wheelPointer');
    const secIdx = Number(r.sectorIndex || 0);
    const startDeg = Number(S.wheelAngle || 0);
    const baseSpin = (Math.floor(startDeg / 360) + 5) * 360;
    const targetDeg = baseSpin - (secIdx * 30);
    S.wheelAngle = targetDeg;
    const dur = 2750;
    const t0 = performance.now();
    let lastPegIdx = Math.floor((startDeg + 15) / 30);
    let ptrKickTimer = 0;
    const spinFrame = (now)=>{
      if (S.activeGameKey !== 'wheel' || !document.getElementById('wheelRotor')){
        S._wheelBusy = false;
        return;
      }
      const rawT = Math.min(1, Math.max(0, (now - t0) / dur));
      const ease = 1 - Math.pow(1 - rawT, 3.8);
      const curDeg = startDeg + (targetDeg - startDeg) * ease;
      if (wb) wb.style.transform = `rotate(${curDeg.toFixed(2)}deg)`;
      const pegIdx = Math.floor((curDeg + 15) / 30);
      if (pegIdx !== lastPegIdx){
        lastPegIdx = pegIdx;
        playReelTickSound(Math.max(0.84, 1.24 - rawT * 0.35), 0.048);
        if (ptr){
          ptr.classList.add('kick');
          clearTimeout(ptrKickTimer);
          ptrKickTimer = setTimeout(()=>{ if (ptr) ptr.classList.remove('kick'); }, 75);
        }
      }
      if (rawT < 1){
        requestAnimationFrame(spinFrame);
      } else {
        S._wheelBusy = false;
        if (btn) btn.disabled = false;
        const info = document.getElementById('wheelResInfo');
        if (info) info.innerHTML = r.payout > 0 ? `<b style="color:#00E676">x${r.multiplier} • +${fmtStars(r.payout)} зв.!</b>` : `<span style="color:#EF4444">Сектор x0</span>`;
        if (r.payout > 0) triggerWinCelebration(`Колесо x${r.multiplier}`, `+${fmtStars(r.payout)} зв.`, r.multiplier >= 3 ? 1.3 : 1);
        S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
      }
    };
    requestAnimationFrame(spinFrame);
  }catch(e){
    S._wheelBusy = false;
    if (btn) btn.disabled = false;
    toast(e.message,'err');
  }
}
async function playUpgrader(){
  if (S._upBusy) return;
  S._upBusy = true;
  unlockAudio();
  const btn = document.getElementById('upPlayBtn'); if (btn) btn.disabled = true;
  try{
    const bet = Number(document.getElementById('gBet').value);
    const chancePct = Number(S._upChance || 50);
    const r = await api('/api/games/upgrader/play', { method:'POST', body:JSON.stringify({ bet, chancePct }) });
    const nd = document.getElementById('upgraderNeedle');
    const startDeg = Number(S.upgraderAngle || 0);
    const baseSpin = (Math.floor(startDeg / 360) + 5) * 360;
    const targetDeg = baseSpin + Number(r.landedDeg || 0);
    S.upgraderAngle = targetDeg;
    const dur = 2500;
    const t0 = performance.now();
    let lastTickStep = Math.floor(startDeg / 24);
    const upFrame = (now)=>{
      if (S.activeGameKey !== 'upgrader' || !document.getElementById('upgraderNeedle')){
        S._upBusy = false;
        return;
      }
      const rawT = Math.min(1, Math.max(0, (now - t0) / dur));
      const ease = 1 - Math.pow(1 - rawT, 3.6);
      const curDeg = startDeg + (targetDeg - startDeg) * ease;
      if (nd) nd.style.transform = `rotate(${curDeg.toFixed(2)}deg)`;
      const tickStep = Math.floor(curDeg / 24);
      if (tickStep !== lastTickStep){
        lastTickStep = tickStep;
        playReelTickSound(Math.max(0.85, 1.2 - rawT * 0.3), 0.042);
      }
      if (rawT < 1){
        requestAnimationFrame(upFrame);
      } else {
        S._upBusy = false;
        if (btn) btn.disabled = false;
        const info = document.getElementById('upResInfo');
        if (info) info.innerHTML = r.won
          ? `<b style="color:#00E676">Апгрейд прошёл! x${r.multiplier} • +${fmtStars(r.payout)} зв.!</b>`
          : `<span style="color:#EF4444">Стрелка мимо (${Number(r.chancePct).toFixed(1)}%) — не повезло</span>`;
        if (r.won) triggerWinCelebration(`Апгрейдер x${r.multiplier}`, `+${fmtStars(r.payout)} зв.`, r.multiplier >= 3 ? 1.3 : 1);
        S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
      }
    };
    requestAnimationFrame(upFrame);
  }catch(e){
    S._upBusy = false;
    if (btn) btn.disabled = false;
    toast(e.message,'err');
  }
}
async function minesStart(){
  try{
    unlockAudio();
    const bet = Number(document.getElementById('gBet').value);
    const minesCount = Math.max(1, Math.min(15, Number(S._minesCount||document.getElementById('minesCnt')?.value||5)));
    const r = await api('/api/games/mines/start', { method:'POST', body:JSON.stringify({ bet, minesCount }) });
    S.user = r.user; syncTopGreetingBanner();
    S.minesRound = { roundId:r.roundId, bet, minesCount, revealed:[], bombs:[], currentMult:1.0, nextMult:r.nextMult, finished:false };
    render();
  }catch(e){ toast(e.message,'err'); }
}
async function minesTapCell(cell){
  if (!S.minesRound || S.minesRound.finished) return;
  unlockAudio();
  const btn = document.getElementById(`mineCell_${cell}`);
  if (btn) btn.classList.add('revealing');
  try{
    const r = await api('/api/games/mines/reveal', { method:'POST', body:JSON.stringify({ roundId:S.minesRound.roundId, cell }) });
    if (r.hitBomb){
      S.minesRound.bombs = r.bombs; S.minesRound.finished = true;
      playGameEffectSound('bomb');
      toast('Бум! Вы попали на мину','err');
    } else {
      playGameEffectSound('gem');
      S.minesRound.revealed = r.revealed; S.minesRound.currentMult = r.currentMult; S.minesRound.nextMult = r.nextMult;
      if (r.finished){
        S.minesRound.bombs = r.bombs; S.minesRound.finished = true; S.user = r.user;
        triggerWinCelebration(`Все кристаллы! +${fmtStars(r.payout)} зв.`, `x${r.currentMult}`, 1.35);
        syncTopGreetingBanner(); loadGamesData().catch(()=>{});
      }
    }
    render();
  }catch(e){ if(btn) btn.classList.remove('revealing'); toast(e.message,'err'); }
}
async function minesCashout(){
  if (!S.minesRound || S.minesRound.finished) return;
  try{
    const r = await api('/api/games/mines/cashout', { method:'POST', body:JSON.stringify({ roundId:S.minesRound.roundId }) });
    S.minesRound.bombs = r.bombs; S.minesRound.finished = true; S.user = r.user;
    triggerWinCelebration(`Мины x${r.multiplier}`, `+${fmtStars(r.payout)} зв.!`, 1.1);
    syncTopGreetingBanner(); loadGamesData().catch(()=>{}); render();
  }catch(e){ toast(e.message,'err'); }
}
function _applyCrashRoundOutcome(r){
  if (r.user){ S.user = r.user; syncTopGreetingBanner(); }
  const disp = document.getElementById('crashDisplay'), st = document.getElementById('crashStatus'), btn = document.getElementById('crashBtn');
  if (r.crashed){
    if(disp){disp.textContent=Number(r.crashAt).toFixed(2)+'x';disp.style.color='#EF4444';}
    if(st) st.textContent=`КРАШ на x${Number(r.crashAt).toFixed(2)}!`;
  } else {
    if(disp){disp.textContent='+'+fmtStars(r.payout)+' зв.';disp.style.color='#00E676';}
    if(st) st.textContent=`Вы забрали на x${Number(r.multiplier).toFixed(2)} (краш на x${Number(r.crashAt).toFixed(2)})`;
    triggerWinCelebration(`Краш x${Number(r.multiplier).toFixed(2)}`, `+${fmtStars(r.payout)} зв.!`, Number(r.multiplier)>=2.5?1.3:1);
  }
  if (btn) btn.textContent = 'Старт полёта';
  loadGamesData().catch(()=>{});
}
async function _finishCrashCashout(isAuto=false, forcedClaimX=0){
  if (!S.crashRound) return;
  const rid = S.crashRound.roundId;
  const claimX = forcedClaimX > 0 ? forcedClaimX : (S.crashRound.currentX || 1.01);
  if (S.crashRaf) cancelAnimationFrame(S.crashRaf);
  S.crashRound.active = false;
  try{
    const r = await api('/api/games/crash/cashout', { method:'POST', body:JSON.stringify({ roundId:rid, claimX, auto:!!isAuto }) });
    _applyCrashRoundOutcome(r);
  }catch(e){ toast(e.message,'err'); }
}
async function playCrashToggle(){
  if (S.crashRound && S.crashRound.active){
    if (S.crashRound.autoCashing) return;
    await _finishCrashCashout(false, S.crashRound.currentX || 1.01);
    return;
  }
  try{
    unlockAudio();
    const bet = Number(String(document.getElementById('gBet').value || '').replace(',', '.'));
    const rawAuto = Number(String(document.getElementById('crashAutoStop')?.value || '').replace(',', '.'));
    const reqAuto = (Number.isFinite(rawAuto) && rawAuto >= 1.01) ? Math.round(rawAuto * 100) / 100 : 0;
    const r = await api('/api/games/crash/start', { method:'POST', body:JSON.stringify({ bet, autoStop: reqAuto }) });
    S.user = r.user; syncTopGreetingBanner();
    const crashAt = Number(r.crashAt || 1.5);
    const autoStopVal = Number(r.autoStop || 0);
    const crashElMs = Math.max(80, Math.log(Math.max(1.01, crashAt)) / 0.000155);
    const t0 = performance.now();
    S.crashRound = { roundId:r.roundId, active:true, bet, currentX:1.0, crashAt, autoStop:autoStopVal, autoCashing:false };
    const stageBox = document.getElementById('crashStageBox'); if (stageBox) stageBox.classList.remove('crashed-flash');
    const boomEl = document.getElementById('crashBoom'); if (boomEl) boomEl.setAttribute('opacity','0');
    const rktEl = document.getElementById('crashRocket'); if (rktEl) rktEl.setAttribute('opacity','1');
    const btn = document.getElementById('crashBtn'); if(btn) btn.textContent = 'Забрать';
    const st = document.getElementById('crashStatus'); if(st) st.textContent = autoStopVal>=1.01 ? `Ракета летит (авто-стоп x${autoStopVal.toFixed(2)})` : 'Ракета набирает высоту...';
    if (S.crashRaf) cancelAnimationFrame(S.crashRaf);
    const step = (now)=>{
      if (!S.crashRound || !S.crashRound.active || S.activeGameKey !== 'crash') return;
      const rawEl = now - t0;
      const el = Math.min(rawEl, crashElMs);
      const x = Math.min(crashAt, Math.exp(0.000155 * el));
      const dispX = (autoStopVal >= 1.01 && autoStopVal < crashAt && x >= autoStopVal) ? autoStopVal : x;
      S.crashRound.currentX = Number(dispX.toFixed(2));
      const disp = document.getElementById('crashDisplay'), path = document.getElementById('crashCurve'), area = document.getElementById('crashArea'), rocket = document.getElementById('crashRocket'), flame = document.getElementById('crashFlame'), boom = document.getElementById('crashBoom');
      if (disp){ disp.textContent = dispX.toFixed(2)+'x'; disp.style.color = '#4D7CFF'; }
      const px = Math.min(284, 14 + (el / 30));
      const py = Math.max(16, 106 - (dispX - 1) * 32);
      if (path && area){
        const cx = px * 0.56, cy = 103;
        const curveD = `M14 106 Q${cx.toFixed(1)} ${cy} ${px.toFixed(1)} ${py.toFixed(1)}`;
        path.setAttribute('d', curveD);
        area.setAttribute('d', `${curveD} L${px.toFixed(1)} 106 Z`);
        if (rocket){
          const ang = Math.atan2(py - cy, Math.max(4, px - cx)) * 180 / Math.PI;
          rocket.setAttribute('transform', `translate(${px.toFixed(1)},${py.toFixed(1)}) rotate(${ang.toFixed(1)})`);
          if (flame){
            const flLen = 19 + Math.sin(now * 0.045) * 4.5;
            flame.setAttribute('points', `-12,0 -${flLen.toFixed(1)},-3.5 -${(flLen-3).toFixed(1)},0 -${flLen.toFixed(1)},3.5`);
          }
        }
      }
      if (autoStopVal >= 1.01 && autoStopVal < crashAt && (x >= autoStopVal || rawEl >= crashElMs) && !S.crashRound.autoCashing){
        S.crashRound.autoCashing = true;
        _finishCrashCashout(true, autoStopVal);
        return;
      }
      if (rawEl >= crashElMs){
        S.crashRound.active = false;
        playGameEffectSound('boom');
        if (stageBox) stageBox.classList.add('crashed-flash');
        if (rocket) rocket.setAttribute('opacity', '0');
        if (boom){
          boom.setAttribute('cx', px.toFixed(1)); boom.setAttribute('cy', py.toFixed(1));
          boom.setAttribute('r', '18'); boom.setAttribute('fill-opacity', '0.35'); boom.setAttribute('opacity', '1');
        }
        if (disp){ disp.textContent = crashAt.toFixed(2)+'x'; disp.style.color = '#EF4444'; }
        if (st) st.textContent = `КРАШ на x${crashAt.toFixed(2)}!`;
        if (btn) btn.textContent = 'Старт полёта';
        api('/api/games/crash/check', { method:'POST', body:JSON.stringify({ roundId:S.crashRound.roundId }) }).then((res)=>{
          if (res && res.finished) _applyCrashRoundOutcome(res);
          else loadGamesData().catch(()=>{});
        }).catch(()=>{});
        return;
      }
      S.crashRaf = requestAnimationFrame(step);
    };
    S.crashRaf = requestAnimationFrame(step);
  }catch(e){ toast(e.message,'err'); }
}

// ============================================================================
// TAB 4: SETTINGS (URBAN GIFTS Profile, Check-in Calendar, Gear Hub, Shop)
// ============================================================================
async function loadSettingsData(){
  const [ref, so] = await Promise.all([api('/api/referrals/my'), api('/api/stars/my-orders')]);
  S.referrals = ref;
  S.starsOrders = so.orders || [];
  saveUserCache();
}

function renderCalendarBlockHtml(){
  const u = S.user || {};
  const st = S.settings || {};
  const cal = st.calendar || {};
  if (cal.enabled === false) return '';
  const days = Array.isArray(cal.days) ? cal.days : [];
  if (!days.length) return '';
  const prog = u.calendarProgress || { claimedStep:0, claimedToday:false, todayActiveSec:0, todayTopupRub:0, todayGamesCount:0, todayGameBetStars:0 };
  const stepIdx = prog.claimedStep >= days.length ? 0 : Math.max(0, Number(prog.claimedStep || 0));
  const curDay = days[stepIdx];
  const reqs = [];
  if (curDay && !prog.claimedToday){
    if (Number(curDay.minTimeSec||0) > 0){
      const cur = Math.min(Number(curDay.minTimeSec), Number(prog.todayActiveSec||0));
      reqs.push({ lbl:'Время в приложении', cur:`${cur}с`, need:`${curDay.minTimeSec}с`, ok: Number(prog.todayActiveSec||0) >= Number(curDay.minTimeSec) });
    }
    if (Number(curDay.minTopupRub||0) > 0){
      const cur = Math.min(Number(curDay.minTopupRub), Number(prog.todayTopupRub||0));
      reqs.push({ lbl:'Пополнение сегодня', cur:`${fmtStars(cur)} ₽`, need:`${fmtStars(curDay.minTopupRub)} ₽`, ok: Number(prog.todayTopupRub||0) >= Number(curDay.minTopupRub) });
    }
    if (Number(curDay.minGamesCount||0) > 0){
      const cur = Math.min(Number(curDay.minGamesCount), Number(prog.todayGamesCount||0));
      reqs.push({ lbl:'Игр сегодня', cur:String(cur), need:String(curDay.minGamesCount), ok: Number(prog.todayGamesCount||0) >= Number(curDay.minGamesCount) });
    }
    if (Number(curDay.minGameBetStars||0) > 0){
      const cur = Math.min(Number(curDay.minGameBetStars), Number(prog.todayGameBetStars||0));
      reqs.push({ lbl:'Оборот ставок', cur:`${fmtStars(cur)} зв.`, need:`${fmtStars(curDay.minGameBetStars)} зв.`, ok: Number(prog.todayGameBetStars||0) >= Number(curDay.minGameBetStars) });
    }
  }
  const allMet = !prog.claimedToday && reqs.every(r=>r.ok);
  return `<div id="calendarCard" class="gcard col" style="gap:9px;border-color:rgba(77,124,255,.5)">
    <div class="between">
      <b class="row" style="gap:7px">${ic('calendar',17,'#4D7CFF')}<span>Календарь наград</span></b>
      <span class="badge b-gold">День ${prog.claimedToday ? Math.min(days.length, Number(prog.claimedStep||0)) : (stepIdx+1)} / ${days.length}</span>
    </div>
    <div class="cal-grid">
      ${days.map((d, i)=>{
        const done = i < Number(prog.claimedStep || 0);
        const cur = !prog.claimedToday && i === stepIdx;
        const rType = String(d.rewardType || 'STARS').toUpperCase();
        const rIc = rType === 'PREMIUM' ? ic('crown',16,'#FFD54F') : (rType === 'GIFT' ? ic('gift',16,'#5B87FF') : ic('star',16,'#FFD54F'));
        return `<div class="cal-day ${done?'done':(cur?'current':'')}">
          <span class="muted" style="font-size:10.5px;font-weight:700">День ${d.day}</span>
          ${rIc}
          <b style="font-size:11.5px;line-height:1.2">${esc(d.title||'Награда')}</b>
          ${done ? `<span class="badge" style="background:rgba(0,230,118,.18);color:#00E676">Забрано</span>` : (cur ? `<span class="badge" style="background:rgba(16,42,118,.55);color:#C7DCFF">Сегодня</span>` : `<span class="muted" style="font-size:10px">${ic('lock',11)}</span>`)}
        </div>`;
      }).join('')}
    </div>
    ${prog.claimedToday ? `
      <div class="gcard between" style="padding:8px 10px;border-color:rgba(0,230,118,.4);background:rgba(0,230,118,.08)">
        <span style="font-size:12.5px;color:#6EE7B7;font-weight:700">Награда за сегодня уже получена! Возвращайтесь завтра.</span>
        ${ic('check',16,'#00E676')}
      </div>
    ` : (curDay ? `<div class="col" style="gap:7px">
      ${reqs.length ? `<div class="col" style="gap:4px">
        <div class="muted" style="font-size:11px">Условия дня ${curDay.day}:</div>
        <div class="wrap" style="gap:6px">
          ${reqs.map(q=>`<span class="badge" style="background:${q.ok?'rgba(0,230,118,.16)':'rgba(148,163,184,.14)'};color:${q.ok?'#00E676':'var(--txt2)'};border:1px solid ${q.ok?'rgba(0,230,118,.45)':'var(--border)'}">${esc(q.lbl)}: ${esc(q.cur)} / ${esc(q.need)}</span>`).join('')}
        </div>
      </div>` : ''}
      <button class="btn ${allMet?'btn-emerald':'btn-cyan'} btn-sm" onclick="claimCalendarReward()">${ic('gift',15,allMet?'#03150B':'#EEF4FF')}<span>Забрать награду: ${esc(curDay.title||'Бонус')}</span></button>
    </div>` : '')}
  </div>`;
}

async function claimCalendarReward(){
  try{
    const r = await api('/api/calendar/claim', { method:'POST' });
    S.user = r.user;
    saveUserCache();
    syncTopGreetingBanner();
    const rw = r.reward || {};
    triggerWinCelebration('Награда календаря получена!', String(rw.title || 'Бонус зачислен'), 1.2);
    render();
  }catch(e){ toast((e&&e.message)||'Условия ещё не выполнены', 'err'); }
}

function renderSettingsScreen(stage){
  const u = S.user, st = S.settings || {};
  const stab = (S.settingsTab === 'shop') ? 'shop' : 'appearance';
  const stabIdx = stab === 'shop' ? 1 : 0;
  const refCode = (S.referrals && S.referrals.referralCode) || u.referralCode || '0000000';
  const disc = Number(st.premDiscountPct || 0);
  const s10 = st.premStars10d || 120, s30 = st.premStars30d || 240;
  const seasons = [
    ['snow', 'Новогодний снег', st.snowEnabled],
    ['halloween', 'Хэллоуин', st.halloweenEnabled],
    ['summer', 'Лето', st.summerEnabled],
    ['spring', 'Весна', st.springEnabled],
    ['autumn', 'Осень', st.autumnEnabled],
  ].filter(x=>x[2]);

  const sm = getPageSurroundMeta('settings');
  const setBodyHtml = `<div class="col" style="gap:${sm.gap}px">
    <div class="row" style="gap:8px">
      <button class="btn btn-cyan btn-sm" style="flex:1" onclick="openInventoryModal()">${ic('wallet',14,'#EEF4FF')}<span>Вывод / Инвентарь</span></button>
      <button class="btn btn-gold btn-sm" style="flex:1" onclick="openShopStarsWindow()">${ic('plus',14,'#110D00')}<span>Пополнить</span></button>
    </div>

    <div class="seg-box" id="setSeg">
      <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(${stabIdx*100}%)"></div>
      <button class="seg-btn ${stab==='appearance'?'active':''}" onclick="animateSegSwitch(this,0,()=>{S.settingsTab='appearance';render()})">${ic('sparkles',14)}<span>Оформление</span></button>
      <button class="seg-btn ${stab==='shop'?'active':''}" onclick="animateSegSwitch(this,1,()=>{S.settingsTab='shop';render()})">${ic('star',14)}<span>Магазин</span></button>
    </div>

    ${stab==='appearance' ? `
      <div class="col" style="gap:10px">
        <div class="gcard col" style="gap:8px">
          <b class="row" style="gap:6px">${ic('palette',15,'#4D7CFF')}<span>Тема приложения</span></b>
          <div class="seg-box">
            <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(${S.localTheme==='light'?'100%':'0%'})"></div>
            <button class="seg-btn ${S.localTheme==='dark'?'active':''}" onclick="animateSegSwitch(this,0,()=>{S.localTheme='dark';localStorage.setItem('carbonup_theme','dark');applyThemeAndGlass()},0)">Тёмная</button>
            <button class="seg-btn ${S.localTheme==='light'?'active':''}" onclick="animateSegSwitch(this,1,()=>{S.localTheme='light';localStorage.setItem('carbonup_theme','light');applyThemeAndGlass()},0)">Светлая</button>
          </div>
        </div>
        <label class="gcard between" style="cursor:pointer"><div class="col" style="gap:2px;flex:1"><b class="row" style="gap:6px">${ic('sparkles',15,'#5B87FF')}<span>Жидкое стекло</span></b><div class="muted">${st.forceDisableGlassMiniApp?'Принудительно отключено админом':'Полупрозрачное размытие панелей'}</div></div>${renderToggleHtml(`onchange="S.localGlassOn=this.checked;localStorage.setItem('carbonup_glass',this.checked?'1':'0');applyThemeAndGlass()"`, S.localGlassOn&&!st.forceDisableGlassMiniApp, st.forceDisableGlassMiniApp)}</label>
        ${seasons.length ? `<div class="muted">Сезонные эффекты:</div>` + seasons.map(([k,lbl])=>`<label class="gcard between" style="cursor:pointer"><b class="row" style="gap:7px">${ic('sparkles',14,'#5B87FF')}<span>${lbl}</span></b>${renderToggleHtml(`onchange="toggleSeason('${k}',this.checked)"`, S.localSeasons[k]!==false)}</label>`).join('') : ''}
      </div>
    ` : `
      <div class="col" style="gap:10px">
        <div class="gcard pressable between" style="border-color:rgba(77,124,255,.5)" onclick="openShopStarsWindow()">
          <div class="row" style="gap:10px">
            ${ic('star',22,'#FFD54F')}
            <div><b>Пополнение звёзд</b><div class="muted">Оплата звёздами Telegram и TON / GRAM</div></div>
          </div>
          ${ic('arrowR',16,'#4D7CFF')}
        </div>

        ${u.isPremium ? `<div class="gcard between" style="border-color:rgba(255,193,7,.5)">
          <div><b class="row" style="gap:6px">${ic('gift',15,'#FFD54F')}<span>Ежедневный бонус Premium</span></b><div class="muted">Забирайте +3 зв. каждый день!</div></div>
          <button class="btn btn-gold btn-sm" onclick="claimDailyStarsBanner(this)">+3 зв.</button>
        </div>`:''}

        ${renderCalendarBlockHtml()}

        <div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.5)">
          <div class="between">
            <div class="row" style="gap:8px">${ic('crown',20,'#FFD54F')}<div>
              <div class="row" style="gap:6px"><b>URBAN GIFTS Premium</b>${disc>0?`<span class="badge b-gold">-${disc}%</span>`:''}<button type="button" class="icon-circle" style="width:24px;height:24px;font-size:12px;font-weight:900" onclick="openPremiumHelpModal()">?</button></div>
              <div class="muted">${u.isPremium?'Подписка активна • продлить':'Бонус +3 зв./день, цветной ник и приоритет'}</div>
            </div></div>
          </div>
          <div class="row" style="gap:8px">
            <button class="btn btn-gold btn-sm" style="flex:1" onclick="buyPremByStars(10)">10 дн. (${s10} зв.)</button>
            <button class="btn btn-gold btn-sm" style="flex:1" onclick="buyPremByStars(30)">30 дн. (${s30} зв.)</button>
          </div>
        </div>

        <div class="gcard col" style="gap:9px;border-color:rgba(77,124,255,.4)">
          <div class="between">
            <b class="row" style="gap:6px">${ic('users',16,'#4D7CFF')}<span>Реферальная программа</span></b>
            <button class="icon-circle" style="width:28px;height:28px;font-weight:900" onclick="openReferralHelpModal()">?</button>
          </div>
          <div class="muted">Ваш 7-значный реферальный код:</div>
          <div class="digit-boxes">${String(refCode).padEnd(7,'0').slice(0,7).split('').map(d=>`<div class="digit-box">${esc(d)}</div>`).join('')}</div>
          <div class="row" style="gap:8px">
            <button class="btn btn-ghost btn-sm" style="flex:1" onclick="navigator.clipboard?.writeText('${esc(refCode)}');toast('Код скопирован')">${ic('copy',14)}<span>Скопировать</span></button>
            <button class="btn btn-cyan btn-sm" style="flex:1" onclick="openMyReferralsModal()">${ic('users',14,'#EEF4FF')}<span>Рефералы (${(S.referrals&&S.referrals.invitedCount)||0})</span></button>
          </div>
          <div class="muted">Заработано: <b>${fmtStars(u.referralEarnedStars)} зв.</b></div>
          ${!u.referredById ? `<div class="field-col">${renderFieldLabel('Код друга (7 цифр)')}<div class="row"><input id="refApplyInp" class="inp" maxlength="7" placeholder="Введите код друга"/><button class="btn btn-cyan btn-sm" onclick="applyReferralCode()">OK</button></div></div>` : ''}
        </div>
      </div>
    `}

    ${renderAdZone('settings','BETWEEN')}
  </div>`;

  stage.innerHTML = `<div class="screen-scroll with-settings-header screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('settings')}
    ${renderAdZone('settings','TOP')}

    <div class="gcard col" style="padding:15px;gap:12px">
      <div class="row" style="gap:12px;align-items:center">
        ${renderAvatarHtml(u, 62, false)}
        <div class="col" style="flex:1;min-width:0;gap:3px">
          <span style="font-size:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${renderNickHtml(u.firstName||u.login, u.nickColor1, u.nickColor2)}</span>
          <div class="row" style="gap:6px;flex-wrap:wrap"><span class="muted">@${esc(u.login)}</span>${renderRoleBadgeHtml(u)}</div>
        </div>
      </div>
      <div class="wrap" style="gap:6px">
        <span class="badge b-gold">${ic('star',12,'#FFD54F')} ${fmtStars(u.stars)}</span>
        ${u.isPremium ? `<span class="badge b-prem">${ic('crown',12,'#FFD54F')} ${u.isPremiumLifetime?'VIP Навсегда':'PREMIUM'}</span>` : ''}
      </div>
    </div>

    ${renderAdZone('settings','AFTER_HEADER')}
    ${renderAdAwareBody('settings', setBodyHtml)}
    ${renderAdZone('settings','BOTTOM')}
  </div>`;
}
function toggleSeason(k, v){ S.localSeasons[k]=v; localStorage.setItem('carbonup_seasons', JSON.stringify(S.localSeasons)); startSeasonalRenderer(); }

function triggerGearSettingsHub(){
  const btn = document.getElementById('settingsGearBtn');
  if (btn) btn.classList.add('rotated');
  setTimeout(()=>{
    openSettingsHubOverlay(S.settingsHubSection || 'profile', btn ? { currentTarget: btn } : null);
  }, 150);
}

const HUB_SECS = [
  { key:'profile', lbl:'Профиль', ic:'user' },
  { key:'account', lbl:'Аккаунт', ic:'shield' },
  { key:'appearance', lbl:'Оформление', ic:'sparkles' },
  { key:'privacy', lbl:'Приватность', ic:'lock' },
];

function _hubOriginForElement(stageEl, srcEl){
  if (!stageEl || !srcEl || !srcEl.getBoundingClientRect) return { ox:'50%', oy:'0%' };
  const sr = stageEl.getBoundingClientRect();
  const br = srcEl.getBoundingClientRect();
  const x = Math.max(8, Math.min(sr.width - 8, (br.left + br.width/2) - sr.left));
  const y = Math.max(0, Math.min(sr.height - 8, (br.top + br.height/2) - sr.top));
  return { ox: Math.round(x) + 'px', oy: Math.round(y) + 'px' };
}

function renderSettingsHubContent(stageEl, originEl=null){
  if (!stageEl) return;
  const u = S.user || {}, st = S.settings || {};
  const sec = S.settingsHubSection || 'profile';
  const org = _hubOriginForElement(stageEl, originEl || document.querySelector(`#hubSegBox .seg-btn[data-sec="${sec}"]`));
  stageEl.style.setProperty('--ox', org.ox);
  stageEl.style.setProperty('--oy', org.oy);
  stageEl.classList.remove('droplet-stage');
  void stageEl.offsetWidth;
  stageEl.classList.add('droplet-stage');

  let html = '';
  if (sec === 'profile'){
    const fn = window._hubDraftName != null ? window._hubDraftName : (u.firstName || '');
    const c1 = window._hubC1 != null ? window._hubC1 : (u.nickColor1 || '');
    const c2 = window._hubC2 != null ? window._hubC2 : (u.nickColor2 || '');
    html = `<div class="col" style="gap:11px">
      <div class="gcard row" style="gap:12px;align-items:center">
        ${renderAvatarHtml(u, 54, false)}
        <div class="col" style="gap:2px;flex:1;min-width:0">
          <b>Имя и цвет ника</b>
          <div class="muted">Фото профиля синхронизируется автоматически из привязанного Telegram</div>
        </div>
      </div>
      <div class="gcard" style="text-align:center;font-size:19px;padding:14px">${renderNickHtml((fn||'').trim() || u.login, c1, c2)}</div>
      <div class="gcard col" style="gap:9px">
        <div class="field-col">${renderFieldLabel('Ваше имя')}<input id="enFirst" class="inp" maxlength="40" placeholder="Введите имя" value="${esc(fn)}" oninput="window._hubDraftName=this.value"/></div>
        <div class="muted" style="font-size:11.5px">Цвет / начало градиента ника:</div>
        <div class="wrap">${NICK_SWATCHES.map(sw=>`<button class="chip ${c1===sw[0]?'active':''}" onclick="window._setHubNickC(1,'${sw[0]}')" style="border-color:${sw[0]||'var(--border)'}">${sw[0]?`<span style="width:12px;height:12px;border-radius:50%;background:${sw[0]};display:inline-block"></span>`:''}${esc(sw[1])}</button>`).join('')}</div>
        <div class="muted" style="font-size:11.5px">Конец градиента (2-цветный перелив):</div>
        <div class="wrap">${NICK_SWATCHES.map(sw=>`<button class="chip ${c2===sw[0]?'active':''}" onclick="window._setHubNickC(2,'${sw[0]}')">${sw[0]?`<span style="width:12px;height:12px;border-radius:50%;background:${sw[0]};display:inline-block"></span>`:''}${sw[0]?esc(sw[1]):'Однотонный'}</button>`).join('')}</div>
        <button class="btn btn-cyan" onclick="window._saveHubProfile()">Сохранить профиль</button>
      </div>
    </div>`;
  } else if (sec === 'account'){
    html = `<div class="col" style="gap:10px">
      <div class="gcard col" style="gap:8px">
        <div class="between"><span class="muted">Логин</span><b>@${esc(u.login)}</b></div>
        <div class="between"><span class="muted">Telegram</span><b>${u.tgUserId ? ((u.tgUsername?'@'+esc(u.tgUsername)+' • ':'')+'ID '+u.tgUserId) : 'Не привязан'}</b></div>
        <div class="between"><span class="muted">Код безопасности</span><code style="color:var(--cyan);font-size:15px;font-weight:900">${esc(u.securityCode||'—')}</code></div>
        <div class="between"><span class="muted">Предупреждения</span><button class="badge" style="background:rgba(239,68,68,.18);color:#FCA5A5;border:1px solid rgba(239,68,68,.4)" onclick="openMyWarningsModal()">${ic('alert',12,'#FCA5A5')} ${u.warningCount||0}/3</button></div>
      </div>
      <button class="btn btn-ghost between" onclick="openNoticesModal()"><span class="row" style="gap:8px">${ic('bell',16,'#4D7CFF')}<span>Уведомления</span></span>${S.unseenNoticeCount>0?`<span class="badge b-gold">${S.unseenNoticeCount} новых</span>`:`<span class="muted">Открыть</span>`}</button>
      ${u.tgUserId
        ? `<button class="btn btn-danger" onclick="unlinkTg().then(()=>renderSettingsHubContent(document.getElementById('settingsHubStage')))">Отвязать Telegram</button>`
        : `<button class="btn btn-cyan" onclick="closeSettingsHubOverlay();startTgTwoCodeAuth('LINK')">${ic('telegram',16,'#EEF4FF')}<span>Привязать Telegram</span></button>`}
      <button class="btn btn-danger" onclick="closeSettingsHubOverlay();doLogout()">Выйти из аккаунта</button>
    </div>`;
  } else if (sec === 'appearance'){
    const seasons = [
      ['snow', 'Новогодний снег', st.snowEnabled],
      ['halloween', 'Хэллоуин', st.halloweenEnabled],
      ['summer', 'Лето', st.summerEnabled],
      ['spring', 'Весна', st.springEnabled],
      ['autumn', 'Осень', st.autumnEnabled],
    ].filter(x=>x[2]);
    html = `<div class="col" style="gap:10px">
      <div class="gcard col" style="gap:8px">
        <b>Тема приложения</b>
        <div class="seg-box">
          <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(${S.localTheme==='light'?'100%':'0%'})"></div>
          <button class="seg-btn ${S.localTheme==='dark'?'active':''}" onclick="animateSegSwitch(this,0,()=>{S.localTheme='dark';localStorage.setItem('carbonup_theme','dark');applyThemeAndGlass()},0)">Тёмная</button>
          <button class="seg-btn ${S.localTheme==='light'?'active':''}" onclick="animateSegSwitch(this,1,()=>{S.localTheme='light';localStorage.setItem('carbonup_theme','light');applyThemeAndGlass()},0)">Светлая</button>
        </div>
      </div>
      <label class="gcard between" style="cursor:pointer"><div class="col" style="gap:2px;flex:1"><b>Жидкое стекло</b><div class="muted">${st.forceDisableGlassMiniApp?'Принудительно отключено админом':'Полупрозрачное размытие панелей'}</div></div>${renderToggleHtml(`onchange="S.localGlassOn=this.checked;localStorage.setItem('carbonup_glass',this.checked?'1':'0');applyThemeAndGlass()"`, S.localGlassOn&&!st.forceDisableGlassMiniApp, st.forceDisableGlassMiniApp)}</label>
      ${seasons.length ? `<div class="muted">Сезонные эффекты:</div>` + seasons.map(([k,lbl])=>`<label class="gcard between" style="cursor:pointer"><b>${lbl}</b>${renderToggleHtml(`onchange="toggleSeason('${k}',this.checked)"`, S.localSeasons[k]!==false)}</label>`).join('') : ''}
    </div>`;
  } else {
    html = `<div class="col" style="gap:10px">
      <div class="gcard col" style="gap:8px">
        <label class="between"><span>Показывать статус «В сети»</span>${renderToggleHtml(`onchange="saveProfilePatch({privacyOnline:this.checked})"`, u.privacyOnline)}</label>
        <label class="between"><span>Уведомления о выводах в Telegram</span>${renderToggleHtml(`onchange="saveProfilePatch({notifyWithdrawalsTg:this.checked})"`, u.notifyWithdrawalsTg)}</label>
        <label class="between"><span>Уведомления поддержки в Telegram</span>${renderToggleHtml(`onchange="saveProfilePatch({notifySupportTg:this.checked})"`, u.notifySupportTg)}</label>
        <label class="between"><span>Уведомления поддержки в приложении</span>${renderToggleHtml(`onchange="saveProfilePatch({notifySupportApp:this.checked})"`, u.notifySupportApp!==false)}</label>
        ${(u.isAdmin||u.isModerator||u.permissions?.canHideRoleBadge)?`<label class="between"><span>Скрывать бейдж роли в профиле</span>${renderToggleHtml(`onchange="saveProfilePatch({hideRolePrefix:this.checked})"`, u.hideRolePrefix)}</label>`:''}
      </div>
      <div class="gcard col" style="gap:8px">
        <b>Смена пароля</b>
        <div class="field-col">${renderFieldLabel('Текущий пароль')}<input id="pwOld" type="password" class="inp" placeholder="Введите текущий пароль"/></div>
        <div class="field-col">${renderFieldLabel('Новый пароль (от 4 символов)')}<input id="pwNew" type="password" class="inp" placeholder="Введите новый пароль"/></div>
        <button class="btn btn-cyan" onclick="changeMyPassword()">Обновить пароль</button>
      </div>
    </div>`;
  }
  stageEl.innerHTML = html;
  bindFloatingInteractiveControls(stageEl);
}

window._setHubNickC = (slot, hex)=>{
  if (slot === 1) window._hubC1 = hex;
  else window._hubC2 = hex;
  renderSettingsHubContent(document.getElementById('settingsHubStage'));
};
window._saveHubProfile = async ()=>{
  const fnEl = document.getElementById('enFirst');
  const firstName = fnEl ? fnEl.value : (window._hubDraftName || '');
  await saveProfilePatch({
    firstName,
    nickColor1: window._hubC1 ?? (S.user?.nickColor1 || ''),
    nickColor2: window._hubC2 ?? (S.user?.nickColor2 || ''),
  });
  renderSettingsHubContent(document.getElementById('settingsHubStage'));
  render();
};

function switchSettingsHubSection(secKey, evt=null){
  S.settingsHubSection = secKey;
  const seg = document.getElementById('hubSegBox');
  if (seg){
    const idx = Math.max(0, HUB_SECS.findIndex(x=>x.key===secKey));
    const thumb = seg.querySelector('.seg-thumb');
    if (thumb) thumb.style.transform = `translateX(${idx*100}%)`;
    seg.querySelectorAll('.seg-btn').forEach(b=>b.classList.toggle('active', b.getAttribute('data-sec')===secKey));
  }
  const srcBtn = evt && evt.currentTarget ? evt.currentTarget : document.querySelector(`#hubSegBox .seg-btn[data-sec="${secKey}"]`);
  renderSettingsHubContent(document.getElementById('settingsHubStage'), srcBtn);
}

function openSettingsHubOverlay(initialSec='profile', evt=null){
  closeModal(true);
  S.settingsHubSection = HUB_SECS.some(x=>x.key===initialSec) ? initialSec : 'profile';
  const u = S.user || {};
  window._hubDraftName = u.firstName || '';
  window._hubC1 = u.nickColor1 || '';
  window._hubC2 = u.nickColor2 || '';

  let el = document.getElementById('settingsHubOverlay');
  if (!el){
    el = document.createElement('div');
    el.id = 'settingsHubOverlay';
    el.className = 'settings-hub-fs';
    document.body.appendChild(el);
  }
  const idx = Math.max(0, HUB_SECS.findIndex(x=>x.key===S.settingsHubSection));
  el.innerHTML = `<div class="modal-hdr" style="padding:12px 16px">
      <b class="row" style="gap:8px;font-size:17px">${ic('settings',18,'#4D7CFF')}<span>Настройки</span></b>
      <button class="icon-circle" onclick="closeSettingsHubOverlay()">${ic('close',16)}</button>
    </div>
    <div style="padding:10px 14px 4px;flex-shrink:0">
      <div class="seg-box" id="hubSegBox">
        <div class="seg-thumb" style="width:calc(25% - 3px);transform:translateX(${idx*100}%)"></div>
        ${HUB_SECS.map(sc=>`<button class="seg-btn ${S.settingsHubSection===sc.key?'active':''}" data-sec="${sc.key}" style="padding:9px 4px;font-size:11.5px;gap:4px" onclick="switchSettingsHubSection('${sc.key}',event)">${ic(sc.ic,13)}<span>${sc.lbl}</span></button>`).join('')}
      </div>
    </div>
    <div id="settingsHubStage" class="modal-body" style="padding:10px 14px 28px"></div>`;
  bindFloatingInteractiveControls(el);
  renderSettingsHubContent(document.getElementById('settingsHubStage'), evt && evt.currentTarget ? evt.currentTarget : null);
  syncTgBackButton();
}

function openEditNameModal(){ openSettingsHubOverlay('profile'); }
function openAccountModal(){ openSettingsHubOverlay('account'); }
function openAppearanceModal(){ openSettingsHubOverlay('appearance'); }
function openPrivacyModal(){ openSettingsHubOverlay('privacy'); }

async function changeMyPassword(){
  const oldPassword = document.getElementById('pwOld').value;
  const newPassword = document.getElementById('pwNew').value;
  if (!newPassword || newPassword.length < 4) return toast('Новый пароль от 4 символов','err');
  await saveProfilePatch({ oldPassword, newPassword });
  document.getElementById('pwOld').value = '';
  document.getElementById('pwNew').value = '';
}

async function openMyWarningsModal(){
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b class="row" style="gap:6px">${ic('alert',15,'#FCA5A5')}<span>Мои предупреждения</span></b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div id="warningsModalBody" class="modal-body col" style="gap:8px"><div class="muted" style="text-align:center;padding:24px">Загрузка предупреждений...</div></div></div>`);
  try{
    const r = await api('/api/warnings');
    const list = r.warnings || [];
    const body = document.getElementById('warningsModalBody');
    if (body){
      body.innerHTML = !list.length ? '<div class="muted" style="text-align:center;padding:20px">У вас нет активных предупреждений</div>' : list.map(w=>`
        <div class="gcard col" style="gap:4px;border-color:rgba(239,68,68,.38)">
          <div class="between"><b>${esc(w.issuer||'Администратор')}</b><span class="muted">${fmtDateTime(w.createdAt)}</span></div>
          <div>${esc(w.reason)}</div>
        </div>
      `).join('');
    }
  }catch(e){
    const body = document.getElementById('warningsModalBody');
    if (body) body.innerHTML = `<div class="muted" style="color:#FCA5A5;text-align:center;padding:20px">${esc(e.message||'Ошибка загрузки')}</div>`;
  }
}

function openReferralHelpModal(){
  const pct = Number((S.settings && S.settings.referralCommissionPct) ?? 15);
  openModal(`<div class="modal-dialog">
    <div class="modal-hdr"><b class="row" style="gap:6px">${ic('users',15,'#4D7CFF')}<span>Реферальная программа</span></b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:9px;line-height:1.45">
      <div class="gcard col" style="gap:4px"><b>1. Бонус 5 ₽ за друга</b><div class="muted">Друг указывает ваш 7-значный код при регистрации или в Магазине. Когда он пополнит баланс на сумму от <b>10 ₽</b>, вы разово получите <b>5 ₽ звёздами</b>.</div></div>
      <div class="gcard col" style="gap:4px"><b>2. Кешбэк +${pct}% с пополнений</b><div class="muted">Вы также получаете <b>+${pct}%</b> звёздами с каждого пополнения приглашённых друзей.</div></div>
    </div></div>`);
}
function openPremiumHelpModal(){
  openModal(`<div class="modal-dialog">
    <div class="modal-hdr"><b class="row" style="gap:6px">${ic('crown',15,'#FFD54F')}<span>Что даёт URBAN GIFTS Premium</span></b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:9px;line-height:1.45">
      <div class="gcard col" style="gap:4px;border-color:rgba(255,193,7,.4)"><b style="color:var(--gold)">1. +3 зв. каждый день</b><div class="muted">Каждый день забирайте +3 зв. кнопкой в верхнем плавающем баннере.</div></div>
      <div class="gcard col" style="gap:4px;border-color:rgba(255,193,7,.4)"><b style="color:var(--gold)">2. Градиентный ник и VIP-значок</b><div class="muted">Настраивайте 2-цветный перелив ника в профиле.</div></div>
      <div class="gcard col" style="gap:4px;border-color:rgba(239,68,68,.4)"><b style="color:var(--gold)">3. Приоритет в поддержке</b><div class="muted">Ваши обращения и жалобы всегда поднимаются наверх очереди.</div></div>
    </div></div>`);
}
function openMyReferralsModal(){
  const list = (S.referrals && S.referrals.referrals) || [];
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Приглашённые друзья (${list.length})</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:8px">
      ${!list.length ? '<div class="muted" style="text-align:center;padding:22px">Вы ещё никого не пригласили</div>' : list.map(rf=>`
        <div class="gcard between"><div><b>${esc(rf.fullName||rf.login)}</b><div class="muted">@${esc(rf.login)}</div></div><span class="badge b-gold">+${fmtStars(rf.earnedFromUser||0)} зв.</span></div>
      `).join('')}
    </div></div>`);
}

async function saveProfilePatch(patch){
  try{
    const r = await api('/api/profile/update', { method:'POST', body:JSON.stringify(patch) });
    S.user = r.user; saveUserCache(); syncTopGreetingBanner(); toast('Сохранено');
  }catch(e){ toast(e.message,'err'); }
}
async function buyPremByStars(days){ try{ const r=await api('/api/shop/buy-premium-stars',{method:'POST',body:JSON.stringify({days})}); S.user=r.user; saveUserCache(); syncTopGreetingBanner(); render(); triggerWinCelebration(`Premium ${days} дн. активирован!`, 'Подписка подключена', 1.2); }catch(e){ toast(e.message,'err'); } }
async function applyReferralCode(){ try{ const r=await api('/api/referrals/apply',{method:'POST',body:JSON.stringify({code:document.getElementById('refApplyInp').value})}); S.user=r.user; await loadSettingsData(); render(); toast('Реферальный код активирован'); }catch(e){ toast(e.message,'err'); } }
async function unlinkTg(){ const r=await api('/api/tg-auth/unlink',{method:'POST'}); S.user=r.user; saveUserCache(); render(); toast('Telegram отвязан'); }
async function doLogout(){
  await api('/api/logout',{method:'POST'}).catch(()=>{});
  localStorage.removeItem('carbonup_ma_token');
  S.token=''; S.user=null;
  const tbh = document.getElementById('topBannerHost'); if (tbh) tbh.innerHTML='';
  render();
}

function openShopStarsWindow(){
  const st = S.settings || {};
  const disStars = !!st.payStarsDisabledTg;
  const disTon = !!st.payGramDisabledTg;
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Пополнение баланса</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      ${!disStars?`<div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.45)">
        <b class="row" style="gap:7px">${ic('star',18,'#FFD54F')}<span>Звёздами</span></b>
        <div class="field-col">${renderFieldLabel('Сумма (stars)')}<div class="row"><input id="xtrAmtInp" type="number" class="inp" value="100" min="5"/><button class="btn btn-gold" onclick="payByTgStars()">Оплатить</button></div></div>
        <div class="wrap">${[50,150,500,1000].map(v=>`<button class="chip" onclick="document.getElementById('xtrAmtInp').value=${v}">${v} stars</button>`).join('')}</div>
      </div>`:''}
      ${!disTon?`<div class="gcard col" style="gap:8px;border-color:rgba(77,124,255,.5)">
        <b class="row" style="gap:7px">${ic('wallet',18,'#4D7CFF')}<span>TON / GRAM</span></b>
        <div class="field-col">${renderFieldLabel('Сумма в рублях (₽)')}<div class="row"><input id="tonRubInp" type="number" class="inp" value="150" min="0.01" step="any"/><button class="btn btn-cyan" onclick="payByTon()">Оплатить</button></div></div>
        <div class="wrap">${[100,300,500,1000].map(v=>`<button class="chip" onclick="document.getElementById('tonRubInp').value=${v}">${v} ₽</button>`).join('')}</div>
      </div>`:''}
    </div></div>`);
}

function _markCheckoutPaid(msgTitle, msgSub){
  if (S._tonAutoTimer){ clearInterval(S._tonAutoTimer); S._tonAutoTimer = null; }
  const fs = document.getElementById('checkoutFsOverlay');
  if (!fs){
    triggerWinCelebration(msgTitle, msgSub, 1.3);
    return;
  }
  fs.classList.add('paid');
  const body = document.getElementById('checkoutFsBody');
  if (body){
    body.innerHTML = `<div class="col" style="gap:14px;align-items:center;text-align:center;margin:auto 0;padding:18px 8px">
      ${heroArt('paid')}
      <div style="font-size:22px;font-weight:900;color:#ECFDF5">${esc(msgTitle)}</div>
      <div style="font-size:14.5px;color:#A7F3D0">${esc(msgSub)}</div>
      <button class="btn btn-emerald" style="width:100%;max-width:340px;margin-top:8px" onclick="closeCheckoutOverlay()">Готово</button>
    </div>`;
  }
  playSuccessChime();
}

function payViaTgWallet(){
  const r = S._checkoutTonOrder;
  if (!r) return;
  const rel = String(r.tgWalletUrl || '');
  const full = rel.startsWith('http') ? rel : (window.location.origin + rel);
  if (tgApp && tgApp.openLink){ tgApp.openLink(full); return; }
  window.open(full, '_blank');
}

function openCheckoutOverlay(mode, r){
  closeModal(true);
  if (S._tonAutoTimer){ clearInterval(S._tonAutoTimer); S._tonAutoTimer = null; }
  S._checkoutTonOrder = r;
  const old = document.getElementById('checkoutFsOverlay'); if (old) old.remove();
  const el = document.createElement('div');
  el.id = 'checkoutFsOverlay';
  el.className = 'checkout-fs';

  if (mode === 'STARS'){
    const xtrAmt = r.starsAmount || 100;
    const cred = r.creditedStars || xtrAmt;
    el.innerHTML = `<div class="modal-hdr" style="border-color:rgba(255,255,255,.12)">
        <b class="row" style="gap:8px">${ic('star',18,'#FFD54F')}<span>Оплата звёздами #${esc(r.payCode)}</span></b>
        <button class="icon-circle" onclick="closeCheckoutOverlay()">${ic('close',16)}</button>
      </div>
      <div id="checkoutFsBody" class="modal-body col" style="gap:14px">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
          <div class="checkout-card col" style="gap:4px">
            <span class="muted">Получаешь</span>
            <b style="font-size:21px;color:#FFD54F">+${fmtStars(cred)} зв.</b>
          </div>
          <div class="checkout-card col" style="gap:4px">
            <span class="muted">Платишь</span>
            <b style="font-size:21px;color:#F8FAFC">${xtrAmt} stars</b>
          </div>
        </div>
        <div class="checkout-card col" style="gap:8px">
          <div style="font-weight:800">Безопасная оплата в Telegram</div>
          <div class="muted">Нажмите кнопку ниже для подтверждения платежа. Зачисление происходит мгновенно после оплаты.</div>
        </div>
        <button class="btn btn-cyan" style="font-weight:900" onclick="triggerStarsCheckoutPay()">${ic('star',17,'#EEF4FF')}<span>Оплатить ${xtrAmt} stars</span></button>
        <button class="btn btn-ghost" onclick="refreshStarsCheckoutBalance()">Проверить баланс</button>
      </div>`;
    window.triggerStarsCheckoutPay = ()=>{
      if (tgApp && tgApp.openInvoice && r.invoiceUrl){
        tgApp.openInvoice(r.invoiceUrl, async (status)=>{
          if (status === 'paid'){
            const b = await api('/api/bootstrap', { method:'POST', body:JSON.stringify({}) });
            if (b.user){ S.user = b.user; saveUserCache(); syncTopGreetingBanner(); }
            _markCheckoutPaid('Оплата Stars прошла!', `+${fmtStars(cred)} зв. зачислены на баланс`);
          }
        });
      } else if (r.invoiceUrl){
        window.open(r.invoiceUrl, '_blank');
      } else {
        toast('Счёт создан: ' + r.payCode);
      }
    };
    window.refreshStarsCheckoutBalance = async ()=>{
      const prev = Number(S.user?.stars || 0);
      const b = await api('/api/bootstrap', { method:'POST', body:JSON.stringify({}) });
      if (b.user){ S.user = b.user; saveUserCache(); syncTopGreetingBanner(); }
      if (Number(S.user?.stars || 0) > prev) _markCheckoutPaid('Баланс пополнен!', `+${fmtStars(cred)} зв. на вашем счёте`);
      else toast('Ожидание подтверждения оплаты в Telegram...');
    };
  } else {
    const tonAmt = r.tonAmount || r.gramAmount;
    el.innerHTML = `<div class="modal-hdr" style="border-color:rgba(255,255,255,.12)">
        <b class="row" style="gap:8px">${ic('wallet',18,'#4D7CFF')}<span>Оплата TON / GRAM #${r.orderId}</span></b>
        <button class="icon-circle" onclick="closeCheckoutOverlay()">${ic('close',16)}</button>
      </div>
      <div id="checkoutFsBody" class="modal-body col" style="gap:12px">
        <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px">
          <div class="checkout-card col" style="gap:3px;padding:10px">
            <span class="muted" style="font-size:11px">Получаешь</span>
            <b style="font-size:15px;color:#FFD54F">+${fmtStars(r.creditedStars)} зв.</b>
          </div>
          <div class="checkout-card col" style="gap:3px;padding:10px">
            <span class="muted" style="font-size:11px">Платишь ₽</span>
            <b style="font-size:15px;color:#F8FAFC">${fmtStars(r.rubAmount)} ₽</b>
          </div>
          <div class="checkout-card col" style="gap:3px;padding:10px">
            <span class="muted" style="font-size:11px">TON / GRAM</span>
            <b style="font-size:15px;color:#8FB2FF">${tonAmt}</b>
          </div>
        </div>

        <div class="checkout-card col" style="gap:9px">
          <div class="between" style="gap:8px">
            <div class="col" style="gap:2px;min-width:0;flex:1"><span class="muted">Кошелёк получателя</span><code style="font-size:12px;word-break:break-all">${esc(r.walletAddress)}</code></div>
            <button class="btn btn-ghost btn-sm" onclick="navigator.clipboard?.writeText('${esc(r.walletAddress)}');toast('Кошелёк скопирован')">${ic('copy',14)}</button>
          </div>
          <div class="between" style="gap:8px">
            <div class="col" style="gap:2px;min-width:0;flex:1"><span class="muted">Обязательный комментарий</span><code style="font-size:14px;font-weight:900;color:#8FB2FF">${esc(r.comment)}</code></div>
            <button class="btn btn-ghost btn-sm" onclick="navigator.clipboard?.writeText('${esc(r.comment)}');toast('Комментарий скопирован')">${ic('copy',14)}</button>
          </div>
        </div>

        <div class="col" style="gap:8px">
          <a class="btn btn-cyan" style="font-weight:900" href="${esc(r.tonkeeperUrl)}" target="_blank">Tonkeeper</a>
          <button class="btn btn-cyan" style="font-weight:900" onclick="payViaTgWallet()">Telegram кошелек</button>
          <a class="btn btn-cyan" style="font-weight:900" href="${esc(r.gramOpenUrl)}" target="_blank">GRAM кошелек</a>
        </div>

        <button class="btn btn-emerald" onclick="verifyTonOrder(${r.orderId})">Проверить оплату</button>
        ${r.sandbox?`<button class="btn btn-gold btn-sm" onclick="simSandboxTon(${r.orderId})">Тестовая оплата (Sandbox)</button>`:''}
        <div id="tonAutoPollStatus" class="muted" style="text-align:center;font-size:12px">Ожидаем подтверждение перевода в сети TON...</div>
      </div>`;

    S._tonAutoTimer = setInterval(async ()=>{
      if (!document.getElementById('tonAutoPollStatus')){
        clearInterval(S._tonAutoTimer); S._tonAutoTimer = null; return;
      }
      try{
        const res = await api(`/api/crypto/orders/${r.orderId}/verify`, { method:'POST' });
        if (res.paid){
          S.user = res.user; saveUserCache(); syncTopGreetingBanner();
          _markCheckoutPaid('Оплата TON зачислена!', res.message || `+${fmtStars(r.creditedStars)} зв. начислены`);
        }
      }catch(_){}
    }, 3500);
  }

  document.body.appendChild(el);
  syncTgBackButton();
}

async function payByTgStars(){
  try{
    const xtr = Number(document.getElementById('xtrAmtInp').value || 100);
    const r = await api('/api/stars/create-order', { method:'POST', body:JSON.stringify({ itemKind:'STARS', starsAmount:xtr }) });
    openCheckoutOverlay('STARS', r);
  }catch(e){ toast(e.message,'err'); }
}
async function payByTon(){
  try{
    const rubAmount = Number(document.getElementById('tonRubInp')?.value || 150);
    const r = await api('/api/crypto/create-order', { method:'POST', body:JSON.stringify({ itemKind:'STARS', rubAmount }) });
    openCheckoutOverlay('TON', r);
  }catch(e){ toast(e.message,'err'); }
}
async function verifyTonOrder(oid){
  const r = await api(`/api/crypto/orders/${oid}/verify`, { method:'POST' });
  if (r.paid){
    S.user=r.user; saveUserCache(); syncTopGreetingBanner();
    _markCheckoutPaid('Оплата TON зачислена!', r.message);
  } else toast(r.message);
}
async function simSandboxTon(oid){
  const r = await api(`/api/crypto/orders/${oid}/sandbox-sim`, { method:'POST' });
  if (r.paid){
    S.user=r.user; saveUserCache(); syncTopGreetingBanner();
    _markCheckoutPaid('Тестовая оплата прошла!', r.message);
  }
}

function noticeKindMeta(k){
  const kk = String(k||'INFO').toUpperCase();
  if (kk==='SUCCESS') return { hdr:'Успешно', tag:'Одобрено', col:'#10B981', border:'rgba(16,185,129,.45)' };
  if (kk==='WARN') return { hdr:'Внимание', tag:'Важно', col:'#EF4444', border:'rgba(239,68,68,.45)' };
  if (kk==='SUPPORT_REPLY') return { hdr:'Ответ поддержки', tag:'Поддержка', col:'#5B87FF', border:'rgba(91,135,255,.48)' };
  return { hdr:'Уведомление', tag:'Информация', col:'#4D7CFF', border:'rgba(77,124,255,.45)' };
}
function checkStartupNotices(notices){
  const arr = notices || S.noticesCache || [];
  if (!arr.length || S._startupNoticeShown) return;
  const unseen = arr.filter(x=>!x.seen);
  if (!unseen.length) return;
  S._startupNoticeShown = true;
  openNotificationDetailSheet(unseen[0].id);
  S.unseenNoticeCount = 0;
  api('/api/notices/ack', { method:'POST', body:JSON.stringify({ ids: unseen.map(x=>x.id) }) }).catch(()=>{});
}
function openNotificationDetailSheet(nid){
  const n = (S.noticesCache||[]).find(x=>x.id===nid);
  if (!n) return;
  const km = noticeKindMeta(n.kind);
  openModal(`<div class="modal-sheet half-notice"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>${km.hdr}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      <div class="between"><span class="badge" style="background:${km.col}26;color:${km.col};border:1px solid ${km.border}">${km.tag}</span><span class="muted">${n.createdAt?new Date(n.createdAt).toLocaleString('ru-RU'):''}</span></div>
      <div class="h2">${esc(n.title)}</div>
      <div class="gcard" style="line-height:1.48">${esc(n.body)}</div>
      <button class="btn btn-cyan" onclick="closeModal()">Понятно</button>
    </div></div>`);
}
function _renderNoticesListHtml(list){
  if (!list.length) return `<div class="muted" style="text-align:center;padding:24px">Уведомлений пока нет</div>`;
  return list.map(n=>{
    const km = noticeKindMeta(n.kind);
    return `<div class="gcard pressable col" style="gap:4px;border-color:${km.border}" onclick="openNotificationDetailSheet(${n.id})">
      <div class="between"><b>${esc(n.title)}</b><span class="badge" style="background:${km.col}26;color:${km.col}">${km.tag}</span></div>
      <div class="muted">${esc(n.body)}</div>
    </div>`;
  }).join('');
}
async function openNoticesModal(){
  const cached = Array.isArray(S.noticesCache) ? S.noticesCache : null;
  openModal(`<div class="modal-sheet half-notice"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Уведомления</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div id="noticesModalBody" class="modal-body col" style="gap:8px">
      ${cached && cached.length ? _renderNoticesListHtml(cached) : `<div class="muted" style="text-align:center;padding:24px">${cached ? 'Уведомлений пока нет' : 'Загрузка уведомлений...'}</div>`}
    </div></div>`);
  S.unseenNoticeCount = 0;
  try{
    const r = await api('/api/notices/my');
    S.noticesCache = r.notices || [];
    const body = document.getElementById('noticesModalBody');
    if (body) body.innerHTML = _renderNoticesListHtml(S.noticesCache);
    api('/api/notices/mark-seen', { method:'POST' }).catch(()=>{});
  }catch(_){}
}

function ticketStatusMeta(st){
  const k = String(st || 'PENDING').toUpperCase();
  if (k === 'IN_REVIEW') return { label:'На рассмотрении', bg:'linear-gradient(160deg,#060B18,#0A1E56 55%,#163896)', c1:'#163896', c2:'#4D7CFF', badge:'#4D7CFF' };
  if (k === 'APPROVED') return { label:'Одобрено', bg:'linear-gradient(160deg,#062C22,#065F46 55%,#047857)', c1:'#10B981', c2:'#34D399', badge:'#10B981' };
  if (k === 'REJECTED') return { label:'Отказано', bg:'linear-gradient(160deg,#2C0B0E,#7F1D1D 55%,#B91C1C)', c1:'#EF4444', c2:'#FB7185', badge:'#EF4444' };
  if (k === 'TECH_SECTION') return { label:'Тех. раздел', bg:'linear-gradient(160deg,#1E1038,#4C1D95 55%,#6D28D9)', c1:'#8B5CF6', c2:'#C084FC', badge:'#8B5CF6' };
  return { label:'Ожидает', bg:'linear-gradient(160deg,#12151E,#1C2230 55%,#2B3347)', c1:'#334155', c2:'#475569', badge:'#64748B' };
}
async function openSupportWindow(defaultKind='SUPPORT', adId=0){
  const r = await api('/api/support/my');
  S.supportTickets = r.tickets || [];
  S._supDraftMedia = ''; S._supDraftMediaName = '';
  const ad = adId ? (S.ads||[]).find(x=>x.id===adId) : null;
  let defSubj = '';
  let defMsg = '';
  if (defaultKind === 'BAN_APPEAL'){
    defSubj = 'Апелляция на блокировку';
  } else if (defaultKind === 'AD_COOP'){
    defSubj = ad ? `Сотрудничество по рекламе (Блок #${ad.id})` : 'Сотрудничество по рекламе';
    defMsg = ad
      ? `Здравствуйте! Хочу разместить рекламу в области "${adPageTitle(ad.pageKey)} — ${adPosTitle(ad.slotPos)}" (ID #${ad.id}). Расскажите об условиях сотрудничества.`
      : 'Здравствуйте! Интересует размещение рекламы и сотрудничество.';
  }
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Поддержка и жалобы</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:10px">
      <div class="gcard col" style="gap:8px">
        <div class="field-col">${renderFieldLabel('Тип обращения')}<select id="supKindSel" class="sel">
          <option value="SUPPORT" ${defaultKind==='SUPPORT'?'selected':''}>Тех. вопрос / Предложение</option>
          <option value="REPORT" ${defaultKind==='REPORT'?'selected':''}>Жалоба на пользователя / ошибку</option>
          <option value="BAN_APPEAL" ${defaultKind==='BAN_APPEAL'?'selected':''}>Апелляция на блокировку</option>
          <option value="AD_COOP" ${defaultKind==='AD_COOP'?'selected':''}>Сотрудничество по рекламе</option>
        </select></div>
        <div class="field-col">${renderFieldLabel('Тема обращения')}<input id="supSubj" class="inp" placeholder="Краткая тема" value="${esc(defSubj)}"/></div>
        <div class="field-col">${renderFieldLabel('Подробное описание')}<textarea id="supMsg" class="txtarea" rows="3" placeholder="Опишите ваш вопрос подробно...">${esc(defMsg)}</textarea></div>
        <div class="row" style="gap:8px">
          <label class="ios-file-btn btn btn-ghost btn-sm" style="flex:1">${ic('cam',14)}<span id="supMediaLbl">Прикрепить фото</span><input id="supMediaInp" class="ios-file-inp" type="file" accept="image/*"/></label>
          <button class="btn btn-cyan btn-sm" style="flex:1" onclick="submitSupportTicket()">Отправить</button>
        </div>
      </div>
      ${S.supportTickets.map(t=>{
        const m = ticketStatusMeta(t.status);
        return `<div class="gcard pressable" style="border-color:${m.badge}66" onclick="openTicketFullscreen(${t.id}, false)">
          <div class="between">
            <div class="row" style="gap:6px">${t.priority?`<span class="badge b-admin">!</span>`:''}<b>${esc(t.subject)}</b></div>
            <span class="badge" style="background:${m.badge}33;color:${m.badge}">${esc(m.label)}</span>
          </div>
          <div class="muted" style="margin-top:4px">${esc(t.messageText.slice(0,90))}</div>
        </div>`;
      }).join('')}
    </div></div>`);
  bindIosFileInput('supMediaInp', async (files)=>{
    const f = files[0]; if (!f) return;
    S._supDraftMedia = await fileToBase64(f);
    S._supDraftMediaName = f.name || 'photo.jpg';
    const lbl = document.getElementById('supMediaLbl');
    if (lbl) lbl.textContent = 'Фото выбрано';
  });
}
function openTicketFullscreen(tid, isAdmin=false){
  const pool = isAdmin ? (S.adminSupport||[]) : (S.supportTickets||[]);
  const t = pool.find(x=>x.id===tid);
  if (!t) return;
  if (isAdmin && t.status === 'PENDING'){
    api(`/api/support/tickets/${t.id}/claim`, { method:'POST' }).then(r=>{
      if (r && r.status){ t.status = r.status; }
    }).catch(()=>{});
  }
  const m = ticketStatusMeta(t.status);
  const old = document.getElementById('supportFsOverlay'); if (old) old.remove();
  const el = document.createElement('div');
  el.id = 'supportFsOverlay';
  el.className = 'support-fs';
  el.style = `background:${m.bg};--st-c1:${m.c1};--st-c2:${m.c2}`;
  el.innerHTML = `<div class="support-aurora"><div class="sup-orb o1"></div><div class="sup-orb o2"></div></div>
    <div class="modal-hdr">
      <div class="row" style="gap:8px"><b>Тикет #${t.id} • ${esc(m.label)}</b>${t.priority?'<span class="badge b-admin">VIP !</span>':''}</div>
      <button class="icon-circle" onclick="closeSupportFullscreen()">${ic('close',16)}</button>
    </div>
    <div class="modal-body col" style="gap:12px">
      ${isAdmin && t.userLogin ? `<div class="col" style="gap:5px">
        <div class="muted">От: <b>@${esc(t.userLogin)}</b> (${esc(t.userName||'')})</div>
        <div class="wrap" style="gap:6px">
          ${t.userIsBanned ? `<span class="badge b-red">ЗАБАНЕН ${t.userBanUntilMs?('до '+fmtDateTime(t.userBanUntilMs)):'Навсегда'}</span>` : `<span class="badge b-green">АКТИВЕН</span>`}
          <span class="badge b-gold">Предупреждений: ${Number(t.userWarningsCount||0)}/3</span>
        </div>
      </div>` : ''}
      <div class="gcard col" style="gap:8px">
        <b>${esc(t.subject)}</b>
        <div style="white-space:pre-wrap;line-height:1.45">${esc(t.messageText)}</div>
        ${t.hasMedia ? `<img src="${blobUrl('/api/support/tickets/'+t.id+'/media')}" style="max-width:100%;max-height:260px;border-radius:14px;object-fit:contain;margin-top:4px" alt="media"/>` : ''}
      </div>
      ${t.replyText?`<div class="gcard col" style="gap:6px;border-color:rgba(16,185,129,.45)"><b>Ответ ${t.adminName?esc(t.adminName):'поддержки'}</b><div style="white-space:pre-wrap">${esc(t.replyText)}</div></div>`:'<div class="muted">Ожидает ответа оператора...</div>'}
      ${isAdmin ? `<div class="gcard col" style="gap:8px;border-color:rgba(77,124,255,.45)">
        <b>Ответ модератора / администратора</b>
        <div class="field-col">${renderFieldLabel('Статус тикета')}<select id="admSupSt" class="sel">
          <option value="IN_REVIEW" ${t.status==='IN_REVIEW'?'selected':''}>На рассмотрении</option>
          <option value="APPROVED" ${t.status==='APPROVED'?'selected':''}>Одобрено / Решено</option>
          <option value="REJECTED" ${t.status==='REJECTED'?'selected':''}>Отказано</option>
          <option value="TECH_SECTION" ${t.status==='TECH_SECTION'?'selected':''}>В тех. раздел</option>
        </select></div>
        <div class="field-col">${renderFieldLabel('Текст ответа')}<textarea id="admSupRep" class="txtarea" rows="3" placeholder="Текст ответа пользователю...">${esc(t.replyText||'')}</textarea></div>
        <label class="between"><span>Скрыть мой ник в ответе</span>${renderToggleHtml(`id="admSupHide"`, !!S._hideSupportNick)}</label>
        <button class="btn btn-emerald" onclick="submitAdmSupportFs(${t.id})">Отправить ответ</button>
      </div>` : ''}
    </div>`;
  document.body.appendChild(el);
  bindFloatingInteractiveControls(el);
  syncTgBackButton();
}
async function submitAdmSupportFs(tid){
  try{
    const status = document.getElementById('admSupSt').value;
    const replyText = document.getElementById('admSupRep').value;
    const hideAdminNick = !!document.getElementById('admSupHide')?.checked;
    S._hideSupportNick = hideAdminNick;
    await api(`/api/mini-admin/support/${tid}/reply`, { method:'POST', body:JSON.stringify({ status, replyText, hideAdminNick }) });
    toast('Ответ отправлен!');
    closeSupportFullscreen();
    openAdminSec('support');
  }catch(e){ toast(e.message,'err'); }
}
async function submitSupportTicket(){
  try{
    const kind = document.getElementById('supKindSel')?.value || 'SUPPORT';
    await api('/api/support/create', { method:'POST', body:JSON.stringify({
      ticketKind: kind,
      subject: document.getElementById('supSubj').value,
      message: document.getElementById('supMsg').value,
      mediaBase64: S._supDraftMedia || '',
      mediaName: S._supDraftMediaName || '',
    }) });
    S._supDraftMedia = ''; S._supDraftMediaName = '';
    toast('Обращение отправлено!');
    openSupportWindow(kind);
  }catch(e){ toast(e.message,'err'); }
}

// ============================================================================
// TAB 3: FULL IN-APP ADMIN HUB
// ============================================================================
function renderAdminHubScreen(stage){
  if (S.adminSection !== 'menu') return renderAdminSubscreen(stage);
  const u = S.user, p = u.permissions || {};
  const can = k => u.isAdmin || !!p[k];
  const sm = getPageSurroundMeta('admin');
  const activeAds = (S.ads||[]).filter(a=>a.pageKey==='admin' && a.isActive);
  const aCols = activeAds.some(a=>Number((a.style||{}).pushGridCols)===2) ? 2 : 1;
  const items = [
    { id:'ads', ok:can('manageAds'), ic:'sparkles', t:'Реклама и Макеты', d:'Области на любой странице, авто-адаптация и режим редактирования', col:'#4D7CFF' },
    { id:'users', ok:can('manageUsers'), ic:'users', t:'Пользователи', d:'Поиск, подробный аудит, онлайн TG / Mini App и кастомные права', col:'#5B87FF' },
    { id:'cases', ok:can('manageCases'), ic:'gift', t:'Кейсы и Призы', d:'Создание, редактирование дропов, веса и картинки', col:'#FFC107' },
    { id:'games', ok:can('manageGames'), ic:'gamepad', t:'Игры', d:'Доступность (Вкл / Ограничена / Скрыта), лимиты, edge', col:'#00E676' },
    { id:'withdrawals', ok:can('manageWithdrawals'), ic:'wallet', t:'Заявки на вывод', d:'Очередь на вывод, итоги и авто-отправка', col:'#F472B6' },
    { id:'economy', ok:can('manageEconomy'), ic:'scale', t:'Экономика и Курсы', d:'Баланс -50..+50, график прибыли, Smart Economy и курсы', col:'#5B87FF' },
    { id:'calendar', ok:can('manageShop'), ic:'calendar', t:'Календарь наград', d:'Ежедневные задания, призы и автозаполнение с выгодой', col:'#4D7CFF' },
    { id:'support', ok:can('manageSupport'), ic:'headphones', t:'Техподдержка', d:'Жалобы, тех. раздел, фото и ответы', col:'#10B981' },
    { id:'security', ok:can('manageSecurity'), ic:'key', t:'Код безопасности', d:'Поиск аккаунта по 5-значному коду', col:'#FACC15' },
    { id:'lip', ok:can('viewLipAccounts'), ic:'wifi', t:'lip-аккаунты', d:'Общие Wi-Fi сети и мультиаккаунты', col:'#FB923C' },
    { id:'special', ok:can('manageSpecial'), ic:'wrench', t:'Спец. действия', d:'Тех. работы, сезоны, стекло, Stars/TON, Smart Economy', col:'#EF4444' },
  ].filter(x=>x.ok);
  const menuHtml = `<div style="${aCols===2?`display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:${sm.gap}px`:`display:flex;flex-direction:column;gap:${sm.gap}px`}">
    ${items.map(it=>`<div class="gcard pressable between" style="${sm.compact?'padding:10px':''}" onclick="openAdminSec('${it.id}')">
      <div class="row" style="gap:10px;min-width:0">
        <div class="icon-circle" style="color:${it.col};border-color:${it.col}55;flex-shrink:0">${ic(it.ic,19,it.col)}</div>
        <div style="min-width:0"><b>${it.t}</b><div class="muted">${it.d}</div></div>
      </div>
      ${ic('arrowR',16)}
    </div>`).join('')}
  </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim" style="--scr-gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('admin')}
    <div style="text-align:center">
      <div class="h2">Админ-панель</div>
    </div>
    ${renderAdZone('admin','TOP')}
    ${renderAdZone('admin','AFTER_HEADER')}
    ${renderAdAwareBody('admin', menuHtml)}
    ${renderAdZone('admin','BETWEEN')}
    ${renderAdZone('admin','BOTTOM')}
  </div>`;
}

async function openAdminSec(sec){
  S.adminSection = sec;
  S.adminSelectedUser = null;
  S._admLoading = true;
  S.islandCollapsed = false;
  S.islandExpandedAtScroll = -1;
  render();
  try{
    if (sec==='ads'){ await loadAdsData(true); }
    if (sec==='users'){ const r=await api('/api/mini-admin/users'); S.adminUsers=r.users||[]; }
    if (sec==='withdrawals'){ const r=await api('/api/mini-admin/withdrawals?status=PENDING'); S.adminWithdrawals=r.withdrawals||[]; S.adminWithdrawalTotals=r.totals||null; S.adminGatewayStatus=r.gatewayStatus||null; }
    if (sec==='economy'){ const r=await api('/api/mini-admin/economy/chart?days='+(S.adminEconDays||14)); S.adminEconChart=r; }
    if (sec==='support'){ const r=await api('/api/mini-admin/support'); S.adminSupport=r.tickets||[]; }
  }catch(e){ toast((e&&e.message)||'Ошибка загрузки','err'); }
  S._admLoading = false;
  render();
}

function renderAdminSubscreen(stage){
  if (S.adminSection === 'ads') return renderAdminAdsSub(stage);
  if (S.adminSection === 'users') return renderAdminUsersSub(stage);
  if (S.adminSection === 'cases') return renderAdminCasesSub(stage);
  if (S.adminSection === 'games') return renderAdminGamesSub(stage);
  if (S.adminSection === 'withdrawals') return renderAdminWithdrawalsSub(stage);
  if (S.adminSection === 'economy') return renderAdminEconomySub(stage);
  if (S.adminSection === 'calendar') return renderAdminCalendarSub(stage);
  if (S.adminSection === 'support') return renderAdminSupportSub(stage);
  if (S.adminSection === 'security') return renderAdminSecuritySub(stage);
  if (S.adminSection === 'lip') return renderAdminLipSub(stage);
  return renderAdminSpecialSub(stage);
}

function adminSubShell(title, innerHtml){
  return `<div class="screen-scroll screen-anim" style="--scr-gap:10px">
    <div class="between"><button class="btn btn-ghost btn-sm" onclick="S.adminSection='menu';render()">${ic('arrowL',15)}<span>Меню</span></button><b>${esc(title)}</b><span></span></div>
    ${innerHtml}
  </div>`;
}

const PERM_GROUPS = [
  {
    title: 'Привилегии приложения и обход',
    desc: 'Работают для любого пользователя независимо от роли',
    items: [
      ['fastConnect', 'Обход тех. работ', 'Разрешает вход, кейсы, игры и выводы во время тех. работ'],
      ['viewHiddenContent', 'Видеть скрытые кейсы и игры', 'Показывает кейсы и игры со статусом «Скрыта» и даёт в них играть'],
      ['vipSupportPriority', 'VIP-приоритет в поддержке', 'Обращения в поддержку отмечаются приоритетными без Premium'],
      ['canHideRoleBadge', 'Скрывать бейдж роли', 'Открывает переключатель скрытия роли в Настройки → Приватность'],
    ],
  },
  {
    title: 'Пользователи, аудит и модерация',
    desc: 'Просмотр карточек игроков, баланса, предупреждений и банов',
    items: [
      ['manageUsers', 'Раздел «Пользователи»', 'Поиск игроков и базовая карточка профиля в админке'],
      ['viewUserLogs', 'Логи кейсов, игр и платежей', 'Вкладки инвентаря, кейсов, игр, выводов, заказов и смен профиля'],
      ['viewWifiLogs', 'IP, устройство и Wi-Fi логи', 'Показ последнего IP, модели устройства, ОС и истории Wi-Fi'],
      ['viewLipAccounts', 'Раздел «lip-аккаунты»', 'Просмотр общих Wi-Fi кластеров и мультиаккаунтов'],
      ['grantStars', 'Выдача и списание звёзд', 'Изменение баланса ⭐ в пределах лимита'],
      ['grantPremium', 'Выдача и снятие Premium', 'Управление Premium-подпиской игрока в пределах лимита'],
      ['warnUsers', 'Выдача предупреждений', 'Отправка предупреждений пользователю'],
      ['banUsers', 'Бан и разбан игроков', 'Блокировка аккаунтов (длительность до лимита часов)'],
      ['manageSecurity', 'Раздел «Код безопасности»', 'Поиск аккаунта по 5-значному коду безопасности'],
    ],
  },
  {
    title: 'Контент, экономика и сервисы',
    desc: 'Доступ к отдельным разделам управления платформой',
    items: [
      ['manageCases', 'Кейсы и призы', 'Создание, редактирование, удаление кейсов и весов дропа'],
      ['manageGames', 'Управление играми', 'Статусы игр, мин/макс ставка, edge и оформление'],
      ['manageWithdrawals', 'Заявки на вывод', 'Просмотр очереди, авто-выплата, одобрение/отказ и способы вывода'],
      ['manageEconomy', 'Экономика и курсы', 'Баланс отдачи, Smart Economy, графики и курсы'],
      ['manageShop', 'Календарь наград', 'Настройка ежедневных заданий, наград и автозаполнения'],
      ['manageAds', 'Реклама и макеты', 'Управление рекламными слотами и визуальным редактором'],
      ['manageSupport', 'Техподдержка', 'Просмотр всех обращений, фото и отправка ответов'],
    ],
  },
  {
    title: 'Системный доступ и управление правами',
    desc: 'Выдавать и изменять эти права может только Администратор',
    adminOnly: true,
    items: [
      ['manageRoles', 'Назначение ролей', 'Смена роли игрока (USER / MODERATOR)'],
      ['managePermissions', 'Выдача кастомных прав', 'Доступ ко вкладке «Права» у других пользователей'],
      ['manageSpecial', 'Раздел «Спец. действия»', 'Тех. работы, сезоны, методы оплаты/вывода и системные настройки'],
    ],
  },
];

function _syncPermDraftState(au){
  if (!au) return {};
  if (!window._admPermDraft || window._admPermDraftUid !== au.id){
    window._admPermDraftUid = au.id;
    window._admPermDraft = JSON.parse(JSON.stringify(au.permissions || {}));
  }
  return window._admPermDraft;
}
function _setAdmPermKey(k, val){
  const au = S.adminSelectedUser;
  if (!au) return;
  const d = _syncPermDraftState(au);
  d[k] = val;
  if (k === 'fastConnect') d.canBypassMaintenance = !!val;
}
function _applyPermPreset(preset){
  const au = S.adminSelectedUser;
  if (!au) return;
  const d = _syncPermDraftState(au);
  if (preset === 'reset'){
    Object.keys(d).forEach(k=>{ if (typeof d[k] === 'boolean') d[k] = false; });
    d.maxGrantStars = 500; d.maxGrantPremDays = 30; d.maxBanHours = 168;
  } else if (preset === 'tester'){
    d.fastConnect = true; d.canBypassMaintenance = true; d.viewHiddenContent = true; d.vipSupportPriority = true;
  } else if (preset === 'mod'){
    d.manageUsers = true; d.viewUserLogs = true; d.viewWifiLogs = true;
    d.warnUsers = true; d.banUsers = true; d.manageSupport = true; d.manageSecurity = true;
  } else if (preset === 'senior_mod'){
    d.manageUsers = true; d.viewUserLogs = true; d.viewWifiLogs = true; d.viewLipAccounts = true;
    d.warnUsers = true; d.banUsers = true; d.grantStars = true; d.grantPremium = true;
    d.manageSupport = true; d.manageSecurity = true; d.manageWithdrawals = true;
    d.fastConnect = true; d.canBypassMaintenance = true; d.canHideRoleBadge = true;
  }
  render();
}
async function saveAdmUserPerms(uid){
  const d = window._admPermDraft || {};
  await admUserAct(uid, { action:'perms', permissions: d });
}

function renderAdminUsersSub(stage){
  const myPerms = (S.user && S.user.permissions) || {};
  const canDo = k => !!(S.user && (S.user.isAdmin || myPerms[k]));
  if (S.adminSelectedUser){
    const au = S.adminSelectedUser, ad = S.adminAuditData || {};
    if (S._admAuditLoading && !S.adminAuditData){
      stage.innerHTML = adminSubShell(`Аудит @${au.login}`, `
        <button class="btn btn-ghost btn-sm" onclick="S._admAuditLoading=false;S.adminSelectedUser=null;S.adminAuditData=null;S.adminAuditTab='info';render()">Назад к списку</button>
        <div class="gcard row" style="gap:10px;align-items:center">
          ${renderAvatarHtml(au, 42, true)}
          <div style="flex:1;min-width:0"><b>@${esc(au.login)}</b> ${renderRoleBadgeHtml(au, true)}<div class="muted" style="font-size:12px">#${au.id} • ${fmtStars(au.stars)} ⭐</div></div>
        </div>
        <div class="gcard muted" style="text-align:center;padding:24px">Загрузка подробной информации о пользователе...</div>
      `);
      return;
    }
    const st = ad.stats || {};
    const tg = ad.telegram || {};
    const n = ad.network || {};
    const premLbl = au.isPremiumLifetime ? 'VIP Навсегда' : (au.isPremium ? ('до ' + fmtDateTime(au.premiumUntilMs)) : 'Нет');
    const netProfit = Number(au.netProfitStars || 0);
    const tabs = [
      ['info','Инфо'],
      ['perms','Права'],
      ['inv','Инвентарь'],
      ['openings','Кейсы'],
      ['games','Игры'],
      ['wds','Выводы'],
      ['warns','Преды'],
      ['chg','Профиль'],
      ['net','Онлайн / TG / Wi-Fi'],
      ['pay','Stars/TON'],
    ];

    const summaryCard = `<div class="gcard col" style="gap:8px;border-color:rgba(77,124,255,.45)">
      <div class="between" style="gap:8px;align-items:flex-start">
        <div class="row" style="gap:10px;min-width:0;flex:1">
          ${renderAvatarHtml(au, 46, true)}
          <div style="min-width:0">
            <div class="row" style="gap:6px;flex-wrap:wrap;align-items:center">
              ${renderNickHtml(au.firstName||au.fullName||au.login, au.nickColor1, au.nickColor2)}
              ${renderRoleBadgeHtml(au, true)}
              ${au.isBanned?'<span class="badge b-red">БАН</span>':''}
            </div>
            <div class="muted" style="font-size:12px">@${esc(au.login)} • ID #${au.id} • Код: <code style="color:var(--cyan)">${esc(au.securityCode||'—')}</code></div>
          </div>
        </div>
        <div style="text-align:right;flex-shrink:0">
          <div style="font-weight:900;color:var(--gold)">${fmtStars(au.stars)} ⭐</div>
          <div class="muted" style="font-size:11px">Дост. ${fmtStars(au.availableStars||0)} ⭐</div>
        </div>
      </div>
      <div class="col" style="gap:4px;padding-top:6px;border-top:1px solid var(--border);font-size:12px">
        <div class="between">
          <span class="muted">Mini App:</span>
          <b style="color:${au.online?'#00E676':'var(--txt)'}">${esc(fmtSeenLine(au.lastSeenAt, au.online))}</b>
        </div>
        <div class="between">
          <span class="muted">Telegram бот:</span>
          <b>${esc(tg.tgLastSeenAt || au.tgLastSeenAt ? fmtSeenLine(tg.tgLastSeenAt || au.tgLastSeenAt, false) : 'Не заходил')}</b>
        </div>
        <div class="between">
          <span class="muted">Регистрация / Посл. вход:</span>
          <span>${fmtDateTime(au.createdAt)} • ${au.lastLoginAt ? fmtRelTime(au.lastLoginAt) : '—'}</span>
        </div>
      </div>
    </div>`;

    let tb = '';
    if (S.adminAuditTab==='info'){
      const ctrlBlocked = !S.user.isAdmin && au.role === 'ADMIN';
      tb = `<div class="col" style="gap:10px">
        <div class="gcard col" style="gap:6px">
          <b>Онлайн и Telegram</b>
          <div class="between"><span class="muted">Статус Mini App</span><b style="color:${au.online?'#00E676':'var(--txt2)'}">${au.online?'В сети сейчас':esc(fmtSeenLine(au.lastSeenAt, false))}</b></div>
          <div class="between"><span class="muted">Был в TG боте</span><b>${esc(tg.tgLastSeenAt || au.tgLastSeenAt ? fmtSeenLine(tg.tgLastSeenAt || au.tgLastSeenAt, false) : 'Не заходил')}</b></div>
          <div class="between"><span class="muted">Первый визит в TG</span><span>${fmtDateTime(tg.tgFirstSeenAt || au.tgFirstSeenAt)}</span></div>
          <div class="between"><span class="muted">Telegram ID / @ник</span><span>${tg.tgUserId ? `${tg.tgUserId}${tg.tgUsername ? ' • @'+esc(tg.tgUsername) : ''}` : 'Не привязан'}</span></div>
          <div class="between"><span class="muted">Сообщений в боте</span><b>${Number(tg.messagesCount||0)}</b></div>
          <div class="between"><span class="muted">Время онлайн сегодня</span><b>${fmtDurSec(n.todayActiveSec ?? au.todayActiveSec)}</b></div>
          <div class="between"><span class="muted">Активных сессий / Посл. вход</span><span>${Number(st.sessionsCount||0)} • ${fmtDateTime(au.lastLoginAt)}</span></div>
        </div>

        <div class="gcard col" style="gap:6px">
          <b>Финансы и баланс</b>
          <div class="between"><span class="muted">Баланс (всего)</span><b style="color:var(--gold)">${fmtStars(au.stars)} ⭐</b></div>
          <div class="between"><span class="muted">Доступно к выводу / Вейджер / Холд 12ч</span><span>${fmtStars(au.availableStars||0)} / ${fmtStars(au.wagerLockedStars||0)} / ${fmtStars(au.hold12hStars||0)} ⭐</span></div>
          <div class="between"><span class="muted">Пополнено всего</span><b>${fmtDec(st.topupRub||0, 2)} ₽ (${fmtStars(st.topupStars||0)} ⭐)</b></div>
          <div class="between"><span class="muted">Выведено / В ожидании</span><span>${fmtStars(st.approvedWdStars||0)} ⭐ (${Number(st.pendingWdCount||0)} заяв. на ${fmtStars(st.pendingWdStars||0)} ⭐)</span></div>
          <div class="between"><span class="muted">Профит игрока (Нетто)</span><b style="color:${netProfit>=0?'#6EE7B7':'#FCA5A5'}">${netProfit>=0?'+':''}${fmtStars(netProfit)} ⭐</b></div>
          <div class="between"><span class="muted">Принёс площадке (оценка)</span><b style="color:${Number(st.profitScoreRub||0)>=0?'#00E676':'#FCA5A5'}">${Number(st.profitScoreRub||0)>=0?'+':''}${fmtDec(st.profitScoreRub||0, 2)} ₽</b></div>
          <div class="between"><span class="muted">Smart бюджет / Долг отыгрыша</span><span>${fmtDec(au.smartUserBudgetStars||0, 2)} / ${fmtStars(au.baitDebtStars||0)} ⭐</span></div>
        </div>

        <div class="gcard col" style="gap:6px">
          <b>Кейсы, Игры и Рефералы</b>
          <div class="between"><span class="muted">Открыто кейсов</span><b>${Number(st.casesOpened||0)} шт. (${fmtStars(st.casesSpentStars||0)} → ${fmtStars(st.casesWonStars||0)} ⭐)</b></div>
          <div class="between"><span class="muted">Сыграно игр (побед)</span><b>${Number(st.gamesCount||0)} (${Number(st.gamesWins||0)} поб.)</b></div>
          <div class="between"><span class="muted">Оборот игр (ставка / выплата)</span><span>${fmtStars(st.gamesBetStars||0)} → ${fmtStars(st.gamesPayoutStars||0)} ⭐</span></div>
          <div class="between"><span class="muted">Инвентарь (В наличии / Продано / Выведено)</span><span>${Number(st.invHeldCount||0)} (${fmtStars(st.invHeldStars||0)} ⭐) / ${Number(st.invSoldCount||0)} / ${Number(st.invWithdrawnCount||0)}</span></div>
          <div class="between"><span class="muted">Premium / Предупреждения</span><span>${esc(premLbl)} • ${au.warningsCount||0}/3</span></div>
          <div class="between"><span class="muted">Рефералы (код <code>${esc(au.referralCode||'—')}</code>)</span><b>Приглашено: ${Number(st.invitedCount||0)} • Заработано: ${fmtStars(au.referralEarnedStars||0)} ⭐</b></div>
          <div class="between"><span class="muted">Кто пригласил</span><span>${st.referredBy ? `@${esc(st.referredBy.login)} (#${st.referredBy.id})` : 'Никто'}</span></div>
          ${au.isBanned ? `<div class="between" style="color:#FCA5A5"><span>Причина бана (${au.banUntilMs?('до '+fmtDateTime(au.banUntilMs)):'навсегда'})</span><b>${esc(au.banReason||'—')}</b></div>` : ''}
        </div>

        <div class="gcard col" style="gap:9px">
          <b>Управление аккаунтом</b>
          ${ctrlBlocked ? '<div class="muted" style="color:#FCA5A5">Изменять аккаунт Администратора может только Администратор.</div>' : `
            ${canDo('grantStars') ? `
              <div class="field-col">${renderFieldLabel('Сумма звёзд')}<input id="admDeltaStars" type="number" class="inp" placeholder="Например 100" value="100"/></div>
              <div class="row" style="gap:6px">
                <button class="btn btn-danger btn-sm" style="flex:1" onclick="admUserAct(${au.id},{action:'stars',delta:-Math.abs(Number(document.getElementById('admDeltaStars').value||0))})">Списать</button>
                <button class="btn btn-emerald btn-sm" style="flex:1" onclick="admUserAct(${au.id},{action:'stars',delta:Math.abs(Number(document.getElementById('admDeltaStars').value||0))})">Выдать</button>
              </div>
              <div class="row" style="gap:6px">
                <button class="btn btn-ghost btn-sm" style="flex:1;color:#FCA5A5" onclick="admUserAct(${au.id},{action:'stars',delta:-100})">-100</button>
                <button class="btn btn-ghost btn-sm" style="flex:1;color:#FCA5A5" onclick="admUserAct(${au.id},{action:'stars',delta:-50})">-50</button>
                <button class="btn btn-ghost btn-sm" style="flex:1;color:#6EE7B7" onclick="admUserAct(${au.id},{action:'stars',delta:50})">+50</button>
                <button class="btn btn-ghost btn-sm" style="flex:1;color:#6EE7B7" onclick="admUserAct(${au.id},{action:'stars',delta:100})">+100</button>
              </div>` : ''}
            ${canDo('grantPremium') ? `
              <div class="wrap">
                <button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:10})">+10д Prem</button>
                <button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:30})">+30д Prem</button>
                ${S.user.isAdmin ? `<button class="btn btn-gold btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:-1})">Prem Навсегда</button>` : ''}
                <button class="btn btn-danger btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:0})">Снять Prem</button>
              </div>` : ''}
            ${canDo('manageRoles') ? `
              <div class="field-col">${renderFieldLabel('Роль пользователя')}<div class="row"><select id="admRoleSel" class="sel"><option value="USER" ${au.role==='USER'?'selected':''}>USER</option><option value="MODERATOR" ${au.role==='MODERATOR'?'selected':''}>MODERATOR</option>${S.user.isAdmin?`<option value="ADMIN" ${au.role==='ADMIN'?'selected':''}>ADMIN</option>`:''}</select><button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'role',role:document.getElementById('admRoleSel').value})">Назначить</button></div></div>` : ''}
            <div class="row" style="gap:6px">
              ${canDo('warnUsers') ? `<button class="btn btn-ghost btn-sm" onclick="admWarnPrompt(${au.id})">Пред</button>` : ''}
              ${canDo('banUsers') ? (au.isBanned?`<button class="btn btn-emerald btn-sm" onclick="admUserAct(${au.id},{action:'ban',hours:-1})">Разбан</button>`:`<button class="btn btn-danger btn-sm" onclick="admBanPrompt(${au.id})">Бан</button>`) : ''}
            </div>
          `}
        </div>
      </div>`;
    } else if (S.adminAuditTab==='perms'){
      const draft = _syncPermDraftState(au);
      const canEditPerms = canDo('managePermissions') && (S.user.isAdmin || au.role !== 'ADMIN');
      if (au.role === 'ADMIN'){
        tb = `<div class="gcard col" style="gap:8px">
          <b>Полный доступ (ADMIN)</b>
          <div class="muted">Пользователи с ролью <b>ADMIN</b> автоматически обладают всеми правами платформы, включая обход тех. работ, просмотр скрытого контента и управление ролями.</div>
        </div>`;
      } else {
        tb = `<div class="col" style="gap:10px">
          <div class="gcard col" style="gap:8px">
            <div class="between"><b>Кастомные права для @${esc(au.login)}</b><span class="badge b-cyan">${esc(au.role)}</span></div>
            <div class="muted" style="font-size:12px">Права выдаются персонально любому пользователю — роль повышать не обязательно.</div>
            ${canEditPerms ? `<div class="wrap" style="gap:6px">
              <button class="btn btn-ghost btn-sm" onclick="_applyPermPreset('tester')">Обход ТР + Скрытое</button>
              <button class="btn btn-ghost btn-sm" onclick="_applyPermPreset('mod')">Базовый модератор</button>
              <button class="btn btn-ghost btn-sm" onclick="_applyPermPreset('senior_mod')">Старший модератор</button>
              <button class="btn btn-danger btn-sm" onclick="_applyPermPreset('reset')">Сбросить всё</button>
            </div>` : '<div class="muted" style="color:#FCA5A5">У вас нет права изменять кастомные права этого пользователя.</div>'}
          </div>
          ${PERM_GROUPS.map(gr=>{
            const lockedGroup = !canEditPerms || (gr.adminOnly && !S.user.isAdmin);
            return `<div class="gcard col" style="gap:8px">
              <div><b>${esc(gr.title)}</b><div class="muted" style="font-size:11.5px">${esc(gr.desc)}</div></div>
              ${gr.items.map(([k, lbl, dsc])=>`<label class="between" style="gap:10px;padding-top:6px;border-top:1px dashed var(--border);cursor:${lockedGroup?'not-allowed':'pointer'};opacity:${lockedGroup?.65:1}">
                <div style="flex:1;min-width:0"><div>${esc(lbl)}</div><div class="muted" style="font-size:11px">${esc(dsc)}</div></div>
                ${renderToggleHtml(`onchange="_setAdmPermKey('${k}',this.checked)"`, !!draft[k], lockedGroup)}
              </label>`).join('')}
            </div>`;
          }).join('')}
          <div class="gcard col" style="gap:8px">
            <b>Лимиты (если не ADMIN)</b>
            <div class="row" style="gap:8px;flex-wrap:wrap">
              <div class="field-col" style="flex:1;min-width:110px">${renderFieldLabel('Макс. выдача ⭐')}<input type="number" min="1" max="1000000" class="inp" ${!canEditPerms?'disabled':''} value="${Number(draft.maxGrantStars??500)}" oninput="_setAdmPermKey('maxGrantStars',Number(this.value||500))"/></div>
              <div class="field-col" style="flex:1;min-width:110px">${renderFieldLabel('Макс. дней Prem')}<input type="number" min="0" max="36500" class="inp" ${!canEditPerms?'disabled':''} value="${Number(draft.maxGrantPremDays??30)}" oninput="_setAdmPermKey('maxGrantPremDays',Number(this.value||30))"/></div>
              <div class="field-col" style="flex:1;min-width:110px">${renderFieldLabel('Макс. бан (часов)')}<input type="number" min="1" max="999999" class="inp" ${!canEditPerms?'disabled':''} value="${Number(draft.maxBanHours??168)}" oninput="_setAdmPermKey('maxBanHours',Number(this.value||168))"/></div>
            </div>
            ${canEditPerms ? `<button class="btn btn-emerald" onclick="saveAdmUserPerms(${au.id})">Сохранить права</button>` : ''}
          </div>
        </div>`;
      }
    } else if (S.adminAuditTab==='inv'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.inventory||[]).map(x=>`<div class="gcard between"><div><b>${esc(x.title)}</b><div class="muted">${fmtDateTime(x.createdAt)}</div></div><span class="muted">${fmtStars(x.starsValue)} зв. • ${esc(ruStatus(x.status))}</span></div>`).join('') || '<div class="muted">Пусто</div>');
    } else if (S.adminAuditTab==='openings'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.caseOpenings||[]).map(o=>`<div class="gcard col" style="gap:4px">
        <div class="between"><b>${esc(o.caseTitle)} (x${o.qty||1})</b><span class="badge b-gold">${fmtStars(o.totalCost)} -> ${fmtStars(o.totalValue)} зв.</span></div>
        <div class="wrap" style="gap:5px">${(o.drops||[]).map(d=>`<span class="badge" style="background:rgba(16,42,118,.52);color:#C7DCFF;border:1px solid rgba(77,124,255,.4)">${esc(d.title||'Приз')} (${fmtStars(d.starsValue||0)} зв.)</span>`).join('')}</div>
        <div class="muted">${fmtDateTime(o.createdAt)}</div>
      </div>`).join('') || '<div class="muted">Кейсы не открывались</div>');
    } else if (S.adminAuditTab==='games'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.games||[]).map(x=>`<div class="gcard between"><div><b>${esc(x.summary)}</b><div class="muted">${fmtDateTime(x.createdAt)}</div></div><span>${fmtStars(x.bet)} -> ${fmtStars(x.payout)}</span></div>`).join('') || '<div class="muted">Нет игр</div>');
    } else if (S.adminAuditTab==='wds'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.withdrawals||[]).map(x=>`<div class="gcard between"><div><b>#${x.id} ${esc(x.giftTitle||x.starsAmount+' зв.')}</b><div class="muted">${esc(ruStatus(x.kind==='GRAM'?'TON':x.kind))} • ${fmtDateTime(x.createdAt)}</div></div><span>${esc(ruStatus(x.status))}</span></div>`).join('') || '<div class="muted">Нет выводов</div>');
    } else if (S.adminAuditTab==='warns'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.warnings||[]).map(x=>`<div class="gcard col" style="gap:3px"><div>${esc(x.reason)}</div><div class="muted">${fmtDateTime(x.createdAt)}</div></div>`).join('') || '<div class="muted">Нет предупреждений</div>');
    } else if (S.adminAuditTab==='chg'){
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ((ad.changes||[]).map(x=>`<div class="gcard col" style="gap:3px"><div>${esc(x.field)}: ${esc(x.oldVal)} -> ${esc(x.newVal)}</div><div class="muted">${fmtDateTime(x.changedAt)}</div></div>`).join('') || '<div class="muted">Нет изменений</div>');
    } else if (S.adminAuditTab==='net'){
      const wh = Array.isArray(n.wifiHistory) ? n.wifiHistory : [];
      tb = `<div class="col" style="gap:10px">
        <div class="gcard col" style="gap:6px">
          <b>Активность по платформам</b>
          <div class="between"><span class="muted">Mini App (сейчас)</span><b style="color:${n.miniAppOnline?'#00E676':'var(--txt)'}">${esc(fmtSeenLine(n.miniAppLastSeenAt || au.lastSeenAt, n.miniAppOnline ?? au.online))}</b></div>
          <div class="between"><span class="muted">Telegram Бот</span><b>${esc(tg.tgLastSeenAt || au.tgLastSeenAt ? fmtSeenLine(tg.tgLastSeenAt || au.tgLastSeenAt, false) : 'Не заходил')}</b></div>
          <div class="between"><span class="muted">Первый визит в TG бот</span><span>${fmtDateTime(tg.tgFirstSeenAt || au.tgFirstSeenAt)}</span></div>
          <div class="between"><span class="muted">Сообщений в боте</span><span>${Number(tg.messagesCount||0)}</span></div>
          <div class="between"><span class="muted">Последний вход / Регистрация</span><span>${fmtDateTime(n.lastLoginAt || au.lastLoginAt)} / ${fmtDateTime(au.createdAt)}</span></div>
          <div class="between"><span class="muted">Онлайн за сегодня (МСК)</span><b>${fmtDurSec(n.todayActiveSec ?? au.todayActiveSec)}</b></div>
          <div class="between"><span class="muted">Активных сессий</span><b>${Number(n.sessionsCount ?? st.sessionsCount ?? 0)}</b></div>
        </div>
        <div class="gcard col" style="gap:6px">
          <b>Устройство и сеть</b>
          <div class="between"><span class="muted">Модель / Платформа</span><span>${esc(n.deviceModel||'—')}</span></div>
          <div class="between"><span class="muted">ОС / Среда</span><span>${esc(n.deviceOs||'—')}</span></div>
          ${ad.wifiRestricted ? '<div class="muted" style="color:#FCA5A5">IP и Wi-Fi скрыты (требуется право viewWifiLogs)</div>' : `
            <div class="between"><span class="muted">Последний IP</span><code>${esc(n.lastIp||'—')}</code></div>
            <div class="between"><span class="muted">Последний Wi-Fi</span><span>${esc(n.lastWifi||'—')}</span></div>
            <div class="col" style="gap:4px;padding-top:4px;border-top:1px dashed var(--border)">
              <span class="muted" style="font-size:11.5px">История Wi-Fi (${wh.length}):</span>
              ${wh.length ? `<div class="wrap" style="gap:5px">${wh.map(w=>`<span class="badge">${esc(w)}</span>`).join('')}</div>` : '<span class="muted">—</span>'}
            </div>
          `}
        </div>
      </div>`;
    } else {
      tb = ad.logsRestricted ? '<div class="gcard muted">Требуется право просмотра логов (viewUserLogs)</div>' : ([...(ad.starsOrders||[]).map(o=>`<div class="gcard between"><div><b>Stars ${esc(o.payCode)}</b><div class="muted">${fmtDateTime(o.createdAt)}</div></div><span>${o.starsAmount} stars (${esc(ruStatus(o.status))})</span></div>`),
            ...(ad.gramOrders||[]).map(o=>`<div class="gcard between"><div><b>TON #${o.id}</b><div class="muted">${fmtDateTime(o.createdAt)}</div></div><span>${o.gramAmount} TON (${esc(ruStatus(o.status))})</span></div>`)].join('') || '<div class="muted">Нет платежей</div>');
    }
    stage.innerHTML = adminSubShell(`Аудит @${au.login}`, `
      <button class="btn btn-ghost btn-sm" onclick="S._admAuditLoading=false;S.adminSelectedUser=null;S.adminAuditData=null;S.adminAuditTab='info';render()">Назад к списку</button>
      ${summaryCard}
      <div class="wrap">${tabs.map(t=>`<button class="chip ${S.adminAuditTab===t[0]?'active':''}" onclick="S.adminAuditTab='${t[0]}';render()">${t[1]}</button>`).join('')}</div>
      ${tb}
    `);
    return;
  }
  stage.innerHTML = adminSubShell('Пользователи', `
    <div class="field-col">${renderFieldLabel('Поиск пользователя')}<div class="row"><input id="admUserQ" class="inp" placeholder="Логин, имя, @tg, ID или код" onkeydown="if(event.key==='Enter')searchAdmUsers()"/><button class="btn btn-cyan btn-sm" onclick="searchAdmUsers()">Найти</button></div></div>
    ${S._admLoading && !(S.adminUsers||[]).length ? '<div class="gcard muted" style="text-align:center;padding:24px">Загрузка списка пользователей...</div>' :
    (S.adminUsers||[]).map(u=>{
      const hasFc = !!(u.permissions && (u.permissions.fastConnect || u.permissions.canBypassMaintenance));
      const cpCnt = Number(u.customPermsCount || 0);
      return `<div class="gcard pressable col" style="gap:6px" onclick="openAdmAudit(${u.id})">
        <div class="between" style="gap:8px">
          <div class="row" style="gap:9px;min-width:0;flex:1">
            ${renderAvatarHtml(u, 38, true)}
            <div style="min-width:0">
              <div class="row" style="gap:5px;flex-wrap:wrap;align-items:center">
                <b>@${esc(u.login)}</b>
                ${renderRoleBadgeHtml(u, true)}
                ${hasFc && !u.isAdmin ? '<span class="badge b-cyan">Обход ТР</span>' : ''}
                ${cpCnt > 0 && !u.isAdmin ? `<span class="badge">+${cpCnt} прав</span>` : ''}
                ${u.isBanned ? '<span class="badge b-red">БАН</span>' : ''}
              </div>
              <div class="muted" style="font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(u.firstName||u.fullName)}${u.tgUsername?' • @'+esc(u.tgUsername):''} • #${u.id}</div>
            </div>
          </div>
          <div class="row" style="gap:6px;flex-shrink:0">
            <b style="color:var(--gold)">${fmtStars(u.stars)} ⭐</b>
            ${ic('arrowR',15)}
          </div>
        </div>
        <div class="between" style="font-size:11px;padding-top:5px;border-top:1px dashed var(--border);gap:8px;flex-wrap:wrap">
          <span style="color:${u.online?'#00E676':'var(--txt2)'}">Mini App: <b>${u.online?'В сети':esc(fmtRelTime(u.lastSeenAt))}</b></span>
          <span class="muted">TG бот: <b>${u.tgLastSeenAt ? esc(fmtRelTime(u.tgLastSeenAt)) : '—'}</b></span>
        </div>
      </div>`;
    }).join('')}
  `);
}
async function searchAdmUsers(){ try{ const q=document.getElementById('admUserQ').value; const r=await api('/api/mini-admin/users?q='+encodeURIComponent(q)); S.adminUsers=r.users||[]; render(); }catch(e){ toast((e&&e.message)||'Ошибка поиска','err'); } }
async function openAdmAudit(uid){
  const prev = (S.adminUsers||[]).find(x=>Number(x.id)===Number(uid));
  if (prev && (!S.adminSelectedUser || Number(S.adminSelectedUser.id)!==Number(uid))){
    S.adminSelectedUser = prev;
    S.adminAuditData = null;
    S._admAuditLoading = true;
    render();
  }
  try{
    const r=await api(`/api/mini-admin/users/${uid}/audit`);
    S.adminSelectedUser=r.user; S.adminAuditData=r; S._admAuditLoading=false;
    window._admPermDraftUid = r.user ? r.user.id : 0;
    window._admPermDraft = JSON.parse(JSON.stringify((r.user && r.user.permissions) || {}));
    if (!S.adminAuditTab || !['info','perms','inv','openings','games','wds','warns','chg','net','pay'].includes(S.adminAuditTab)) S.adminAuditTab='info';
    render();
  }catch(e){ S._admAuditLoading=false; toast((e&&e.message)||'Ошибка загрузки пользователя','err'); }
}
async function admUserAct(uid, body){ try{ const r=await api(`/api/mini-admin/users/${uid}/action`,{method:'POST',body:JSON.stringify(body)}); S.adminSelectedUser=r.user; toast('Выполнено'); openAdmAudit(uid); }catch(e){ toast(e.message,'err'); } }
function admWarnPrompt(uid){ const r=prompt('Причина предупреждения:'); if(r) admUserAct(uid,{action:'warn',reason:r}); }
function admBanPrompt(uid){ const h=prompt('Часов бана (0 = навсегда):','24'); if(h!==null){ const r=prompt('Причина бана:','Нарушение правил')||'Нарушение правил'; admUserAct(uid,{action:'ban',hours:Number(h),reason:r}); } }

function renderAdminCasesSub(stage){
  stage.innerHTML = adminSubShell('Кейсы и призы', `
    <div class="row" style="gap:8px">
      <button class="btn btn-cyan" style="flex:1" onclick="openAdmCaseEditor(null)">+ Создать кейс</button>
      <button class="btn btn-ghost" onclick="openGiftsCatalogModal()">${ic('gift',15,'#4D7CFF')}<span>Каталог (${(GIFT_PRESETS||[]).length})</span></button>
    </div>
    ${(S.cases||[]).map(c=>`<div class="gcard between">
      <div><b>${esc(c.title)}</b> (${fmtStars(c.priceStars)} зв.)<div class="muted">Предметов: ${(c.prizes||[]).length} • Открытий: ${c.openedCount}</div></div>
      <div class="row"><button class="btn btn-ghost btn-sm" onclick="openAdmCaseEditor(${c.id})">Ред.</button><button class="btn btn-danger btn-sm" onclick="delAdmCase(${c.id})">${ic('trash',14)}</button></div>
    </div>`).join('')}
  `);
}
function openAdmCaseEditor(cid){
  const defDisc = Number((S.settings && S.settings.defaultCaseDiscountPct) || 15);
  const c = cid ? (S.cases||[]).find(x=>x.id===cid) : { id:0, title:'', subtitle:'', badgeText:'', badgeColor:'#FFC107', priceStars:50, priceDiscountPct:defDisc, accentColor:'#2952CC', imageUrl:'/api/gift-art/case_neon_start', isActive:true, sortOrder:10, prizes:[] };
  window._editCase = JSON.parse(JSON.stringify(c));
  if (window._editCase.priceDiscountPct == null) window._editCase.priceDiscountPct = defDisc;
  if (!window._editCase.badgeColor) window._editCase.badgeColor = '#FFC107';
  const _mktStars = (slug, fb, disc)=>{
    const mktMap = (S.settings && S.settings.giftMarketStars) || {};
    const pr = GIFT_PRESETS.find(x=>x.slug===slug);
    const mkt = Number(mktMap[slug] || (pr && pr.stars) || fb || 15);
    return Math.max(0.25, floorQuarter(mkt * (1 - Math.max(0, Math.min(60, Number(disc||0)))/100)) || 0.25);
  };
  const _syncGiftPrices = ()=>{
    const ec = window._editCase;
    const d = Number(ec.priceDiscountPct ?? defDisc);
    (ec.prizes||[]).forEach(p=>{
      if (p.prizeType === 'NFT_GIFT' || p.prizeType === 'REGULAR_GIFT'){
        p.starsValue = _mktStars(p.giftSlug, p.starsValue, d);
      }
    });
  };
  _syncGiftPrices();
  const _fmtWeightPct = (pct)=>{
    if (pct >= 1) return pct.toFixed(1) + '%';
    if (pct >= 0.01) return pct.toFixed(3) + '%';
    if (pct >= 0.0001) return pct.toFixed(5) + '%';
    return pct.toFixed(7) + '%';
  };
  const _parsePrizeWeight = (p)=> Math.max(0.000001, Number(p && p.weight != null ? String(p.weight).replace(',', '.') : 100) || 0.000001);
  const _calcCaseStats = (ec)=>{
    const cp = Math.max(0.25, Number(ec.priceStars || 0.25));
    const ps = ec.prizes || [];
    let tw = 0, wv = 0, workW = 0, workWV = 0, jackW = 0, minV = Infinity, playableCount = 0;
    const jackThresh = cp * 6;
    ps.forEach(p=>{
      if (p.dropDisabled) return;
      playableCount++;
      const w = _parsePrizeWeight(p);
      const v = Math.max(0, Number(p.starsValue || 0));
      tw += w;
      wv += w * v;
      if (v > jackThresh) {
        jackW += w;
      } else {
        workW += w;
        workWV += w * v;
      }
      if (v < minV) minV = v;
    });
    if (!playableCount) minV = 0;
    const ev = tw > 0 ? (wv / tw) : 0;
    const rtp = cp > 0 ? (ev / cp) * 100 : 0;
    const workEv = workW > 0 ? (workWV / workW) : 0;
    const workRtp = cp > 0 ? (workEv / cp) * 100 : 0;
    const jackpotPct = tw > 0 ? (jackW / tw) * 100 : 0;
    return { cp, tw, ev, rtp, workEv, workRtp, jackpotPct, hasJackpot: jackW > 0, minV, count: ps.length, playableCount };
  };
  const _renderRtpBannerInner = (ec)=>{
    const st = _calcCaseStats(ec);
    if (!st.count) return `<span class="muted">Добавьте призы для расчёта отдачи кейса.</span>`;
    if (!st.playableCount) return `<div style="padding:8px 10px;border-radius:11px;background:rgba(239,68,68,.12);border:1px solid rgba(239,68,68,.38);font-size:11.5px;color:#FCA5A5">У всех призов отключён дроп — включите выпадение хотя бы для одного приза.</div>`;
    let col = '#00E676', bg = 'rgba(0,230,118,.10)', bd = 'rgba(0,230,118,.32)', note = 'Норма для прибыли площадки.';
    if (st.minV >= st.cp){
      col = '#EF4444'; bg = 'rgba(239,68,68,.12)'; bd = 'rgba(239,68,68,.38)';
      note = `Внимание: минимальный приз (${fmtStars(st.minV)} зв.) не ниже цены кейса (${fmtStars(st.cp)} зв.)! Экономика будет блокировать дорогие дропы.`;
    } else if (st.rtp > 94 || st.workRtp > 92){
      col = '#F59E0B'; bg = 'rgba(245,158,11,.12)'; bd = 'rgba(245,158,11,.36)';
      note = 'По базовым весам отдача завышена. Нажмите «Авто-веса (82%)» или снизьте веса дорогих дропов.';
    }
    const subRow = st.hasJackpot
      ? `<div class="muted" style="font-size:11px;margin-top:2px">Рабочий RTP (без джекпотов >6x): <b>${st.workRtp.toFixed(1)}%</b> • Шанс джекпота: <b>${_fmtWeightPct(st.jackpotPct)}</b></div>`
      : '';
    return `<div style="padding:8px 10px;border-radius:11px;background:${bg};border:1px solid ${bd};font-size:11.5px;line-height:1.38">
      <div class="between"><span>Базовый RTP (по весам):</span><b style="color:${col}">${st.rtp.toFixed(1)}% (~${fmtStars(st.ev)} зв.)</b></div>
      ${subRow}
      <div class="muted" style="font-size:11px;margin-top:2px">${note}</div>
    </div>`;
  };
  window._refreshCaseRtpLive = ()=>{
    const ec = window._editCase;
    const st = _calcCaseStats(ec);
    const box = document.getElementById('admCaseRtpBar');
    if (box) box.innerHTML = _renderRtpBannerInner(ec);
    (ec.prizes||[]).forEach((p, idx)=>{
      const el = document.getElementById('admPrizePct_' + idx);
      if (!el) return;
      if (p.dropDisabled){
        el.textContent = 'Выкл.';
        el.style.color = '#FCA5A5';
      } else if (st.tw > 0){
        const pct = (_parsePrizeWeight(p) / st.tw) * 100;
        el.textContent = _fmtWeightPct(pct);
        el.style.color = 'var(--cyan)';
      }
    });
  };
  window._autoCaseWeights = ()=>{
    const ec = window._editCase;
    const ps = ec.prizes || [];
    if (!ps.length) return;
    const playIdx = [];
    ps.forEach((p, i)=>{ if (!p.dropDisabled) playIdx.push(i); });
    if (!playIdx.length){ toast('Нет активных призов для балансировки','err'); return; }
    const cp = Math.max(0.25, Number(ec.priceStars || 25));
    const targetEv = cp * 0.82;
    const vals = ps.map(p=>Math.max(0.25, Number(p.starsValue || 0)));
    const minV = Math.min(...playIdx.map(i=>vals[i]));
    if (minV >= targetEv){
      playIdx.forEach(i=>{ ps[i].weight = vals[i] <= minV * 1.05 ? 1000 : 1; });
      draw();
      toast('Минимальный приз дороже 82% кейса — вес отдан самому дешёвому призу', 'warn');
      return;
    }
    const jackThresh = cp * 6.0;
    const normIdx = [];
    const jackIdx = [];
    playIdx.forEach(i=>{ if (vals[i] > jackThresh) jackIdx.push(i); else normIdx.push(i); });
    if (!normIdx.length){
      playIdx.forEach(i=>{ ps[i].weight = vals[i] <= minV * 1.05 ? 10000 : 1; });
      draw();
      toast('Все призы намного дороже кейса — вес отдан минимальному призу', 'warn');
      return;
    }
    // 1) Keep ultra-rare chase jackpots (>6x case price) at tiny weights
    // and scale total pool high enough so jackpot EV <= 4% of case price without starving mid drops
    let jSumW = 0, jSumWV = 0;
    const jWeights = {};
    if (jackIdx.length){
      const maxJV = Math.max(...jackIdx.map(i=>vals[i]));
      jackIdx.forEach(i=>{
        const w = Math.max(1, Math.min(3, Math.round(Math.pow(maxJV / vals[i], 0.55))));
        jWeights[i] = w;
        jSumW += w;
        jSumWV += w * vals[i];
      });
    }
    const maxJackEvBudget = Math.max(0.05, Math.min(cp * 0.045, (targetEv - Math.min(...normIdx.map(i=>vals[i]))) * 0.35));
    const minTotalW = jackIdx.length
      ? Math.min(180000, Math.max(10000, Math.ceil(jSumWV / maxJackEvBudget), Math.ceil(jSumW / 0.004)))
      : 10000;
    const workPoolW = Math.max(2000, minTotalW - jSumW);
    const targetWorkEv = Math.max(
      Math.min(...normIdx.map(i=>vals[i])) * 1.01,
      (targetEv * (workPoolW + jSumW) - jSumWV) / workPoolW
    );
    // 2) Smooth tiered base weights for normal/mid prizes so 25/50/75 keep realistic playable drop rates
    const normRaw = normIdx.map(i=>{
      const v = vals[i];
      if (v <= cp * 0.85) return 180 * Math.pow(cp / Math.max(0.25, v), 0.72);
      if (v <= cp * 1.25) return 110 * Math.pow(cp / Math.max(0.25, v), 0.95);
      return 78 * Math.pow(cp / Math.max(0.25, v), 1.28);
    });
    const normExpos = normIdx.map(i=>{
      const v = vals[i];
      return v <= targetWorkEv ? 1.0 : Math.min(2.6, 0.85 + Math.pow(v / targetWorkEv, 0.45));
    });
    let lo = 0.0, hi = 1.0;
    for (let it = 0; it < 36; it++){
      const mid = 0.5 * (lo + hi);
      let sw = 0, wv = 0;
      for (let k = 0; k < normIdx.length; k++){
        const v = vals[normIdx[k]];
        const wi = v <= targetWorkEv ? normRaw[k] : normRaw[k] * Math.pow(mid, normExpos[k]);
        sw += wi; wv += wi * v;
      }
      if ((sw > 0 ? wv / sw : minV) <= targetWorkEv) lo = mid; else hi = mid;
    }
    const normScaled = normIdx.map((idx, k)=> vals[idx] <= targetWorkEv ? normRaw[k] : normRaw[k] * Math.pow(lo, normExpos[k]));
    const normSum = normScaled.reduce((a,b)=>a+b, 0) || 1;
    normIdx.forEach((idx, k)=>{
      ps[idx].weight = Math.max(1, Math.round((normScaled[k] / normSum) * workPoolW));
    });
    jackIdx.forEach(idx=>{
      ps[idx].weight = jWeights[idx] || 1;
    });
    draw();
    toast('Веса сбалансированы под ~82% отдачи');
  };
  const draw = ()=>{
    const ec = window._editCase;
    const st = _calcCaseStats(ec);
    openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
      <div class="modal-hdr"><b>${ec.id?'Редактор кейса':'Новый кейс'}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:8px">
        <div class="field-col">${renderFieldLabel('Название кейса')}<input class="inp" placeholder="Название" value="${esc(ec.title)}" oninput="window._editCase.title=this.value"/></div>
        <div class="field-col">${renderFieldLabel('Описание кейса')}<input class="inp" placeholder="Описание (необязательно)" value="${esc(ec.subtitle)}" oninput="window._editCase.subtitle=this.value"/></div>
        <div class="row">
          <label class="field-col" style="flex:1">${renderFieldLabel('Цена (зв.)')}<input type="number" min="0.25" step="0.25" class="inp" value="${ec.priceStars}" oninput="window._editCase.priceStars=Number(this.value);window._refreshCaseRtpLive()"/></label>
          <label class="field-col" style="flex:1">${renderFieldLabel('Скидка подарков (%)')}<input type="number" min="0" max="60" class="inp" value="${ec.priceDiscountPct??15}" oninput="window._setCaseDisc(this.value)"/></label>
        </div>
        <div class="row">
          <label class="field-col" style="flex:1">${renderFieldLabel('Бейдж')}<input class="inp" placeholder="VIP/ХИТ" value="${esc(ec.badgeText||'')}" oninput="window._editCase.badgeText=this.value"/></label>
          <label class="field-col" style="max-width:110px">${renderFieldLabel('Цвет бейджа')}<input type="color" class="inp" style="height:44px;padding:4px" value="${esc(ec.badgeColor||'#FFC107')}" oninput="window._editCase.badgeColor=this.value"/></label>
        </div>
        <div class="field-col">${renderFieldLabel('Изображение (URL или файл)')}<div class="row"><input class="inp" placeholder="URL или загрузите фото" value="${esc(ec.imageUrl)}" oninput="window._editCase.imageUrl=this.value"/><label class="ios-file-btn btn btn-ghost btn-sm">Фото<input id="admCaseImg" class="ios-file-inp" type="file" accept="image/*"/></label></div></div>
        <div class="between" style="gap:6px">
          <b>Призы (${ec.prizes.length})</b>
          <div class="row" style="gap:6px">
            <button type="button" class="btn btn-ghost btn-sm" onclick="window._autoCaseWeights()">Авто-веса (82%)</button>
            <button type="button" class="btn btn-cyan btn-sm" onclick="window._addCasePrize()">+ Приз</button>
          </div>
        </div>
        <div id="admCaseRtpBar">${_renderRtpBannerInner(ec)}</div>
        <div class="muted" style="font-size:11px">Цены подарков берутся с TG / Fragment / MRKT с учётом скидки кейса (-${ec.priceDiscountPct??15}%) и блокируются от ручного искажения.</div>
        ${ec.prizes.map((p,i)=>{
          const isGift = p.prizeType === 'NFT_GIFT' || p.prizeType === 'REGULAR_GIFT';
          const isOff = !!p.dropDisabled;
          const pct = (!isOff && st.tw > 0) ? (_parsePrizeWeight(p) / st.tw) * 100 : 0;
          const pctTxt = isOff ? 'Выкл.' : _fmtWeightPct(pct);
          return `<div class="gcard col" style="gap:5px;padding:8px;${isOff?'border-color:rgba(239,68,68,.38);opacity:.82':''}">
          <div class="row">
            <div class="field-col" style="flex:1">${renderFieldLabel('Тип')}<select class="sel" onchange="window._setPrizeType(${i},this.value)">
              <option value="NFT_GIFT" ${p.prizeType==='NFT_GIFT'?'selected':''}>NFT подарок</option>
              <option value="REGULAR_GIFT" ${p.prizeType==='REGULAR_GIFT'?'selected':''}>Обычный подарок</option>
              <option value="STARS" ${p.prizeType==='STARS'?'selected':''}>Звёзды</option>
              <option value="PREMIUM" ${p.prizeType==='PREMIUM'?'selected':''}>Premium (-1 = Навсегда)</option>
            </select></div>
            <div class="field-col" style="flex:1">${renderFieldLabel('Пресет (по цене)')}<div class="row" style="gap:4px"><select class="sel" style="flex:1;min-width:0" onchange="window._applyPreset(${i},this.value)">
              <option value="">Пресет подарка...</option>
              ${getSortedGiftPresets(ec.priceDiscountPct, 'asc').map(g=>`<option value="${g.slug}" ${p.giftSlug===g.slug?'selected':''}>${esc(g.title)} [${g.slug.startsWith('reg_')?'Обычн.':'NFT'}] (${fmtStars(_mktStars(g.slug,g.stars,ec.priceDiscountPct))} зв.)</option>`).join('')}
            </select><button type="button" class="btn btn-ghost btn-sm" style="padding:0 9px;min-height:40px" title="Выбрать из каталога" onclick="window._pickCaseGiftFromCatalog(${i})">${ic('gift',14,'#4D7CFF')}</button></div></div>
          </div>
          <div class="row" style="align-items:flex-end">
            <div class="field-col" style="flex:1">${renderFieldLabel('Название')}<input class="inp" placeholder="Название" value="${esc(p.title)}" oninput="window._editCase.prizes[${i}].title=this.value"/></div>
            <div class="field-col" style="max-width:86px">${renderFieldLabel('Цена')}<input type="number" class="inp" style="${isGift?'opacity:.65':''}" title="${isGift?'Авто-цена TG/MRKT':'Звёзд'}" value="${p.starsValue}" ${isGift?'disabled':''} oninput="window._editCase.prizes[${i}].starsValue=Number(this.value);window._refreshCaseRtpLive()"/></div>
            <div class="field-col" style="max-width:96px"><span class="field-lbl" style="display:flex;justify-content:space-between;gap:4px"><span>Вес</span><span id="admPrizePct_${i}" style="color:${isOff?'#FCA5A5':'var(--cyan)'}">${pctTxt}</span></span><input type="number" min="0.000001" step="any" class="inp" title="Вес (от 0.000001)" value="${p.weight}" oninput="window._editCase.prizes[${i}].weight=Math.max(0.000001, Number(String(this.value).replace(',','.'))||0.000001);window._refreshCaseRtpLive()"/></div>
            <button class="btn btn-danger btn-sm" onclick="window._editCase.prizes.splice(${i},1);window._redrawCaseModal()">X</button>
          </div>
          <label class="between" style="padding-top:4px;border-top:1px dashed var(--border)"><span style="font-size:11.5px;color:${isOff?'#FCA5A5':'var(--txt2)'}">Запретить дроп (только витрина)</span>${renderToggleHtml(`onchange="window._editCase.prizes[${i}].dropDisabled=this.checked;window._redrawCaseModal()"`, isOff)}</label>
        </div>`;
        }).join('')}
        <button class="btn btn-emerald" onclick="window._saveEditCase()">Сохранить кейс</button>
      </div></div>`);
    bindIosFileInput('admCaseImg', async (files)=>{ window._editCase.imageUrl = await fileToBase64(files[0]); draw(); });
  };
  window._setCaseDisc = (v)=>{ window._editCase.priceDiscountPct = Math.max(0, Math.min(60, Number(v||0))); _syncGiftPrices(); draw(); };
  window._setPrizeType = (idx, pt)=>{ window._editCase.prizes[idx].prizeType = pt; _syncGiftPrices(); draw(); };
  window._redrawCaseModal = draw;
  window._addCasePrize = ()=>{
    const d = window._editCase.priceDiscountPct ?? defDisc;
    window._editCase.prizes.push({prizeType:'REGULAR_GIFT',giftSlug:'reg_bear',title:'Мишка',rarity:'COMMON',starsValue:_mktStars('reg_bear',15,d),premDays:0,weight:100,dropDisabled:false,imageUrl:'/api/gift-art/reg_bear'});
    draw();
  };
  window._applyPreset = (idx, slug)=>{
    const g=GIFT_PRESETS.find(x=>x.slug===slug); if(!g)return;
    const p=window._editCase.prizes[idx];
    p.giftSlug=g.slug; p.title=g.title; p.rarity=g.rarity;
    p.prizeType = g.slug.startsWith('reg_') ? 'REGULAR_GIFT' : 'NFT_GIFT';
    p.starsValue=_mktStars(g.slug, g.stars, window._editCase.priceDiscountPct ?? defDisc);
    p.imageUrl='/api/gift-art/'+g.slug;
    draw();
  };
  window._pickCaseGiftFromCatalog = (idx)=>{
    const d = window._editCase ? (window._editCase.priceDiscountPct ?? defDisc) : defDisc;
    openGiftsCatalogModal({
      disc: d,
      onPick: (slug)=>{ window._applyPreset(idx, slug); },
      onCancel: ()=>{ draw(); },
    });
  };
  window._saveEditCase = async ()=>{ await api('/api/mini-admin/cases/save',{method:'POST',body:JSON.stringify(window._editCase)}); closeModal(); await loadCasesData(); render(); toast('Кейс сохранён'); };
  draw();
}
async function delAdmCase(cid){ if(!confirm('Удалить кейс?'))return; await api('/api/mini-admin/cases/'+cid,{method:'DELETE'}); await loadCasesData(); render(); }

function renderAdminGamesSub(stage){
  stage.innerHTML = adminSubShell('Управление играми', (S.games||[]).map(g=>`<div class="gcard col" style="gap:8px">
    <div class="between" style="gap:8px">
      <div class="row" style="gap:8px;min-width:0">
        <img id="gmPrev_${esc(g.gameKey)}" src="${blobUrl(g.imageUrl)}" style="width:40px;height:40px;border-radius:10px;object-fit:cover;flex-shrink:0" alt=""/>
        <b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(g.title)} (${esc(g.gameKey)})</b>
      </div>
      <div class="field-col" style="max-width:155px">${renderFieldLabel('Статус')}<select id="gmSt_${esc(g.gameKey)}" class="sel">
        <option value="ENABLED" ${g.statusTag==='ENABLED'?'selected':''}>Включена</option>
        <option value="RESTRICTED" ${g.statusTag==='RESTRICTED'?'selected':''}>Ограничена</option>
        <option value="HIDDEN" ${g.statusTag==='HIDDEN'?'selected':''}>Скрыта</option>
      </select></div>
    </div>
    <div class="row" style="gap:8px">
      <div class="field-col" style="flex:1">${renderFieldLabel('Название')}<input id="gmTitle_${esc(g.gameKey)}" class="inp" value="${esc(g.title)}"/></div>
      <div class="field-col" style="flex:1">${renderFieldLabel('Описание')}<input id="gmSub_${esc(g.gameKey)}" class="inp" value="${esc(g.subtitle)}"/></div>
    </div>
    <div class="field-col">${renderFieldLabel('Изображение (URL или файл)')}<div class="row"><input id="gmImg_${esc(g.gameKey)}" class="inp" value="${esc(g.imageUrl)}"/><label class="ios-file-btn btn btn-ghost btn-sm">Фото<input id="gmImgFile_${esc(g.gameKey)}" class="ios-file-inp" type="file" accept="image/*"/></label></div></div>
    <div class="row">
      <div class="field-col" style="flex:1">${renderFieldLabel('Мин. ставка')}<input id="gmMin_${esc(g.gameKey)}" type="number" min="0.25" step="0.25" class="inp" value="${g.minBet}"/></div>
      <div class="field-col" style="flex:1">${renderFieldLabel('Макс. ставка')}<input id="gmMax_${esc(g.gameKey)}" type="number" min="0.25" step="0.25" class="inp" value="${g.maxBet}"/></div>
      <div class="field-col" style="flex:1">${renderFieldLabel('Edge %')}<input id="gmEdge_${esc(g.gameKey)}" type="number" step="0.5" class="inp" value="${g.houseEdgePct}"/></div>
    </div>
    <button class="btn btn-cyan btn-sm" onclick="saveAdmGame('${esc(g.gameKey)}')">Сохранить</button>
  </div>`).join(''));
  (S.games||[]).forEach(g=>{
    bindIosFileInput('gmImgFile_' + g.gameKey, async (files)=>{
      const b64 = await fileToBase64(files[0]);
      const inp = document.getElementById('gmImg_' + g.gameKey);
      if (inp) inp.value = b64;
      const pv = document.getElementById('gmPrev_' + g.gameKey);
      if (pv) pv.src = b64;
    });
  });
}
async function saveAdmGame(k){
  await api('/api/mini-admin/games/'+encodeURIComponent(k), { method:'POST', body:JSON.stringify({
    title: document.getElementById('gmTitle_'+k)?.value || k,
    subtitle: document.getElementById('gmSub_'+k)?.value || '',
    imageUrl: document.getElementById('gmImg_'+k)?.value || '',
    statusTag: document.getElementById('gmSt_'+k).value,
    minBet: Number(document.getElementById('gmMin_'+k).value),
    maxBet: Number(document.getElementById('gmMax_'+k).value),
    houseEdgePct: Number(document.getElementById('gmEdge_'+k).value),
  })});
  await loadGamesData(); toast('Игра обновлена'); render();
}

function renderAdminWithdrawalsSub(stage){
  const list = S.adminWithdrawals || [];
  const tot = S.adminWithdrawalTotals || { pendingCount:list.length, pendingStars:0, pendingRub:0, pendingTon:0, byKind:{} };
  const bk = tot.byKind || {};
  const gw = S.adminGatewayStatus || {};
  const st = S.settings || {};
  const stK = bk.STARS || { count:0, stars:0, rub:0 };
  const tonK = bk.TON || { count:0, stars:0, rub:0, ton:0 };
  const nftK = bk.NFT_GIFT || { count:0, stars:0, rub:0 };
  const regK = bk.REGULAR_GIFT || { count:0, stars:0, rub:0 };
  const totCard = `<div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.45)">
    <div class="between"><b>Всего готово к выводу</b><span class="badge b-gold">${tot.pendingCount} заявок</span></div>
    <div class="between"><span class="muted">Общая сумма</span><b>${fmtStars(tot.pendingStars)} зв. • ${fmtDec(tot.pendingRub, 2)} ₽ • ${fmtDec(tot.pendingTon||0, 4)} TON</b></div>
    <div class="row" style="gap:6px;flex-wrap:wrap;font-size:11px">
      <span class="badge b-green">Подарки: ${regK.count} (${fmtStars(regK.stars)} зв.)</span>
      <span class="badge b-gold">Звёзды: ${stK.count} (${fmtStars(stK.stars)} зв.)</span>
      <span class="badge b-cyan">TON: ${tonK.count} (${fmtDec(tonK.ton||0, 4)} TON)</span>
      <span class="badge b-purple">NFT: ${nftK.count} (${fmtStars(nftK.stars)} зв.)</span>
    </div>
    <div class="row" style="gap:6px;flex-wrap:wrap;margin-top:2px">
      <button class="btn btn-cyan btn-sm" style="flex:1;min-width:130px" ${list.length?'':'disabled'} onclick="openBatchAutoPayoutModal()">${ic('bolt',14,'#EEF4FF')} Вывести все (Авто)</button>
      <button class="btn btn-emerald btn-sm" style="flex:1;min-width:110px" ${list.length?'':'disabled'} onclick="bulkResolveAdmWd('APPROVED')">${ic('check',14,'#04150A')} Одобрить все</button>
      <button class="btn btn-danger btn-sm" style="flex:1;min-width:110px" ${list.length?'':'disabled'} onclick="bulkResolveAdmWd('REJECTED')">${ic('close',14,'#fff')} Отклонить все</button>
    </div>
    <div class="between" style="padding-top:4px;border-top:1px solid var(--border);font-size:11px;gap:6px;flex-wrap:wrap">
      <div class="row" style="gap:6px;flex-wrap:wrap">
        <span class="badge ${gw.botApiReady?'b-green':'b-red'}">Подарки (@${esc(gw.botUsername||'urbangiftsbot')}${gw.botStarsBalance!=null?' • '+fmtStars(gw.botStarsBalance)+' зв.':''})</span>
        <span class="badge ${gw.telethonReady||gw.nftWebhookReady?'b-green':'b-gold'}">NFT ${gw.telethonReady||gw.nftWebhookReady?'готов':'нужен Userbot'}</span>
        <span class="badge ${gw.tonWebhookReady?'b-green':'b-gold'}">TON/GRAM ${gw.tonMnemonicReady?'12 слов':(gw.tonWebhookReady?'шлюз':'не настроен')}</span>
        <span class="badge ${gw.starsWebhookReady?'b-green':'b-gold'}">Stars ${gw.fragmentReady?'Fragment':(gw.starsWebhookReady?'шлюз':'нужен FRAGMENT_COOKIE')}</span>
      </div>
      <button class="btn btn-ghost btn-sm" style="padding:4px 9px;font-size:11px" onclick="openAutoPayoutGuideModal()">Что нужно?</button>
    </div>
  </div>
  <div class="gcard col" style="gap:7px">
    <div class="between"><b>Включение способов вывода</b><span class="muted" style="font-size:11px">Видно игрокам</span></div>
    <label class="between"><span>Обычные подарки Telegram</span>${renderToggleHtml(`onchange="toggleWdMethod('wdRegGiftDisabledTg',this.checked)"`, !st.wdRegGiftDisabledTg)}</label>
    <label class="between"><span>NFT-подарки</span>${renderToggleHtml(`onchange="toggleWdMethod('wdNftDisabledTg',this.checked)"`, !st.wdNftDisabledTg)}</label>
    <label class="between"><span>Telegram Stars</span>${renderToggleHtml(`onchange="toggleWdMethod('wdStarsDisabledTg',this.checked)"`, !st.wdStarsDisabledTg)}</label>
    <label class="between"><span>TON / GRAM</span>${renderToggleHtml(`onchange="toggleWdMethod('wdTonDisabledTg',this.checked)"`, !st.wdTonDisabledTg)}</label>
  </div>`;
  const empty = S._admLoading ? '<div class="gcard muted" style="text-align:center;padding:24px">Загрузка заявок...</div>' : '<div class="gcard muted">Ожидающих заявок нет</div>';
  stage.innerHTML = adminSubShell('Заявки на вывод', totCard + (!list.length ? empty : list.map(w=>{
    const profRub = Number(w.profitScoreRub || 0);
    const profCol = profRub >= 0 ? '#00E676' : '#FCA5A5';
    return `<div class="gcard col" style="gap:8px">
      <div class="between">
        <b>#${w.id} • @${esc(w.userLogin)}</b>
        <div class="row" style="gap:5px">
          <span class="badge" style="background:rgba(0,230,118,.14);color:${profCol}">Принёс: ${profRub>=0?'+':''}${fmtStars(profRub)} ₽</span>
          <span class="badge b-gold">${esc(ruStatus(w.kind==='GRAM'?'TON':w.kind))}</span>
        </div>
      </div>
      <div>${esc(w.giftTitle || (fmtStars(w.starsAmount)+' зв.'))} (${fmtStars(w.rubEquiv||0)} ₽ / ${fmtStars(w.tonEquiv||w.gramEquiv||0)} TON) -> <code>${esc(w.targetAddress)}</code></div>
      <div class="muted">${fmtDateTime(w.createdAt)}${w.userNote?` • Примечание: ${esc(w.userNote)}`:''}</div>
      <div class="row" style="gap:6px;flex-wrap:wrap">
        <button class="btn btn-cyan btn-sm" style="flex:1" onclick="resolveAdmWd(${w.id},'AUTO')">Авто-вывод</button>
        <button class="btn btn-emerald btn-sm" style="flex:1" onclick="resolveAdmWd(${w.id},'APPROVED')">Одобрить</button>
        <button class="btn btn-danger btn-sm" style="flex:1" onclick="resolveAdmWd(${w.id},'REJECTED')">Отклонить</button>
      </div>
    </div>`;
  }).join('')));
}
async function resolveAdmWd(id, decision){
  try{
    const note = decision==='AUTO' ? '' : (prompt(decision==='APPROVED'?'Комментарий (необязательно):':'Причина отказа:', '') || '');
    const r = await api(`/api/mini-admin/withdrawals/${id}/resolve`, { method:'POST', body:JSON.stringify({ decision, adminNote:note }) });
    toast(decision==='AUTO' ? ('Авто-выплата отправлена: '+(r.autoTxRef||'OK')) : 'Заявка обработана');
    openAdminSec('withdrawals');
  }catch(e){ toast((e&&e.message)||'Ошибка вывода','err'); }
}
async function bulkResolveAdmWd(decision){
  const list = S.adminWithdrawals || [];
  if (!list.length){ toast('Нет ожидающих заявок'); return; }
  const q = decision === 'APPROVED'
    ? `Одобрить ВСЕ ${list.length} заявок вручную?`
    : `Отклонить ВСЕ ${list.length} заявок и вернуть средства/подарки игрокам?`;
  if (!confirm(q)) return;
  try{
    const note = prompt(decision==='APPROVED'?'Общий комментарий (необязательно):':'Общая причина отказа:', '') || '';
    const r = await api('/api/mini-admin/withdrawals/bulk-resolve', {
      method:'POST',
      body: JSON.stringify({ decision, adminNote: note }),
    });
    toast(`Обработано заявок: ${r.processedCount||0}`);
    openAdminSec('withdrawals');
  }catch(e){ toast((e&&e.message)||'Ошибка массовой обработки','err'); }
}

function _computeBatchAutoPlan(){
  const list = (S.adminWithdrawals || []).filter(w=>w.status==='PENDING');
  const unit = (document.getElementById('batchUnitSel')||{}).value || 'STARS';
  const rawBudget = Math.max(0, Number((document.getElementById('batchBudgetInp')||{}).value || 0));
  const spr = Math.max(0.0001, Number((S.settings||{}).starsPerRub || 0.98));
  const budgetStars = unit === 'RUB' ? (rawBudget * spr) : rawBudget;
  const allowPartial = !!((document.getElementById('batchPartialChk')||{}).checked);
  const incStars = !!((document.getElementById('batchKindStars')||{}).checked);
  const incTon = !!((document.getElementById('batchKindTon')||{}).checked);
  const incReg = !!((document.getElementById('batchKindReg')||{}).checked);
  const incNft = !!((document.getElementById('batchKindNft')||{}).checked);
  const filtered = list.filter(w=>{
    const k = String(w.kind||'').toUpperCase();
    if (k==='STARS') return incStars;
    if (k==='TON' || k==='GRAM') return incTon;
    if (k==='REGULAR_GIFT') return incReg;
    return incNft;
  }).slice().sort((a,b)=>(Number(b.profitScoreStars||0)-Number(a.profitScoreStars||0)) || (Number(a.createdAt||0)-Number(b.createdAt||0)) || (a.id-b.id));

  let rem = budgetStars;
  const selected = [];
  const skipped = [];
  for (const w of filtered){
    const amt = Number(w.starsAmount || 0);
    const k = String(w.kind||'').toUpperCase();
    if (rem + 1e-8 >= amt){
      selected.push({ w, payStars: amt, partial: false });
      rem = Math.max(0, rem - amt);
    } else if (allowPartial && rem >= 0.00001 && (k==='STARS' || k==='TON' || k==='GRAM')){
      selected.push({ w, payStars: Math.round(rem*1000000)/1000000, partial: true });
      rem = 0;
    } else {
      skipped.push(w);
    }
  }
  return { selected, skipped, budgetStars, spr };
}

function recalcBatchAutoPreview(){
  const box = document.getElementById('batchAutoPreview');
  if (!box) return;
  const { selected, skipped, spr } = _computeBatchAutoPlan();
  const selStars = selected.reduce((s,x)=>s+x.payStars, 0);
  const selRub = Math.round((selStars / spr) * 1000000) / 1000000;
  const gw = S.adminGatewayStatus || {};
  const warns = [];
  if (selected.some(x=>x.w.kind==='REGULAR_GIFT') && !gw.botApiReady) warns.push('Для обычных подарков нужен BOT_TOKEN.');
  if (selected.some(x=>x.w.kind==='NFT_GIFT') && !gw.telethonReady && !gw.nftWebhookReady) warns.push('Для NFT нужен Userbot (API ID/Hash/Session) или NFT шлюз.');
  if (selected.some(x=>x.w.kind==='TON' || x.w.kind==='GRAM') && !gw.tonWebhookReady) warns.push('Для TON/GRAM задайте 12 слов в GRAM_WALLET_MNEMONIC или TON_PAYOUT_WEBHOOK.');
  if (selected.some(x=>x.w.kind==='STARS') && !gw.starsWebhookReady) warns.push('Для авто-вывода Stars на Fragment кроме 12 слов нужна переменная FRAGMENT_COOKIE (или шлюз AUTO_PAYOUT_WEBHOOK).');

  box.innerHTML = `
    <div class="gcard col" style="gap:6px;border-color:rgba(77,124,255,.45)">
      <div class="between"><b>Попадут в авто-вывод: ${selected.length} заявок</b><b style="color:var(--cyan)">${fmtStars(selStars)} зв. (~${fmtStars(selRub)} ₽)</b></div>
      <div class="muted" style="font-size:11px">Сортировка по прибыли от игрока (сначала самые доходные). Останутся в очереди: ${skipped.length}.</div>
      ${warns.length ? `<div class="muted" style="color:#FDE047;font-size:11px">${warns.map(esc).join(' ')}</div>` : ''}
    </div>
    <div class="col" style="gap:6px;max-height:220px;overflow-y:auto">
      ${!selected.length ? '<div class="muted" style="text-align:center;padding:12px">Увеличьте сумму или выберите типы заявок</div>' : selected.map((x, idx)=>`
        <div class="gcard between" style="padding:8px 10px">
          <div>
            <b>#${x.w.id} @${esc(x.w.userLogin)}</b>
            <span class="muted" style="font-size:11px"> • ${idx===0?'Топ-1 ':''}принёс ${Number(x.w.profitScoreRub||0)>=0?'+':''}${fmtStars(x.w.profitScoreRub||0)} ₽</span>
            <div class="muted" style="font-size:11px">${esc(x.w.giftTitle || ruStatus(x.w.kind==='GRAM'?'TON':x.w.kind))} -> ${esc(x.w.targetAddress)}</div>
          </div>
          <span class="badge ${x.partial?'b-gold':'b-green'}">${fmtStars(x.payStars)} зв.${x.partial?' (часть)':''}</span>
        </div>
      `).join('')}
    </div>`;
  const btn = document.getElementById('batchExecBtn');
  if (btn) btn.disabled = !selected.length;
}

function setBatchBudgetPct(pct){
  const list = (S.adminWithdrawals || []).filter(w=>w.status==='PENDING');
  const totStars = list.reduce((s,w)=>s+Number(w.starsAmount||0), 0);
  const unit = (document.getElementById('batchUnitSel')||{}).value || 'STARS';
  const spr = Math.max(0.0001, Number((S.settings||{}).starsPerRub || 0.98));
  const raw = unit==='RUB' ? ((totStars / spr) * (pct/100)) : (totStars * (pct/100));
  const val = Math.round(raw * 1000000) / 1000000;
  const inp = document.getElementById('batchBudgetInp');
  if (inp){ inp.value = val; recalcBatchAutoPreview(); }
}

function openBatchAutoPayoutModal(){
  const list = (S.adminWithdrawals || []).filter(w=>w.status==='PENDING');
  if (!list.length){ toast('Нет ожидающих заявок'); return; }
  const tot = S.adminWithdrawalTotals || { pendingCount:list.length, pendingStars:0, pendingRub:0, pendingTon:0 };
  const defBudget = Math.round(Number(tot.pendingStars || list.reduce((s,w)=>s+Number(w.starsAmount||0),0)) * 1000000) / 1000000;
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b class="row" style="gap:6px">${ic('bolt',16,'#4D7CFF')}<span>Авто-вывод по бюджету</span></b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:10px">
      <div class="gcard col" style="gap:4px">
        <div class="between"><span>Всего в заявках (${list.length} шт.)</span><b>${fmtStars(tot.pendingStars)} зв. • ${fmtStars(tot.pendingRub)} ₽</b></div>
        <div class="muted" style="font-size:11px">Если бюджета меньше, чем сумма всех заявок, система отдаст приоритет игрокам, которые принесли проекту больше прибыли.</div>
      </div>
      <div class="row" style="gap:8px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Сумма лимита (бюджет)')}<input id="batchBudgetInp" type="number" step="any" min="0" class="inp" value="${defBudget}" oninput="recalcBatchAutoPreview()"/></div>
        <div class="field-col" style="width:128px">${renderFieldLabel('Валюта лимита')}<select id="batchUnitSel" class="sel" onchange="setBatchBudgetPct(100)"><option value="STARS">Звёзды (зв.)</option><option value="RUB">Рубли (₽)</option></select></div>
      </div>
      <div class="row" style="gap:6px;flex-wrap:wrap">
        <button class="chip" onclick="setBatchBudgetPct(25)">25%</button>
        <button class="chip" onclick="setBatchBudgetPct(50)">50%</button>
        <button class="chip" onclick="setBatchBudgetPct(75)">75%</button>
        <button class="chip" onclick="setBatchBudgetPct(100)">Все 100%</button>
      </div>
      <div class="gcard col" style="gap:7px">
        <label class="between"><span>Включить обычные подарки Telegram</span>${renderToggleHtml('id="batchKindReg" onchange="recalcBatchAutoPreview()"', true)}</label>
        <label class="between"><span>Включить заявки на Звёзды</span>${renderToggleHtml('id="batchKindStars" onchange="recalcBatchAutoPreview()"', true)}</label>
        <label class="between"><span>Включить заявки на TON / GRAM</span>${renderToggleHtml('id="batchKindTon" onchange="recalcBatchAutoPreview()"', true)}</label>
        <label class="between"><span>Включить NFT-подарки</span>${renderToggleHtml('id="batchKindNft" onchange="recalcBatchAutoPreview()"', true)}</label>
        <label class="between"><span>Частично добивать остаток (зв. / TON)</span>${renderToggleHtml('id="batchPartialChk" onchange="recalcBatchAutoPreview()"', true)}</label>
      </div>
      <div id="batchAutoPreview" class="col" style="gap:8px"></div>
      <button id="batchExecBtn" class="btn btn-cyan btn-lg" onclick="executeBatchAutoPayout()">Запустить авто-вывод выбранных</button>
    </div></div>`);
  setTimeout(recalcBatchAutoPreview, 30);
}

async function executeBatchAutoPayout(){
  const { selected, budgetStars } = _computeBatchAutoPlan();
  if (!selected.length){ toast('Нет выбранных заявок','err'); return; }
  const btn = document.getElementById('batchExecBtn');
  if (btn){ btn.disabled = true; btn.textContent = 'Отправка...'; }
  try{
    const items = selected.map(x=>({ id: x.w.id, starsAmount: x.payStars }));
    const r = await api('/api/mini-admin/withdrawals/bulk-resolve', {
      method:'POST',
      body: JSON.stringify({
        decision:'AUTO_BATCH',
        budgetStars,
        allowPartial: !!((document.getElementById('batchPartialChk')||{}).checked),
        items,
      }),
    });
    const okC = Number(r.succeededCount || 0);
    const failC = Number(r.failedCount || 0);
    const firstErr = (r.failed && r.failed[0] && r.failed[0].reason) ? (' • ' + r.failed[0].reason) : '';
    closeModal();
    if (okC > 0 && !failC) toast(`Успешно отправлено: ${okC} на ${fmtStars(r.paidStarsSum||0)} зв.`);
    else if (okC > 0) toast(`Отправлено: ${okC}, не прошло: ${failC}${firstErr}`, 'err');
    else toast(`Не удалось отправить (${failC})${firstErr}`, 'err');
    openAdminSec('withdrawals');
  }catch(e){
    toast((e&&e.message)||'Ошибка авто-вывода','err');
    if (btn){ btn.disabled = false; btn.textContent = 'Запустить авто-вывод выбранных'; }
  }
}

async function toggleWdMethod(key, enabled){
  try{ await updSys({ [key]: !enabled }); }catch(e){ toast((e&&e.message)||'Не удалось сохранить','err'); render(); }
}

function openAutoPayoutGuideModal(){
  const gw = S.adminGatewayStatus || {};
  openModal(`<div class="modal-dialog">
    <div class="modal-hdr"><b class="row" style="gap:6px">${ic('wrench',16,'#4D7CFF')}<span>Что нужно для авто-вывода</span></b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:9px;line-height:1.45">
      <div class="gcard col" style="gap:4px">
        <div class="between"><b>1. Обычные подарки (Bot API)</b><span class="badge ${gw.botApiReady?'b-green':'b-red'}">${gw.botApiReady?'Бот подключён':'Нужен токен'}</span></div>
        <div class="muted">12 слов и Fragment НЕ нужны! Нужны только Stars на балансе бота @${esc(gw.botUsername||'urbangiftsbot')}${gw.botStarsBalance!=null?' (сейчас '+fmtStars(gw.botStarsBalance)+' зв.)':''} и привязанный Telegram ID игрока. Доп. комиссии 25 зв. нет — списывается только цена подарка (15/25/50/100 зв.).</div>
      </div>
      <div class="gcard col" style="gap:4px">
        <div class="between"><b>2. NFT-подарки (Userbot аккаунт)</b><span class="badge ${gw.telethonReady||gw.nftWebhookReady?'b-green':'b-gold'}">${gw.telethonReady||gw.nftWebhookReady?'Готов':'Не настроен'}</span></div>
        <div class="muted">Боты не могут владеть NFT напрямую. Нужен рабочий Telegram-аккаунт с NFT и 25 зв. на комиссию, данные с my.telegram.org (API ID + API Hash) и строка сессии (TG_USERBOT_SESSION), либо NFT_PAYOUT_WEBHOOK.</div>
      </div>
      <div class="gcard col" style="gap:4px">
        <div class="between"><b>3. Вывод TON / GRAM (12 слов кошелька)</b><span class="badge ${gw.tonWebhookReady?'b-green':'b-gold'}">${gw.tonMnemonicReady?'12 слов готовы':(gw.tonWebhookReady?'Шлюз':'Не настроен')}</span></div>
        <div class="muted">Пропишите 12 слов кошелька в <code>GRAM_WALLET_MNEMONIC</code> (дополнительно: <code>GRAM_WALLET_VERSION=v4r2</code> или <code>v5r1</code>, <code>GRAM_PAYOUT_ASSET=TON</code> или <code>GRAM</code>, и <code>TONCENTER_API_KEY</code>). На балансе должен быть небольшой запас TON на комиссию сети.</div>
      </div>
      <div class="gcard col" style="gap:4px">
        <div class="between"><b>4. Автопокупка Stars (Fragment)</b><span class="badge ${gw.starsWebhookReady?'b-green':'b-gold'}">${gw.fragmentReady?'Fragment готов':(gw.starsWebhookReady?'Шлюз':'Нужен FRAGMENT_COOKIE')}</span></div>
        <div class="muted">Одни 12 слов Fragment не пропускает: нужны <code>GRAM_WALLET_MNEMONIC</code> + баланс TON + KYC-аккаунт на fragment.com и его cookies в <code>FRAGMENT_COOKIE</code> (минимум 50 зв., только на @username).</div>
      </div>
    </div></div>`);
}

function _biasLabelMeta(b){
  const v = Number(b || 0);
  if (v <= -15) return { txt:`${v} • Режим удержания (дорогие дропы реже)`, col:'#EF4444' };
  if (v >= 15) return { txt:`+${v} • Щедрый режим`, col:'#00E676' };
  return { txt:`${v>0?'+':''}${v} • Сбалансировано`, col:'#4D7CFF' };
}
function onMasterBiasSlide(val){
  const b = Math.max(-50, Math.min(50, Number(val || 0)));
  const edge = Math.round(Math.max(1, Math.min(35, 12 - b * 0.18)) * 100) / 100;
  const boost = b;
  const ratio = Math.round(Math.max(0.15, Math.min(0.85, 0.40 + b * 0.004)) * 100) / 100;
  const eEl = document.getElementById('ecEdge'); if (eEl) eEl.value = edge;
  const bEl = document.getElementById('ecBoost'); if (bEl) bEl.value = boost;
  const rEl = document.getElementById('ecRatio'); if (rEl) rEl.value = ratio;
  const lbl = document.getElementById('ecMasterBiasLbl');
  if (lbl){ const m = _biasLabelMeta(b); lbl.textContent = m.txt; lbl.style.color = m.col; }
}
function _renderEconomyChartCard(){
  const ch = S.adminEconChart;
  if (!ch){
    return `<div class="gcard col" style="gap:8px;border-color:rgba(77,124,255,.4)">
      <div class="between"><b class="row" style="gap:6px">${ic('chart',16,'#4D7CFF')}<span>График прибыли</span></b><button class="btn btn-ghost btn-sm" onclick="changeAdmEconDays(${S.adminEconDays||14})">Загрузить</button></div>
      <div class="muted">Загрузка истории доходов и расходов...</div>
    </div>`;
  }
  const pts = ch.points || [];
  const totIn = pts.reduce((a,p)=>a+Number(p.inflow||0), 0);
  const totOut = pts.reduce((a,p)=>a+Number(p.outflow||0), 0);
  const net = totIn - totOut;
  const maxVal = Math.max(10, ...pts.map(p=>Math.max(Number(p.inflow||0), Number(p.outflow||0))));
  const W = 330, H = 112, padB = 18, padT = 8, plotH = H - padB - padT;
  const stepX = pts.length ? (W - 12) / pts.length : W;
  const bars = pts.map((p, i)=>{
    const x0 = 6 + i * stepX;
    const bw = Math.max(2, (stepX - 3) / 2);
    const hIn = Math.round((Number(p.inflow||0) / maxVal) * plotH);
    const hOut = Math.round((Number(p.outflow||0) / maxVal) * plotH);
    return `<rect x="${x0.toFixed(1)}" y="${(H-padB-hIn).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1,hIn)}" rx="1.5" fill="#00E676" fill-opacity=".85"/>
      <rect x="${(x0+bw+1).toFixed(1)}" y="${(H-padB-hOut).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1,hOut)}" rx="1.5" fill="#EF4444" fill-opacity=".85"/>`;
  }).join('');
  const netPts = pts.map((p, i)=>{
    const cx = 6 + i * stepX + stepX / 2;
    const cy = H - padB - Math.max(0, Math.min(plotH, ((Number(p.net||0) + maxVal) / (2 * maxVal)) * plotH));
    return `${cx.toFixed(1)},${cy.toFixed(1)}`;
  }).join(' ');
  const recent = (ch.recent || []).slice(0, 12);
  return `<div class="gcard col" style="gap:9px;border-color:rgba(77,124,255,.45)">
    <div class="between">
      <b class="row" style="gap:6px">${ic('chart',16,'#4D7CFF')}<span>График прибыли (${ch.days||14}д)</span></b>
      <div class="row" style="gap:4px">${[7,14,30].map(d=>`<button class="chip ${(S.adminEconDays||14)===d?'active':''}" style="min-height:28px;padding:3px 9px" onclick="changeAdmEconDays(${d})">${d}д</button>`).join('')}</div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px">
      <div class="gcard col" style="padding:8px;gap:2px"><span class="muted" style="font-size:10.5px">Заработок</span><b style="color:#00E676">+${fmtStars(totIn)} зв.</b></div>
      <div class="gcard col" style="padding:8px;gap:2px"><span class="muted" style="font-size:10.5px">Потери</span><b style="color:#EF4444">-${fmtStars(totOut)} зв.</b></div>
      <div class="gcard col" style="padding:8px;gap:2px"><span class="muted" style="font-size:10.5px">Прибыль</span><b style="color:${net>=0?'#8FB2FF':'#EF4444'}">${net>=0?'+':''}${fmtStars(net)} зв.</b></div>
    </div>
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:124px;background:rgba(5,6,9,.72);border-radius:14px;padding:4px 0">
      <line x1="6" y1="${H-padB}" x2="${W-6}" y2="${H-padB}" stroke="rgba(148,163,184,.35)" stroke-width="1"/>
      ${bars}
      ${pts.length>1 ? `<polyline points="${netPts}" fill="none" stroke="#4D7CFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>` : ''}
    </svg>
    <div class="between muted" style="font-size:10.5px">
      <span>${pts.length?esc(pts[0].label):''}</span>
      <span>${pts.length>2?esc(pts[Math.floor(pts.length/2)].label):''}</span>
      <span>${pts.length?esc(pts[pts.length-1].label):''}</span>
    </div>
    ${recent.length ? `<div class="col" style="gap:5px;max-height:200px;overflow-y:auto">
      <div class="muted" style="font-size:11px">Последние операции кассы:</div>
      ${recent.map(ev=>`<div class="between" style="font-size:11.5px;padding:5px 8px;border-radius:10px;background:rgba(148,163,184,.08)">
        <div class="col" style="gap:1px;min-width:0"><span><b>${esc(ruStatus(ev.sourceType))}</b> ${ev.userLogin?'@'+esc(ev.userLogin):''}</span><span class="muted" style="font-size:10.5px">${fmtDateTime(ev.createdAt)}${ev.note?' • '+esc(ev.note):''}</span></div>
        <b style="color:${ev.direction==='INFLOW'?'#00E676':'#EF4444'};flex-shrink:0">${ev.direction==='INFLOW'?'+':'-'}${fmtStars(ev.starsAmount)} зв.</b>
      </div>`).join('')}
    </div>` : '<div class="muted" style="font-size:11.5px;text-align:center;padding:4px 0">История операций пуста</div>'}
    <div class="between" style="padding-top:4px;border-top:1px dashed var(--border);gap:6px;flex-wrap:wrap">
      <span class="muted" style="font-size:11px">Очистка и откат экономики</span>
      <div class="row" style="gap:6px">
        ${((S.settings&&S.settings.economyBackup&&S.settings.economyBackup.exists)?`<button type="button" class="btn btn-ghost btn-sm" style="border-color:rgba(16,185,129,.45);color:#34D399" onclick="openRestoreEconomyConfirmModal()">${ic('refresh',13,'#34D399')}<span>Восстановить</span></button>`:'')}
        <button type="button" class="btn btn-danger btn-sm" onclick="openClearEconomyConfirmModal()">${ic('trash',13,'#FCA5A5')}<span>Очистить историю</span></button>
      </div>
    </div>
  </div>`;
}
function openClearEconomyConfirmModal(){
  openModal(`<div class="modal-dialog">
    <div class="modal-hdr">
      <b class="row" style="gap:7px;color:#FCA5A5">${ic('trash',16,'#FCA5A5')}<span>Очистить экономику?</span></b>
      <button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button>
    </div>
    <div class="modal-body col" style="gap:11px">
      <div class="muted" style="line-height:1.45">Записи графика и операций кассы будут удалены. Перед очисткой автоматически сохранится резервная копия — вы сможете вернуть все значения кнопкой «Восстановить».</div>
      <label class="gcard between" style="cursor:pointer">
        <span style="font-size:13px">Обнулить Приход и Расход</span>
        ${renderToggleHtml('id="ecClearResetTotals"', true)}
      </label>
      <label class="gcard between" style="cursor:pointer">
        <span style="font-size:13px">Обнулить Резерв банка и Smart Pool</span>
        ${renderToggleHtml('id="ecClearResetPoolReserve"', true)}
      </label>
      <div class="row" style="gap:8px;margin-top:2px">
        <button type="button" class="btn btn-ghost" style="flex:1" onclick="closeModal()">Отмена</button>
        <button type="button" id="ecClearConfirmBtn" class="btn btn-danger" style="flex:1" onclick="confirmClearEconomyHistory()">Очистить</button>
      </div>
    </div>
  </div>`);
}
async function confirmClearEconomyHistory(){
  const btn = document.getElementById('ecClearConfirmBtn');
  const resetTotals = !!document.getElementById('ecClearResetTotals')?.checked;
  const resetPoolReserve = !!document.getElementById('ecClearResetPoolReserve')?.checked;
  if (btn){ btn.disabled = true; btn.textContent = 'Очистка...'; }
  try{
    const r = await api('/api/mini-admin/economy/clear', {
      method: 'POST',
      body: JSON.stringify({ resetTotals, resetPoolReserve, days: S.adminEconDays || 14 }),
    });
    if (r.settings) S.settings = r.settings;
    if (r.chart) S.adminEconChart = r.chart;
    closeModal();
    toast('Экономика очищена (резервная копия сохранена)');
    render();
  }catch(e){
    toast((e&&e.message)||'Не удалось очистить экономику', 'err');
    if (btn){ btn.disabled = false; btn.textContent = 'Очистить'; }
  }
}
function openRestoreEconomyConfirmModal(){
  const bk = S.settings && S.settings.economyBackup;
  if (!bk || !bk.exists){ toast('Резервная копия не найдена', 'warn'); return; }
  openModal(`<div class="modal-dialog">
    <div class="modal-hdr">
      <b class="row" style="gap:7px;color:#34D399">${ic('refresh',16,'#34D399')}<span>Восстановить экономику?</span></b>
      <button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button>
    </div>
    <div class="modal-body col" style="gap:10px">
      <div class="muted" style="line-height:1.45">Будет восстановлена сохранённая копия от ${bk.savedAt ? esc(fmtDateTime(bk.savedAt)) : 'прошлой очистки'}:</div>
      <div class="gcard col" style="gap:6px;font-size:12.5px">
        <div class="between"><span>Приход:</span><b style="color:var(--emerald)">+${fmtStars(bk.totalIn||0)} зв.</b></div>
        <div class="between"><span>Расход:</span><b style="color:var(--red)">-${fmtStars(bk.totalOut||0)} зв.</b></div>
        <div class="between"><span>Резерв банка:</span><b style="color:var(--gold2)">${fmtStars(bk.reserve||0)} зв.</b></div>
        <div class="between"><span>Smart Pool:</span><b style="color:var(--cyan)">${fmtStars(bk.smartPool||0)} зв.</b></div>
        <div class="between"><span>Записей в графике/логе:</span><b>${Number(bk.ledgerCount||0)}</b></div>
      </div>
      <div class="row" style="gap:8px;margin-top:2px">
        <button type="button" class="btn btn-ghost" style="flex:1" onclick="closeModal()">Отмена</button>
        <button type="button" id="ecRestoreConfirmBtn" class="btn btn-emerald" style="flex:1" onclick="confirmRestoreEconomyHistory()">Восстановить</button>
      </div>
    </div>
  </div>`);
}
async function confirmRestoreEconomyHistory(){
  const btn = document.getElementById('ecRestoreConfirmBtn');
  if (btn){ btn.disabled = true; btn.textContent = 'Восстановление...'; }
  try{
    const r = await api('/api/mini-admin/economy/restore', {
      method: 'POST',
      body: JSON.stringify({ days: S.adminEconDays || 14 }),
    });
    if (r.settings) S.settings = r.settings;
    if (r.chart) S.adminEconChart = r.chart;
    closeModal();
    toast('Экономика успешно восстановлена', 'ok');
    render();
  }catch(e){
    toast((e&&e.message)||'Не удалось восстановить экономику', 'err');
    if (btn){ btn.disabled = false; btn.textContent = 'Восстановить'; }
  }
}
async function changeAdmEconDays(days){
  S.adminEconDays = days;
  try{
    S.adminEconChart = await api('/api/mini-admin/economy/chart?days=' + days);
    render();
  }catch(e){ toast(e.message,'err'); }
}

function renderAdminEconomySub(stage){
  const st = S.settings || {};
  const curEdge = Number(st.houseEdgePct ?? 12);
  const curBoost = Math.max(-50, Math.min(50, Number(st.luckyWinBoostPct ?? 0)));
  const bm = _biasLabelMeta(curBoost);
  const updTime = st.ratesUpdatedAt ? fmtDateTime(st.ratesUpdatedAt) : '—';
  const giftUpdTime = st.giftPricesUpdatedAt ? fmtDateTime(st.giftPricesUpdatedAt) : '—';
  if (!S.adminEconChart && !S._admChartFetching){
    S._admChartFetching = true;
    api('/api/mini-admin/economy/chart?days='+(S.adminEconDays||14)).then(r=>{ S.adminEconChart=r; S._admChartFetching=false; if(S.tab==='admin'&&S.adminSection==='economy') render(); }).catch(()=>{ S._admChartFetching=false; });
  }
  const diffC = Number(st.realCashflowDiffStars || 0);
  const diffSign = diffC >= 0 ? '+' : '-';
  stage.innerHTML = adminSubShell('Экономика и курсы', `
    ${_renderEconomyChartCard()}
    <div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.35)">
      <div class="col" style="gap:6px;padding-bottom:8px;border-bottom:1px dashed var(--border)">
        <div class="between"><span>Всего пополнено звёзд (только пополнения)</span><b style="color:var(--emerald)">+${fmtStars(st.realTopupStars||0)} зв.</b></div>
        <div class="between"><span>Всего выведено звёзд (одобренные выводы)</span><b style="color:var(--red)">-${fmtStars(st.realWithdrawStars||0)} зв.</b></div>
        <div class="between"><span>Разница (${diffC>=0?'в плюсе':'в минусе'})</span><b style="color:${diffC>=0?'#00E676':'#EF4444'}">${diffSign}${fmtStars(Math.abs(diffC))} зв.</b></div>
      </div>
      <div class="between"><span>Приход (ставки / пополнения)</span><b style="color:var(--emerald)">+${fmtStars(st.economyTotalIn)} зв.</b></div>
      <div class="between"><span>Расход (выигрыши / выводы)</span><b style="color:var(--red)">-${fmtStars(st.economyTotalOut)} зв.</b></div>
      <div class="between"><span>Текущий резерв банка</span><b style="color:var(--gold2)">${fmtStars(st.economyReserve)} зв.</b></div>
      <div class="between"><span>Подарки у игроков (в инвентаре)</span><b style="color:#F59E0B">${fmtStars(st.invLiabilityStars||0)} зв.</b></div>
      <div class="between"><span>Свободный резерв (с учётом инвентаря)</span><b style="color:var(--green)">${fmtStars(st.effectiveReserve??st.economyReserve)} зв.</b></div>
      <div class="between"><span>Smart Pool (отдача игрокам)</span><b style="color:var(--cyan)">${fmtStars(st.smartPoolStars)} зв.</b></div>
      ${(st.economyBackup && st.economyBackup.exists) ? `<div class="between" style="padding-top:6px;border-top:1px dashed var(--border);gap:6px">
        <span class="muted" style="font-size:11px">Доступна копия (${fmtStars(st.economyBackup.reserve||0)} рез. / ${fmtStars(st.economyBackup.smartPool||0)} pool)</span>
        <button type="button" class="btn btn-ghost btn-sm" style="border-color:rgba(16,185,129,.45);color:#34D399" onclick="openRestoreEconomyConfirmModal()">Восстановить</button>
      </div>` : ''}
      <label class="field-col">
        ${renderFieldLabel('Ручная корректировка резерва (зв.)')}
        <input id="ecReserve" type="number" step="1" class="inp" value="${Number(st.economyReserve||0)}"/>
      </label>
    </div>

    <div class="gcard col" style="gap:10px;border-color:rgba(77,124,255,.45)">
      <div class="between">
        <b>Баланс выигрышей и отдачи</b>
        <b id="ecMasterBiasLbl" style="font-size:12px;color:${bm.col}">${bm.txt}</b>
      </div>
      <div class="muted" style="line-height:1.38">При -50% шанс дорогих дропов снижается сильнее всего (от -50% на топ-призе до мягкого снижения на дешёвых), а в бусте отображается прямо -50 .. +50.</div>
      <input id="ecMasterBias" type="range" min="-50" max="50" step="1" value="${Math.round(curBoost)}" style="width:100%" oninput="onMasterBiasSlide(this.value)"/>
      <div class="between muted" style="font-size:11px"><span>-50 (Строго)</span><span>0 (Баланс)</span><span>+50 (Щедро)</span></div>
      <label class="between">
        <span style="font-size:13px">Применить комиссию ко всем мини-играм сразу</span>
        ${renderToggleHtml(`id="ecSyncAllGames"`, true)}
      </label>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Комиссия площадки %')}<input id="ecEdge" type="number" step="0.5" class="inp" value="${curEdge}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Буст побед (-50..+50)')}<input id="ecBoost" type="number" min="-50" max="50" step="1" class="inp" value="${curBoost}"/></label>
      </div>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Макс. выплата от банка (0.1–0.9)')}<input id="ecRatio" type="number" step="0.05" class="inp" value="${st.maxPayoutRatio??0.4}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Защита кассы (мин. резерв зв.)')}<input id="ecMinRes" type="number" class="inp" value="${st.minReserveStars??250}"/></label>
      </div>
      <label class="field-col">${renderFieldLabel('Комиссия Апгрейдера % (снижает шанс попадания, 0–60%)')}<input id="ecUpPenalty" type="number" min="0" max="60" step="1" class="inp" value="${st.upgraderPenaltyPct??20}"/></label>
    </div>

    <div class="gcard col" style="gap:8px;border-color:rgba(0,230,118,.38)">
      ${(()=>{
        const ff = st.fakeFeed || { enabled:true, ruPct:60, enPct:40, minStars:100, maxStars:200, intervalSec:4, tiers:[{min:100,max:150,pct:98},{min:150,max:190,pct:1},{min:190,max:200,pct:1}] };
        const ts = Array.isArray(ff.tiers) && ff.tiers.length === 3 ? ff.tiers : [{min:100,max:150,pct:98},{min:150,max:190,pct:1},{min:190,max:200,pct:1}];
        return `<label class="between"><b>Фейк-лента выигрышей (Кейсы)</b>${renderToggleHtml(`id="ffEnabled"`, ff.enabled!==false)}</label>
        <div class="row" style="gap:8px">
          <label class="field-col" style="flex:1">${renderFieldLabel('Интервал (сек)')}<input id="ffInt" type="number" min="2" max="30" class="inp" value="${ff.intervalSec??4}"/></label>
          <label class="field-col" style="flex:1">${renderFieldLabel('RU ники (%)')}<input id="ffRuPct" type="number" min="0" max="100" class="inp" value="${ff.ruPct??60}"/></label>
        </div>
        <div class="row" style="gap:8px">
          <label class="field-col" style="flex:1">${renderFieldLabel('Мин. сумма (зв.)')}<input id="ffMinSt" type="number" min="1" class="inp" value="${ff.minStars??100}"/></label>
          <label class="field-col" style="flex:1">${renderFieldLabel('Макс. сумма (зв.)')}<input id="ffMaxSt" type="number" min="1" class="inp" value="${ff.maxStars??200}"/></label>
        </div>
        ${[0,1,2].map(i=>`<div class="row" style="gap:6px">
          <label class="field-col" style="flex:1">${renderFieldLabel(`Тир ${i+1}: От`)}<input id="ffTMin${i}" type="number" class="inp" value="${ts[i].min}"/></label>
          <label class="field-col" style="flex:1">${renderFieldLabel('До')}<input id="ffTMax${i}" type="number" class="inp" value="${ts[i].max}"/></label>
          <label class="field-col" style="flex:1">${renderFieldLabel('Шанс %')}<input id="ffTPct${i}" type="number" class="inp" value="${ts[i].pct}"/></label>
        </div>`).join('')}`;
      })()}
    </div>

    <div class="gcard col" style="gap:8px;border-color:rgba(167,139,250,.4)">
      <label class="between">
        <b>Умная система (Smart Economy)</b>
        ${renderToggleHtml(`id="ecSmartOn"`, st.smartEconomyEnabled !== false)}
      </label>
      <div class="muted" style="font-size:11.5px">Работает исключительно от маржи дома: автоматически держит заданную прибыль площадки и даёт ~80% зацепов за счёт пула возврата без ручного процента зацепа.</div>
      <label class="field-col">${renderFieldLabel('Маржа дома (1–50%)')}<input id="ecSmartMargin" type="number" min="1" max="50" step="1" class="inp" value="${st.smartHouseMarginPct??25}"/></label>
    </div>

    <div class="gcard col" style="gap:9px;border-color:rgba(16,185,129,.35)">
      <div class="between">
        <b>Курс TON и цены TG / MRKT</b>
        <span class="badge b-gold">${esc(st.ratesSource||'Биржа')}</span>
      </div>
      <div class="between" style="font-size:13px"><span>1 TON сейчас:</span><b style="color:var(--emerald)">${Number(st.tonRubRate||63.5).toFixed(2)} ₽</b></div>
      <div class="muted" style="font-size:11px">Курс: ${esc(updTime)} • Цены подарков: ${esc(giftUpdTime)} • Мин. вывод: ${fmtStars(st.minWithdrawStars??100)} зв. / ${fmtDec(st.minWithdrawTon??0.8, 4)} TON (~${fmtDec((st.minWithdrawTon??0.8)*(st.tonRubRate||63.5), 2)} ₽)</div>
      <label class="between">
        <span style="font-size:13px">Авто-обновление курса с интернета</span>
        ${renderToggleHtml(`id="ecGramAuto"`, st.gramAutoRate !== false)}
      </label>
      <button class="btn btn-ghost btn-sm" onclick="refreshLiveRatesAdmin()">${ic('refresh',15,'#4D7CFF')}<span>Обновить курс TON и цены подарков</span></button>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('1 TON в рублях (₽)')}<input id="ecTonRub" type="number" step="0.5" class="inp" value="${st.tonRubRate||63.5}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Звёзд сайта за 1 ₽ (от 0.0001)')}<input id="ecSpr" type="number" min="0.0001" step="0.0001" class="inp" value="${st.starsPerRub??0.98}"/></label>
      </div>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Звёзд сайта за 1 star (от 0.0001)')}<input id="ecSpx" type="number" min="0.0001" step="0.0001" class="inp" value="${st.starsPerXtr??1.0}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Мин. вывод Stars (от 0.25)')}<input id="ecMinWd" type="number" min="0.25" step="0.25" class="inp" value="${Number(st.minWithdrawStars??100)}"/></label>
      </div>
      <div class="row" style="gap:8px;align-items:flex-end">
        <label class="field-col" style="flex:1">${renderFieldLabel('Мин. вывод TON (от 0.00001)')}<input id="ecMinWdTon" type="number" min="0.00001" step="any" class="inp" value="${Number(st.minWithdrawTon??0.8)}"/></label>
        <div class="row" style="gap:6px;padding-bottom:2px">
          <button type="button" class="chip" onclick="setMinWdTestPreset(0.25,0.00001)">Тест 0.25</button>
          <button type="button" class="chip" onclick="setMinWdTestPreset(100,0.8)">Сброс</button>
        </div>
      </div>
    </div>

    <div class="gcard col" style="gap:8px">
      <b>Тарифы Premium</b>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 10д (внутр. зв.)')}<input id="ecPremSt10" type="number" class="inp" value="${st.premStars10d||120}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 30д (внутр. зв.)')}<input id="ecPremSt30" type="number" class="inp" value="${st.premStars30d||290}"/></label>
      </div>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 10д (₽)')}<input id="ecPremRub10" type="number" class="inp" value="${st.prem10dRub||79}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 30д (₽)')}<input id="ecPremRub30" type="number" class="inp" value="${st.prem30dRub||179}"/></label>
      </div>
      <div class="row" style="gap:8px">
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 10д (TG stars)')}<input id="ecPremXtr10" type="number" class="inp" value="${st.stars10dPrice||99}"/></label>
        <label class="field-col" style="flex:1">${renderFieldLabel('Premium 30д (TG stars)')}<input id="ecPremXtr30" type="number" class="inp" value="${st.stars30dPrice||199}"/></label>
      </div>
      <label class="field-col">${renderFieldLabel('Скидка Premium (%)')}<input id="ecPremDisc" type="number" class="inp" value="${st.premDiscountPct||0}"/></label>
    </div>
    <button class="btn btn-cyan" onclick="saveAdmEconomy()">Сохранить экономику и курсы</button>
  `);
}
async function refreshLiveRatesAdmin(){
  try{
    toast('Запрос актуального курса и цен подарков...');
    const r = await api('/api/mini-admin/rates/refresh', { method:'POST' });
    S.settings = r.settings;
    await loadCasesData().catch(()=>{});
    toast(`Обновлено: 1 TON = ${Number(S.settings.tonRubRate||0).toFixed(2)} ₽`, 'ok');
    render();
  }catch(e){ toast((e&&e.message)||'Не удалось обновить курс','err'); }
}
function setMinWdTestPreset(starsMin, tonMin){
  const sEl = document.getElementById('ecMinWd');
  const tEl = document.getElementById('ecMinWdTon');
  if (sEl) sEl.value = starsMin;
  if (tEl) tEl.value = tonMin;
}
async function saveAdmEconomy(){
  try{
    const minWdSt = Number(document.getElementById('ecMinWd').value);
    const minWdTn = Number(document.getElementById('ecMinWdTon').value);
    const ruP = Math.max(0, Math.min(100, Number(document.getElementById('ffRuPct')?.value ?? 60)));
    const fakeFeed = {
      enabled: !!document.getElementById('ffEnabled')?.checked,
      intervalSec: Math.max(2, Math.min(30, Number(document.getElementById('ffInt')?.value || 4))),
      ruPct: ruP,
      enPct: 100 - ruP,
      minStars: Number(document.getElementById('ffMinSt')?.value || 100),
      maxStars: Number(document.getElementById('ffMaxSt')?.value || 200),
      tiers: [0,1,2].map(i=>({
        min: Number(document.getElementById('ffTMin'+i)?.value || 100),
        max: Number(document.getElementById('ffTMax'+i)?.value || 200),
        pct: Number(document.getElementById('ffTPct'+i)?.value || 0),
      })),
    };
    const r = await api('/api/mini-admin/economy', { method:'POST', body:JSON.stringify({
      masterBiasPct: Number(document.getElementById('ecMasterBias').value),
      syncAllGamesEdge: !!document.getElementById('ecSyncAllGames')?.checked,
      houseEdgePct: Number(document.getElementById('ecEdge').value),
      maxPayoutRatio: Number(document.getElementById('ecRatio').value),
      minReserveStars: Number(document.getElementById('ecMinRes').value),
      luckyWinBoostPct: Number(document.getElementById('ecBoost').value),
      upgraderPenaltyPct: Number(document.getElementById('ecUpPenalty')?.value ?? 20),
      fakeFeed,
      economyReserve: Number(document.getElementById('ecReserve').value),
      smartEconomyEnabled: !!document.getElementById('ecSmartOn')?.checked,
      smartHouseMarginPct: Number(document.getElementById('ecSmartMargin').value),
      gramAutoRate: !!document.getElementById('ecGramAuto')?.checked,
      tonRubRate: Number(document.getElementById('ecTonRub').value),
      starsPerRub: Number(document.getElementById('ecSpr').value),
      starsPerXtr: Number(document.getElementById('ecSpx').value),
      premStars10d: Number(document.getElementById('ecPremSt10').value),
      premStars30d: Number(document.getElementById('ecPremSt30').value),
      prem10dRub: Number(document.getElementById('ecPremRub10').value),
      prem30dRub: Number(document.getElementById('ecPremRub30').value),
      stars10dPrice: Number(document.getElementById('ecPremXtr10').value),
      stars30dPrice: Number(document.getElementById('ecPremXtr30').value),
      premDiscountPct: Number(document.getElementById('ecPremDisc').value),
      minWithdrawStars: Math.max(0.25, isFinite(minWdSt) && minWdSt > 0 ? minWdSt : 0.25),
      minWithdrawTon: Math.max(0.00001, isFinite(minWdTn) && minWdTn > 0 ? minWdTn : 0.00001),
    }) });
    S.settings = r.settings;
    S._fakeFeedItems = null;
    toast('Экономика и курсы обновлены');
    render();
  }catch(e){ toast((e&&e.message)||'Ошибка сохранения','err'); }
}

function renderAdminCalendarSub(stage){
  if (!window._calDraft){
    window._calDraft = JSON.parse(JSON.stringify((S.settings && S.settings.calendar) || { enabled:true, resetOnMiss:true, days:[] }));
  }
  const cd = window._calDraft;
  const days = Array.isArray(cd.days) ? cd.days : [];
  stage.innerHTML = adminSubShell('Календарь наград', `
    <div class="gcard col" style="gap:8px">
      <label class="between"><span>Календарь включён в магазине</span>${renderToggleHtml(`onchange="window._calDraft.enabled=this.checked"`, cd.enabled!==false)}</label>
      <label class="between"><span>Сбрасывать прогресс при пропуске дня</span>${renderToggleHtml(`onchange="window._calDraft.resetOnMiss=this.checked"`, cd.resetOnMiss!==false)}</label>
    </div>

    <div class="gcard col" style="gap:8px;border-color:rgba(77,124,255,.5)">
      <b>Автозаполнение с выгодой дома</b>
      <div class="muted">Система автоматически подберёт призы (звёзды, подарки, Premium) и условия оборота так, чтобы площадка оставалась в плюсе на заданный %.</div>
      <div class="row" style="gap:8px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Дней в календаре (3–30)')}<input id="calAutoDays" type="number" min="3" max="30" class="inp" value="${Math.max(3,days.length||7)}"/></div>
        <div class="field-col" style="flex:1">${renderFieldLabel('Целевая выгода % (10–90)')}<input id="calAutoProfit" type="number" min="10" max="90" class="inp" value="35"/></div>
      </div>
      <button class="btn btn-cyan btn-sm" onclick="admCalAutofill()">${ic('sparkles',15,'#EEF4FF')}<span>Автозаполнить с выгодой</span></button>
    </div>

    <div class="between"><b>Дни календаря (${days.length})</b><button class="btn btn-ghost btn-sm" onclick="admCalAddDay()">+ День</button></div>
    ${days.map((d, i)=>`<div class="gcard col" style="gap:7px">
      <div class="between">
        <b>День ${i+1}</b>
        <button class="btn btn-danger btn-sm" onclick="admCalRemoveDay(${i})">${ic('trash',13)}</button>
      </div>
      <div class="row" style="gap:6px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Заголовок')}<input class="inp" value="${esc(d.title||'')}" oninput="window._calDraft.days[${i}].title=this.value"/></div>
        <div class="field-col" style="max-width:130px">${renderFieldLabel('Тип')}<select class="sel" onchange="window._calSetType(${i},this.value)">
          <option value="STARS" ${d.rewardType==='STARS'?'selected':''}>Звёзды</option>
          <option value="GIFT" ${d.rewardType==='GIFT'?'selected':''}>Подарок</option>
          <option value="PREMIUM" ${d.rewardType==='PREMIUM'?'selected':''}>Premium</option>
        </select></div>
      </div>
      ${d.rewardType==='GIFT' ? `<div class="field-col">${renderFieldLabel('Подарок из каталога (по цене)')}<select class="sel" onchange="window._calSetGift(${i},this.value)">
        <option value="">Выберите подарок...</option>
        ${getSortedGiftPresets(0, 'asc').map(g=>`<option value="${g.slug}" ${d.giftSlug===g.slug?'selected':''}>${esc(g.title)} [${g.slug.startsWith('reg_')?'Обычн.':'NFT'}] (${fmtStars(getGiftLiveStars(g))} зв.)</option>`).join('')}
      </select></div>` : ''}
      <div class="row" style="gap:6px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Звёзд / Ценность')}<input type="number" step="0.1" class="inp" value="${d.starsValue||0}" oninput="window._calDraft.days[${i}].starsValue=Number(this.value)"/></div>
        ${d.rewardType==='PREMIUM' ? `<div class="field-col" style="flex:1">${renderFieldLabel('Дней Premium')}<input type="number" class="inp" value="${d.premDays||10}" oninput="window._calDraft.days[${i}].premDays=Number(this.value)"/></div>` : ''}
      </div>
      <div class="row" style="gap:6px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Время (сек)')}<input type="number" class="inp" value="${d.minTimeSec||0}" oninput="window._calDraft.days[${i}].minTimeSec=Number(this.value)"/></div>
        <div class="field-col" style="flex:1">${renderFieldLabel('Пополн. (₽)')}<input type="number" class="inp" value="${d.minTopupRub||0}" oninput="window._calDraft.days[${i}].minTopupRub=Number(this.value)"/></div>
      </div>
      <div class="row" style="gap:6px">
        <div class="field-col" style="flex:1">${renderFieldLabel('Мин. игр')}<input type="number" class="inp" value="${d.minGamesCount||0}" oninput="window._calDraft.days[${i}].minGamesCount=Number(this.value)"/></div>
        <div class="field-col" style="flex:1">${renderFieldLabel('Оборот ставок (зв.)')}<input type="number" class="inp" value="${d.minGameBetStars||0}" oninput="window._calDraft.days[${i}].minGameBetStars=Number(this.value)"/></div>
      </div>
    </div>`).join('')}
    <button class="btn btn-emerald" onclick="admCalSave()">Сохранить календарь</button>
  `);
}
window._calSetType = (i, rt)=>{
  const d = window._calDraft.days[i];
  d.rewardType = rt;
  if (rt === 'GIFT' && !d.giftSlug){
    d.giftSlug = 'reg_bear'; d.title = 'Мишка'; d.starsValue = 15; d.imageUrl = '/api/gift-art/reg_bear';
  }
  render();
};
window._calSetGift = (i, slug)=>{
  const g = GIFT_PRESETS.find(x=>x.slug===slug);
  if (!g) return;
  const d = window._calDraft.days[i];
  d.giftSlug = g.slug; d.title = g.title; d.starsValue = getGiftLiveStars(g); d.imageUrl = '/api/gift-art/' + g.slug;
  render();
};
function admCalAddDay(){
  if (!window._calDraft) return;
  const n = (window._calDraft.days || []).length + 1;
  window._calDraft.days.push({ day:n, title:`Бонус ${n*5} зв.`, rewardType:'STARS', starsValue:n*5, premDays:0, giftSlug:'', imageUrl:'/api/gift-art/stars_pack', minTimeSec:60, minTopupRub:0, minGamesCount:1, minGameBetStars:20 });
  render();
}
function admCalRemoveDay(idx){
  if (!window._calDraft) return;
  window._calDraft.days.splice(idx, 1);
  window._calDraft.days.forEach((d, k)=>{ d.day = k + 1; });
  render();
}
async function admCalAutofill(){
  try{
    const daysCount = Number(document.getElementById('calAutoDays')?.value || 7);
    const targetHouseProfitPct = Number(document.getElementById('calAutoProfit')?.value || 35);
    const r = await api('/api/mini-admin/calendar/autofill', { method:'POST', body:JSON.stringify({
      daysCount, targetHouseProfitPct,
      enabled: window._calDraft?.enabled !== false,
      resetOnMiss: window._calDraft?.resetOnMiss !== false,
    })});
    S.settings = r.settings;
    window._calDraft = JSON.parse(JSON.stringify(r.calendar));
    toast('Календарь автоматически заполнен!');
    render();
  }catch(e){ toast(e.message,'err'); }
}
async function admCalSave(){
  try{
    const payload = window._calDraft || { enabled:true, resetOnMiss:true, days:[] };
    payload.days.forEach((d, i)=>{ d.day = i + 1; });
    const r = await api('/api/mini-admin/calendar/save', { method:'POST', body:JSON.stringify(payload) });
    S.settings = r.settings;
    window._calDraft = JSON.parse(JSON.stringify(r.calendar));
    toast('Календарь сохранён!');
    render();
  }catch(e){ toast(e.message,'err'); }
}

function renderAdminSupportSub(stage){
  const all = S.adminSupport || [];
  const mainList = all.filter(t => String(t.status||'').toUpperCase() !== 'TECH_SECTION');
  const techList = all.filter(t => String(t.status||'').toUpperCase() === 'TECH_SECTION');
  const isTech = S.adminSupportTab === 'TECH';
  const curList = isTech ? techList : mainList;
  const kindRu = k => k==='REPORT'?'Жалоба':(k==='BAN_APPEAL'?'Апелляция':(k==='AD_COOP'?'Реклама':'Вопрос'));
  stage.innerHTML = adminSubShell('Техподдержка', `
    <div class="seg-box">
      <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(${isTech?100:0}%)"></div>
      <button class="seg-btn ${!isTech?'active':''}" onclick="animateSegSwitch(this,0,()=>{S.adminSupportTab='TICKETS';render()})">Жалобы (${mainList.length})</button>
      <button class="seg-btn ${isTech?'active':''}" onclick="animateSegSwitch(this,1,()=>{S.adminSupportTab='TECH';render()})">Тех. раздел (${techList.length})</button>
    </div>
    ${S._admLoading && !all.length ? '<div class="gcard muted" style="text-align:center;padding:24px">Загрузка обращений...</div>' :
    !curList.length ? `<div class="gcard muted" style="text-align:center;padding:20px">${isTech?'В тех. разделе пусто':'Обращений пока нет'}</div>` :
    curList.map(t=>{
      const m = ticketStatusMeta(t.status);
      return `<div class="gcard pressable col" style="gap:6px;border-color:${m.badge}66" onclick="openTicketFullscreen(${t.id}, true)">
        <div class="between">
          <div class="row" style="gap:6px;min-width:0;flex-wrap:wrap">
            ${t.priority?`<span class="badge b-admin">VIP !</span>`:''}
            <span class="badge" style="background:rgba(16,42,118,.52);color:#C7DCFF">${kindRu(t.ticketKind)}</span>
            ${t.userIsBanned?`<span class="badge b-red">ЗАБАНЕН</span>`:`<span class="badge b-green">АКТИВЕН</span>`}
            <span class="badge b-gold">${Number(t.userWarningsCount||0)}/3 пред.</span>
            ${t.hasMedia?ic('cam',13,'#4D7CFF'):''}
          </div>
          <span class="badge" style="background:${m.badge}33;color:${m.badge}">${esc(m.label)}</span>
        </div>
        <div style="font-weight:800">#${t.id} @${esc(t.userLogin)} • ${esc(t.subject)}</div>
        <div class="muted">${esc((t.messageText||'').slice(0,110))}</div>
      </div>`;
    }).join('')}
  `);
}

function renderAdminSecuritySub(stage){
  stage.innerHTML = adminSubShell('Поиск по коду безопасности', `<div class="gcard col" style="gap:10px">
    <div class="field-col">${renderFieldLabel('Код безопасности (5 символов)')}<div class="row"><input id="secSearchInp" class="inp" maxlength="5" placeholder="Введите код"/><button class="btn btn-cyan btn-sm" onclick="lookupSecCode()">Найти</button></div></div>
    <div id="secLookupRes" class="col" style="gap:8px"></div>
  </div>`);
}
async function lookupSecCode(){
  const r = await api('/api/mini-admin/security-lookup?code='+encodeURIComponent(document.getElementById('secSearchInp').value));
  document.getElementById('secLookupRes').innerHTML = (r.users||[]).map(u=>`<div class="gcard between"><b>@${esc(u.login)} (${esc(u.fullName)})</b><span>${fmtStars(u.stars)} зв.</span></div>`).join('') || '<div class="muted">Не найдено</div>';
}

function renderAdminLipSub(stage){
  stage.innerHTML = adminSubShell('lip-аккаунты (Wi-Fi)', `<button class="btn btn-cyan btn-sm" onclick="loadLipClusters()">Сканировать сети</button><div id="lipResBox" class="col" style="gap:8px"></div>`);
  loadLipClusters();
}
async function loadLipClusters(){
  const r = await api('/api/mini-admin/lip-accounts');
  const box = document.getElementById('lipResBox'); if(!box) return;
  box.innerHTML = (r.clusters||[]).map(cl=>`<div class="gcard col"><b>Wi-Fi: ${esc(cl.ssid)}</b>${cl.accounts.map(a=>`<div class="muted">@${esc(a.login)} • ${esc(a.deviceModel)}</div>`).join('')}</div>`).join('') || '<div class="muted">Совпадений Wi-Fi пока нет</div>';
}

function renderAdminAdsSub(stage){
  const ads = S.ads || [];
  stage.innerHTML = adminSubShell('Реклама и Макеты', `
    <div class="gcard col" style="gap:10px;border-color:rgba(77,124,255,.5)">
      <b>Визуальный редактор на страницах</b>
      <div class="muted">Перейдите на любой экран в режиме редактирования, чтобы выделить область прямо в нужном месте и сразу увидеть, как подстроятся соседние блоки.</div>
      <div class="wrap">${AD_PAGES.map(pg=>`<button class="chip" onclick="jumpToAdEditPage('${esc(pg.key)}')">${ic('edit',12,'#4D7CFF')}<span>${esc(pg.title)}</span></button>`).join('')}</div>
      <button class="btn btn-cyan" onclick="openNewAdAt('cases','TOP')">+ Создать рекламную область вручную</button>
    </div>
    <div class="gcard col" style="gap:8px">
      <div class="between"><b>Все рекламные блоки (${ads.length})</b><button class="btn btn-ghost btn-sm" onclick="loadAdsData(true).then(render)">Обновить</button></div>
      ${!ads.length ? `<div class="muted">Области ещё не созданы. Нажмите кнопку «Ред. рекламу» на любом экране или создайте блок выше.</div>` : ads.map(a=>`
        <div class="gcard col" style="gap:6px;opacity:${a.isActive?1:.62}">
          <div class="between">
            <div>
              <b>#${a.id} • ${a.hasAd ? esc(a.adTitle||'Реклама') : 'Тут может быть ваша реклама'}</b>
              <div class="muted">${esc(adPageTitle(a.pageKey))} • ${esc(adPosTitle(a.slotPos))}</div>
            </div>
            <span class="badge ${a.isActive?'b-gold':'b-admin'}">${a.isActive?'ВКЛ':'СКРЫТА'}</span>
          </div>
          <div class="row" style="gap:6px;flex-wrap:wrap">
            <button class="btn btn-cyan btn-sm" onclick="openAdEditorModal(${a.id})">Настроить вид</button>
            <button class="btn btn-ghost btn-sm" onclick="jumpToAdEditPage('${esc(a.pageKey)}')">На экран</button>
            <button class="btn btn-ghost btn-sm" onclick="quickToggleAdActive(${a.id})">${a.isActive?'Скрыть':'Показать'}</button>
            <button class="btn btn-danger btn-sm" onclick="deleteAdSlot(${a.id})">Удалить</button>
          </div>
        </div>
      `).join('')}
    </div>
  `);
}
async function jumpToAdEditPage(pageKey){
  S.layoutEditMode = true;
  await loadAdsData(true);
  if (pageKey === 'cases'){ S.tab = 'cases'; S.activeCaseId = 0; }
  else if (pageKey === 'case_detail'){
    S.tab = 'cases';
    if (!S.activeCaseId && (S.cases||[]).length) S.activeCaseId = S.cases[0].id;
  }
  else if (pageKey === 'games'){ S.tab = 'games'; S.activeGameKey = ''; }
  else if (pageKey === 'game_play'){
    S.tab = 'games';
    if (!S.activeGameKey && (S.games||[]).length) S.activeGameKey = S.games[0].gameKey;
  }
  else if (pageKey === 'settings'){ S.tab = 'settings'; }
  else if (pageKey === 'admin'){ S.tab = 'admin'; S.adminSection = 'menu'; }
  render();
  toast('Режим редактирования: ' + adPageTitle(pageKey));
}

function renderAdminSpecialSub(stage){
  const st = S.settings || {};
  stage.innerHTML = adminSubShell('Спец. действия', `
    <div class="gcard col" style="gap:8px">
      <label class="between"><span>Технические работы</span>${renderToggleHtml(`onchange="updSys({maintenanceEnabled:this.checked})"`, st.maintenanceEnabled)}</label>
      <label class="between"><span>Пропускать модераторов при тех. работах</span>${renderToggleHtml(`onchange="updSys({maintenanceAllowModerators:this.checked})"`, st.maintenanceAllowModerators)}</label>
      <label class="between"><span>Принудительно отключить Жидкое стекло</span>${renderToggleHtml(`onchange="updSys({forceDisableGlassMiniApp:this.checked})"`, st.forceDisableGlassMiniApp)}</label>
      <label class="between"><span>Отключить вход по Telegram</span>${renderToggleHtml(`onchange="updSys({tgAuthDisabledMiniApp:this.checked})"`, st.tgAuthDisabledMiniApp)}</label>
      <label class="between"><span>Отключить оплату Telegram Stars</span>${renderToggleHtml(`onchange="updSys({payStarsDisabledTg:this.checked})"`, st.payStarsDisabledTg)}</label>
      <label class="between"><span>Отключить оплату TON</span>${renderToggleHtml(`onchange="updSys({payGramDisabledTg:this.checked})"`, st.payGramDisabledTg)}</label>
      <label class="between"><span>Вывод: обычные подарки Telegram</span>${renderToggleHtml(`onchange="toggleWdMethod('wdRegGiftDisabledTg',this.checked)"`, !st.wdRegGiftDisabledTg)}</label>
      <label class="between"><span>Вывод: NFT-подарки</span>${renderToggleHtml(`onchange="toggleWdMethod('wdNftDisabledTg',this.checked)"`, !st.wdNftDisabledTg)}</label>
      <label class="between"><span>Вывод: Telegram Stars</span>${renderToggleHtml(`onchange="toggleWdMethod('wdStarsDisabledTg',this.checked)"`, !st.wdStarsDisabledTg)}</label>
      <label class="between"><span>Вывод: TON / GRAM</span>${renderToggleHtml(`onchange="toggleWdMethod('wdTonDisabledTg',this.checked)"`, !st.wdTonDisabledTg)}</label>
      <label class="between"><span>Sandbox тест оплат</span>${renderToggleHtml(`onchange="updSys({paymentSandbox:this.checked})"`, st.paymentSandbox)}</label>
      <label class="between"><span>Умная система экономики (Smart Economy)</span>${renderToggleHtml(`onchange="updSys({smartEconomyEnabled:this.checked})"`, st.smartEconomyEnabled !== false)}</label>
    </div>
    <div class="gcard col" style="gap:8px">
      <b>Сезоны и тарифы</b>
      <label class="between"><span>Снег</span>${renderToggleHtml(`onchange="updSys({snowEnabled:this.checked})"`, st.snowEnabled)}</label>
      <label class="between"><span>Осень</span>${renderToggleHtml(`onchange="updSys({autumnEnabled:this.checked})"`, st.autumnEnabled)}</label>
      <label class="between"><span>Весна</span>${renderToggleHtml(`onchange="updSys({springEnabled:this.checked})"`, st.springEnabled)}</label>
      <label class="between"><span>Лето</span>${renderToggleHtml(`onchange="updSys({summerEnabled:this.checked})"`, st.summerEnabled)}</label>
      <label class="between"><span>Хэллоуин</span>${renderToggleHtml(`onchange="updSys({halloweenEnabled:this.checked})"`, st.halloweenEnabled)}</label>
      <div class="field-col">${renderFieldLabel('TON кошелёк приёма оплат')}<input id="spTonAddr" class="inp" placeholder="UQ..." value="${esc(st.tonWalletAddress||'')}"/></div>
      <button class="btn btn-cyan btn-sm" onclick="updSys({tonWalletAddress:document.getElementById('spTonAddr').value})">Сохранить кошелёк</button>
    </div>
    <div class="gcard col" style="gap:8px">
      <b>Реферальная программа</b>
      <div class="muted" style="font-size:11.5px">При первом пополнении друга от 10 ₽ пригласивший также получает разовый бонус 5 ₽ звёздами.</div>
      <div class="field-col">${renderFieldLabel('Процент реферальных выплат (0–100%)')}<input id="spRefPct" type="number" min="0" max="100" step="0.5" class="inp" value="${st.referralCommissionPct??15}"/></div>
      <button class="btn btn-cyan btn-sm" onclick="updSys({referralCommissionPct:Number(document.getElementById('spRefPct').value)})">Сохранить реферальный %</button>
    </div>
  `);
}
async function updSys(patch){ const r=await api('/api/mini-admin/settings',{method:'POST',body:JSON.stringify(patch)}); S.settings=r.settings; applyThemeAndGlass(); startSeasonalRenderer(); toast('Сохранено'); }

// ============================================================================
// NAVIGATION BAR (4 TABS) & MAIN BOOTSTRAP
// ============================================================================
function _getNavTabs(){
  if (!S.user || S.activeCaseId || S.activeGameKey || (S.tab==='admin' && S.adminSection!=='menu')) return [];
  const tabs = [
    { id:'cases', lbl:'Кейсы', svg:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 7h-2.18A3 3 0 0 0 12 4.35 3 3 0 0 0 6.18 7H4c-1.1 0-2 .9-2 2v3h9V9h2v3h9V9c0-1.1-.9-2-2-2zM11 14H3v6c0 1.1.9 2 2 2h6v-8zm2 0v8h6c1.1 0 2-.9 2-2v-6h-8z"/></svg>' },
    { id:'games', lbl:'Игры', svg:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17 6H7c-2.76 0-5 2.24-5 5v4c0 1.66 1.34 3 3 3 1.15 0 2.15-.65 2.65-1.6L8.8 14h6.4l1.15 2.4c.5.95 1.5 1.6 2.65 1.6 1.66 0 3-1.34 3-3v-4c0-2.76-2.24-5-5-5zm-8 6H7v2H5v-2H3v-2h2V8h2v2h2v2zm6.5 1a1.25 1.25 0 1 1 0-2.5 1.25 1.25 0 0 1 0 2.5zm3-3a1.25 1.25 0 1 1 0-2.5 1.25 1.25 0 0 1 0 2.5z"/></svg>' },
  ];
  if (S.user.hasAnyAdminHub) tabs.push({ id:'admin', lbl:'Админка', svg:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/></svg>' });
  tabs.push({ id:'settings', lbl:'Настройки', svg:'<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>' });
  return tabs;
}
function syncBottomBar(){
  const host = document.getElementById('bottomBarHost');
  if (!host) return;
  const tabs = _getNavTabs();
  if (!tabs.length){ host.innerHTML = ''; return; }
  const idx = Math.max(0, tabs.findIndex(t=>t.id===S.tab));
  const pctW = 100 / tabs.length;
  const keySig = tabs.map(t=>t.id).join(',');
  const bar = host.querySelector('.bottom-bar');
  if (bar && bar.getAttribute('data-keys') === keySig){
    const pill = bar.querySelector('.nav-pill');
    if (pill){
      pill.style.width = `calc(${pctW}% - 3px)`;
      pill.style.transform = `translateX(${idx*100}%)`;
    }
    const btns = bar.querySelectorAll('.nav-item');
    tabs.forEach((t, i)=>{ if (btns[i]) btns[i].classList.toggle('active', S.tab === t.id); });
    return;
  }
  host.innerHTML = `<div class="bottom-bar-wrap"><div class="bottom-bar" data-keys="${keySig}">
    <div class="nav-pill" style="width:calc(${pctW}% - 3px);transform:translateX(${idx*100}%)"></div>
    ${tabs.map(t=>`<button class="nav-item ${S.tab===t.id?'active':''}" onclick="switchTab('${t.id}')">${t.svg}<span>${t.lbl}</span></button>`).join('')}
  </div></div>`;
}
function switchTab(tabId){
  S._animateTab = S.tab !== tabId;
  S.tab = tabId;
  S.islandCollapsed = false;
  S.islandExpandedAtScroll = -1;
  if (tabId === 'admin') S.adminSection = 'menu';
  render();
  S._animateTab = false;
  if (tabId==='cases') loadCasesData().then(render).catch(()=>{});
  if (tabId==='games') loadGamesData().then(render).catch(()=>{});
  if (tabId==='settings') loadSettingsData().then(render).catch(()=>{});
}

function render(){
  applyThemeAndGlass();
  syncTgBackButton();
  const root = document.getElementById('appRoot');
  if (!S.user){
    const fab = document.getElementById('layoutEditFab'); if (fab) fab.remove();
    return renderAuthGate();
  }
  if (S.user.isBanned && !S.user.isAdmin){
    const fab = document.getElementById('layoutEditFab'); if (fab) fab.remove();
    return renderBlockedGate('ban');
  }
  const st = S.settings || {};
  const privBypass = S.user.isAdmin || (S.user.isModerator && st.maintenanceAllowModerators) || !!(S.user.permissions?.fastConnect || S.user.permissions?.canBypassMaintenance);
  if (st.maintenanceEnabled && !privBypass){
    const fab = document.getElementById('layoutEditFab'); if (fab) fab.remove();
    return renderBlockedGate('maint');
  }
  if (!document.getElementById('tabStage') || !document.getElementById('topBannerHost') || !document.getElementById('bottomBarHost')){
    root.innerHTML = `<div id="topBannerHost"></div><div id="tabStage" style="flex:1;display:flex;flex-direction:column;overflow:hidden"></div><div id="bottomBarHost"></div>`;
  }
  syncTopGreetingBanner();
  const stage = document.getElementById('tabStage');
  stage.classList.toggle('tab-enter', !!S._animateTab);
  if (S.tab==='cases') renderCasesScreen(stage);
  else if (S.tab==='games') renderGamesScreen(stage);
  else if (S.tab==='admin') renderAdminHubScreen(stage);
  else renderSettingsScreen(stage);
  const scroller = stage.querySelector('.screen-scroll');
  if (scroller) scroller.addEventListener('scroll', () => handleStageScroll(scroller), { passive: true });
  syncBottomBar();
  syncLayoutEditFab();
  applyFloatingMode();
}

function _handleOrderCelebration(co){
  if (!co) return;
  const lbl = co.itemKind === 'STARS_TOPUP'
    ? `+${fmtStars(co.creditedStars||0)} зв. зачислены на баланс!`
    : (co.planDays ? `Подписка Premium на ${co.planDays} дн. активирована!` : 'Оплата Telegram Stars подтверждена!');
  showPaymentSuccessOverlay('Оплата выполнена!', lbl);
  api('/api/stars/ack-celebrated', { method:'POST', body:JSON.stringify({ orderId: co.id }) }).catch(()=>{});
}

async function onUserReady(bundle=null){
  applyThemeAndGlass();
  startSeasonalRenderer();
  hydrateUserCache();
  render();
  syncTopGreetingBanner();
  if (bundle && bundle.notices) checkStartupNotices(bundle.notices);
  else if ((S.noticesCache||[]).length) checkStartupNotices(S.noticesCache);
  if (bundle && bundle.celebrateOrder) _handleOrderCelebration(bundle.celebrateOrder);
  const hasFullBundle = !!(bundle && Array.isArray(bundle.cases) && Array.isArray(bundle.games));
  if (!hasFullBundle){
    Promise.all([loadCasesData(), loadGamesData(), loadSettingsData()]).then(()=>render()).catch(()=>{});
  }
  if (S.activePollTimer) clearInterval(S.activePollTimer);
  S.activePollTimer = setInterval(async ()=>{
    if (!S.user || Date.now() < (S._pickingFileUntil||0)) return;
    try{
      const r = await api('/api/heartbeat', { method:'POST', body:JSON.stringify({ deltaSec:25, device:{ model:navigator.platform, os:'Mini App' } }) });
      S.user = r.user; S.settings = r.settings || S.settings;
      S.unseenNoticeCount = r.unseenNoticeCount || 0;
      if (Array.isArray(r.notices)) S.noticesCache = r.notices;
      if (r.ads && !S.layoutEditMode) S.ads = r.ads;
      syncTopGreetingBanner();
      if (r.celebrateOrder) _handleOrderCelebration(r.celebrateOrder);
    }catch(_){}
  }, 25000);
}

function hideSplashLoader(){
  const el = document.getElementById('appSplashLoader');
  if (!el || el.dataset.hiding) return;
  el.dataset.hiding = '1';
  el.classList.add('hide');
  setTimeout(()=>{ try{ el.remove(); }catch(_){} }, 360);
}

async function bootstrapApp(){
  try{
    const initData = tgApp ? tgApp.initData : '';
    const r = await api('/api/bootstrap', { method:'POST', body:JSON.stringify({ initData, device:{ model:navigator.platform, os:'Telegram Mini App' } }) });
    S.settings = r.settings || {};
    S.ads = r.ads || [];
    S.adminClaimable = !!r.adminClaimable;
    applyThemeAndGlass();
    startSeasonalRenderer();
    if (!r.authenticated){ S.user = null; render(); return; }
    S.token = r.token; localStorage.setItem('carbonup_ma_token', S.token);
    applyBundle(r);
    await onUserReady(r);
  }catch(e){ toast('Ошибка запуска: '+e.message,'err'); render(); }
  finally{ hideSplashLoader(); }
}

document.addEventListener('visibilitychange', ()=>{ if (!document.hidden) catchUpFakeFeed(); });
window.addEventListener('focus', ()=>{ catchUpFakeFeed(); });
window.addEventListener('pageshow', ()=>{ catchUpFakeFeed(); });
if (tgApp && tgApp.onEvent){
  try{ tgApp.onEvent('activated', ()=>{ catchUpFakeFeed(); }); }catch(_){}
}
bootstrapApp();
</script>
</body>
</html>""".replace(
    "__GIFT_PRESETS_JSON__",
    json.dumps(
        sorted(TG_NFT_GIFTS + TG_REGULAR_GIFTS, key=lambda x: (float(x.get("stars") or 0), str(x.get("title") or ""))),
        ensure_ascii=False,
    ),
)


# ==============================================================================
# 11. MEDIA, WEBHOOK & SERVER STARTUP
# ==============================================================================
async def handle_index(_request: web.Request) -> web.Response:
    resp = web.Response(text=MINI_APP_HTML, content_type="text/html", charset="utf-8")
    resp.enable_compression()
    return resp


async def handle_admin_portal(_request: web.Request) -> web.Response:
    resp = web.Response(text=ADMIN_PORTAL_HTML, content_type="text/html", charset="utf-8")
    resp.enable_compression()
    return resp


async def handle_gift_art(request: web.Request) -> web.Response:
    slug = re.sub(r"[^a-zA-Z0-9_-]", "", str(request.match_info.get("slug", "stars_pack")))
    inm = request.headers.get("If-None-Match", "")
    cached = GIFT_BYTES_CACHE.get(slug)
    if not cached and slug in GIFT_IMAGE_CANDIDATES:
        cached = await fetch_gift_image_to_cache(slug)
    if cached:
        body, ctype, etag = cached
        if inm == etag:
            return web.Response(status=304, headers={"ETag": etag, "Cache-Control": "public, max-age=3600, must-revalidate"})
        return web.Response(body=body, content_type=ctype, headers={"ETag": etag, "Cache-Control": "public, max-age=3600, must-revalidate"})
    raw, etag = get_cached_svg_art(slug)
    svg_cc = "no-store, max-age=0" if slug in GIFT_IMAGE_CANDIDATES else "public, max-age=86400"
    if inm == etag and slug not in GIFT_IMAGE_CANDIDATES:
        return web.Response(status=304, headers={"ETag": etag, "Cache-Control": svg_cc})
    return web.Response(body=raw, content_type="image/svg+xml", charset="utf-8", headers={"ETag": etag, "Cache-Control": svg_cc})


async def handle_ton_open(request: web.Request) -> web.Response:
    w = html_lib.escape(str(request.query.get("wallet") or DEFAULT_ADMIN_WALLET))
    amt = html_lib.escape(str(request.query.get("amount") or "1000000000"))
    com = html_lib.escape(str(request.query.get("comment") or ""))
    ton_val = html_lib.escape(str(request.query.get("ton") or "1"))
    ton_uri = f"ton://transfer/{urllib.parse.quote(w)}?amount={urllib.parse.quote(amt)}&text={urllib.parse.quote(com)}"
    html_page = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Оплата {ton_val} TON — URBAN GIFTS</title>
<style>body{{margin:0;background:#050608;color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px}}
.box{{max-width:420px;width:100%;background:#141720;border:1px solid #262B38;border-radius:22px;padding:22px;text-align:center}}
.btn{{display:block;width:100%;padding:14px;border-radius:14px;background:linear-gradient(135deg,#091D54,#163896);border:1px solid rgba(91,135,255,.46);color:#EEF4FF;font-weight:800;text-decoration:none;margin-top:12px}}
code{{display:block;word-break:break-all;background:#0B0D12;border:1px solid #262B38;padding:10px;border-radius:12px;margin:8px 0;font-size:12px}}</style>
</head><body><div class="box">
<h2>URBAN GIFTS • {ton_val} TON</h2>
<p style="color:#94A3B8">Нажмите кнопку ниже для оплаты через GRAM кошелёк.</p>
<code>{w}</code><code>Комментарий: {com}</code>
<a class="btn" href="{html_lib.escape(ton_uri)}">Открыть GRAM кошелек</a>
</div><script>setTimeout(function(){{try{{window.location.href={json.dumps(ton_uri)};}}catch(_){{}}}},180);</script></body></html>"""
    return web.Response(text=html_page, content_type="text/html", charset="utf-8")


async def handle_tg_wallet_pay(request: web.Request) -> web.Response:
    w = html_lib.escape(str(request.query.get("wallet") or DEFAULT_ADMIN_WALLET))
    amt = html_lib.escape(str(request.query.get("amount") or "1000000000"))
    com = html_lib.escape(str(request.query.get("comment") or ""))
    ton_val = html_lib.escape(str(request.query.get("ton") or "1"))
    ton_uri = f"ton://transfer/{urllib.parse.quote(w)}?amount={urllib.parse.quote(amt)}&text={urllib.parse.quote(com)}"
    html_page = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Telegram кошелек — URBAN GIFTS</title>
<style>body{{margin:0;background:#050608;color:#F8FAFC;font-family:-apple-system,BlinkMacSystemFont,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;padding:20px}}
.box{{max-width:420px;width:100%;background:#141720;border:1px solid #262B38;border-radius:22px;padding:22px;text-align:center}}
.btn{{display:block;width:100%;padding:14px;border-radius:14px;background:linear-gradient(135deg,#091D54,#163896);border:1px solid rgba(91,135,255,.46);color:#EEF4FF;font-weight:800;text-decoration:none;margin-top:12px}}
.btn2{{display:block;width:100%;padding:12px;border-radius:14px;background:#0B0D12;border:1px solid #262B38;color:#F8FAFC;font-weight:700;text-decoration:none;margin-top:8px}}
code{{display:block;word-break:break-all;background:#0B0D12;border:1px solid #262B38;padding:10px;border-radius:12px;margin:8px 0;font-size:12px}}</style>
</head><body><div class="box">
<h2>URBAN GIFTS • Telegram кошелек</h2>
<p style="color:#94A3B8">Перевод <b>{ton_val} TON</b> с предзаполненными реквизитами и комментарием:</p>
<code>{w}</code><code>{com}</code>
<a class="btn" href="{html_lib.escape(ton_uri)}">Оплатить в Telegram кошельке</a>
<a class="btn2" href="https://t.me/wallet">Открыть @wallet</a>
</div><script>setTimeout(function(){{try{{window.location.href={json.dumps(ton_uri)};}}catch(_){{}}}},180);</script></body></html>"""
    return web.Response(text=html_page, content_type="text/html", charset="utf-8")


async def handle_avatar_media(request: web.Request) -> web.Response:
    uid = int(request.match_info.get("uid", 0))
    now_ts = time.monotonic()
    inm = request.headers.get("If-None-Match", "")
    cached = AVATAR_CACHE.get(uid)
    if cached and (now_ts - cached[3]) < 300.0:
        body, ctype, etag, _ = cached
        if inm == etag:
            return web.Response(status=304, headers={"ETag": etag, "Cache-Control": "private, max-age=300"})
        return web.Response(body=body, content_type=ctype, headers={"ETag": etag, "Cache-Control": "private, max-age=300"})

    def _fetch_avatar(target_uid: int) -> str:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT avatar_b64 FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
                row = cur.fetchone()
                return str((row or {}).get("avatar_b64") or "")

    raw = await run_db(_fetch_avatar, uid)
    if raw.startswith("data:"):
        m = re.match(r"data:([^;]+);base64,(.*)", raw, re.S)
        if m:
            body = base64.b64decode(m.group(2))
            etag = f'"cu-av-{uid}-{hashlib.sha1(body[:256]).hexdigest()[:10]}"'
            if len(AVATAR_CACHE) >= 64:
                oldest_uid = min(AVATAR_CACHE.items(), key=lambda kv: kv[1][3])[0]
                AVATAR_CACHE.pop(oldest_uid, None)
            AVATAR_CACHE[uid] = (body, m.group(1), etag, now_ts)
            if inm == etag:
                return web.Response(status=304, headers={"ETag": etag, "Cache-Control": "private, max-age=300"})
            return web.Response(body=body, content_type=m.group(1), headers={"ETag": etag, "Cache-Control": "private, max-age=300"})
    return web.Response(body=MINI_PNG_ICON, content_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


async def handle_tonconnect_manifest(request: web.Request) -> web.Response:
    capture_public_url(request)
    base = get_public_url() or f"{request.scheme}://{request.host}"
    return web.json_response({"url": base, "name": "URBAN GIFTS", "iconUrl": f"{base}/icon.png"})


async def handle_icon_png(request: web.Request) -> web.Response:
    etag = f'"cu-icon-{hashlib.sha1(MINI_PNG_ICON).hexdigest()[:10]}"'
    if request.headers.get("If-None-Match", "") == etag:
        return web.Response(status=304, headers={"ETag": etag, "Cache-Control": "public, max-age=86400, immutable"})
    return web.Response(body=MINI_PNG_ICON, content_type="image/png", headers={"ETag": etag, "Cache-Control": "public, max-age=86400, immutable"})


async def handle_tg_webhook(request: web.Request) -> web.Response:
    sec = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if WEBHOOK_SECRET and sec != WEBHOOK_SECRET:
        return web.Response(status=403)
    upd = safe_json_loads(await request.text(), {})
    if isinstance(upd, dict):
        asyncio.create_task(handle_tg_update(upd))
    return web.Response(text="ok")


@web.middleware
async def error_middleware(request: web.Request, handler: Callable) -> web.StreamResponse:
    capture_public_url(request)
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception as e:
        log.exception("Unhandled error on %s %s: %s", request.method, request.path, e)
        if request.path.startswith("/api/"):
            return web.json_response({"error": str(e)}, status=500)
        return web.Response(text="Internal Error", status=500)


async def on_startup(_app: web.Application) -> None:
    global HTTP_SESSION, BOT_POLL_TASK, LOGIN_ALERTS_TASK, RATES_SYNC_TASK
    HTTP_SESSION = aiohttp.ClientSession()
    get_db_executor()
    await run_db(init_db)
    pub = get_public_url()
    if USE_WEBHOOK and pub and BOT_TOKEN:
        await tg_api("setWebhook", {"url": f"{pub}/webhook", "secret_token": WEBHOOK_SECRET})
    elif ENABLE_BOT_POLLING and BOT_TOKEN:
        BOT_POLL_TASK = asyncio.create_task(bot_poll_loop())
    LOGIN_ALERTS_TASK = asyncio.create_task(login_alerts_loop())
    RATES_SYNC_TASK = asyncio.create_task(live_rates_loop())
    asyncio.create_task(prewarm_gift_art())


async def on_cleanup(_app: web.Application) -> None:
    for t in (BOT_POLL_TASK, LOGIN_ALERTS_TASK, REALTIME_NOTIFY_TASK, RATES_SYNC_TASK):
        if t:
            t.cancel()
    if HTTP_SESSION:
        await HTTP_SESSION.close()
    if DB_POOL:
        DB_POOL.close()
    if DB_EXECUTOR:
        DB_EXECUTOR.shutdown(wait=False)


def create_app() -> web.Application:
    app = web.Application(client_max_size=25 * 1024 * 1024, middlewares=[error_middleware])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/admin", handle_admin_portal)
    app.router.add_get("/pay/ton-open", handle_ton_open)
    app.router.add_get("/tg-wallet-pay", handle_tg_wallet_pay)
    app.router.add_get("/icon.png", handle_icon_png)
    app.router.add_get("/tonconnect-manifest.json", handle_tonconnect_manifest)
    app.router.add_get("/api/gift-art/{slug}", handle_gift_art)
    app.router.add_get("/api/media/avatar/{uid}", handle_avatar_media)
    app.router.add_post("/webhook", handle_tg_webhook)

    app.router.add_post("/api/bootstrap", api_bootstrap)
    app.router.add_post("/api/login", api_login)
    app.router.add_post("/api/register", api_register)
    app.router.add_post("/api/logout", api_logout)
    app.router.add_post("/api/tg-auth/request", api_tg_auth_request)
    app.router.add_get("/api/tg-auth/poll/{code}", api_tg_auth_poll)
    app.router.add_post("/api/tg-auth/unlink", api_tg_unlink)
    app.router.add_post("/api/heartbeat", api_heartbeat)
    app.router.add_post("/api/profile/update", api_profile_update)
    app.router.add_post("/api/profile/avatar", api_profile_avatar)
    app.router.add_get("/api/referrals/my", api_referrals_my)
    app.router.add_post("/api/referrals/apply", api_referrals_apply)

    app.router.add_post("/api/shop/claim-daily", api_shop_claim_daily)
    app.router.add_post("/api/shop/buy-premium-stars", api_shop_buy_premium_stars)

    app.router.add_post("/api/stars/create-order", api_stars_create_order)
    app.router.add_get("/api/stars/my-orders", api_stars_my_orders)
    app.router.add_post("/api/stars/ack-celebrated", api_stars_ack_celebrated)
    app.router.add_post("/api/crypto/create-order", api_crypto_create_order)
    app.router.add_post("/api/crypto/orders/{order_id}/verify", api_crypto_verify)
    app.router.add_post("/api/crypto/orders/{order_id}/sandbox-sim", api_crypto_sandbox_sim)

    app.router.add_get("/api/cases", api_cases_list)
    app.router.add_get("/api/cases/openings/my", api_cases_openings_my)
    app.router.add_post("/api/cases/{case_id}/open", api_cases_open)
    app.router.add_post("/api/calendar/claim", api_calendar_claim)
    app.router.add_get("/api/inventory", api_inventory_list)
    app.router.add_post("/api/inventory/{inv_id}/sell", api_inventory_sell)
    app.router.add_post("/api/inventory/sell-all", api_inventory_sell_all)
    app.router.add_get("/api/withdrawals/my", api_withdrawals_my)
    app.router.add_post("/api/withdrawals/create", api_withdrawals_create)

    app.router.add_get("/api/games", api_games_list)
    app.router.add_post("/api/games/coinflip/play", api_game_coinflip_play)
    app.router.add_post("/api/games/dice/play", api_game_dice_play)
    app.router.add_post("/api/games/wheel/play", api_game_wheel_play)
    app.router.add_post("/api/games/upgrader/play", api_game_upgrader_play)
    app.router.add_post("/api/games/mines/start", api_game_mines_start)
    app.router.add_post("/api/games/mines/reveal", api_game_mines_reveal)
    app.router.add_post("/api/games/mines/cashout", api_game_mines_cashout)
    app.router.add_post("/api/games/crash/start", api_game_crash_start)
    app.router.add_post("/api/games/crash/check", api_game_crash_check)
    app.router.add_post("/api/games/crash/cashout", api_game_crash_cashout)

    app.router.add_get("/api/support/my", api_support_my)
    app.router.add_post("/api/support/create", api_support_create)
    app.router.add_get("/api/support/tickets/{tid}/media", api_support_media)
    app.router.add_post("/api/support/tickets/{tid}/claim", api_support_claim)
    app.router.add_post("/api/support/tickets/{tid}/reply", api_ma_support_reply)
    app.router.add_get("/api/warnings", api_warnings_my)
    app.router.add_get("/api/notices/my", api_notices_my)
    app.router.add_post("/api/notices/mark-seen", api_notices_mark_seen)
    app.router.add_post("/api/notices/ack", api_notices_ack)

    app.router.add_get("/api/mini-admin/users", api_ma_users)
    app.router.add_get("/api/mini-admin/users/{uid}/audit", api_ma_user_audit)
    app.router.add_post("/api/mini-admin/users/{uid}/action", api_ma_user_action)
    app.router.add_post("/api/mini-admin/cases/save", api_ma_case_save)
    app.router.add_delete("/api/mini-admin/cases/{case_id}", api_ma_case_delete)
    app.router.add_post("/api/mini-admin/games/{game_key}", api_ma_game_update)
    app.router.add_get("/api/mini-admin/withdrawals", api_ma_withdrawals_list)
    app.router.add_post("/api/mini-admin/withdrawals/bulk-resolve", api_ma_withdrawals_bulk_resolve)
    app.router.add_post("/api/mini-admin/withdrawals/{wid}/resolve", api_ma_withdrawal_resolve)
    app.router.add_post("/api/mini-admin/economy", api_ma_economy_update)
    app.router.add_get("/api/mini-admin/economy/chart", api_ma_economy_chart)
    app.router.add_post("/api/mini-admin/economy/clear", api_ma_economy_clear)
    app.router.add_post("/api/mini-admin/economy/restore", api_ma_economy_restore)
    app.router.add_post("/api/mini-admin/calendar/save", api_ma_calendar_save)
    app.router.add_post("/api/mini-admin/calendar/autofill", api_ma_calendar_autofill)
    app.router.add_post("/api/mini-admin/rates/refresh", api_ma_rates_refresh)
    app.router.add_get("/api/mini-admin/support", api_ma_support_list)
    app.router.add_post("/api/mini-admin/support/{tid}/reply", api_ma_support_reply)
    app.router.add_get("/api/mini-admin/security-lookup", api_ma_security_lookup)
    app.router.add_get("/api/mini-admin/lip-accounts", api_ma_lip_accounts)
    app.router.add_post("/api/mini-admin/settings", api_ma_settings_update)
    app.router.add_post("/api/mini-admin/reset-superadmin", api_ma_reset_superadmin)
    app.router.add_get("/api/ads", api_ads_list)
    app.router.add_post("/api/mini-admin/ads/save", api_ma_ad_save)
    app.router.add_delete("/api/mini-admin/ads/{ad_id}", api_ma_ad_delete)

    app.router.add_post("/api/web-admin/login", api_web_adm_login)
    app.router.add_post("/api/web-admin/logout", api_web_adm_logout)
    app.router.add_post("/api/web-admin/account", api_web_adm_update_account)
    app.router.add_get("/api/web-admin/dashboard", api_web_adm_dashboard)
    app.router.add_get("/api/web-admin/bot-users", api_web_adm_bot_users)
    app.router.add_get("/api/web-admin/bot-users/{tg_uid}/messages", api_web_adm_bot_messages)
    app.router.add_post("/api/web-admin/bot-users/{tg_uid}/send", api_web_adm_bot_send)
    app.router.add_post("/api/web-admin/withdrawals/bulk-resolve", api_web_adm_wd_bulk_resolve)
    app.router.add_post("/api/web-admin/withdrawals/{wid}/resolve", api_web_adm_wd_resolve)
    app.router.add_post("/api/web-admin/broadcast", api_web_adm_broadcast)

    return app


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    web.run_app(create_app(), host="0.0.0.0", port=PORT)
