#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CarbonUp — Full-Stack Single-File Telegram Bot + Mini App + /admin Server (Python 3)
RubUp-style Cases, Telegram Gifts (NFT & Regular), 5 Mini-Games, Stars (⭐) Economy,
Manual Withdrawals, Floating Greeting Card, Liquid Glass & Full Admin Hub.
Isolated PostgreSQL tables: carbonup_*
"""

from __future__ import annotations

import asyncio
import base64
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
log = logging.getLogger("carbonup")

# ==============================================================================
# 1. CONFIGURATION & CONSTANTS
# ==============================================================================
PORT = int(os.environ.get("PORT", "10000"))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
BOT_TOKEN = (
    os.environ.get("BOT_TOKEN", "").strip()
    or "9129984532:AAGlpNBt9-Ows5S78j-5vJ-W3DnAdqAghe4"
)
BOT_USERNAME = os.environ.get("BOT_USERNAME", "").strip().lstrip("@")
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
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "").strip() or hashlib.sha256((BOT_TOKEN or "carbonup").encode()).hexdigest()[:24]

ADMIN_SESSION_TTL_SEC = 7 * 24 * 3600
MINIAPP_SESSION_TTL_SEC = 14 * 24 * 3600
INIT_DATA_MAX_AGE_SEC = 24 * 3600
DB_POOL_MIN = int(os.environ.get("DB_POOL_MIN", "1"))
DB_POOL_MAX = int(os.environ.get("DB_POOL_MAX", "5"))

DEFAULT_30D_RUB = 199.0
DEFAULT_10D_RUB = 89.0
DEFAULT_GRAM_RUB_RATE = 350.0
DEFAULT_STARS_PER_RUB = 1.3
DEFAULT_STARS_PER_XTR = 1.3
DEFAULT_ADMIN_WALLET = "UQAHJCUpqxg3b34QAGBuVLWA2UR9sc7FmJxkr_ueGuP7Hqzi"
DEFAULT_10D_STARS = 50
DEFAULT_30D_STARS = 100
REQUIRED_DAILY_ACTIVE_SEC = 180
PREM_DAILY_STARS = 3.0
PREM_STARS_PRICE_10D = 120.0
PREM_STARS_PRICE_30D = 240.0
MIN_WITHDRAW_STARS = 50.0
PREM_LIFETIME_MS = 9_999_999_999_999

ALL_WEB_PERMS = ["view_dashboard", "view_users", "view_withdrawals", "send_dm", "broadcast"]

DB_POOL: Optional[ConnectionPool] = None
HTTP_SESSION: Optional[aiohttp.ClientSession] = None
BOT_POLL_TASK: Optional[asyncio.Task] = None
LOGIN_ALERTS_TASK: Optional[asyncio.Task] = None
REALTIME_NOTIFY_TASK: Optional[asyncio.Task] = None
BOT_ME_USERNAME: str = BOT_USERNAME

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
    "fastConnect": False,
    "canBypassMaintenance": False,
    "maxGrantStars": 500,
    "maxGrantPremDays": 30,
    "maxBanHours": 168,
}

# 20 Official-style Telegram NFT Gifts (withdrawable manually)
TG_NFT_GIFTS = [
    {"slug": "plush_pepe", "title": "Plush Pepe", "rarity": "MYTHIC", "stars": 4200, "c1": "#10B981", "c2": "#34D399", "shape": "crown_orb"},
    {"slug": "durovs_cap", "title": "Durov's Cap", "rarity": "MYTHIC", "stars": 3500, "c1": "#2563EB", "c2": "#38BDF8", "shape": "cap"},
    {"slug": "precious_peach", "title": "Precious Peach", "rarity": "LEGENDARY", "stars": 1850, "c1": "#FB923C", "c2": "#F472B6", "shape": "orb"},
    {"slug": "loot_bag", "title": "Loot Bag", "rarity": "LEGENDARY", "stars": 1600, "c1": "#F59E0B", "c2": "#FACC15", "shape": "bag"},
    {"slug": "astral_shard", "title": "Astral Shard", "rarity": "LEGENDARY", "stars": 1450, "c1": "#7C3AED", "c2": "#22D3EE", "shape": "shard"},
    {"slug": "scared_cat", "title": "Scared Cat", "rarity": "EPIC", "stars": 920, "c1": "#EC4899", "c2": "#A855F7", "shape": "cat"},
    {"slug": "mini_oscar", "title": "Mini Oscar", "rarity": "EPIC", "stars": 840, "c1": "#EAB308", "c2": "#FDE047", "shape": "trophy"},
    {"slug": "ion_gem", "title": "Ion Gem", "rarity": "EPIC", "stars": 780, "c1": "#06B6D4", "c2": "#3B82F6", "shape": "gem"},
    {"slug": "swiss_watch", "title": "Swiss Watch", "rarity": "EPIC", "stars": 720, "c1": "#64748B", "c2": "#FACC15", "shape": "watch"},
    {"slug": "eternal_rose", "title": "Eternal Rose", "rarity": "RARE", "stars": 480, "c1": "#E11D48", "c2": "#FB7185", "shape": "rose"},
    {"slug": "signet_ring", "title": "Signet Ring", "rarity": "RARE", "stars": 430, "c1": "#D97706", "c2": "#FCD34D", "shape": "ring"},
    {"slug": "vintage_cigar", "title": "Vintage Cigar", "rarity": "RARE", "stars": 390, "c1": "#92400E", "c2": "#F59E0B", "shape": "shard"},
    {"slug": "crystal_ball", "title": "Crystal Ball", "rarity": "RARE", "stars": 350, "c1": "#6366F1", "c2": "#22D3EE", "shape": "orb"},
    {"slug": "magic_potion", "title": "Magic Potion", "rarity": "RARE", "stars": 310, "c1": "#A855F7", "c2": "#F472B6", "shape": "potion"},
    {"slug": "spy_agaric", "title": "Spy Agaric", "rarity": "UNCOMMON", "stars": 240, "c1": "#EF4444", "c2": "#FCA5A5", "shape": "orb"},
    {"slug": "perfumed_bottle", "title": "Perfumed Bottle", "rarity": "UNCOMMON", "stars": 210, "c1": "#0EA5E9", "c2": "#67E8F9", "shape": "potion"},
    {"slug": "toy_bear", "title": "Toy Bear", "rarity": "UNCOMMON", "stars": 180, "c1": "#B45309", "c2": "#FBBF24", "shape": "bear"},
    {"slug": "diamond_ring", "title": "Diamond Ring", "rarity": "UNCOMMON", "stars": 165, "c1": "#38BDF8", "c2": "#E0F2FE", "shape": "ring"},
    {"slug": "electric_skull", "title": "Electric Skull", "rarity": "UNCOMMON", "stars": 145, "c1": "#22D3EE", "c2": "#818CF8", "shape": "shard"},
    {"slug": "kissed_frog", "title": "Kissed Frog", "rarity": "UNCOMMON", "stars": 130, "c1": "#22C55E", "c2": "#A3E635", "shape": "crown_orb"},
]

# 9 Regular Telegram Gifts (sellable inside the app for ⭐)
TG_REGULAR_GIFTS = [
    {"slug": "reg_bear", "title": "Мишка", "rarity": "COMMON", "stars": 15, "c1": "#D97706", "c2": "#FCD34D", "shape": "bear"},
    {"slug": "reg_heart", "title": "Сердечко", "rarity": "COMMON", "stars": 15, "c1": "#EF4444", "c2": "#FB7185", "shape": "heart"},
    {"slug": "reg_rose", "title": "Роза", "rarity": "COMMON", "stars": 25, "c1": "#E11D48", "c2": "#F472B6", "shape": "rose"},
    {"slug": "reg_giftbox", "title": "Подарок", "rarity": "COMMON", "stars": 25, "c1": "#3B82F6", "c2": "#22D3EE", "shape": "bag"},
    {"slug": "reg_cake", "title": "Тортик", "rarity": "UNCOMMON", "stars": 50, "c1": "#F59E0B", "c2": "#F472B6", "shape": "orb"},
    {"slug": "reg_bouquet", "title": "Букет", "rarity": "UNCOMMON", "stars": 50, "c1": "#10B981", "c2": "#F472B6", "shape": "rose"},
    {"slug": "reg_champagne", "title": "Шампанское", "rarity": "UNCOMMON", "stars": 50, "c1": "#EAB308", "c2": "#22D3EE", "shape": "potion"},
    {"slug": "reg_ring", "title": "Кольцо", "rarity": "RARE", "stars": 100, "c1": "#38BDF8", "c2": "#A78BFA", "shape": "ring"},
    {"slug": "reg_trophy", "title": "Кубок", "rarity": "RARE", "stars": 100, "c1": "#FACC15", "c2": "#FB923C", "shape": "trophy"},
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
        "accent_color": "#22D3EE",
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
        "title": "Кости",
        "subtitle": "Выбери шанс от 15% до 85% и крути ролл",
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
]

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


def build_gift_art_svg(slug: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]", "", str(slug or "stars_pack"))
    if s.startswith("case_"):
        palette = {
            "case_neon_start": ("#22D3EE", "#38BDF8", "NEON"),
            "case_cyber": ("#818CF8", "#EC4899", "CYBER"),
            "case_gold_vip": ("#FFC107", "#FF8F00", "VIP"),
            "case_legend": ("#00E676", "#22D3EE", "NFT"),
        }
        c1, c2, lbl = palette.get(s, ("#22D3EE", "#818CF8", "CASE"))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 140" fill="none">
<defs><linearGradient id="cg" x1="0" y1="0" x2="180" y2="140"><stop stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
<rect width="180" height="140" rx="22" fill="#0B1120"/>
<circle cx="90" cy="70" r="52" fill="url(#cg)" fill-opacity=".16"/>
<rect x="34" y="42" width="112" height="68" rx="16" fill="#131B2E" stroke="url(#cg)" stroke-width="3"/>
<path d="M34 62h112" stroke="url(#cg)" stroke-width="2.5"/>
<rect x="74" y="54" width="32" height="16" rx="6" fill="url(#cg)"/>
<polygon points="90,22 96,35 110,37 99,46 102,59 90,52 78,59 81,46 70,37 84,35" fill="{c1}" fill-opacity=".28" stroke="{c2}" stroke-width="2"/>
<text x="90" y="96" text-anchor="middle" fill="#F8FAFC" font-family="sans-serif" font-size="13" font-weight="900" letter-spacing="1.5">{lbl}</text>
</svg>'''
    if s.startswith("game_"):
        gp = {
            "game_crash": ("#22D3EE", "#38BDF8", '<path d="M26 102 Q72 86 132 32" stroke="#22D3EE" stroke-width="4" stroke-linecap="round"/><polygon points="140,26 122,30 134,44" fill="#FFD54F"/>'),
            "game_mines": ("#00E676", "#10B981", '<rect x="44" y="28" width="26" height="26" rx="6" fill="#00E676" fill-opacity=".3" stroke="#00E676" stroke-width="2"/><rect x="77" y="28" width="26" height="26" rx="6" fill="#1E293B" stroke="#334155" stroke-width="2"/><rect x="110" y="28" width="26" height="26" rx="6" fill="#00E676" fill-opacity=".3" stroke="#00E676" stroke-width="2"/><rect x="44" y="61" width="26" height="26" rx="6" fill="#1E293B" stroke="#334155" stroke-width="2"/><rect x="77" y="61" width="26" height="26" rx="6" fill="#EF4444" fill-opacity=".3" stroke="#EF4444" stroke-width="2"/><rect x="110" y="61" width="26" height="26" rx="6" fill="#00E676" fill-opacity=".3" stroke="#00E676" stroke-width="2"/>'),
            "game_coinflip": ("#FFC107", "#FF8F00", '<circle cx="90" cy="68" r="36" fill="#FFC107" fill-opacity=".22" stroke="#FFD54F" stroke-width="3.5"/><polygon points="90,46 97,60 112,62 101,72 104,87 90,79 76,87 79,72 68,62 83,60" fill="#FFD54F"/>'),
            "game_dice": ("#818CF8", "#22D3EE", '<rect x="52" y="30" width="76" height="76" rx="18" fill="#1E293B" stroke="#818CF8" stroke-width="3"/><circle cx="72" cy="50" r="6" fill="#22D3EE"/><circle cx="108" cy="50" r="6" fill="#22D3EE"/><circle cx="90" cy="68" r="6" fill="#FFD54F"/><circle cx="72" cy="86" r="6" fill="#22D3EE"/><circle cx="108" cy="86" r="6" fill="#22D3EE"/>'),
            "game_wheel": ("#F472B6", "#A78BFA", '<circle cx="90" cy="70" r="38" fill="#1E293B" stroke="#F472B6" stroke-width="3.5"/><path d="M90 32V108M52 70H128M63 43L117 97M117 43L63 97" stroke="#A78BFA" stroke-width="2"/><circle cx="90" cy="70" r="9" fill="#FFD54F"/><polygon points="90,22 83,35 97,35" fill="#22D3EE"/>'),
        }
        c1, c2, shape = gp.get(s, ("#22D3EE", "#818CF8", '<circle cx="90" cy="70" r="34" stroke="#22D3EE" stroke-width="3"/>'))
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 140" fill="none">
<rect width="180" height="140" rx="22" fill="#0B1120"/>
<circle cx="90" cy="70" r="56" fill="{c1}" fill-opacity=".11"/>
{shape}
</svg>'''
    if s == "stars_pack":
        return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<rect width="140" height="140" rx="26" fill="#0B1120"/>
<circle cx="70" cy="70" r="46" fill="#FFC107" fill-opacity=".16"/>
<polygon points="70,26 83,52 112,56 91,76 96,105 70,91 44,105 49,76 28,56 57,52" fill="#FFC107" fill-opacity=".35" stroke="#FFD54F" stroke-width="3.5" stroke-linejoin="round"/>
</svg>'''
    if s == "premium_crown":
        return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<rect width="140" height="140" rx="26" fill="#0B1120"/>
<circle cx="70" cy="70" r="46" fill="#FACC15" fill-opacity=".16"/>
<path d="M28 50l21 20L70 36l21 34 21-20-8 44H36l-8-44z" fill="#FACC15" fill-opacity=".36" stroke="#FDE047" stroke-width="3.5" stroke-linejoin="round"/>
</svg>'''
    g = ALL_GIFT_PRESETS.get(s)
    c1 = g["c1"] if g else "#22D3EE"
    c2 = g["c2"] if g else "#818CF8"
    shape_kind = g["shape"] if g else "gem"
    if shape_kind == "gem":
        inner = f'<polygon points="44,36 96,36 112,58 70,108 28,58" fill="{c1}" fill-opacity=".3" stroke="{c2}" stroke-width="3"/><path d="M28 58h84M70 108L52 58l18-22 18 22-18 50" stroke="{c2}" stroke-width="2.2"/>'
    elif shape_kind == "ring":
        inner = f'<circle cx="70" cy="76" r="28" stroke="{c1}" stroke-width="7"/><polygon points="70,26 84,42 70,54 56,42" fill="{c2}" stroke="#F8FAFC" stroke-width="2"/>'
    elif shape_kind == "trophy":
        inner = f'<path d="M44 36h52v22c0 16-11 26-26 26s-26-10-26-26V36z" fill="{c1}" fill-opacity=".32" stroke="{c2}" stroke-width="3"/><path d="M70 84v18M52 104h36" stroke="{c2}" stroke-width="4" stroke-linecap="round"/>'
    elif shape_kind == "heart":
        inner = f'<path d="M70 104S30 78 30 52c0-13 10-22 22-22 8 0 14 4 18 10 4-6 10-10 18-10 12 0 22 9 22 22 0 26-40 52-40 52z" fill="{c1}" fill-opacity=".36" stroke="{c2}" stroke-width="3"/>'
    elif shape_kind == "bear":
        inner = f'<circle cx="46" cy="44" r="12" fill="{c1}" fill-opacity=".35" stroke="{c2}" stroke-width="2.5"/><circle cx="94" cy="44" r="12" fill="{c1}" fill-opacity=".35" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="72" r="30" fill="{c1}" fill-opacity=".34" stroke="{c2}" stroke-width="3"/><circle cx="60" cy="66" r="3.5" fill="#F8FAFC"/><circle cx="80" cy="66" r="3.5" fill="#F8FAFC"/><ellipse cx="70" cy="79" rx="10" ry="7" fill="{c2}" fill-opacity=".5"/>'
    elif shape_kind == "cat":
        inner = f'<polygon points="40,56 44,28 62,46" fill="{c1}" stroke="{c2}" stroke-width="2.5"/><polygon points="100,56 96,28 78,46" fill="{c1}" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="74" r="29" fill="{c1}" fill-opacity=".32" stroke="{c2}" stroke-width="3"/><circle cx="59" cy="70" r="4" fill="#FACC15"/><circle cx="81" cy="70" r="4" fill="#FACC15"/>'
    elif shape_kind == "cap":
        inner = f'<path d="M36 74c0-20 15-34 34-34s34 14 34 34H36z" fill="{c1}" fill-opacity=".38" stroke="{c2}" stroke-width="3"/><path d="M32 74h82c4 0 8 3 8 7s-4 6-10 6H36l-4-13z" fill="{c2}" fill-opacity=".6"/>'
    elif shape_kind == "bag":
        inner = f'<path d="M52 44h36l-6-12H58l-6 12z" fill="{c2}"/><path d="M38 56c0-7 6-12 14-12h36c8 0 14 5 14 12l8 36c2 8-4 14-12 14H42c-8 0-14-6-12-14l8-36z" fill="{c1}" fill-opacity=".32" stroke="{c2}" stroke-width="3"/><text x="70" y="84" text-anchor="middle" fill="#FFD54F" font-family="sans-serif" font-size="22" font-weight="900">$</text>'
    elif shape_kind == "potion":
        inner = f'<rect x="60" y="28" width="20" height="14" rx="4" fill="{c2}"/><path d="M62 42v12L38 92c-3 6 1 14 8 14h48c7 0 11-8 8-14L78 54V42" fill="{c1}" fill-opacity=".34" stroke="{c2}" stroke-width="3"/>'
    elif shape_kind == "rose":
        inner = f'<circle cx="70" cy="54" r="24" fill="{c1}" fill-opacity=".38" stroke="{c2}" stroke-width="3"/><path d="M70 78v30M70 92l16-8M70 96l-16-8" stroke="#10B981" stroke-width="3.5" stroke-linecap="round"/>'
    elif shape_kind == "watch":
        inner = f'<rect x="56" y="24" width="28" height="92" rx="8" fill="{c1}" fill-opacity=".28" stroke="{c2}" stroke-width="2.5"/><circle cx="70" cy="70" r="24" fill="#0F172A" stroke="{c2}" stroke-width="3.5"/><path d="M70 56v14l9 6" stroke="#22D3EE" stroke-width="3" stroke-linecap="round"/>'
    elif shape_kind == "crown_orb":
        inner = f'<circle cx="70" cy="76" r="28" fill="{c1}" fill-opacity=".35" stroke="{c2}" stroke-width="3"/><path d="M46 44l11 9 13-14 13 14 11-9-4 16H50l-4-16z" fill="#FFD54F" stroke="#FDE047" stroke-width="2"/><circle cx="60" cy="72" r="4" fill="#F8FAFC"/><circle cx="80" cy="72" r="4" fill="#F8FAFC"/>'
    elif shape_kind == "shard":
        inner = f'<polygon points="70,22 102,60 70,114 38,60" fill="{c1}" fill-opacity=".35" stroke="{c2}" stroke-width="3"/><path d="M70 22v92M38 60h64" stroke="#F8FAFC" stroke-opacity=".35" stroke-width="2"/>'
    else:
        inner = f'<circle cx="70" cy="70" r="34" fill="{c1}" fill-opacity=".34" stroke="{c2}" stroke-width="3"/><circle cx="58" cy="58" r="8" fill="#FFFFFF" fill-opacity=".26"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 140" fill="none">
<rect width="140" height="140" rx="26" fill="#0B1120"/>
<circle cx="70" cy="70" r="50" fill="{c1}" fill-opacity=".14"/>
{inner}
</svg>'''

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


def fmt_stars(val: Any) -> str:
    try:
        num = float(val or 0.0)
    except Exception:
        num = 0.0
    r = round(num, 2)
    if abs(r - round(r)) < 0.005:
        return str(int(round(r)))
    s = f"{r:.2f}".rstrip("0").rstrip(".")
    return s


def stars_from_rub(rub: float, stars_per_rub: float = DEFAULT_STARS_PER_RUB) -> int:
    rate = max(0.05, float(stars_per_rub or DEFAULT_STARS_PER_RUB))
    return max(1, int(math.floor(max(0.0, float(rub)) * rate)))


def stars_from_xtr(xtr: float, stars_per_xtr: float = DEFAULT_STARS_PER_XTR) -> int:
    rate = max(0.05, float(stars_per_xtr or DEFAULT_STARS_PER_XTR))
    return max(1, int(math.floor(max(0.0, float(xtr)) * rate)))


def rub_from_stars(stars_val: float, stars_per_rub: float = DEFAULT_STARS_PER_RUB) -> float:
    rate = max(0.05, float(stars_per_rub or DEFAULT_STARS_PER_RUB))
    return max(0.01, math.ceil((max(0.0, float(stars_val)) / rate) * 100.0) / 100.0)


def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2$120000${salt.hex()}${dk.hex()}"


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
    return "CU" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(7))


def gen_ton_comment(uid: int) -> str:
    return f"CU{uid}_{''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(5))}"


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
# 4. DATABASE INITIALIZATION & MIGRATIONS (ISOLATED carbonup_* SCHEMA)
# ==============================================================================
def get_pool() -> ConnectionPool:
    global DB_POOL
    if DB_POOL is None:
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not configured")
        conninfo = DATABASE_URL
        if "sslmode=" not in conninfo:
            sep = "&" if "?" in conninfo else "?"
            conninfo = f"{conninfo}{sep}sslmode=require"
        DB_POOL = ConnectionPool(
            conninfo=conninfo,
            min_size=DB_POOL_MIN,
            max_size=DB_POOL_MAX,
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
                stars_per_xtr DOUBLE PRECISION NOT NULL DEFAULT 1.3,
                gram_rub_rate DOUBLE PRECISION NOT NULL DEFAULT 350.0,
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
                weight INTEGER NOT NULL DEFAULT 100,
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

            CREATE INDEX IF NOT EXISTS idx_cu_inv_user ON carbonup_user_inventory(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_cu_wd_user ON carbonup_withdrawals(user_id, status);
            CREATE INDEX IF NOT EXISTS idx_cu_rounds_user ON carbonup_game_rounds(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_cu_notices_user ON carbonup_user_notices(user_id, seen_flag);
            CREATE INDEX IF NOT EXISTS idx_cu_ads_page ON carbonup_ad_slots(page_key, is_active, sort_order);
            """)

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
                        (title, subtitle, badge_text, price_stars, accent_color, image_url, is_active, sort_order, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,TRUE,%s,%s) RETURNING id""",
                        (c["title"], c["subtitle"], c["badge_text"], c["price_stars"], c["accent_color"], c["image_url"], c["sort_order"], ts),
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

            # Seed default admin profile if none exists yet
            cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_profiles WHERE rank_badge='ADMIN'")
            if int((cur.fetchone() or {}).get("cnt") or 0) == 0:
                ts = now_ms()
                cur.execute(
                    """INSERT INTO carbonup_profiles
                    (entry_tag, cipher_key, title_first, title_last, rank_badge, vip_flag, premium_until_ms, stars_balance, guard_code, referral_code, joined_stamp, last_seen_at)
                    VALUES (%s,%s,%s,%s,'ADMIN',TRUE,%s,2500,%s,%s,%s,%s)
                    ON CONFLICT (entry_tag) DO NOTHING""",
                    ("admin", hash_password("admin123"), "Admin", "CarbonUp", PREM_LIFETIME_MS, gen_guard_code(), gen_code_digits(7), ts, ts),
                )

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
def get_sys_config(cur) -> dict[str, Any]:
    cur.execute("SELECT * FROM carbonup_system_config WHERE cfg_uid=1")
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO carbonup_system_config (cfg_uid) VALUES (1) ON CONFLICT (cfg_uid) DO NOTHING")
        cur.execute("SELECT * FROM carbonup_system_config WHERE cfg_uid=1")
        row = cur.fetchone() or {}
    return row


def serialize_settings(row: dict[str, Any]) -> dict[str, Any]:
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
        "forceDisableFloatingMiniApp": bool(row.get("force_disable_floating_controls_miniapp")),
        "tgAuthDisabledMiniApp": bool(row.get("tg_auth_disabled_miniapp")),
        "payStarsDisabledTg": bool(row.get("pay_stars_disabled_tg")),
        "payGramDisabledTg": bool(row.get("pay_gram_disabled_tg")),
        "prem10dRub": float(row.get("prem_10d_rub") or DEFAULT_10D_RUB),
        "prem30dRub": float(row.get("prem_30d_rub") or DEFAULT_30D_RUB),
        "starsPerRub": float(row.get("stars_per_rub") or DEFAULT_STARS_PER_RUB),
        "starsPerXtr": float(row.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR),
        "gramRubRate": float(row.get("gram_rub_rate") or DEFAULT_GRAM_RUB_RATE),
        "tonWalletAddress": str(row.get("ton_wallet_addr") or DEFAULT_ADMIN_WALLET),
        "starsBotUsername": str(row.get("stars_bot_username") or BOT_ME_USERNAME or ""),
        "stars10dPrice": int(row.get("stars_10d_price") or DEFAULT_10D_STARS),
        "stars30dPrice": int(row.get("stars_30d_price") or DEFAULT_30D_STARS),
        "premDiscountPct": int(row.get("prem_discount_pct") or 0),
        "paymentSandbox": bool(row.get("payment_sandbox_flag")),
        "premDailyStars": PREM_DAILY_STARS,
        "premStars10d": PREM_STARS_PRICE_10D,
        "premStars30d": PREM_STARS_PRICE_30D,
        "minWithdrawStars": MIN_WITHDRAW_STARS,
        "houseEdgePct": float(row.get("house_edge_pct") or 12.0),
        "maxPayoutRatio": float(row.get("max_payout_ratio") or 0.40),
        "minReserveStars": float(row.get("min_reserve_stars") or 250.0),
        "luckyWinBoostPct": float(row.get("lucky_win_boost_pct") or 15.0),
        "economyTotalIn": round(float(row.get("economy_total_in_stars") or 0.0), 2),
        "economyTotalOut": round(float(row.get("economy_total_out_stars") or 0.0), 2),
        "economyReserve": round(float(row.get("economy_reserve_stars") or 0.0), 2),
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


def parse_user_perms(row: dict[str, Any]) -> dict[str, Any]:
    role = str(row.get("rank_badge") or "USER").upper()
    if role == "ADMIN":
        p = {k: True for k in DEFAULT_PERMS}
        p["maxGrantStars"] = 1000000
        p["maxGrantPremDays"] = 36500
        p["maxBanHours"] = 999999
        return p
    raw = safe_json_loads(row.get("perms_json"), {})
    p = dict(DEFAULT_PERMS)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in p:
                p[k] = v
    return p


def serialize_user(cur, row: dict[str, Any]) -> dict[str, Any]:
    uid = int(row["rec_uid"])
    role = str(row.get("rank_badge") or "USER").upper()
    perms = parse_user_perms(row)
    is_admin = role == "ADMIN"
    is_mod = role == "MODERATOR"
    prem = is_user_premium_active(row)
    prem_life = is_user_prem_lifetime(row)
    ban_until = row.get("ban_until_ms")
    is_banned = bool(row.get("ban_flag")) and (not ban_until or int(ban_until) > now_ms())
    has_hub = is_admin or (is_mod and any(
        bool(perms.get(k)) for k in (
            "manageUsers", "manageCases", "manageGames", "manageWithdrawals",
            "manageEconomy", "manageShop", "manageAds", "manageSupport", "manageSecurity", "viewLipAccounts"
        )
    ))
    cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_user_warnings WHERE user_id=%s", (uid,))
    warns = int((cur.fetchone() or {}).get("cnt") or 0)
    bg_id = row.get("active_bg_id")
    bg_url = ""
    if bg_id:
        cur.execute("SELECT image_url FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
        bgr = cur.fetchone()
        if bgr:
            bg_url = bgr["image_url"]
    stars_bal = round(float(row.get("stars_balance") or 0.0), 2)
    return {
        "id": uid,
        "login": row["entry_tag"],
        "firstName": row.get("title_first") or "",
        "lastName": row.get("title_last") or "",
        "fullName": (f"{row.get('title_first') or ''} {row.get('title_last') or ''}").strip() or row["entry_tag"],
        "bio": row.get("profile_bio") or "",
        "role": role,
        "isAdmin": is_admin,
        "isModerator": is_mod,
        "hasAnyAdminHub": has_hub,
        "hideRolePrefix": bool(row.get("hide_role_prefix")),
        "permissions": perms,
        "isPremium": prem,
        "isPremiumLifetime": prem_life,
        "premiumUntilMs": row.get("premium_until_ms"),
        "stars": stars_bal,
        "lastBonusDay": row.get("last_bonus_day") or "",
        "securityCode": row.get("guard_code") or "",
        "referralCode": row.get("referral_code") or "",
        "referredById": row.get("referred_by_uid"),
        "referralEarnedStars": round(float(row.get("referral_earned_stars") or 0.0), 2),
        "streakDays": int(row.get("streak_days") or 0),
        "lastStreakDate": row.get("last_streak_date") or "",
        "todayActiveSec": int(row.get("today_active_sec") or 0),
        "streakMilestones": safe_json_loads(row.get("streak_milestones_json"), []),
        "avatarUrl": f"/api/media/avatar/{uid}" if row.get("avatar_b64") else "",
        "avatarAccent": row.get("avatar_accent") or "cyan",
        "nickColor1": row.get("nick_color_1") or "",
        "nickColor2": row.get("nick_color_2") or "",
        "activeBgId": bg_id,
        "activeBgUrl": bg_url,
        "bgCrops": safe_json_loads(row.get("bg_crops_json"), {}),
        "tgUserId": row.get("tg_user_id"),
        "isBanned": is_banned,
        "banReason": row.get("ban_reason") or "",
        "banUntilMs": ban_until,
        "warningsCount": warns,
        "privacyOnline": bool(row.get("privacy_online", True)),
        "notifyWithdrawalsTg": bool(row.get("notify_withdrawals_tg", True)),
        "notifySupportTg": bool(row.get("notify_support_tg", True)),
        "notifySupportApp": bool(row.get("notify_support_app", True)),
        "online": bool(row.get("online_flag")) and (now_ms() - int(row.get("last_seen_at") or 0) < 90_000),
        "lastSeenAt": int(row.get("last_seen_at") or 0),
        "createdAt": int(row.get("joined_stamp") or 0),
    }


def apply_economy_inflow(cur, stars_amount: float) -> None:
    amt = max(0.0, float(stars_amount or 0.0))
    if amt <= 0:
        return
    cur.execute(
        """UPDATE carbonup_system_config
        SET economy_total_in_stars = economy_total_in_stars + %s,
            economy_reserve_stars = economy_reserve_stars + %s
        WHERE cfg_uid = 1""",
        (amt, amt),
    )


def apply_economy_outflow(cur, stars_amount: float) -> None:
    amt = max(0.0, float(stars_amount or 0.0))
    if amt <= 0:
        return
    cur.execute(
        """UPDATE carbonup_system_config
        SET economy_total_out_stars = economy_total_out_stars + %s,
            economy_reserve_stars = GREATEST(0, economy_reserve_stars - %s)
        WHERE cfg_uid = 1""",
        (amt, amt),
    )


def select_case_prize_with_economy(prizes: list[dict[str, Any]], case_price: float, sys_cfg: dict[str, Any]) -> dict[str, Any]:
    """Selects a drop with dynamic house-edge & reserve safety scaling."""
    if not prizes:
        raise ValueError("Case has no prizes")
    reserve = float(sys_cfg.get("economy_reserve_stars") or 0.0)
    min_res = float(sys_cfg.get("min_reserve_stars") or 250.0)
    max_ratio = max(0.15, min(0.95, float(sys_cfg.get("max_payout_ratio") or 0.40)))
    house_edge = max(0.0, min(60.0, float(sys_cfg.get("house_edge_pct") or 12.0)))
    lucky_boost = max(0.0, min(50.0, float(sys_cfg.get("lucky_win_boost_pct") or 15.0)))

    avail_headroom = max(0.0, (reserve + case_price) - min_res)
    strict_cap = max(case_price * 1.6, avail_headroom * max_ratio)

    weights = []
    for p in prizes:
        w = max(1.0, float(p.get("weight") or 100))
        val = float(p.get("stars_value") or 0.0)
        if val > strict_cap and reserve < (min_res + val * 1.5):
            # Strong dampen if dropping this item would hurt reserve safety
            w = max(0.05, w * 0.04)
        elif val > case_price * 2.5:
            # Apply house edge dampener to high-multiple items
            w = max(0.2, w * max(0.25, 1.0 - (house_edge / 100.0) * 1.6))
        elif case_price * 0.8 <= val <= case_price * 2.5 and reserve > min_res * 1.25:
            # Healthy reserve -> slight boost to satisfying mid wins
            w = w * (1.0 + lucky_boost / 100.0)
        weights.append(w)

    total_w = sum(weights)
    pick = secrets.randbelow(1_000_000) / 1_000_000.0 * total_w
    acc = 0.0
    chosen = prizes[-1]
    for p, w in zip(prizes, weights):
        acc += w
        if pick <= acc:
            chosen = p
            break
    return chosen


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


def credit_referrer_commission(cur, buyer_uid: int, stars_equiv: float, source_label: str) -> None:
    if stars_equiv <= 0:
        return
    cur.execute("SELECT referred_by_uid, entry_tag FROM carbonup_profiles WHERE rec_uid=%s", (buyer_uid,))
    row = cur.fetchone()
    if not row or not row.get("referred_by_uid"):
        return
    ref_uid = int(row["referred_by_uid"])
    bonus = round(stars_equiv * 0.15, 2)
    if bonus <= 0:
        return
    cur.execute(
        "UPDATE carbonup_profiles SET stars_balance=stars_balance+%s, referral_earned_stars=referral_earned_stars+%s WHERE rec_uid=%s",
        (bonus, bonus, ref_uid),
    )
    cur.execute(
        """INSERT INTO carbonup_referral_ledger (referrer_uid, referred_uid, event_type, stars_earned, note, created_at)
        VALUES (%s,%s,%s,%s,%s,%s)""",
        (ref_uid, buyer_uid, "COMMISSION", bonus, f"15% от {source_label} (@{row['entry_tag']})", now_ms()),
    )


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
    spr = float(sys_cfg.get("stars_per_rub") or DEFAULT_STARS_PER_RUB)
    if item_kind == "STARS":
        amt = max(1.0, float(credited_stars or 0.0))
        cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (amt, uid))
        apply_economy_inflow(cur, amt)
        credit_referrer_commission(cur, uid, amt, source_label)
        return f"+{fmt_stars(amt)} ⭐ зачислено на баланс!"
    if item_kind == "BACKGROUND" and bg_id > 0:
        cur.execute(
            "INSERT INTO carbonup_user_backgrounds (user_id, bg_id, unlocked_at) VALUES (%s,%s,%s) ON CONFLICT (user_id, bg_id) DO NOTHING",
            (uid, bg_id, now_ms()),
        )
        cur.execute("UPDATE carbonup_profiles SET active_bg_id=%s WHERE rec_uid=%s", (bg_id, uid))
        cur.execute("SELECT title, price_stars FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
        b = cur.fetchone() or {}
        apply_economy_inflow(cur, float(b.get("price_stars") or 50.0))
        credit_referrer_commission(cur, uid, float(b.get("price_stars") or 50.0), source_label)
        return f"Фон «{b.get('title') or 'Фон'}» открыт и применён!"
    days = -1 if plan_days < 0 else (30 if plan_days >= 30 else 10)
    grant_premium_days(cur, uid, days)
    est_stars = stars_from_rub(rub_equiv_for_ref or (DEFAULT_30D_RUB if days >= 30 else DEFAULT_10D_RUB), spr)
    apply_economy_inflow(cur, float(est_stars))
    credit_referrer_commission(cur, uid, float(est_stars), source_label)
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
    cur.execute("SELECT user_id, expires_at FROM carbonup_user_sessions WHERE token_id=%s", (tok,))
    srow = cur.fetchone()
    if not srow or int(srow["expires_at"]) <= now_ms():
        return None
    cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (srow["user_id"],))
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
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "INSERT INTO carbonup_bot_notify_state (k, v) VALUES ('runtime_public_url', %s) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
                            (RUNTIME_PUBLIC_URL,),
                        )
            except Exception:
                pass


def bot_main_keyboard(linked_uid: Optional[int] = None) -> dict[str, Any]:
    rows: list[list[dict[str, Any]]] = []
    pub = get_public_url()
    if pub:
        rows.append([{"text": "Открыть CarbonUp Mini App", "web_app": {"url": f"{pub}/"}}])
    rows.append([
        {"text": "Магазин ⭐", "callback_data": "menu_shop"},
        {"text": "Пополнение GRAM", "callback_data": "menu_gram"},
    ])
    rows.append([
        {"text": "Инвентарь и Вывод", "callback_data": "menu_inv"},
        {"text": "Войти по коду", "callback_data": "menu_logincode"},
    ])
    if linked_uid:
        rows.append([{"text": "Отвязать аккаунт", "callback_data": "menu_unlink"}])
    return {"inline_keyboard": rows}


def log_bot_msg(tg_uid: int, direction: str, text: str, msg_type: str = "text") -> None:
    if not DATABASE_URL:
        return
    try:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO carbonup_bot_messages (tg_user_id, direction, text, msg_type, created_at) VALUES (%s,%s,%s,%s,%s)",
                    (int(tg_uid), direction, str(text)[:4000], msg_type, now_ms()),
                )
    except Exception:
        pass


async def tg_send_message(chat_id: int, text: str, reply_markup: Optional[dict[str, Any]] = None, parse_mode: str = "HTML") -> dict[str, Any]:
    payload: dict[str, Any] = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = await tg_api("sendMessage", payload)
    if res.get("ok"):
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
    return await tg_api("sendInvoice", {
        "chat_id": chat_id,
        "title": title[:32],
        "description": description[:255],
        "payload": payload_str[:128],
        "provider_token": "",
        "currency": "XTR",
        "prices": [{"label": title[:32], "amount": max(1, int(amount_xtr))}],
    })


def upsert_bot_user(tg_user: dict[str, Any]) -> Optional[int]:
    if not DATABASE_URL or not tg_user.get("id"):
        return None
    tg_id = int(tg_user["id"])
    uname = str(tg_user.get("username") or "").strip()
    fn = str(tg_user.get("first_name") or "").strip()
    ln = str(tg_user.get("last_name") or "").strip()
    ts = now_ms()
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
            return linked_uid


async def handle_tg_update(upd: dict[str, Any]) -> None:
    # 1. Stars pre_checkout_query
    if "pre_checkout_query" in upd:
        pcq = upd["pre_checkout_query"]
        pid = pcq.get("id")
        pl = str(pcq.get("invoice_payload") or "")
        ok = False
        err_msg = "Заказ не найден или уже оплачен"
        if pl.startswith("carbonup_stars_") and DATABASE_URL:
            pcode = pl[len("carbonup_stars_"):]
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT id, status FROM carbonup_stars_orders WHERE pay_code=%s", (pcode,))
                    ord_r = cur.fetchone()
                    if ord_r and ord_r["status"] == "PENDING":
                        ok = True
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
        linked_uid = upsert_bot_user(from_u)
        await tg_api("answerCallbackQuery", {"callback_query_id": cb_id})

        if data == "menu_shop":
            await cmd_shop(chat_id, tg_id)
        elif data == "menu_gram":
            await cmd_gram(chat_id, tg_id)
        elif data == "menu_inv":
            await cmd_inventory(chat_id, tg_id)
        elif data == "menu_logincode":
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO carbonup_bot_notify_state (k, v) VALUES (%s, %s) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",
                        (f"await_login_code_{tg_id}", str(now_ms())),
                    )
            await tg_send_message(chat_id, "Отправьте в этот чат код входа из окна авторизации (4–8 символов):")
        elif data == "menu_unlink":
            if linked_uid:
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s", (linked_uid,))
                        cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE tg_user_id=%s", (tg_id,))
                await tg_send_message(chat_id, "Аккаунт отвязан от вашего Telegram.", bot_main_keyboard(None))
            else:
                await tg_send_message(chat_id, "К вашему Telegram пока не привязан аккаунт.", bot_main_keyboard(None))
        elif data.startswith("tgauth_ok_"):
            req_code = data[len("tgauth_ok_"):]
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
                    ar = cur.fetchone()
                    if not ar or ar["status"] != "PENDING" or int(ar["expires_at"]) < now_ms():
                        await tg_send_message(chat_id, "Запрос авторизации истёк или уже обработан.")
                        return
                    if ar["action_kind"] == "LINK":
                        uid = int(ar["user_id"])
                        cur.execute("UPDATE carbonup_profiles SET tg_user_id=%s WHERE rec_uid=%s", (tg_id, uid))
                        cur.execute("UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', tg_user_id=%s WHERE req_code=%s", (tg_id, req_code))
                        await tg_send_message(chat_id, "Аккаунт успешно привязан к вашему Telegram!", bot_main_keyboard(uid))
                    else:
                        uid = int(ar["user_id"] or 0)
                        if not uid:
                            cur.execute("SELECT rec_uid FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                            pr = cur.fetchone()
                            if not pr:
                                await tg_send_message(chat_id, "Аккаунт с этим Telegram не найден. Откройте Mini App для быстрой регистрации.")
                                return
                            uid = int(pr["rec_uid"])
                        tok = issue_session(cur, uid)
                        cur.execute("UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', user_id=%s, tg_user_id=%s, session_token=%s WHERE req_code=%s", (uid, tg_id, tok, req_code))
                        await tg_send_message(chat_id, "Вход подтверждён! Возвращайтесь в приложение.", bot_main_keyboard(uid))
        elif data.startswith("tgauth_no_"):
            req_code = data[len("tgauth_no_"):]
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("UPDATE carbonup_tg_auth_requests SET status='REJECTED' WHERE req_code=%s", (req_code,))
            await tg_send_message(chat_id, "Запрос входа отклонён.")
        elif data.startswith("buy_stars_"):
            parts = data.split("_")
            pack = parts[2] if len(parts) > 2 else "stars100"
            if not linked_uid:
                await tg_send_message(chat_id, "Сначала откройте Mini App или привяжите аккаунт, чтобы покупка зачислилась на ваш баланс.", bot_main_keyboard(None))
                return
            with db_conn() as conn:
                with conn.cursor() as cur:
                    sc = get_sys_config(cur)
                    if sc.get("pay_stars_disabled_tg"):
                        await tg_send_message(chat_id, "Оплата Telegram Stars временно отключена администратором.")
                        return
                    spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
                    packs = {
                        "xtr50": ("STARS", 0, 50, stars_from_xtr(50, spx), f"{stars_from_xtr(50, spx)} ⭐ CarbonUp"),
                        "xtr150": ("STARS", 0, 150, stars_from_xtr(150, spx), f"{stars_from_xtr(150, spx)} ⭐ CarbonUp"),
                        "xtr500": ("STARS", 0, 500, stars_from_xtr(500, spx), f"{stars_from_xtr(500, spx)} ⭐ CarbonUp"),
                        "prem10": ("PREMIUM", 10, int(sc.get("stars_10d_price") or DEFAULT_10D_STARS), 0, "CarbonUp Premium 10 дн."),
                        "prem30": ("PREMIUM", 30, int(sc.get("stars_30d_price") or DEFAULT_30D_STARS), 0, "CarbonUp Premium 30 дн."),
                    }
                    kind, pdays, xtr_amt, cred, title = packs.get(pack, packs["xtr50"])
                    pcode = gen_pay_code()
                    cur.execute(
                        """INSERT INTO carbonup_stars_orders
                        (user_id, pay_code, item_kind, plan_days, stars_amount, credited_stars, status, created_at)
                        VALUES (%s,%s,%s,%s,%s,%s,'PENDING',%s)""",
                        (linked_uid, pcode, kind, pdays, xtr_amt, float(cred), now_ms()),
                    )
            await tg_send_stars_invoice(chat_id, title, f"Оплата заказа {pcode}", f"carbonup_stars_{pcode}", xtr_amt)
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
    linked_uid = upsert_bot_user(from_u)

    if "successful_payment" in msg:
        sp = msg["successful_payment"]
        pl = str(sp.get("invoice_payload") or "")
        charge_id = str(sp.get("telegram_payment_charge_id") or "")
        if pl.startswith("carbonup_stars_") and DATABASE_URL:
            pcode = pl[len("carbonup_stars_"):]
            note_txt = ""
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM carbonup_stars_orders WHERE pay_code=%s FOR UPDATE", (pcode,))
                    ord_r = cur.fetchone()
                    if ord_r and ord_r["status"] == "PENDING":
                        cur.execute(
                            "UPDATE carbonup_stars_orders SET status='PAID', tg_charge_id=%s, tg_payer_id=%s, paid_at=%s WHERE id=%s",
                            (charge_id, tg_id, now_ms(), ord_r["id"]),
                        )
                        note_txt = fulfill_order_item(
                            cur,
                            int(ord_r["user_id"]),
                            ord_r["item_kind"],
                            int(ord_r["plan_days"] or 0),
                            int(ord_r["bg_id"] or 0),
                            float(ord_r["credited_stars"] or 0.0),
                            "Telegram Stars",
                        )
            if note_txt:
                await tg_send_message(chat_id, f"Оплата {pcode} успешна! {note_txt}", bot_main_keyboard(linked_uid))
        return

    text = str(msg.get("text") or "").strip()
    if text:
        log_bot_msg(tg_id, "IN", text, "text")

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        param = parts[1].strip() if len(parts) > 1 else ""
        if param.startswith("tgauth_") or param.startswith("tglink_"):
            req_code = param.split("_", 1)[1]
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
                    ar = cur.fetchone()
                    if not ar or ar["status"] != "PENDING" or int(ar["expires_at"]) < now_ms():
                        await tg_send_message(chat_id, "Срок действия запроса истёк. Запросите новый код в приложении.", bot_main_keyboard(linked_uid))
                        return
                    action_label = "привязать этот Telegram к аккаунту" if ar["action_kind"] == "LINK" else "войти в свой аккаунт CarbonUp"
                    kb = {"inline_keyboard": [[
                        {"text": "Подтвердить", "callback_data": f"tgauth_ok_{req_code}"},
                        {"text": "Отклонить", "callback_data": f"tgauth_no_{req_code}"},
                    ]]}
                    await tg_send_message(chat_id, f"Подтвердите запрос: <b>{action_label}</b>\nКод: <code>{html_lib.escape(ar['confirm_code'])}</code>", kb)
            return
        if param.startswith("pay_"):
            pcode = param[len("pay_"):]
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM carbonup_stars_orders WHERE pay_code=%s", (pcode,))
                    ord_r = cur.fetchone()
                    if ord_r and ord_r["status"] == "PENDING":
                        await tg_send_stars_invoice(chat_id, f"Заказ {pcode}", "Пополнение / покупка в CarbonUp", f"carbonup_stars_{pcode}", int(ord_r["stars_amount"]))
                        return
        kb = bot_main_keyboard(linked_uid)
        await tg_send_message(
            chat_id,
            "<b>CarbonUp</b> — кейсы, Telegram-подарки, мини-игры и звёзды.\n\n"
            "• Открывайте кейсы и выбивайте редкие NFT-подарки\n"
            "• Играйте в Ракетку, Мины, Орёл и Решку, Кости и Колесо\n"
            "• Выводите подарки и звёзды через ручную модерацию\n\n"
            "Нажмите кнопку ниже, чтобы запустить Mini App.",
            kb,
        )
        return

    if text.startswith("/shop"):
        await cmd_shop(chat_id, tg_id)
        return
    if text.startswith("/gram"):
        await cmd_gram(chat_id, tg_id)
        return
    if text.startswith("/inventory") or text.startswith("/withdraw"):
        await cmd_inventory(chat_id, tg_id)
        return
    if text.startswith("/notify"):
        await cmd_notify(chat_id, tg_id)
        return
    if text.startswith("/link"):
        await tg_send_message(chat_id, "Чтобы привязать или авторизоваться, нажмите «Открыть CarbonUp Mini App» → Настройки → Привязать Telegram.", bot_main_keyboard(linked_uid))
        return
    if text.startswith("/unlink"):
        if linked_uid:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s", (linked_uid,))
                    cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE tg_user_id=%s", (tg_id,))
            await tg_send_message(chat_id, "Аккаунт отвязан от Telegram.", bot_main_keyboard(None))
        else:
            await tg_send_message(chat_id, "Привязанный аккаунт не найден.", bot_main_keyboard(None))
        return

    # Check if user is entering a 2-code login confirmation code
    if text and len(text) <= 12 and DATABASE_URL:
        clean_code = re.sub(r"[^A-Za-z0-9]", "", text).upper()
        if len(clean_code) >= 4:
            with db_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT * FROM carbonup_tg_auth_requests WHERE UPPER(confirm_code)=%s AND status='PENDING' AND expires_at>%s ORDER BY created_at DESC LIMIT 1",
                        (clean_code, now_ms()),
                    )
                    ar = cur.fetchone()
                    if ar:
                        cur.execute("SELECT rec_uid, entry_tag FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
                        pr = cur.fetchone()
                        if not pr:
                            await tg_send_message(chat_id, "К этому Telegram ещё не привязан аккаунт. Войдите в Mini App и привяжите Telegram в Настройках.")
                            return
                        uid = int(pr["rec_uid"])
                        tok = issue_session(cur, uid)
                        cur.execute(
                            "UPDATE carbonup_tg_auth_requests SET status='CONFIRMED', user_id=%s, tg_user_id=%s, session_token=%s WHERE req_code=%s",
                            (uid, tg_id, tok, ar["req_code"]),
                        )
                        cur.execute("DELETE FROM carbonup_bot_notify_state WHERE k=%s", (f"await_login_code_{tg_id}",))
                        await tg_send_message(chat_id, f"Вход по коду <b>{clean_code}</b> выполнен для аккаунта <b>@{html_lib.escape(pr['entry_tag'])}</b>!", bot_main_keyboard(uid))
                        return


async def cmd_shop(chat_id: int, tg_id: int) -> None:
    with db_conn() as conn:
        with conn.cursor() as cur:
            sc = get_sys_config(cur)
            spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
    kb = {"inline_keyboard": [
        [
            {"text": f"50 XTR → {stars_from_xtr(50, spx)} ⭐", "callback_data": "buy_stars_xtr50"},
            {"text": f"150 XTR → {stars_from_xtr(150, spx)} ⭐", "callback_data": "buy_stars_xtr150"},
        ],
        [
            {"text": f"500 XTR → {stars_from_xtr(500, spx)} ⭐", "callback_data": "buy_stars_xtr500"},
        ],
        [
            {"text": f"Premium 10д ({int(sc.get('stars_10d_price') or 50)} XTR)", "callback_data": "buy_stars_prem10"},
            {"text": f"Premium 30д ({int(sc.get('stars_30d_price') or 100)} XTR)", "callback_data": "buy_stars_prem30"},
        ],
    ]}
    await tg_send_message(chat_id, "<b>Магазин CarbonUp (Telegram Stars)</b>\nВыберите пакет для мгновенного зачисления:", kb)


async def cmd_gram(chat_id: int, tg_id: int) -> None:
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT rec_uid, stars_balance FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
            p = cur.fetchone()
            sc = get_sys_config(cur)
    if not p:
        await tg_send_message(chat_id, "Сначала откройте Mini App, чтобы создать или привязать аккаунт.", bot_main_keyboard(None))
        return
    await tg_send_message(
        chat_id,
        f"<b>Пополнение через GRAM / TON</b>\n"
        f"Ваш баланс: <b>{fmt_stars(p['stars_balance'])} ⭐</b>\n"
        f"Курс: 1 GRAM ≈ {sc.get('gram_rub_rate') or DEFAULT_GRAM_RUB_RATE} ₽\n"
        f"Создайте счёт в Mini App → Настройки → Магазин (Tonkeeper, @wallet или TonConnect).",
        bot_main_keyboard(int(p["rec_uid"])),
    )


async def cmd_inventory(chat_id: int, tg_id: int) -> None:
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT rec_uid, stars_balance FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
            p = cur.fetchone()
            if not p:
                await tg_send_message(chat_id, "Привяжите аккаунт в Mini App, чтобы видеть инвентарь и выводы.", bot_main_keyboard(None))
                return
            uid = int(p["rec_uid"])
            cur.execute("SELECT title, prize_type, stars_value FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' ORDER BY created_at DESC LIMIT 12", (uid,))
            items = cur.fetchall()
            cur.execute("SELECT kind, gift_title, stars_amount, status FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 5", (uid,))
            wds = cur.fetchall()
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
            lines.append(f"• {html_lib.escape(lbl)} — <b>{w['status']}</b>")
    await tg_send_message(chat_id, "\n".join(lines), bot_main_keyboard(uid))


async def cmd_notify(chat_id: int, tg_id: int) -> None:
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT rec_uid, notify_withdrawals_tg, notify_support_tg FROM carbonup_profiles WHERE tg_user_id=%s", (tg_id,))
            p = cur.fetchone()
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
    while True:
        try:
            if DATABASE_URL and BOT_TOKEN and HTTP_SESSION is not None:
                alerts = []
                with db_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT id, tg_user_id, device_info, ip_addr FROM carbonup_tg_login_alerts WHERE sent_flag=FALSE ORDER BY created_at ASC LIMIT 10"
                        )
                        alerts = cur.fetchall()
                        if alerts:
                            ids = [int(a["id"]) for a in alerts]
                            cur.execute("UPDATE carbonup_tg_login_alerts SET sent_flag=TRUE WHERE id = ANY(%s)", (ids,))
                for a in alerts:
                    await tg_send_message(
                        int(a["tg_user_id"]),
                        f"<b>Вход в аккаунт CarbonUp</b>\nУстройство: {html_lib.escape(a['device_info'] or 'Mini App')}\nIP: <code>{html_lib.escape(a['ip_addr'] or '-')}</code>",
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
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM carbonup_ton_sandbox_txs WHERE comment_code=%s AND gram_amount>=%s LIMIT 1",
                    (comment_code, max(0.0, expected_gram - 0.005)),
                )
                r = cur.fetchone()
                if r:
                    return f"sandbox_tx_{r['id']}"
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
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM carbonup_crypto_orders WHERE id=%s", (order_id,))
            ord_r = cur.fetchone()
            sc = get_sys_config(cur)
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
                "GRAM / TON",
                float(ord_lock["rub_amount"] or 0.0),
            )
            return True, msg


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
    if role == "MODERATOR":
        if perm_key is None:
            return
        perms = parse_user_perms(u)
        if perms.get(perm_key):
            return
    raise web.HTTPForbidden(text=json.dumps({"error": "Недостаточно прав"}), content_type="application/json")


def _active_ban_check(u: dict[str, Any]) -> None:
    if str(u.get("rank_badge") or "").upper() == "ADMIN":
        return
    until = u.get("ban_until_ms")
    if bool(u.get("ban_flag")) and (not until or int(until) > now_ms()):
        raise web.HTTPForbidden(text=json.dumps({"error": "Аккаунт заблокирован"}), content_type="application/json")


def _json_ok(data: dict[str, Any]) -> web.Response:
    return web.json_response(data)


def _json_err(msg: str, status: int = 400) -> web.Response:
    return web.json_response({"error": msg}, status=status)


def _tg_bg_notify_sync(tg_uid: Optional[int], text: str) -> None:
    if not tg_uid or not BOT_TOKEN or HTTP_SESSION is None:
        return
    try:
        asyncio.get_event_loop().create_task(tg_send_message(int(tg_uid), text))
    except Exception:
        pass


async def api_bootstrap(request: web.Request) -> web.Response:
    body = safe_json_loads(await request.text(), {})
    init_data = str(body.get("initData") or "").strip()
    dev = body.get("device") if isinstance(body.get("device"), dict) else {}
    tg_info = verify_telegram_init_data(init_data)
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()

    with db_conn() as conn:
        with conn.cursor() as cur:
            sc = get_sys_config(cur)
            settings = serialize_settings(sc)
            # 1) Check existing session
            sess_u = get_session_user(request, cur)
            if sess_u:
                uid = int(sess_u["rec_uid"])
                cur.execute(
                    "UPDATE carbonup_profiles SET online_flag=TRUE, last_seen_at=%s, device_model=COALESCE(NULLIF(%s,''), device_model), device_os=COALESCE(NULLIF(%s,''), device_os) WHERE rec_uid=%s",
                    (now_ms(), str(dev.get("model") or ""), str(dev.get("os") or ""), uid),
                )
                cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                u_fresh = cur.fetchone()
                cur.execute("SELECT * FROM carbonup_user_notices WHERE user_id=%s AND seen_flag=FALSE ORDER BY created_at DESC", (uid,))
                notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "createdAt": n["created_at"]} for n in cur.fetchall()]
                cur.execute("SELECT * FROM carbonup_stars_orders WHERE user_id=%s AND status='PAID' AND celebrated=FALSE ORDER BY paid_at DESC LIMIT 1", (uid,))
                cel = cur.fetchone()
                cel_obj = None
                if cel:
                    cel_obj = {
                        "id": cel["id"], "payCode": cel["pay_code"], "itemKind": cel["item_kind"],
                        "planDays": cel["plan_days"], "starsAmount": cel["stars_amount"], "creditedStars": cel["credited_stars"],
                    }
                tok = request.headers.get("Authorization", "").replace("Bearer ", "").strip() or request.cookies.get("carbonup_ma_token", "")
                return _json_ok({
                    "authenticated": True,
                    "token": tok,
                    "user": serialize_user(cur, u_fresh),
                    "settings": settings,
                    "ads": get_ad_slots(cur, False),
                    "notices": notices,
                    "unseenNoticeCount": len(notices),
                    "celebrateOrder": cel_obj,
                })

            # 2) Auto-authenticate or auto-create account from verified Telegram WebApp initData
            if tg_info and not sc.get("tg_auth_disabled_miniapp"):
                tg_uid = int(tg_info["tg_user_id"])
                cur.execute("SELECT * FROM carbonup_profiles WHERE tg_user_id=%s", (tg_uid,))
                u = cur.fetchone()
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
                    ts = now_ms()
                    cur.execute(
                        """INSERT INTO carbonup_profiles
                        (entry_tag, cipher_key, title_first, title_last, tg_user_id, guard_code, referral_code, referred_by_uid, referred_at, device_model, device_os, online_flag, last_seen_at, joined_stamp)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE,%s,%s) RETURNING *""",
                        (
                            tag, hash_password(secrets.token_urlsafe(18)),
                            tg_info.get("first_name") or "Игрок", tg_info.get("last_name") or "",
                            tg_uid, gen_guard_code(), gen_code_digits(7),
                            ref_by, ts if ref_by else None,
                            str(dev.get("model") or "Telegram"), str(dev.get("os") or "Mini App"),
                            ts, ts,
                        ),
                    )
                    u = cur.fetchone()
                uid = int(u["rec_uid"])
                tok = issue_session(cur, uid)
                queue_login_alert(cur, u.get("tg_user_id"), uid, str(dev.get("os") or "Telegram Mini App"), ip_addr)
                cur.execute("SELECT * FROM carbonup_user_notices WHERE user_id=%s AND seen_flag=FALSE ORDER BY created_at DESC", (uid,))
                notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "createdAt": n["created_at"]} for n in cur.fetchall()]
                return _json_ok({
                    "authenticated": True,
                    "token": tok,
                    "user": serialize_user(cur, u),
                    "settings": settings,
                    "ads": get_ad_slots(cur, False),
                    "notices": notices,
                    "unseenNoticeCount": len(notices),
                    "celebrateOrder": None,
                })

            return _json_ok({"authenticated": False, "settings": settings, "tgPinnedHint": bool(tg_info)})


async def api_login(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    login = str(b.get("login") or "").strip().lstrip("@")
    password = str(b.get("password") or "")
    dev = b.get("device") if isinstance(b.get("device"), dict) else {}
    ip_addr = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
    if not login or not password:
        return _json_err("Введите логин и пароль")
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM carbonup_profiles WHERE LOWER(entry_tag)=LOWER(%s)", (login,))
            u = cur.fetchone()
            if not u or not verify_password(password, u["cipher_key"]):
                return _json_err("Неверный логин или пароль", 401)
            uid = int(u["rec_uid"])
            cur.execute(
                "UPDATE carbonup_profiles SET online_flag=TRUE, last_seen_at=%s, device_model=COALESCE(NULLIF(%s,''), device_model), device_os=COALESCE(NULLIF(%s,''), device_os) WHERE rec_uid=%s",
                (now_ms(), str(dev.get("model") or ""), str(dev.get("os") or ""), uid),
            )
            tok = issue_session(cur, uid)
            queue_login_alert(cur, u.get("tg_user_id"), uid, str(dev.get("os") or "Web"), ip_addr)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            u = cur.fetchone()
            return _json_ok({"token": tok, "user": serialize_user(cur, u), "settings": serialize_settings(get_sys_config(cur))})


async def api_register(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    login = re.sub(r"[^a-zA-Z0-9_]", "", str(b.get("login") or "").strip().lstrip("@"))
    password = str(b.get("password") or "")
    first_name = str(b.get("firstName") or "").strip()[:32]
    last_name = str(b.get("lastName") or "").strip()[:32]
    ref_code = str(b.get("referralCode") or "").strip()
    if len(login) < 3 or len(password) < 4:
        return _json_err("Логин от 3 символов, пароль от 4 символов")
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
            ts = now_ms()
            cur.execute(
                """INSERT INTO carbonup_profiles
                (entry_tag, cipher_key, title_first, title_last, guard_code, referral_code, referred_by_uid, referred_at, online_flag, last_seen_at, joined_stamp)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,TRUE,%s,%s) RETURNING *""",
                (login, hash_password(password), first_name or login, last_name, gen_guard_code(), gen_code_digits(7), ref_by, ts if ref_by else None, ts, ts),
            )
            u = cur.fetchone()
            tok = issue_session(cur, int(u["rec_uid"]))
            return _json_ok({"token": tok, "user": serialize_user(cur, u), "settings": serialize_settings(get_sys_config(cur))})


async def api_logout(request: web.Request) -> web.Response:
    tok = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if tok and DATABASE_URL:
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM carbonup_user_sessions WHERE token_id=%s", (tok,))
    return _json_ok({"ok": True})


async def api_tg_auth_request(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("kind") or "LOGIN").upper()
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


async def api_tg_auth_poll(request: web.Request) -> web.Response:
    req_code = request.match_info.get("code", "")
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM carbonup_tg_auth_requests WHERE req_code=%s", (req_code,))
            ar = cur.fetchone()
            if not ar:
                return _json_err("Запрос не найден", 404)
            if ar["status"] == "CONFIRMED":
                uid = int(ar["user_id"] or 0)
                cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                u = cur.fetchone()
                return _json_ok({"status": "CONFIRMED", "token": ar["session_token"], "user": serialize_user(cur, u) if u else None})
            return _json_ok({"status": ar["status"]})


async def api_tg_unlink(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("UPDATE carbonup_profiles SET tg_user_id=NULL WHERE rec_uid=%s", (uid,))
            cur.execute("UPDATE carbonup_bot_users SET linked_uid=NULL WHERE linked_uid=%s", (uid,))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_heartbeat(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    delta = max(0, min(60, int(b.get("deltaSec") or 12)))
    dev = b.get("device") if isinstance(b.get("device"), dict) else {}
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            today = msk_today_str()
            yesterday = msk_yesterday_str()
            cur_date = str(u.get("today_active_date") or "")
            act_sec = int(u.get("today_active_sec") or 0)
            if cur_date != today:
                act_sec = delta
            else:
                act_sec += delta
            streak_days = int(u.get("streak_days") or 0)
            last_streak = str(u.get("last_streak_date") or "")
            milestones = safe_json_loads(u.get("streak_milestones_json"), [])
            if not isinstance(milestones, list):
                milestones = []
            new_milestone = None
            if act_sec >= REQUIRED_DAILY_ACTIVE_SEC and last_streak != today:
                streak_days = (streak_days + 1) if last_streak == yesterday else 1
                last_streak = today
                for m_day in (3, 10, 20, 30, 67):
                    if streak_days >= m_day and m_day not in milestones:
                        milestones.append(m_day)
                        new_milestone = m_day
            wifi = str(dev.get("wifiSsid") or "").strip()[:80]
            whist = safe_json_loads(u.get("wifi_history_json"), [])
            if not isinstance(whist, list):
                whist = []
            if wifi and wifi not in whist:
                whist = ([wifi] + whist)[:20]
            cur.execute(
                """UPDATE carbonup_profiles
                SET online_flag=TRUE, last_seen_at=%s, today_active_sec=%s, today_active_date=%s,
                    streak_days=%s, last_streak_date=%s, streak_milestones_json=%s,
                    last_wifi_ssid=COALESCE(NULLIF(%s,''), last_wifi_ssid), wifi_history_json=%s
                WHERE rec_uid=%s""",
                (now_ms(), act_sec, today, streak_days, last_streak or None, json.dumps(milestones), wifi, json.dumps(whist), uid),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            u_fresh = cur.fetchone()
            cur.execute("SELECT * FROM carbonup_user_notices WHERE user_id=%s AND seen_flag=FALSE ORDER BY created_at DESC", (uid,))
            notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "createdAt": n["created_at"]} for n in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_stars_orders WHERE user_id=%s AND status='PAID' AND celebrated=FALSE ORDER BY paid_at DESC LIMIT 1", (uid,))
            cel = cur.fetchone()
            cel_obj = None
            if cel:
                cel_obj = {"id": cel["id"], "payCode": cel["pay_code"], "itemKind": cel["item_kind"], "planDays": cel["plan_days"], "starsAmount": cel["stars_amount"], "creditedStars": cel["credited_stars"]}
            return _json_ok({
                "user": serialize_user(cur, u_fresh),
                "settings": serialize_settings(get_sys_config(cur)),
                "ads": get_ad_slots(cur, False),
                "newMilestone": new_milestone,
                "celebrateOrder": cel_obj,
                "notices": notices,
                "unseenNoticeCount": len(notices),
            })


async def api_profile_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            updates: list[str] = []
            vals: list[Any] = []
            if "firstName" in b:
                fn = str(b["firstName"] or "").strip()[:32]
                if fn != (u.get("title_first") or ""):
                    cur.execute("INSERT INTO carbonup_profile_changes (user_id, field_name, old_val, new_val, changed_at) VALUES (%s,'firstName',%s,%s,%s)", (uid, u.get("title_first") or "", fn, now_ms()))
                updates.append("title_first=%s"); vals.append(fn)
            if "lastName" in b:
                ln = str(b["lastName"] or "").strip()[:32]
                updates.append("title_last=%s"); vals.append(ln)
            if "bio" in b:
                updates.append("profile_bio=%s"); vals.append(str(b["bio"] or "").strip()[:180])
            if "avatarAccent" in b:
                acc = str(b["avatarAccent"] or "cyan").strip()[:20]
                updates.append("avatar_accent=%s"); vals.append(acc)
            if "nickColor1" in b:
                updates.append("nick_color_1=%s"); vals.append(clean_hex(b.get("nickColor1")))
            if "nickColor2" in b:
                updates.append("nick_color_2=%s"); vals.append(clean_hex(b.get("nickColor2")))
            if "hideRolePrefix" in b and str(u.get("rank_badge") or "").upper() in ("ADMIN", "MODERATOR"):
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
                cur.execute(f"UPDATE carbonup_profiles SET {', '.join(updates)} WHERE rec_uid=%s", tuple(vals))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_profile_avatar(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    raw = str(b.get("imageBase64") or "").strip()
    if len(raw) > 4_000_000:
        return _json_err("Изображение слишком большое")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("UPDATE carbonup_profiles SET avatar_b64=%s WHERE rec_uid=%s", (raw, uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_referrals_my(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT COUNT(*) AS cnt FROM carbonup_profiles WHERE referred_by_uid=%s", (uid,))
            invited = int((cur.fetchone() or {}).get("cnt") or 0)
            cur.execute("SELECT * FROM carbonup_referral_ledger WHERE referrer_uid=%s ORDER BY created_at DESC LIMIT 30", (uid,))
            ledger = [{"id": r["id"], "eventType": r["event_type"], "starsEarned": float(r["stars_earned"]), "note": r["note"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            return _json_ok({
                "referralCode": u["referral_code"],
                "referredById": u["referred_by_uid"],
                "invitedCount": invited,
                "totalAllTimeEarned": round(float(u.get("referral_earned_stars") or 0.0), 2),
                "ledger": ledger,
            })


async def api_referrals_apply(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    code = str(b.get("code") or "").strip()
    if not code:
        return _json_err("Введите реферальный код")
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
            cur.execute("UPDATE carbonup_profiles SET referred_by_uid=%s, referred_at=%s WHERE rec_uid=%s", (int(ref["rec_uid"]), ts, uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


# ---- Shop, Backgrounds, Stars & GRAM Payments ----
async def api_shop_backgrounds(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT bg_id FROM carbonup_user_backgrounds WHERE user_id=%s", (uid,))
            owned = {int(r["bg_id"]) for r in cur.fetchall()}
            cur.execute("SELECT * FROM carbonup_shop_backgrounds ORDER BY id DESC")
            bgs = []
            for r in cur.fetchall():
                bgs.append({
                    "id": r["id"],
                    "title": r["title"],
                    "priceStars": float(r["price_stars"]),
                    "priceRub": float(r["price_rub"]),
                    "imageUrl": r["image_url"],
                    "previewAccent": r["preview_accent"],
                    "owned": int(r["id"]) in owned,
                    "active": u.get("active_bg_id") == r["id"],
                })
            return _json_ok({"backgrounds": bgs})


async def api_shop_buy_bg_stars(request: web.Request) -> web.Response:
    bg_id = int(request.match_info.get("bg_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
            bg = cur.fetchone()
            if not bg:
                return _json_err("Фон не найден", 404)
            cur.execute("SELECT 1 FROM carbonup_user_backgrounds WHERE user_id=%s AND bg_id=%s", (uid, bg_id))
            if not cur.fetchone():
                cost = float(bg["price_stars"] or 50.0)
                if float(u.get("stars_balance") or 0.0) < cost:
                    return _json_err("Недостаточно ⭐ на балансе")
                cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (cost, uid))
                cur.execute("INSERT INTO carbonup_user_backgrounds (user_id, bg_id, unlocked_at) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (uid, bg_id, now_ms()))
            cur.execute("UPDATE carbonup_profiles SET active_bg_id=%s WHERE rec_uid=%s", (bg_id, uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_shop_apply_bg(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    bg_id = b.get("bgId")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            if bg_id:
                cur.execute("SELECT 1 FROM carbonup_user_backgrounds WHERE user_id=%s AND bg_id=%s", (uid, int(bg_id)))
                if not cur.fetchone():
                    return _json_err("Фон ещё не куплен", 403)
                cur.execute("UPDATE carbonup_profiles SET active_bg_id=%s WHERE rec_uid=%s", (int(bg_id), uid))
            else:
                cur.execute("UPDATE carbonup_profiles SET active_bg_id=NULL WHERE rec_uid=%s", (uid,))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_shop_save_crops(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    crops = b.get("crops") if isinstance(b.get("crops"), dict) else {}
    clean: dict[str, dict[str, float]] = {}
    for slot in ("SETTINGS_CARD", "GREETING_BANNER", "PROFILE_PREVIEW", "CASES_HEADER"):
        if slot in crops and isinstance(crops[slot], dict):
            clean[slot] = {
                "cx": max(0.0, min(1.0, float(crops[slot].get("cx", 0.5)))),
                "cy": max(0.0, min(1.0, float(crops[slot].get("cy", 0.5)))),
                "z": max(1.0, min(4.0, float(crops[slot].get("z", 1.0)))),
            }
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("UPDATE carbonup_profiles SET bg_crops_json=%s WHERE rec_uid=%s", (json.dumps(clean), uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_shop_claim_daily(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            if not is_user_premium_active(u):
                return _json_err("Ежедневный бонус +3 ⭐ доступен только с Premium", 403)
            today = msk_today_str()
            if str(u.get("last_bonus_day") or "") == today:
                return _json_err("Сегодня вы уже забирали +3 ⭐")
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s, last_bonus_day=%s WHERE rec_uid=%s", (PREM_DAILY_STARS, today, uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"credited": PREM_DAILY_STARS, "user": serialize_user(cur, cur.fetchone())})


async def api_shop_buy_premium_stars(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    days = 30 if int(b.get("days") or 30) >= 30 else 10
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            price = PREM_STARS_PRICE_30D if days >= 30 else PREM_STARS_PRICE_10D
            if float(u.get("stars_balance") or 0.0) < price:
                return _json_err(f"Недостаточно ⭐ (нужно {fmt_stars(price)} ⭐)")
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (price, uid))
            grant_premium_days(cur, uid, days)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_stars_create_order(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("itemKind") or "STARS").upper()
    plan_days = int(b.get("planDays") or 30)
    bg_id = int(b.get("bgId") or 0)
    xtr_custom = int(b.get("starsAmount") or 50)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            sc = get_sys_config(cur)
            if sc.get("pay_stars_disabled_tg"):
                return _json_err("Оплата Telegram Stars временно отключена")
            spx = float(sc.get("stars_per_xtr") or DEFAULT_STARS_PER_XTR)
            if kind == "PREMIUM":
                xtr = int(sc.get("stars_30d_price") or DEFAULT_30D_STARS) if plan_days >= 30 else int(sc.get("stars_10d_price") or DEFAULT_10D_STARS)
                cred = 0.0
                title = f"CarbonUp Premium {30 if plan_days >= 30 else 10} дн."
            elif kind == "BACKGROUND":
                cur.execute("SELECT * FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
                bg = cur.fetchone()
                if not bg:
                    return _json_err("Фон не найден", 404)
                xtr = max(1, int(round(float(bg["price_stars"] or 50.0) / spx)))
                cred = 0.0
                title = f"Фон «{bg['title']}»"
            else:
                kind = "STARS"
                xtr = max(5, min(100000, xtr_custom))
                cred = float(stars_from_xtr(xtr, spx))
                title = f"Пополнение {fmt_stars(cred)} ⭐"
            pcode = gen_pay_code()
            cur.execute(
                """INSERT INTO carbonup_stars_orders
                (user_id, pay_code, item_kind, plan_days, bg_id, stars_amount, credited_stars, status, created_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING id""",
                (uid, pcode, kind, plan_days, bg_id, xtr, cred, now_ms()),
            )
            oid = int(cur.fetchone()["id"])
    inv_url = ""
    try:
        inv_url = await tg_create_stars_invoice_link(title, f"Заказ {pcode} • CarbonUp", f"carbonup_stars_{pcode}", xtr)
        with db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE carbonup_stars_orders SET invoice_url=%s WHERE id=%s", (inv_url, oid))
    except Exception as e:
        log.warning("createInvoiceLink error: %s", e)
    return _json_ok({"orderId": oid, "payCode": pcode, "starsAmount": xtr, "creditedStars": cred, "invoiceUrl": inv_url})


async def api_stars_my_orders(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_stars_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (u["rec_uid"],))
            orders = [
                {
                    "id": o["id"], "payCode": o["pay_code"], "itemKind": o["item_kind"],
                    "starsAmount": o["stars_amount"], "creditedStars": float(o["credited_stars"] or 0),
                    "status": o["status"], "createdAt": o["created_at"], "paidAt": o["paid_at"],
                }
                for o in cur.fetchall()
            ]
            return _json_ok({"orders": orders})


async def api_stars_ack_celebrated(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    oid = int(b.get("orderId") or 0)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("UPDATE carbonup_stars_orders SET celebrated=TRUE WHERE id=%s AND user_id=%s", (oid, u["rec_uid"]))
            return _json_ok({"ok": True})


async def api_crypto_create_order(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("itemKind") or "STARS").upper()
    plan_days = int(b.get("planDays") or 30)
    bg_id = int(b.get("bgId") or 0)
    rub_custom = max(10.0, min(500000.0, float(b.get("rubAmount") or 100.0)))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            sc = get_sys_config(cur)
            if sc.get("pay_gram_disabled_tg"):
                return _json_err("Оплата GRAM временно отключена")
            spr = float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB)
            gram_rub = max(1.0, float(sc.get("gram_rub_rate") or DEFAULT_GRAM_RUB_RATE))
            wallet = str(sc.get("ton_wallet_addr") or DEFAULT_ADMIN_WALLET)
            if kind == "PREMIUM":
                rub = float(sc.get("prem_30d_rub") or DEFAULT_30D_RUB) if plan_days >= 30 else float(sc.get("prem_10d_rub") or DEFAULT_10D_RUB)
                cred = 0.0
            elif kind == "BACKGROUND":
                cur.execute("SELECT * FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
                bg = cur.fetchone()
                if not bg:
                    return _json_err("Фон не найден", 404)
                rub = float(bg.get("price_rub") or rub_from_stars(float(bg.get("price_stars") or 50.0), spr))
                cred = 0.0
            else:
                kind = "STARS"
                rub = rub_custom
                cred = float(stars_from_rub(rub, spr))
            gram_amt = round(max(0.01, rub / gram_rub), 4)
            comment = gen_ton_comment(uid)
            cur.execute(
                """INSERT INTO carbonup_crypto_orders
                (user_id, item_kind, plan_days, bg_id, rub_amount, gram_amount, credited_stars, comment_code, wallet_addr, status, created_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING id""",
                (uid, kind, plan_days, bg_id, rub, gram_amt, cred, comment, wallet, now_ms()),
            )
            cid = int(cur.fetchone()["id"])
            tk_url = f"https://app.tonkeeper.com/transfer/{urllib.parse.quote(wallet)}?amount={int(round(gram_amt * 1e9))}&text={urllib.parse.quote(comment)}"
            return _json_ok({
                "orderId": cid, "itemKind": kind, "rubAmount": rub, "gramAmount": gram_amt,
                "creditedStars": cred, "comment": comment, "walletAddress": wallet,
                "tonkeeperUrl": tk_url, "sandbox": bool(sc.get("payment_sandbox_flag")),
            })


async def api_crypto_verify(request: web.Request) -> web.Response:
    oid = int(request.match_info.get("order_id", 0))
    ok, msg = await verify_gram_order_id(oid)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (u["rec_uid"],))
            u_fresh = serialize_user(cur, cur.fetchone())
    return _json_ok({"paid": ok, "message": msg, "user": u_fresh})


async def api_crypto_sandbox_sim(request: web.Request) -> web.Response:
    oid = int(request.match_info.get("order_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            _require_auth(request, cur)
            sc = get_sys_config(cur)
            if not sc.get("payment_sandbox_flag"):
                return _json_err("Sandbox режим выключен", 403)
            cur.execute("SELECT * FROM carbonup_crypto_orders WHERE id=%s", (oid,))
            o = cur.fetchone()
            if not o:
                return _json_err("Счёт не найден", 404)
            cur.execute(
                "INSERT INTO carbonup_ton_sandbox_txs (comment_code, gram_amount, created_at) VALUES (%s,%s,%s)",
                (o["comment_code"], float(o["gram_amount"]), now_ms()),
            )
    ok, msg = await verify_gram_order_id(oid)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (u["rec_uid"],))
            return _json_ok({"paid": ok, "message": msg, "user": serialize_user(cur, cur.fetchone())})


# ---- Cases, Openings (1..6 Reels), Inventory & Manual Withdrawals ----
def _serialize_prize(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(p["id"]),
        "caseId": int(p["case_id"]),
        "prizeType": p["prize_type"],
        "giftSlug": p.get("gift_slug") or "",
        "title": p["title"],
        "rarity": p.get("rarity") or "COMMON",
        "starsValue": round(float(p.get("stars_value") or 0.0), 2),
        "premDays": int(p.get("prem_days") or 0),
        "weight": int(p.get("weight") or 100),
        "imageUrl": p.get("image_url") or "/api/gift-art/stars_pack",
    }


async def api_cases_list(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            is_adm = str(u.get("rank_badge") or "").upper() == "ADMIN"
            cur.execute("SELECT * FROM carbonup_cases ORDER BY sort_order ASC, id ASC")
            cases_rows = cur.fetchall()
            cur.execute("SELECT * FROM carbonup_case_prizes ORDER BY stars_value ASC, id ASC")
            all_prizes = cur.fetchall()
            by_case: dict[int, list[dict[str, Any]]] = {}
            for p in all_prizes:
                by_case.setdefault(int(p["case_id"]), []).append(_serialize_prize(p))
            out = []
            for c in cases_rows:
                if not c["is_active"] and not is_adm:
                    continue
                cid = int(c["id"])
                out.append({
                    "id": cid,
                    "title": c["title"],
                    "subtitle": c["subtitle"],
                    "badgeText": c["badge_text"],
                    "priceStars": round(float(c["price_stars"]), 2),
                    "accentColor": c["accent_color"],
                    "imageUrl": c["image_url"] or "/api/gift-art/case_neon_start",
                    "isActive": bool(c["is_active"]),
                    "sortOrder": int(c["sort_order"] or 0),
                    "openedCount": int(c["opened_count"] or 0),
                    "prizes": by_case.get(cid, []),
                })
            return _json_ok({"cases": out})


async def api_cases_open(request: web.Request) -> web.Response:
    cid = int(request.match_info.get("case_id", 0))
    b = safe_json_loads(await request.text(), {})
    qty = max(1, min(6, int(b.get("qty") or 1)))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _active_ban_check(u)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_cases WHERE id=%s", (cid,))
            c = cur.fetchone()
            if not c or not c["is_active"]:
                return _json_err("Кейс недоступен", 404)
            cur.execute("SELECT * FROM carbonup_case_prizes WHERE case_id=%s ORDER BY id ASC", (cid,))
            prizes = cur.fetchall()
            if not prizes:
                return _json_err("В кейсе пока нет предметов")
            unit_price = float(c["price_stars"] or 0.0)
            total_cost = round(unit_price * qty, 2)
            cur.execute("SELECT stars_balance FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
            bal = float((cur.fetchone() or {}).get("stars_balance") or 0.0)
            if bal < total_cost:
                return _json_err(f"Недостаточно ⭐ (нужно {fmt_stars(total_cost)} ⭐)")
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (total_cost, uid))
            cur.execute("UPDATE carbonup_cases SET opened_count=opened_count+%s WHERE id=%s", (qty, cid))
            apply_economy_inflow(cur, total_cost)

            sc = get_sys_config(cur)
            drops = []
            reels = []
            ts = now_ms()
            win_slot = 34
            reel_len = 42
            for idx in range(qty):
                won = select_case_prize_with_economy(prizes, unit_price, sc)
                ptype = won["prize_type"]
                sval = float(won.get("stars_value") or 0.0)
                inv_id = None
                auto_status = "HELD"
                if ptype == "STARS":
                    cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (sval, uid))
                    apply_economy_outflow(cur, sval)
                    auto_status = "CLAIMED"
                elif ptype == "PREMIUM":
                    pdays = int(won.get("prem_days") or 10)
                    grant_premium_days(cur, uid, pdays)
                    apply_economy_outflow(cur, min(sval, unit_price * 2.5))
                    auto_status = "CLAIMED"
                else:
                    cur.execute(
                        """INSERT INTO carbonup_user_inventory
                        (user_id, case_id, prize_id, prize_type, gift_slug, title, rarity, stars_value, image_url, status, created_at, updated_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'HELD',%s,%s) RETURNING id""",
                        (uid, cid, won["id"], ptype, won.get("gift_slug") or "", won["title"], won.get("rarity") or "COMMON", sval, won.get("image_url") or "/api/gift-art/stars_pack", ts, ts),
                    )
                    inv_id = int(cur.fetchone()["id"])

                # Build synchronized roulette reel strip (42 slots, winner at index 34)
                strip = []
                for pos in range(reel_len):
                    if pos == win_slot:
                        strip.append(_serialize_prize(won))
                    else:
                        rp = prizes[secrets.randbelow(len(prizes))]
                        strip.append(_serialize_prize(rp))
                reels.append({"winIndex": win_slot, "items": strip})
                drops.append({
                    "inventoryId": inv_id,
                    "prize": _serialize_prize(won),
                    "status": auto_status,
                })
                sc = get_sys_config(cur)

            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"drops": drops, "reels": reels, "totalCost": total_cost, "user": serialize_user(cur, cur.fetchone())})


async def api_inventory_list(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_user_inventory WHERE user_id=%s ORDER BY CASE WHEN status='HELD' THEN 0 ELSE 1 END, created_at DESC LIMIT 80", (uid,))
            items = [
                {
                    "id": int(r["id"]),
                    "prizeType": r["prize_type"],
                    "giftSlug": r["gift_slug"],
                    "title": r["title"],
                    "rarity": r["rarity"],
                    "starsValue": round(float(r["stars_value"] or 0.0), 2),
                    "imageUrl": r["image_url"] or "/api/gift-art/stars_pack",
                    "status": r["status"],
                    "withdrawalId": r["withdrawal_id"],
                    "createdAt": r["created_at"],
                }
                for r in cur.fetchall()
            ]
            return _json_ok({"items": items})


async def api_inventory_sell(request: web.Request) -> web.Response:
    inv_id = int(request.match_info.get("inv_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_user_inventory WHERE id=%s AND user_id=%s FOR UPDATE", (inv_id, uid))
            it = cur.fetchone()
            if not it or it["status"] != "HELD":
                return _json_err("Предмет уже использован или не найден")
            sval = round(float(it["stars_value"] or 0.0), 2)
            cur.execute("UPDATE carbonup_user_inventory SET status='SOLD', updated_at=%s WHERE id=%s", (now_ms(), inv_id))
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (sval, uid))
            apply_economy_outflow(cur, sval)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"credited": sval, "user": serialize_user(cur, cur.fetchone())})


async def api_inventory_sell_all(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    ids = b.get("inventoryIds") if isinstance(b.get("inventoryIds"), list) else None
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            if ids:
                clean_ids = [int(x) for x in ids if str(x).isdigit()]
                cur.execute("SELECT * FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' AND id = ANY(%s) FOR UPDATE", (uid, clean_ids))
            else:
                cur.execute("SELECT * FROM carbonup_user_inventory WHERE user_id=%s AND status='HELD' FOR UPDATE", (uid,))
            rows = cur.fetchall()
            if not rows:
                return _json_err("Нет предметов для продажи")
            total = round(sum(float(r["stars_value"] or 0.0) for r in rows), 2)
            r_ids = [int(r["id"]) for r in rows]
            cur.execute("UPDATE carbonup_user_inventory SET status='SOLD', updated_at=%s WHERE id = ANY(%s)", (now_ms(), r_ids))
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (total, uid))
            apply_economy_outflow(cur, total)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"soldCount": len(rows), "credited": total, "user": serialize_user(cur, cur.fetchone())})


async def api_withdrawals_my(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (u["rec_uid"],))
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


async def api_withdrawals_create(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    kind = str(b.get("kind") or "NFT_GIFT").upper()
    inv_id = int(b.get("inventoryId") or 0)
    target = str(b.get("targetAddress") or "").strip()[:120]
    note = str(b.get("note") or "").strip()[:240]
    if not target:
        return _json_err("Укажите Telegram @username или TON-кошелёк для вывода")

    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _active_ban_check(u)
            uid = int(u["rec_uid"])
            sc = get_sys_config(cur)
            spr = float(sc.get("stars_per_rub") or DEFAULT_STARS_PER_RUB)
            gram_rub = max(1.0, float(sc.get("gram_rub_rate") or DEFAULT_GRAM_RUB_RATE))
            ts = now_ms()

            if kind == "NFT_GIFT":
                cur.execute("SELECT * FROM carbonup_user_inventory WHERE id=%s AND user_id=%s FOR UPDATE", (inv_id, uid))
                it = cur.fetchone()
                if not it or it["status"] != "HELD":
                    return _json_err("Предмет недоступен для вывода")
                if it["prize_type"] != "NFT_GIFT":
                    return _json_err("Обычные подарки продаются за ⭐ — вывод в Telegram доступен только для NFT-подарков")
                sval = float(it["stars_value"] or 0.0)
                rub_eq = rub_from_stars(sval, spr)
                gram_eq = round(rub_eq / gram_rub, 4)
                cur.execute(
                    """INSERT INTO carbonup_withdrawals
                    (user_id, kind, inventory_id, gift_slug, gift_title, stars_amount, rub_equiv, gram_equiv, target_address, user_note, status, created_at)
                    VALUES (%s,'NFT_GIFT',%s,%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING id""",
                    (uid, inv_id, it["gift_slug"], it["title"], sval, rub_eq, gram_eq, target, note, ts),
                )
                wid = int(cur.fetchone()["id"])
                cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAW_PENDING', withdrawal_id=%s, updated_at=%s WHERE id=%s", (wid, ts, inv_id))
            else:
                if kind not in ("STARS", "GRAM"):
                    kind = "STARS"
                amt = round(float(b.get("starsAmount") or 0.0), 2)
                if amt < MIN_WITHDRAW_STARS:
                    return _json_err(f"Минимальная сумма вывода — {fmt_stars(MIN_WITHDRAW_STARS)} ⭐")
                cur.execute("SELECT stars_balance FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (uid,))
                bal = float((cur.fetchone() or {}).get("stars_balance") or 0.0)
                if bal < amt:
                    return _json_err("Недостаточно ⭐ на балансе")
                cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (amt, uid))
                rub_eq = rub_from_stars(amt, spr)
                gram_eq = round(rub_eq / gram_rub, 4)
                cur.execute(
                    """INSERT INTO carbonup_withdrawals
                    (user_id, kind, stars_amount, rub_equiv, gram_equiv, target_address, user_note, status, created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,'PENDING',%s) RETURNING id""",
                    (uid, kind, amt, rub_eq, gram_eq, target, note, ts),
                )
                wid = int(cur.fetchone()["id"])

            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"withdrawalId": wid, "user": serialize_user(cur, cur.fetchone())})


# ---- 5 Server-Backed Mini-Games ----
def _serialize_game(g: dict[str, Any]) -> dict[str, Any]:
    return {
        "gameKey": g["game_key"],
        "title": g["title"],
        "subtitle": g["subtitle"],
        "statusTag": g["status_tag"],
        "minBet": float(g["min_bet"]),
        "maxBet": float(g["max_bet"]),
        "houseEdgePct": float(g["house_edge_pct"]),
        "accentColor": g["accent_color"],
        "imageUrl": g["image_url"] or f"/api/gift-art/game_{g['game_key']}",
        "sortOrder": int(g["sort_order"] or 0),
    }


def _check_game_bet(cur, u: dict[str, Any], gkey: str, bet: float) -> tuple[dict[str, Any], float]:
    _active_ban_check(u)
    cur.execute("SELECT * FROM carbonup_games WHERE game_key=%s", (gkey,))
    g = cur.fetchone()
    if not g or g["status_tag"] != "ENABLED":
        raise ValueError("Игра сейчас отключена или ограничена")
    b_val = round(float(bet or 0.0), 2)
    if b_val < float(g["min_bet"]) or b_val > float(g["max_bet"]):
        raise ValueError(f"Ставка от {fmt_stars(g['min_bet'])} до {fmt_stars(g['max_bet'])} ⭐")
    cur.execute("SELECT stars_balance FROM carbonup_profiles WHERE rec_uid=%s FOR UPDATE", (u["rec_uid"],))
    bal = float((cur.fetchone() or {}).get("stars_balance") or 0.0)
    if bal < b_val:
        raise ValueError("Недостаточно ⭐ на балансе")
    return g, b_val


def _cap_game_multiplier(cur, g: dict[str, Any], bet: float, raw_mult: float) -> float:
    sc = get_sys_config(cur)
    reserve = float(sc.get("economy_reserve_stars") or 0.0)
    min_res = float(sc.get("min_reserve_stars") or 250.0)
    max_ratio = max(0.15, float(sc.get("max_payout_ratio") or 0.40))
    headroom = max(bet * 2.0, (reserve - min_res) * max_ratio)
    max_mult = max(1.1, headroom / max(1.0, bet))
    return min(raw_mult, round(max_mult, 2))


async def api_games_list(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            is_adm = str(u.get("rank_badge") or "").upper() == "ADMIN"
            cur.execute("SELECT * FROM carbonup_games ORDER BY sort_order ASC")
            rows = []
            for g in cur.fetchall():
                if g["status_tag"] == "HIDDEN" and not is_adm:
                    continue
                rows.append(_serialize_game(g))
            cur.execute(
                "SELECT id, game_key, bet_stars, multiplier, payout_stars, result_summary, created_at FROM carbonup_game_rounds WHERE user_id=%s AND status='FINISHED' ORDER BY created_at DESC LIMIT 20",
                (u["rec_uid"],),
            )
            hist = [
                {
                    "id": int(r["id"]), "gameKey": r["game_key"], "bet": float(r["bet_stars"]),
                    "multiplier": float(r["multiplier"]), "payout": float(r["payout_stars"]),
                    "summary": r["result_summary"], "createdAt": r["created_at"],
                }
                for r in cur.fetchall()
            ]
            return _json_ok({"games": rows, "history": hist})


async def api_game_coinflip_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    choice = str(b.get("choice") or "HEADS").upper()
    if choice not in ("HEADS", "TAILS"):
        choice = "HEADS"
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            try:
                g, bet = _check_game_bet(cur, u, "coinflip", float(b.get("bet") or 0))
            except ValueError as e:
                return _json_err(str(e))
            edge = max(1.0, min(30.0, float(g["house_edge_pct"] or 5.0)))
            win_prob = max(0.25, 0.50 * (1.0 - edge / 100.0))
            roll = secrets.randbelow(10_000) / 10_000.0
            won = roll < win_prob
            outcome = choice if won else ("TAILS" if choice == "HEADS" else "HEADS")
            mult = 1.90 if won else 0.0
            payout = round(bet * mult, 2) if won else 0.0

            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s+%s WHERE rec_uid=%s", (bet, payout, uid))
            apply_economy_inflow(cur, bet)
            if payout > 0:
                apply_economy_outflow(cur, payout)
            ts = now_ms()
            summary = f"{'Выпал Орёл' if outcome=='HEADS' else 'Выпала Решка'} • {'Победа' if won else 'Проигрыш'}"
            cur.execute(
                """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                VALUES (%s,'coinflip',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                (uid, bet, mult, payout, json.dumps({"choice": choice, "outcome": outcome}), summary, ts, ts),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"won": won, "outcome": outcome, "multiplier": mult, "payout": payout, "user": serialize_user(cur, cur.fetchone())})


async def api_game_dice_play(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    direction = str(b.get("direction") or "UNDER").upper()
    chance = max(15, min(85, int(b.get("chance") or 50)))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            try:
                g, bet = _check_game_bet(cur, u, "dice", float(b.get("bet") or 0))
            except ValueError as e:
                return _json_err(str(e))
            edge = max(1.0, min(30.0, float(g["house_edge_pct"] or 6.0)))
            mult = round((100.0 / chance) * (1.0 - edge / 100.0), 2)
            roll = secrets.randbelow(100) + 1  # 1..100
            won = (roll <= chance) if direction == "UNDER" else (roll > (100 - chance))
            payout = round(bet * mult, 2) if won else 0.0
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s+%s WHERE rec_uid=%s", (bet, payout, uid))
            apply_economy_inflow(cur, bet)
            if payout > 0:
                apply_economy_outflow(cur, payout)
            ts = now_ms()
            summary = f"Выпало {roll} ({'<' if direction=='UNDER' else '>'}{chance if direction=='UNDER' else (100-chance)})"
            cur.execute(
                """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                VALUES (%s,'dice',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                (uid, bet, mult if won else 0.0, payout, json.dumps({"roll": roll, "chance": chance, "direction": direction}), summary, ts, ts),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"won": won, "roll": roll, "multiplier": mult if won else 0.0, "targetMult": mult, "payout": payout, "user": serialize_user(cur, cur.fetchone())})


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
            reserve = float(sc.get("economy_reserve_stars") or 0.0)
            min_res = float(sc.get("min_reserve_stars") or 250.0)
            weights = []
            for m in sectors:
                w = 100.0
                if m == 0.0:
                    w = 100.0 * (1.0 + edge / 80.0)
                elif m >= 4.0 and reserve < min_res + bet * m:
                    w = 12.0
                elif m >= 3.0:
                    w = 58.0
                weights.append(w)
            pick = (secrets.randbelow(1_000_000) / 1_000_000.0) * sum(weights)
            acc = 0.0
            s_idx = 0
            for idx, w in enumerate(weights):
                acc += w
                if pick <= acc:
                    s_idx = idx
                    break
            mult = float(sectors[s_idx])
            payout = round(bet * mult, 2)
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s+%s WHERE rec_uid=%s", (bet, payout, uid))
            apply_economy_inflow(cur, bet)
            if payout > 0:
                apply_economy_outflow(cur, payout)
            ts = now_ms()
            cur.execute(
                """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at, finished_at)
                VALUES (%s,'wheel',%s,%s,%s,'FINISHED',%s,%s,%s,%s)""",
                (uid, bet, mult, payout, json.dumps({"risk": risk, "sectorIndex": s_idx}), f"Колесо ({risk}): x{mult}", ts, ts),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"sectorIndex": s_idx, "multiplier": mult, "payout": payout, "sectors": sectors, "user": serialize_user(cur, cur.fetchone())})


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
    mines_cnt = max(2, min(20, int(b.get("minesCount") or 5)))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            try:
                g, bet = _check_game_bet(cur, u, "mines", float(b.get("bet") or 0))
            except ValueError as e:
                return _json_err(str(e))
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (bet, uid))
            apply_economy_inflow(cur, bet)
            pool = list(range(25))
            bombs = []
            for _ in range(mines_cnt):
                j = secrets.randbelow(len(pool))
                bombs.append(pool.pop(j))
            state = {"mines": sorted(bombs), "minesCount": mines_cnt, "revealed": [], "edge": float(g["house_edge_pct"] or 9.0)}
            ts = now_ms()
            cur.execute(
                """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at)
                VALUES (%s,'mines',%s,1.0,0,'ACTIVE',%s,'Игра в процессе',%s) RETURNING id""",
                (uid, bet, json.dumps(state), ts),
            )
            rid = int(cur.fetchone()["id"])
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"roundId": rid, "minesCount": mines_cnt, "revealed": [], "currentMult": 1.0, "nextMult": _mines_mult(1, mines_cnt, state["edge"]), "user": serialize_user(cur, cur.fetchone())})


async def api_game_mines_reveal(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    cell = int(b.get("cell") or -1)
    if cell < 0 or cell >= 25:
        return _json_err("Неверная клетка")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='mines' FOR UPDATE", (rid, uid))
            r = cur.fetchone()
            if not r or r["status"] != "ACTIVE":
                return _json_err("Раунд завершён")
            st = safe_json_loads(r["state_json"], {})
            bombs = st.get("mines") or []
            rev = st.get("revealed") or []
            if cell in rev:
                return _json_err("Клетка уже открыта")
            if cell in bombs:
                ts = now_ms()
                cur.execute(
                    "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, result_summary=%s, finished_at=%s WHERE id=%s",
                    (f"Подрыв на мине (шаг {len(rev)+1})", ts, rid),
                )
                return _json_ok({"hitBomb": True, "cell": cell, "bombs": bombs, "revealed": rev, "multiplier": 0, "payout": 0})
            rev.append(cell)
            st["revealed"] = rev
            mult = _mines_mult(len(rev), int(st.get("minesCount") or len(bombs)), float(st.get("edge") or 9.0))
            next_m = _mines_mult(len(rev) + 1, int(st.get("minesCount") or len(bombs)), float(st.get("edge") or 9.0))
            auto_win = len(rev) >= (25 - len(bombs))
            payout = 0.0
            if auto_win:
                payout = round(float(r["bet_stars"]) * mult, 2)
                cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (payout, uid))
                apply_economy_outflow(cur, payout)
                cur.execute(
                    "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=%s, payout_stars=%s, state_json=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                    (mult, payout, json.dumps(st), f"Все {len(rev)} кристаллов открыты!", now_ms(), rid),
                )
            else:
                cur.execute("UPDATE carbonup_game_rounds SET multiplier=%s, state_json=%s WHERE id=%s", (mult, json.dumps(st), rid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({
                "hitBomb": False, "cell": cell, "revealed": rev, "currentMult": mult, "nextMult": next_m,
                "finished": auto_win, "bombs": bombs if auto_win else [], "payout": payout,
                "user": serialize_user(cur, cur.fetchone()),
            })


async def api_game_mines_cashout(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='mines' FOR UPDATE", (rid, uid))
            r = cur.fetchone()
            if not r or r["status"] != "ACTIVE":
                return _json_err("Раунд уже завершён")
            st = safe_json_loads(r["state_json"], {})
            rev = st.get("revealed") or []
            if not rev:
                return _json_err("Откройте хотя бы 1 клетку перед выводом")
            mult = float(r["multiplier"] or 1.0)
            payout = round(float(r["bet_stars"]) * mult, 2)
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (payout, uid))
            apply_economy_outflow(cur, payout)
            cur.execute(
                "UPDATE carbonup_game_rounds SET status='FINISHED', payout_stars=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                (payout, f"Мины: забрано x{mult} ({len(rev)} кл.)", now_ms(), rid),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"multiplier": mult, "payout": payout, "bombs": st.get("mines") or [], "user": serialize_user(cur, cur.fetchone())})


async def api_game_crash_start(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            try:
                g, bet = _check_game_bet(cur, u, "crash", float(b.get("bet") or 0))
            except ValueError as e:
                return _json_err(str(e))
            edge = max(2.0, min(30.0, float(g["house_edge_pct"] or 8.0)))
            u_rand = (secrets.randbelow(999_999) + 1) / 1_000_000.0
            raw_pt = (1.0 - edge / 100.0) / max(0.03, u_rand)
            crash_pt = round(max(1.02, min(25.0, _cap_game_multiplier(cur, g, bet, raw_pt))), 2)
            if secrets.randbelow(100) < int(round(edge)):
                crash_pt = round(1.01 + secrets.randbelow(12) / 100.0, 2)
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance-%s WHERE rec_uid=%s", (bet, uid))
            apply_economy_inflow(cur, bet)
            ts = now_ms()
            state = {"crashAt": crash_pt, "startedAt": ts}
            cur.execute(
                """INSERT INTO carbonup_game_rounds (user_id, game_key, bet_stars, multiplier, payout_stars, status, state_json, result_summary, created_at)
                VALUES (%s,'crash',%s,1.0,0,'ACTIVE',%s,'Полёт...',%s) RETURNING id""",
                (uid, bet, json.dumps(state), ts),
            )
            rid = int(cur.fetchone()["id"])
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"roundId": rid, "startedAt": ts, "user": serialize_user(cur, cur.fetchone())})


def _crash_x_at_elapsed(elapsed_ms: int) -> float:
    return round(math.exp(0.000155 * max(0, elapsed_ms)), 2)


async def api_game_crash_check(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='crash' FOR UPDATE", (rid, uid))
            r = cur.fetchone()
            if not r:
                return _json_err("Раунд не найден", 404)
            st = safe_json_loads(r["state_json"], {})
            crash_at = float(st.get("crashAt") or 1.5)
            started_at = int(st.get("startedAt") or r["created_at"])
            cur_x = _crash_x_at_elapsed(now_ms() - started_at)
            if r["status"] != "ACTIVE":
                return _json_ok({"finished": True, "crashed": float(r["multiplier"] or 0) == 0, "crashAt": crash_at, "payout": float(r["payout_stars"] or 0)})
            if cur_x >= crash_at:
                cur.execute(
                    "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, result_summary=%s, finished_at=%s WHERE id=%s",
                    (f"Краш на x{crash_at:.2f}", now_ms(), rid),
                )
                return _json_ok({"finished": True, "crashed": True, "crashAt": crash_at, "currentX": crash_at, "payout": 0})
            return _json_ok({"finished": False, "crashed": False, "currentX": cur_x})


async def api_game_crash_cashout(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    rid = int(b.get("roundId") or 0)
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            uid = int(u["rec_uid"])
            cur.execute("SELECT * FROM carbonup_game_rounds WHERE id=%s AND user_id=%s AND game_key='crash' FOR UPDATE", (rid, uid))
            r = cur.fetchone()
            if not r or r["status"] != "ACTIVE":
                return _json_err("Полёт уже завершён")
            st = safe_json_loads(r["state_json"], {})
            crash_at = float(st.get("crashAt") or 1.5)
            started_at = int(st.get("startedAt") or r["created_at"])
            server_x = _crash_x_at_elapsed(now_ms() - started_at)
            if server_x >= crash_at:
                cur.execute(
                    "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=0, payout_stars=0, result_summary=%s, finished_at=%s WHERE id=%s",
                    (f"Не успели! Краш на x{crash_at:.2f}", now_ms(), rid),
                )
                cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
                return _json_ok({"crashed": True, "crashAt": crash_at, "payout": 0, "user": serialize_user(cur, cur.fetchone())})
            claim_x = max(1.01, min(server_x, float(b.get("claimX") or server_x)))
            payout = round(float(r["bet_stars"]) * claim_x, 2)
            cur.execute("UPDATE carbonup_profiles SET stars_balance=stars_balance+%s WHERE rec_uid=%s", (payout, uid))
            apply_economy_outflow(cur, payout)
            cur.execute(
                "UPDATE carbonup_game_rounds SET status='FINISHED', multiplier=%s, payout_stars=%s, result_summary=%s, finished_at=%s WHERE id=%s",
                (claim_x, payout, f"Успешный выход на x{claim_x:.2f} (краш x{crash_at:.2f})", now_ms(), rid),
            )
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            return _json_ok({"crashed": False, "multiplier": claim_x, "crashAt": crash_at, "payout": payout, "user": serialize_user(cur, cur.fetchone())})


# ---- Support & Notices ----
async def api_support_my(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_support_tickets WHERE user_id=%s ORDER BY updated_at DESC LIMIT 30", (u["rec_uid"],))
            tickets = [
                {
                    "id": t["id"], "ticketKind": t["ticket_kind"], "subject": t["subject"],
                    "messageText": t["message_text"], "status": t["status"], "replyText": t["reply_text"],
                    "adminName": "" if t["hide_admin_nick"] else t["admin_name"],
                    "createdAt": t["created_at"], "updatedAt": t["updated_at"],
                }
                for t in cur.fetchall()
            ]
            return _json_ok({"tickets": tickets})


async def api_support_create(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    subject = str(b.get("subject") or "Обращение в поддержку").strip()[:100]
    msg = str(b.get("message") or "").strip()[:2000]
    kind = str(b.get("ticketKind") or "SUPPORT").upper()
    if len(msg) < 3:
        return _json_err("Опишите вопрос подробнее")
    ts = now_ms()
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute(
                """INSERT INTO carbonup_support_tickets
                (user_id, ticket_kind, subject, message_text, status, created_at, updated_at)
                VALUES (%s,%s,%s,%s,'PENDING',%s,%s) RETURNING id""",
                (u["rec_uid"], kind, subject, msg, ts, ts),
            )
            return _json_ok({"ticketId": int(cur.fetchone()["id"])})


async def api_notices_my(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_user_notices WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (u["rec_uid"],))
            rows = [{"id": n["id"], "title": n["title"], "body": n["body"], "kind": n["kind"], "seen": bool(n["seen_flag"]), "createdAt": n["created_at"]} for n in cur.fetchall()]
            return _json_ok({"notices": rows})


async def api_notices_mark_seen(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("UPDATE carbonup_user_notices SET seen_flag=TRUE WHERE user_id=%s", (u["rec_uid"],))
            return _json_ok({"ok": True})


# ---- In-App Mini-Admin Handlers ----
async def api_ma_users(request: web.Request) -> web.Response:
    q = str(request.query.get("q") or "").strip().lower()
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageUsers")
            if q:
                cur.execute(
                    """SELECT * FROM carbonup_profiles
                    WHERE LOWER(entry_tag) LIKE %s OR LOWER(title_first) LIKE %s OR CAST(rec_uid AS TEXT)=%s OR UPPER(guard_code)=%s
                    ORDER BY rec_uid DESC LIMIT 60""",
                    (f"%{q}%", f"%{q}%", q, q.upper()),
                )
            else:
                cur.execute("SELECT * FROM carbonup_profiles ORDER BY online_flag DESC, last_seen_at DESC, rec_uid DESC LIMIT 80")
            return _json_ok({"users": [serialize_user(cur, r) for r in cur.fetchall()]})


async def api_ma_user_audit(request: web.Request) -> web.Response:
    target_uid = int(request.match_info.get("uid", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageUsers")
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
            tu = cur.fetchone()
            if not tu:
                return _json_err("Пользователь не найден", 404)
            cur.execute("SELECT * FROM carbonup_user_inventory WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
            inv = [{"id": r["id"], "title": r["title"], "prizeType": r["prize_type"], "starsValue": float(r["stars_value"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_game_rounds WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
            games = [{"id": r["id"], "gameKey": r["game_key"], "bet": float(r["bet_stars"]), "multiplier": float(r["multiplier"]), "payout": float(r["payout_stars"]), "summary": r["result_summary"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_withdrawals WHERE user_id=%s ORDER BY created_at DESC LIMIT 40", (target_uid,))
            wds = [{"id": r["id"], "kind": r["kind"], "giftTitle": r["gift_title"], "starsAmount": float(r["stars_amount"]), "targetAddress": r["target_address"], "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_user_warnings WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (target_uid,))
            warns = [{"id": r["id"], "reason": r["reason"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_profile_changes WHERE user_id=%s ORDER BY changed_at DESC LIMIT 25", (target_uid,))
            changes = [{"field": r["field_name"], "oldVal": r["old_val"], "newVal": r["new_val"], "changedAt": r["changed_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_stars_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 25", (target_uid,))
            stars_ords = [{"payCode": r["pay_code"], "itemKind": r["item_kind"], "starsAmount": r["stars_amount"], "creditedStars": float(r["credited_stars"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            cur.execute("SELECT * FROM carbonup_crypto_orders WHERE user_id=%s ORDER BY created_at DESC LIMIT 25", (target_uid,))
            gram_ords = [{"id": r["id"], "itemKind": r["item_kind"], "gramAmount": float(r["gram_amount"]), "rubAmount": float(r["rub_amount"]), "creditedStars": float(r["credited_stars"]), "status": r["status"], "createdAt": r["created_at"]} for r in cur.fetchall()]
            return _json_ok({
                "user": serialize_user(cur, tu),
                "inventory": inv,
                "games": games,
                "withdrawals": wds,
                "warnings": warns,
                "changes": changes,
                "network": {
                    "deviceModel": tu.get("device_model") or "",
                    "deviceOs": tu.get("device_os") or "",
                    "lastWifi": tu.get("last_wifi_ssid") or "",
                    "wifiHistory": safe_json_loads(tu.get("wifi_history_json"), []),
                },
                "starsOrders": stars_ords,
                "gramOrders": gram_ords,
            })


async def api_ma_user_action(request: web.Request) -> web.Response:
    target_uid = int(request.match_info.get("uid", 0))
    b = safe_json_loads(await request.text(), {})
    action = str(b.get("action") or "")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
            tu = cur.fetchone()
            if not tu:
                return _json_err("Пользователь не найден", 404)
            is_adm = str(u.get("rank_badge") or "").upper() == "ADMIN"
            perms = parse_user_perms(u)

            if action == "stars":
                _require_admin_perm(u, "grantStars")
                delta = float(b.get("delta") or 0.0)
                if not is_adm and abs(delta) > float(perms.get("maxGrantStars") or 500):
                    return _json_err("Превышен лимит выдачи ⭐")
                cur.execute("UPDATE carbonup_profiles SET stars_balance=GREATEST(0, stars_balance+%s) WHERE rec_uid=%s", (delta, target_uid))
            elif action == "premium":
                _require_admin_perm(u, "grantPremium")
                days = int(b.get("days") or 0)
                if days == 0:
                    cur.execute("UPDATE carbonup_profiles SET vip_flag=FALSE, premium_until_ms=NULL WHERE rec_uid=%s", (target_uid,))
                else:
                    if not is_adm and (days < 0 or days > int(perms.get("maxGrantPremDays") or 30)):
                        return _json_err("Превышен лимит дней Premium")
                    grant_premium_days(cur, target_uid, days)
            elif action == "role":
                _require_admin_perm(u, "manageRoles")
                if not is_adm:
                    return _json_err("Назначать роли может только Администратор", 403)
                new_role = str(b.get("role") or "USER").upper()
                if new_role not in ("USER", "MODERATOR", "ADMIN"):
                    new_role = "USER"
                cur.execute("UPDATE carbonup_profiles SET rank_badge=%s WHERE rec_uid=%s", (new_role, target_uid))
            elif action == "perms":
                if not is_adm:
                    return _json_err("Только для Администратора", 403)
                p = b.get("permissions") if isinstance(b.get("permissions"), dict) else {}
                cur.execute("UPDATE carbonup_profiles SET perms_json=%s WHERE rec_uid=%s", (json.dumps(p), target_uid))
            elif action == "warn":
                _require_admin_perm(u, "warnUsers")
                reason = str(b.get("reason") or "Нарушение правил").strip()[:240]
                cur.execute("INSERT INTO carbonup_user_warnings (user_id, admin_id, reason, created_at) VALUES (%s,%s,%s,%s)", (target_uid, u["rec_uid"], reason, now_ms()))
                create_notice(cur, target_uid, "Предупреждение", reason, "WARN")
            elif action == "ban":
                _require_admin_perm(u, "banUsers")
                hours = int(b.get("hours") or 0)
                reason = str(b.get("reason") or "Блокировка").strip()[:240]
                if hours < 0:
                    cur.execute("UPDATE carbonup_profiles SET ban_flag=FALSE, ban_reason=NULL, ban_until_ms=NULL WHERE rec_uid=%s", (target_uid,))
                else:
                    until = None if hours == 0 else (now_ms() + hours * 3_600_000)
                    cur.execute("UPDATE carbonup_profiles SET ban_flag=TRUE, ban_reason=%s, ban_until_ms=%s WHERE rec_uid=%s", (reason, until, target_uid))
            cur.execute("SELECT * FROM carbonup_profiles WHERE rec_uid=%s", (target_uid,))
            return _json_ok({"user": serialize_user(cur, cur.fetchone())})


async def api_ma_case_save(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    cid = int(b.get("id") or 0)
    title = str(b.get("title") or "").strip()[:60]
    subtitle = str(b.get("subtitle") or "").strip()[:140]
    badge = str(b.get("badgeText") or "").strip()[:16]
    price = max(1.0, float(b.get("priceStars") or 25.0))
    accent = clean_hex(b.get("accentColor")) or "#22D3EE"
    img_url = str(b.get("imageUrl") or "").strip() or "/api/gift-art/case_neon_start"
    is_active = bool(b.get("isActive", True))
    sort_order = int(b.get("sortOrder") or 10)
    prizes = b.get("prizes") if isinstance(b.get("prizes"), list) else []
    if not title:
        return _json_err("Укажите название кейса")

    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageCases")
            if cid > 0:
                cur.execute(
                    """UPDATE carbonup_cases SET title=%s, subtitle=%s, badge_text=%s, price_stars=%s, accent_color=%s, image_url=%s, is_active=%s, sort_order=%s WHERE id=%s""",
                    (title, subtitle, badge, price, accent, img_url, is_active, sort_order, cid),
                )
                cur.execute("DELETE FROM carbonup_case_prizes WHERE case_id=%s", (cid,))
            else:
                cur.execute(
                    """INSERT INTO carbonup_cases (title, subtitle, badge_text, price_stars, accent_color, image_url, is_active, sort_order, created_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (title, subtitle, badge, price, accent, img_url, is_active, sort_order, now_ms()),
                )
                cid = int(cur.fetchone()["id"])
            for p in prizes:
                pt = str(p.get("prizeType") or "REGULAR_GIFT").upper()
                gslug = str(p.get("giftSlug") or "").strip()
                ptitle = str(p.get("title") or "Приз").strip()[:80]
                prarity = str(p.get("rarity") or "COMMON").upper()
                psval = max(0.0, float(p.get("starsValue") or 15.0))
                pprem = int(p.get("premDays") or 0)
                pw = max(1, int(p.get("weight") or 100))
                pimg = str(p.get("imageUrl") or "").strip() or (f"/api/gift-art/{gslug}" if gslug else "/api/gift-art/stars_pack")
                cur.execute(
                    """INSERT INTO carbonup_case_prizes (case_id, prize_type, gift_slug, title, rarity, stars_value, prem_days, weight, image_url)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (cid, pt, gslug, ptitle, prarity, psval, pprem, pw, pimg),
                )
            return _json_ok({"caseId": cid})


async def api_ma_case_delete(request: web.Request) -> web.Response:
    cid = int(request.match_info.get("case_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageCases")
            cur.execute("DELETE FROM carbonup_cases WHERE id=%s", (cid,))
            return _json_ok({"ok": True})


async def api_ma_game_update(request: web.Request) -> web.Response:
    gkey = str(request.match_info.get("game_key", "")).strip()
    b = safe_json_loads(await request.text(), {})
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageGames")
            st = str(b.get("statusTag") or "ENABLED").upper()
            if st not in ("ENABLED", "RESTRICTED", "HIDDEN"):
                st = "ENABLED"
            cur.execute(
                """UPDATE carbonup_games SET title=%s, subtitle=%s, status_tag=%s, min_bet=%s, max_bet=%s, house_edge_pct=%s, accent_color=%s, image_url=%s WHERE game_key=%s""",
                (
                    str(b.get("title") or gkey)[:50],
                    str(b.get("subtitle") or "")[:140],
                    st,
                    max(1.0, float(b.get("minBet") or 5.0)),
                    max(5.0, float(b.get("maxBet") or 5000.0)),
                    max(0.0, min(60.0, float(b.get("houseEdgePct") or 8.0))),
                    clean_hex(b.get("accentColor")) or "#22D3EE",
                    str(b.get("imageUrl") or "").strip() or f"/api/gift-art/game_{gkey}",
                    gkey,
                ),
            )
            return _json_ok({"ok": True})


async def api_ma_withdrawals_list(request: web.Request) -> web.Response:
    status_filter = str(request.query.get("status") or "PENDING").upper()
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageWithdrawals")
            if status_filter == "ALL":
                cur.execute(
                    """SELECT w.*, p.entry_tag, p.title_first, p.tg_user_id FROM carbonup_withdrawals w
                    LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id ORDER BY w.created_at DESC LIMIT 80"""
                )
            else:
                cur.execute(
                    """SELECT w.*, p.entry_tag, p.title_first, p.tg_user_id FROM carbonup_withdrawals w
                    LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id WHERE w.status=%s ORDER BY w.created_at ASC LIMIT 80""",
                    (status_filter,),
                )
            rows = [
                {
                    "id": int(r["id"]), "userId": int(r["user_id"]), "userLogin": r.get("entry_tag") or "",
                    "userName": r.get("title_first") or "", "kind": r["kind"],
                    "giftTitle": r["gift_title"], "starsAmount": float(r["stars_amount"]),
                    "rubEquiv": float(r["rub_equiv"]), "gramEquiv": float(r["gram_equiv"]),
                    "targetAddress": r["target_address"], "userNote": r["user_note"],
                    "status": r["status"], "adminNote": r["admin_note"],
                    "createdAt": r["created_at"], "processedAt": r["processed_at"],
                }
                for r in cur.fetchall()
            ]
            return _json_ok({"withdrawals": rows})


async def api_ma_withdrawal_resolve(request: web.Request) -> web.Response:
    wid = int(request.match_info.get("wid", 0))
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    admin_note = str(b.get("adminNote") or "").strip()[:240]
    if decision not in ("APPROVED", "REJECTED"):
        return _json_err("Неверное решение")
    tg_uid_notify = None
    tg_msg = ""
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageWithdrawals")
            cur.execute("SELECT * FROM carbonup_withdrawals WHERE id=%s FOR UPDATE", (wid,))
            w = cur.fetchone()
            if not w or w["status"] != "PENDING":
                return _json_err("Заявка уже обработана")
            uid = int(w["user_id"])
            ts = now_ms()
            cur.execute(
                "UPDATE carbonup_withdrawals SET status=%s, admin_id=%s, admin_note=%s, processed_at=%s WHERE id=%s",
                (decision, u["rec_uid"], admin_note, ts, wid),
            )
            if decision == "APPROVED":
                if w["inventory_id"]:
                    cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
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
                tg_uid_notify = int(pr["tg_user_id"])
    if tg_uid_notify:
        _tg_bg_notify_sync(tg_uid_notify, tg_msg)
    return _json_ok({"ok": True})


async def api_ma_economy_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageEconomy")
            updates = []
            vals = []
            mapping = {
                "houseEdgePct": ("house_edge_pct", 0.0, 60.0),
                "maxPayoutRatio": ("max_payout_ratio", 0.10, 0.95),
                "minReserveStars": ("min_reserve_stars", 0.0, 1_000_000.0),
                "luckyWinBoostPct": ("lucky_win_boost_pct", 0.0, 60.0),
                "starsPerRub": ("stars_per_rub", 0.1, 100.0),
                "starsPerXtr": ("stars_per_xtr", 0.1, 100.0),
                "gramRubRate": ("gram_rub_rate", 1.0, 100_000.0),
                "economyReserve": ("economy_reserve_stars", 0.0, 100_000_000.0),
            }
            for js_k, (col, lo, hi) in mapping.items():
                if js_k in b:
                    updates.append(f"{col}=%s")
                    vals.append(max(lo, min(hi, float(b[js_k]))))
            if updates:
                cur.execute(f"UPDATE carbonup_system_config SET {', '.join(updates)} WHERE cfg_uid=1", tuple(vals))
            return _json_ok({"settings": serialize_settings(get_sys_config(cur))})


async def api_ma_bg_create(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    title = str(b.get("title") or "Новый фон").strip()[:60]
    p_stars = max(1.0, float(b.get("priceStars") or 50.0))
    p_rub = max(1.0, float(b.get("priceRub") or 39.0))
    img_url = str(b.get("imageUrl") or "").strip()
    accent = clean_hex(b.get("previewAccent")) or "#22D3EE"
    if not img_url:
        return _json_err("Загрузите изображение или вставьте URL")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageShop")
            cur.execute(
                "INSERT INTO carbonup_shop_backgrounds (title, price_stars, price_rub, image_url, preview_accent, created_at) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                (title, p_stars, p_rub, img_url, accent, now_ms()),
            )
            return _json_ok({"id": int(cur.fetchone()["id"])})


async def api_ma_bg_delete(request: web.Request) -> web.Response:
    bg_id = int(request.match_info.get("bg_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageShop")
            cur.execute("UPDATE carbonup_profiles SET active_bg_id=NULL WHERE active_bg_id=%s", (bg_id,))
            cur.execute("DELETE FROM carbonup_shop_backgrounds WHERE id=%s", (bg_id,))
            return _json_ok({"ok": True})


async def api_ma_support_list(request: web.Request) -> web.Response:
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageSupport")
            cur.execute(
                """SELECT t.*, p.entry_tag, p.title_first FROM carbonup_support_tickets t
                LEFT JOIN carbonup_profiles p ON p.rec_uid=t.user_id ORDER BY t.updated_at DESC LIMIT 80"""
            )
            rows = [
                {
                    "id": t["id"], "userId": t["user_id"], "userLogin": t.get("entry_tag") or "",
                    "userName": t.get("title_first") or "", "ticketKind": t["ticket_kind"],
                    "subject": t["subject"], "messageText": t["message_text"], "status": t["status"],
                    "replyText": t["reply_text"], "adminName": t["admin_name"],
                    "hideAdminNick": bool(t["hide_admin_nick"]), "createdAt": t["created_at"], "updatedAt": t["updated_at"],
                }
                for t in cur.fetchall()
            ]
            return _json_ok({"tickets": rows})


async def api_ma_support_reply(request: web.Request) -> web.Response:
    tid = int(request.match_info.get("tid", 0))
    b = safe_json_loads(await request.text(), {})
    status = str(b.get("status") or "APPROVED").upper()
    reply_text = str(b.get("replyText") or "").strip()[:2000]
    hide_nick = bool(b.get("hideAdminNick"))
    if status not in ("PENDING", "IN_REVIEW", "APPROVED", "REJECTED", "TECH_SECTION"):
        status = "IN_REVIEW"
    tg_uid = None
    tg_msg = ""
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageSupport")
            cur.execute("SELECT * FROM carbonup_support_tickets WHERE id=%s", (tid,))
            t = cur.fetchone()
            if not t:
                return _json_err("Тикет не найден", 404)
            aname = (f"{u.get('title_first') or ''} {u.get('title_last') or ''}").strip() or u["entry_tag"]
            cur.execute(
                "UPDATE carbonup_support_tickets SET status=%s, reply_text=%s, admin_id=%s, admin_name=%s, hide_admin_nick=%s, updated_at=%s WHERE id=%s",
                (status, reply_text, u["rec_uid"], aname, hide_nick, now_ms(), tid),
            )
            uid = int(t["user_id"])
            cur.execute("SELECT tg_user_id, notify_support_tg, notify_support_app FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            pr = cur.fetchone()
            if pr and pr.get("notify_support_app", True):
                create_notice(cur, uid, f"Поддержка #{tid}: {status}", reply_text or f"Статус обращения обновлён: {status}", "INFO")
            if pr and pr.get("tg_user_id") and pr.get("notify_support_tg", True):
                tg_uid = int(pr["tg_user_id"])
                tg_msg = f"<b>Ответ поддержки #{tid} ({status})</b>\n{html_lib.escape(reply_text or 'Статус обращения обновлён.')}"
    if tg_uid:
        _tg_bg_notify_sync(tg_uid, tg_msg)
    return _json_ok({"ok": True})


async def api_ma_security_lookup(request: web.Request) -> web.Response:
    code = str(request.query.get("code") or "").strip().upper()
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageSecurity")
            cur.execute("SELECT * FROM carbonup_profiles WHERE UPPER(guard_code)=%s", (code,))
            return _json_ok({"users": [serialize_user(cur, r) for r in cur.fetchall()]})


async def api_ma_lip_accounts(request: web.Request) -> web.Response:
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


async def api_ma_settings_update(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            is_adm = str(u.get("rank_badge") or "").upper() == "ADMIN"
            if not is_adm:
                return _json_err("Только для Администратора", 403)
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
                "paymentSandbox": "payment_sandbox_flag",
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
                updates.append("stars_per_rub=%s"); vals.append(max(0.1, float(b["starsPerRub"])))
            if "starsPerXtr" in b:
                updates.append("stars_per_xtr=%s"); vals.append(max(0.1, float(b["starsPerXtr"])))
            if "gramRubRate" in b:
                updates.append("gram_rub_rate=%s"); vals.append(max(1.0, float(b["gramRubRate"])))
            if "tonWalletAddress" in b:
                updates.append("ton_wallet_addr=%s"); vals.append(str(b["tonWalletAddress"] or "").strip())
            if updates:
                cur.execute(f"UPDATE carbonup_system_config SET {', '.join(updates)} WHERE cfg_uid=1", tuple(vals))
            return _json_ok({"settings": serialize_settings(get_sys_config(cur))})


async def api_ma_reset_superadmin(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    uname = str(b.get("username") or "").strip()[:40]
    pw = str(b.get("password") or "").strip()
    if len(uname) < 3 or len(pw) < 4:
        return _json_err("Логин от 3 символов, пароль от 4 символов")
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
    if include_inactive:
        cur.execute("SELECT * FROM carbonup_ad_slots ORDER BY page_key ASC, slot_pos ASC, sort_order ASC, id ASC")
    else:
        cur.execute("SELECT * FROM carbonup_ad_slots WHERE is_active=TRUE ORDER BY sort_order ASC, id ASC")
    return [_serialize_ad_slot(r) for r in cur.fetchall()]


async def api_ads_list(request: web.Request) -> web.Response:
    inc_all = str(request.query.get("all") or "") in ("1", "true")
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            is_priv = str(u.get("rank_badge") or "").upper() == "ADMIN" or bool(parse_user_perms(u).get("manageAds"))
            return _json_ok({"ads": get_ad_slots(cur, include_inactive=(inc_all and is_priv))})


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
            return _json_ok({"ad": _serialize_ad_slot(row), "ads": get_ad_slots(cur, True)})


async def api_ma_ad_delete(request: web.Request) -> web.Response:
    aid = int(request.match_info.get("ad_id", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            u = _require_auth(request, cur)
            _require_admin_perm(u, "manageAds")
            cur.execute("DELETE FROM carbonup_ad_slots WHERE id=%s", (aid,))
            return _json_ok({"ok": True, "ads": get_ad_slots(cur, True)})


# ==============================================================================
# 9. /admin WEB CONSOLE APIs & HTML
# ==============================================================================
def get_web_admin(request: web.Request, cur) -> Optional[dict[str, Any]]:
    tok = request.cookies.get("carbonup_adm_tok", "").strip() or request.headers.get("X-Admin-Token", "").strip()
    if not tok:
        return None
    cur.execute("SELECT admin_id, expires_at FROM carbonup_bot_web_sessions WHERE token=%s", (tok,))
    s = cur.fetchone()
    if not s or int(s["expires_at"]) <= now_ms():
        return None
    cur.execute("SELECT * FROM carbonup_bot_web_admins WHERE id=%s", (s["admin_id"],))
    return cur.fetchone()


async def api_web_adm_login(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    uname = str(b.get("username") or "").strip()
    pw = str(b.get("password") or "")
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


async def api_web_adm_dashboard(request: web.Request) -> web.Response:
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
            cur.execute("SELECT w.*, p.entry_tag FROM carbonup_withdrawals w LEFT JOIN carbonup_profiles p ON p.rec_uid=w.user_id ORDER BY CASE WHEN w.status='PENDING' THEN 0 ELSE 1 END, w.created_at DESC LIMIT 30")
            wds = [{"id": w["id"], "login": w.get("entry_tag") or "", "kind": w["kind"], "giftTitle": w["gift_title"], "starsAmount": float(w["stars_amount"]), "targetAddress": w["target_address"], "status": w["status"], "createdAt": w["created_at"]} for w in cur.fetchall()]
            cur.execute("SELECT tg_user_id, username, first_name, linked_uid, last_seen_at FROM carbonup_bot_users ORDER BY last_seen_at DESC LIMIT 40")
            bu = cur.fetchall()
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


async def api_web_adm_wd_resolve(request: web.Request) -> web.Response:
    wid = int(request.match_info.get("wid", 0))
    b = safe_json_loads(await request.text(), {})
    decision = str(b.get("decision") or "APPROVED").upper()
    note = str(b.get("adminNote") or "").strip()[:240]
    tg_uid = None
    tg_msg = ""
    with db_conn() as conn:
        with conn.cursor() as cur:
            adm = get_web_admin(request, cur)
            if not adm:
                return _json_err("Не авторизован", 401)
            cur.execute("SELECT * FROM carbonup_withdrawals WHERE id=%s FOR UPDATE", (wid,))
            w = cur.fetchone()
            if not w or w["status"] != "PENDING":
                return _json_err("Заявка уже обработана")
            uid = int(w["user_id"])
            ts = now_ms()
            cur.execute("UPDATE carbonup_withdrawals SET status=%s, admin_note=%s, processed_at=%s WHERE id=%s", (decision, note, ts, wid))
            if decision == "APPROVED":
                if w["inventory_id"]:
                    cur.execute("UPDATE carbonup_user_inventory SET status='WITHDRAWN', updated_at=%s WHERE id=%s", (ts, w["inventory_id"]))
                apply_economy_outflow(cur, float(w["stars_amount"] or 0.0))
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
                tg_uid = int(pr["tg_user_id"])
    if tg_uid:
        _tg_bg_notify_sync(tg_uid, tg_msg)
    return _json_ok({"ok": True})


async def api_web_adm_broadcast(request: web.Request) -> web.Response:
    b = safe_json_loads(await request.text(), {})
    txt = str(b.get("text") or "").strip()
    if not txt:
        return _json_err("Введите текст рассылки")
    with db_conn() as conn:
        with conn.cursor() as cur:
            adm = get_web_admin(request, cur)
            if not adm:
                return _json_err("Не авторизован", 401)
            cur.execute("SELECT tg_user_id FROM carbonup_bot_users")
            targets = [int(r["tg_user_id"]) for r in cur.fetchall()]
    sent, fail = 0, 0
    for tid in targets:
        res = await tg_send_message(tid, txt)
        if res.get("ok"):
            sent += 1
        else:
            fail += 1
        await asyncio.sleep(0.04)
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO carbonup_bot_broadcasts (admin_username, text, sent_count, failed_count, created_at) VALUES (%s,%s,%s,%s,%s)",
                (adm["username"], txt[:2000], sent, fail, now_ms()),
            )
    return _json_ok({"sent": sent, "failed": fail})


ADMIN_PORTAL_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>CarbonUp — Админ-панель</title>
<style>
:root{--bg:#070A11;--card:#131B2E;--border:#2E3B59;--cyan:#22D3EE;--gold:#FFC107;--green:#00E676;--red:#EF4444;--txt:#F8FAFC;--muted:#94A3B8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:14px}
.wrap{max-width:1120px;margin:0 auto;padding:18px}
.card{background:var(--card);border:1px solid var(--border);border-radius:18px;padding:16px;margin-bottom:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.btn{padding:9px 15px;border-radius:12px;border:none;cursor:pointer;font-weight:700;font-size:13px}
.btn-cyan{background:linear-gradient(135deg,#22D3EE,#38BDF8);color:#04101B}
.btn-ok{background:#00E676;color:#04150A}.btn-no{background:#EF4444;color:#fff}
.inp{width:100%;padding:10px 12px;border-radius:12px;border:1px solid var(--border);background:#0D121F;color:var(--txt);margin-bottom:8px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid rgba(148,163,184,.16);text-align:left}
th{color:var(--cyan)}
.pill{display:inline-block;padding:2px 8px;border-radius:8px;font-size:11px;font-weight:800;background:rgba(34,211,238,.18);color:var(--cyan)}
</style>
</head>
<body>
<div class="wrap" id="admRoot"></div>
<script>
const root = document.getElementById('admRoot');
async function admApi(p, o={}){
  const r = await fetch(p, Object.assign({headers:{'Content-Type':'application/json'}, credentials:'include'}, o));
  const d = await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(d.error || ('HTTP '+r.status));
  return d;
}
function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')}
async function loadPortal(){
  try{
    const d = await admApi('/api/web-admin/dashboard');
    const k = d.kpis, s = d.settings;
    root.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
        <div><h2 style="margin:0">CarbonUp — Веб-консоль</h2><div style="color:var(--muted)">Оператор: ${esc(d.admin.username)} (${esc(d.admin.role)})</div></div>
        <button class="btn btn-cyan" onclick="loadPortal()">Обновить</button>
      </div>
      <div class="grid">
        <div class="card"><div style="color:var(--muted)">Игроков</div><div style="font-size:24px;font-weight:900">${k.usersCount}</div><div style="color:var(--gold)">Балансы: ${k.usersStarsSum} ⭐</div></div>
        <div class="card"><div style="color:var(--muted)">Резерв экономики</div><div style="font-size:24px;font-weight:900;color:var(--green)">${s.economyReserve} ⭐</div><div style="color:var(--muted)">Вход ${s.economyTotalIn} / Выход ${s.economyTotalOut}</div></div>
        <div class="card"><div style="color:var(--muted)">Кейсы / Игры</div><div style="font-size:24px;font-weight:900">${k.casesOpened} / ${k.gamesPlayed}</div><div style="color:var(--cyan)">Оборот игр: ${k.gamesVolume} ⭐</div></div>
        <div class="card"><div style="color:var(--muted)">Ожидают вывода</div><div style="font-size:24px;font-weight:900;color:var(--gold)">${k.pendingWithdrawals}</div><div style="color:var(--muted)">Оплат Stars: ${k.starsPaidCount} (${k.xtrTotal} XTR)</div></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0">Заявки на вывод (ручная модерация)</h3>
        <div style="overflow-x:auto">
        <table>
          <thead><tr><th>#</th><th>Игрок</th><th>Тип / Предмет</th><th>Сумма</th><th>Куда</th><th>Статус</th><th>Действия</th></tr></thead>
          <tbody>
            ${(d.withdrawals||[]).map(w=>`<tr>
              <td>#${w.id}</td>
              <td>@${esc(w.login)}</td>
              <td>${esc(w.giftTitle || w.kind)}</td>
              <td>${w.starsAmount} ⭐</td>
              <td><code>${esc(w.targetAddress)}</code></td>
              <td><span class="pill">${esc(w.status)}</span></td>
              <td>${w.status==='PENDING'?`<button class="btn btn-ok" onclick="resWd(${w.id},'APPROVED')">Одобрить</button> <button class="btn btn-no" onclick="resWd(${w.id},'REJECTED')">Отклонить</button>`:'—'}</td>
            </tr>`).join('')}
          </tbody>
        </table></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0">Рассылка в Telegram-бот</h3>
        <textarea id="bcTxt" class="inp" rows="3" placeholder="HTML-сообщение всем пользователям бота..."></textarea>
        <button class="btn btn-cyan" onclick="sendBc()">Отправить рассылку</button>
      </div>
    `;
  }catch(_){
    root.innerHTML = `<div class="card" style="max-width:400px;margin:60px auto">
      <h2 style="margin-top:0">Вход в CarbonUp /admin</h2>
      <input id="al" class="inp" placeholder="Логин" value="admin"/>
      <input id="ap" type="password" class="inp" placeholder="Пароль"/>
      <button class="btn btn-cyan" style="width:100%" onclick="doAdmLogin()">Войти</button>
      <div id="aerr" style="color:var(--red);margin-top:8px"></div>
    </div>`;
  }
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
# 10. MINI APP HTML / CSS / JS (CARBONUP — RUBUP STYLE)
# ==============================================================================
MINI_APP_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover"/>
<title>CarbonUp</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="https://unpkg.com/@tonconnect/ui@2.0.9/dist/tonconnect-ui.min.js" async></script>
<style>
:root{
  --void:#070A11; --obsidian:#0D121F; --navy:#131B2E; --card:#1A233A; --border:#2E3B59;
  --cyan:#22D3EE; --blue:#38BDF8; --indigo:#818CF8; --violet:#A78BFA; --pink:#F472B6;
  --emerald:#00E676; --orange:#FF7A45; --gold:#FFC107; --gold2:#FFD54F; --red:#EF4444;
  --txt:#F8FAFC; --txt2:#94A3B8; --txt3:#64748B;
  --radius:22px; --radius-sm:15px;
  --safe-b: env(safe-area-inset-bottom, 0px);
  --safe-t: env(safe-area-inset-top, 0px);
}
body.light-theme{
  --void:#F1F5F9; --obsidian:#FFFFFF; --navy:#E2E8F0; --card:#FFFFFF; --border:#CBD5E1;
  --txt:#0F172A; --txt2:#475569; --txt3:#64748B;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;min-width:0}
html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:var(--void);color:var(--txt);
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",Roboto,Inter,sans-serif;font-size:14px}
button,input,textarea,select{font:inherit;color:inherit}
button{cursor:pointer;border:none;background:none}
a{color:var(--cyan);text-decoration:none}

.aurora-bg{position:fixed;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(600px 420px at 12% 8%,rgba(34,211,238,.13),transparent 70%),
             radial-gradient(520px 380px at 90% 18%,rgba(129,140,248,.11),transparent 70%),
             radial-gradient(500px 420px at 50% 95%,rgba(0,230,118,.08),transparent 70%)}
body.light-theme .aurora-bg{opacity:.45}

#appRoot{position:relative;z-index:2;width:100%;height:100%;display:flex;flex-direction:column;overflow-x:hidden}
#tabStage{flex:1;display:flex;flex-direction:column;overflow:hidden;width:100%;max-width:100%}
.screen-scroll{flex:1;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch;width:100%;max-width:100%;
  padding:calc(12px + var(--safe-t)) 14px calc(108px + var(--safe-b)) 14px}
.screen-scroll.with-top-banner{padding-top:calc(104px + var(--safe-t))}
.tab-enter .screen-anim{animation:screenIn .22s cubic-bezier(.22,1,.36,1)}
@keyframes screenIn{from{opacity:0;transform:translateY(8px) scale(.99)}to{opacity:1;transform:none}}

/* Floating Top Greeting Banner (RubUp-style over all screens except Settings) */
.floating-user-banner{
  position:fixed;left:12px;right:12px;top:calc(8px + var(--safe-t));z-index:45;
  border-radius:22px;background:var(--card);border:1px solid var(--border);
  padding:11px 13px;overflow:hidden;
  box-shadow:0 12px 32px rgba(0,0,0,.46);
  transition:transform .36s cubic-bezier(.22,1,.36,1),opacity .26s ease;
}
body.glass-on .floating-user-banner{
  background:linear-gradient(155deg,rgba(26,35,58,.78),rgba(13,18,31,.88));
  backdrop-filter:blur(24px) saturate(175%);-webkit-backdrop-filter:blur(24px) saturate(175%);
  border:1px solid rgba(255,255,255,.2);
  box-shadow:0 14px 36px rgba(0,0,0,.52),inset 0 1px 0 rgba(255,255,255,.22);
}
body.light-theme.glass-on .floating-user-banner{background:rgba(255,255,255,.86);border:1px solid rgba(15,23,42,.12)}
.floating-user-banner.banner-hidden{transform:translateY(-145%);opacity:0;pointer-events:none}
.banner-stars-val{font-size:18px;font-weight:900;color:var(--gold2);letter-spacing:-.2px;display:inline-flex;align-items:center;gap:4px}

.gcard{position:relative;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);
  padding:14px;max-width:100%;transition:transform .18s cubic-bezier(.34,1.5,.64,1),border-color .2s,box-shadow .2s}
body.glass-on .gcard{background:linear-gradient(155deg,rgba(26,35,58,.72),rgba(13,18,31,.82));
  backdrop-filter:blur(22px) saturate(165%);-webkit-backdrop-filter:blur(22px) saturate(165%);
  border:1px solid rgba(255,255,255,.17);box-shadow:0 10px 28px rgba(0,0,0,.38),inset 0 1px 0 rgba(255,255,255,.2)}
body.light-theme.glass-on .gcard{background:rgba(255,255,255,.78);border:1px solid rgba(15,23,42,.1);
  box-shadow:0 8px 24px rgba(15,23,42,.08)}
.gcard.pressable:active{transform:scale(.972)}

.h1{font-size:21px;font-weight:800;letter-spacing:-.3px}
.h2{font-size:17px;font-weight:700}
.muted{color:var(--txt2);font-size:12px}
.row{display:flex;align-items:center;gap:8px;min-width:0}
.between{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}
.col{display:flex;flex-direction:column;gap:8px;min-width:0}
.wrap{display:flex;flex-wrap:wrap;gap:6px;min-width:0}

.icon-circle{width:40px;height:40px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;
  background:rgba(255,255,255,.07);border:1px solid var(--border);transition:transform .16s,border-color .2s;position:relative}
.icon-circle:active{transform:scale(.91)}
.icon-badge-dot{position:absolute;top:-2px;right:-2px;min-width:17px;height:17px;padding:0 4px;border-radius:9px;
  background:var(--gold);color:#110D00;font-size:10px;font-weight:900;display:flex;align-items:center;justify-content:center;
  border:2px solid var(--void)}

.btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:0 15px;
  border-radius:15px;font-weight:700;font-size:13.5px;transition:transform .16s cubic-bezier(.34,1.5,.64,1),opacity .15s;max-width:100%}
.btn:active{transform:scale(.94)}
.btn:disabled{opacity:.45;pointer-events:none}
.btn-cyan{background:linear-gradient(135deg,#22D3EE,#38BDF8);color:#04101B;box-shadow:0 6px 18px rgba(34,211,238,.28)}
.btn-gold{background:linear-gradient(135deg,#FFC107,#FF8F00);color:#110D00;box-shadow:0 6px 18px rgba(255,193,7,.26)}
.btn-emerald{background:linear-gradient(135deg,#00E676,#10B981);color:#03150B}
.btn-danger{background:rgba(239,68,68,.18);border:1px solid rgba(239,68,68,.48);color:#FCA5A5}
.btn-ghost{background:rgba(255,255,255,.06);border:1px solid var(--border);color:var(--txt)}
.btn-sm{min-height:34px;padding:0 11px;border-radius:11px;font-size:12px}

.inp, .sel, .txtarea{width:100%;max-width:100%;background:var(--obsidian);border:1px solid var(--border);border-radius:14px;
  padding:11px 13px;outline:none;color:var(--txt);transition:border-color .2s}
.inp:focus, .sel:focus, .txtarea:focus{border-color:var(--cyan)}
.chip{display:inline-flex;align-items:center;gap:5px;padding:7px 12px;border-radius:999px;font-size:12px;font-weight:600;
  background:rgba(255,255,255,.06);border:1px solid var(--border);color:var(--txt2);white-space:nowrap;transition:all .18s;flex-shrink:0}
.chip.active{background:rgba(34,211,238,.18);border-color:var(--cyan);color:var(--cyan)}
.badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:8px;font-size:10.5px;font-weight:800;white-space:nowrap}
.b-admin{background:rgba(239,68,68,.24);color:#FCA5A5;border:1px solid rgba(239,68,68,.55)}
.b-mod{background:rgba(0,230,118,.22);color:#6EE7B7;border:1px solid rgba(0,230,118,.52)}
.b-prem{background:rgba(255,193,7,.18);color:#FFD54F;border:1px solid rgba(255,193,7,.45)}
.b-gold{background:rgba(255,193,7,.2);color:var(--gold)}

.seg-box{position:relative;display:flex;background:var(--obsidian);padding:4px;border-radius:16px;border:1px solid var(--border)}
.seg-thumb{position:absolute;top:4px;bottom:4px;left:4px;border-radius:12px;background:rgba(34,211,238,.18);
  border:1px solid rgba(34,211,238,.5);transition:transform .28s cubic-bezier(.34,1.35,.64,1);pointer-events:none}
.seg-btn{position:relative;z-index:1;flex:1;min-height:34px;border-radius:12px;font-size:12.5px;font-weight:700;color:var(--txt2);
  display:flex;align-items:center;justify-content:center;gap:5px}
.seg-btn.active{color:var(--cyan)}

.bottom-bar-wrap{position:fixed;left:12px;right:12px;bottom:calc(10px + var(--safe-b));z-index:40;pointer-events:none}
.bottom-bar{pointer-events:auto;position:relative;display:flex;align-items:center;height:62px;padding:5px;
  border-radius:30px;background:rgba(13,18,31,.94);border:1px solid var(--border);box-shadow:0 12px 34px rgba(0,0,0,.55)}
body.glass-on .bottom-bar{background:linear-gradient(180deg,rgba(26,35,58,.78),rgba(10,14,26,.86));
  backdrop-filter:blur(26px) saturate(185%);-webkit-backdrop-filter:blur(26px) saturate(185%);
  border:1px solid rgba(255,255,255,.22)}
body.light-theme .bottom-bar{background:rgba(255,255,255,.92);border-color:#CBD5E1}
.nav-pill{position:absolute;top:5px;bottom:5px;left:5px;border-radius:25px;
  background:linear-gradient(135deg,rgba(34,211,238,.28),rgba(56,189,248,.18));
  border:1px solid rgba(34,211,238,.55);box-shadow:0 0 18px rgba(34,211,238,.22);
  transition:transform .38s cubic-bezier(.34,1.38,.64,1),width .28s ease;pointer-events:none;z-index:0}
.nav-item{position:relative;z-index:1;flex:1;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;
  color:var(--txt2);font-size:10.5px;font-weight:700}
.nav-item.active{color:var(--cyan)}
.nav-item svg{width:21px;height:21px}

.av-wrap{position:relative;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0}
.av-circle{border-radius:50%;overflow:hidden;display:flex;align-items:center;justify-content:center;font-weight:800;color:#fff;
  background:linear-gradient(135deg,#0891B2,#2563EB);border:2px solid rgba(34,211,238,.55);object-fit:cover}
.av-ring{position:absolute;inset:-4px;border-radius:50%;pointer-events:none;border:2px dashed transparent}
.av-ring.gold{border-color:#FACC15;animation:spinSlow 9s linear infinite}
.av-ring.blue{border-color:#38BDF8;animation:spinSlow 7s linear infinite}
.av-ring.pink{border-color:#F472B6;animation:spinSlow 6s linear infinite}
.av-ring.emerald{border-color:#00E676;animation:spinSlow 5s linear infinite}
.av-ring.cosmic{border-color:#A78BFA;box-shadow:0 0 12px rgba(167,139,250,.55);animation:spinSlow 4s linear infinite}
.av-streak-badge{position:absolute;bottom:-3px;right:-4px;padding:1px 5px;border-radius:9px;font-size:9.5px;font-weight:900;
  background:#070A11;border:1.5px solid #FACC15;color:#FACC15}
.online-dot{position:absolute;bottom:1px;right:1px;width:11px;height:11px;border-radius:50%;background:#00E676;border:2px solid var(--void)}
@keyframes spinSlow{to{transform:rotate(360deg)}}

.daily-bubble-btn{display:inline-flex;align-items:center;gap:5px;padding:7px 12px;border-radius:999px;font-size:12px;font-weight:800;
  background:linear-gradient(135deg,rgba(255,193,7,.26),rgba(34,211,238,.22));border:1px solid rgba(255,213,79,.65);color:#FFD54F;
  animation:bubblePulse 2s ease-in-out infinite}
@keyframes bubblePulse{0%,100%{transform:scale(1);box-shadow:0 0 0 0 rgba(255,193,7,.45)}50%{transform:scale(1.05);box-shadow:0 0 18px 2px rgba(255,193,7,.35)}}
.droplet{position:fixed;width:8px;height:8px;border-radius:50%;pointer-events:none;z-index:240;animation:dropFly .72s cubic-bezier(.16,1,.3,1) forwards}
@keyframes dropFly{0%{transform:translate(0,0) scale(1);opacity:1}100%{transform:translate(var(--dx),var(--dy)) scale(0);opacity:0}}
.float-plus{position:fixed;font-weight:900;font-size:16px;color:#FFD54F;pointer-events:none;z-index:241;text-shadow:0 2px 10px rgba(0,0,0,.75);animation:floatUp .88s ease-out forwards}
@keyframes floatUp{0%{transform:translateY(0) scale(.85);opacity:1}100%{transform:translateY(-48px) scale(1.18);opacity:0}}

.modal-backdrop{position:fixed;inset:0;z-index:90;background:rgba(3,6,14,.74);display:flex;align-items:flex-end;justify-content:center;animation:fadeIn .2s ease forwards}
.modal-backdrop.closing{animation:fadeOut .18s ease forwards;pointer-events:none}
body.glass-on .modal-backdrop{backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
.modal-sheet{width:100%;max-width:640px;max-height:92vh;background:var(--obsidian);border:1px solid var(--border);
  border-radius:26px 26px 0 0;display:flex;flex-direction:column;overflow:hidden;
  padding-bottom:calc(12px + var(--safe-b));box-shadow:0 -12px 44px rgba(0,0,0,.6);animation:sheetUp .26s cubic-bezier(.22,1,.36,1) forwards}
.modal-dialog{margin:auto;width:calc(100% - 28px);max-width:520px;max-height:88vh;background:var(--obsidian);border:1px solid var(--border);
  border-radius:24px;display:flex;flex-direction:column;overflow:hidden;animation:popIn .24s cubic-bezier(.34,1.3,.64,1) forwards}
.modal-hdr{padding:14px 16px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:8px;flex-shrink:0}
.modal-body{padding:14px 16px;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch;flex:1}
.sheet-handle{width:38px;height:4px;border-radius:2px;background:rgba(148,163,184,.45);margin:8px auto 0;flex-shrink:0}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
@keyframes fadeOut{from{opacity:1}to{opacity:0}}
@keyframes sheetUp{from{transform:translateY(48px);opacity:.4}to{transform:translateY(0);opacity:1}}
@keyframes popIn{from{transform:scale(.9);opacity:0}to{transform:scale(1);opacity:1}}

.admin-subscreen{display:flex;flex-direction:column;flex:1;min-height:0;border-radius:26px 26px 0 0;background:var(--obsidian);border-top:1px solid var(--border);overflow:hidden}
.support-fs{position:fixed;inset:0;z-index:115;display:flex;flex-direction:column;padding-top:var(--safe-t);padding-bottom:var(--safe-b);overflow:hidden;color:#F8FAFC;animation:sheetUp .22s cubic-bezier(.22,1,.36,1)}
.support-aurora{display:none;position:absolute;inset:0;pointer-events:none;z-index:0;overflow:hidden}
body.glass-on .support-aurora{display:block}
.support-aurora .sup-orb{position:absolute;border-radius:50%;filter:blur(48px);opacity:.56}
.support-aurora .sup-orb.o1{width:76vw;height:76vw;max-width:420px;max-height:420px;left:-14vw;top:-8vh;background:radial-gradient(circle,var(--st-c1),transparent 70%)}
.support-aurora .sup-orb.o2{width:82vw;height:82vw;max-width:460px;max-height:460px;right:-16vw;bottom:-10vh;background:radial-gradient(circle,var(--st-c2),transparent 70%)}
.support-fs > :not(.support-aurora){position:relative;z-index:1}

.tg-sw{position:relative;display:inline-flex;align-items:center;width:52px;height:30px;flex-shrink:0;cursor:pointer}
.tg-sw input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer;z-index:2}
.tg-sw-track{position:relative;width:52px;height:30px;border-radius:999px;background:rgba(148,163,184,.24);border:1px solid var(--border)}
.tg-sw-knob{position:absolute;top:3px;left:3px;width:22px;height:22px;border-radius:50%;background:#FFFFFF;transition:transform .24s cubic-bezier(.34,1.5,.64,1)}
.tg-sw input:checked + .tg-sw-track{background:linear-gradient(135deg,#22D3EE,#38BDF8);border-color:rgba(34,211,238,.82)}
.tg-sw input:checked + .tg-sw-track .tg-sw-knob{transform:translateX(22px);background:#04101B}
body.floating-on .tg-sw-knob,body.floating-on .seg-thumb,body.floating-on .nav-pill{box-shadow:0 4px 16px rgba(34,211,238,.42)}

.ios-file-btn{position:relative;overflow:hidden;display:inline-flex;align-items:center;justify-content:center;cursor:pointer}
.ios-file-inp{position:absolute;inset:0;width:100%;height:100%;opacity:0.001;font-size:16px;margin:0;padding:0;cursor:pointer;z-index:2}
.ic-svg{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;flex-shrink:0;line-height:0}
.ic-svg svg{display:block;width:100%;height:100%}

.menu-pop{position:absolute;right:14px;bottom:52px;z-index:75;min-width:240px;border-radius:18px;background:var(--obsidian);border:1px solid var(--border);box-shadow:0 16px 40px rgba(0,0,0,.65);padding:6px}
.menu-item{width:100%;display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:12px;text-align:left;font-size:13px;font-weight:600}
.menu-item:active{background:rgba(34,211,238,.12);color:var(--cyan)}

#toastBox{position:fixed;top:calc(14px + var(--safe-t));left:50%;transform:translateX(-50%);z-index:250;display:flex;flex-direction:column;gap:6px;pointer-events:none;width:calc(100% - 32px);max-width:420px}
.toast{padding:11px 14px;border-radius:15px;background:#0F172A;border:1px solid var(--cyan);color:#F8FAFC;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:8px;text-align:center}
.toast.err{border-color:var(--red);color:#FCA5A5}
.toast.gold{border-color:var(--gold);color:#FFD54F}

.vortex-overlay{position:fixed;inset:0;z-index:220;background:radial-gradient(circle at center,rgba(0,230,118,.24),rgba(4,9,18,.96));display:flex;flex-direction:column;align-items:center;justify-content:center;padding:24px;text-align:center}
.vortex-canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.vortex-inner{position:relative;z-index:2;display:flex;flex-direction:column;align-items:center;max-width:360px}
#seasonCanvas{position:fixed;inset:0;pointer-events:none;z-index:60}
.spring-grass{position:fixed;left:0;right:0;bottom:0;height:28px;pointer-events:none;z-index:59;opacity:.52}
.summer-waves{position:fixed;left:0;right:0;bottom:0;height:36px;pointer-events:none;z-index:59;opacity:.45}

/* Cases Grid & Synchronized Roulette Reels */
.cases-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.case-card{display:flex;flex-direction:column;gap:8px;padding:11px;border-radius:20px;background:var(--card);border:1px solid var(--border);position:relative;overflow:hidden;cursor:pointer}
body.glass-on .case-card{background:linear-gradient(155deg,rgba(26,35,58,.72),rgba(13,18,31,.82));backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-color:rgba(255,255,255,.16)}
.case-art{width:100%;height:104px;object-fit:cover;border-radius:14px;background:#080D19}
.roulette-reel{position:relative;height:86px;overflow:hidden;border-radius:16px;background:var(--obsidian);border:1px solid var(--border)}
.roulette-reel::after{content:"";position:absolute;top:0;bottom:0;left:50%;width:2px;background:var(--cyan);box-shadow:0 0 12px var(--cyan);transform:translateX(-50%);z-index:4}
.roulette-track{display:flex;align-items:center;height:100%;gap:6px;will-change:transform}
.reel-item{width:76px;height:74px;flex-shrink:0;border-radius:12px;background:var(--card);border:1px solid var(--border);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:4px;text-align:center}
.reel-item img{width:42px;height:42px;border-radius:9px;object-fit:cover}

/* Mines 5x5 grid */
.mines-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;width:100%;max-width:340px;margin:0 auto}
.mine-cell{aspect-ratio:1/1;border-radius:12px;background:var(--navy);border:1px solid var(--border);display:flex;align-items:center;justify-content:center;font-weight:900;transition:transform .14s,background .2s}
.mine-cell:active{transform:scale(.92)}
.mine-cell.safe{background:rgba(0,230,118,.18);border-color:#00E676}
.mine-cell.bomb{background:rgba(239,68,68,.24);border-color:#EF4444}

.rar-COMMON{border-color:#64748B!important}
.rar-UNCOMMON{border-color:#38BDF8!important}
.rar-RARE{border-color:#818CF8!important}
.rar-EPIC{border-color:#F472B6!important}
.rar-LEGENDARY{border-color:#FFC107!important}
.rar-MYTHIC{border-color:#00E676!important;box-shadow:0 0 16px rgba(0,230,118,.28)}
.crop-stage{position:relative;width:100%;overflow:hidden;border-radius:18px;border:2px solid var(--cyan);background:#050811;touch-action:none}
.sec-box-inp{width:44px;height:48px;text-align:center;border-radius:14px;border:1.5px solid var(--border);background:var(--obsidian);font-size:19px;font-weight:900;color:var(--cyan);font-family:monospace;text-transform:uppercase;outline:none}
.digit-boxes{display:flex;gap:6px;justify-content:center;width:100%}
.digit-box{flex:1;max-width:44px;height:46px;border-radius:14px;border:1.5px solid var(--border);background:var(--navy);display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:900;color:var(--cyan);font-family:monospace}

/* Adaptive Visual Ad Slots & Layout Edit Mode */
.layout-edit-fab{position:fixed;right:14px;bottom:calc(82px + var(--safe-b));z-index:46;display:inline-flex;align-items:center;gap:6px;
  padding:8px 13px;border-radius:999px;font-size:12px;font-weight:800;border:1px solid rgba(34,211,238,.55);
  background:rgba(13,18,31,.92);color:var(--cyan);box-shadow:0 8px 24px rgba(0,0,0,.48);
  transition:transform .2s,background .2s,bottom .25s}
.layout-edit-fab:active{transform:scale(.94)}
.layout-edit-fab.editing{background:linear-gradient(135deg,#22D3EE,#38BDF8);color:#04101B;border-color:#fff}
.layout-edit-fab.no-nav{bottom:calc(16px + var(--safe-b))}
.ad-edit-banner{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-radius:16px;
  background:linear-gradient(135deg,rgba(34,211,238,.18),rgba(129,140,248,.16));border:1.5px dashed var(--cyan)}
.ad-zone-wrap{display:flex;flex-wrap:wrap;align-items:stretch;width:100%;max-width:100%}
.ad-split-wrap{display:flex;flex-wrap:wrap;align-items:stretch;width:100%;max-width:100%}
.ad-split-main{flex:1 1 200px;min-width:0;display:flex;flex-direction:column}
.ad-slot-card{position:relative;overflow:hidden;max-width:100%;display:flex;flex-direction:column;justify-content:center;
  transition:transform .18s,box-shadow .2s,opacity .2s;cursor:pointer}
.ad-slot-card:active{transform:scale(.985)}
.ad-slot-card.is-inactive{opacity:.52!important;filter:grayscale(.45)}
.ad-drop-zone{width:100%;min-height:48px;padding:10px 12px;border-radius:16px;border:1.5px dashed rgba(34,211,238,.6);
  background:rgba(34,211,238,.07);color:var(--cyan);display:flex;align-items:center;justify-content:center;gap:7px;
  font-size:12px;font-weight:700;text-align:center;transition:background .18s,transform .15s}
.ad-drop-zone:active{transform:scale(.98);background:rgba(34,211,238,.16)}
.ad-edit-bar{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:5px;margin-top:8px;padding-top:7px;
  border-top:1px dashed rgba(255,255,255,.22);position:relative;z-index:3}
.ad-pill-tag{display:inline-flex;align-items:center;gap:4px;padding:2px 7px;border-radius:999px;font-size:10px;font-weight:800;
  background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.2)}
.ad-studio-preview{padding:10px;border-radius:18px;background:repeating-linear-gradient(45deg,rgba(255,255,255,.03) 0 10px,transparent 10px 20px);
  border:1px solid var(--border)}
</style>
</head>
<body class="glass-on">
<div class="aurora-bg"></div>
<canvas id="seasonCanvas"></canvas>
<div id="seasonBottom"></div>
<div id="toastBox"></div>
<div id="appRoot"></div>
<div id="modalRoot"></div>
<div id="overlayRoot"></div>

<script>
const S = {
  token: localStorage.getItem('carbonup_ma_token') || '',
  user: null,
  settings: {},
  tab: 'cases', // cases | games | admin | settings
  cases: [],
  activeCaseId: 0,
  caseQty: 1,
  caseOpening: false,
  caseSpinResult: null,
  inventory: [],
  withdrawals: [],
  games: [],
  gameHistory: [],
  activeGameKey: '',
  minesRound: null,
  crashRound: null,
  crashTimer: 0,
  settingsTab: 'bgs', // bgs | appearance | shop
  shopBgs: [],
  referrals: null,
  starsOrders: [],
  supportTickets: [],
  noticesCache: [],
  unseenNoticeCount: 0,
  adminSection: 'menu',
  adminUsers: [],
  adminSelectedUser: null,
  adminAuditTab: 'info',
  adminAuditData: null,
  adminWithdrawals: [],
  adminSupport: [],
  secBoxes: ['', '', '', '', ''],
  editDropdownOpen: false,
  localGlassOn: localStorage.getItem('carbonup_glass') !== '0',
  localTheme: localStorage.getItem('carbonup_theme') || 'dark',
  localFloatingControls: localStorage.getItem('carbonup_floating') === '1',
  localSeasons: JSON.parse(localStorage.getItem('carbonup_seasons') || '{"snow":true,"halloween":true,"summer":true,"spring":true,"autumn":true}'),
  _pickingFileUntil: 0,
  _activeDragCount: 0,
  _hideSupportNick: false,
  _animateTab: false,
  ads: [],
  layoutEditMode: false,
  _pendingSupportPrefill: null,
  activePollTimer: null,
};

const NICK_SWATCHES = [
  ['','Обычный'],['#22D3EE','Неон голубой'],['#FACC15','Золото'],['#34D399','Изумруд'],
  ['#F472B6','Розовый'],['#A78BFA','Фиолетовый'],['#FB923C','Оранжевый'],['#F87171','Алый']
];
const BG_SLOTS = [
  { key:'SETTINGS_CARD', title:'Карточка профиля', desc:'Профиль в Настройках', ratio:1.6 },
  { key:'GREETING_BANNER', title:'Плавающее приветствие', desc:'Верхний баннер «Привет, ...»', ratio:3.4 },
  { key:'PROFILE_PREVIEW', title:'Превью профиля', desc:'Карточка просмотра аккаунта', ratio:1.35 },
  { key:'CASES_HEADER', title:'Шапка Кейсов', desc:'Верхний блок раздела Кейсы', ratio:3.2 },
];
const RARITY_RU = { COMMON:'Обычный', UNCOMMON:'Необычный', RARE:'Редкий', EPIC:'Эпический', LEGENDARY:'Легендарный', MYTHIC:'Мифический' };
const GIFT_PRESETS = __GIFT_PRESETS_JSON__;

const tgApp = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
if (tgApp) {
  try { tgApp.ready(); tgApp.expand(); tgApp.setHeaderColor('#070A11'); tgApp.setBackgroundColor('#070A11'); } catch(e) {}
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
  };
  return `<span class="ic-svg" style="width:${s}px;height:${s}px${col?`;color:${col}`:''}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${P[name]||P.sparkles}</svg></span>`;
}
function heroArt(name){
  const H = {
    logo: `<svg width="48" height="48" viewBox="0 0 48 48" fill="none"><defs><linearGradient id="hgLogo" x1="0" y1="0" x2="48" y2="48"><stop stop-color="#22D3EE"/><stop offset="1" stop-color="#6366F1"/></linearGradient></defs><rect width="48" height="48" rx="16" fill="url(#hgLogo)"/><polygon points="24,10 28,19 38,20 30,27 32,37 24,32 16,37 18,27 10,20 20,19" fill="#04101B"/></svg>`,
    paid: `<svg width="92" height="92" viewBox="0 0 92 92" fill="none"><circle cx="46" cy="46" r="44" fill="#00E676"/><polyline points="28 47 41 60 65 33" stroke="#03150B" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    ban: `<svg width="58" height="58" viewBox="0 0 58 58" fill="none"><circle cx="29" cy="29" r="26" fill="#EF4444" fill-opacity=".16" stroke="#EF4444" stroke-width="1.8"/><circle cx="29" cy="29" r="14" stroke="#FCA5A5" stroke-width="2.4"/><line x1="19" y1="19" x2="39" y2="39" stroke="#FCA5A5" stroke-width="2.4"/></svg>`,
    wrench: `<svg width="58" height="58" viewBox="0 0 58 58" fill="none"><circle cx="29" cy="29" r="26" fill="#38BDF8" fill-opacity=".16" stroke="#38BDF8" stroke-width="1.8"/><path d="M34 18a6.5 6.5 0 0 0-8.6 8.6l-8 8a2.3 2.3 0 0 0 3.3 3.3l8-8a6.5 6.5 0 0 0 8.6-8.6l-3.8 3.8-3.3-3.3z" stroke="#22D3EE" stroke-width="2"/></svg>`,
    streak: `<svg width="68" height="68" viewBox="0 0 68 68" fill="none"><circle cx="34" cy="34" r="30" fill="#FACC15" fill-opacity=".16" stroke="#FACC15" stroke-width="1.8"/><path d="M37 14L22 36h12l-3 18 15-22H34l3-18z" fill="#FACC15" fill-opacity=".35" stroke="#FACC15" stroke-width="2.4"/></svg>`,
  };
  return H[name] || H.logo;
}

function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function fmtStars(v){
  const n = Number(v||0);
  const r = Math.round(n*100)/100;
  return Math.abs(r - Math.round(r)) < 0.005 ? String(Math.round(r)) : String(r);
}
function mskTodayStr(){ return new Date(Date.now() + 3*3600*1000).toISOString().slice(0,10); }
function toast(msg, kind=''){
  const box = document.getElementById('toastBox');
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.innerHTML = (kind==='err'?ic('alert',16,'#FCA5A5'):(kind==='gold'?ic('star',16,'#FFD54F'):ic('check',16,'#22D3EE'))) + `<span>${esc(msg)}</span>`;
  box.appendChild(el);
  setTimeout(()=>{ el.style.opacity='0'; el.style.transition='opacity .25s'; setTimeout(()=>el.remove(),260); }, 2800);
}
function blobUrl(path){
  if (!path) return '';
  if (path.startsWith('data:') || path.startsWith('http') || path.startsWith('blob:')) return path;
  const sep = path.includes('?') ? '&' : '?';
  return S.token ? `${path}${sep}t=${encodeURIComponent(S.token)}` : path;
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
function openModal(html){
  const mr = document.getElementById('modalRoot');
  mr.innerHTML = `<div class="modal-backdrop" id="activeBackdrop">${html}</div>`;
  const bd = document.getElementById('activeBackdrop');
  if (bd) bd.addEventListener('click', e=>{ if (e.target === bd) closeModal(); });
  syncTgBackButton();
}
function closeModal(immediate=false){
  const mr = document.getElementById('modalRoot');
  if (!mr || !mr.innerHTML) return;
  if (immediate){ mr.innerHTML=''; syncTgBackButton(); return; }
  const bd = mr.querySelector('.modal-backdrop');
  if (bd){ bd.classList.add('closing'); setTimeout(()=>{ if(mr.contains(bd)) mr.innerHTML=''; syncTgBackButton(); }, 185); }
}
function closeSupportFullscreen(){ const fs=document.getElementById('supportFsOverlay'); if(fs) fs.remove(); syncTgBackButton(); }
function syncTgBackButton(){
  if (!tgApp || !tgApp.BackButton) return;
  const hasFs = !!document.getElementById('supportFsOverlay');
  const hasModal = !!(document.getElementById('modalRoot')?.innerHTML);
  const canBack = hasFs || hasModal || !!S.activeCaseId || !!S.activeGameKey || (S.tab==='admin' && S.adminSection!=='menu');
  try{ if(canBack) tgApp.BackButton.show(); else tgApp.BackButton.hide(); }catch(_){}
}
if (tgApp && tgApp.BackButton){
  tgApp.BackButton.onClick(()=>{
    if (document.getElementById('supportFsOverlay')) return closeSupportFullscreen();
    if (document.getElementById('modalRoot')?.innerHTML) return closeModal();
    if (S.tab==='cases' && S.activeCaseId){ S.activeCaseId=0; S.caseSpinResult=null; render(); return; }
    if (S.tab==='games' && S.activeGameKey){ S.activeGameKey=''; render(); return; }
    if (S.tab==='admin' && S.adminSection!=='menu'){ S.adminSection='menu'; render(); return; }
  });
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
function renderRoleBadgeHtml(u){
  const role = String(u.role || 'USER').toUpperCase();
  if (u.hideRolePrefix && !(S.user && S.user.isAdmin)) return '';
  if (role === 'ADMIN') return `<span class="badge b-admin">ADMIN</span>`;
  if (role === 'MODERATOR') return `<span class="badge b-mod">MODERATOR</span>`;
  return '';
}
function streakRingClass(days){
  if (days >= 67) return 'cosmic';
  if (days >= 30) return 'emerald';
  if (days >= 20) return 'pink';
  if (days >= 10) return 'blue';
  if (days >= 3) return 'gold';
  return '';
}
function renderAvatarHtml(u, size=42, showOnline=false, showStreak=true){
  const url = u.avatarUrl ? blobUrl(u.avatarUrl) : '';
  const name = u.fullName || u.login || 'U';
  const init = esc(name.trim().slice(0,2).toUpperCase());
  const accMap = {cyan:'#0891B2,#2563EB',gold:'#D97706,#F59E0B',violet:'#7C3AED,#EC4899',emerald:'#059669,#10B981',rose:'#E11D48,#FB7185'};
  const grad = accMap[u.avatarAccent || 'cyan'] || accMap.cyan;
  const sd = u.streakDays || 0;
  const ring = streakRingClass(sd);
  return `<div class="av-wrap" style="width:${size}px;height:${size}px">
    ${ring ? `<div class="av-ring ${ring}"></div>` : ''}
    ${url ? `<img class="av-circle" src="${url}" style="width:${size}px;height:${size}px" alt="avatar" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'"/>` : ''}
    <div class="av-circle" style="width:${size}px;height:${size}px;background:linear-gradient(135deg,${grad});font-size:${Math.round(size*.36)}px;${url?'display:none':''}">${init}</div>
    ${showStreak && sd>=3 ? `<div class="av-streak-badge" style="display:inline-flex;align-items:center;gap:2px">${ic('bolt',9,'#FACC15')}${sd}</div>` : (showOnline && u.online ? `<div class="online-dot"></div>` : '')}
  </div>`;
}
function bgCropStyle(bgUrl, slotKey, crops){
  if (!bgUrl) return '';
  const c = (crops && crops[slotKey]) ? crops[slotKey] : { cx:0.5, cy:0.5, z:1 };
  return `background-image:url('${bgUrl}');background-size:${Math.max(1,Number(c.z||1))*100}%;background-position:${(Number(c.cx??0.5)*100)}% ${(Number(c.cy??0.5)*100)}%;background-repeat:no-repeat;`;
}
function renderToggleHtml(attrsStr, checked, disabled=false){
  return `<span class="tg-sw"><input type="checkbox" ${attrsStr||''} ${checked?'checked':''} ${disabled?'disabled':''}/><span class="tg-sw-track"><span class="tg-sw-knob"></span></span></span>`;
}
function isFloatingActive(){ return !(S.settings && S.settings.forceDisableFloatingMiniApp) && !!S.localFloatingControls; }
function applyThemeAndGlass(){
  const forcedOff = !!(S.settings && S.settings.forceDisableGlassMiniApp);
  document.body.classList.toggle('glass-on', !forcedOff && S.localGlassOn);
  document.body.classList.toggle('light-theme', S.localTheme === 'light');
  document.body.classList.toggle('floating-on', isFloatingActive());
}

function spawnBubbleDroplets(el, labelText='+3'){
  try{
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width/2, cy = rect.top + rect.height/2;
    const cols = ['#22D3EE','#FFD54F','#00E676','#38BDF8','#A78BFA'];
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
  if (sum) bHtml += `<svg class="summer-waves" viewBox="0 0 400 36" preserveAspectRatio="none"><path d="M0,36 L0,18 Q50,6 100,18 T200,18 T300,18 T400,18 L400,36 Z" fill="#38BDF8"/></svg>`;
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
// FLOATING TOP GREETING BANNER (Smoothly hides when S.tab === 'settings')
// ============================================================================
function syncTopGreetingBanner(){
  const host = document.getElementById('topBannerHost');
  if (!host || !S.user) return;
  const u = S.user;
  const hidden = S.tab === 'settings';
  const showDaily = u.isPremium && u.lastBonusDay !== mskTodayStr();
  const bg = u.activeBgUrl ? bgCropStyle(u.activeBgUrl, 'GREETING_BANNER', u.bgCrops) : '';
  const premLabel = u.isPremium ? (u.isPremiumLifetime ? 'VIP Навсегда' : 'Premium') : '';
  host.innerHTML = `<div class="floating-user-banner ${hidden?'banner-hidden':''}" style="${bg}">
    ${bg?`<div style="position:absolute;inset:0;background:rgba(7,10,17,.62);pointer-events:none"></div>`:''}
    <div class="between" style="position:relative;z-index:1;gap:10px">
      <div class="row" style="gap:10px;flex:1;min-width:0">
        ${renderAvatarHtml(u, 44, true, true)}
        <div class="col" style="gap:2px;min-width:0">
          <div class="row" style="gap:5px;flex-wrap:wrap">
            <span style="font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Привет, ${renderNickHtml(u.firstName||u.login, u.nickColor1, u.nickColor2)}</span>
            ${renderRoleBadgeHtml(u)}
            ${premLabel?`<span class="badge b-prem">${esc(premLabel)}</span>`:''}
          </div>
          <div class="row" style="gap:10px">
            <div class="banner-stars-val">${ic('star',17,'#FFD54F')}<span>${fmtStars(u.stars)}</span></div>
            <span class="muted row" style="gap:3px;font-size:11px">${ic('bolt',12,'#FACC15')}${u.streakDays||0} дн.</span>
          </div>
        </div>
      </div>
      <div class="row" style="gap:6px;flex-shrink:0">
        ${showDaily
          ? `<button class="daily-bubble-btn" id="bannerDailyBtn" onclick="claimDailyStarsBanner(this)">${ic('star',13,'#FFD54F')}+3</button>`
          : `<button class="btn btn-gold btn-sm" onclick="openShopStarsWindow()">${ic('plus',13,'#110D00')}<span>Пополнить</span></button>`
        }
      </div>
    </div>
  </div>`;
}
async function claimDailyStarsBanner(btn){
  try{
    btn.disabled = true;
    spawnBubbleDroplets(btn, '+3 ⭐');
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
  root.innerHTML = `<div class="screen-scroll" style="display:flex;flex-direction:column;justify-content:center;align-items:center">
    <div class="gcard col" style="width:100%;max-width:400px;gap:12px">
      <div class="row" style="gap:12px">${heroArt('logo')}<div><div class="h1">CarbonUp</div><div class="muted">Кейсы, Telegram-подарки и мини-игры</div></div></div>
      <div class="seg-box" id="authSeg">
        <div class="seg-thumb" style="width:calc(50% - 4px);transform:translateX(0)"></div>
        <button class="seg-btn active" onclick="switchAuthMode('login',this)">Вход</button>
        <button class="seg-btn" onclick="switchAuthMode('reg',this)">Регистрация</button>
      </div>
      <div id="authFormBody" class="col" style="gap:8px">
        <input id="auLogin" class="inp" placeholder="Логин"/>
        <input id="auPass" type="password" class="inp" placeholder="Пароль"/>
        <button class="btn btn-cyan" onclick="submitAuth('login')">Войти</button>
      </div>
      ${!disTg ? `<button class="btn btn-ghost" onclick="startTgTwoCodeAuth('LOGIN')">${ic('telegram',17,'#38BDF8')}<span>Войти через Telegram (по коду)</span></button>` : ''}
    </div>
  </div>`;
}
function switchAuthMode(m, btn){
  const seg = document.getElementById('authSeg');
  seg.querySelectorAll('.seg-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
  seg.querySelector('.seg-thumb').style.transform = m==='reg' ? 'translateX(100%)' : 'translateX(0)';
  document.getElementById('authFormBody').innerHTML = m==='login'
    ? `<input id="auLogin" class="inp" placeholder="Логин"/><input id="auPass" type="password" class="inp" placeholder="Пароль"/><button class="btn btn-cyan" onclick="submitAuth('login')">Войти</button>`
    : `<input id="auLogin" class="inp" placeholder="Придумайте логин"/><input id="auPass" type="password" class="inp" placeholder="Пароль"/><input id="auFirst" class="inp" placeholder="Ваше имя"/><input id="auRef" class="inp" placeholder="Реферальный код (если есть)"/><button class="btn btn-cyan" onclick="submitAuth('reg')">Создать аккаунт</button>`;
}
async function submitAuth(m){
  try{
    const url = m==='login' ? '/api/login' : '/api/register';
    const body = m==='login'
      ? { login:document.getElementById('auLogin').value, password:document.getElementById('auPass').value, device:{os:'Mini App'} }
      : { login:document.getElementById('auLogin').value, password:document.getElementById('auPass').value, firstName:document.getElementById('auFirst').value, referralCode:document.getElementById('auRef').value };
    const r = await api(url, { method:'POST', body:JSON.stringify(body) });
    S.token = r.token; localStorage.setItem('carbonup_ma_token', S.token);
    S.user = r.user; S.settings = r.settings || S.settings;
    await onUserReady();
  }catch(e){ toast(e.message,'err'); }
}
async function startTgTwoCodeAuth(kind){
  try{
    const r = await api('/api/tg-auth/request', { method:'POST', body:JSON.stringify({ kind }) });
    openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>${kind==='LINK'?'Привязка Telegram':'Вход по коду в Telegram'}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="align-items:center;text-align:center;gap:12px">
        <div class="muted">Отправьте этот код боту или перейдите по кнопке ниже:</div>
        <div style="font-size:28px;font-weight:900;letter-spacing:4px;color:var(--cyan);font-family:monospace">${esc(r.confirmCode)}</div>
        ${r.botUrl ? `<a class="btn btn-cyan" href="${esc(r.botUrl)}" target="_blank">${ic('telegram',16,'#04101B')}<span>Открыть бота и подтвердить</span></a>` : ''}
        <div class="muted" id="tgAuthWaitLbl">Ожидаем подтверждения...</div>
      </div></div>`);
    const timer = setInterval(async ()=>{
      if (!document.getElementById('tgAuthWaitLbl')) return clearInterval(timer);
      try{
        const p = await api('/api/tg-auth/poll/'+encodeURIComponent(r.reqCode));
        if (p.status === 'CONFIRMED'){
          clearInterval(timer); closeModal();
          if (kind === 'LOGIN' && p.token){ S.token = p.token; localStorage.setItem('carbonup_ma_token', S.token); S.user = p.user; await onUserReady(); }
          else { await bootstrapApp(); toast('Telegram привязан!'); }
        } else if (p.status === 'REJECTED'){ clearInterval(timer); closeModal(); toast('Запрос отклонён','err'); }
      }catch(_){}
    }, 2200);
  }catch(e){ toast(e.message,'err'); }
}
function renderBlockedGate(kind){
  const root = document.getElementById('appRoot');
  const isBan = kind === 'ban';
  root.innerHTML = `<div class="screen-scroll" style="display:flex;align-items:center;justify-content:center">
    <div class="gcard col" style="max-width:390px;align-items:center;text-align:center;gap:12px">
      ${heroArt(isBan?'ban':'wrench')}
      <div class="h2">${isBan?'Аккаунт заблокирован':'Технические работы'}</div>
      <div class="muted">${isBan?esc(S.user.banReason||'Обратитесь в поддержку'):'Сервер обновляется. Попробуйте чуть позже.'}</div>
      ${isBan?`<button class="btn btn-cyan" onclick="openSupportWindow('BAN_APPEAL')">Написать апелляцию</button>`:`<button class="btn btn-ghost" onclick="bootstrapApp()">Обновить</button>`}
    </div>
  </div>`;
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
  bgColor:'#1A233A', bgGradEnd:'#0F172A', gradAngle:135,
  borderColor:'#22D3EE', borderWidth:1, borderStyle:'solid',
  textColor:'#F8FAFC', accentColor:'#22D3EE', opacityPct:100,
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
    ? `0 0 24px ${esc(s.accentColor||'#22D3EE')}55`
    : (s.shadowLevel === 'soft' ? '0 10px 28px rgba(0,0,0,.38)' : 'none');
  const bStyle = ad.hasAd ? (s.borderStyle || 'solid') : 'dashed';
  const bWidth = ad.hasAd ? Number(s.borderWidth ?? 1) : Math.max(1.5, Number(s.borderWidth ?? 1));
  const blur = s.glassBlur ? 'backdrop-filter:blur(18px) saturate(160%);-webkit-backdrop-filter:blur(18px) saturate(160%);' : '';
  const h = Number(s.heightPx) > 0 ? `min-height:${Number(s.heightPx)}px;` : '';
  const op = Math.max(0.2, Math.min(1, Number(s.opacityPct ?? 100)/100));
  return `${adWidthStyle(s.widthMode)};border-radius:${br};background:${bg};border:${bWidth}px ${bStyle} ${esc(s.borderColor||'#22D3EE')};color:${esc(s.textColor||'#F8FAFC')};padding:${s.paddingPx||12}px;box-shadow:${sh};opacity:${op};text-align:${esc(s.textAlign||'left')};${blur}${h}`;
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
        ${ad.adCta ? `<span class="btn btn-sm" style="background:${esc(s.accentColor)};color:#04101B;flex-shrink:0">${esc(ad.adCta)}</span>` : ''}
      </div>`;
  }
  const editBar = (S.layoutEditMode && !isPreview) ? `<div class="ad-edit-bar" onclick="event.stopPropagation()">
    <button class="btn btn-cyan btn-sm" onclick="openAdEditorModal(${ad.id})">${ic('edit',12,'#04101B')}<span>Настроить</span></button>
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
    ? `<button class="ad-drop-zone" onclick="openNewAdAt('${esc(pageKey)}','${esc(pos)}')">${ic('plus',14,'#22D3EE')}<span>Выделить место: ${esc(adPosTitle(pos))}</span></button>`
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
    <div class="ad-split-main" style="gap:${meta.gap}px;${scaleCss}">${mainHtml}</div>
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
    ? `${ic('check',14,'#04101B')}<span>Готово</span>`
    : `${ic('edit',14,'#22D3EE')}<span>Ред. рекламу</span>`;
}
function handleAdSlotClick(adId){
  const ad = (S.ads||[]).find(x=>x.id===adId);
  if (!ad) return;
  if (S.layoutEditMode && canEditAds()) return openAdEditorModal(ad.id);
  if (!ad.hasAd){
    openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>Рекламное место</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:10px;text-align:center">
        ${ic('sparkles',34,'#22D3EE')}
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
            <select class="sel" onchange="window._adUpd('pageKey',this.value)">${AD_PAGES.map(p=>`<option value="${p.key}" ${ea.pageKey===p.key?'selected':''}>${esc(p.title)}</option>`).join('')}</select>
            <select class="sel" onchange="window._adUpd('slotPos',this.value)">${AD_POSITIONS.map(p=>`<option value="${p.key}" ${ea.slotPos===p.key?'selected':''}>${esc(p.title)}</option>`).join('')}</select>
          </div>
          <label class="between"><span>Реклама найдена (иначе: «Тут может быть ваша реклама»)</span>${renderToggleHtml(`onchange="window._adUpd('hasAd',this.checked,true)"`, ea.hasAd)}</label>
          <label class="between"><span>Показывать блок на странице</span>${renderToggleHtml(`onchange="window._adUpd('isActive',this.checked,true)"`, ea.isActive)}</label>
        </div>

        ${ea.hasAd ? `<div class="gcard col" style="gap:8px">
          <b>2. Контент рекламы</b>
          <input class="inp" placeholder="Заголовок рекламы" value="${esc(ea.adTitle)}" oninput="window._adUpd('adTitle',this.value)"/>
          <textarea class="txtarea" rows="2" placeholder="Описание / текст" oninput="window._adUpd('adText',this.value)">${esc(ea.adText)}</textarea>
          <div class="row"><input class="inp" placeholder="Текст кнопки" value="${esc(ea.adCta)}" oninput="window._adUpd('adCta',this.value)"/><input class="inp" placeholder="Ссылка https://... или t.me/..." value="${esc(ea.adTargetUrl)}" oninput="window._adUpd('adTargetUrl',this.value)"/></div>
          <div class="row"><input class="inp" placeholder="URL картинки или загрузите" value="${esc(ea.adImageUrl)}" oninput="window._adUpd('adImageUrl',this.value)"/><label class="ios-file-btn btn btn-ghost btn-sm">Фото<input id="adStudioImgInp" class="ios-file-inp" type="file" accept="image/*"/></label></div>
          <div class="row">
            <select class="sel" onchange="window._adStyleUpd('imgLayout',this.value)"><option value="left" ${s.imgLayout==='left'?'selected':''}>Фото слева</option><option value="top" ${s.imgLayout==='top'?'selected':''}>Баннер сверху</option><option value="bg" ${s.imgLayout==='bg'?'selected':''}>Фон на весь блок</option></select>
            <select class="sel" onchange="window._adStyleUpd('imgFit',this.value)"><option value="cover" ${s.imgFit==='cover'?'selected':''}>Cover (заполнить)</option><option value="contain" ${s.imgFit==='contain'?'selected':''}>Contain (целиком)</option></select>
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
            <label style="flex:1" class="muted">Фон 1<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.bgColor||'#1A233A')}" oninput="window._adStyleUpd('bgColor',this.value)"/></label>
            <label style="flex:1" class="muted">Градиент 2<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.bgGradEnd||s.bgColor||'#0F172A')}" oninput="window._adStyleUpd('bgGradEnd',this.value)"/></label>
            <label style="flex:1" class="muted">Акцент<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.accentColor||'#22D3EE')}" oninput="window._adStyleUpd('accentColor',this.value)"/></label>
          </div>
          <div class="row">
            <label style="flex:1" class="muted">Текст<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.textColor||'#F8FAFC')}" oninput="window._adStyleUpd('textColor',this.value)"/></label>
            <label style="flex:1" class="muted">Рамка<input type="color" class="inp" style="height:40px;padding:4px" value="${esc(s.borderColor||'#22D3EE')}" oninput="window._adStyleUpd('borderColor',this.value)"/></label>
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
// TAB 1: CASES, SYNCHRONIZED REELS (1..6), INVENTORY & MANUAL WITHDRAWALS
// ============================================================================
async function loadCasesData(){
  const [cr, ir, wr] = await Promise.all([api('/api/cases'), api('/api/inventory'), api('/api/withdrawals/my')]);
  S.cases = cr.cases || [];
  S.inventory = ir.items || [];
  S.withdrawals = wr.withdrawals || [];
}

function renderCasesScreen(stage){
  if (S.activeCaseId){ return renderCaseDetailView(stage); }
  const heldCount = (S.inventory||[]).filter(x=>x.status==='HELD').length;
  const hdrBg = S.user.activeBgUrl ? bgCropStyle(S.user.activeBgUrl, 'CASES_HEADER', S.user.bgCrops) : '';
  const sm = getPageSurroundMeta('cases');
  const gridHtml = `<div class="cases-grid" style="grid-template-columns:repeat(${sm.cols},minmax(0,1fr));gap:${sm.gap}px">
    ${(S.cases||[]).map(c=>`
      <div class="case-card pressable" style="border-color:${esc(c.accentColor||'#22D3EE')}44;padding:${sm.compact?'8px':'11px'}" onclick="openCaseDetail(${c.id})">
        ${c.badgeText?`<span class="badge b-gold" style="position:absolute;top:10px;right:10px;z-index:2">${esc(c.badgeText)}</span>`:''}
        <img class="case-art" style="${sm.compact?'height:84px':''}" src="${blobUrl(c.imageUrl)}" alt="${esc(c.title)}"/>
        <div style="font-weight:800;font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.title)}</div>
        <div class="muted" style="font-size:11px;min-height:28px">${esc(c.subtitle||'')}</div>
        <div class="between" style="margin-top:auto">
          <span class="row" style="gap:4px;font-weight:900;color:var(--gold2)">${ic('star',14,'#FFD54F')}${fmtStars(c.priceStars)}</span>
          <span class="muted" style="font-size:11px">${(c.prizes||[]).length} дропов</span>
        </div>
      </div>
    `).join('')}
  </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('cases')}
    ${renderAdZone('cases','TOP')}
    <div class="gcard between" style="${hdrBg};overflow:hidden">
      ${hdrBg?`<div style="position:absolute;inset:0;background:rgba(7,10,17,.58)"></div>`:''}
      <div class="row" style="position:relative;z-index:1;gap:10px">
        ${ic('gift',22,'#22D3EE')}
        <div><div class="h2">Кейсы и Подарки</div><div class="muted">Выбивай NFT-подарки, звёзды и Premium</div></div>
      </div>
      <button class="btn btn-cyan btn-sm" style="position:relative;z-index:1" onclick="openInventoryModal()">
        ${ic('wallet',14,'#04101B')}<span>Инвентарь (${heldCount})</span>
      </button>
    </div>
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
  render();
}

function renderCaseDetailView(stage){
  const c = (S.cases||[]).find(x=>x.id===S.activeCaseId);
  if (!c){ S.activeCaseId = 0; return renderCasesScreen(stage); }
  const totalCost = roundStars(c.priceStars * S.caseQty);
  const sm = getPageSurroundMeta('case_detail');
  const mainBlock = `<div class="gcard col" style="gap:10px;border-color:${esc(c.accentColor||'#22D3EE')}55">
      <div class="row" style="gap:12px">
        <img src="${blobUrl(c.imageUrl)}" style="width:74px;height:74px;border-radius:16px;object-fit:cover" alt="case"/>
        <div class="col" style="gap:3px;flex:1">
          <div class="h2">${esc(c.title)}</div>
          <div class="muted">${esc(c.subtitle||'')}</div>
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
        <span>${S.caseOpening?'Крутим рулетку...':`Открыть ${S.caseQty}x за ${fmtStars(totalCost)} зв.`}</span>
      </button>
    </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('case_detail')}
    ${renderAdZone('case_detail','TOP')}
    <div class="between">
      <button class="btn btn-ghost btn-sm" onclick="S.activeCaseId=0;S.caseSpinResult=null;render()">${ic('arrowL',15)}<span>Все кейсы</span></button>
      <button class="btn btn-cyan btn-sm" onclick="openInventoryModal()">${ic('wallet',14,'#04101B')}<span>Инвентарь</span></button>
    </div>
    ${renderAdZone('case_detail','AFTER_HEADER')}
    ${renderAdAwareBody('case_detail', mainBlock)}
    ${renderAdZone('case_detail','BETWEEN')}

    <div id="reelsHost" class="col" style="gap:8px">${renderReelsPlaceholder()}</div>

    <div class="gcard col" style="gap:8px">
      <b>Содержимое кейса (${(c.prizes||[]).length})</b>
      <div style="display:grid;grid-template-columns:repeat(${sm.cols},minmax(0,1fr));gap:8px">
        ${(c.prizes||[]).map(p=>`
          <div class="gcard rar-${esc(p.rarity)}" style="padding:9px;display:flex;align-items:center;gap:8px">
            <img src="${blobUrl(p.imageUrl)}" style="width:42px;height:42px;border-radius:10px;object-fit:cover;flex-shrink:0" alt="p"/>
            <div class="col" style="gap:2px;min-width:0">
              <div style="font-size:12px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(p.title)}</div>
              <div class="row" style="gap:3px;font-size:11px;color:var(--gold2)">${ic('star',11,'#FFD54F')}${fmtStars(p.starsValue)}</div>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
    ${renderAdZone('case_detail','BOTTOM')}
  </div>`;
  if (S.caseSpinResult && S.caseSpinResult.caseId === c.id){
    animateCaseReels(S.caseSpinResult);
  }
}
function roundStars(v){ return Math.round(Number(v||0)*100)/100; }
function renderReelsPlaceholder(){
  if (!S.caseSpinResult || S.caseSpinResult.caseId !== S.activeCaseId) return '';
  return (S.caseSpinResult.reels||[]).map((rl, idx)=>`
    <div class="roulette-reel" id="reel_${idx}">
      <div class="roulette-track" id="track_${idx}" style="transform:translateX(0px)">
        ${rl.items.map(it=>`<div class="reel-item rar-${esc(it.rarity)}">
          <img src="${blobUrl(it.imageUrl)}" alt="it"/>
          <div style="font-size:10px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:68px">${esc(it.title)}</div>
        </div>`).join('')}
      </div>
    </div>
  `).join('') + `<div id="spinDropsBox"></div>`;
}
async function spinSelectedCase(){
  if (S.caseOpening) return;
  try{
    S.caseOpening = true;
    S.caseSpinResult = null;
    render();
    const r = await api(`/api/cases/${S.activeCaseId}/open`, { method:'POST', body:JSON.stringify({ qty: S.caseQty }) });
    S.user = r.user;
    S.caseSpinResult = { caseId: S.activeCaseId, drops: r.drops, reels: r.reels, done: false };
    syncTopGreetingBanner();
    const host = document.getElementById('reelsHost');
    if (host){
      host.innerHTML = renderReelsPlaceholder();
      animateCaseReels(S.caseSpinResult);
    }
  }catch(e){
    S.caseOpening = false;
    toast(e.message, 'err');
    render();
  }
}
function animateCaseReels(res){
  if (res.done){ renderSpinDropsSummary(res); return; }
  const itemW = 82; // 76px + 6px gap
  (res.reels||[]).forEach((rl, idx)=>{
    const reelEl = document.getElementById(`reel_${idx}`);
    const trackEl = document.getElementById(`track_${idx}`);
    if (!reelEl || !trackEl) return;
    const centerOff = (reelEl.clientWidth || 300) / 2 - 38;
    const jitter = (Math.random() - 0.5) * 26;
    const targetX = -(rl.winIndex * itemW - centerOff + jitter);
    trackEl.style.transition = 'none';
    trackEl.style.transform = 'translateX(0px)';
    requestAnimationFrame(()=>{
      requestAnimationFrame(()=>{
        trackEl.style.transition = `transform ${3.0 + idx*0.18}s cubic-bezier(.12,.84,.22,1)`;
        trackEl.style.transform = `translateX(${targetX}px)`;
      });
    });
  });
  const totalMs = 3100 + ((res.reels||[]).length * 180);
  setTimeout(async ()=>{
    res.done = true;
    S.caseOpening = false;
    await loadCasesData().catch(()=>{});
    renderSpinDropsSummary(res);
    syncTopGreetingBanner();
  }, totalMs);
}
function renderSpinDropsSummary(res){
  const box = document.getElementById('spinDropsBox');
  if (!box) return;
  const sellableIds = (res.drops||[]).filter(d=>d.inventoryId && d.status==='HELD').map(d=>d.inventoryId);
  box.innerHTML = `<div class="gcard col" style="gap:8px;border-color:rgba(0,230,118,.48)">
    <div class="between">
      <b class="row" style="gap:6px">${ic('sparkles',16,'#00E676')}<span>Ваш дроп (${res.drops.length})</span></b>
      ${sellableIds.length>1?`<button class="btn btn-gold btn-sm" onclick="sellDropsBulk([${sellableIds.join(',')}])">Продать всё за зв.</button>`:''}
    </div>
    ${(res.drops||[]).map(d=>`
      <div class="between gcard rar-${esc(d.prize.rarity)}" style="padding:9px">
        <div class="row" style="gap:8px">
          <img src="${blobUrl(d.prize.imageUrl)}" style="width:40px;height:40px;border-radius:10px;object-fit:cover" alt="drop"/>
          <div>
            <div style="font-weight:800;font-size:13px">${esc(d.prize.title)}</div>
            <div class="muted">${esc(RARITY_RU[d.prize.rarity]||d.prize.rarity)} • ${fmtStars(d.prize.starsValue)} зв.</div>
          </div>
        </div>
        ${d.inventoryId ? `<div class="row" style="gap:5px">
          <button class="btn btn-gold btn-sm" onclick="sellOneInv(${d.inventoryId})">Продать</button>
          ${d.prize.prizeType==='NFT_GIFT'?`<button class="btn btn-cyan btn-sm" onclick="openWithdrawNftSheet(${d.inventoryId},'${esc(d.prize.title)}')">Вывод</button>`:''}
        </div>` : `<span class="badge b-prem">Начислено</span>`}
      </div>
    `).join('')}
  </div>`;
}
async function sellOneInv(invId){
  try{
    const r = await api(`/api/inventory/${invId}/sell`, { method:'POST' });
    S.user = r.user; toast(`+${fmtStars(r.credited)} зв. зачислено!`, 'gold');
    await loadCasesData(); syncTopGreetingBanner();
    if (document.getElementById('modalRoot')?.innerHTML) openInventoryModal(); else render();
  }catch(e){ toast(e.message,'err'); }
}
async function sellDropsBulk(ids){
  try{
    const r = await api('/api/inventory/sell-all', { method:'POST', body:JSON.stringify({ inventoryIds: ids }) });
    S.user = r.user; toast(`Продано ${r.soldCount} предм. на +${fmtStars(r.credited)} зв.`, 'gold');
    await loadCasesData(); syncTopGreetingBanner();
    if (document.getElementById('modalRoot')?.innerHTML) openInventoryModal(); else render();
  }catch(e){ toast(e.message,'err'); }
}

async function openInventoryModal(){
  await loadCasesData().catch(()=>{});
  const held = (S.inventory||[]).filter(x=>x.status==='HELD');
  const spr = (S.settings && S.settings.starsPerRub) || 1.3;
  const minW = (S.settings && S.settings.minWithdrawStars) || 50;
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Инвентарь и Вывод</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      <div class="gcard col" style="gap:8px">
        <div class="between">
          <b>Мои подарки (${held.length})</b>
          ${held.length?`<button class="btn btn-gold btn-sm" onclick="sellDropsBulk(null)">Продать все</button>`:''}
        </div>
        ${!held.length?`<div class="muted">Инвентарь пуст — откройте кейс!</div>`:held.map(it=>`
          <div class="between gcard rar-${esc(it.rarity)}" style="padding:9px">
            <div class="row" style="gap:8px;min-width:0">
              <img src="${blobUrl(it.imageUrl)}" style="width:42px;height:42px;border-radius:10px;object-fit:cover;flex-shrink:0" alt="it"/>
              <div style="min-width:0">
                <div style="font-weight:800;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(it.title)}</div>
                <div class="muted">${it.prizeType==='NFT_GIFT'?'NFT-подарок (вывод в ТГ)':'Обычный подарок'} • ${fmtStars(it.starsValue)} зв.</div>
              </div>
            </div>
            <div class="row" style="gap:5px;flex-shrink:0">
              <button class="btn btn-gold btn-sm" onclick="sellOneInv(${it.id})">${fmtStars(it.starsValue)}</button>
              ${it.prizeType==='NFT_GIFT'?`<button class="btn btn-cyan btn-sm" onclick="openWithdrawNftSheet(${it.id},'${esc(it.title)}')">Вывести</button>`:''}
            </div>
          </div>
        `).join('')}
      </div>

      <div class="gcard col" style="gap:8px">
        <b>Вывод Звёзд / GRAM (ручная модерация)</b>
        <div class="muted">Минимум ${minW} зв. • Курс 1 RUB = ${spr} зв.</div>
        <select id="wdKind" class="sel"><option value="STARS">Звёзды в Telegram (@username)</option><option value="GRAM">GRAM (TON-кошелёк)</option></select>
        <input id="wdAmt" type="number" class="inp" placeholder="Сумма в звёздах (мин. ${minW})" value="${minW}"/>
        <input id="wdAddr" class="inp" placeholder="Telegram @username или TON-адрес"/>
        <input id="wdNote" class="inp" placeholder="Комментарий модератору (необязательно)"/>
        <button class="btn btn-emerald" onclick="submitManualWithdrawal()">Отправить заявку на вывод</button>
      </div>

      <div class="gcard col" style="gap:6px">
        <b>История заявок (${(S.withdrawals||[]).length})</b>
        ${!(S.withdrawals||[]).length?`<div class="muted">Заявок пока нет</div>`:S.withdrawals.map(w=>`
          <div class="between" style="padding:7px 0;border-bottom:1px solid rgba(148,163,184,.14)">
            <div>
              <div style="font-weight:700;font-size:12.5px">${esc(w.giftTitle || (fmtStars(w.starsAmount)+' зв. ('+w.kind+')'))}</div>
              <div class="muted">${esc(w.targetAddress)} ${w.adminNote?'• '+esc(w.adminNote):''}</div>
            </div>
            <span class="badge ${w.status==='APPROVED'?'b-mod':(w.status==='REJECTED'?'b-admin':'b-gold')}">${esc(w.status)}</span>
          </div>
        `).join('')}
      </div>
    </div>
  </div>`);
}
function openWithdrawNftSheet(invId, title){
  openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>Вывод NFT: ${esc(title)}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:10px">
      <div class="muted">Модератор вручную отправит NFT-подарок на ваш Telegram аккаунт.</div>
      <input id="wdNftAddr" class="inp" placeholder="Ваш @username в Telegram"/>
      <input id="wdNftNote" class="inp" placeholder="Примечание (необязательно)"/>
      <button class="btn btn-cyan" onclick="submitNftWithdrawal(${invId})">Создать заявку на вывод</button>
    </div></div>`);
}
async function submitNftWithdrawal(invId){
  try{
    const r = await api('/api/withdrawals/create', { method:'POST', body:JSON.stringify({ kind:'NFT_GIFT', inventoryId:invId, targetAddress:document.getElementById('wdNftAddr').value, note:document.getElementById('wdNftNote').value }) });
    S.user = r.user; toast('Заявка на вывод NFT отправлена модераторам!');
    await loadCasesData(); closeModal(); render();
  }catch(e){ toast(e.message,'err'); }
}
async function submitManualWithdrawal(){
  try{
    const r = await api('/api/withdrawals/create', { method:'POST', body:JSON.stringify({
      kind: document.getElementById('wdKind').value,
      starsAmount: Number(document.getElementById('wdAmt').value),
      targetAddress: document.getElementById('wdAddr').value,
      note: document.getElementById('wdNote').value,
    }) });
    S.user = r.user; toast('Заявка на вывод создана!');
    await loadCasesData(); syncTopGreetingBanner(); openInventoryModal();
  }catch(e){ toast(e.message,'err'); }
}

// ============================================================================
// TAB 2: 5 INTERACTIVE MINI-GAMES (Crash, Mines, Coinflip, Dice, Wheel)
// ============================================================================
async function loadGamesData(){
  const r = await api('/api/games');
  S.games = r.games || [];
  S.gameHistory = r.history || [];
}
function renderGamesScreen(stage){
  if (S.activeGameKey) return renderActiveGameView(stage);
  const sm = getPageSurroundMeta('games');
  const activeAds = (S.ads||[]).filter(a=>a.pageKey==='games' && a.isActive);
  const gCols = activeAds.some(a=>Number((a.style||{}).pushGridCols)===2) ? 2 : 1;
  const gamesListHtml = `<div style="${gCols===2?`display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:${sm.gap}px`:`display:flex;flex-direction:column;gap:${sm.gap}px`}">
    ${(S.games||[]).map(g=>{
      const restricted = g.statusTag === 'RESTRICTED';
      return `<div class="gcard pressable between" style="padding:${sm.compact?'9px 11px':'14px'};opacity:${restricted?'.55':'1'};border-color:${esc(g.accentColor||'#22D3EE')}44" onclick="${restricted?`toast('Игра временно ограничена','err')`:`openGameView('${esc(g.gameKey)}')`}">
        <div class="row" style="gap:${sm.compact?8:12}px;flex:1;min-width:0">
          <img src="${blobUrl(g.imageUrl)}" style="width:${sm.compact?44:58}px;height:${sm.compact?44:58}px;border-radius:14px;object-fit:cover;flex-shrink:0" alt="${esc(g.title)}"/>
          <div class="col" style="gap:2px;min-width:0">
            <div class="row" style="gap:6px"><b>${esc(g.title)}</b>${restricted?`<span class="badge b-admin">ОГРАНИЧЕНА</span>`:''}</div>
            <div class="muted">${esc(g.subtitle)}</div>
            <div class="muted" style="font-size:11px">Ставка: ${fmtStars(g.minBet)} – ${fmtStars(g.maxBet)} зв.</div>
          </div>
        </div>
        ${restricted?ic('lock',18,'#EF4444'):ic('arrowR',18,'#22D3EE')}
      </div>`;
    }).join('')}
  </div>`;
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('games')}
    ${renderAdZone('games','TOP')}
    <div class="row" style="gap:8px">${ic('gamepad',22,'#22D3EE')}<div><div class="h2">Мини-игры</div><div class="muted">Честная серверная генерация и мгновенные выплаты</div></div></div>
    ${renderAdZone('games','AFTER_HEADER')}
    ${renderAdAwareBody('games', gamesListHtml)}
    ${renderAdZone('games','BETWEEN')}
    <div class="gcard col" style="gap:6px">
      <b>Последние раунды</b>
      ${!(S.gameHistory||[]).length?`<div class="muted">Вы ещё не играли</div>`:S.gameHistory.slice(0,10).map(h=>`
        <div class="between" style="padding:6px 0;border-bottom:1px solid rgba(148,163,184,.12)">
          <div><div style="font-weight:700;font-size:12.5px">${esc(h.summary)}</div><div class="muted">Ставка: ${fmtStars(h.bet)} зв.</div></div>
          <span style="font-weight:900;color:${h.payout>0?'#00E676':'#94A3B8'}">${h.payout>0?'+'+fmtStars(h.payout):'0'} зв.</span>
        </div>
      `).join('')}
    </div>
    ${renderAdZone('games','BOTTOM')}
  </div>`;
}
function openGameView(key){ S.activeGameKey = key; render(); }

function renderActiveGameView(stage){
  const g = (S.games||[]).find(x=>x.gameKey===S.activeGameKey);
  if (!g){ S.activeGameKey=''; return renderGamesScreen(stage); }
  let bodyHtml = '';
  if (g.gameKey === 'crash'){
    bodyHtml = `<div class="gcard col" style="gap:10px;align-items:center">
      <div id="crashDisplay" style="font-size:40px;font-weight:900;color:var(--cyan);font-family:monospace">1.00x</div>
      <div id="crashStatus" class="muted">Готово к запуску ракеты</div>
      <svg id="crashSvg" viewBox="0 0 300 110" style="width:100%;max-width:340px;background:#080D19;border-radius:14px;border:1px solid var(--border)">
        <path id="crashCurve" d="M12 96 Q12 96 12 96" stroke="#22D3EE" stroke-width="3.5" fill="none" stroke-linecap="round"/>
      </svg>
      <div class="row" style="width:100%">
        <input id="gBet" type="number" class="inp" value="${g.minBet}" min="${g.minBet}" max="${g.maxBet}"/>
        <button id="crashBtn" class="btn btn-cyan" style="min-width:140px" onclick="playCrashToggle()">Старт</button>
      </div>
    </div>`;
  } else if (g.gameKey === 'mines'){
    const mr = S.minesRound;
    bodyHtml = `<div class="gcard col" style="gap:10px">
      ${mr ? `<div class="between"><span>Текущий: <b style="color:var(--emerald)">x${mr.currentMult}</b></span><span>Следующий: <b>x${mr.nextMult}</b></span></div>` : ''}
      <div class="mines-grid">
        ${Array.from({length:25},(_,i)=>{
          const isRev = mr && mr.revealed && mr.revealed.includes(i);
          const isBomb = mr && mr.bombs && mr.bombs.includes(i);
          return `<button class="mine-cell ${isRev?'safe':(isBomb?'bomb':'')}" onclick="minesTapCell(${i})">${isRev?ic('gem',20,'#00E676'):(isBomb?ic('bomb',20,'#EF4444'):ic('sparkles',14,'#475569'))}</button>`;
        }).join('')}
      </div>
      ${mr && !mr.finished
        ? `<button class="btn btn-emerald" onclick="minesCashout()">Забрать ${fmtStars(mr.bet * mr.currentMult)} зв. (x${mr.currentMult})</button>`
        : `<div class="row"><input id="gBet" type="number" class="inp" value="${g.minBet}"/><select id="minesCnt" class="sel" style="max-width:110px"><option value="3">3 мины</option><option value="5" selected>5 мин</option><option value="10">10 мин</option><option value="15">15 мин</option></select><button class="btn btn-cyan" onclick="minesStart()">Начать</button></div>`}
    </div>`;
  } else if (g.gameKey === 'coinflip'){
    bodyHtml = `<div class="gcard col" style="gap:12px;align-items:center">
      <div id="coinBox" style="width:92px;height:92px;border-radius:50%;background:linear-gradient(135deg,#FFC107,#FF8F00);display:flex;align-items:center;justify-content:center;font-size:22px;font-weight:900;color:#110D00;box-shadow:0 0 28px rgba(255,193,7,.35)">x1.9</div>
      <div id="coinRes" class="muted">Выберите сторону и сделайте бросок</div>
      <input id="gBet" type="number" class="inp" value="${g.minBet}"/>
      <div class="row" style="width:100%">
        <button class="btn btn-gold" style="flex:1" onclick="playCoinflip('HEADS')">Орёл</button>
        <button class="btn btn-cyan" style="flex:1" onclick="playCoinflip('TAILS')">Решка</button>
      </div>
    </div>`;
  } else if (g.gameKey === 'dice'){
    bodyHtml = `<div class="gcard col" style="gap:10px;align-items:center">
      <div id="diceResNum" style="font-size:40px;font-weight:900;color:var(--indigo);font-family:monospace">--</div>
      <div id="diceResInfo" class="muted">Шанс 50% (1–50 = x1.88)</div>
      <input id="gBet" type="number" class="inp" value="${g.minBet}"/>
      <div class="row" style="width:100%">
        <span class="muted">Шанс: <b id="diceChVal">50%</b></span>
        <input id="diceCh" type="range" min="15" max="85" value="50" style="flex:1" oninput="document.getElementById('diceChVal').textContent=this.value+'%';document.getElementById('diceResInfo').textContent='Шанс '+this.value+'% • Коэф. x'+(Math.floor((100/this.value)*94)/100)"/>
      </div>
      <div class="row" style="width:100%">
        <button class="btn btn-cyan" style="flex:1" onclick="playDice('UNDER')">Меньше</button>
        <button class="btn btn-emerald" style="flex:1" onclick="playDice('OVER')">Больше</button>
      </div>
    </div>`;
  } else {
    bodyHtml = `<div class="gcard col" style="gap:12px;align-items:center">
      <div id="wheelSpinBox" style="transition:transform 2.4s cubic-bezier(.15,.85,.2,1)">${heroArt('logo')}</div>
      <div id="wheelResInfo" class="muted">Выберите риск и вращайте колесо (до x10)</div>
      <div class="row" style="width:100%">
        <input id="gBet" type="number" class="inp" value="${Math.max(10, g.minBet)}"/>
        <select id="wheelRisk" class="sel" style="max-width:130px"><option value="LOW">Низкий</option><option value="MEDIUM" selected>Средний</option><option value="HIGH">Высокий</option></select>
      </div>
      <button class="btn btn-gold" style="width:100%" onclick="playWheel()">Крутить колесо</button>
    </div>`;
  }
  const sm = getPageSurroundMeta('game_play');
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('game_play')}
    ${renderAdZone('game_play','TOP')}
    <div class="between">
      <button class="btn btn-ghost btn-sm" onclick="S.activeGameKey='';render()">${ic('arrowL',15)}<span>К играм</span></button>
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
  try{
    const bet = Number(document.getElementById('gBet').value);
    const box = document.getElementById('coinBox');
    box.style.transition = 'transform .55s ease'; box.style.transform = 'rotateY(720deg)';
    const r = await api('/api/games/coinflip/play', { method:'POST', body:JSON.stringify({ bet, choice }) });
    setTimeout(()=>{
      box.style.transform = 'rotateY(0deg)';
      box.textContent = r.outcome === 'HEADS' ? 'ОРЁЛ' : 'РЕШКА';
      document.getElementById('coinRes').innerHTML = r.won ? `<b style="color:#00E676">Победа! +${fmtStars(r.payout)} зв.</b>` : `<span style="color:#EF4444">Не повезло</span>`;
      S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
    }, 350);
  }catch(e){ toast(e.message,'err'); }
}
async function playDice(direction){
  try{
    const bet = Number(document.getElementById('gBet').value);
    const chance = Number(document.getElementById('diceCh').value);
    const r = await api('/api/games/dice/play', { method:'POST', body:JSON.stringify({ bet, chance, direction }) });
    document.getElementById('diceResNum').textContent = String(r.roll);
    document.getElementById('diceResNum').style.color = r.won ? '#00E676' : '#EF4444';
    document.getElementById('diceResInfo').textContent = r.won ? `Выигрыш +${fmtStars(r.payout)} зв. (x${r.multiplier})` : `Мимо (ролл ${r.roll})`;
    S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
  }catch(e){ toast(e.message,'err'); }
}
async function playWheel(){
  try{
    const bet = Number(document.getElementById('gBet').value);
    const risk = document.getElementById('wheelRisk').value;
    const r = await api('/api/games/wheel/play', { method:'POST', body:JSON.stringify({ bet, risk }) });
    const wb = document.getElementById('wheelSpinBox');
    if (wb) wb.style.transform = `rotate(${720 + r.sectorIndex * 30}deg)`;
    setTimeout(()=>{
      const info = document.getElementById('wheelResInfo');
      if (info) info.innerHTML = r.payout > 0 ? `<b style="color:#00E676">x${r.multiplier} • +${fmtStars(r.payout)} зв.!</b>` : `<span style="color:#EF4444">Сектор x0</span>`;
      S.user = r.user; syncTopGreetingBanner(); loadGamesData().catch(()=>{});
    }, 1200);
  }catch(e){ toast(e.message,'err'); }
}
async function minesStart(){
  try{
    const bet = Number(document.getElementById('gBet').value);
    const minesCount = Number(document.getElementById('minesCnt').value);
    const r = await api('/api/games/mines/start', { method:'POST', body:JSON.stringify({ bet, minesCount }) });
    S.user = r.user; syncTopGreetingBanner();
    S.minesRound = { roundId:r.roundId, bet, revealed:[], bombs:[], currentMult:1.0, nextMult:r.nextMult, finished:false };
    render();
  }catch(e){ toast(e.message,'err'); }
}
async function minesTapCell(cell){
  if (!S.minesRound || S.minesRound.finished) return;
  try{
    const r = await api('/api/games/mines/reveal', { method:'POST', body:JSON.stringify({ roundId:S.minesRound.roundId, cell }) });
    if (r.hitBomb){
      S.minesRound.bombs = r.bombs; S.minesRound.finished = true;
      toast('Бум! Вы попали на мину','err');
    } else {
      S.minesRound.revealed = r.revealed; S.minesRound.currentMult = r.currentMult; S.minesRound.nextMult = r.nextMult;
      if (r.finished){ S.minesRound.bombs = r.bombs; S.minesRound.finished = true; S.user = r.user; toast(`+${fmtStars(r.payout)} зв.!`,'gold'); syncTopGreetingBanner(); }
    }
    render();
  }catch(e){ toast(e.message,'err'); }
}
async function minesCashout(){
  if (!S.minesRound || S.minesRound.finished) return;
  try{
    const r = await api('/api/games/mines/cashout', { method:'POST', body:JSON.stringify({ roundId:S.minesRound.roundId }) });
    S.minesRound.bombs = r.bombs; S.minesRound.finished = true; S.user = r.user;
    toast(`Забрано +${fmtStars(r.payout)} зв. (x${r.multiplier})!`, 'gold');
    syncTopGreetingBanner(); loadGamesData().catch(()=>{}); render();
  }catch(e){ toast(e.message,'err'); }
}
async function playCrashToggle(){
  if (S.crashRound && S.crashRound.active){
    const rid = S.crashRound.roundId;
    const claimX = S.crashRound.currentX || 1.01;
    clearInterval(S.crashTimer);
    S.crashRound.active = false;
    try{
      const r = await api('/api/games/crash/cashout', { method:'POST', body:JSON.stringify({ roundId:rid, claimX }) });
      S.user = r.user; syncTopGreetingBanner();
      const disp = document.getElementById('crashDisplay'), st = document.getElementById('crashStatus'), btn = document.getElementById('crashBtn');
      if (r.crashed){ if(disp){disp.textContent=r.crashAt.toFixed(2)+'x';disp.style.color='#EF4444';} if(st)st.textContent='Ракета взорвалась раньше!'; }
      else { if(disp){disp.textContent='+'+fmtStars(r.payout)+' зв.';disp.style.color='#00E676';} if(st)st.textContent=`Вы забрали на x${r.multiplier.toFixed(2)} (краш на x${r.crashAt.toFixed(2)})`; }
      if (btn) btn.textContent = 'Старт';
    }catch(e){ toast(e.message,'err'); }
    return;
  }
  try{
    const bet = Number(document.getElementById('gBet').value);
    const r = await api('/api/games/crash/start', { method:'POST', body:JSON.stringify({ bet }) });
    S.user = r.user; syncTopGreetingBanner();
    const t0 = Date.now();
    S.crashRound = { roundId:r.roundId, active:true, bet, currentX:1.0 };
    const btn = document.getElementById('crashBtn'); if(btn) btn.textContent = 'Забрать';
    let lastServerChk = 0;
    clearInterval(S.crashTimer);
    S.crashTimer = setInterval(async ()=>{
      if (!S.crashRound || !S.crashRound.active || S.activeGameKey !== 'crash'){ clearInterval(S.crashTimer); return; }
      const el = Date.now() - t0;
      const x = Math.exp(0.000155 * el);
      S.crashRound.currentX = Number(x.toFixed(2));
      const disp = document.getElementById('crashDisplay'), path = document.getElementById('crashCurve');
      if (disp){ disp.textContent = x.toFixed(2)+'x'; disp.style.color = '#22D3EE'; }
      if (path){
        const px = Math.min(285, 12 + (el / 32));
        const py = Math.max(14, 96 - (x - 1) * 26);
        path.setAttribute('d', `M12 96 Q${px*0.55} 92 ${px} ${py}`);
      }
      if (Date.now() - lastServerChk > 650){
        lastServerChk = Date.now();
        api('/api/games/crash/check', { method:'POST', body:JSON.stringify({ roundId:S.crashRound.roundId }) }).then(chk=>{
          if (chk.crashed && S.crashRound && S.crashRound.active){
            S.crashRound.active = false; clearInterval(S.crashTimer);
            if(disp){ disp.textContent = Number(chk.crashAt).toFixed(2)+'x'; disp.style.color = '#EF4444'; }
            const st = document.getElementById('crashStatus'), b2 = document.getElementById('crashBtn');
            if(st) st.textContent = 'КРАШ!';
            if(b2) b2.textContent = 'Старт';
          }
        }).catch(()=>{});
      }
    }, 65);
  }catch(e){ toast(e.message,'err'); }
}

// ============================================================================
// TAB 4: SETTINGS (Profile, BGs, 4-Slot Crop, Appearance, Stars/GRAM Shop, Support)
// ============================================================================
async function loadSettingsData(){
  const [sb, ref, so] = await Promise.all([api('/api/shop/backgrounds'), api('/api/referrals/my'), api('/api/stars/my-orders')]);
  S.shopBgs = sb.backgrounds || [];
  S.referrals = ref;
  S.starsOrders = so.orders || [];
}

function renderSettingsScreen(stage){
  const u = S.user;
  const cardBg = u.activeBgUrl ? bgCropStyle(u.activeBgUrl, 'SETTINGS_CARD', u.bgCrops) : '';
  const premTxt = u.isPremium ? (u.isPremiumLifetime ? 'VIP Навсегда' : `Premium до ${new Date(u.premiumUntilMs).toLocaleDateString('ru-RU')}`) : 'Базовый тариф';
  const ownedCount = (S.shopBgs||[]).filter(b=>b.owned).length;

  const sm = getPageSurroundMeta('settings');
  const setBodyHtml = `<div class="col" style="gap:${sm.gap}px">
    <div class="seg-box" id="setSeg">
      <div class="seg-thumb" style="width:calc(33.33% - 3px);transform:translateX(${S.settingsTab==='appearance'?100:(S.settingsTab==='shop'?200:0)}%)"></div>
      <button class="seg-btn ${S.settingsTab==='bgs'?'active':''}" onclick="S.settingsTab='bgs';render()">Фоны (${ownedCount})</button>
      <button class="seg-btn ${S.settingsTab==='appearance'?'active':''}" onclick="S.settingsTab='appearance';render()">Оформление</button>
      <button class="seg-btn ${S.settingsTab==='shop'?'active':''}" onclick="S.settingsTab='shop';render()">Магазин</button>
    </div>

    ${S.settingsTab==='bgs' ? renderSettingsBgsTab() : (S.settingsTab==='appearance' ? renderSettingsAppearanceTab() : renderSettingsShopTab())}

    ${renderAdZone('settings','BETWEEN')}

    <div class="gcard col" style="gap:8px;${sm.compact?'padding:10px':''}">
      <b>Приватность и уведомления</b>
      <label class="between"><span>Показывать статус онлайн</span>${renderToggleHtml(`onchange="saveProfilePatch({privacyOnline:this.checked})"`, u.privacyOnline)}</label>
      <label class="between"><span>Уведомления о выводах в Telegram</span>${renderToggleHtml(`onchange="saveProfilePatch({notifyWithdrawalsTg:this.checked})"`, u.notifyWithdrawalsTg)}</label>
      <label class="between"><span>Уведомления поддержки в Telegram</span>${renderToggleHtml(`onchange="saveProfilePatch({notifySupportTg:this.checked})"`, u.notifySupportTg)}</label>
      ${(u.isAdmin||u.isModerator)?`<label class="between"><span>Скрывать роль в чатах/баннере</span>${renderToggleHtml(`onchange="saveProfilePatch({hideRolePrefix:this.checked})"`, u.hideRolePrefix)}</label>`:''}
    </div>

    <div class="gcard col" style="gap:8px;${sm.compact?'padding:10px':''}">
      <b>Реферальная программа (+15% с пополнений)</b>
      <div class="digit-boxes">${String(u.referralCode||'0000000').split('').map(ch=>`<div class="digit-box">${esc(ch)}</div>`).join('')}</div>
      <div class="between muted"><span>Приглашено: ${(S.referrals&&S.referrals.invitedCount)||0}</span><span>Заработано: ${fmtStars(u.referralEarnedStars)} зв.</span></div>
      ${!u.referredById?`<div class="row"><input id="refApplyInp" class="inp" placeholder="Ввести чужой реф. код"/><button class="btn btn-cyan btn-sm" onclick="applyReferralCode()">OK</button></div>`:''}
    </div>

    <div class="gcard col" style="gap:8px;${sm.compact?'padding:10px':''}">
      <div class="between"><span>Код безопасности</span><code style="color:var(--cyan);font-size:15px;font-weight:900">${esc(u.securityCode)}</code></div>
      <div class="between">
        <span>Telegram привязка</span>
        ${u.tgUserId ? `<button class="btn btn-danger btn-sm" onclick="unlinkTg()">Отвязать (${u.tgUserId})</button>` : `<button class="btn btn-cyan btn-sm" onclick="startTgTwoCodeAuth('LINK')">Привязать Telegram</button>`}
      </div>
      <button class="btn btn-ghost" onclick="doLogout()">Выйти из аккаунта</button>
    </div>
  </div>`;

  stage.innerHTML = `<div class="screen-scroll screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('settings')}
    ${renderAdZone('settings','TOP')}
    <div class="gcard col" style="${cardBg};overflow:hidden;gap:10px;${sm.compact?'padding:11px':''}">
      ${cardBg?`<div style="position:absolute;inset:0;background:rgba(7,10,17,.6)"></div>`:''}
      <div class="between" style="position:relative;z-index:1">
        <div class="row" style="gap:12px;min-width:0">
          ${renderAvatarHtml(u, 56, true, true)}
          <div class="col" style="gap:2px;min-width:0">
            <div class="row" style="gap:5px;flex-wrap:wrap">
              ${renderNickHtml(u.fullName, u.nickColor1, u.nickColor2)}
              ${renderRoleBadgeHtml(u)}
            </div>
            <div class="muted">@${esc(u.login)} • ${esc(premTxt)}</div>
            <div class="row" style="gap:8px;font-weight:900;color:var(--gold2)">${ic('star',15,'#FFD54F')}${fmtStars(u.stars)} зв.</div>
          </div>
        </div>
        <button id="editDropBtn" class="btn btn-ghost btn-sm" onclick="toggleEditDropdown(event)">${ic('edit',14)}<span>Изменить</span>${ic('chevD',12)}</button>
      </div>
      ${u.bio?`<div class="muted" style="position:relative;z-index:1">${esc(u.bio)}</div>`:''}
      <div class="row" style="position:relative;z-index:1;gap:6px;flex-wrap:wrap">
        <button class="btn btn-cyan btn-sm" onclick="openInventoryModal()">${ic('wallet',13,'#04101B')}<span>Инвентарь / Вывод</span></button>
        <button class="btn btn-gold btn-sm" onclick="openShopStarsWindow()">${ic('plus',13,'#110D00')}<span>Пополнить зв.</span></button>
        <button class="btn btn-ghost btn-sm" onclick="openNoticesModal()">${ic('bell',13)}${S.unseenNoticeCount>0?` (${S.unseenNoticeCount})`:''}</button>
        <button class="btn btn-ghost btn-sm" onclick="openSupportWindow()">${ic('headphones',13)}</button>
      </div>
    </div>
    ${renderAdZone('settings','AFTER_HEADER')}
    ${renderAdAwareBody('settings', setBodyHtml)}
    ${renderAdZone('settings','BOTTOM')}
  </div>`;
}

function renderSettingsBgsTab(){
  return `<div class="col" style="gap:8px">
    <div class="gcard between">
      <div><b>Настройка 4 зон обрезки</b><div class="muted">Карточка, баннер приветствия, превью и шапка кейсов</div></div>
      <button class="btn btn-cyan btn-sm" onclick="openBgCropEditor()">${ic('crop',14,'#04101B')}<span>Настроить</span></button>
    </div>
    ${!(S.shopBgs||[]).length?`<div class="gcard muted">В магазине пока нет фонов</div>`:S.shopBgs.map(bg=>`
      <div class="gcard between">
        <div class="row" style="gap:10px">
          <img src="${blobUrl(bg.imageUrl)}" style="width:58px;height:44px;border-radius:10px;object-fit:cover" alt="bg"/>
          <div><b>${esc(bg.title)}</b><div class="muted">${fmtStars(bg.priceStars)} зв.</div></div>
        </div>
        ${bg.owned
          ? `<button class="btn ${bg.active?'btn-danger':'btn-cyan'} btn-sm" onclick="applyBg(${bg.active?'null':bg.id})">${bg.active?'Снять':'Применить'}</button>`
          : `<button class="btn btn-gold btn-sm" onclick="buyBgStars(${bg.id})">Купить за ${fmtStars(bg.priceStars)}</button>`}
      </div>
    `).join('')}
  </div>`;
}

function renderSettingsAppearanceTab(){
  const st = S.settings || {};
  return `<div class="gcard col" style="gap:10px">
    <label class="between"><span>Светлая тема</span>${renderToggleHtml(`onchange="S.localTheme=this.checked?'light':'dark';localStorage.setItem('carbonup_theme',S.localTheme);render()"`, S.localTheme==='light')}</label>
    <label class="between"><span>Жидкое стекло</span>${renderToggleHtml(`onchange="S.localGlassOn=this.checked;localStorage.setItem('carbonup_glass',this.checked?'1':'0');render()"`, S.localGlassOn, !!st.forceDisableGlassMiniApp)}</label>
    <label class="between"><span>Плавающие тумблеры и слайдеры</span>${renderToggleHtml(`onchange="S.localFloatingControls=this.checked;localStorage.setItem('carbonup_floating',this.checked?'1':'0');render()"`, S.localFloatingControls, !!st.forceDisableFloatingMiniApp)}</label>
    <div style="border-top:1px solid var(--border);padding-top:8px" class="col">
      <b>Сезонные эффекты</b>
      <label class="between"><span>Снег</span>${renderToggleHtml(`onchange="toggleSeason('snow',this.checked)"`, S.localSeasons.snow!==false)}</label>
      <label class="between"><span>Осень</span>${renderToggleHtml(`onchange="toggleSeason('autumn',this.checked)"`, S.localSeasons.autumn!==false)}</label>
      <label class="between"><span>Весна</span>${renderToggleHtml(`onchange="toggleSeason('spring',this.checked)"`, S.localSeasons.spring!==false)}</label>
      <label class="between"><span>Лето</span>${renderToggleHtml(`onchange="toggleSeason('summer',this.checked)"`, S.localSeasons.summer!==false)}</label>
      <label class="between"><span>Хэллоуин</span>${renderToggleHtml(`onchange="toggleSeason('halloween',this.checked)"`, S.localSeasons.halloween!==false)}</label>
    </div>
  </div>`;
}
function toggleSeason(k, v){ S.localSeasons[k]=v; localStorage.setItem('carbonup_seasons', JSON.stringify(S.localSeasons)); startSeasonalRenderer(); }

function renderSettingsShopTab(){
  const st = S.settings || {};
  const s10 = st.premStars10d || 120, s30 = st.premStars30d || 240;
  return `<div class="col" style="gap:10px">
    <div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.45)">
      <div class="row" style="gap:8px">${ic('crown',20,'#FFD54F')}<div><b>CarbonUp Premium</b><div class="muted">+3 зв. каждый день и золотая рамка серии</div></div></div>
      <div class="row">
        <button class="btn btn-gold" style="flex:1" onclick="buyPremByStars(10)">10 дн. (${s10} зв.)</button>
        <button class="btn btn-gold" style="flex:1" onclick="buyPremByStars(30)">30 дн. (${s30} зв.)</button>
      </div>
    </div>
    <div class="gcard col" style="gap:8px">
      <div class="row" style="gap:8px">${ic('star',20,'#FFD54F')}<div><b>Пополнить баланс Звёзд</b><div class="muted">Telegram Stars (XTR) или GRAM / TON (1 RUB = ${st.starsPerRub||1.3} зв.)</div></div></div>
      <button class="btn btn-cyan" onclick="openShopStarsWindow()">Открыть кассу пополнения</button>
    </div>
  </div>`;
}

function toggleEditDropdown(e){
  e.stopPropagation();
  const old = document.getElementById('editDropMenu');
  if (old){ old.remove(); return; }
  const btn = document.getElementById('editDropBtn');
  const m = document.createElement('div');
  m.id = 'editDropMenu';
  m.className = 'menu-pop';
  m.style.right = '14px'; m.style.top = (btn.getBoundingClientRect().bottom + 6) + 'px'; m.style.bottom = 'auto';
  m.innerHTML = `
    <div class="ios-file-btn menu-item">${ic('user',15)}<span>Загрузить аватар</span><input id="avUploadInp" class="ios-file-inp" type="file" accept="image/*"/></div>
    <button class="menu-item" onclick="openEditProfileModal()">${ic('edit',15)}<span>Имя, о себе и градиент ника</span></button>
    <button class="menu-item" onclick="openAvatarAccentModal()">${ic('palette',15)}<span>Цвет рамки аватара</span></button>
  `;
  document.body.appendChild(m);
  bindIosFileInput('avUploadInp', async (files)=>{
    const b64 = await fileToBase64(files[0]);
    const r = await api('/api/profile/avatar', { method:'POST', body:JSON.stringify({ imageBase64:b64 }) });
    S.user = r.user; m.remove(); render(); toast('Аватар обновлён!');
  });
}
function openEditProfileModal(){
  const m = document.getElementById('editDropMenu'); if(m) m.remove();
  const u = S.user;
  openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>Профиль</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:8px">
      <input id="epFirst" class="inp" placeholder="Имя" value="${esc(u.firstName)}"/>
      <input id="epLast" class="inp" placeholder="Фамилия" value="${esc(u.lastName)}"/>
      <textarea id="epBio" class="txtarea" rows="2" placeholder="О себе">${esc(u.bio)}</textarea>
      <div class="muted">Цвет ника 1 / 2:</div>
      <div class="wrap">${NICK_SWATCHES.map(sw=>`<button class="chip" style="border-color:${sw[0]||'var(--border)'};color:${sw[0]||'var(--txt)'}" onclick="document.getElementById('epC1').value='${sw[0]}'">${esc(sw[1])}</button>`).join('')}</div>
      <div class="row"><input id="epC1" class="inp" placeholder="#22D3EE" value="${esc(u.nickColor1)}"/><input id="epC2" class="inp" placeholder="#818CF8 (градиент)" value="${esc(u.nickColor2)}"/></div>
      <button class="btn btn-cyan" onclick="saveEditProfile()">Сохранить</button>
    </div></div>`);
}
async function saveEditProfile(){
  await saveProfilePatch({
    firstName:document.getElementById('epFirst').value,
    lastName:document.getElementById('epLast').value,
    bio:document.getElementById('epBio').value,
    nickColor1:document.getElementById('epC1').value,
    nickColor2:document.getElementById('epC2').value,
  });
  closeModal(); render();
}
function openAvatarAccentModal(){
  const m = document.getElementById('editDropMenu'); if(m) m.remove();
  openModal(`<div class="modal-dialog"><div class="modal-hdr"><b>Стиль аватара</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body wrap">${['cyan','gold','violet','emerald','rose'].map(a=>`<button class="chip" onclick="saveProfilePatch({avatarAccent:'${a}'}).then(()=>{closeModal();render();})">${a}</button>`).join('')}</div></div>`);
}
async function saveProfilePatch(patch){
  try{
    const r = await api('/api/profile/update', { method:'POST', body:JSON.stringify(patch) });
    S.user = r.user; syncTopGreetingBanner(); toast('Сохранено');
  }catch(e){ toast(e.message,'err'); }
}
function openBgCropEditor(){
  if (!S.user.activeBgUrl) return toast('Сначала выберите или купите фон','err');
  const crops = JSON.parse(JSON.stringify(S.user.bgCrops || {}));
  let slotIdx = 0;
  const renderCrop = ()=>{
    const sl = BG_SLOTS[slotIdx];
    const c = crops[sl.key] || { cx:0.5, cy:0.5, z:1 };
    openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
      <div class="modal-hdr"><b>Обрезка фона</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:10px">
        <div class="wrap">${BG_SLOTS.map((s,i)=>`<button class="chip ${i===slotIdx?'active':''}" onclick="window._setCropSlot(${i})">${esc(s.title)}</button>`).join('')}</div>
        <div class="crop-stage" style="aspect-ratio:${sl.ratio};${bgCropStyle(S.user.activeBgUrl, sl.key, crops)}"></div>
        <div class="col">
          <label class="between muted"><span>Позиция X</span><input type="range" min="0" max="1" step="0.02" value="${c.cx}" oninput="window._updCrop('cx',this.value)"/></label>
          <label class="between muted"><span>Позиция Y</span><input type="range" min="0" max="1" step="0.02" value="${c.cy}" oninput="window._updCrop('cy',this.value)"/></label>
          <label class="between muted"><span>Масштаб</span><input type="range" min="1" max="3.5" step="0.05" value="${c.z}" oninput="window._updCrop('z',this.value)"/></label>
        </div>
        <button class="btn btn-cyan" onclick="window._saveCrop()">Сохранить зоны</button>
      </div></div>`);
  };
  window._setCropSlot = i=>{ slotIdx = i; renderCrop(); };
  window._updCrop = (k,v)=>{ const sk=BG_SLOTS[slotIdx].key; crops[sk]=crops[sk]||{cx:.5,cy:.5,z:1}; crops[sk][k]=Number(v); const st=document.querySelector('.crop-stage'); if(st) st.setAttribute('style', `aspect-ratio:${BG_SLOTS[slotIdx].ratio};${bgCropStyle(S.user.activeBgUrl, sk, crops)}`); };
  window._saveCrop = async ()=>{ const r=await api('/api/shop/crops',{method:'POST',body:JSON.stringify({crops})}); S.user=r.user; closeModal(); render(); toast('Зоны обрезки сохранены'); };
  renderCrop();
}

async function buyBgStars(bgId){ try{ const r=await api(`/api/shop/backgrounds/${bgId}/buy-stars`,{method:'POST'}); S.user=r.user; await loadSettingsData(); syncTopGreetingBanner(); render(); toast('Фон куплен!'); }catch(e){ toast(e.message,'err'); } }
async function applyBg(bgId){ try{ const r=await api('/api/shop/backgrounds/apply',{method:'POST',body:JSON.stringify({bgId})}); S.user=r.user; await loadSettingsData(); syncTopGreetingBanner(); render(); }catch(e){ toast(e.message,'err'); } }
async function buyPremByStars(days){ try{ const r=await api('/api/shop/buy-premium-stars',{method:'POST',body:JSON.stringify({days})}); S.user=r.user; syncTopGreetingBanner(); render(); toast(`Premium ${days} дн. активирован!`,'gold'); }catch(e){ toast(e.message,'err'); } }
async function applyReferralCode(){ try{ const r=await api('/api/referrals/apply',{method:'POST',body:JSON.stringify({code:document.getElementById('refApplyInp').value})}); S.user=r.user; await loadSettingsData(); render(); toast('Реферальный код активирован'); }catch(e){ toast(e.message,'err'); } }
async function unlinkTg(){ const r=await api('/api/tg-auth/unlink',{method:'POST'}); S.user=r.user; render(); toast('Telegram отвязан'); }
async function doLogout(){ await api('/api/logout',{method:'POST'}).catch(()=>{}); localStorage.removeItem('carbonup_ma_token'); S.token=''; S.user=null; render(); }

function openShopStarsWindow(){
  const st = S.settings || {};
  const disStars = !!st.payStarsDisabledTg;
  const disGram = !!st.payGramDisabledTg;
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Пополнение баланса</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      ${!disStars?`<div class="gcard col" style="gap:8px;border-color:rgba(255,193,7,.45)">
        <b>Telegram Stars (XTR)</b>
        <div class="muted">1 XTR = ${st.starsPerXtr||1.3} зв. в приложении</div>
        <div class="row"><input id="xtrAmtInp" type="number" class="inp" value="100" min="5"/><button class="btn btn-gold" onclick="payByTgStars()">Оплатить</button></div>
        <div class="wrap">${[50,150,500,1000].map(v=>`<button class="chip" onclick="document.getElementById('xtrAmtInp').value=${v}">${v} XTR</button>`).join('')}</div>
      </div>`:''}
      ${!disGram?`<div class="gcard col" style="gap:8px;border-color:rgba(34,211,238,.45)">
        <b>GRAM / TON (Tonkeeper / @wallet)</b>
        <div class="muted">1 RUB = ${st.starsPerRub||1.3} зв. • 1 GRAM ≈ ${st.gramRubRate||350} RUB</div>
        <div class="row"><input id="gramRubInp" type="number" class="inp" value="250" min="10"/><button class="btn btn-cyan" onclick="payByGram()">Создать счёт</button></div>
      </div>`:''}
      <div id="payCheckoutArea"></div>
    </div></div>`);
}
async function payByTgStars(){
  try{
    const xtr = Number(document.getElementById('xtrAmtInp').value || 100);
    const r = await api('/api/stars/create-order', { method:'POST', body:JSON.stringify({ itemKind:'STARS', starsAmount:xtr }) });
    if (tgApp && tgApp.openInvoice && r.invoiceUrl){
      tgApp.openInvoice(r.invoiceUrl, async (st)=>{
        if (st === 'paid'){
          const b = await api('/api/bootstrap', { method:'POST', body:JSON.stringify({}) });
          if (b.user){ S.user = b.user; syncTopGreetingBanner(); closeModal(); toast(`Оплата ${r.payCode} успешна!`, 'gold'); }
        }
      });
    } else if (r.invoiceUrl){ window.open(r.invoiceUrl, '_blank'); }
    else { toast('Счёт создан: '+r.payCode); }
  }catch(e){ toast(e.message,'err'); }
}
async function payByGram(){
  try{
    const rubAmount = Number(document.getElementById('gramRubInp').value || 100);
    const r = await api('/api/crypto/create-order', { method:'POST', body:JSON.stringify({ itemKind:'STARS', rubAmount }) });
    const area = document.getElementById('payCheckoutArea');
    area.innerHTML = `<div class="gcard col" style="gap:8px;border-color:var(--cyan)">
      <b>Счёт #${r.orderId}: ${r.gramAmount} GRAM (${fmtStars(r.creditedStars)} зв.)</b>
      <div class="muted">Кошелёк: <code>${esc(r.walletAddress)}</code></div>
      <div class="muted">Комментарий (обязательно!): <code>${esc(r.comment)}</code></div>
      <div class="row">
        <a class="btn btn-cyan" style="flex:1" href="${esc(r.tonkeeperUrl)}" target="_blank">Tonkeeper</a>
        <button class="btn btn-emerald" style="flex:1" onclick="verifyGramOrder(${r.orderId})">Проверить</button>
      </div>
      ${r.sandbox?`<button class="btn btn-gold btn-sm" onclick="simSandboxGram(${r.orderId})">Тестовая оплата (Sandbox)</button>`:''}
    </div>`;
  }catch(e){ toast(e.message,'err'); }
}
async function verifyGramOrder(oid){
  const r = await api(`/api/crypto/orders/${oid}/verify`, { method:'POST' });
  if (r.paid){ S.user=r.user; syncTopGreetingBanner(); closeModal(); toast(r.message,'gold'); }
  else toast(r.message);
}
async function simSandboxGram(oid){
  const r = await api(`/api/crypto/orders/${oid}/sandbox-sim`, { method:'POST' });
  if (r.paid){ S.user=r.user; syncTopGreetingBanner(); closeModal(); toast(r.message,'gold'); }
}

async function openNoticesModal(){
  const r = await api('/api/notices/my');
  S.noticesCache = r.notices || [];
  S.unseenNoticeCount = 0;
  await api('/api/notices/mark-seen', { method:'POST' }).catch(()=>{});
  openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
    <div class="modal-hdr"><b>Уведомления</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:8px">
      ${!S.noticesCache.length?`<div class="muted">Уведомлений пока нет</div>`:S.noticesCache.map(n=>`
        <div class="gcard col" style="gap:4px"><b>${esc(n.title)}</b><div>${esc(n.body)}</div></div>
      `).join('')}
    </div></div>`);
}

function ticketStatusMeta(st){
  const k = String(st || 'PENDING').toUpperCase();
  if (k === 'IN_REVIEW') return { label:'На рассмотрении', bg:'linear-gradient(160deg,#0F172A,#1E3A8A 55%,#1D4ED8)', c1:'#2563EB', c2:'#38BDF8', badge:'#3B82F6' };
  if (k === 'APPROVED') return { label:'Одобрено', bg:'linear-gradient(160deg,#062C22,#065F46 55%,#047857)', c1:'#10B981', c2:'#34D399', badge:'#10B981' };
  if (k === 'REJECTED') return { label:'Отказано', bg:'linear-gradient(160deg,#2C0B0E,#7F1D1D 55%,#B91C1C)', c1:'#EF4444', c2:'#FB7185', badge:'#EF4444' };
  if (k === 'TECH_SECTION') return { label:'Тех. раздел', bg:'linear-gradient(160deg,#1E1038,#4C1D95 55%,#6D28D9)', c1:'#8B5CF6', c2:'#C084FC', badge:'#8B5CF6' };
  return { label:'Ожидает', bg:'linear-gradient(160deg,#1E293B,#334155 55%,#475569)', c1:'#475569', c2:'#64748B', badge:'#64748B' };
}
async function openSupportWindow(defaultKind='SUPPORT', adId=0){
  const r = await api('/api/support/my');
  S.supportTickets = r.tickets || [];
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
    <div class="modal-hdr"><b>Поддержка и обращения</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:10px">
      <div class="gcard col" style="gap:8px">
        <input id="supSubj" class="inp" placeholder="Тема обращения" value="${esc(defSubj)}"/>
        <textarea id="supMsg" class="txtarea" rows="3" placeholder="Опишите ваш вопрос...">${esc(defMsg)}</textarea>
        <button class="btn btn-cyan" onclick="submitSupportTicket('${esc(defaultKind)}')">Отправить</button>
      </div>
      ${S.supportTickets.map(t=>{
        const m = ticketStatusMeta(t.status);
        return `<div class="gcard pressable" style="border-color:${m.badge}66" onclick="openTicketFullscreen(${t.id})">
          <div class="between"><b>${esc(t.subject)}</b><span class="badge" style="background:${m.badge}33;color:${m.badge}">${esc(m.label)}</span></div>
          <div class="muted" style="margin-top:4px">${esc(t.messageText.slice(0,90))}</div>
        </div>`;
      }).join('')}
    </div></div>`);
}
function openTicketFullscreen(tid){
  const t = (S.supportTickets||[]).find(x=>x.id===tid);
  if (!t) return;
  const m = ticketStatusMeta(t.status);
  const el = document.createElement('div');
  el.id = 'supportFsOverlay';
  el.className = 'support-fs';
  el.style = `background:${m.bg};--st-c1:${m.c1};--st-c2:${m.c2}`;
  el.innerHTML = `<div class="support-aurora"><div class="sup-orb o1"></div><div class="sup-orb o2"></div></div>
    <div class="modal-hdr"><b>Тикет #${t.id} • ${esc(m.label)}</b><button class="icon-circle" onclick="closeSupportFullscreen()">${ic('close',16)}</button></div>
    <div class="modal-body col" style="gap:12px">
      <div class="gcard col"><b>${esc(t.subject)}</b><div>${esc(t.messageText)}</div></div>
      ${t.replyText?`<div class="gcard col"><b>Ответ ${t.adminName?esc(t.adminName):'поддержки'}</b><div>${esc(t.replyText)}</div></div>`:'<div class="muted">Ожидает ответа оператора...</div>'}
    </div>`;
  document.body.appendChild(el);
  syncTgBackButton();
}
async function submitSupportTicket(kind){
  try{
    await api('/api/support/create', { method:'POST', body:JSON.stringify({ ticketKind:kind, subject:document.getElementById('supSubj').value, message:document.getElementById('supMsg').value }) });
    toast('Обращение отправлено!'); openSupportWindow(kind);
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
    { id:'ads', ok:can('manageAds'), ic:'sparkles', t:'Реклама и Макеты', d:'Области на любой странице, авто-адаптация и режим редактирования', col:'#22D3EE' },
    { id:'users', ok:can('manageUsers'), ic:'users', t:'Пользователи', d:'Поиск, аудит (8 вкладок), баланс, Premium, баны', col:'#38BDF8' },
    { id:'cases', ok:can('manageCases'), ic:'gift', t:'Кейсы и Призы', d:'Создание, редактирование дропов, веса и картинки', col:'#FFC107' },
    { id:'games', ok:can('manageGames'), ic:'gamepad', t:'Игры', d:'Доступность (Вкл / Ограничена / Скрыта), лимиты, edge', col:'#00E676' },
    { id:'withdrawals', ok:can('manageWithdrawals'), ic:'wallet', t:'Заявки на вывод', d:'Ручное одобрение / отклонение NFT и звёзд', col:'#F472B6' },
    { id:'economy', ok:can('manageEconomy'), ic:'scale', t:'Экономика и Прибыль', d:'Резерв, комиссия дома, лимиты выплат, курсы', col:'#38BDF8' },
    { id:'shop', ok:can('manageShop'), ic:'palette', t:'Фоны магазина', d:'Добавление и удаление фонов', col:'#A78BFA' },
    { id:'support', ok:can('manageSupport'), ic:'headphones', t:'Техподдержка', d:'Ответы на тикеты и скрытие ника', col:'#10B981' },
    { id:'security', ok:can('manageSecurity'), ic:'key', t:'Код безопасности', d:'Поиск аккаунта по 5-значному коду', col:'#FACC15' },
    { id:'lip', ok:can('viewLipAccounts'), ic:'wifi', t:'lip-аккаунты', d:'Общие Wi-Fi сети и мультиаккаунты', col:'#FB923C' },
    { id:'special', ok:u.isAdmin, ic:'wrench', t:'Спец. действия', d:'Тех. работы, сезоны, стекло, Stars/TON, Super-Admin', col:'#EF4444' },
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
  stage.innerHTML = `<div class="screen-scroll with-top-banner screen-anim col" style="gap:${sm.gap}px">
    ${renderEditModeHeaderBanner('admin')}
    ${renderAdZone('admin','TOP')}
    <div class="h2">Админ-панель CarbonUp</div>
    ${renderAdZone('admin','AFTER_HEADER')}
    ${renderAdAwareBody('admin', menuHtml)}
    ${renderAdZone('admin','BETWEEN')}
    ${renderAdZone('admin','BOTTOM')}
  </div>`;
}

async function openAdminSec(sec){
  S.adminSection = sec;
  S.adminSelectedUser = null;
  if (sec==='ads'){ await loadAdsData(true); }
  if (sec==='users'){ const r=await api('/api/mini-admin/users'); S.adminUsers=r.users||[]; }
  if (sec==='withdrawals'){ const r=await api('/api/mini-admin/withdrawals?status=PENDING'); S.adminWithdrawals=r.withdrawals||[]; }
  if (sec==='support'){ const r=await api('/api/mini-admin/support'); S.adminSupport=r.tickets||[]; }
  render();
}

function renderAdminSubscreen(stage){
  if (S.adminSection === 'ads') return renderAdminAdsSub(stage);
  if (S.adminSection === 'users') return renderAdminUsersSub(stage);
  if (S.adminSection === 'cases') return renderAdminCasesSub(stage);
  if (S.adminSection === 'games') return renderAdminGamesSub(stage);
  if (S.adminSection === 'withdrawals') return renderAdminWithdrawalsSub(stage);
  if (S.adminSection === 'economy') return renderAdminEconomySub(stage);
  if (S.adminSection === 'shop') return renderAdminShopSub(stage);
  if (S.adminSection === 'support') return renderAdminSupportSub(stage);
  if (S.adminSection === 'security') return renderAdminSecuritySub(stage);
  if (S.adminSection === 'lip') return renderAdminLipSub(stage);
  return renderAdminSpecialSub(stage);
}

function adminSubShell(title, innerHtml){
  return `<div class="screen-scroll with-top-banner screen-anim col" style="gap:10px">
    <div class="between"><button class="btn btn-ghost btn-sm" onclick="S.adminSection='menu';render()">${ic('arrowL',15)}<span>Меню</span></button><b>${esc(title)}</b><span></span></div>
    ${innerHtml}
  </div>`;
}

function renderAdminUsersSub(stage){
  if (S.adminSelectedUser){
    const au = S.adminSelectedUser, ad = S.adminAuditData || {};
    const tabs = [['info','Инфо'],['inv','Инвентарь'],['games','Игры'],['wds','Выводы'],['warns','Преды'],['chg','Профиль'],['net','Онлайн/Wi-Fi'],['pay','Stars/GRAM']];
    let tb = '';
    if (S.adminAuditTab==='info'){
      tb = `<div class="gcard col" style="gap:8px">
        <div class="between"><span>Баланс</span><b>${fmtStars(au.stars)} зв.</b></div>
        <div class="row"><input id="admDeltaStars" type="number" class="inp" placeholder="+/- звёзд" value="100"/><button class="btn btn-gold btn-sm" onclick="admUserAct(${au.id},{action:'stars',delta:Number(document.getElementById('admDeltaStars').value)})">Изменить зв.</button></div>
        <div class="wrap">
          <button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:10})">+10д Prem</button>
          <button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:30})">+30д Prem</button>
          <button class="btn btn-gold btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:-1})">Prem Навсегда</button>
          <button class="btn btn-danger btn-sm" onclick="admUserAct(${au.id},{action:'premium',days:0})">Снять Prem</button>
        </div>
        ${S.user.isAdmin?`<div class="row"><select id="admRoleSel" class="sel"><option value="USER" ${au.role==='USER'?'selected':''}>USER</option><option value="MODERATOR" ${au.role==='MODERATOR'?'selected':''}>MODERATOR</option><option value="ADMIN" ${au.role==='ADMIN'?'selected':''}>ADMIN</option></select><button class="btn btn-cyan btn-sm" onclick="admUserAct(${au.id},{action:'role',role:document.getElementById('admRoleSel').value})">Роль</button></div>`:''}
        <div class="row">
          <button class="btn btn-ghost btn-sm" onclick="admWarnPrompt(${au.id})">Пред</button>
          ${au.isBanned?`<button class="btn btn-emerald btn-sm" onclick="admUserAct(${au.id},{action:'ban',hours:-1})">Разбан</button>`:`<button class="btn btn-danger btn-sm" onclick="admBanPrompt(${au.id})">Бан</button>`}
        </div>
      </div>`;
    } else if (S.adminAuditTab==='inv'){
      tb = (ad.inventory||[]).map(x=>`<div class="gcard between"><span>${esc(x.title)}</span><span class="muted">${fmtStars(x.starsValue)} зв. • ${x.status}</span></div>`).join('') || '<div class="muted">Пусто</div>';
    } else if (S.adminAuditTab==='games'){
      tb = (ad.games||[]).map(x=>`<div class="gcard between"><span>${esc(x.summary)}</span><span>${fmtStars(x.bet)} -> ${fmtStars(x.payout)}</span></div>`).join('') || '<div class="muted">Нет игр</div>';
    } else if (S.adminAuditTab==='wds'){
      tb = (ad.withdrawals||[]).map(x=>`<div class="gcard between"><span>#${x.id} ${esc(x.giftTitle||x.starsAmount+' зв.')}</span><span>${x.status}</span></div>`).join('') || '<div class="muted">Нет выводов</div>';
    } else if (S.adminAuditTab==='warns'){
      tb = (ad.warnings||[]).map(x=>`<div class="gcard">${esc(x.reason)}</div>`).join('') || '<div class="muted">Нет предупреждений</div>';
    } else if (S.adminAuditTab==='chg'){
      tb = (ad.changes||[]).map(x=>`<div class="gcard">${esc(x.field)}: ${esc(x.oldVal)} -> ${esc(x.newVal)}</div>`).join('') || '<div class="muted">Нет изменений</div>';
    } else if (S.adminAuditTab==='net'){
      const n = ad.network||{};
      tb = `<div class="gcard col"><div>Модель: ${esc(n.deviceModel||'-')}</div><div>ОС: ${esc(n.deviceOs||'-')}</div><div>Wi-Fi: ${esc(n.lastWifi||'-')}</div></div>`;
    } else {
      tb = [...(ad.starsOrders||[]).map(o=>`<div class="gcard between"><span>Stars ${esc(o.payCode)}</span><span>${o.starsAmount} XTR (${o.status})</span></div>`),
            ...(ad.gramOrders||[]).map(o=>`<div class="gcard between"><span>GRAM #${o.id}</span><span>${o.gramAmount} GRAM (${o.status})</span></div>`)].join('') || '<div class="muted">Нет платежей</div>';
    }
    stage.innerHTML = adminSubShell(`Аудит @${au.login}`, `
      <button class="btn btn-ghost btn-sm" onclick="S.adminSelectedUser=null;render()">Назад к списку</button>
      <div class="wrap">${tabs.map(t=>`<button class="chip ${S.adminAuditTab===t[0]?'active':''}" onclick="S.adminAuditTab='${t[0]}';render()">${t[1]}</button>`).join('')}</div>
      ${tb}
    `);
    return;
  }
  stage.innerHTML = adminSubShell('Пользователи', `
    <div class="row"><input id="admUserQ" class="inp" placeholder="Поиск по логину, имени, ID, коду"/><button class="btn btn-cyan btn-sm" onclick="searchAdmUsers()">Найти</button></div>
    ${(S.adminUsers||[]).map(u=>`<div class="gcard pressable between" onclick="openAdmAudit(${u.id})">
      <div><b>@${esc(u.login)}</b> ${renderRoleBadgeHtml(u)}<div class="muted">${esc(u.fullName)} • ${fmtStars(u.stars)} зв.</div></div>
      ${ic('arrowR',16)}
    </div>`).join('')}
  `);
}
async function searchAdmUsers(){ const q=document.getElementById('admUserQ').value; const r=await api('/api/mini-admin/users?q='+encodeURIComponent(q)); S.adminUsers=r.users||[]; render(); }
async function openAdmAudit(uid){ const r=await api(`/api/mini-admin/users/${uid}/audit`); S.adminSelectedUser=r.user; S.adminAuditData=r; S.adminAuditTab='info'; render(); }
async function admUserAct(uid, body){ try{ const r=await api(`/api/mini-admin/users/${uid}/action`,{method:'POST',body:JSON.stringify(body)}); S.adminSelectedUser=r.user; toast('Выполнено'); openAdmAudit(uid); }catch(e){ toast(e.message,'err'); } }
function admWarnPrompt(uid){ const r=prompt('Причина предупреждения:'); if(r) admUserAct(uid,{action:'warn',reason:r}); }
function admBanPrompt(uid){ const h=prompt('Часов бана (0 = навсегда):','24'); if(h!==null){ const r=prompt('Причина бана:','Нарушение правил')||'Нарушение правил'; admUserAct(uid,{action:'ban',hours:Number(h),reason:r}); } }

function renderAdminCasesSub(stage){
  stage.innerHTML = adminSubShell('Кейсы и призы', `
    <button class="btn btn-cyan" onclick="openAdmCaseEditor(null)">+ Создать кейс</button>
    ${(S.cases||[]).map(c=>`<div class="gcard between">
      <div><b>${esc(c.title)}</b> (${fmtStars(c.priceStars)} зв.)<div class="muted">Предметов: ${(c.prizes||[]).length} • Открытий: ${c.openedCount}</div></div>
      <div class="row"><button class="btn btn-ghost btn-sm" onclick="openAdmCaseEditor(${c.id})">Ред.</button><button class="btn btn-danger btn-sm" onclick="delAdmCase(${c.id})">${ic('trash',14)}</button></div>
    </div>`).join('')}
  `);
}
function openAdmCaseEditor(cid){
  const c = cid ? (S.cases||[]).find(x=>x.id===cid) : { id:0, title:'', subtitle:'', badgeText:'', priceStars:50, accentColor:'#22D3EE', imageUrl:'/api/gift-art/case_neon_start', isActive:true, sortOrder:10, prizes:[] };
  window._editCase = JSON.parse(JSON.stringify(c));
  const draw = ()=>{
    const ec = window._editCase;
    openModal(`<div class="modal-sheet"><div class="sheet-handle"></div>
      <div class="modal-hdr"><b>${ec.id?'Редактор кейса':'Новый кейс'}</b><button class="icon-circle" onclick="closeModal()">${ic('close',16)}</button></div>
      <div class="modal-body col" style="gap:8px">
        <input class="inp" placeholder="Название" value="${esc(ec.title)}" oninput="window._editCase.title=this.value"/>
        <input class="inp" placeholder="Описание" value="${esc(ec.subtitle)}" oninput="window._editCase.subtitle=this.value"/>
        <div class="row"><input type="number" class="inp" placeholder="Цена в зв." value="${ec.priceStars}" oninput="window._editCase.priceStars=Number(this.value)"/><input class="inp" placeholder="Бейдж (VIP/ХИТ)" value="${esc(ec.badgeText)}" oninput="window._editCase.badgeText=this.value"/></div>
        <div class="row"><input class="inp" placeholder="URL или загрузите фото" value="${esc(ec.imageUrl)}" oninput="window._editCase.imageUrl=this.value"/><label class="ios-file-btn btn btn-ghost btn-sm">Фото<input id="admCaseImg" class="ios-file-inp" type="file" accept="image/*"/></label></div>
        <div class="between"><b>Призы (${ec.prizes.length})</b><button class="btn btn-cyan btn-sm" onclick="window._addCasePrize()">+ Приз</button></div>
        ${ec.prizes.map((p,i)=>`<div class="gcard col" style="gap:5px;padding:8px">
          <div class="row">
            <select class="sel" onchange="window._editCase.prizes[${i}].prizeType=this.value">
              <option value="NFT_GIFT" ${p.prizeType==='NFT_GIFT'?'selected':''}>NFT подарок</option>
              <option value="REGULAR_GIFT" ${p.prizeType==='REGULAR_GIFT'?'selected':''}>Обычный подарок</option>
              <option value="STARS" ${p.prizeType==='STARS'?'selected':''}>Звёзды</option>
              <option value="PREMIUM" ${p.prizeType==='PREMIUM'?'selected':''}>Premium (-1 = Навсегда)</option>
            </select>
            <select class="sel" onchange="window._applyPreset(${i},this.value)">
              <option value="">Пресет подарка...</option>
              ${GIFT_PRESETS.map(g=>`<option value="${g.slug}" ${p.giftSlug===g.slug?'selected':''}>${esc(g.title)} (${g.stars})</option>`).join('')}
            </select>
          </div>
          <div class="row">
            <input class="inp" placeholder="Название" value="${esc(p.title)}" oninput="window._editCase.prizes[${i}].title=this.value"/>
            <input type="number" class="inp" style="max-width:84px" title="Звёзд" value="${p.starsValue}" oninput="window._editCase.prizes[${i}].starsValue=Number(this.value)"/>
            <input type="number" class="inp" style="max-width:74px" title="Вес" value="${p.weight}" oninput="window._editCase.prizes[${i}].weight=Number(this.value)"/>
            <button class="btn btn-danger btn-sm" onclick="window._editCase.prizes.splice(${i},1);window._redrawCaseModal()">X</button>
          </div>
        </div>`).join('')}
        <button class="btn btn-emerald" onclick="window._saveEditCase()">Сохранить кейс</button>
      </div></div>`);
    bindIosFileInput('admCaseImg', async (files)=>{ window._editCase.imageUrl = await fileToBase64(files[0]); draw(); });
  };
  window._redrawCaseModal = draw;
  window._addCasePrize = ()=>{ window._editCase.prizes.push({prizeType:'REGULAR_GIFT',giftSlug:'reg_bear',title:'Мишка',rarity:'COMMON',starsValue:15,premDays:0,weight:100,imageUrl:'/api/gift-art/reg_bear'}); draw(); };
  window._applyPreset = (idx, slug)=>{ const g=GIFT_PRESETS.find(x=>x.slug===slug); if(!g)return; const p=window._editCase.prizes[idx]; p.giftSlug=g.slug; p.title=g.title; p.rarity=g.rarity; p.starsValue=g.stars; p.imageUrl='/api/gift-art/'+g.slug; draw(); };
  window._saveEditCase = async ()=>{ await api('/api/mini-admin/cases/save',{method:'POST',body:JSON.stringify(window._editCase)}); closeModal(); await loadCasesData(); render(); toast('Кейс сохранён'); };
  draw();
}
async function delAdmCase(cid){ if(!confirm('Удалить кейс?'))return; await api('/api/mini-admin/cases/'+cid,{method:'DELETE'}); await loadCasesData(); render(); }

function renderAdminGamesSub(stage){
  stage.innerHTML = adminSubShell('Управление играми', (S.games||[]).map(g=>`<div class="gcard col" style="gap:8px">
    <div class="between"><b>${esc(g.title)} (${esc(g.gameKey)})</b>
      <select id="gmSt_${g.gameKey}" class="sel" style="max-width:155px">
        <option value="ENABLED" ${g.statusTag==='ENABLED'?'selected':''}>Включена</option>
        <option value="RESTRICTED" ${g.statusTag==='RESTRICTED'?'selected':''}>Ограничена</option>
        <option value="HIDDEN" ${g.statusTag==='HIDDEN'?'selected':''}>Скрыта</option>
      </select>
    </div>
    <div class="row">
      <input id="gmMin_${g.gameKey}" type="number" class="inp" title="Мин. ставка" value="${g.minBet}"/>
      <input id="gmMax_${g.gameKey}" type="number" class="inp" title="Макс. ставка" value="${g.maxBet}"/>
      <input id="gmEdge_${g.gameKey}" type="number" class="inp" title="House Edge %" value="${g.houseEdgePct}"/>
    </div>
    <button class="btn btn-cyan btn-sm" onclick="saveAdmGame('${esc(g.gameKey)}','${esc(g.title)}','${esc(g.subtitle)}','${esc(g.imageUrl)}')">Сохранить</button>
  </div>`).join(''));
}
async function saveAdmGame(k, title, subtitle, imageUrl){
  await api('/api/mini-admin/games/'+encodeURIComponent(k), { method:'POST', body:JSON.stringify({
    title, subtitle, imageUrl,
    statusTag: document.getElementById('gmSt_'+k).value,
    minBet: Number(document.getElementById('gmMin_'+k).value),
    maxBet: Number(document.getElementById('gmMax_'+k).value),
    houseEdgePct: Number(document.getElementById('gmEdge_'+k).value),
  })});
  await loadGamesData(); toast('Игра обновлена'); render();
}

function renderAdminWithdrawalsSub(stage){
  stage.innerHTML = adminSubShell('Заявки на вывод', !(S.adminWithdrawals||[]).length ? '<div class="gcard muted">Ожидающих заявок нет</div>' : S.adminWithdrawals.map(w=>`
    <div class="gcard col" style="gap:8px">
      <div class="between"><b>#${w.id} • @${esc(w.userLogin)}</b><span class="badge b-gold">${esc(w.kind)}</span></div>
      <div>${esc(w.giftTitle || (fmtStars(w.starsAmount)+' зв.'))} -> <code>${esc(w.targetAddress)}</code></div>
      ${w.userNote?`<div class="muted">Примечание: ${esc(w.userNote)}</div>`:''}
      <div class="row">
        <button class="btn btn-emerald btn-sm" style="flex:1" onclick="resolveAdmWd(${w.id},'APPROVED')">Одобрить</button>
        <button class="btn btn-danger btn-sm" style="flex:1" onclick="resolveAdmWd(${w.id},'REJECTED')">Отклонить (вернуть)</button>
      </div>
    </div>
  `).join(''));
}
async function resolveAdmWd(id, decision){
  const note = prompt(decision==='APPROVED'?'Комментарий (необязательно):':'Причина отказа:', '') || '';
  await api(`/api/mini-admin/withdrawals/${id}/resolve`, { method:'POST', body:JSON.stringify({ decision, adminNote:note }) });
  toast('Заявка обработана'); openAdminSec('withdrawals');
}

function renderAdminEconomySub(stage){
  const st = S.settings || {};
  stage.innerHTML = adminSubShell('Экономика и прибыль', `<div class="gcard col" style="gap:10px">
    <div class="between"><span>Приход (ставки / депозиты)</span><b style="color:var(--emerald)">+${fmtStars(st.economyTotalIn)} зв.</b></div>
    <div class="between"><span>Расход (выигрыши / выводы)</span><b style="color:var(--red)">-${fmtStars(st.economyTotalOut)} зв.</b></div>
    <div class="between"><span>Текущий резерв</span><b style="color:var(--gold2)">${fmtStars(st.economyReserve)} зв.</b></div>
    <div class="row"><label style="flex:1"><div class="muted">House Edge %</div><input id="ecEdge" type="number" class="inp" value="${st.houseEdgePct||12}"/></label>
      <label style="flex:1"><div class="muted">Макс. доля выплаты от резерва</div><input id="ecRatio" type="number" step="0.05" class="inp" value="${st.maxPayoutRatio||0.4}"/></label></div>
    <div class="row"><label style="flex:1"><div class="muted">Мин. резерв (зв.)</div><input id="ecMinRes" type="number" class="inp" value="${st.minReserveStars||250}"/></label>
      <label style="flex:1"><div class="muted">Буст средних побед %</div><input id="ecBoost" type="number" class="inp" value="${st.luckyWinBoostPct||15}"/></label></div>
    <div class="row"><label style="flex:1"><div class="muted">Звёзд за 1 RUB</div><input id="ecSpr" type="number" step="0.1" class="inp" value="${st.starsPerRub||1.3}"/></label>
      <label style="flex:1"><div class="muted">Звёзд за 1 XTR</div><input id="ecSpx" type="number" step="0.1" class="inp" value="${st.starsPerXtr||1.3}"/></label></div>
    <button class="btn btn-cyan" onclick="saveAdmEconomy()">Сохранить параметры экономики</button>
  </div>`);
}
async function saveAdmEconomy(){
  const r = await api('/api/mini-admin/economy', { method:'POST', body:JSON.stringify({
    houseEdgePct: Number(document.getElementById('ecEdge').value),
    maxPayoutRatio: Number(document.getElementById('ecRatio').value),
    minReserveStars: Number(document.getElementById('ecMinRes').value),
    luckyWinBoostPct: Number(document.getElementById('ecBoost').value),
    starsPerRub: Number(document.getElementById('ecSpr').value),
    starsPerXtr: Number(document.getElementById('ecSpx').value),
  }) });
  S.settings = r.settings; toast('Экономика обновлена'); render();
}

function renderAdminShopSub(stage){
  stage.innerHTML = adminSubShell('Фоны магазина', `<div class="gcard col" style="gap:8px">
    <input id="nbTitle" class="inp" placeholder="Название фона"/>
    <div class="row"><input id="nbStars" type="number" class="inp" value="50" placeholder="Цена в зв."/><input id="nbRub" type="number" class="inp" value="39" placeholder="RUB"/></div>
    <input id="nbUrl" class="inp" placeholder="URL изображения или загрузите фото"/>
    <div class="row"><label class="ios-file-btn btn btn-ghost btn-sm" style="flex:1">Выбрать фото<input id="nbFile" class="ios-file-inp" type="file" accept="image/*"/></label><button class="btn btn-cyan btn-sm" style="flex:1" onclick="createAdmBg()">Добавить фон</button></div>
  </div>
  ${(S.shopBgs||[]).map(b=>`<div class="gcard between"><span>${esc(b.title)} (${fmtStars(b.priceStars)} зв.)</span><button class="btn btn-danger btn-sm" onclick="delAdmBg(${b.id})">Удалить</button></div>`).join('')}`);
  bindIosFileInput('nbFile', async (files)=>{ document.getElementById('nbUrl').value = await fileToBase64(files[0]); });
}
async function createAdmBg(){ await api('/api/mini-admin/shop/backgrounds',{method:'POST',body:JSON.stringify({title:document.getElementById('nbTitle').value,priceStars:Number(document.getElementById('nbStars').value),priceRub:Number(document.getElementById('nbRub').value),imageUrl:document.getElementById('nbUrl').value})}); await loadSettingsData(); render(); toast('Фон добавлен'); }
async function delAdmBg(id){ await api('/api/mini-admin/shop/backgrounds/'+id,{method:'DELETE'}); await loadSettingsData(); render(); }

function renderAdminSupportSub(stage){
  stage.innerHTML = adminSubShell('Техподдержка', !(S.adminSupport||[]).length ? '<div class="gcard muted">Тикетов нет</div>' : S.adminSupport.map(t=>`
    <div class="gcard col" style="gap:6px">
      <div class="between"><b>#${t.id} @${esc(t.userLogin)} • ${esc(t.subject)}</b><span class="badge b-gold">${t.status}</span></div>
      <div class="muted">${esc(t.messageText)}</div>
      <div class="row">
        <button class="btn btn-cyan btn-sm" onclick="admReplyTicket(${t.id},'APPROVED')">Одобрить + ответить</button>
        <button class="btn btn-danger btn-sm" onclick="admReplyTicket(${t.id},'REJECTED')">Отказать</button>
      </div>
    </div>
  `).join(''));
}
async function admReplyTicket(tid, st){
  const rep = prompt('Ответ пользователю:', '') || '';
  const hide = confirm('Скрыть ваш ник при ответе?');
  await api(`/api/mini-admin/support/${tid}/reply`, { method:'POST', body:JSON.stringify({ status:st, replyText:rep, hideAdminNick:hide }) });
  toast('Ответ отправлен'); openAdminSec('support');
}

function renderAdminSecuritySub(stage){
  stage.innerHTML = adminSubShell('Поиск по коду безопасности', `<div class="gcard col" style="gap:10px">
    <div class="row"><input id="secSearchInp" class="inp" maxlength="5" placeholder="5-значный код"/><button class="btn btn-cyan btn-sm" onclick="lookupSecCode()">Найти</button></div>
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
    <div class="gcard col" style="gap:10px;border-color:rgba(34,211,238,.45)">
      <b>Визуальный редактор на страницах</b>
      <div class="muted">Перейдите на любой экран в режиме редактирования, чтобы выделить область прямо в нужном месте и сразу увидеть, как подстроятся соседние блоки.</div>
      <div class="wrap">${AD_PAGES.map(pg=>`<button class="chip" onclick="jumpToAdEditPage('${esc(pg.key)}')">${ic('edit',12,'#22D3EE')}<span>${esc(pg.title)}</span></button>`).join('')}</div>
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
      <label class="between"><span>Принудительно отключить Жидкое стекло</span>${renderToggleHtml(`onchange="updSys({forceDisableGlassMiniApp:this.checked})"`, st.forceDisableGlassMiniApp)}</label>
      <label class="between"><span>Принудительно отключить плавающие тумблеры</span>${renderToggleHtml(`onchange="updSys({forceDisableFloatingMiniApp:this.checked})"`, st.forceDisableFloatingMiniApp)}</label>
      <label class="between"><span>Отключить вход по Telegram</span>${renderToggleHtml(`onchange="updSys({tgAuthDisabledMiniApp:this.checked})"`, st.tgAuthDisabledMiniApp)}</label>
      <label class="between"><span>Отключить оплату Telegram Stars</span>${renderToggleHtml(`onchange="updSys({payStarsDisabledTg:this.checked})"`, st.payStarsDisabledTg)}</label>
      <label class="between"><span>Отключить оплату GRAM</span>${renderToggleHtml(`onchange="updSys({payGramDisabledTg:this.checked})"`, st.payGramDisabledTg)}</label>
      <label class="between"><span>Sandbox тест оплат</span>${renderToggleHtml(`onchange="updSys({paymentSandbox:this.checked})"`, st.paymentSandbox)}</label>
    </div>
    <div class="gcard col" style="gap:8px">
      <b>Сезоны и тарифы</b>
      <label class="between"><span>Снег</span>${renderToggleHtml(`onchange="updSys({snowEnabled:this.checked})"`, st.snowEnabled)}</label>
      <label class="between"><span>Осень</span>${renderToggleHtml(`onchange="updSys({autumnEnabled:this.checked})"`, st.autumnEnabled)}</label>
      <label class="between"><span>Весна</span>${renderToggleHtml(`onchange="updSys({springEnabled:this.checked})"`, st.springEnabled)}</label>
      <label class="between"><span>Лето</span>${renderToggleHtml(`onchange="updSys({summerEnabled:this.checked})"`, st.summerEnabled)}</label>
      <label class="between"><span>Хэллоуин</span>${renderToggleHtml(`onchange="updSys({halloweenEnabled:this.checked})"`, st.halloweenEnabled)}</label>
      <input id="spTonAddr" class="inp" placeholder="TON кошелёк" value="${esc(st.tonWalletAddress||'')}"/>
      <button class="btn btn-cyan btn-sm" onclick="updSys({tonWalletAddress:document.getElementById('spTonAddr').value})">Сохранить кошелёк</button>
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
  host.innerHTML = `<div class="bottom-bar-wrap"><div class="bottom-bar">
    <div class="nav-pill" style="width:calc(${pctW}% - 3px);transform:translateX(${idx*100}%)"></div>
    ${tabs.map(t=>`<button class="nav-item ${S.tab===t.id?'active':''}" onclick="switchTab('${t.id}')">${t.svg}<span>${t.lbl}</span></button>`).join('')}
  </div></div>`;
}
function switchTab(tabId){
  S._animateTab = S.tab !== tabId;
  S.tab = tabId;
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
  const privBypass = S.user.isAdmin || (S.user.isModerator && st.maintenanceAllowModerators) || (st.maintenanceAllowFastConnect && S.user.permissions?.fastConnect);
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
  syncBottomBar();
  syncLayoutEditFab();
}

async function onUserReady(){
  applyThemeAndGlass();
  startSeasonalRenderer();
  await Promise.all([loadCasesData(), loadGamesData(), loadSettingsData()]).catch(()=>{});
  render();
  if (S.activePollTimer) clearInterval(S.activePollTimer);
  S.activePollTimer = setInterval(async ()=>{
    if (!S.user || Date.now() < (S._pickingFileUntil||0)) return;
    try{
      const r = await api('/api/heartbeat', { method:'POST', body:JSON.stringify({ deltaSec:12, device:{ model:navigator.platform, os:'Mini App' } }) });
      S.user = r.user; S.settings = r.settings || S.settings;
      S.unseenNoticeCount = r.unseenNoticeCount || 0;
      if (r.ads && !S.layoutEditMode) S.ads = r.ads;
      syncTopGreetingBanner();
    }catch(_){}
  }, 12000);
}

async function bootstrapApp(){
  try{
    const initData = tgApp ? tgApp.initData : '';
    const r = await api('/api/bootstrap', { method:'POST', body:JSON.stringify({ initData, device:{ model:navigator.platform, os:'Telegram Mini App' } }) });
    S.settings = r.settings || {};
    S.ads = r.ads || [];
    applyThemeAndGlass();
    startSeasonalRenderer();
    if (!r.authenticated){ S.user = null; render(); return; }
    S.token = r.token; localStorage.setItem('carbonup_ma_token', S.token);
    S.user = r.user; S.unseenNoticeCount = r.unseenNoticeCount || 0;
    await onUserReady();
  }catch(e){ toast('Ошибка запуска: '+e.message,'err'); render(); }
}

bootstrapApp();
</script>
</body>
</html>""".replace(
    "__GIFT_PRESETS_JSON__",
    json.dumps(TG_NFT_GIFTS + TG_REGULAR_GIFTS, ensure_ascii=False),
)


# ==============================================================================
# 11. MEDIA, WEBHOOK & SERVER STARTUP
# ==============================================================================
async def handle_index(_request: web.Request) -> web.Response:
    return web.Response(text=MINI_APP_HTML, content_type="text/html", charset="utf-8")


async def handle_admin_portal(_request: web.Request) -> web.Response:
    return web.Response(text=ADMIN_PORTAL_HTML, content_type="text/html", charset="utf-8")


async def handle_gift_art(request: web.Request) -> web.Response:
    slug = request.match_info.get("slug", "stars_pack")
    svg = build_gift_art_svg(slug)
    return web.Response(text=svg, content_type="image/svg+xml", charset="utf-8")


async def handle_avatar_media(request: web.Request) -> web.Response:
    uid = int(request.match_info.get("uid", 0))
    with db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT avatar_b64 FROM carbonup_profiles WHERE rec_uid=%s", (uid,))
            r = cur.fetchone()
    raw = str((r or {}).get("avatar_b64") or "")
    if raw.startswith("data:"):
        m = re.match(r"data:([^;]+);base64,(.*)", raw, re.S)
        if m:
            return web.Response(body=base64.b64decode(m.group(2)), content_type=m.group(1))
    return web.Response(body=MINI_PNG_ICON, content_type="image/png")


async def handle_tonconnect_manifest(request: web.Request) -> web.Response:
    capture_public_url(request)
    base = get_public_url() or f"{request.scheme}://{request.host}"
    return web.json_response({"url": base, "name": "CarbonUp", "iconUrl": f"{base}/icon.png"})


async def handle_icon_png(_request: web.Request) -> web.Response:
    return web.Response(body=MINI_PNG_ICON, content_type="image/png")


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
    global HTTP_SESSION, BOT_POLL_TASK, LOGIN_ALERTS_TASK
    HTTP_SESSION = aiohttp.ClientSession()
    init_db()
    pub = get_public_url()
    if USE_WEBHOOK and pub and BOT_TOKEN:
        await tg_api("setWebhook", {"url": f"{pub}/webhook", "secret_token": WEBHOOK_SECRET})
    elif ENABLE_BOT_POLLING and BOT_TOKEN:
        BOT_POLL_TASK = asyncio.create_task(bot_poll_loop())
    LOGIN_ALERTS_TASK = asyncio.create_task(login_alerts_loop())


async def on_cleanup(_app: web.Application) -> None:
    for t in (BOT_POLL_TASK, LOGIN_ALERTS_TASK, REALTIME_NOTIFY_TASK):
        if t:
            t.cancel()
    if HTTP_SESSION:
        await HTTP_SESSION.close()
    if DB_POOL:
        DB_POOL.close()


def create_app() -> web.Application:
    app = web.Application(client_max_size=25 * 1024 * 1024, middlewares=[error_middleware])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/admin", handle_admin_portal)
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

    app.router.add_get("/api/shop/backgrounds", api_shop_backgrounds)
    app.router.add_post("/api/shop/backgrounds/{bg_id}/buy-stars", api_shop_buy_bg_stars)
    app.router.add_post("/api/shop/backgrounds/apply", api_shop_apply_bg)
    app.router.add_post("/api/shop/crops", api_shop_save_crops)
    app.router.add_post("/api/shop/claim-daily", api_shop_claim_daily)
    app.router.add_post("/api/shop/buy-premium-stars", api_shop_buy_premium_stars)

    app.router.add_post("/api/stars/create-order", api_stars_create_order)
    app.router.add_get("/api/stars/my-orders", api_stars_my_orders)
    app.router.add_post("/api/stars/ack-celebrated", api_stars_ack_celebrated)
    app.router.add_post("/api/crypto/create-order", api_crypto_create_order)
    app.router.add_post("/api/crypto/orders/{order_id}/verify", api_crypto_verify)
    app.router.add_post("/api/crypto/orders/{order_id}/sandbox-sim", api_crypto_sandbox_sim)

    app.router.add_get("/api/cases", api_cases_list)
    app.router.add_post("/api/cases/{case_id}/open", api_cases_open)
    app.router.add_get("/api/inventory", api_inventory_list)
    app.router.add_post("/api/inventory/{inv_id}/sell", api_inventory_sell)
    app.router.add_post("/api/inventory/sell-all", api_inventory_sell_all)
    app.router.add_get("/api/withdrawals/my", api_withdrawals_my)
    app.router.add_post("/api/withdrawals/create", api_withdrawals_create)

    app.router.add_get("/api/games", api_games_list)
    app.router.add_post("/api/games/coinflip/play", api_game_coinflip_play)
    app.router.add_post("/api/games/dice/play", api_game_dice_play)
    app.router.add_post("/api/games/wheel/play", api_game_wheel_play)
    app.router.add_post("/api/games/mines/start", api_game_mines_start)
    app.router.add_post("/api/games/mines/reveal", api_game_mines_reveal)
    app.router.add_post("/api/games/mines/cashout", api_game_mines_cashout)
    app.router.add_post("/api/games/crash/start", api_game_crash_start)
    app.router.add_post("/api/games/crash/check", api_game_crash_check)
    app.router.add_post("/api/games/crash/cashout", api_game_crash_cashout)

    app.router.add_get("/api/support/my", api_support_my)
    app.router.add_post("/api/support/create", api_support_create)
    app.router.add_get("/api/notices/my", api_notices_my)
    app.router.add_post("/api/notices/mark-seen", api_notices_mark_seen)

    app.router.add_get("/api/mini-admin/users", api_ma_users)
    app.router.add_get("/api/mini-admin/users/{uid}/audit", api_ma_user_audit)
    app.router.add_post("/api/mini-admin/users/{uid}/action", api_ma_user_action)
    app.router.add_post("/api/mini-admin/cases/save", api_ma_case_save)
    app.router.add_delete("/api/mini-admin/cases/{case_id}", api_ma_case_delete)
    app.router.add_post("/api/mini-admin/games/{game_key}", api_ma_game_update)
    app.router.add_get("/api/mini-admin/withdrawals", api_ma_withdrawals_list)
    app.router.add_post("/api/mini-admin/withdrawals/{wid}/resolve", api_ma_withdrawal_resolve)
    app.router.add_post("/api/mini-admin/economy", api_ma_economy_update)
    app.router.add_post("/api/mini-admin/shop/backgrounds", api_ma_bg_create)
    app.router.add_delete("/api/mini-admin/shop/backgrounds/{bg_id}", api_ma_bg_delete)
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
    app.router.add_get("/api/web-admin/dashboard", api_web_adm_dashboard)
    app.router.add_post("/api/web-admin/withdrawals/{wid}/resolve", api_web_adm_wd_resolve)
    app.router.add_post("/api/web-admin/broadcast", api_web_adm_broadcast)

    return app


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    web.run_app(create_app(), host="0.0.0.0", port=PORT)
