#!/usr/bin/env python3

"""
OSJD railway freight stations parser + RZD Excel Hybrid Parser.
"""

import io
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import requests
from bs4 import BeautifulSoup

# Пытаемся импортировать pandas для чтения Excel
try:
    import pandas as pd
except ImportError:
    pd = None

# ============================================================
# CONFIG
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_FILE = DATA_DIR / "stations.json"
EXCEL_FILE = DATA_DIR / "stations_rzd.xls" # Файл, который вы должны загрузить в папку data

OSJD_PAGE = "https://osjd.org/ru/8974/page/106077?id=2227"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/153.0 Safari/537.36"
    )
}

# ============================================================
# RAILWAY PREFIXES & MAPS
# ============================================================
# Для Excel парсера: сопоставление сокращений из справочника РЖД и полных названий
RZD_RAILWAY_MAP = {
    "Окт": "Октябрьская", "Мск": "Московская", "Моск": "Московская", "С-Кав": "Северо-Кавказская",
    "Ю-Вост": "Юго-Восточная", "Горьк": "Горьковская", "Сев": "Северная", "Сев-Кав": "Северо-Кавказская",
    "Кбш": "Куйбышевская", "Прив": "Приволжская", "Сверд": "Свердловская", "Ю-Ур": "Южно-Уральская",
    "З-Сиб": "Западно-Сибирская", "Крас": "Красноярская", "В-Сиб": "Восточно-Сибирская",
    "Заб": "Забайкальская", "Д-Вост": "Дальневосточная", "Клг": "Калининградская",
    "Крым": "Крымская", "ЖДЯ": "Железные дороги Якутии",
    # Для стран ближнего зарубежья (если будем использовать)
    "Кзх": "Казахстанская", "Узбк": "Узбекская", "Бел": "Белорусская", "Млд": "Молдавская",
    "Грз": "Грузинская", "Азерб": "Азербайджанская", "ЮКЖД": "Армянская", "Трк": "Туркменская",
    "Кырг": "Кыргызская", "Тадж": "Таджикская", "Лат": "Латвийская", "Лит": "Литовская",
    "Эст": "Эстонская", "Од": "Одесская", "Льв": "Львовская", "Южн": "Южная", "Ю-Зап": "Юго-Западная", "Дон": "Донецкая", "Придн": "Приднепровская"
}

# Ваши префиксы для PDF парсера (резервный вариант для тех, кого нет в Excel)
RAILWAY_PREFIXES = {
    "00": "Финляндская", "01": "Октябрьская", "02": "Октябрьская", "03": "Октябрьская", "04": "Октябрьская", "05": "Октябрьская",
    "06": "Московская", "07": "Московская", "08": "Московская", "09": "Московская",
    "10": "Калининградская", "11": "Белорусская", "12": "Белорусская", "13": "Белорусская", "14": "Белорусская", "15": "Белорусская", "16": "Белорусская",
    "17": "Московская", "18": "Московская", "19": "Московская", "20": "Московская",
    "21": "Юго-Восточная", "22": "Юго-Восточная", "23": "Юго-Восточная", "24": "Юго-Восточная",
    "25": "Горьковская", "26": "Горьковская", "27": "Горьковская", "28": "Горьковская",
    "29": "Северная", "30": "Северная", "31": "Северная", "32": "Северная",
    "33": "Украинская", "34": "Украинская", "35": "Украинская", "36": "Украинская", "37": "Украинская", 
    "38": "Украинская", "39": "Украинская", "40": "Украинская", "41": "Украинская", "42": "Украинская", 
    "43": "Украинская", "44": "Украинская", "45": "Украинская", "46": "Украинская", "47": "Украинская", 
    "48": "Украинская", "49": "Украинская",
    "51": "Молдавская",
    "52": "Северо-Кавказская", "53": "Северо-Кавказская",
    "54": "Азербайджанская", "55": "Азербайджанская",
    "56": "Грузинская", "57": "Грузинская",
    "58": "Армянская",
    "61": "Северо-Кавказская", "62": "Северо-Кавказская", 
    "63": "Куйбышевская", "64": "Куйбышевская", "65": "Куйбышевская", "66": "Куйбышевская", "67": "Куйбышевская", "68": "Куйбышевская",
    "69": "Приволжская", "70": "Приволжская",
    "71": "Южно-Уральская", "72": "Южно-Уральская", "73": "Южно-Уральская", "74": "Южно-Уральская",
    "75": "Забайкальская",
    "76": "Свердловская", "77": "Свердловская", "78": "Свердловская", "79": "Свердловская",
    "80": "Западно-Сибирская", "81": "Западно-Сибирская", "82": "Западно-Сибирская", "83": "Западно-Сибирская", "84": "Западно-Сибирская",
    "85": "Красноярская", "86": "Красноярская", "87": "Красноярская",
    "88": "Восточно-Сибирская", "89": "Восточно-Сибирская",
    "90": "Дальневосточная", "91": "Дальневосточная", "92": "Дальневосточная", "93": "Дальневосточная", 
    "94": "Дальневосточная", "95": "Дальневосточная", "96": "Дальневосточная", "97": "Дальневосточная", 
    "98": "Дальневосточная", "99": "Дальневосточная",
}

RAILWAY_OVERRIDES = {
    "820001": "Южно-Уральская", "820105": "Южно-Уральская",
}

