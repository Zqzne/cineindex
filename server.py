#!/usr/bin/env python3
"""CineIndex local server and read-only movie rating aggregator."""

from __future__ import annotations

import html
import json
import os
import random
import re
import socket
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
HOST = os.environ.get("CINEINDEX_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))
CACHE_TTL = 30 * 60
CACHE: dict[str, tuple[float, Any]] = {}
CACHE_LOCK = threading.Lock()

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

RECOMMENDATION_POOL = [
    {"imdbId": "tt0111161", "title": "肖申克的救赎", "originalTitle": "The Shawshank Redemption", "year": 1994, "imdbScore": 9.3, "tag": "影史经典"},
    {"imdbId": "tt0068646", "title": "教父", "originalTitle": "The Godfather", "year": 1972, "imdbScore": 9.2, "tag": "黑帮经典"},
    {"imdbId": "tt0468569", "title": "蝙蝠侠：黑暗骑士", "originalTitle": "The Dark Knight", "year": 2008, "imdbScore": 9.1, "tag": "超级英雄"},
    {"imdbId": "tt0050083", "title": "十二怒汉", "originalTitle": "12 Angry Men", "year": 1957, "imdbScore": 9.0, "tag": "法庭经典"},
    {"imdbId": "tt0108052", "title": "辛德勒的名单", "originalTitle": "Schindler's List", "year": 1993, "imdbScore": 9.0, "tag": "历史剧情"},
    {"imdbId": "tt0816692", "title": "星际穿越", "originalTitle": "Interstellar", "year": 2014, "imdbScore": 8.7, "tag": "科幻史诗"},
    {"imdbId": "tt0133093", "title": "黑客帝国", "originalTitle": "The Matrix", "year": 1999, "imdbScore": 8.7, "tag": "科幻经典"},
    {"imdbId": "tt0118799", "title": "美丽人生", "originalTitle": "Life Is Beautiful", "year": 1997, "imdbScore": 8.6, "tag": "意大利经典"},
    {"imdbId": "tt0102926", "title": "沉默的羔羊", "originalTitle": "The Silence of the Lambs", "year": 1991, "imdbScore": 8.6, "tag": "悬疑惊悚"},
    {"imdbId": "tt0114369", "title": "七宗罪", "originalTitle": "Se7en", "year": 1995, "imdbScore": 8.6, "tag": "悬疑惊悚"},
    {"imdbId": "tt0245429", "title": "千与千寻", "originalTitle": "Spirited Away", "year": 2001, "imdbScore": 8.6, "tag": "动画经典"},
    {"imdbId": "tt0482571", "title": "致命魔术", "originalTitle": "The Prestige", "year": 2006, "imdbScore": 8.5, "tag": "悬疑佳作"},
    {"imdbId": "tt0110413", "title": "这个杀手不太冷", "originalTitle": "Léon: The Professional", "year": 1994, "imdbScore": 8.5, "tag": "动作经典"},
    {"imdbId": "tt6751668", "title": "寄生虫", "originalTitle": "Parasite", "year": 2019, "imdbScore": 8.5, "tag": "奥斯卡最佳影片"},
    {"imdbId": "tt0253474", "title": "钢琴家", "originalTitle": "The Pianist", "year": 2002, "imdbScore": 8.5, "tag": "历史剧情"},
    {"imdbId": "tt15239678", "title": "沙丘 2", "originalTitle": "Dune: Part Two", "year": 2024, "imdbScore": 8.4, "tag": "科幻史诗"},
    {"imdbId": "tt4633694", "title": "蜘蛛侠：平行宇宙", "originalTitle": "Spider-Man: Into the Spider-Verse", "year": 2018, "imdbScore": 8.4, "tag": "动画创新"},
    {"imdbId": "tt2380307", "title": "寻梦环游记", "originalTitle": "Coco", "year": 2017, "imdbScore": 8.4, "tag": "皮克斯动画"},
    {"imdbId": "tt15398776", "title": "奥本海默", "originalTitle": "Oppenheimer", "year": 2023, "imdbScore": 8.2, "tag": "诺兰作品"},
    {"imdbId": "tt0347149", "title": "哈尔的移动城堡", "originalTitle": "Howl's Moving Castle", "year": 2004, "imdbScore": 8.2, "tag": "奇幻动画"},
    {"imdbId": "tt0120382", "title": "楚门的世界", "originalTitle": "The Truman Show", "year": 1998, "imdbScore": 8.2, "tag": "经典剧情"},
    {"imdbId": "tt0096283", "title": "龙猫", "originalTitle": "My Neighbor Totoro", "year": 1988, "imdbScore": 8.1, "tag": "治愈动画"},
    {"imdbId": "tt0106332", "title": "霸王别姬", "originalTitle": "Farewell My Concubine", "year": 1993, "imdbScore": 8.1, "tag": "华语经典"},
    {"imdbId": "tt2278388", "title": "布达佩斯大饭店", "originalTitle": "The Grand Budapest Hotel", "year": 2014, "imdbScore": 8.1, "tag": "韦斯·安德森"},
    {"imdbId": "tt3659388", "title": "火星救援", "originalTitle": "The Martian", "year": 2015, "imdbScore": 8.0, "tag": "硬核科幻"},
    {"imdbId": "tt0338564", "title": "无间道", "originalTitle": "Infernal Affairs", "year": 2002, "imdbScore": 8.0, "tag": "香港经典"},
    {"imdbId": "tt0118694", "title": "花样年华", "originalTitle": "In the Mood for Love", "year": 2000, "imdbScore": 8.0, "tag": "爱情经典"},
    {"imdbId": "tt2543164", "title": "降临", "originalTitle": "Arrival", "year": 2016, "imdbScore": 7.9, "tag": "科幻佳作"},
    {"imdbId": "tt0190332", "title": "卧虎藏龙", "originalTitle": "Crouching Tiger, Hidden Dragon", "year": 2000, "imdbScore": 7.8, "tag": "武侠经典"},
    {"imdbId": "tt6710474", "title": "瞬息全宇宙", "originalTitle": "Everything Everywhere All at Once", "year": 2022, "imdbScore": 7.7, "tag": "创意佳作"},
    {"imdbId": "tt1375666", "title": "盗梦空间", "originalTitle": "Inception", "year": 2010, "imdbScore": 8.8, "tag": "科幻经典"},
    {"imdbId": "tt0137523", "title": "搏击俱乐部", "originalTitle": "Fight Club", "year": 1999, "imdbScore": 8.8, "tag": "邪典经典"},
    {"imdbId": "tt0109830", "title": "阿甘正传", "originalTitle": "Forrest Gump", "year": 1994, "imdbScore": 8.8, "tag": "人生寓言"},
    {"imdbId": "tt0110912", "title": "低俗小说", "originalTitle": "Pulp Fiction", "year": 1994, "imdbScore": 8.8, "tag": "非线性叙事"},
]
RECOMMENDATION_MIN_SCORE = 7.5

IMAGE_HOSTS = {
    *(f"img{i}.doubanio.com" for i in range(1, 10)),
    "images.metahub.space",
    "live.metahub.space",
    "m.media-amazon.com",
    "ia.media-imdb.com",
}
MAX_IMAGE_BYTES = 8_000_000


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        return None


IMAGE_OPENER = urllib.request.build_opener(NoRedirectHandler())


def image_candidates(*values: Any) -> list[str]:
    candidates = []
    for value in values:
        if not isinstance(value, str):
            continue
        url = value.strip()
        if url.startswith("https://") and url not in candidates:
            candidates.append(url)
    return candidates


def poster_candidates(imdb_id: str, *values: Any) -> list[str]:
    return image_candidates(*values, f"https://images.metahub.space/poster/medium/{imdb_id}/img")


def recommendation_card(item: dict[str, Any]) -> dict[str, Any]:
    posters = item.get("posterCandidates") or poster_candidates(item["imdbId"])
    return {**item, "poster": item.get("poster") or posters[0], "posterCandidates": posters}


def hydrate_imdb_scores(movies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fill recommendation badges that were cached before a rating became available."""
    missing = [movie for movie in movies if as_float(movie.get("imdbScore")) is None]
    if not missing:
        return movies

    def load(movie: dict[str, Any]) -> float | None:
        try:
            return as_float(fetch_cinemeta(movie["imdbId"]).get("imdbScore"))
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(load, movie) for movie in missing]
        for movie, future in zip(missing, futures):
            score = future.result()
            if score is not None:
                movie["imdbScore"] = score
    return movies


def imdb_top250_movies() -> list[dict[str, Any]]:
    key = "recommendations:imdb-top250"
    cached = cache_get(key)
    if cached is not None:
        return cached
    try:
        rows = json.loads((ROOT / "imdb_top250.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = RECOMMENDATION_POOL
    movies = []
    seen = set()
    for index, row in enumerate(rows if isinstance(rows, list) else [], 1):
        imdb_id = str(row.get("imdbId") or "")
        if not re.fullmatch(r"tt\d{7,8}", imdb_id, re.I) or imdb_id.lower() in seen:
            continue
        seen.add(imdb_id.lower())
        score = as_float(row.get("imdbScore"))
        if score is None or score < RECOMMENDATION_MIN_SCORE:
            continue
        movies.append({
            "imdbId": imdb_id.lower(),
            "title": plain_text(row.get("title") or row.get("originalTitle")),
            "originalTitle": plain_text(row.get("originalTitle") or row.get("title")),
            "year": row.get("year"),
            "imdbScore": score,
            "tag": plain_text(row.get("tag")) or f"IMDb Top 250 #{row.get('rank') or index}",
        })
    cache_set(key, movies, ttl=24 * 60 * 60)
    return movies


def douban_hot_seed_movies() -> list[dict[str, Any]]:
    key = "recommendations:douban-hot-seed"
    cached = cache_get(key)
    if cached is not None:
        return cached
    try:
        rows = json.loads((ROOT / "douban_hot_seed.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
    movies = []
    seen = set()
    for row in rows if isinstance(rows, list) else []:
        imdb_id = str(row.get("imdbId") or "").lower()
        if not re.fullmatch(r"tt\d{7,8}", imdb_id) or imdb_id in seen:
            continue
        seen.add(imdb_id)
        movies.append({
            **row,
            "imdbId": imdb_id,
            "title": plain_text(row.get("title") or row.get("originalTitle")),
            "originalTitle": plain_text(row.get("originalTitle") or row.get("title")),
            "imdbScore": as_float(row.get("imdbScore")),
            "tag": "豆瓣近期热门",
        })
    cache_set(key, movies, ttl=24 * 60 * 60)
    return movies


def fetch_douban_hot_movies() -> list[dict[str, Any]]:
    key = "recommendations:douban-hot"
    cached = cache_get(key)
    if cached is not None:
        return cached
    seed_movies = douban_hot_seed_movies()
    url = "https://m.douban.com/rexxar/api/v2/subject_collection/movie_hot/items?start=0&count=30"
    try:
        data = request_json(url, referer="https://m.douban.com/movie/", mobile=True, timeout=16)
    except Exception:
        cache_set(key, seed_movies, ttl=15 * 60)
        return seed_movies
    items = data.get("subject_collection_items", []) if isinstance(data, dict) else []

    def resolve(item: dict[str, Any]) -> dict[str, Any] | None:
        subject_id = re.search(r"(\d+)", str(item.get("url") or item.get("uri") or ""))
        if not item.get("title") or not subject_id:
            return None
        try:
            detail = fetch_douban_detail(subject_id.group(1))
            match = match_douban_to_imdb(item, detail)
        except Exception:
            return None
        if not match or not match.get("imdbId"):
            return None
        imdb_id = str(match["imdbId"]).lower()
        cover = (item.get("cover") or {}).get("url") if isinstance(item.get("cover"), dict) else None
        posters = poster_candidates(imdb_id, cover, match.get("poster"))
        movie = {
            "imdbId": imdb_id,
            "title": re.sub(r"[\u200b-\u200d\ufeff]", "", plain_text(item.get("title"))),
            "originalTitle": plain_text(match.get("title") or detail.get("original_title")),
            "year": match.get("year") or item.get("year") or detail.get("year"),
            "imdbScore": None,
            "tag": "豆瓣近期热门",
            "poster": posters[0],
            "posterCandidates": posters,
        }
        try:
            movie["imdbScore"] = as_float(fetch_cinemeta(imdb_id).get("imdbScore"))
        except Exception:
            pass
        return movie

    movies = list(seed_movies)
    movie_indexes = {movie["imdbId"]: index for index, movie in enumerate(movies)}
    seen = set(movie_indexes)
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(resolve, item) for item in items if isinstance(item, dict)]
        for future in as_completed(futures):
            movie = future.result()
            if not movie:
                continue
            if movie["imdbId"] in seen:
                movies[movie_indexes[movie["imdbId"]]] = movie
            else:
                seen.add(movie["imdbId"])
                movie_indexes[movie["imdbId"]] = len(movies)
                movies.append(movie)
    movies.sort(key=lambda item: str(item.get("year") or ""), reverse=True)
    movies = hydrate_imdb_scores(movies)
    cache_set(key, movies, ttl=6 * 60 * 60)
    return movies


def random_recommendations(exclude_ids: set[str] | None = None, count: int = 6) -> list[dict[str, Any]]:
    top250 = imdb_top250_movies()
    douban_hot = hydrate_imdb_scores(fetch_douban_hot_movies())
    excluded = {item.lower() for item in (exclude_ids or set())}
    chooser = random.SystemRandom()

    def sample_source(source: list[dict[str, Any]], needed: int) -> list[dict[str, Any]]:
        eligible = [item for item in source if item["imdbId"].lower() not in excluded]
        return chooser.sample(eligible, min(needed, len(eligible)))

    hot_count = min(3, len(douban_hot))
    selected = sample_source(douban_hot, hot_count)
    selected.extend(sample_source(top250, count - len(selected)))
    selected_ids = {item["imdbId"].lower() for item in selected}
    if len(selected) < count:
        remaining = [
            item for item in [*douban_hot, *top250]
            if item["imdbId"].lower() not in excluded and item["imdbId"].lower() not in selected_ids
        ]
        selected.extend(chooser.sample(remaining, min(count - len(selected), len(remaining))))
        selected_ids = {item["imdbId"].lower() for item in selected}
    if len(selected) < count:
        fallback = [item for item in [*douban_hot, *top250] if item["imdbId"].lower() not in selected_ids]
        selected.extend(chooser.sample(fallback, min(count - len(selected), len(fallback))))
    chooser.shuffle(selected)
    return [recommendation_card(item) for item in selected[:count]]


def allowed_image_url(value: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(value)
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or host not in IMAGE_HOSTS:
        return False
    if parsed.username or parsed.password:
        return False
    return port in (None, 443 if parsed.scheme == "https" else 80)


def fetch_image(url: str) -> tuple[bytes, str]:
    host = urllib.parse.urlparse(url).hostname or ""
    headers = {
        "User-Agent": MOBILE_UA if host.endswith("doubanio.com") else UA,
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    }
    if host.endswith("doubanio.com"):
        headers["Referer"] = "https://movie.douban.com/"
    req = urllib.request.Request(url, headers=headers)
    with IMAGE_OPENER.open(req, timeout=16) as response:
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type not in {"image/jpeg", "image/png", "image/webp", "image/gif", "image/avif"}:
            raise ValueError("图片源返回了不支持的内容")
        data = response.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise ValueError("图片文件过大")
        return data, content_type


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def cache_get(key: str) -> Any | None:
    with CACHE_LOCK:
        item = CACHE.get(key)
        if not item:
            return None
        expires, value = item
        if expires < time.time():
            CACHE.pop(key, None)
            return None
        return value


def cache_set(key: str, value: Any, ttl: int = CACHE_TTL) -> None:
    with CACHE_LOCK:
        if len(CACHE) > 300:
            CACHE.clear()
        CACHE[key] = (time.time() + ttl, value)


def request_text(url: str, *, referer: str | None = None, mobile: bool = False, timeout: int = 14) -> str:
    headers = {"User-Agent": MOBILE_UA if mobile else UA, "Accept": "text/html,application/json,*/*"}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read(5_000_000)
        charset = response.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def request_json(url: str, *, referer: str | None = None, mobile: bool = False, timeout: int = 14) -> Any:
    return json.loads(request_text(url, referer=referer, mobile=mobile, timeout=timeout))


def as_float(value: Any) -> float | None:
    try:
        text = str(value).strip().replace(",", "")
        if text.endswith("%"):
            text = text[:-1]
        number = float(text)
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def compact_number(value: Any) -> int | None:
    try:
        return int(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def plain_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(value)))).strip()


def normalize(value: Any) -> str:
    text = unicodedata.normalize("NFKD", plain_text(value)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "", text)


def identity_key(value: Any) -> str:
    """Keep Unicode letters so Chinese and other non-Latin titles remain distinguishable."""
    text = unicodedata.normalize("NFKC", plain_text(value)).casefold()
    return "".join(character for character in text if character.isalnum())


def title_keys(value: Any) -> set[str]:
    return {key for key in (identity_key(value), normalize(value)) if key}


def person_keys(value: Any) -> set[str]:
    return title_keys(value)


def person_names_match(left: Any, right: Any) -> bool:
    """Match common metadata variants such as an omitted middle name/initial."""
    if person_keys(left) & person_keys(right):
        return True
    left_parts = [part for part in re.split(r"\s+", plain_text(left)) if part]
    right_parts = [part for part in re.split(r"\s+", plain_text(right)) if part]
    if len(left_parts) < 2 or len(right_parts) < 2:
        return False
    if normalize(left_parts[-1]) != normalize(right_parts[-1]):
        return False
    left_first = normalize(left_parts[0])
    right_first = normalize(right_parts[0])
    return left_first == right_first or (
        min(len(left_first), len(right_first)) == 1
        and left_first[0] == right_first[0]
    )


COUNTRY_ALIASES = {
    "中国": "china", "中国大陆": "china", "内地": "china",
    "中国香港": "hongkong", "香港": "hongkong", "hongkong": "hongkong",
    "中国台湾": "taiwan", "台湾": "taiwan", "taiwan": "taiwan",
    "美国": "usa", "加拿大": "canada", "英国": "uk", "法国": "france",
    "比利时": "belgium", "印度": "india", "日本": "japan", "韩国": "southkorea",
    "南韩": "southkorea", "德国": "germany", "意大利": "italy", "西班牙": "spain",
    "澳大利亚": "australia", "新西兰": "newzealand", "爱尔兰": "ireland",
    "瑞典": "sweden", "丹麦": "denmark", "挪威": "norway", "芬兰": "finland",
    "荷兰": "netherlands", "瑞士": "switzerland", "奥地利": "austria",
    "巴西": "brazil", "墨西哥": "mexico", "阿根廷": "argentina",
    "俄罗斯": "russia", "苏联": "ussr", "土耳其": "turkey", "伊朗": "iran",
    "泰国": "thailand", "印度尼西亚": "indonesia", "新加坡": "singapore",
    "南非": "southafrica", "希腊": "greece", "波兰": "poland",
    "unitedstates": "usa", "unitedstatesofamerica": "usa", "usa": "usa",
    "unitedkingdom": "uk", "greatbritain": "uk", "uk": "uk",
    "southkorea": "southkorea", "republicofkorea": "southkorea",
    "newzealand": "newzealand", "ussr": "ussr", "sovietunion": "ussr",
}


def country_key(value: Any) -> str:
    key = identity_key(value)
    return COUNTRY_ALIASES.get(key, key)


def search_key(value: Any) -> str:
    text = unicodedata.normalize("NFKC", plain_text(value)).casefold()
    return re.sub(r"\s+", " ", text).strip()


def slugify(value: str, separator: str = "-") -> str:
    text = unicodedata.normalize("NFKD", plain_text(value)).encode("ascii", "ignore").decode("ascii").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"['’`]", "", text)
    text = re.sub(r"[^a-z0-9]+", separator, text)
    return re.sub(re.escape(separator) + r"+", separator, text).strip(separator)


def source_base(name: str) -> dict[str, Any]:
    return {"name": name, "score": None, "max": None, "count": None, "url": None, "status": "error", "message": "", "retrievedAt": now_iso()}


def find_jsonld_movies(document: str) -> list[dict[str, Any]]:
    movies: list[dict[str, Any]] = []
    blocks = re.findall(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", document, re.I | re.S)
    for block in blocks:
        try:
            cleaned = re.sub(r"^\s*/\*\s*<!\[CDATA\[\s*\*/", "", block)
            cleaned = re.sub(r"/\*\s*\]\]>\s*\*/\s*$", "", cleaned)
            data = json.loads(cleaned.strip())
        except (ValueError, TypeError):
            continue

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                kind = value.get("@type")
                kinds = kind if isinstance(kind, list) else [kind]
                if "Movie" in kinds or "Film" in kinds:
                    movies.append(value)
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(data)
    return movies


def movie_year(movie: dict[str, Any], document: str = "") -> int | None:
    for key in ("dateCreated", "datePublished", "releaseDate"):
        match = re.search(r"(19|20)\d{2}", str(movie.get(key, "")))
        if match:
            return int(match.group(0))
    title = plain_text(movie.get("name", ""))
    match = re.search(r"\((19|20)\d{2}\)", title)
    if match:
        return int(match.group(0))
    if document:
        match = re.search(r"<title[^>]*>.*?\((19|20)\d{2}\)", document, re.I | re.S)
        if match:
            return int(match.group(1))
    return None


def person_names(movie: dict[str, Any], field: str) -> list[str]:
    values = movie.get(field, [])
    if isinstance(values, dict):
        values = [values]
    if not isinstance(values, list):
        return []
    names = []
    for item in values:
        if isinstance(item, dict):
            names.append(str(item.get("name", "")))
        elif isinstance(item, str):
            names.append(item)
    return [name for name in names if name]


def director_names(movie: dict[str, Any]) -> list[str]:
    return person_names(movie, "director")


def title_matches(candidate: str, actual: str, year: int | None) -> bool:
    actual_name = re.sub(r"\((19|20)\d{2}\)\s*$", "", plain_text(actual)).strip()
    a, b = normalize(candidate), normalize(actual_name)
    if not a or not b:
        return True
    exact = a == b
    close = (a in b or b in a) and min(len(a), len(b)) >= 5
    return year is None or exact or close


def directors_match(base: dict[str, Any], movie: dict[str, Any]) -> bool:
    return any(
        person_names_match(base_name, page_name)
        for base_name in base.get("director", [])
        for page_name in director_names(movie)
    )


def page_identity_matches(base: dict[str, Any], movie: dict[str, Any]) -> bool:
    """Reject same-title pages when their director or cast identifies another film."""
    base_directors = {key for name in base.get("director", []) for key in person_keys(name)}
    page_directors = {key for name in director_names(movie) for key in person_keys(name)}
    if base_directors and page_directors:
        return bool(base_directors & page_directors) or directors_match(base, movie)
    base_cast = {key for name in base.get("cast", []) for key in person_keys(name)}
    page_cast = {key for name in person_names(movie, "actor") for key in person_keys(name)}
    if base_cast and page_cast:
        return bool(base_cast & page_cast)
    return True


def year_compatible(base: dict[str, Any], page_year: int | None, movie: dict[str, Any]) -> bool:
    expected = str(base.get("year") or "")
    if not expected or not page_year:
        return True
    try:
        if abs(int(expected) - int(page_year)) <= 1:
            return True
    except (TypeError, ValueError):
        return True
    return directors_match(base, movie)


def imdb_search(query: str) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(query)
    url = f"https://v3.sg.media-imdb.com/suggestion/x/{encoded}.json"
    data = request_json(url, timeout=12)
    results = []
    for item in data.get("d", [])[:20]:
        imdb_id = str(item.get("id", ""))
        if not re.fullmatch(r"tt\d{7,8}", imdb_id):
            continue
        kind = str(item.get("q", "")).lower()
        if any(word in kind for word in ("series", "episode", "podcast")):
            continue
        image = item.get("i") or {}
        image_url = (image.get("imageUrl") or image.get("url")) if isinstance(image, dict) else None
        posters = poster_candidates(imdb_id, image_url)
        results.append({
            "imdbId": imdb_id,
            "title": plain_text(item.get("l") or item.get("q")),
            "year": item.get("y"),
            "cast": plain_text(item.get("s")),
            "poster": posters[0],
            "posterCandidates": posters,
            "rank": item.get("rank"),
            "type": "movie",
        })
    return results


def infer_year_from_imdb(base: dict[str, Any], query: str = "") -> Any:
    # Cinemeta occasionally carries a stale year for same-title remakes. Prefer the
    # year attached to the exact IMDb ID in IMDb's own suggestion records.
    seen = set()
    for term in (base.get("title"), query):
        text = plain_text(term)
        key = identity_key(text)
        if not key or key in seen:
            continue
        seen.add(key)
        try:
            for item in imdb_search(text):
                if item.get("imdbId") == base.get("imdbId") and item.get("year"):
                    return item.get("year")
        except Exception:
            continue
    return base.get("year")


def search_movies(query: str, year: int | None = None) -> dict[str, Any]:
    key = f"search:v3:{search_key(query)}:{year or ''}"
    cached = cache_get(key)
    if cached:
        return cached
    cacheable = True
    unavailable = False

    if re.fullmatch(r"tt\d{7,8}", query, re.I):
        imdb_id = query.lower()
        try:
            meta = request_json(f"https://v3-cinemeta.strem.io/meta/movie/{imdb_id}.json", timeout=12).get("meta", {})
            posters = poster_candidates(imdb_id, meta.get("poster"))
            results = [{
                "imdbId": imdb_id,
                "title": plain_text(meta.get("name")),
                "year": meta.get("year"),
                "cast": "、".join(meta.get("cast", [])[:3]),
                "poster": posters[0],
                "posterCandidates": posters,
                "rank": None,
                "type": "movie",
            }]
        except Exception:
            unavailable = True
            results = []
    else:
        try:
            results = imdb_search(query)
        except Exception:
            unavailable = True
            results = []
        if contains_cjk(query):
            results, cacheable = chinese_search_fallback(query, results, year)

    if year:
        results = [item for item in results if str(item.get("year")) == str(year)]

    payload = {"query": query, "results": results[:10]}
    if unavailable and not results:
        payload["unavailable"] = True
    if results and cacheable:
        cache_set(key, payload, ttl=6 * 60 * 60)
    return payload


def fetch_imdb_graphql_rating(imdb_id: str) -> float | None:
    """Read IMDb's own rating from the GraphQL endpoint used by imdb.com.

    The title HTML page sits behind an AWS WAF challenge for non-browser
    clients, so scraping JSON-LD fails even when IMDb clearly has a rating.
    """
    query = (
        "query CineIndexTitleRating($id: ID!) {"
        " title(id: $id) { ratingsSummary { aggregateRating } }"
        "}"
    )
    payload = json.dumps({
        "query": query,
        "variables": {"id": imdb_id},
        "operationName": "CineIndexTitleRating",
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.graphql.imdb.com/",
        data=payload,
        method="POST",
        headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-imdb-client-name": "imdb-web-next",
            "x-imdb-user-country": "US",
            "x-imdb-user-language": "en-US",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            data = json.loads(response.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
    title = (data.get("data") or {}).get("title") if isinstance(data, dict) else None
    summary = (title or {}).get("ratingsSummary") if isinstance(title, dict) else None
    value = as_float((summary or {}).get("aggregateRating")) if isinstance(summary, dict) else None
    return value if value is not None and value <= 10 else None


def fetch_imdb_rating_fallback(imdb_id: str) -> float | None:
    """Fill Cinemeta's rating gaps without substituting another platform's score."""
    key = f"imdb-rating-fallback:{imdb_id}"
    cached = cache_get(key)
    if cached is not None:
        return cached

    score = None
    try:
        rows = json.loads((ROOT / "imdb_rating_overrides.json").read_text(encoding="utf-8"))
        row = next((item for item in rows if str(item.get("imdbId", "")).lower() == imdb_id.lower()), {})
        verified_at = datetime.strptime(str(row.get("verifiedAt", "")), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - verified_at).days <= 30:
            score = as_float(row.get("score"))
            if score is not None and score > 10:
                score = None
    except (OSError, ValueError, TypeError):
        pass

    if score is None:
        score = fetch_imdb_graphql_rating(imdb_id)

    if score is None:
        try:
            document = request_text(f"https://www.imdb.com/title/{imdb_id}/", referer="https://www.imdb.com/", timeout=12)
            movies = find_jsonld_movies(document)
            for movie in movies:
                aggregate = movie.get("aggregateRating") or {}
                value = as_float(aggregate.get("ratingValue"))
                if value is not None and value <= 10:
                    score = value
                    break
        except Exception:
            pass

    cache_set(key, score, ttl=6 * 60 * 60 if score is not None else 15 * 60)
    return score


def fetch_cinemeta(imdb_id: str) -> dict[str, Any]:
    url = f"https://v3-cinemeta.strem.io/meta/movie/{imdb_id}.json"
    meta = request_json(url, timeout=14).get("meta", {})
    if not meta:
        raise ValueError("Cinemeta 未返回影片资料")
    rating = as_float(meta.get("imdbRating"))
    if rating is None:
        rating = fetch_imdb_rating_fallback(imdb_id)
    return {
        "imdbId": imdb_id,
        "title": plain_text(meta.get("name")),
        "year": meta.get("year"),
        "runtime": plain_text(meta.get("runtime")),
        "genres": [plain_text(v) for v in meta.get("genre", meta.get("genres", [])) if plain_text(v)],
        "countries": [plain_text(v) for v in str(meta.get("country", "")).split(",") if plain_text(v)],
        "director": [plain_text(v) for v in meta.get("director", []) if plain_text(v)],
        "cast": [plain_text(v) for v in meta.get("cast", [])[:8] if plain_text(v)],
        "writer": [plain_text(v) for v in meta.get("writer", [])[:5] if plain_text(v)],
        "synopsis": plain_text(meta.get("description")),
        "poster": meta.get("poster"),
        "backdrop": meta.get("background"),
        "released": plain_text(meta.get("released"))[:10],
        "awards": plain_text(meta.get("awards")),
        "imdbScore": rating,
        "imdbUrl": f"https://www.imdb.com/title/{imdb_id}/",
    }


def douban_suggest_once(query: str) -> list[dict[str, Any]]:
    url = f"https://movie.douban.com/j/subject_suggest?q={urllib.parse.quote(query)}"
    data = request_json(url, referer="https://movie.douban.com/", timeout=14)
    items = []
    for row in data if isinstance(data, list) else []:
        if row.get("type") and row.get("type") != "movie":
            continue
        subtitle = plain_text(row.get("sub_title"))
        subject_id = str(row.get("id") or "")
        if not subject_id.isdigit():
            continue
        items.append({
            "id": subject_id,
            "title": plain_text(row.get("title")),
            "year": str(row.get("year") or ""),
            "cardSubtitle": subtitle,
            "originalTitle": subtitle,
            "poster": row.get("img"),
            "score": None,
            "count": None,
        })
    return items


def douban_search_once(query: str) -> list[dict[str, Any]]:
    key = f"douban-search:{search_key(query)}"
    cached = cache_get(key)
    if cached is not None:
        return cached
    params = urllib.parse.urlencode({"type": "movie", "q": query, "start": 0, "count": 10})
    url = f"https://m.douban.com/rexxar/api/v2/search/subjects?{params}"
    items = []
    search_error = None
    try:
        data = request_json(url, referer="https://m.douban.com/search/", mobile=True, timeout=14)
        for row in data.get("subjects", {}).get("items", []):
            target = row.get("target", row)
            rating = target.get("rating") or {}
            subtitle = plain_text(target.get("card_subtitle"))
            subject_id = str(target.get("id") or row.get("target_id") or "")
            if not subject_id.isdigit():
                continue
            items.append({
                "id": subject_id,
                "title": plain_text(target.get("title")),
                "year": str(target.get("year") or ""),
                "cardSubtitle": subtitle,
                # card_subtitle is not a stable schema: it may start with countries,
                # genres, directors, or cast. Only use an explicit original title.
                "originalTitle": plain_text(target.get("original_title")),
                "poster": target.get("cover_url") or target.get("pic"),
                "score": as_float(rating.get("value")),
                "count": compact_number(rating.get("count")),
            })
    except Exception as exc:
        search_error = exc
    if not items:
        try:
            items = douban_suggest_once(query)
        except Exception as exc:
            if search_error:
                raise search_error
            raise exc
    if items:
        cache_set(key, items, ttl=30 * 60)
    return items


def contains_cjk(value: Any) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", plain_text(value)))


def make_short_review(text: Any, source: str, url: str, author: Any = "", rating: Any = "") -> dict[str, Any]:
    cleaned = plain_text(text)
    if not cleaned:
        return {}
    return {
        "text": cleaned,
        "source": plain_text(source),
        "url": plain_text(url),
        "author": plain_text(author),
        "rating": plain_text(rating),
    }


def fetch_douban_short_reviews(subject_url: str) -> list[dict[str, Any]]:
    match = re.search(r"/subject/(\d+)", subject_url or "")
    if not match:
        return []
    subject_id = match.group(1)
    key = f"douban-short-reviews:{subject_id}"
    cached = cache_get(key)
    if cached is not None:
        return cached
    url = f"https://m.douban.com/rexxar/api/v2/movie/{subject_id}/interests?count=20&order_by=hot&start=0"
    data = None
    for mobile in (True, False):
        try:
            data = request_json(
                url,
                referer=f"https://m.douban.com/movie/subject/{subject_id}/",
                mobile=mobile,
                timeout=14,
            )
            break
        except Exception:
            continue
    if data is None:
        # Do not keep a transient outage looking like "no reviews" for a long time.
        cache_set(key, [], ttl=1 * 60)
        return []
    reviews = []
    seen = set()
    for item in data.get("interests", []) if isinstance(data, dict) else []:
        comment = plain_text(item.get("comment"))
        if not comment:
            continue
        dedupe_key = normalize(comment)
        if dedupe_key in seen:
            continue
        user = item.get("user") or {}
        rating = item.get("rating") or {}
        score = as_float(rating.get("value"))
        review = make_short_review(
            comment,
            "豆瓣",
            f"https://movie.douban.com/subject/{subject_id}/comments/",
            user.get("name"),
            f"{score:g}/5" if score else "",
        )
        if review:
            reviews.append(review)
            seen.add(dedupe_key)
        if len(reviews) >= 12:
            break
    cache_set(key, reviews, ttl=6 * 60 * 60)
    return reviews


def translated_chinese_search(query: str, year: int | None = None) -> list[dict[str, Any]]:
    """Last-resort identity lookup when Douban search and detail are both unavailable."""
    if not contains_cjk(query):
        return []
    key = f"title-translation:{search_key(query)}"
    translations = cache_get(key)
    if translations is None:
        params = urllib.parse.urlencode({"q": query, "langpair": "zh-CN|en"})
        try:
            data = request_json(f"https://api.mymemory.translated.net/get?{params}", timeout=12)
        except Exception:
            return []
        if str(data.get("responseStatus")) != "200":
            return []
        values = [data.get("responseData", {}).get("translatedText")]
        values.extend(match.get("translation") for match in data.get("matches", []) if isinstance(match, dict))
        translations = []
        seen = set()
        for value in values:
            text = plain_text(value)
            translation_key = normalize(text)
            if text and translation_key and translation_key not in seen:
                seen.add(translation_key)
                translations.append(text)
        if translations:
            cache_set(key, translations, ttl=24 * 60 * 60)

    matches = []
    seen_ids = set()
    for translation in translations:
        try:
            suggestions = imdb_search(translation)
        except Exception:
            continue
        translation_keys = title_keys(translation)
        exact = [item for item in suggestions if translation_keys & title_keys(item.get("title"))]
        for item in exact:
            imdb_id = item.get("imdbId")
            if imdb_id and imdb_id not in seen_ids:
                seen_ids.add(imdb_id)
                matches.append({**item, "originalTitle": item.get("title")})
        if matches:
            break
    if year:
        def year_distance(item: dict[str, Any]) -> int:
            try:
                return abs(int(item.get("year")) - year)
            except (TypeError, ValueError):
                return 999
        matches.sort(key=year_distance)
    return matches[:10]


def fetch_douban_html_detail(subject_id: str) -> dict[str, Any]:
    """Recover public Douban metadata when the JSON detail endpoint is rate limited."""
    document = request_text(
        f"https://m.douban.com/movie/subject/{subject_id}/",
        referer="https://m.douban.com/",
        mobile=True,
        timeout=14,
    )

    def class_text(class_name: str) -> str:
        match = re.search(rf'<div[^>]+class="[^"]*\b{re.escape(class_name)}\b[^"]*"[^>]*>(.*?)</div>', document, re.I | re.S)
        return plain_text(match.group(1)) if match else ""

    title = class_text("sub-title")
    if not title:
        raise ValueError("豆瓣移动页未返回条目详情")
    original_title = re.sub(r"\s*[（(](?:19|20)\d{2}[）)]\s*$", "", class_text("sub-original-title"))
    meta_text = class_text("sub-meta")
    meta_parts = [plain_text(part) for part in meta_text.split("/") if plain_text(part)]
    year_match = re.search(r"(19|20)\d{2}", meta_text)
    year = year_match.group(0) if year_match else ""
    runtime_match = re.search(r"片长\s*(\d+)\s*分钟", meta_text)
    genres = [part for part in meta_parts[1:3] if not re.search(r"\d{4}-\d{2}-\d{2}|\d+分钟", part)]
    countries = [part for part in meta_parts[:1] if part and not re.search(r"\d{4}-\d{2}-\d{2}", part)]

    attributes: dict[str, dict[str, str]] = {}
    for tag in re.findall(r"<meta\b[^>]*>", document, re.I):
        values = dict(re.findall(r'([\w:-]+)="([^"]*)"', tag))
        key = values.get("itemprop") or values.get("property") or values.get("name")
        if key:
            attributes[key] = values
    rating = {
        "value": as_float(attributes.get("ratingValue", {}).get("content")),
        "count": compact_number(attributes.get("reviewCount", {}).get("content")),
    }
    intro_match = re.search(r'<section[^>]+class="[^"]*subject-intro[^"]*"[^>]*>.*?<p[^>]*>(.*?)</p>', document, re.I | re.S)
    intro = plain_text(intro_match.group(1)) if intro_match else ""
    poster = attributes.get("image", {}).get("content") or attributes.get("og:image", {}).get("content")
    return {
        "title": title,
        "original_title": original_title,
        "year": year,
        "rating": rating,
        "pic": {"large": poster, "normal": poster},
        "genres": genres,
        "countries": countries,
        "runtime": f"{runtime_match.group(1)} min" if runtime_match else "",
        "intro": intro,
        "aka": [],
    }


def fetch_douban_detail(subject_id: str) -> dict[str, Any]:
    key = f"douban-detail:{subject_id}"
    cached = cache_get(key)
    if cached is not None:
        return cached
    subject_url = f"https://movie.douban.com/subject/{subject_id}/"
    last_error = None
    for mobile in (True, False):
        try:
            detail = request_json(
                f"https://m.douban.com/rexxar/api/v2/movie/{subject_id}",
                referer=subject_url,
                mobile=mobile,
                timeout=14,
            )
            cache_set(key, detail, ttl=30 * 60)
            return detail
        except Exception as exc:
            last_error = exc
    try:
        detail = fetch_douban_html_detail(subject_id)
        cache_set(key, detail, ttl=30 * 60)
        return detail
    except Exception as html_error:
        raise last_error if last_error else html_error


def douban_people(detail: dict[str, Any], field: str) -> list[str]:
    values = detail.get(field) or []
    if not isinstance(values, list):
        return []
    return [plain_text(value.get("name") if isinstance(value, dict) else value) for value in values]


def match_douban_to_imdb(candidate: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any] | None:
    year = str(detail.get("year") or candidate.get("year") or "")
    titles = []
    seen = set()
    for value in [detail.get("original_title"), *(detail.get("aka") or [])]:
        text = plain_text(value)
        key = identity_key(text)
        if text and key not in seen:
            seen.add(key)
            titles.append(text)
    aliases = [title for title in titles if title_keys(title)]
    if not aliases:
        return None

    alias_keys = set().union(*(title_keys(alias) for alias in aliases))
    cast_keys = set().union(*(person_keys(name) for name in douban_people(detail, "actors"))) if douban_people(detail, "actors") else set()
    best = None
    best_score = -1
    for title in titles[:4]:
        try:
            rows = imdb_search(title)
        except Exception:
            continue
        for row in rows[:10]:
            row_year = str(row.get("year") or "")
            year_distance = None
            if year and row_year:
                try:
                    year_distance = abs(int(year) - int(row_year))
                except ValueError:
                    year_distance = None
                if year_distance is not None and year_distance > 1:
                    continue
            row_keys = title_keys(row.get("title"))
            exact = bool(row_keys & alias_keys)
            partial = any(
                len(left) >= 5 and len(right) >= 5 and (left in right or right in left)
                for left in row_keys for right in alias_keys
            )
            row_cast = re.split(r"[,，、]", plain_text(row.get("cast")))
            cast_matches = sum(bool(person_keys(name) & cast_keys) for name in row_cast if person_keys(name))
            score = (120 if year_distance == 0 else 30 if year_distance == 1 else 0)
            score += 200 if exact else 50 if partial else 0
            score += min(120, cast_matches * 40)
            if normalize(row.get("title")) == normalize(title):
                score += 50
            if score > best_score:
                best_score = score
                best = row
    return best if best_score >= 200 else None


def relevant_direct_chinese_results(query: str, direct: list[dict[str, Any]]) -> list[dict[str, Any]]:
    query_keys = title_keys(query)
    relevant = []
    for item in direct:
        title = plain_text(item.get("title"))
        item_keys = title_keys(title)
        exact = bool(query_keys & item_keys)
        partial = any(
            len(left) >= 2 and len(right) >= 2 and (left.startswith(right) or right.startswith(left))
            for left in query_keys for right in item_keys
        )
        if contains_cjk(title) or exact or partial:
            relevant.append(item)
    return relevant


def chinese_unscoped_fallback(query: str, direct: list[dict[str, Any]], year: int | None = None) -> list[dict[str, Any]]:
    """Build a conservative fallback when Douban has no usable candidate list."""
    translated = translated_chinese_search(query, year)
    trusted_direct = []
    if direct and translated:
        translation_keys = set().union(
            *(title_keys(item.get("originalTitle") or item.get("title")) for item in translated)
        )
        # Only trust IMDb's Chinese-query ordering when its first result independently
        # agrees with the translated title. This captures pairs such as 回归 -> The Return
        # and Volver without accepting unrelated transliterations for 峡湾 or 夜店小子.
        if title_keys(direct[0].get("title")) & translation_keys:
            trusted_direct = direct[:2]
            trusted_years = {str(item.get("year")) for item in trusted_direct if item.get("year")}
            if trusted_years:
                translated = [
                    item for item in translated
                    if not item.get("year") or str(item.get("year")) in trusted_years
                ]

    combined = []
    seen_ids = set()
    for group in (translated, trusted_direct, relevant_direct_chinese_results(query, direct)):
        for item in group:
            imdb_id = item.get("imdbId")
            if imdb_id and imdb_id not in seen_ids:
                seen_ids.add(imdb_id)
                combined.append({**item, "originalTitle": item.get("originalTitle") or item.get("title")})
    return combined[:10]


def chinese_search_fallback(query: str, direct: list[dict[str, Any]], year: int | None = None) -> tuple[list[dict[str, Any]], bool]:
    try:
        items = douban_search_once(query)
    except Exception:
        # IMDb's suggestion endpoint can return unrelated transliterations for a Chinese
        # query. Do not present or cache those as if they were matches for that title.
        return chinese_unscoped_fallback(query, direct, year), False
    query_keys = title_keys(query)
    exact_matches = []
    partial_matches = []
    for item in items:
        item_keys = title_keys(item.get("title"))
        exact = bool(query_keys & item_keys)
        partial = any(
            len(left) >= 2 and len(right) >= 2 and (left.startswith(right) or right.startswith(left))
            for left in query_keys for right in item_keys
        )
        if exact:
            exact_matches.append(item)
        elif partial:
            partial_matches.append(item)
    # Keep every same-title candidate; prefixed localizations such as 阿尔法：初次猎杀
    # follow exact matches instead of replacing them.
    search_items = items
    items = exact_matches + partial_matches
    if not items and year:
        items = [item for item in search_items if item.get("year") == str(year)]
    elif items and year:
        exact_year = [item for item in items if item.get("year") == str(year)]
        if exact_year:
            items = exact_year
    if not items:
        return chinese_unscoped_fallback(query, direct, year), False

    mapped = []
    seen_ids = set()
    cacheable = len(items) <= 10
    for candidate in items[:10]:
        subject_id = candidate.get("id")
        if not subject_id:
            continue
        candidate_metadata = candidate
        try:
            detail = fetch_douban_detail(subject_id)
        except Exception:
            cacheable = False
            # The mobile search subtitle is unstable and can contain countries or cast.
            # Recover the original title from Douban's exact suggestion endpoint while
            # the detail endpoint is temporarily rate limited.
            candidate_metadata = candidate
            try:
                suggestions = douban_suggest_once(plain_text(candidate.get("title") or query))
                suggestion = next((item for item in suggestions if item.get("id") == subject_id), None)
                if not suggestion:
                    candidate_keys = title_keys(candidate.get("title"))
                    suggestion = next(
                        (
                            item for item in suggestions
                            if candidate_keys & title_keys(item.get("title"))
                            and (not candidate.get("year") or item.get("year") == str(candidate.get("year")))
                        ),
                        None,
                    )
                if suggestion:
                    candidate_metadata = {**candidate, **suggestion}
            except Exception:
                pass
            detail = {
                "title": candidate_metadata.get("title"),
                "original_title": candidate_metadata.get("originalTitle"),
                "year": candidate_metadata.get("year"),
            }
        match = match_douban_to_imdb(candidate_metadata, detail)
        if not match:
            cacheable = False
            continue
        if match.get("imdbId") in seen_ids:
            continue
        seen_ids.add(match["imdbId"])
        pic = detail.get("pic") or {}
        posters = poster_candidates(match["imdbId"], pic.get("large") or pic.get("normal") or candidate.get("poster"), match.get("poster"))
        mapped.append({
            "imdbId": match["imdbId"],
            "title": plain_text(detail.get("title") or candidate.get("title")),
            "originalTitle": plain_text(detail.get("original_title") or match.get("title")),
            "year": detail.get("year") or match.get("year"),
            "cast": match.get("cast") or "、".join(douban_people(detail, "actors")[:3]),
            "poster": posters[0],
            "posterCandidates": posters,
            "rank": match.get("rank"),
            "type": "movie",
        })
    if mapped and cacheable:
        return mapped, True

    # A single failed or unmappable candidate must not hide other same-title films.
    # Supplement partial Douban results, restricted to years actually present in the
    # Douban candidate set so literal translations do not add unrelated remakes.
    candidate_years = {str(item.get("year")) for item in items if item.get("year")}
    combined = list(mapped)
    fallback_groups = (direct, translated_chinese_search(query, year))
    for group in fallback_groups:
        for item in group:
            imdb_id = item.get("imdbId")
            item_year = str(item.get("year") or "")
            if not imdb_id or imdb_id in seen_ids:
                continue
            if candidate_years and item_year not in candidate_years:
                continue
            seen_ids.add(imdb_id)
            combined.append({**item, "originalTitle": item.get("originalTitle") or item.get("title")})
    return combined[:10], False


def rank_douban_candidates(items: list[dict[str, Any]], title: str, year: str, query: str) -> list[dict[str, Any]]:
    query_keys = title_keys(query)
    base_keys = title_keys(title)

    def rank(item: dict[str, Any]) -> tuple[int]:
        item_keys = title_keys(item.get("title"))
        exact = bool((query_keys or base_keys) & item_keys)
        partial = any(
            len(left) >= 2 and len(right) >= 2 and (left.startswith(right) or right.startswith(left))
            for left in (query_keys or base_keys) for right in item_keys
        )
        distance = 999
        if year and item.get("year"):
            try:
                distance = abs(int(year) - int(item["year"]))
            except (TypeError, ValueError):
                pass
        # A prefixed localization such as 阿尔法：初次猎杀 must be able to beat an
        # exact-title film from an adjacent year when detail metadata is unavailable.
        title_score = 50 if exact else 30 if partial else 0
        year_score = 60 if distance == 0 else 20 if distance == 1 else 0 if distance == 2 else -20
        return (-(title_score + year_score),)

    # Python's sort is stable, so equally plausible results retain Douban's order.
    return sorted(items, key=rank)


def douban_detail_match(
    detail: dict[str, Any],
    item: dict[str, Any],
    title: str,
    year: str,
    query: str,
    index: int,
    directors: list[str],
    countries: list[str],
    cast: list[str],
) -> tuple[float, bool]:
    aliases = [detail.get("title"), detail.get("original_title"), *(detail.get("aka") or [])]
    alias_key_sets = [title_keys(value) for value in aliases if title_keys(value)]
    query_keys = title_keys(query)
    base_keys = title_keys(title)
    query_exact = any(query_keys & keys for keys in alias_key_sets)
    base_exact = any(base_keys & keys for keys in alias_key_sets)
    query_partial = any(
        len(left) >= 3 and len(right) >= 3 and (left in right or right in left)
        for left in query_keys for keys in alias_key_sets for right in keys
    )
    base_partial = any(
        len(left) >= 5 and len(right) >= 5 and (left in right or right in left)
        for left in base_keys for keys in alias_key_sets for right in keys
    )

    detail_year = str(detail.get("year") or item.get("year") or "")
    year_distance = None
    if year and detail_year:
        try:
            year_distance = abs(int(year) - int(detail_year))
        except ValueError:
            pass

    base_directors = set().union(*(person_keys(name) for name in directors)) if directors else set()
    detail_directors = set().union(*(person_keys(name) for name in douban_people(detail, "directors"))) if douban_people(detail, "directors") else set()
    director_match = bool(base_directors & detail_directors)
    base_countries = {country_key(value) for value in countries if country_key(value)}
    detail_countries = {country_key(value) for value in detail.get("countries", []) if country_key(value)}
    country_matches = len(base_countries & detail_countries)
    base_cast = set().union(*(person_keys(name) for name in cast)) if cast else set()
    detail_cast = set().union(*(person_keys(name) for name in douban_people(detail, "actors"))) if douban_people(detail, "actors") else set()
    cast_matches = len(base_cast & detail_cast)

    value = 10 - index
    if year_distance == 0:
        value += 30
    elif year_distance == 1:
        value += 10
    if query_exact:
        value += 240
    elif query_partial:
        value += 70
    if base_exact:
        value += 140
    elif base_partial:
        value += 50
    if query_keys & title_keys(item.get("title")):
        value += 60
    if director_match:
        value += 140
    value += min(120, country_matches * 80)
    value += min(60, cast_matches * 20)
    if as_float((detail.get("rating") or {}).get("value")):
        value += 5

    strong = (
        director_match
        or (country_matches > 0 and (query_exact or base_exact or query_partial))
        or (query_exact and (year_distance is None or year_distance <= 1))
        or (base_exact and (year_distance is None or year_distance <= 1))
        or (year_distance == 0 and (query_partial or base_partial))
    )
    return value, strong


def fetch_douban(
    title: str,
    year: str,
    query: str,
    directors: list[str],
    countries: list[str] | None = None,
    cast: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    source = source_base("豆瓣")
    source.update({"max": 10, "url": "https://movie.douban.com/", "message": "未找到匹配条目"})
    countries = countries or []
    cast = cast or []
    candidates: list[dict[str, Any]] = []
    last_error = None
    attempts = []
    seen_attempts = set()
    matched_attempt = ""
    for value in (query, title):
        key = identity_key(value)
        if key and key not in seen_attempts:
            seen_attempts.add(key)
            attempts.append(plain_text(value))
    for attempt in attempts:
        items = []
        try:
            items = douban_search_once(attempt)
        except Exception as exc:
            last_error = exc
        if not items:
            # The mobile search API is more prone to rate limiting than the public
            # suggestion endpoint. Use the latter before giving up on a title.
            try:
                items = douban_suggest_once(attempt)
            except Exception as exc:
                last_error = exc
        if items:
            # Source years can differ by one, especially around festival/year-boundary
            # releases. Keep nearby candidates and let identity evidence decide.
            candidates = rank_douban_candidates(items, title, year, attempt)[:4]
            if candidates:
                matched_attempt = attempt
                break
    if not candidates:
        if last_error:
            source["message"] = "豆瓣暂时无法访问"
        return source, {}

    original_title_search = bool(title_keys(matched_attempt) & title_keys(title))
    if original_title_search:
        # Search can return several same-year localizations for one original title.
        # Douban's exact suggestion endpoint usually identifies the intended subject.
        try:
            suggested_ids = {
                str(item.get("id") or "") for item in douban_suggest_once(title)
                if str(item.get("id") or "").isdigit()
            }
            suggested_candidates = [candidate for candidate in candidates if str(candidate.get("id") or "") in suggested_ids]
            if suggested_candidates:
                candidates = suggested_candidates
        except Exception:
            pass

    details: dict[str, dict[str, Any]] = {}
    subject_ids = list(dict.fromkeys(candidate.get("id") for candidate in candidates if candidate.get("id")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {subject_id: pool.submit(fetch_douban_detail, subject_id) for subject_id in subject_ids}
        for subject_id, future in futures.items():
            try:
                details[subject_id] = future.result()
            except Exception:
                continue

    selected = candidates[0]
    detail = details.get(selected.get("id"))
    best_score = -1.0
    best_strong = False
    for index, candidate in enumerate(candidates):
        candidate_detail = details.get(candidate.get("id"))
        if not candidate_detail:
            continue
        match_score, strong = douban_detail_match(candidate_detail, candidate, title, year, query, index, directors, countries, cast)
        if (strong and not best_strong) or (strong == best_strong and match_score > best_score):
            best_score = match_score
            best_strong = strong
            selected = candidate
            detail = candidate_detail

    selected_year = str(selected.get("year") or "")
    selected_year_distance = None
    if year and selected_year:
        try:
            selected_year_distance = abs(int(year) - int(selected_year))
        except ValueError:
            pass
    selected_keys = title_keys(selected.get("title"))
    expected_keys = title_keys(query) | title_keys(title)
    fallback_title_match = bool(selected_keys & expected_keys) or any(
        len(left) >= 2 and len(right) >= 2 and (left.startswith(right) or right.startswith(left))
        for left in expected_keys for right in selected_keys
    )
    fallback_confident = fallback_title_match and (selected_year_distance is None or selected_year_distance <= 1)
    # Douban can return a localized title whose original-title field is only available
    # in the detail response. If that request is rate limited, retain a sole exact-year
    # result obtained by searching the exact original title.
    exact_year_candidates = [candidate for candidate in candidates if str(candidate.get("year") or "") == year]
    sole_exact_year_result = len(exact_year_candidates) == 1 and selected_year_distance == 0
    fallback_confident = fallback_confident or (original_title_search and sole_exact_year_result)
    confirmed_original_title = original_title_search and sole_exact_year_result
    if (detail and not best_strong and not confirmed_original_title) or (not detail and not fallback_confident):
        source["status"] = "missing"
        source["message"] = "未找到足够匹配的豆瓣条目"
        return source, {}

    subject_id = selected.get("id")
    if not subject_id:
        return source, {}
    source["url"] = f"https://movie.douban.com/subject/{subject_id}/"
    localized = {
        "title": selected.get("title", ""),
        "year": selected.get("year", ""),
        "poster": selected.get("poster"),
    }
    if detail:
        rating = detail.get("rating") or {}
        score = as_float(rating.get("value"))
        pic = detail.get("pic") or {}
        localized = {
            "title": plain_text(detail.get("title") or selected.get("title")),
            "originalTitle": plain_text(detail.get("original_title")),
            "year": str(detail.get("year") or selected.get("year") or ""),
            "aka": [plain_text(v) for v in detail.get("aka", []) if plain_text(v)],
            "genres": [plain_text(v) for v in detail.get("genres", []) if plain_text(v)],
            "countries": [plain_text(v) for v in detail.get("countries", []) if plain_text(v)],
            "director": douban_people(detail, "directors"),
            "cast": douban_people(detail, "actors")[:8],
            "synopsis": plain_text(detail.get("intro")),
            "poster": pic.get("large") or pic.get("normal") or selected.get("poster"),
        }
        source["score"] = score
        source["count"] = compact_number(rating.get("count"))
    else:
        source["score"] = selected.get("score")
        source["count"] = selected.get("count")
        if not source["score"]:
            source["status"] = "error"
            source["message"] = "豆瓣暂时无法访问，请稍后刷新"
            return source, localized
    source["status"] = "ok" if source["score"] else "missing"
    source["message"] = "" if source["score"] else "该片暂无豆瓣评分"
    return source, localized


def rating_aggregate(movie: dict[str, Any]) -> dict[str, Any] | None:
    return movie.get("aggregateRating") if isinstance(movie.get("aggregateRating"), dict) else None


def title_candidates(base: dict[str, Any], localized: dict[str, Any], query: str) -> list[str]:
    values = [base.get("title"), localized.get("originalTitle"), query]
    for aka in localized.get("aka", []):
        values.append(aka)
    candidates = []
    for value in values:
        text = plain_text(value)
        if not text or normalize(text) in {normalize(v) for v in candidates}:
            continue
        ascii_ratio = sum(ch.isascii() and ch.isalpha() for ch in text) / max(1, sum(ch.isalpha() for ch in text))
        if any(ch.isalpha() for ch in text) and (ascii_ratio >= 0.55 or len(candidates) == 0):
            candidates.append(text)
    return candidates[:8]


def parse_letterboxd_short_reviews(document: str, url: str) -> list[dict[str, Any]]:
    reviews = []
    seen = set()
    articles = re.findall(r"<article\b[^>]*>.*?</article>", document, re.I | re.S)
    for article in articles:
        if "js-spoiler-container" in article:
            continue
        body_match = re.search(
            r'(<div[^>]*class="[^"]*js-review-body[^"]*"[^>]*>)(.*?)</div>',
            article,
            re.I | re.S,
        )
        if not body_match or "hidden" in body_match.group(1).lower():
            continue
        text = plain_text(body_match.group(2))
        if len(text) < 4 or normalize(text) in seen:
            continue
        author_match = re.search(r'<strong[^>]*class="[^"]*displayname[^"]*"[^>]*>(.*?)</strong>', article, re.I | re.S)
        link_match = re.search(r'<a[^>]*class="[^"]*context[^"]*"[^>]*href="([^"]+)"', article, re.I)
        review_url = urllib.parse.urljoin(url, html.unescape(link_match.group(1))) if link_match else url
        review = make_short_review(
            text,
            "Letterboxd",
            review_url,
            author_match.group(1) if author_match else "",
        )
        if review:
            reviews.append(review)
            seen.add(normalize(text))
        if len(reviews) >= 12:
            break
    return reviews


def parse_rottentomatoes_short_reviews(document: str, url: str) -> list[dict[str, Any]]:
    reviews = []
    seen = set()
    cards = re.findall(r"<review-card-critic\b.*?</review-card-critic>", document, re.I | re.S)
    for card in cards:
        text_match = re.search(r'<span[^>]*slot=["\']review["\'][^>]*>(.*?)</span>', card, re.I | re.S)
        if not text_match:
            continue
        text = plain_text(text_match.group(1))
        if len(text) < 4 or normalize(text) in seen:
            continue
        author_match = re.search(r'<rt-link[^>]*slot=["\']name["\'][^>]*>(.*?)</rt-link>', card, re.I | re.S)
        publication_match = re.search(r'<rt-link[^>]*slot=["\']publication["\'][^>]*>(.*?)</rt-link>', card, re.I | re.S)
        author = plain_text(author_match.group(1)) if author_match else ""
        publication = plain_text(publication_match.group(1)) if publication_match else ""
        review = make_short_review(text, "烂番茄", url, " · ".join(part for part in (author, publication) if part))
        if review:
            reviews.append(review)
            seen.add(normalize(text))
        if len(reviews) >= 12:
            break
    return reviews


def parse_metacritic_short_reviews(document: str, url: str) -> list[dict[str, Any]]:
    reviews = []
    seen = set()
    starts = [match.start() for match in re.finditer(r'data-testid=["\']review-card["\']', document, re.I)]
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else start + 12000
        card = document[start:end]
        text_match = re.search(r'data-testid=["\']review-quote-text["\'][^>]*>(.*?)</div>', card, re.I | re.S)
        if not text_match:
            continue
        text = plain_text(text_match.group(1))
        if len(text) < 4 or normalize(text) in seen:
            continue
        publication_match = re.search(r'data-testid=["\']review-card-author["\'][^>]*>(.*?)</span>', card, re.I | re.S)
        author_match = re.search(r'data-testid=["\']review-author["\'][^>]*>(.*?)</a>', card, re.I | re.S)
        publication = plain_text(publication_match.group(1)) if publication_match else ""
        author = plain_text(author_match.group(1)) if author_match else ""
        author = re.sub(r"^By\s+", "", author, flags=re.I)
        review = make_short_review(text, "Metacritic", url, " · ".join(part for part in (author, publication) if part))
        if review:
            reviews.append(review)
            seen.add(normalize(text))
        if len(reviews) >= 12:
            break
    return reviews


def fetch_letterboxd(base: dict[str, Any], candidates: list[str]) -> dict[str, Any]:
    source = source_base("Letterboxd")
    source.update({"max": 5, "url": "https://letterboxd.com/", "message": "未找到匹配条目"})
    year = str(base.get("year") or "")
    if not candidates or not year:
        return source
    urls = []
    for title in candidates:
        slug = slugify(title)
        if slug:
            years = [year]
            try:
                number = int(year)
                years.extend([str(number - 1), str(number + 1)])
            except ValueError:
                pass
            urls.extend(f"https://letterboxd.com/film/{slug}-{value}/" for value in dict.fromkeys(years))
            urls.append(f"https://letterboxd.com/film/{slug}/")

    seen = set()
    blocked = False
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        try:
            document = request_text(url, referer="https://letterboxd.com/", timeout=14)
            movies = find_jsonld_movies(document)
            if not movies:
                continue
            movie = movies[0]
            page_year = movie_year(movie, document)
            if not year_compatible(base, page_year, movie) or not page_identity_matches(base, movie):
                continue
            actual_title = plain_text(movie.get("name"))
            if not title_matches(candidates[0], actual_title, page_year):
                # Aliases can differ, but directors provide a useful disambiguation signal.
                page_directors = director_names(movie)
                if not any(normalize(a) == normalize(b) for a in page_directors for b in base.get("director", [])):
                    continue
            aggregate = rating_aggregate(movie)
            source["shortReviews"] = parse_letterboxd_short_reviews(document, url)
            score = as_float(aggregate.get("ratingValue")) if aggregate else None
            if not score:
                source["url"] = url
                source["status"] = "missing"
                source["message"] = "该片暂无 Letterboxd 评分"
                return source
            source.update({
                "score": score,
                "count": compact_number(aggregate.get("ratingCount") or aggregate.get("reviewCount")),
                "url": url,
                "status": "ok",
                "message": "",
            })
            return source
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429):
                blocked = True
                break
        except Exception:
            continue
    if blocked:
        source["message"] = "Letterboxd 暂时限制访问，请稍后刷新"
    return source


def parse_rt_scorecard(document: str) -> dict[str, Any]:
    match = re.search(r'<script[^>]+id=["\']media-scorecard-json["\'][^>]*>(.*?)</script>', document, re.I | re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(1).strip())
    except (ValueError, TypeError):
        return {}


def rt_movie_year(document: str) -> int | None:
    patterns = [
        r'"releaseYear"\s*:\s*"((?:19|20)\d{2})"',
        r'"releaseDate"\s*:\s*"[^"]*?((?:19|20)\d{2})',
        r'<title[^>]*>.*?\(((?:19|20)\d{2})\)',
    ]
    for pattern in patterns:
        match = re.search(pattern, document, re.I | re.S)
        if match:
            return int(match.group(1))
    release_block = re.search(r'Release Date \(Theaters\)(.*?)(?:</dd>|Rerelease Date)', document, re.I | re.S)
    if release_block:
        match = re.search(r"(?:19|20)\d{2}", release_block.group(1))
        if match:
            return int(match.group(0))
    metadata = re.search(r'"metadataProps"\s*:\s*\[([^\]]+)\]', document, re.I | re.S)
    if metadata:
        match = re.search(r"(?:19|20)\d{2}", metadata.group(1))
        if match:
            return int(match.group(0))
    return None


def rt_search_urls(query: str, year: str) -> list[str]:
    key = f"rt-search:{search_key(query)}:{year}"
    cached = cache_get(key)
    if cached is not None:
        return cached
    url = f"https://www.rottentomatoes.com/search?search={urllib.parse.quote(query)}"
    try:
        document = request_text(url, referer="https://www.rottentomatoes.com/", timeout=16)
    except Exception:
        cache_set(key, [], ttl=15 * 60)
        return []
    results = []
    rows = re.findall(r'<search-page-media-row\b([^>]*)>(.*?)</search-page-media-row>', document, re.I | re.S)
    for attributes, body in rows:
        link = re.search(r'href=["\'](https://www\.rottentomatoes\.com/m/[^"\']+)["\']', body, re.I)
        title = re.search(r'data-qa=["\']info-name["\'][^>]*>(.*?)</a>', body, re.I | re.S)
        if not link or not title:
            continue
        row_year_text = re.search(r'release-year=["\']((?:19|20)\d{2})["\']', attributes, re.I)
        row_year = int(row_year_text.group(1)) if row_year_text else None
        if year and row_year and abs(int(year) - row_year) > 1:
            continue
        row_title = plain_text(title.group(1))
        a, b = normalize(query), normalize(row_title)
        if not a or not b or not (a == b or ((a in b or b in a) and min(len(a), len(b)) >= 5)):
            continue
        if link.group(1) not in results:
            results.append(link.group(1))
    cache_set(key, results[:5], ttl=6 * 60 * 60)
    return results[:5]


def parse_metacritic_user_score(document: str) -> dict[str, Any]:
    headers = re.finditer(r'data-testid=["\']global-score-header["\'][^>]*>(.*?)</', document, re.I | re.S)
    for header in headers:
        if normalize(plain_text(header.group(1))) != normalize("User score"):
            continue
        section = document[header.end():header.end() + 7000]
        value_match = re.search(r'data-testid=["\']global-score-value["\'][^>]*>(.*?)</', section, re.I | re.S)
        count_match = re.search(r'data-testid=["\']global-score-review-count-link["\'][^>]*>(.*?)</a>', section, re.I | re.S)
        score = as_float(plain_text(value_match.group(1))) if value_match else None
        count_text = plain_text(count_match.group(1)) if count_match else ""
        count_match_number = re.search(r"[\d,]+", count_text)
        return {
            "label": "User score",
            "score": score,
            "max": 10,
            "count": compact_number(count_match_number.group(0)) if count_match_number else None,
        }
    return {"label": "User score", "score": None, "max": 10, "count": None}


def fetch_rottentomatoes(base: dict[str, Any], candidates: list[str]) -> dict[str, Any]:
    source = source_base("烂番茄")
    source.update({"max": 100, "unit": "%", "url": "https://www.rottentomatoes.com/", "message": "未找到匹配条目"})
    year = str(base.get("year") or "")
    if not candidates or not year:
        return source
    def candidate_urls():
        # Try deterministic URLs first so successful matches do not pay for a search request.
        years = [year]
        try:
            number = int(year)
            years.extend([str(number - 1), str(number + 1)])
        except ValueError:
            pass
        for title in candidates:
            slug = slugify(title, "_")
            if slug:
                for value in dict.fromkeys(years):
                    yield f"https://www.rottentomatoes.com/m/{slug}_{value}"
                yield f"https://www.rottentomatoes.com/m/{slug}"
        # Rotten Tomatoes sometimes adds an ID prefix (for example, 1000013_12_angry_men).
        # Search lazily only after all direct guesses fail.
        for title in candidates:
            yield from rt_search_urls(title, year)

    seen = set()
    blocked = False
    for url in candidate_urls():
        if url in seen:
            continue
        seen.add(url)
        try:
            document = request_text(url, referer="https://www.rottentomatoes.com/", timeout=16)
            movies = find_jsonld_movies(document)
            scorecard = parse_rt_scorecard(document)
            movie = movies[0] if movies else {}
            page_year = rt_movie_year(document)
            if not year_compatible(base, page_year, movie) or not page_identity_matches(base, movie):
                continue
            actual_title = plain_text(movie.get("name"))
            if actual_title and not title_matches(candidates[0], actual_title, page_year):
                page_directors = director_names(movie)
                if not any(
                    person_names_match(a, b)
                    for a in page_directors
                    for b in base.get("director", [])
                ):
                    continue
            aggregate = rating_aggregate(movie) or {}
            source["shortReviews"] = parse_rottentomatoes_short_reviews(document, url)
            critics = scorecard.get("criticsScore") or {}
            score = as_float(critics.get("scorePercent") or aggregate.get("ratingValue"))
            if not score:
                source["url"] = url
                source["status"] = "missing"
                source["message"] = "该片暂无烂番茄影评人评分"
                return source
            audience = scorecard.get("audienceScore") or {}
            source.update({
                "score": score,
                "count": compact_number(critics.get("ratingCount") or critics.get("reviewCount") or aggregate.get("ratingCount")),
                "url": url,
                "status": "ok",
                "message": "",
                "label": "Tomatometer",
                "extra": {
                    "label": "Popcornmeter",
                    "score": as_float(audience.get("scorePercent")),
                    "averageRating": as_float(audience.get("averageRating")),
                    "countLabel": plain_text(audience.get("bandedRatingCount")),
                },
            })
            return source
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429):
                blocked = True
                break
        except Exception:
            continue
    if blocked:
        source["message"] = "烂番茄暂时限制访问，请稍后刷新"
    return source


def metacritic_search_urls(query: str, year: str) -> list[str]:
    key = f"metacritic-search:{search_key(query)}:{year}"
    cached = cache_get(key)
    if cached is not None:
        return cached
    url = f"https://www.metacritic.com/search/{urllib.parse.quote(query)}/"
    try:
        document = request_text(url, referer="https://www.metacritic.com/", timeout=16)
    except Exception:
        cache_set(key, [], ttl=15 * 60)
        return []

    results = []
    starts = [match.start() for match in re.finditer(r'<div class="search-item"', document, re.I)]
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else start + 16000
        row = document[start:end]
        link = re.search(r'<a href=["\'](/movie/[^"\']+)["\']', row, re.I)
        title = re.search(r'<p class="truncate[^>]*>(.*?)</p>', row, re.I | re.S)
        if not link or not title:
            continue
        row_year_match = re.search(r"\b(?:19|20)\d{2}\b", plain_text(row))
        row_year = int(row_year_match.group(0)) if row_year_match else None
        if year and row_year and abs(int(year) - row_year) > 1:
            continue
        row_title = plain_text(title.group(1))
        a, b = normalize(query), normalize(row_title)
        if not a or not b or not (a == b or ((a in b or b in a) and min(len(a), len(b)) >= 5)):
            continue
        result_url = f"https://www.metacritic.com{link.group(1)}"
        if result_url not in results:
            results.append(result_url)
    cache_set(key, results[:5], ttl=6 * 60 * 60)
    return results[:5]


def fetch_metacritic(base: dict[str, Any], candidates: list[str]) -> dict[str, Any]:
    source = source_base("Metacritic")
    source.update({"max": 100, "url": "https://www.metacritic.com/", "message": "未找到匹配条目"})
    year = str(base.get("year") or "")
    if not candidates or not year:
        return source

    def candidate_urls():
        years = [year]
        try:
            number = int(year)
            years.extend([str(number - 1), str(number + 1)])
        except ValueError:
            pass
        for title in candidates:
            slug = slugify(title)
            if slug:
                for value in dict.fromkeys(years):
                    yield f"https://www.metacritic.com/movie/{slug}-{value}/"
                yield f"https://www.metacritic.com/movie/{slug}/"
        # Some releases use a different official title, such as Léon: The Professional
        # being listed simply as The Professional. Search only after direct URLs fail.
        for title in candidates:
            yield from metacritic_search_urls(title, year)

    seen = set()
    blocked = False
    for url in candidate_urls():
        if url in seen:
            continue
        seen.add(url)
        try:
            document = request_text(url, referer="https://www.metacritic.com/", timeout=16)
            movies = find_jsonld_movies(document)
            if not movies:
                continue
            movie = movies[0]
            page_year = movie_year(movie, document)
            if not year_compatible(base, page_year, movie) or not page_identity_matches(base, movie):
                continue
            actual_title = plain_text(movie.get("name"))
            if not title_matches(candidates[0], actual_title, page_year):
                page_directors = director_names(movie)
                if not any(normalize(a) == normalize(b) for a in page_directors for b in base.get("director", [])):
                    continue
            aggregate = rating_aggregate(movie)
            source["shortReviews"] = parse_metacritic_short_reviews(document, url)
            score = as_float(aggregate.get("ratingValue")) if aggregate else None
            if not score:
                source["url"] = url
                source["status"] = "missing"
                source["message"] = "该片暂无 Metascore"
                return source
            source.update({
                "score": score,
                "count": compact_number(aggregate.get("reviewCount") or aggregate.get("ratingCount")),
                "url": url,
                "status": "ok",
                "message": "",
                "label": "Metascore",
                "extra": parse_metacritic_user_score(document),
            })
            return source
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429):
                blocked = True
                break
        except Exception:
            continue
    if blocked:
        source["message"] = "Metacritic 暂时限制访问，请稍后刷新"
    return source


def calculate_composite(ratings: dict[str, dict[str, Any]]) -> dict[str, Any]:
    values = []
    weights = {"imdb": 1.0, "douban": 1.0, "letterboxd": 1.0, "metacritic": 1.0, "rottentomatoes": 1.0}
    for key, source in ratings.items():
        score = as_float(source.get("score"))
        maximum = as_float(source.get("max"))
        if score and maximum:
            values.append((score / maximum * 10, weights.get(key, 1.0)))
    total_weight = sum(weight for _, weight in values)
    average = sum(value * weight for value, weight in values) / total_weight if total_weight else None
    return {
        "score": round(average, 1) if average is not None else None,
        "available": len(values),
        "total": len(weights),
        "method": "各平台评分统一折算为 10 分后取算术平均；仅作快速参考。",
    }


ADVICE_GENRE_PROFILES = {
    "剧情": {"mood": "沉浸剧情", "audience": "剧情片爱好者", "focus": "人物命运、情感表达与故事推进"},
    "喜剧": {"mood": "轻松下饭", "audience": "喜剧片爱好者", "focus": "幽默节奏、表演喜感与娱乐性"},
    "爱情": {"mood": "情感共鸣", "audience": "爱情片爱好者", "focus": "人物关系、情感变化与浪漫表达"},
    "科幻": {"mood": "视觉冒险", "audience": "科幻迷", "focus": "世界观设定、想象力与技术伦理"},
    "悬疑": {"mood": "烧脑推理", "audience": "悬疑片爱好者", "focus": "线索铺陈、悬念营造与反转设计"},
    "惊悚": {"mood": "紧张刺激", "audience": "惊悚片爱好者", "focus": "紧张节奏、压迫氛围与心理博弈"},
    "恐怖": {"mood": "惊悚挑战", "audience": "恐怖片爱好者", "focus": "恐怖氛围、惊吓节奏与心理压迫"},
    "动作": {"mood": "热血爽快", "audience": "动作片爱好者", "focus": "动作场面、追逐节奏与正邪冲突"},
    "冒险": {"mood": "视觉冒险", "audience": "冒险片爱好者", "focus": "旅程结构、未知环境与成长主题"},
    "动画": {"mood": "想象世界", "audience": "动画电影爱好者", "focus": "视觉风格、想象力与情感表达"},
    "犯罪": {"mood": "高能博弈", "audience": "犯罪片爱好者", "focus": "犯罪动机、黑白博弈与人性冲突"},
    "历史": {"mood": "时代回望", "audience": "历史题材爱好者", "focus": "时代背景、历史事件与人物选择"},
    "战争": {"mood": "厚重现实", "audience": "战争片爱好者", "focus": "战争环境、个体命运与人性考验"},
    "奇幻": {"mood": "奇幻旅程", "audience": "奇幻电影爱好者", "focus": "奇幻设定、想象世界与英雄旅程"},
    "家庭": {"mood": "温暖共鸣", "audience": "家庭题材爱好者", "focus": "亲情关系、家庭矛盾与代际沟通"},
    "传记": {"mood": "人物纪实", "audience": "传记片爱好者", "focus": "真实人物、人生轨迹与时代印记"},
    "音乐": {"mood": "旋律共鸣", "audience": "音乐电影爱好者", "focus": "音乐表达、舞台魅力与人物梦想"},
    "歌舞": {"mood": "视听盛宴", "audience": "歌舞片爱好者", "focus": "歌舞场面、视觉调度与情绪表达"},
    "西部": {"mood": "荒野史诗", "audience": "西部片爱好者", "focus": "荒野法则、边疆生活与个人救赎"},
    "武侠": {"mood": "侠义江湖", "audience": "武侠片爱好者", "focus": "江湖秩序、侠义精神与动作美学"},
    "纪录片": {"mood": "真实观察", "audience": "纪录片爱好者", "focus": "真实事件、社会观察与信息获取"},
    "运动": {"mood": "热血励志", "audience": "体育题材爱好者", "focus": "竞技压力、团队精神与成长过程"},
}

ADVICE_GENRE_ALIASES = {
    "剧情": "剧情", "戏剧": "剧情", "drama": "剧情",
    "喜剧": "喜剧", "comedy": "喜剧",
    "爱情": "爱情", "romance": "爱情", "romantic": "爱情",
    "科幻": "科幻", "sciencefiction": "科幻", "scifi": "科幻",
    "悬疑": "悬疑", "mystery": "悬疑",
    "惊悚": "惊悚", "thriller": "惊悚",
    "恐怖": "恐怖", "horror": "恐怖",
    "动作": "动作", "action": "动作",
    "冒险": "冒险", "adventure": "冒险",
    "动画": "动画", "animation": "动画", "animated": "动画",
    "犯罪": "犯罪", "crime": "犯罪",
    "历史": "历史", "history": "历史", "historical": "历史",
    "战争": "战争", "war": "战争",
    "奇幻": "奇幻", "fantasy": "奇幻",
    "家庭": "家庭", "family": "家庭",
    "传记": "传记", "biography": "传记", "biographical": "传记",
    "音乐": "音乐", "music": "音乐", "musical": "音乐",
    "歌舞": "歌舞", "musicalfilm": "歌舞",
    "西部": "西部", "western": "西部",
    "武侠": "武侠", "wuxia": "武侠",
    "纪录片": "纪录片", "documentary": "纪录片", "doc": "纪录片",
    "运动": "运动", "体育": "运动", "sport": "运动", "sports": "运动",
}

ADVICE_THEME_KEYWORDS = {
    "家庭亲情": ["家庭", "父母", "父子", "母女", "亲情", "婚姻", "孩子", "母亲", "父亲", "家人", "family", "mother", "father"],
    "成长蜕变": ["成长", "青春", "少年", "校园", "梦想", "自我", "comingofage", "growingup"],
    "犯罪调查": ["犯罪", "凶手", "谋杀", "警察", "黑帮", "监狱", "毒品", "抢劫", "murder", "crime", "detective"],
    "爱情关系": ["爱情", "恋人", "相爱", "感情", "婚礼", "失恋", "romance", "love"],
    "友情伙伴": ["友情", "朋友", "伙伴", "兄弟", "friendship", "friend"],
    "生存危机": ["生存", "荒岛", "灾难", "末世", "逃离", "survival", "apocalypse", "disaster"],
    "人性救赎": ["人性", "道德", "欲望", "救赎", "背叛", "权力", "redemption", "betrayal", "justice"],
    "历史时代": ["历史", "战争", "真实事件", "改编自", "historical", "true story"],
    "治愈希望": ["治愈", "温暖", "希望", "陪伴", "人生", "healing", "hope", "inspiration"],
    "悬疑真相": ["悬疑", "真相", "秘密", "谜团", "反转", "mystery", "secret", "twist"],
    "科技未来": ["科幻", "未来", "宇宙", "人工智能", "时间旅行", "梦境", "记忆", "潜意识", "future", "space", "artificial intelligence", "dream", "subconscious"],
    "社会议题": ["社会", "阶级", "种族", "贫困", "society", "class", "poverty"],
}


def advice_canonical_genres(values: Any) -> list[str]:
    result = []
    if not isinstance(values, list):
        values = [values] if values else []
    for value in values:
        for part in re.split(r"[/、，,｜|]", plain_text(value)):
            canonical = ADVICE_GENRE_ALIASES.get(identity_key(part))
            if canonical and canonical not in result:
                result.append(canonical)
    return result


def advice_themes(synopsis: Any) -> list[str]:
    text = plain_text(synopsis).casefold()
    if not text:
        return []
    matches = []
    theme_order = list(ADVICE_THEME_KEYWORDS)
    for theme, keywords in ADVICE_THEME_KEYWORDS.items():
        count = sum(1 for keyword in keywords if keyword.casefold() in text)
        if count:
            matches.append((count, theme))
    matches.sort(key=lambda item: (-item[0], theme_order.index(item[1])))
    return [theme for _, theme in matches[:3]]


def advice_runtime_minutes(runtime: Any) -> int | None:
    text = plain_text(runtime).casefold()
    if not text:
        return None
    hours = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|小时|个小时|hrs?)", text)
    minutes = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes|分钟)", text)
    if hours or minutes:
        total = float(hours.group(1)) * 60 if hours else 0
        total += float(minutes.group(1)) if minutes else 0
        return int(round(total)) if total > 0 else None
    only_minutes = re.fullmatch(r"\s*(\d+)\s*", text)
    return int(only_minutes.group(1)) if only_minutes and int(only_minutes.group(1)) > 0 else None


def build_viewing_advice(movie: dict[str, Any]) -> dict[str, Any]:
    genres = advice_canonical_genres(movie.get("genres"))
    themes = advice_themes(movie.get("synopsis"))
    directors = [plain_text(name) for name in movie.get("director", []) if plain_text(name)]
    cast = [plain_text(name) for name in movie.get("cast", []) if plain_text(name)]
    countries = [plain_text(name) for name in movie.get("countries", []) if plain_text(name)]
    composite = movie.get("composite") or {}
    score = as_float(composite.get("score"))
    available = int(composite.get("available") or 0)
    normalized = []
    rating_names = {"imdb": "IMDb", "douban": "豆瓣", "letterboxd": "Letterboxd", "metacritic": "Metacritic", "rottentomatoes": "烂番茄"}
    for key, name in rating_names.items():
        source = (movie.get("ratings") or {}).get(key) or {}
        source_score = as_float(source.get("score"))
        maximum = as_float(source.get("max"))
        if source.get("status") == "ok" and source_score and maximum:
            normalized.append((source_score / maximum * 10, name))
    normalized.sort(key=lambda item: item[0], reverse=True)
    strongest = normalized[0] if normalized else None
    spread = normalized[0][0] - normalized[-1][0] if len(normalized) > 1 else 0

    if score is not None and score >= 8.5 and available >= 3:
        headline = "口碑强劲，建议优先安排观看"
        verdict = "多个平台评价较高，整体口碑比较稳健"
        score_label = "强烈推荐"
    elif score is not None and score >= 7.5:
        headline = "整体口碑良好，值得一看"
        verdict = "多数平台给出正面评价，适合按类型偏好选择"
        score_label = "推荐观看"
    elif score is not None and score >= 6.5:
        headline = "口碑中规中矩，按个人口味选择"
        verdict = "基础口碑尚可，但类型与节奏偏好会影响体验"
        score_label = "按口味选择"
    elif score is not None:
        headline = "评价存在分歧，建议先试看再决定"
        verdict = "整体评分不高或平台之间差异较大，建议降低预期"
        score_label = "谨慎参考"
    else:
        headline = "评分数据有限，先看简介与预告"
        verdict = "有效评分来源不足，暂时无法形成稳定口碑判断"
        score_label = "数据有限"

    genre_text = "、".join(genres[:3]) if genres else "类型暂未明确"
    theme_text = "、".join(themes[:2])
    profile = ADVICE_GENRE_PROFILES.get(genres[0], {}) if genres else {}
    focuses = []
    for genre in genres[:3]:
        focus = ADVICE_GENRE_PROFILES.get(genre, {}).get("focus")
        if focus and focus not in focuses:
            focuses.append(focus)
    if themes:
        type_reason = f"影片包含{genre_text}元素，简介围绕{theme_text}等题材展开"
        if focuses:
            type_reason += f"，看点集中在{'、'.join(focuses[:2])}"
        type_reason += "，适合对这类故事感兴趣的观众。"
    elif genres:
        type_reason = f"影片以{genre_text}为主要类型"
        if focuses:
            type_reason += f"，看点集中在{'、'.join(focuses[:2])}"
        type_reason += "。"
    else:
        type_reason = "类型与题材资料暂缺，建议先阅读剧情简介和预告，再判断是否符合个人口味。"

    if score is not None and strongest:
        rating_reason = f"综合参考分 {score:.1f}/10，其中{strongest[1]}折算后最高（{strongest[0]:.1f}/10）。"
        if spread >= 2.5:
            rating_reason += " 各平台评价差异较明显，说明不同观众群体的接受度可能不同。"
        elif available >= 3:
            rating_reason += " 多个平台评分方向较一致。"
        else:
            rating_reason += " 有效评分来源偏少，结论仅作参考。"
    elif normalized:
        rating_reason = "综合分暂不可用，但已有部分平台评分；建议结合各站原分与评价人数一起判断。"
    else:
        rating_reason = "暂未获取到有效平台评分，建议参考原站短评、预告和剧情简介。"

    if directors and cast:
        people_reason = f"由{directors[0]}执导，{cast[0]}" + (f"、{cast[1]}" if len(cast) > 1 else "") + " 等主演。导演与演员阵容可作为选片参考。"
    elif directors:
        people_reason = f"由{directors[0]}执导，适合关注导演个人风格与作者表达的观众。"
    elif cast:
        people_reason = f"{cast[0]}" + (f"、{cast[1]}" if len(cast) > 1 else "") + " 等主演，演员阵容是这部影片的主要看点之一。"
    else:
        people_reason = "演职员资料暂缺，建议结合剧情简介、预告与演员表进一步判断。"

    audience = []
    for genre in genres[:3]:
        label = ADVICE_GENRE_PROFILES.get(genre, {}).get("audience")
        if label and label not in audience:
            audience.append(label)
    for theme in themes[:2]:
        audience.append(f"关注{theme}题材")
    if score is not None and score >= 8.0:
        audience.append("寻找高口碑作品")
    if score is None or available < 2:
        audience.append("愿意自行做功课选片")
    audience = list(dict.fromkeys(audience))[:4]

    runtime = advice_runtime_minutes(movie.get("runtime"))
    tips = []
    if runtime and runtime >= 150:
        tips.append(f"片长约 {runtime} 分钟，建议预留完整时间并减少中途打断。")
    if spread >= 2.5 or (score is not None and score < 6.5):
        tips.append("评分分歧或整体口碑一般，建议先试看 15 分钟，确认节奏符合预期。")
    if score is None or available < 2:
        tips.append("有效评分来源较少，建议同时参考原站评价人数和近期短评。")
    if any(genre in {"恐怖", "惊悚"} for genre in genres):
        tips.append("包含惊悚或恐怖元素，建议选择精神放松、环境舒适的时间观看。")
    if countries and not any(country_key(country) in {"china", "hongkong", "taiwan"} for country in countries):
        tips.append("非华语作品可优先选择原声字幕版，以保留演员表演与声音细节。")
    if not tips:
        tips.append("建议选择不被打断的时间完整观看，更容易进入影片节奏。")

    if any(genre in {"悬疑", "惊悚", "犯罪"} for genre in genres):
        mood = "烧脑 / 紧张"
    elif "喜剧" in genres:
        mood = "轻松 / 下饭"
    elif any(genre in {"动画", "家庭"} for genre in genres):
        mood = "温暖 / 治愈"
    elif "爱情" in genres:
        mood = "情感 / 共鸣"
    elif any(genre in {"科幻", "冒险", "奇幻", "动作"} for genre in genres):
        mood = "视觉 / 冒险"
    else:
        mood = profile.get("mood", "沉浸 / 剧情")

    if score is not None:
        summary = f"这部{genre_text}影片在 {available} 个平台有有效评分，综合参考分 {score:.1f}/10。{verdict}。"
    else:
        summary = f"这部{genre_text}影片暂未形成有效综合分。{verdict}。"
    if themes:
        summary += f" 简介显示其涉及{theme_text}等题材。"

    return {
        "headline": headline,
        "scoreLabel": score_label,
        "summary": summary,
        "mood": mood,
        "reasons": [
            {"label": "类型题材", "text": type_reason},
            {"label": "口碑评价", "text": rating_reason},
            {"label": "演员导演", "text": people_reason},
        ],
        "audience": audience,
        "tips": tips[:3],
        "basis": "基于类型、剧情简介、平台评分与演职员资料自动生成，仅供参考。",
    }


def aggregate_movie(imdb_id: str, query: str = "", refresh: bool = False, progress=None) -> dict[str, Any]:
    def emit(event_type: str, **payload: Any) -> None:
        if progress:
            progress({"type": event_type, **payload})

    key = f"detail:{imdb_id}"
    if not refresh:
        cached = cache_get(key)
        if cached:
            emit("base", movie=cached)
            return cached

    base = fetch_cinemeta(imdb_id)
    base["year"] = infer_year_from_imdb(base, query)
    title = base["title"]
    year = str(base.get("year") or "")
    directors = base.get("director", [])
    localized: dict[str, Any] = {}
    douban_reviews: list[dict[str, Any]] = []
    english_reviews: list[dict[str, Any]] = []

    imdb = source_base("IMDb")
    imdb.update({
        "max": 10,
        "score": base.get("imdbScore"),
        "url": base.get("imdbUrl"),
        "status": "ok" if base.get("imdbScore") else "missing",
        "message": "" if base.get("imdbScore") else "该片暂无 IMDb 评分",
    })
    ratings = {"imdb": imdb}

    def build_movie() -> dict[str, Any]:
        posters = poster_candidates(imdb_id, localized.get("poster"), base.get("poster"))
        return {
            **base,
            "localizedTitle": localized.get("title") or title,
            "originalTitle": localized.get("originalTitle") or title,
            "year": localized.get("year") or base.get("year"),
            "aka": localized.get("aka", []),
            "genres": localized.get("genres") or base.get("genres", []),
            "countries": localized.get("countries") or base.get("countries", []),
            "director": localized.get("director") or base.get("director", []),
            "cast": localized.get("cast") or base.get("cast", []),
            "synopsis": localized.get("synopsis") or base.get("synopsis", ""),
            "poster": posters[0],
            "posterCandidates": posters,
            "backdropCandidates": image_candidates(base.get("backdrop"), f"https://images.metahub.space/background/medium/{imdb_id}/img"),
            "ratings": dict(ratings),
            "composite": calculate_composite(ratings),
            "shortReviews": {
                "zh": douban_reviews,
                "en": english_reviews,
            },
            "aggregatedAt": now_iso(),
        }

    emit("base", movie=build_movie())

    douban_source, localized = fetch_douban(
        title,
        year,
        query,
        directors,
        countries=base.get("countries", []),
        cast=base.get("cast", []),
    )
    if not base.get("year") and localized.get("year"):
        base["year"] = localized["year"]
        year = str(localized["year"])
    ratings["douban"] = douban_source
    emit("details", movie=build_movie())

    candidates = title_candidates(base, localized, query)
    with ThreadPoolExecutor(max_workers=4) as pool:
        future_names = {
            pool.submit(fetch_letterboxd, base, candidates): "letterboxd",
            pool.submit(fetch_rottentomatoes, base, candidates): "rottentomatoes",
            pool.submit(fetch_metacritic, base, candidates): "metacritic",
            pool.submit(fetch_douban_short_reviews, douban_source.get("url", "")): "doubanReviews",
        }
        for future in as_completed(future_names):
            name = future_names[future]
            try:
                result = future.result()
            except Exception:
                result = None
            if name == "doubanReviews":
                douban_reviews = result or []
                continue
            if result is None:
                result = source_base({"letterboxd": "Letterboxd", "rottentomatoes": "烂番茄", "metacritic": "Metacritic"}[name])
            ratings[name] = result
            emit("rating", key=name, source=result, composite=calculate_composite(ratings))

    seen_english_reviews = set()
    for name in ("letterboxd", "rottentomatoes", "metacritic"):
        for review in (ratings.get(name) or {}).get("shortReviews", []):
            text = plain_text(review.get("text"))
            dedupe_key = normalize(text)
            if not text or dedupe_key in seen_english_reviews:
                continue
            english_reviews.append(review)
            seen_english_reviews.add(dedupe_key)
            if len(english_reviews) >= 12:
                break
        if len(english_reviews) >= 12:
            break

    movie = build_movie()
    retry_needed = any(
        source.get("status") == "error"
        or "暂时无法访问" in str(source.get("message") or "")
        or "未找到足够匹配" in str(source.get("message") or "")
        for source in ratings.values()
    ) or (bool(douban_source.get("url")) and not douban_reviews)
    cache_set(key, movie, ttl=2 * 60 if retry_needed else CACHE_TTL)
    return movie


class Handler(BaseHTTPRequestHandler):
    server_version = "CineIndex/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stdout.write(f"[{datetime.now().strftime('%H:%M:%S')}] {fmt % args}\n")
        sys.stdout.flush()

    def send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_image(self, data: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def send_movie_stream(self, imdb_id: str, query: str, refresh: bool) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-transform")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def send_event(event: dict[str, Any]) -> None:
            body = json.dumps(event, ensure_ascii=False).encode("utf-8") + b"\n"
            self.wfile.write(body)
            self.wfile.flush()

        try:
            movie = aggregate_movie(imdb_id, query, refresh, progress=send_event)
            send_event({"type": "complete", "movie": movie})
        except (BrokenPipeError, ConnectionResetError):
            return
        except urllib.error.HTTPError as exc:
            try:
                send_event({"type": "error", "error": f"数据源返回 HTTP {exc.code}"})
            except (BrokenPipeError, ConnectionResetError):
                pass
        except Exception as exc:
            try:
                send_event({"type": "error", "error": f"暂时无法获取电影资料：{exc}"})
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/api/health":
                self.send_json({"ok": True, "service": "CineIndex", "time": now_iso(), "cacheMinutes": CACHE_TTL // 60})
                return
            if path == "/api/featured":
                exclude_text = params.get("exclude", [""])[0][:500]
                exclude_ids = {item.strip().lower() for item in exclude_text.split(",") if re.fullmatch(r"tt\d{7,8}", item.strip(), re.I)}
                self.send_json({"movies": random_recommendations(exclude_ids)})
                return
            if path == "/api/image":
                image_url = params.get("url", [""])[0]
                if not image_url or len(image_url) > 2000:
                    self.send_json({"error": "缺少有效的图片地址"}, 400)
                    return
                if not allowed_image_url(image_url):
                    self.send_json({"error": "该图片地址不在允许列表中"}, 400)
                    return
                data, content_type = fetch_image(image_url)
                self.send_image(data, content_type)
                return
            if path == "/api/search":
                query = plain_text(params.get("q", [""])[0])[:120]
                year_text = params.get("year", [""])[0]
                year = int(year_text) if year_text.isdigit() and 1870 <= int(year_text) <= 2100 else None
                if not query:
                    self.send_json({"error": "请输入电影名称或 IMDb 编号"}, 400)
                    return
                self.send_json(search_movies(query, year))
                return
            if path in ("/api/movie", "/api/movie/stream"):
                imdb_id = params.get("imdb", [""])[0].lower()
                if not re.fullmatch(r"tt\d{7,8}", imdb_id):
                    self.send_json({"error": "无效的 IMDb 编号"}, 400)
                    return
                query = plain_text(params.get("q", [""])[0])[:120]
                refresh = params.get("refresh", [""])[0] == "1"
                if path.endswith("/stream"):
                    self.send_movie_stream(imdb_id, query, refresh)
                else:
                    self.send_json(aggregate_movie(imdb_id, query, refresh))
                return
            if path.startswith("/api/"):
                self.send_json({"error": "接口不存在"}, 404)
                return
            if path in ("/", "/index.html"):
                body = (ROOT / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_json({"error": "页面不存在"}, 404)
        except urllib.error.HTTPError as exc:
            self.send_json({"error": f"数据源返回 HTTP {exc.code}"}, 502)
        except Exception as exc:
            self.send_json({"error": f"暂时无法获取电影资料：{exc}"}, 502)


def local_ipv4_addresses() -> list[str]:
    addresses: list[str] = []

    def add(value: str) -> None:
        if value and not value.startswith("127.") and value not in addresses:
            addresses.append(value)

    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM):
            add(item[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            add(probe.getsockname()[0])
    except OSError:
        pass
    return addresses


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"CineIndex 已启动：http://127.0.0.1:{PORT}")
    if HOST in ("0.0.0.0", "::"):
        lan_addresses = local_ipv4_addresses()
        if lan_addresses:
            print("同一 Wi-Fi 下，手机或其他设备可访问：")
            for address in lan_addresses:
                print(f"  http://{address}:{PORT}")
        else:
            print(f"手机或其他设备访问：http://<电脑局域网IP>:{PORT}")
        print("若无法访问，请在 Windows 防火墙中允许 Python 访问专用网络。")
    print("按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
