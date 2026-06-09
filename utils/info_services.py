# ============================================
# Info Services - Weather, Currency, Crypto
# ============================================

import asyncio
import logging
import time
from typing import Dict, List, Optional, Tuple
from datetime import datetime

import aiohttp

logger = logging.getLogger(__name__)


class InfoServices:
    """Provides real-time information: weather, exchange rates, crypto prices"""

    def __init__(self):
        self._weather_cache: Dict[str, Tuple[dict, float]] = {}
        self._exchange_cache: Optional[Tuple[dict, float]] = None
        self._crypto_cache: Optional[Tuple[dict, float]] = None
        self._weather_cache_ttl = 600
        self._exchange_cache_ttl = 600
        self._crypto_cache_ttl = 120

    async def get_weather(self, city: str) -> Optional[str]:
        cache_key = city.lower().strip()
        query_city = city.strip()
        now = time.time()

        if cache_key in self._weather_cache:
            data, ts = self._weather_cache[cache_key]
            if now - ts < self._weather_cache_ttl:
                return self._format_weather(data)

        weather_data = await self._fetch_weather(query_city)
        if weather_data is None:
            return f"❌ Не удалось найти город «{city}». Проверьте правильность написания или укажите ближайший крупный город"

        self._weather_cache[cache_key] = (weather_data, now)
        return self._format_weather(weather_data)

    async def _fetch_weather(self, city: str) -> Optional[dict]:
        try:
            headers = {'User-Agent': 'AndromedaAssistant/1.0'}
            async with aiohttp.ClientSession(headers=headers) as session:
                candidates = self._city_name_candidates(city)
                results = []
                geo_data = {}

                for candidate in candidates:
                    geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={candidate}&count=3&language=ru&format=json"
                    async with session.get(geo_url, timeout=aiohttp.ClientTimeout(total=10)) as geo_resp:
                        if geo_resp.status != 200:
                            continue
                        geo_data = await geo_resp.json()
                        results = geo_data.get('results') or []
                        if results:
                            break

                if not results:
                    return None

                lat = results[0]['latitude']
                lon = results[0]['longitude']
                name = results[0].get('name', city)
                country = results[0].get('country', '')

                weather_url = (
                    "https://api.open-meteo.com/v1/forecast"
                    f"?latitude={lat}&longitude={lon}"
                    "&current_weather=true"
                    "&timezone=auto"
                    "&windspeed_unit=kmh"
                )

                async with session.get(weather_url, timeout=aiohttp.ClientTimeout(total=10)) as weather_resp:
                    if weather_resp.status != 200:
                        logger.error(f"Weather HTTP {weather_resp.status}")
                        return None
                    weather_data = await weather_resp.json()

                current = weather_data.get('current_weather', {})
                return {
                    'city': name,
                    'country': country,
                    'temp_c': current.get('temperature'),
                    'wind_kmph': current.get('windspeed'),
                    'weathercode': current.get('weathercode'),
                    'timezone': weather_data.get('timezone', ''),
                }
        except asyncio.TimeoutError:
            logger.error("Weather fetch timeout")
            return None
        except Exception as e:
            logger.error(f"Weather fetch error: {e}")
            return None

    def _city_name_candidates(self, city: str) -> List[str]:
        c = city.strip()
        candidates = [c, c.title(), c.capitalize()]
        inflections = []
        if c.endswith('е'):
            inflections += [c[:-1] + 'ь', c[:-1]]
        if c.endswith('и'):
            inflections += [c[:-1] + 'ь', c[:-1] + 'й']
        if c.endswith('ю'):
            inflections += [c[:-1] + 'я', c[:-1]]
        if c.endswith('ом') or c.endswith('ем'):
            inflections += [c[:-2]]
        seen = set(candidates)
        for i in inflections:
            variants = {i, i.title(), i.capitalize()}
            for v in variants:
                if v not in seen:
                    seen.add(v)
                    candidates.append(v)
        return candidates

    def _wmo_to_ru(self, code: int) -> str:
        mapping = {
            0: 'Ясно',
            1: 'Преимущественно ясно',
            2: 'Переменная облачность',
            3: 'Пасмурно',
            45: 'Туман',
            48: 'Инейный туман',
            51: 'Слабая морось',
            53: 'Умеренная морось',
            55: 'Сильная морось',
            56: 'Слабая ледяная морось',
            57: 'Сильная ледяная морось',
            61: 'Слабый дождь',
            63: 'Умеренный дождь',
            65: 'Сильный дождь',
            71: 'Слабый снег',
            73: 'Умеренный снег',
            75: 'Сильный снег',
            80: 'Ливни слабые',
            81: 'Ливни умеренные',
            82: 'Ливни сильные',
            95: 'Гроза',
            96: 'Гроза с градом',
            99: 'Гроза с сильным градом',
        }
        return mapping.get(code, f'Код {code}')

    def _format_weather(self, data: dict) -> str:
        try:
            city_name = data.get('city', '')
            country = data.get('country', '')
            temp = data.get('temp_c', '--')
            wind_kmph = data.get('wind_kmph', '--')
            code = data.get('weathercode')
            desc = self._wmo_to_ru(code) if code is not None else '--'

            response = (
                f"🌤 <b>Погода в {city_name} ({country})</b>\n\n"
                f"🌡 Температура: <code>{temp}°C</code>\n"
                f"🌬 Ветер: <code>{wind_kmph} км/ч</code>\n"
                f"📝 Описание: <b>{desc}</b>"
            )
            return response
        except Exception as e:
            logger.error(f"Weather format error: {e}")
            return "❌ Не удалось обработать данные о погоде"

    async def get_exchange_rates(self) -> Optional[str]:
        now = time.time()

        if self._exchange_cache:
            data, ts = self._exchange_cache
            if now - ts < self._exchange_cache_ttl:
                return self._format_exchange(data)

        url = "https://open.er-api.com/v6/latest/USD"

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status != 200:
                        return "❌ Не удалось получить курсы валют"
                    data = await resp.json()

            if data.get('result') != 'success':
                return "❌ Ошибка при получении курсов валют"

            self._exchange_cache = (data, now)
            return self._format_exchange(data)
        except asyncio.TimeoutError:
            return "❌ Тайм-аут при запросе курсов валют"
        except Exception as e:
            logger.error(f"Exchange rates fetch error: {e}")
            return f"❌ Ошибка получения курсов валют: {e}"

    def _format_exchange(self, data: dict) -> str:
        try:
            rates = data.get('rates', {})
            base = data.get('base_code', 'USD')
            date = data.get('time_last_update_utc', '')[:10]

            targets = ['EUR', 'RUB', 'GBP', 'CNY', 'JPY', 'KZT', 'BYN', 'UAH']
            lines = []
            for cur in targets:
                if cur in rates:
                    lines.append(f"• <b>{cur}</b>: <code>{rates[cur]:.2f}</code>")

            if not lines:
                return "❌ Нет данных о курсах валют"

            response = (
                f"💱 <b>Курсы валют (базис {base})</b>\n"
                f"📅 Дата: <code>{date}</code>\n\n"
                + "\n".join(lines)
            )
            return response
        except Exception as e:
            logger.error(f"Exchange format error: {e}")
            return "❌ Не удалось обработать курсы валют"

    async def get_crypto_prices(self) -> Optional[str]:
        now = time.time()

        if self._crypto_cache:
            data, ts = self._crypto_cache
            if now - ts < self._crypto_cache_ttl:
                return self._format_crypto(data)

        url = (
            "https://api.coingecko.com/api/v3/simple/price"
            "?ids=bitcoin,ethereum,solana,binancecoin,ripple,cardano,dogecoin"
            "&vs_currencies=usd,rub"
            "&include_24hr_change=true"
        )

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status != 200:
                        return "❌ Не удалось получить данные по криптовалютам"
                    data = await resp.json()

            self._crypto_cache = (data, now)
            return self._format_crypto(data)
        except asyncio.TimeoutError:
            return "❌ Тайм-аут при запросе криптовалют"
        except Exception as e:
            logger.error(f"Crypto fetch error: {e}")
            return f"❌ Ошибка получения криптовалют: {e}"

    def _format_crypto(self, data: dict) -> str:
        try:
            names = {
                'bitcoin': 'Bitcoin',
                'ethereum': 'Ethereum',
                'solana': 'Solana',
                'binancecoin': 'BNB',
                'ripple': 'XRP',
                'cardano': 'Cardano',
                'dogecoin': 'Dogecoin',
            }

            lines = []
            for key, label in names.items():
                if key not in data:
                    continue
                coin = data[key]
                usd = coin.get('usd', '--')
                rub = coin.get('rub', '--')
                change = coin.get('usd_24h_change', 0)
                arrow = "📈" if change >= 0 else "📉"
                change_str = f"{arrow} {change:+.1f}%"
                lines.append(f"• <b>{label}</b>: <code>${usd:,.2f}</code> / <code>₽{rub:,.2f}</code> ({change_str})")

            if not lines:
                return "❌ Нет данных по криптовалютам"

            response = f"🪙 <b>Криптовалюты</b>\n\n" + "\n".join(lines)
            return response
        except Exception as e:
            logger.error(f"Crypto format error: {e}")
            return "❌ Не удалось обработать данные по криптовалютам"


info_services = InfoServices()