def get_railway(code: str | None) -> str:
    if not code or len(code) < 2: return ""
    if code in RAILWAY_OVERRIDES: return RAILWAY_OVERRIDES[code]
    return RAILWAY_PREFIXES.get(code[:2], "")

# ============================================================
# COUNTRIES
# ============================================================
COUNTRIES = {
    "AZ": "Азербайджан", "AF": "Афганистан", "BY": "Беларусь", "BG": "Болгария",
    "HU": "Венгрия", "VN": "Вьетнам", "GE": "Грузия", "IR": "Иран",
    "KZ": "Казахстан", "CN": "Китай", "KP": "КНДР", "KG": "Кыргызстан",
    "KR": "Республика Корея", "LA": "Лаос", "LV": "Латвия", "LT": "Литва",
    "MD": "Молдова", "MN": "Монголия", "PL": "Польша", "RU": "Россия",
    "RO": "Румыния", "SK": "Словакия", "TJ": "Таджикистан", "TM": "Туркменистан",
    "UZ": "Узбекистан", "UA": "Украина", "CZ": "Чехия", "EE": "Эстония",
    "FI": "Финляндия",
}
EXCLUDED_COUNTRIES = {"IR", "CN", "CZ", "KR", "RO", "LA"}
ACTIVE_COUNTRIES = {code: name for code, name in COUNTRIES.items() if code not in EXCLUDED_COUNTRIES}

