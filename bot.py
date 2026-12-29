import asyncio
import json
import logging
import os
from pathlib import Path
from urllib.parse import quote_plus

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "universities.json"

BTN_ALL = "Barcha universitetlar"
BTN_BY_COUNTRY = "Davlat bo'yicha"
BTN_BACK_MAIN = "Asosiy menyu"
BTN_BACK_COUNTRIES = "Davlatlarga qaytish"

USER_LISTS: dict[int, list[dict]] = {}


def load_universities() -> list[dict]:
    if not DATA_FILE.exists():
        return []
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def first_non_empty(item: dict, keys: list[str], default: str = "") -> str:
    for k in keys:
        val = item.get(k)
        if val is not None and str(val).strip():
            return str(val).strip()
    return default


def get_name(item: dict) -> str:
    return first_non_empty(item, ["name", "title", "university"], "")


def get_country(item: dict) -> str:
    return first_non_empty(item, ["country", "region"], "Boshqa")


def get_rank(item: dict) -> str:
    return first_non_empty(item, ["rank", "qs_rank", "ranking"], "")


def get_photo(item: dict) -> str:
    return first_non_empty(item, ["photo", "image", "img", "photo_url", "image_url"], "")


def get_website(item: dict, name: str, country: str) -> str:
    direct = first_non_empty(item, ["website", "url", "link", "site"], "")
    if direct:
        return direct
    query = quote_plus(f"{name} {country} official website admissions")
    return f"https://www.google.com/search?q={query}"


def build_detailed_card(item: dict) -> str:
    name = get_name(item) or "Noma'lum universitet"
    country = get_country(item)
    rank = get_rank(item)

    extra_info = first_non_empty(item, ["info", "description", "about", "summary"], "")
    ielts = first_non_empty(
        item,
        ["ielts", "IELTS", "language_requirement"],
        "Odatda bakalavr uchun ~6.0–6.5+, magistratura uchun ~6.5–7.0+ (dasturga qarab farq qiladi).",
    )
    sat = first_non_empty(
        item,
        ["sat", "SAT", "tests", "exams"],
        "AQSh/xalqaro bakalavr dasturlarida talab yoki tavsiya etilishi mumkin (yo'nalishga bog'liq).",
    )
    scholarship = first_non_empty(
        item,
        ["scholarship", "grant", "stipendiya", "grants", "funding"],
        "Universitet ichki grantlari, davlat stipendiyalari yoki ehtiyojga asoslangan moliyaviy yordam dasturlari mavjud bo'lishi mumkin.",
    )
    tuition = first_non_empty(item, ["tuition", "fee", "cost", "kontrakt"], "")
    website = get_website(item, name, country)

    lines = [f"🏛 Universitet: {name}"]
    if rank:
        lines.append(f"🏆 Reyting: #{rank}")
    if country:
        lines.append(f"🌍 Davlat: {country}")
    if extra_info:
        lines.append(f"📌 Ma'lumot: {extra_info}")

    lines.append("")
    lines.append(f"📝 IELTS: {ielts}")
    lines.append(f"📊 SAT / Imtihon: {sat}")
    lines.append(f"🎓 Grant / Stipendiya: {scholarship}")
    if tuition:
        lines.append(f"💰 O'qish to'lovi: {tuition}")
    lines.append(f"🔗 Havola: {website}")

    text = "\n".join(lines)
    return text[:4000] + "..." if len(text) > 4000 else text


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ALL), KeyboardButton(text=BTN_BY_COUNTRY)],
        ],
        resize_keyboard=True,
    )


def countries_menu(universities: list[dict]) -> ReplyKeyboardMarkup:
    countries = sorted({get_country(u) for u in universities if get_country(u)})
    rows: list[list[KeyboardButton]] = []
    for i in range(0, len(countries), 2):
        row = [KeyboardButton(text=countries[i])]
        if i + 1 < len(countries):
            row.append(KeyboardButton(text=countries[i + 1]))
        rows.append(row)
    rows.append([KeyboardButton(text=BTN_BACK_MAIN)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def universities_menu(universities: list[dict], back_btn: str) -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    for u in universities:
        name = get_name(u)
        if name:
            rows.append([KeyboardButton(text=name)])
    rows.append([KeyboardButton(text=back_btn), KeyboardButton(text=BTN_BACK_MAIN)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not message.from_user:
        return
    USER_LISTS.pop(message.from_user.id, None)
    await message.answer("Kerakli bo'limni tanlang:", reply_markup=main_menu())


@dp.message(F.text == BTN_BACK_MAIN)
async def back_main(message: Message) -> None:
    if not message.from_user:
        return
    USER_LISTS.pop(message.from_user.id, None)
    await message.answer("Asosiy menyu:", reply_markup=main_menu())


@dp.message(F.text == BTN_ALL)
async def show_all(message: Message) -> None:
    if not message.from_user:
        return
    universities = load_universities()
    if not universities:
        await message.answer("universities.json bo'sh yoki topilmadi.", reply_markup=main_menu())
        return
    USER_LISTS[message.from_user.id] = universities
    await message.answer(
        f"Jami {len(universities)} ta universitet topildi. Batafsil ma'lumot uchun birini tanlang:",
        reply_markup=universities_menu(universities, BTN_BACK_MAIN),
    )


@dp.message(F.text == BTN_BY_COUNTRY)
async def show_countries(message: Message) -> None:
    if not message.from_user:
        return
    universities = load_universities()
    if not universities:
        await message.answer("universities.json bo'sh yoki topilmadi.", reply_markup=main_menu())
        return
    await message.answer("Davlatni tanlang:", reply_markup=countries_menu(universities))


@dp.message(F.text == BTN_BACK_COUNTRIES)
async def back_countries(message: Message) -> None:
    await show_countries(message)


@dp.message(F.text)
async def handle_selection(message: Message) -> None:
    if not message.from_user or not message.text:
        return
    text = message.text.strip()
    folded_text = text.casefold()
    user_id = message.from_user.id
    universities = load_universities()

    by_country = [u for u in universities if get_country(u).casefold() == folded_text]
    if by_country:
        USER_LISTS[user_id] = by_country
        country_title = get_country(by_country[0])
        await message.answer(
            f"{country_title} bo'yicha {len(by_country)} ta universitet topildi:",
            reply_markup=universities_menu(by_country, BTN_BACK_COUNTRIES),
        )
        return

    active_list = USER_LISTS.get(user_id) or universities
    matched = [u for u in active_list if get_name(u).casefold() == folded_text]
    if not matched:
        matched = [u for u in universities if get_name(u).casefold() == folded_text]

    if matched:
        uni = matched[0]
        card_text = build_detailed_card(uni)
        photo = get_photo(uni)

        if photo:
            try:
                if len(card_text) <= 1024:
                    await message.answer_photo(photo=photo, caption=card_text)
                else:
                    await message.answer_photo(photo=photo)
                    await message.answer(card_text)
                return
            except Exception:
                logging.exception("Rasm yuborishda xatolik, matn ko'rinishida yuboriladi.")
 
        await message.answer(card_text)
        return

    await message.answer("Iltimos, menyudagi tugmalardan birini tanlang.", reply_markup=main_menu())


async def main() -> None:
    token = (os.getenv("BOT_TOKEN") or os.getenv("TOKEN") or "").strip()
    if not token:
        raise RuntimeError(".env faylida BOT_TOKEN (yoki TOKEN) topilmadi.")
    bot = Bot(token=token)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())