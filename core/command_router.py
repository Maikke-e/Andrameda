# ============================================
# Command Router - Routes commands to handlers
# ============================================

import asyncio
import logging
import re
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime

from groq import AsyncGroq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from config import GROQ_API_KEY, GROQ_MODEL, GROQ_TEMPERATURE, GROQ_MAX_TOKENS, VA_NAME
from utils.info_services import info_services

logger = logging.getLogger(__name__)


class CommandRouter:
    """Routes user commands to appropriate handlers"""
    
    def __init__(self):
        self.groq = AsyncGroq(api_key=GROQ_API_KEY)
        self.handlers = self._register_handlers()
        self._info_services = None
    
    def _register_handlers(self) -> Dict[str, callable]:
        """Register command handlers"""
        return {
            # Browser commands
            'browser_open': self._handle_browser_open,
            'browser_close_tab': self._handle_browser_close_tab,
            'browser_switch_tab': self._handle_browser_switch_tab,
            'browser_read_news': self._handle_browser_read_news,
            'browser_save_article': self._handle_browser_save_article,
            'browser_launch_or_focus': self._handle_browser_launch_or_focus,
            
            # Window commands
            'window_switch': self._handle_window_switch,
            'window_minimize': self._handle_window_minimize,
            'window_maximize': self._handle_window_maximize,
            'window_snap_left': self._handle_window_snap_left,
            'window_snap_right': self._handle_window_snap_right,
            'window_fullscreen': self._handle_window_fullscreen,
            
            # Reminder commands
            'reminder_set': self._handle_reminder_set,
            'reminder_timer': self._handle_timer,
            'reminder_alarm': self._handle_alarm,
            'reminder_list': self._handle_reminder_list,
            'reminder_cancel': self._handle_reminder_cancel,
            
            # System commands
            'system_status': self._handle_system_status,
            'system_volume': self._handle_system_volume,
            'system_monitor_off': self._handle_monitor_off,
            'system_shutdown': self._handle_system_shutdown,
            'system_restart': self._handle_system_restart,
            'system_hibernate': self._handle_system_hibernate,
            'system_sleep': self._handle_system_sleep,
            'system_lock': self._handle_system_lock,
            'system_screenshot': self._handle_screenshot,
            
            # Assistant control commands
            'assistant_deactivate': self._handle_assistant_deactivate,
            'assistant_activate': self._handle_assistant_activate,
            'assistant_status': self._handle_assistant_status,
            'assistant_auto_shutdown': self._handle_assistant_auto_shutdown,
            
            # File commands
            'file_create': self._handle_file_create,
            'file_edit': self._handle_file_edit,
            'file_delete': self._handle_file_delete,
            'file_write': self._handle_file_write,
            
            # TTS control commands
            'tts_switch': self._handle_tts_switch,

            # Info commands
            'weather': self._handle_weather,
            'exchange_rates': self._handle_exchange_rates,
            'crypto_prices': self._handle_crypto_prices,
        }
    

    def _get_tools(self) -> List[Dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "browser_action",
                    "description": "Управление Яндекс браузером",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["open", "close_tab", "switch_tab", "read_news", "save_article", "launch_or_focus"],
                                "description": "Действие с браузером"
                            },
                            "target": {
                                "type": "string",
                                "description": "Название сайта (яндекс, youtube, вк) или вкладки"
                            }
                        },
                        "required": ["action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "window_action",
                    "description": "Управление окнами Windows",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["switch", "minimize", "maximize", "snap_left", "snap_right", "fullscreen"],
                                "description": "Действие с окном"
                            },
                            "window_name": {
                                "type": "string",
                                "description": "Название окна"
                            }
                        },
                        "required": ["action", "window_name"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "reminder_action",
                    "description": "Управление напоминаниями, будильниками и таймерами",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["set", "timer", "alarm", "list", "cancel"],
                                "description": "Тип действия"
                            },
                            "time_value": {
                                "type": "integer",
                                "description": "Значение времени (для таймеров/напоминаний) или ID напоминания"
                            },
                            "time_unit": {
                                "type": "string",
                                "enum": ["minutes", "hours", "seconds"],
                                "description": "Единица измерения времени"
                            },
                            "hour": {
                                "type": "integer",
                                "description": "Час для будильника (0-23)"
                            },
                            "minute": {
                                "type": "integer",
                                "description": "Минута для будильника (0-59)"
                            },
                            "message": {
                                "type": "string",
                                "description": "Текст напоминания"
                            }
                        },
                        "required": ["action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "system_action",
                    "description": "Управление системой Windows",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["status", "volume", "monitor_off", "shutdown", "restart", "hibernate", "sleep", "lock", "screenshot"],
                                "description": "Действие с системой"
                            },
                            "volume_level": {
                                "type": "string",
                                "description": "Уровень громкости (0-100) или 'on', 'off', 'up', 'down'"
                            }
                        },
                        "required": ["action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "assistant_action",
                    "description": "Управление самим голосовым помощником",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["deactivate", "activate", "status", "auto_shutdown"],
                                "description": "Действие с помощником"
                            },
                            "time_value": {
                                "type": "integer",
                                "description": "Время до автовыключения"
                            },
                            "time_unit": {
                                "type": "string",
                                "enum": ["minutes", "hours", "seconds"],
                                "description": "Единица измерения времени"
                            }
                        },
                        "required": ["action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "file_action",
                    "description": "Управление текстовыми файлами на рабочем столе",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["create", "edit", "delete", "write"],
                                "description": "Действие с файлом"
                            },
                            "filename": {
                                "type": "string",
                                "description": "Имя файла без расширения"
                            },
                            "content": {
                                "type": "string",
                                "description": "Текст для записи"
                            }
                        },
                        "required": ["action", "filename"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "tts_action",
                    "description": "Смена движка TTS",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["switch"],
                                "description": "Переключить движок TTS"
                            }
                        },
                        "required": ["action"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "info_action",
                    "description": "Получение информации (погода, валюты, криптовалюты)",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["weather", "exchange_rates", "crypto_prices"],
                                "description": "Тип запрашиваемой информации"
                            },
                            "city": {
                                "type": "string",
                                "description": "Город для прогноза погоды"
                            }
                        },
                        "required": ["action"]
                    }
                }
            }
        ]
    async def route(self, text: str, context: List[Dict], user_id: int,
                    reminder_system=None, tts_engine=None, context_manager=None) -> Tuple[str, str]:
        """
        Route command to appropriate handler using LLM function calling
        Returns: (response_text, action_type)
        """
        text_lower = text.lower().strip()
        
        # Build messages for LLM
        messages = [
            {"role": "system", "content": f"Ты голосовой ассистент {VA_NAME}. Текущее время: {datetime.now().strftime('%H:%M')}. "
                                          f"Определи намерение пользователя и вызови соответствующую функцию, если запрос является командой. "
                                          f"Если это обычный разговор, отвечай как обычно."},
        ]

        # Добавляем контекст (опционально ограничиваем для вызова функций)
        if len(context) > 0:
            # Оставим только последние несколько сообщений для понимания
            recent_context = context[-3:]
            messages.extend(recent_context)

        # Добавляем текущий текст (если он не в контексте)
        if messages[-1].get("content") != text:
             messages.append({"role": "user", "content": text})

        # Sanitize messages for Groq API (remove unsupported keys like 'action_type')
        sanitized_messages = []
        for msg in messages:
            sanitized_msg = {k: v for k, v in msg.items() if k in ['role', 'content', 'name', 'tool_calls', 'tool_call_id']}
            sanitized_messages.append(sanitized_msg)

        try:
            response = await self.groq.chat.completions.create(
                model=GROQ_MODEL,
                messages=sanitized_messages,
                tools=self._get_tools(),
                tool_choice="auto",
                temperature=0.1,  # Низкая температура для функций
                max_tokens=GROQ_MAX_TOKENS
            )

            message = response.choices[0].message

            if message.tool_calls:
                tool_call = message.tool_calls[0]
                function_name = tool_call.function.name
                import json
                try:
                    function_args = json.loads(tool_call.function.arguments)
                except Exception:
                    function_args = {}

                logger.info(f"LLM Tool Call: {function_name} with {function_args}")

                # Lazy import to avoid circular dependencies
                from browser.yandex_controller import YandexBrowserController
                from windows.window_manager import WindowManager
                
                browser = YandexBrowserController()
                window_manager = WindowManager()
                
                if reminder_system is None:
                    from reminders.reminder_system import ReminderSystem
                    reminder_system = ReminderSystem()
                
                # Map LLM function to our handler
                action = function_args.get("action")
                handler_name = f"{function_name}_{action}" if action else function_name
                
                # Special cases matching old mapping
                if function_name == "browser_action":
                    handler_name = f"browser_{action}"
                elif function_name == "window_action":
                    handler_name = f"window_{action}"
                elif function_name == "reminder_action":
                    handler_name = f"reminder_{action}"
                elif function_name == "system_action":
                    handler_name = f"system_{action}"
                elif function_name == "assistant_action":
                    handler_name = f"assistant_{action}"
                elif function_name == "file_action":
                    handler_name = f"file_{action}"
                elif function_name == "tts_action":
                    handler_name = f"tts_{action}"
                elif function_name == "info_action":
                    handler_name = f"{action}"

                if handler_name in self.handlers:
                    handler = self.handlers[handler_name]
                    # We pass the raw kwargs to the handler, so we need to update handlers!
                    result = await handler(function_args, browser, window_manager, reminder_system, user_id, tts_engine)

                    if isinstance(result, tuple):
                        return result
                    return result, 'command_executed'
                else:
                    logger.warning(f"Handler not found for: {handler_name}")
                    return f"Извините, я поняла, что нужно сделать ({handler_name}), но эта функция еще не готова.", 'error'
            else:
                # Если LLM не вызвала функцию, значит это разговор
                return await self._handle_conversation(text, context, user_id, reminder_system, context_manager)

        except Exception as e:
            import groq
            if isinstance(e, groq.PermissionDeniedError) or (hasattr(e, 'status_code') and e.status_code == 403):
                logger.error(f"Groq API Error 403 (Permission Denied): {e}")
                return "❌ Доступ к нейросети заблокирован (Ошибка 403). Пожалуйста, включите VPN или настройте прокси.", 'error'

            logger.error(f"Routing/LLM error: {e}", exc_info=True)
            # Fallback to general conversation if tool calling fails
            return await self._handle_conversation(text, context, user_id, reminder_system, context_manager)

    async def _handle_conversation(self, text: str, context: List[Dict],
                                    user_id: int, reminder_system=None, context_manager=None) -> Tuple[str, str]:
        """Handle general conversation with LLM using full conversation history and memory"""
        try:
            # Use provided context_manager or create new one
            if context_manager is None:
                from core.context_manager import ContextManager
                context_manager = ContextManager()
            
            # Use the context passed from telegram_bot (already includes memory and continuation detection)
            conversation_history = context
            
            # Get current time for context
            current_time = datetime.now().strftime("%H:%M")
            current_date = datetime.now().strftime("%d.%m.%Y")
            
            # Get topic summary for learning context
            topic_summary = context_manager.get_topic_summary(user_id)
            
            system_prompt = f"""Ты — голосовой ассистент {VA_NAME}. Ты дружелюбная, умная и немного игривая.

            Текущее время: {current_time}
            Текущая дата: {current_date}

            Ты можешь:
            - Управлять браузером Яндекс (открывать, закрывать вкладки, читать новости)
            - Управлять окнами (переключать, сворачивать, разворачивать, расположать)
            - Ставить напоминания, таймеры и будильники
            - Работать с текстовыми файлами на рабочем столе (создавать, редактировать, удалять)
            - Показывать погоду в любом городе
            - Показывать курсы валют
            - Показывать актуальные цены криптовалют
            - Поддерживать разговор и отвечать на вопросы

            СТРОГИЕ ПРАВИЛА:
            1. Для запросов о погоде, курсах валют или криптовалютах НИКОГДА не выдумывай цифры. Эти данные быстро устаревают.
            2. Если пользователь спрашивает погоду, курсы или крипту — delegates это соответствующим инструментам. В твоём ответе не должно быть конкретных цифр по курсам, температуре или ценам.
            3. Если не уверена в цифрах — лучше сказать "Пожалуйста, подождите, запрашиваю актуальные данные", чем придумать число.
            4. Никогда не используй выдуманные единицы измерения (например, "криптовалютное кольцо" вместо "биткоин" или "монета").

            ВАЖНО: У тебя есть доступ к полной истории диалога с пользователем. Используй её для понимания контекста.
            Если пользователь отвечает коротко (да, нет, хорошо, ок, конечно) — это ответ на твой предыдущий вопрос или предложение.
            Если пользователь просит продолжить что-то — вспомни, о чём шла речь ранее.

            Твои частые темы общения: {', '.join([f'{k}: {v} раз' for k, v in topic_summary.items()]) if topic_summary else 'Пока нет'}

            Отвечай кратко (1-3 предложения), по-человечески, с эмодзи. Если пользователь просит что-то сделать, что ты не умеешь — предложи альтернативу или объясни, что можешь сделать."""

            # Build messages for LLM with full conversation history
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history (already includes current user message)
            messages.extend(conversation_history)
            
            # Sanitize messages for Groq API (remove unsupported keys like 'action_type')
            sanitized_messages = []
            for msg in messages:
                sanitized_msg = {k: v for k, v in msg.items() if k in ['role', 'content', 'name', 'tool_calls', 'tool_call_id']}
                sanitized_messages.append(sanitized_msg)

            response = await self.groq.chat.completions.create(
                model=GROQ_MODEL,
                messages=sanitized_messages,
                temperature=GROQ_TEMPERATURE,
                max_tokens=GROQ_MAX_TOKENS
            )
            
            answer = response.choices[0].message.content
            
            return answer, 'conversation'
            
        except Exception as e:
            import groq
            if isinstance(e, groq.PermissionDeniedError) or (hasattr(e, 'status_code') and e.status_code == 403):
                logger.error(f"Groq API Error 403 (Permission Denied): {e}")
                return "❌ Доступ к нейросети заблокирован (Ошибка 403). Пожалуйста, включите VPN или настройте прокси.", 'error'

            logger.error(f"LLM error: {e}")
            return f"Извини, не могу сейчас ответить. Ошибка: {e}", 'error'
    
    def _extract_topic(self, text: str) -> str:
        """Extract topic from user message for memory categorization"""
        text_lower = text.lower()
        
        # Simple topic extraction based on keywords
        topics = {
            'food': ['салат', 'еда', 'food', 'рецепт', 'готов', 'cook', 'кухня'],
            'news': ['новости', 'news', 'события', 'событие'],
            'browser': ['браузер', 'browser', 'youtube', 'ютуб', 'вк', 'vk', 'гугл'],
            'reminder': ['напоминание', 'напомни', 'таймер', 'будильник', 'alarm'],
            'system': ['статус', 'состояние', 'как дела', 'система'],
            'file': ['файл', 'file', 'документ', 'текст'],
            'window': ['окно', 'window', 'сверни', 'разверни', 'переключись']
        }
        
        for topic, keywords in topics.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return topic
        
        return 'general'
    
    # ============== Browser Handlers ==============
    
    async def _handle_browser_open(self, params, browser, wm, rs, user_id, tts_engine=None):
        target = params.get('target', 'yandex')

        urls = {
            'яндекс': 'https://ya.ru',
            'yandex': 'https://ya.ru',
            'браузер': 'https://ya.ru',
            'youtube': 'https://youtube.com',
            'ютуб': 'https://youtube.com',
            'вк': 'https://vk.com',
            'vk': 'https://vk.com',
            'гугл': 'https://google.com',
            'google': 'https://google.com',
        }

        url = urls.get(target, f'https://{target}.com')
        success = await browser.open_url(url)

        if success:
            return f"🌐 Открываю {target}..."
        return f"❌ Не удалось открыть {target}"

    async def _handle_browser_launch_or_focus(self, params, browser, wm, rs, user_id, tts_engine=None):
        """
        Handler for 'launch or focus Yandex Browser' command.

        If the browser is already running → activates its window.
        If not running → starts a new instance.
        """
        result = await browser.launch_or_focus()

        if result['success']:
            action_emoji = {
                'focused': '🪟',
                'launched': '🚀',
            }.get(result['action'], '✅')
            return f"{action_emoji} {result['message']}"

        return f"❌ {result['message']}"
    
    async def _handle_browser_close_tab(self, params, browser, wm, rs, user_id, tts_engine=None):
        tab_name = params.get('target', '')
        success = await browser.close_tab_by_name(tab_name)
        
        if success:
            return f"🗑️ Закрыла вкладку с {tab_name}"
        return f"❌ Не нашла вкладку с {tab_name}"
    
    async def _handle_browser_switch_tab(self, params, browser, wm, rs, user_id, tts_engine=None):
        tab_name = params.get('target', '')
        success = await browser.switch_to_tab(tab_name)
        
        if success:
            return f"🔄 Переключилась на вкладку {tab_name}"
        return f"❌ Не нашла вкладку {tab_name}"
    
    async def _handle_browser_read_news(self, params, browser, wm, rs, user_id, tts_engine=None):
        headlines = await browser.get_headlines()
        
        if headlines:
            response = "📰 <b>Последние новости:</b>\n\n"
            for i, headline in enumerate(headlines[:5], 1):
                response += f"{i}. {headline}\n"
            return response
        return "❌ Не удалось получить новости"
    
    async def _handle_browser_save_article(self, params, browser, wm, rs, user_id, tts_engine=None):
        success = await browser.save_current_page()
        
        if success:
            return "💾 Статья сохранена в закладки!"
        return "❌ Не удалось сохранить статью"
    
    # ============== Window Handlers ==============
    
    async def _handle_window_switch(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.switch_to_window(window_name)
        
        if success:
            return f"🪟 Переключилась на окно: {window_name}"
        return f"❌ Не нашла окно: {window_name}"
    
    async def _handle_window_minimize(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.minimize_window(window_name)
        
        if success:
            return f"⬇️ Свернула окно: {window_name}"
        return f"❌ Не удалось свернуть окно: {window_name}"
    
    async def _handle_window_maximize(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.maximize_window(window_name)
        
        if success:
            return f"⬆️ Развернула окно: {window_name}"
        return f"❌ Не удалось развернуть окно: {window_name}"
    
    async def _handle_window_snap_left(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.snap_window(window_name, 'left')
        
        if success:
            return f"⬅️ Окно {window_name} слева"
        return f"❌ Не удалось расположить окно"
    
    async def _handle_window_snap_right(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.snap_window(window_name, 'right')
        
        if success:
            return f"➡️ Окно {window_name} справа"
        return f"❌ Не удалось расположить окно"
    
    async def _handle_window_fullscreen(self, params, browser, wm, rs, user_id, tts_engine=None):
        window_name = params.get('window_name', params.get('target', ''))
        success = wm.snap_window(window_name, 'fullscreen')
        
        if success:
            return f"🖥️ Окно {window_name} на весь экран"
        return f"❌ Не удалось развернуть окно"
    
    # ============== Reminder Handlers ==============
    
    async def _handle_reminder_set(self, params, browser, wm, rs, user_id, tts_engine=None):

        time_value = params.get('time_value', 0)
        time_unit = params.get('time_unit', 'minutes')
        message = params.get('message', 'Напоминание')
        
        # Convert to minutes
        if 'hour' in time_unit or 'час' in time_unit:
            time_value *= 60
        elif 'second' in time_unit or 'секунд' in time_unit:
            time_value = max(1, time_value // 60)
        reminder_id = rs.add_reminder(user_id, message, minutes=int(time_value))
        return f"⏰ Напоминание установлено через {time_value} минут: {message}"
    
    async def _handle_timer(self, params, browser, wm, rs, user_id, tts_engine=None):
        
        time_value = params.get('time_value', 5)
        time_unit = params.get('time_unit', 'minutes')
        
        if 'hour' in time_unit or 'час' in time_unit:
            time_value *= 60
        elif 'second' in time_unit or 'секунд' in time_unit:
            time_value = max(1, time_value // 60)
        reminder_id = rs.add_timer(user_id, time_value)
        return f"⏱️ Таймер на {time_value} минут установлен!"
    
    async def _handle_alarm(self, params, browser, wm, rs, user_id, tts_engine=None):
        
        hour = params.get('hour', 7)
        minute = params.get('minute', 0)
        reminder_id = rs.add_alarm(user_id, hour, minute)
        return f"🕐 Будильник установлен на {hour:02d}:{minute:02d}!"
    
    async def _handle_reminder_list(self, params, browser, wm, rs, user_id, tts_engine=None):
        reminders = rs.get_user_reminders(user_id)
        
        if not reminders:
            return "📭 У вас нет активных напоминаний"
        
        response = "<b>📝 Ваши напоминания:</b>\n\n"
        for r in reminders:
            response += f"ID: <code>{r['id']}</code> - {r['message']} ({r['time']})\n"
        
        return response
    
    async def _handle_reminder_cancel(self, params, browser, wm, rs, user_id, tts_engine=None):
        
        reminder_id = params.get('time_value', 0)
        success = rs.cancel_reminder(reminder_id)
        
        if success:
            return f"✅ Напоминание {reminder_id} отменено"
        return f"❌ Не удалось отменить напоминание {reminder_id}"
    
    # ============== System Handlers ==============
    
    async def _handle_system_status(self, params, browser, wm, rs, user_id, tts_engine=None):
        import psutil
        
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory()
        
        return (
            f"📊 <b>Статус системы:</b>\n"
            f"🖥️ CPU: {cpu}%\n"
            f"💾 RAM: {memory.percent}%\n"
            f"✨ Всё работает отлично!"
        )
    
    async def _handle_system_volume(self, params, browser, wm, rs, user_id, tts_engine=None):
        
        volume_cmd = str(params.get('volume_level', '50'))
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            
            if volume_cmd.isdigit():
                vol = int(volume_cmd) / 100
                volume.SetMasterVolumeLevelScalar(vol, None)
                return f"🔊 Громкость установлена на {volume_cmd}%"
            elif volume_cmd in ['вкл', 'on']:
                volume.SetMute(0, None)
                return "🔊 Звук включён"
            elif volume_cmd in ['выкл', 'off']:
                volume.SetMute(1, None)
                return "🔇 Звук выключен"
            elif volume_cmd in ['больше', 'громче']:
                current = volume.GetMasterVolumeLevelScalar()
                volume.SetMasterVolumeLevelScalar(min(1.0, current + 0.1), None)
                return "🔊 Громкость увеличена"
            elif volume_cmd in ['меньше', 'тише']:
                current = volume.GetMasterVolumeLevelScalar()
                volume.SetMasterVolumeLevelScalar(max(0.0, current - 0.1), None)
                return "🔉 Громкость уменьшена"
            
        except Exception as e:
            logger.error(f"Volume control error: {e}")
            return f"❌ Ошибка управления громкостью: {e}"
     
    async def _handle_monitor_off(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for turning off monitor display without sleep"""
        from utils.monitor_manager import turn_off_monitor, is_windows_system
        
        if not is_windows_system():
            return "❌ Эта команда поддерживается только на Windows", 'error'
        
        success, message = turn_off_monitor()
        return message, 'command_executed'
    
    async def _handle_system_shutdown(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for system shutdown via shutdown.exe"""
        import sys
        
        if sys.platform != 'win32':
            return "❌ Команда выключения поддерживается только на Windows"
        
        try:
            proc = await asyncio.create_subprocess_exec(
                'shutdown.exe', '/s', '/t', '0',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            if proc.returncode != 0:
                raise Exception(f"Process returned {proc.returncode}")
            return "🔌 Компьютер будет выключен..."

        except Exception as e:
            logger.error(f"Unexpected shutdown error: {e}")
            return f"❌ Не удалось выключить компьютер: {e}"
    
    async def _handle_system_restart(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for system restart via shutdown.exe"""
        import sys
        
        if sys.platform != 'win32':
            return "❌ Команда перезагрузки поддерживается только на Windows"
        
        try:
            proc = await asyncio.create_subprocess_exec(
                'shutdown.exe', '/r', '/t', '0',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            if proc.returncode != 0:
                raise Exception(f"Process returned {proc.returncode}")
            return "🔄 Компьютер будет перезагружен..."

        except Exception as e:
            logger.error(f"Unexpected restart error: {e}")
            return f"❌ Не удалось перезагрузить компьютер: {e}"
    
    async def _handle_system_hibernate(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for system hibernate via shutdown.exe"""
        import sys
        
        if sys.platform != 'win32':
            return "❌ Гибернация поддерживается только на Windows"
        
        try:
            proc = await asyncio.create_subprocess_exec(
                'shutdown.exe', '/h',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            if proc.returncode != 0:
                raise Exception(f"Process returned {proc.returncode}")
            return "💤 Компьютер перейдёт в гибернацию..."

        except Exception as e:
            logger.error(f"Unexpected hibernate error: {e}")
            return f"❌ Не удалось перевести в гибернацию: {e}"
    
    async def _handle_system_sleep(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for system sleep via rundll32"""
        import sys
        
        if sys.platform != 'win32':
            return "❌ Спящий режим поддерживается только на Windows"
        
        try:
            proc = await asyncio.create_subprocess_exec(
                'rundll32.exe', 'powrprof.dll,SetSuspendState', '0', '1', '0',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            if proc.returncode != 0:
                raise Exception(f"Process returned {proc.returncode}")
            return "😴 Компьютер перейдёт в спящий режим..."

        except Exception as e:
            logger.error(f"Unexpected sleep error: {e}")
            return f"❌ Не удалось перевести в спящий режим: {e}"
    
    async def _handle_system_lock(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for workstation lock via rundll32 user32.dll,LockWorkStation"""
        import sys
        
        if sys.platform != 'win32':
            return "❌ Блокировка рабочей станции поддерживается только на Windows"
        
        try:
            proc = await asyncio.create_subprocess_exec(
                'rundll32.exe', 'user32.dll,LockWorkStation',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            if proc.returncode != 0:
                raise Exception(f"Process returned {proc.returncode}")
            return "🔒 Компьютер заблокирован"

        except Exception as e:
            logger.error(f"Unexpected lock error: {e}")
            return f"❌ Не удалось заблокировать компьютер: {e}"
    
    async def _handle_screenshot(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for taking screenshot via pyautogui"""
        import pyautogui
        from datetime import datetime
        
        try:
            screenshot = pyautogui.screenshot()
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            filename = f'screenshot_{timestamp}.png'
            
            # Import SCREENSHOT_DIR from config
            from config import SCREENSHOT_DIR
            filepath = SCREENSHOT_DIR / filename
            
            # Save screenshot to the dedicated folder
            screenshot.save(filepath)
            
            return str(filepath), 'screenshot'
            
        except Exception as e:
            logger.error(f"Screenshot error: {e}")
            return f"❌ Ошибка скриншота: {e}", 'error'
    
    # ============== Assistant Control Handlers ==============
    
    async def _handle_assistant_deactivate(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for deactivating the assistant"""
        from core.assistant_controller import get_assistant_controller
        
        controller = get_assistant_controller()
        result = controller.deactivate()
        
        if result['success']:
            return f"😴 {result['message']}"
        return f"⚠️ {result['message']}"
    
    async def _handle_assistant_activate(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for activating the assistant"""
        from core.assistant_controller import get_assistant_controller
        
        controller = get_assistant_controller()
        
        # Если помощник деактивирован, требуем секретный код
        if controller.is_deactivated():
            return (
                f"🔒 Помощник деактивирован. "
                f"Для активации скажите секретный код: \"{controller._secret_code}\""
            )
        
        result = controller.activate()
        if result['success']:
            return f"✅ {result['message']}"
        return f"⚠️ {result['message']}"
    
    async def _handle_assistant_status(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for getting assistant status"""
        from core.assistant_controller import get_assistant_controller
        
        controller = get_assistant_controller()
        status = controller.get_status()
        
        state_emoji = {
            'active': '🟢',
            'deactivated': '🔴',
            'sleeping': '🟡'
        }.get(status['state'], '⚪')
        
        response = f"{state_emoji} <b>Статус помощника:</b>\n"
        response += f"Состояние: {status['state']}\n"
        
        if status['auto_shutdown_interval'] > 0:
            remaining = controller.get_remaining_auto_shutdown_time()
            if remaining is not None:
                minutes = remaining // 60
                seconds = remaining % 60
                if minutes > 0:
                    time_str = f"{minutes} мин {seconds} сек"
                else:
                    time_str = f"{seconds} сек"
                response += f"Автовыключение через: {time_str}\n"
        
        if status['secret_code_enabled']:
            response += f"Секретный код: \"{status['secret_code']}\"\n"
        
        return response
    
    async def _handle_assistant_auto_shutdown(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for setting auto-shutdown timer"""
        from core.assistant_controller import get_assistant_controller
        
        
        time_value = params.get('time_value', 10)
        time_unit = params.get('time_unit', 'minutes')
        
        # Конвертируем в секунды
        if 'hour' in time_unit:
            seconds = time_value * 3600
        elif 'second' in time_unit:
            seconds = time_value
        else:  # minutes
            seconds = time_value * 60
        controller = get_assistant_controller()
        controller.set_auto_shutdown_interval(seconds)
        
        # Деактивируем помощника с новым таймером
        result = controller.deactivate(auto_shutdown_seconds=seconds)
        
        if result['success']:
            if time_value >= 60:
                hours = time_value // 60
                minutes = time_value % 60
                if minutes > 0:
                    time_str = f"{hours} час {minutes} мин"
                else:
                    time_str = f"{hours} час"
            else:
                time_str = f"{time_value} {time_unit}"
            
            return f"⏰ Помощник будет деактивирован через {time_str}"
        
        return f"⚠️ {result['message']}"
    
    # ============== File Handlers ==============
       
    async def _handle_file_create(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for creating a text file on desktop"""
        from utils.desktop_file_manager import create_desktop_file, FileAction
        
        filename = params.get('filename', 'новый_файл')
        
        result = create_desktop_file(filename)
        
        if result['success']:
            return f"[OK] {result['message']}"
        return f"[ERR] {result['message']}"
    
    async def _handle_file_edit(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for editing a text file on desktop"""
        from utils.desktop_file_manager import edit_desktop_file
        
        filename = params.get('filename', '')
        
        if not filename:
            return "[ERR] Укажите имя файла для редактирования"
        
        result = edit_desktop_file(filename)
        
        if result['success']:
            return f"[OK] {result['message']}"
        return f"[ERR] {result['message']}"
    
    async def _handle_file_delete(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for deleting a text file from desktop"""
        from utils.desktop_file_manager import delete_desktop_file
        
        filename = params.get('filename', '')
        
        if not filename:
            return "[ERR] Укажите имя файла для удаления"
        
        result = delete_desktop_file(filename)
        
        if result['success']:
            return f"[OK] {result['message']}"
        return f"[ERR] {result['message']}"
    
    async def _handle_file_write(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for writing text to a file on desktop"""
        from utils.desktop_file_manager import manage_desktop_file, FileAction
        
        
        filename = params.get('filename', '')
        content = params.get('content', '')
        if not filename:
            return "[ERR] Укажите имя файла"
        
        if not content:
            return "[ERR] Укажите текст для записи"
        
        # Создаём файл с содержимым сразу
        result = manage_desktop_file(filename, content, FileAction.CREATE)
        
        if result['success']:
            return f"[OK] Текст записан в файл: {filename}.txt"
        return f"[ERR] {result['message']}"
    
    # ============== TTS Control Handlers ==============
    
    async def _handle_tts_switch(self, params, browser, wm, rs, user_id, tts_engine=None):
        """Handler for switching TTS engine"""
        # Use provided tts_engine or get global instance
        if tts_engine is None:
            from tts.tts_engine import get_tts_engine
            tts_engine = get_tts_engine()
        
        # Switch engine
        new_engine = tts_engine.switch_engine()
        
        engine_names = {
            'edge': 'Edge TTS (онлайн)',
            'silero': 'Silero TTS (офлайн)'
        }
        
        return f"🔄 Движок TTS переключён на: {engine_names.get(new_engine, new_engine)}"

    # ============== Info Handlers ==============

    async def _handle_weather(self, params, browser, wm, rs, user_id, tts_engine=None):
        city = params.get('city', 'Москва')
        return await info_services.get_weather(city=city)

    async def _handle_exchange_rates(self, params, browser, wm, rs, user_id, tts_engine=None):
        return await info_services.get_exchange_rates()

    async def _handle_crypto_prices(self, params, browser, wm, rs, user_id, tts_engine=None):
        return await info_services.get_crypto_prices()