# ============================================================
# РУЧНЫЕ ДОПОЛНЕНИЯ (Для тех, кого нет в базах или нужно переопределить)
# ============================================================
MANUAL_ADDITIONS = [
    # --- ИСПРАВЛЕНИЕ КОСЯКОВ ПО АКТАУ (Казахстан) ---
    {"name": "Актау", "code": "663503", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau"},
    {"name": "Актау-Порт", "code": "710009", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau-Port"},
    {"name": "Актау-Порт (перев., эксп.)", "code": "663404", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau-Port (perev., eksp.)"},
    {"name": "Актау-Порт-Паром", "code": "663804", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau-Port-Parom"},
    {"name": "Актау-Порт-Паром (эксп. на Туркменбаши I)", "code": "689409", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau-Port-Parom (eksp. na Turkmenbashi I)"},
    {"name": "Актау-Порт-Паром (эксп.)", "code": "689202", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktau-Port-Parom (eksp.)"},
    
    # --- ВАШИ ПРОВЕРЕННЫЕ СТАНЦИИ ---
    {"name": "Лахти", "code": "001000", "country": "Финляндия", "country_code": "FI", "latin_name": "Lahti"},
    {"name": "Пори", "code": "002200", "country": "Финляндия", "country_code": "FI", "latin_name": "Pori"},
    {"name": "Алхолма", "code": "003080", "country": "Финляндия", "country_code": "FI", "latin_name": "Alholma"},
    {"name": "Контиомяки", "code": "003900", "country": "Финляндия", "country_code": "FI", "latin_name": "Kontiomaki"},
    {"name": "Лаппеенранта", "code": "004950", "country": "Финляндия", "country_code": "FI", "latin_name": "Lappeenranta"},
    {"name": "Еруу", "code": "010322", "country": "Монголия", "country_code": "MN", "latin_name": "Eruu"},
    {"name": "Толгойт", "code": "010769", "country": "Монголия", "country_code": "MN", "latin_name": "Tolgoit"},
    {"name": "Улаанбаатар", "code": "010843", "country": "Монголия", "country_code": "MN", "latin_name": "Ulaanbaatar"},
    {"name": "Хутул", "code": "010934", "country": "Монголия", "country_code": "MN", "latin_name": "Khutul"},
    {"name": "Шарын гол", "code": "011163", "country": "Монголия", "country_code": "MN", "latin_name": "Sharyngol"},
    {"name": "Эрдэнэт", "code": "011254", "country": "Монголия", "country_code": "MN", "latin_name": "Erdenet"},
    {"name": "Олон-Овоо", "code": "011346", "country": "Монголия", "country_code": "MN", "latin_name": "Olon-Ovoo"},
    {"name": "Санкт-Петербург-Сорт.-Московский", "code": "030006", "country": "Россия", "country_code": "RU", "latin_name": "Sankt-Peterburg-Sort.-Moskovskiy"},
    {"name": "Нелазское", "code": "046201", "country": "Россия", "country_code": "RU", "latin_name": "Nelazskoe"},
    {"name": "Тапа", "code": "080005", "country": "Эстония", "country_code": "EE", "latin_name": "Tapa"},
    {"name": "Маарду (эксп. через порт Мийдуранна)", "code": "081703", "country": "Эстония", "country_code": "EE", "latin_name": "Maardu (eksp. cherez port Miyduranna)"},
    {"name": "Аэгвийду", "code": "082602", "country": "Эстония", "country_code": "EE", "latin_name": "Aegviidu"},
    {"name": "Вайвара (эксп.)", "code": "083501", "country": "Эстония", "country_code": "EE", "latin_name": "Vaivara (eksp.)"},
    {"name": "Нарва", "code": "084006", "country": "Эстония", "country_code": "EE", "latin_name": "Narva"},
    {"name": "Йыгева", "code": "084400", "country": "Эстония", "country_code": "EE", "latin_name": "Jogeva"},
    {"name": "Кяркна", "code": "084608", "country": "Эстония", "country_code": "EE", "latin_name": "Karkna"},
    {"name": "Тарту", "code": "084805", "country": "Эстония", "country_code": "EE", "latin_name": "Tartu"},
    {"name": "Реола", "code": "084909", "country": "Эстония", "country_code": "EE", "latin_name": "Reola"},
    {"name": "Пиуза", "code": "085403", "country": "Эстония", "country_code": "EE", "latin_name": "Piusa"},
    {"name": "Лийва", "code": "088308", "country": "Эстония", "country_code": "EE", "latin_name": "Liiva"},
    {"name": "Рапла", "code": "088505", "country": "Эстония", "country_code": "EE", "latin_name": "Rapla"},
    {"name": "Тюри", "code": "088702", "country": "Эстония", "country_code": "EE", "latin_name": "Turi"},
    {"name": "Пярну", "code": "089103", "country": "Эстония", "country_code": "EE", "latin_name": "Parnu"},
    {"name": "Земитаны (3 км Рига-Краста)", "code": "094900", "country": "Латвия", "country_code": "LV", "latin_name": "Zemitany (3 km Riga-Krasta)"},
    {"name": "Мозырь", "code": "151605", "country": "Беларусь", "country_code": "BY", "latin_name": "Mozyr"},
    {"name": "Белово", "code": "862305", "country": "Россия", "country_code": "RU", "latin_name": "Belovo"},
    {"name": "Люблино-Сортировочное", "code": "190008", "country": "Россия", "country_code": "RU", "latin_name": "Lyublino-Sortirovochnoe"},
    {"name": "Нижний Новгород-Сортировочный", "code": "260003", "country": "Россия", "country_code": "RU", "latin_name": "Nizhniy Novgorod-Sortirovochnyy"},
    {"name": "Никольская Слободка", "code": "320702", "country": "Украина", "country_code": "UA", "latin_name": "Nikolskaya Slobodka"},
    {"name": "Васильков-Центр", "code": "321300", "country": "Украина", "country_code": "UA", "latin_name": "Vasilkov-Tsentr"},
    {"name": "Середина-Буда", "code": "328808", "country": "Украина", "country_code": "UA", "latin_name": "Seredina-Buda"},
    {"name": "Звягель I", "code": "348002", "country": "Украина", "country_code": "UA", "latin_name": "Zvyagel I"},
    {"name": "ШЕПТИЦКИЙ", "code": "371305", "country": "Украина", "country_code": "UA", "latin_name": "Sheptitskiy"},
    {"name": "ГОЛТА", "code": "407605", "country": "Украина", "country_code": "UA", "latin_name": "Golta"},
    {"name": "Шаблино", "code": "413707", "country": "Украина", "country_code": "UA", "latin_name": "Shablino"},
    {"name": "ВИТОВСКАЯ", "code": "417503", "country": "Украина", "country_code": "UA", "latin_name": "Vitovskaya"},
    {"name": "Чорный", "code": "429106", "country": "Украина", "country_code": "UA", "latin_name": "Chornyy"},
    {"name": "Берестин", "code": "441606", "country": "Украина", "country_code": "UA", "latin_name": "Berestin"},
    {"name": "Новое (рзд)", "code": "442647", "country": "Украина", "country_code": "UA", "latin_name": "Novoe (rzd)"},
    {"name": "Лимановка", "code": "442904", "country": "Украина", "country_code": "UA", "latin_name": "Limanovka"},
    {"name": "ЗЛАТОПИЛЬ", "code": "443300", "country": "Украина", "country_code": "UA", "latin_name": "Zlatopil"},
    {"name": "ПРОВИДНА", "code": "451701", "country": "Украина", "country_code": "UA", "latin_name": "Providna"},
    {"name": "САМАР-ДНЕПРОВСКИЙ", "code": "452009", "country": "Украина", "country_code": "UA", "latin_name": "Samar-Dneprovskiy"},
    {"name": "ЯВОРНИЦКОЕ", "code": "453406", "country": "Украина", "country_code": "UA", "latin_name": "Yavornitskoe"},
    {"name": "КАРАЧУНЫ", "code": "457500", "country": "Украина", "country_code": "UA", "latin_name": "Karachuny"},
    {"name": "Челюскин", "code": "821409", "country": "Россия", "country_code": "RU", "latin_name": "Chelyuskin"},
    {"name": "НЕЗАЛЕЖНА", "code": "466904", "country": "Украина", "country_code": "UA", "latin_name": "Nezalezhna"},
    {"name": "Кировская", "code": "869003", "country": "Россия", "country_code": "RU", "latin_name": "Kirovskaya"},
    {"name": "Краснофлотская", "code": "869107", "country": "Россия", "country_code": "RU", "latin_name": "Krasnoflotskaya"},
    {"name": "Красноперекопск", "code": "869501", "country": "Россия", "country_code": "RU", "latin_name": "Krasnoperekopsk"},
    {"name": "Партизаны", "code": "821803", "country": "Россия", "country_code": "RU", "latin_name": "Partizany"},
    {"name": "БЛАГОДАТНОЕ", "code": "424244", "country": "Украина", "country_code": "UA", "latin_name": "Blagodatnoe"},
    {"name": "Кутейниково", "code": "901507", "country": "Россия", "country_code": "RU", "latin_name": "Kuteynikovo"},
    {"name": "Легендарная", "code": "958103", "country": "Россия", "country_code": "RU", "latin_name": "Legendarnaya"},
    {"name": "Ала-Тоо (эксп.)", "code": "719802", "country": "Кыргызстан", "country_code": "KG", "latin_name": "Ala-Too (eksp.)"},

    # --- СТАРЫЕ РУЧНЫЕ ДОПОЛНЕНИЯ ---
    {"name": "Илецк I (эксп.)", "code": "666501", "country": "Казахстан", "country_code": "KZ", "latin_name": "Iletsk I"},
    {"name": "Ак-Булак", "code": "667307", "country": "Казахстан", "country_code": "KZ", "latin_name": "Ak-Bulak"},
    {"name": "Чашкан", "code": "667203", "country": "Казахстан", "country_code": "KZ", "latin_name": "Chashkan"},
    {"name": "Зыряновск", "code": "714601", "country": "Казахстан", "country_code": "KZ", "latin_name": "Zyryanovsk"},
    {"name": "Бопай", "code": "664506", "country": "Казахстан", "country_code": "KZ", "latin_name": "Bopay"},
    {"name": "Болашак", "code": "664600", "country": "Казахстан", "country_code": "KZ", "latin_name": "Bolashak"},
    {"name": "Арал Тенизи", "code": "670309", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aral Tenizi"},
    {"name": "Актобе I", "code": "689503", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktobe I"},
    {"name": "Актобе II", "code": "689607", "country": "Казахстан", "country_code": "KZ", "latin_name": "Aktobe II"}, 
    {"name": "Достык", "code": "708403", "country": "Казахстан", "country_code": "KZ", "latin_name": "Dostyk"},
    {"name": "Достык (эксп.)", "code": "708507", "country": "Казахстан", "country_code": "KZ", "latin_name": "Dostyk (eksp.)"},
    {"name": "Достык (эксп. перев.)", "code": "710403", "country": "Казахстан", "country_code": "KZ", "latin_name": "Dostyk (eksp. perev.)"},
    {"name": "Достык (эксп. перев. авто)", "code": "710102", "country": "Казахстан", "country_code": "KZ", "latin_name": "Dostyk (eksp. perev. avto)"},
    {"name": "Карталы I", "code": "816203", "country": "Россия", "country_code": "RU", "latin_name": "Kartaly I"},
    {"name": "Карталы I (эксп.)", "code": "816504", "country": "Россия", "country_code": "RU", "latin_name": "Kartaly I (eksp.)"},
    {"name": "Орск", "code": "810006", "country": "Россия", "country_code": "RU", "latin_name": "Orsk"},
    {"name": "Соль-Илецк I", "code": "811905", "country": "Россия", "country_code": "RU", "latin_name": "Sol-Iletsk I"},
    {"name": "Суземка (эксп.)", "code": "204408", "country": "Россия", "country_code": "RU", "latin_name": "Suzemka (eksp.)"},
    {"name": "Астрахань I", "code": "616803", "country": "Россия", "country_code": "RU", "latin_name": "Astrakhan I"},
    {"name": "Астрахань II", "code": "616907", "country": "Россия", "country_code": "RU", "latin_name": "Astrakhan II"},
    {"name": "Смоленск", "code": "170108", "country": "Россия", "country_code": "RU", "latin_name": "Smolensk"},
    {"name": "Рославль I", "code": "177408", "country": "Россия", "country_code": "RU", "latin_name": "Roslavl I"},
    {"name": "Светлогорск-на-Березине", "code": "154209", "country": "Беларусь", "country_code": "BY", "latin_name": "Svetlogorsk-na-Berezine"},
    {"name": "Забайкальск", "code": "946801", "country": "Россия", "country_code": "RU", "latin_name": "Zabaykalsk"},
    {"name": "Забайкальск (эксп.ДСВН)", "code": "946905", "country": "Россия", "country_code": "RU", "latin_name": "Zabaykalsk (eksp.DSVN)"},
    {"name": "Забайкальск (эксп.ЗЧ)", "code": "947109", "country": "Россия", "country_code": "RU", "latin_name": "Zabaykalsk (eksp.ZCH)"},
    {"name": "Забайкальск (эксп.КЖД)", "code": "947005", "country": "Россия", "country_code": "RU", "latin_name": "Zabaykalsk (eksp.KZHD)"},
    {"name": "Наушки", "code": "937200", "country": "Россия", "country_code": "RU", "latin_name": "Naushki"},
    {"name": "Сухэ-Батор", "code": "010686", "country": "Монголия", "country_code": "MN", "latin_name": "Sukhbaatar"},
    {"name": "Салхит", "code": "010694", "country": "Монголия", "country_code": "MN", "latin_name": "Salkhit"},
    
    # Азербайджан
    {"name": "Астара (эксп.)", "code": "554503", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Astara (eksp.)"},
    {"name": "Гаджи Зайналабдин", "code": "546302", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Hacı Zeynalabdin"},
    {"name": "Имишли", "code": "552207", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Imishli"},
    {"name": "Баку-Товарная", "code": "547105", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Baku-Tovarnaya"},
    {"name": "Баку-Товарная (на терминал)", "code": "547603", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Baku-Tovarnaya (na terminal)"},
    {"name": "Баку-Торговая Пристань", "code": "547302", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Baku-Torgovaya Pristan"},
    {"name": "Баку-Торговая Пристань (перев.)", "code": "547209", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Baku-Torgovaya Pristan (perev.)"},
    {"name": "Баку-Торговая Пристань (эксп.)", "code": "547406", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Baku-Torgovaya Pristan (eksp.)"},
    {"name": "Алят", "code": "548502", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Alat"},
    {"name": "Алят (эксп. на Актау-Порт)", "code": "549204", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Alat (eksp. na Aktau-Port)"},
    {"name": "Алят (эксп. на Курык)", "code": "553002", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Alat (eksp. na Kuryk)"},
    {"name": "Алят (эксп. на Туркменбаши I)", "code": "548803", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Alat (eksp. na Turkmenbashi I)"},
    {"name": "Алят-Новая", "code": "548703", "country": "Азербайджан", "country_code": "AZ", "latin_name": "Alat-Novaya"},

    # Россия (Туапсе и Автово)
    {"name": "Автово (перев.)", "code": "035404", "country": "Россия", "country_code": "RU", "latin_name": "Avtovo (perev.)"},
    {"name": "Туапсе-Сортировочная (перев.)", "code": "533600", "country": "Россия", "country_code": "RU", "latin_name": "Tuapse-Sortirovochnaya (perev.)"},
    {"name": "Туапсе-Сортировочная (слив.)", "code": "533507", "country": "Россия", "country_code": "RU", "latin_name": "Tuapse-Sortirovochnaya (sliv.)"},

    # Грузия (Поти и паромы)
    {"name": "Поти", "code": "572107", "country": "Грузия", "country_code": "GE", "latin_name": "Poti"},
    {"name": "Поти (эксп.)", "code": "576201", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (exp.)"},
    {"name": "Поти (порт, эксп.)", "code": "572200", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (port, exp.)"},
    {"name": "Поти (паромная-эксп. на Керчь)", "code": "576409", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (parom, exp., Kerch)"},
    {"name": "Поти (паром эксп. на Кавказ)", "code": "576108", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (parom, exp., Kavkaz)"},
    {"name": "Поти (паром, эксп. на Констанцу)", "code": "572605", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (parom, exp. Konstantsa)"},
    {"name": "Поти (паром, эксп. на Паромная)", "code": "572304", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (parom, exp. Paromnaya)"},
    {"name": "Поти (паром, эксп. на Варну)", "code": "572003", "country": "Грузия", "country_code": "GE", "latin_name": "Poti (parom, exp.Varna)"},

    # Кыргызстан
    {"name": "Санкт-Петербург-Тов.-Московский", "code": "031808", "country": "Россия", "country_code": "RU", "latin_name": "Sankt-Peterburg-Tov.-Moskovskiy"},
    {"name": "Санкт-Петербург-Товарный-Витебский", "code": "033502", "country": "Россия", "country_code": "RU", "latin_name": "Sankt-Peterburg-Tovarnyy-Vitebskiy"},
    {"name": "Москва-Товарная-Курская", "code": "191509", "country": "Россия", "country_code": "RU", "latin_name": "Moskva-Tovarnaya-Kurskaya"},
    {"name": "Москва-Товарная-Павелецкая", "code": "193504", "country": "Россия", "country_code": "RU", "latin_name": "Moskva-Tovarnaya-Paveletskaya"},
    {"name": "Москва-Товарная-Рязанская", "code": "194009", "country": "Россия", "country_code": "RU", "latin_name": "Moskva-Tovarnaya-Ryazanskaya"},
    {"name": "Москва-Товарная-Смоленская", "code": "198207", "country": "Россия", "country_code": "RU", "latin_name": "Moskva-Tovarnaya-Smolenskaya"},
    {"name": "Москва-Товарная-Киевская", "code": "198002", "country": "Россия", "country_code": "RU", "latin_name": "Moskva-Tovarnaya-Kievskaya"},
    {"name": "Гатчина-Товарная-Балтийская", "code": "034007", "country": "Россия", "country_code": "RU", "latin_name": "Gatchina-Tovarnaya-Baltiyskaya"},

    # Туркменистан
    {"name": "Туркменбаши I", "code": "754505", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi I"},
    {"name": "Туркменбаши I (паром)", "code": "754806", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi I (parom)"},
    {"name": "Туркменбаши I (эксп.)", "code": "754609", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi I (eksp.)"},
    {"name": "Туркменбаши I (эксп., перев.)", "code": "877508", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi I (eksp., perev.)"},
    {"name": "Туркменбаши I (эксп.паром на Актау-Порт)", "code": "757005", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi I (eksp.parom na Aktau-Port)"},
    {"name": "Туркменбаши II", "code": "754702", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi II"},
    {"name": "Туркменбаши II (эксп.)", "code": "877103", "country": "Туркменистан", "country_code": "TM", "latin_name": "Turkmenbashi II (eksp.)"},

    # УЗБЕКИСТАН (Переименования с 23.03.2026)
    {"name": "Туртгул", "code": "739609", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Turtgul"},
    {"name": "Хужайли", "code": "737603", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Khuzhayli"},
    {"name": "Жумуртов", "code": "737904", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Zhumurtov"},
    {"name": "Назархон", "code": "739505", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Nazarkhon"},
    {"name": "Беруний", "code": "734605", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Beruniy"},
    {"name": "Чимбой", "code": "739308", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Chimboy"},
    {"name": "Элликальга", "code": "734501", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Ellikalga"},
    {"name": "Кумшунгул", "code": "739204", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Kumshungul"},
    {"name": "Тахиркул", "code": "739100", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Takhirkul"},
    {"name": "Борсакелмас", "code": "744607", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Borsakelmas"},
    {"name": "Жаслик", "code": "737001", "country": "Узбекистан", "country_code": "UZ", "latin_name": "ZHaslik"},
    {"name": "Коракалпогистон", "code": "736901", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Korakalpokiston"},
    {"name": "Кунгирот", "code": "737209", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Kungirot"},
    {"name": "Кунхужа", "code": "739702", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Kunkhuzha"},
    {"name": "Кирккиз", "code": "737105", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Kirkkiz"},
    {"name": "Кораузак", "code": "732506", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Korauzak"},
    {"name": "Найманкул", "code": "737707", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Naymankul"},
    {"name": "Найманкул (эксп.)", "code": "737800", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Naymankul (eksp.)"},
    {"name": "Тахиатош пристани", "code": "738907", "country": "Узбекистан", "country_code": "UZ", "latin_name": "Takhiotosh pristani"},
    {"name": "Айни", "code": "745506", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Aini"},
    {"name": "Айни (эксп.)", "code": "745402", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Aini (eksp.)"},
    {"name": "Бустон", "code": "938608", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Boston"},
    {"name": "Буребоб", "code": "747200", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Burebof"},
    {"name": "Буребоб (эксп.)", "code": "747107", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Burebof (eksp.)"},
    {"name": "Вахдат", "code": "745008", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Vahdat"},
    {"name": "Вахш", "code": "746301", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Vahsh"},
    {"name": "Дангара", "code": "748203", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Dangara"},
    {"name": "Дангара НПЗ", "code": "938701", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Dangara NPZ"},
    {"name": "Джаббор Расулов", "code": "747709", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Djabbor Rasulov"},
    {"name": "Джалолиддини Балхи", "code": "746509", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Djaloliddini Balhi"},
    {"name": "Джалолиддини Балхи (эксп.)", "code": "746903", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Djaloliddini Balhi (eksp.)"},
    {"name": "Джиликуль", "code": "748307", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Dzhilikul"},
    {"name": "Душанбе-1", "code": "745001", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Dushanbe-1"},
    {"name": "Душанбе-2", "code": "745309", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Dushanbe-2"},
    {"name": "Истиклол", "code": "747304", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Istiklol"},
    {"name": "Истиклол (эксп.)", "code": "747400", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Istiklol (eksp.)"},
    {"name": "Исфара", "code": "748504", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Isfara"},
    {"name": "Исфара (эксп.)", "code": "938904", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Isfara (eksp.)"},
    {"name": "Канибадам", "code": "748006", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Kanibadam"},
    {"name": "Куляб", "code": "748009", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Kulab"},
    {"name": "Куляб (эксп.)", "code": "748805", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Kulab (eksp.)"},
    {"name": "Махрам", "code": "747806", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Mahram"},
    {"name": "Пахтаабад (эксп.)", "code": "746000", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Pahtaabad (eksp.)"},
    {"name": "Регар", "code": "745807", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Regar"},
    {"name": "Рохаты", "code": "745101", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Rohaty"},
    {"name": "Сангтуда", "code": "748701", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Sangtuda"},
    {"name": "Спитамен", "code": "747605", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Spitamen"},
    {"name": "Спитамен (перев.)", "code": "745900", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Spitamen (perev.)"},
    {"name": "Спитамен (эксп.)", "code": "747501", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Spitamen (eksp.)"},
    {"name": "Чептура", "code": "745703", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Cheptura"},
    {"name": "Ханака", "code": "745600", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hanaka"},
    {"name": "Хатлон", "code": "746405", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hatlon"},
    {"name": "Хатлон (эксп.)", "code": "746104", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hatlon (eksp.)"},
    {"name": "Хошади", "code": "746706", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hoshadi"},
    {"name": "Хошади (эксп.)", "code": "746805", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hoshadi (eksp.)"},
    {"name": "Худжанд", "code": "747802", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hujand"},
    {"name": "Хулбук", "code": "747003", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Hulbuk"},
    {"name": "Шаартуз", "code": "746602", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Shaartuz"},
    {"name": "Яван", "code": "746208", "country": "Таджикистан", "country_code": "TJ", "latin_name": "Yavan"},
]

# ============================================================
# PDF PARSERS (Для не-Российских стран)
# ============================================================
COUNTRY_ALIASES = {
    "AZ": ["азербайджан"], "AF": ["афганистан"], "BY": ["беларус"], "BG": ["болгар"],
    "HU": ["венгр"], "VN": ["вьетнам"], "GE": ["грузинской железной дороги"], "IR": ["иран"],
    "KZ": ["казахстан"], "CN": ["китай"], "KP": ["кндр"], "KG": ["кыргыз"], "KR": ["республики кореи"],
    "LA": ["лаос"], "LV": ["латв"], "LT": ["литв"], "MD": ["молдов"], "MN": ["монгол"],
    "PL": ["поль"], "RU": ["россий"], "RO": ["румын", "чфр"], "SK": ["словац"],
    "TJ": ["таджик"], "TM": ["туркмен"], "UZ": ["узбек"], "UA": ["украин"], "CZ": ["чеш"], "EE": ["эстон"],
}

def normalize_space(value: str) -> str:
    if not value: return ""
    return re.sub(r"\s+", " ", value.replace("\xa0", " ").replace("\u200b", "")).strip()

def normalize_code(value: str) -> str | None:
    if not value: return None
    value = str(value).strip()
    if re.fullmatch(r"\d{6}", value): return value
    digits = re.sub(r"\D", "", value)
    if len(digits) == 6: return digits
    # Если код короче 6 цифр, дополняем нулями слева (для Excel)
    if len(digits) > 0 and len(digits) < 6:
        return digits.zfill(6)
    return None

def clean_station_name(value: str) -> str:
    value = normalize_space(value)
    value = re.sub(r'^\d{1,2}\s+', '', value)
    value = re.sub(r"^[|;:,]+|[|;:,]+$", "", value).strip()
    value = value.replace('—', '-').replace('–', '-').replace('−', '-')
    return value

# ============================================================
# EXCEL PARSER (Для России)
# ============================================================
def parse_excel_stations(filepath: Path) -> list[dict]:
    if not pd or not filepath.exists():
        print(f"⚠ Excel файл не найден ({filepath}) или не установлен pandas. Пропускаем Excel парсинг.")
        return []

    print(f"Чтение Excel: {filepath}")
    try:
        # Читаем первые несколько строк, чтобы найти заголовок
        df = pd.read_excel(filepath, header=None, engine='xlrd')
        
        # Ищем строку с заголовками
        header_row = 0
        for idx, row in df.iterrows():
            if row.astype(str).str.contains("Наименование").any() and row.astype(str).str.contains("Код").any():
                header_row = idx
                break
        
        # Перечитываем с правильным заголовком
        df = pd.read_excel(filepath, header=header_row, engine='xlrd')
        
        # Переименовываем колонки для удобства (на случай если названия немного другие)
        columns = df.columns.tolist()
        name_col = next((c for c in columns if "Наименование" in str(c)), None)
        road_col = next((c for c in columns if "Дорога" in str(c)), None)
        code_col = next((c for c in columns if "Код" in str(c)), None)

        if not all([name_col, road_col, code_col]):
            print("⚠ Не удалось найти нужные колонки в Excel.")
            return []

        records = []
        for _, row in df.iterrows():
            name = str(row[name_col]).strip()
            road_short = str(row[road_col]).strip()
            code = normalize_code(str(row[code_col]))

            if not name or not code or pd.isna(row[name_col]):
                continue

            # Очищаем название
            name = clean_station_name(name)
            
            # Определяем полное название дороги
            railway = RZD_RAILWAY_MAP.get(road_short, "")
            # Если дорога не распознана, пробуем определить по префиксу кода
            if not railway and road_short in ["", "nan", "None"]:
                 railway = get_railway(code)

            # Пытаемся понять страну по дороге
            country_code = "RU" # По умолчанию Россия, если дорога из РФ
            country_name = "Россия"

            if road_short in ["Кзх", "Узбк", "Бел", "Млд", "Грз", "Азерб", "ЮКЖД", "Трк", "Кырг", "Тадж", "Лат", "Лит", "Эст", "Од", "Льв", "Южн", "Ю-Зап", "Дон", "Придн"]:
                # Это не Россия, пытаемся сопоставить код страны по дороге
                road_to_country = {
                    "Кзх": "KZ", "Узбк": "UZ", "Бел": "BY", "Млд": "MD", "Грз": "GE", "Азерб": "AZ",
                    "ЮКЖД": "AM", "Трк": "TM", "Кырг": "KG", "Тадж": "TJ", "Лат": "LV", "Лит": "LT",
                    "Эст": "EE", "Од": "UA", "Льв": "UA", "Южн": "UA", "Ю-Зап": "UA", "Дон": "UA", "Придн": "UA"
                }
                country_code = road_to_country.get(road_short, "RU") # Если не нашли, пусть будет RU
                country_name = COUNTRIES.get(country_code, "Россия")

            # Мы используем только станции РФ из Excel в этом примере,
            # чтобы не ломать наши правила для остальных стран. 
            # Но если вы хотите использовать Excel и для них, можно убрать этот if.
            if country_code == "RU":
                records.append({
                    "name": name,
                    "code": code,
                    "country": "Россия",
                    "country_code": "RU",
                    "railway": railway,
                    "latin_name": "" # В Excel нет латиницы, но она подтянется из PDF при слиянии
                })
        print(f"  ✓ Из Excel извлечено российских станций: {len(records)}")
        return records
    except Exception as e:
        print(f"  ✗ Ошибка чтения Excel: {e}")
        return []

# ============================================================
# PDF PARSERS (Упрощенные для краткости, логика та же)
# ============================================================
def download_pdf(url: str) -> bytes:
    try:
        response = requests.get(url, headers=HEADERS, timeout=(10, 30))
        response.raise_for_status()
        if not response.content.startswith(b"%PDF"): raise RuntimeError("Not a PDF")
        return response.content
    except Exception as exc:
        raise RuntimeError(f"Network error: {exc}")

def discover_osjd_links() -> dict[str, str]:
    urls = {}
    try:
        response = requests.get(OSJD_PAGE, headers=HEADERS, timeout=30)
        soup = BeautifulSoup(response.text, "html.parser")
        for link in soup.find_all("a"):
            href = link.get("href")
            if not href: continue
            combined = f"{normalize_space(link.get_text(' ', strip=True))} {href}".lower()
            if "api/media/resources" not in combined and ".pdf" not in combined: continue
            if href.startswith("/"): href = "https://osjd.org" + href
            match = re.search(r"/api/media/resources/(\d+)", href)
            pdf_url = f"https://osjd.org/api/media/resources/{match.group(1)}?action=download" if match else href
            for code, aliases in COUNTRY_ALIASES.items():
                if code not in urls and any(a in combined for a in aliases):
                    urls[code] = pdf_url
                    break
    except Exception as e:
        print(f"Discovery error: {e}")
    return urls

# Упрощенный парсинг PDF (сохраняем вашу логику)
def parse_pdf(pdf_bytes: bytes, country_code: str) -> list[dict]:
    import fitz
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    t_recs = []
    for page in doc:
        text = page.get_text("text")
        lines = text.split('\n')
        buffer_name = ""
        for line in lines:
            line = normalize_space(line)
            if not line: continue
            matches = list(re.finditer(r'(?<!\d)(\d{6})(?!\d)', line))
            if not matches:
                if re.search(r'[А-Яа-яЁёA-Za-z]', line):
                    if buffer_name and re.match(r'^[а-яё\(\,\.]', line): buffer_name += " " + line
                    else: buffer_name = line
                continue
            for i, match in enumerate(matches):
                code = match.group(1)
                if i == 0:
                    left = line[:match.start()].strip()
                    if not left and buffer_name: left = buffer_name
                    buffer_name = ""
                else:
                    left = line[matches[i-1].end():match.start()].strip()
                
                right = line[match.end():matches[i+1].start() if i+1 < len(matches) else len(line)].strip()
                
                left = re.sub(r'.*\d{6}\s*', '', left)
                left = clean_station_name(left)
                left = re.sub(r'\s+([,\.\)])', r'\1', left)

                lat_match = re.match(r'^([A-Za-z\s\-\(\)\.]+)', right)
                if lat_match:
                    lat = clean_station_name(lat_match.group(1))
                    if left and lat and len(left) > 1 and len(lat) > 1:
                        # Простая проверка, чтобы не брать мусор
                        if not re.search(r"\d{6}", left):
                            t_recs.append({
                                "name": left, "code": code, 
                                "country": COUNTRIES[country_code], "country_code": country_code, 
                                "latin_name": lat
                            })
    doc.close()
    return t_recs

# ============================================================
# MAIN
# ============================================================
def main():
    print("=" * 70)
    print("OSJD + RZD HYBRID STATIONS UPDATE")
    print("=" * 70)

    # 1. Загружаем Excel данные (Россия)
    excel_stations = parse_excel_stations(EXCEL_FILE)
    excel_dict = {s["code"]: s for s in excel_stations} # Словарь для быстрого поиска

    # 2. Загружаем PDF данные (Все страны)
    pdf_urls = discover_osjd_links()
    pdf_urls.update({
        "GE": "https://osjd.org/api/media/resources/2814?action=download",
        "EE": "https://osjd.org/api/media/resources/1671839?action=download",
        # Добавьте FALLBACK тут, если нужно
    })

    existing = []
    if OUTPUT_FILE.exists():
        try:
            with OUTPUT_FILE.open("r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception: pass

    all_new = []
    
    # Парсим страны из PDF
    for code, name in ACTIVE_COUNTRIES.items():
        url = pdf_urls.get(code)
        if not url: continue
        
        print(f"\nCOUNTRY {code} — {name}")
        try:
            pdf_bytes = download_pdf(url)
            recs = parse_pdf(pdf_bytes, code)
            
            # Если это Россия, мы берем данные из PDF ТОЛЬКО для тех станций, которых нет в Excel (чтобы не потерять латиницу)
            # Или мы можем полностью довериться Excel для РФ.
            if code == "RU":
                print(f"  PDF (RU): найдено {len(recs)}. Объединяем с Excel...")
                # Сливаем: Excel приоритетнее для названий и дорог
                merged_ru = {}
                for r in recs:
                    merged_ru[r["code"]] = r # сначала кладем из PDF (там есть latin_name)
                for code_ex, ex_rec in excel_dict.items():
                    if code_ex in merged_ru:
                        # Обновляем данные из Excel, но сохраняем латиницу из PDF
                        merged_ru[code_ex]["name"] = ex_rec["name"]
                        merged_ru[code_ex]["railway"] = ex_rec["railway"]
                    else:
                        # Если в PDF не было, добавляем чисто из Excel
                        merged_ru[code_ex] = ex_rec
                all_new.extend(merged_ru.values())
            else:
                all_new.extend(recs)
            print(f"  ✓ {code}: итого {len(recs)} записей")
        except Exception as e:
            print(f"  ✗ Ошибка в {code}: {e}")

    # 3. Объединение с существующими и ручными правками
    # Берем новые данные для стран, которые успешно спарсились
    new_countries = {r["country_code"] for r in all_new}
    merged = [r for r in existing if r.get("country_code") not in new_countries]
    merged.extend(all_new)
    
    # Добавляем ручные правки
    manual_keys = {(m["country_code"], m["code"]) for m in MANUAL_ADDITIONS}
    merged = [r for r in merged if (r["country_code"], r["code"]) not in manual_keys]
    merged.extend(MANUAL_ADDITIONS)
    
    # 4. ЖЕЛЕЗНОЕ ПРАВИЛО: Дорога только для России
    for m in merged:
        if m.get("country_code") == "RU":
            if "railway" not in m or not m["railway"]:
                m["railway"] = get_railway(m["code"])
        else:
            m.pop("railway", None) # У всех остальных удаляем

    merged = sorted(merged, key=lambda r: (r["country_code"], r["name"]))
    
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
        
    print(f"\nSUCCESS! Всего записей в базе: {len(merged)}")

if __name__ == "__main__":
    main()
