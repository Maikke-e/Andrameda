import re
import json

with open('core/command_router.py', 'r', encoding='utf-8') as f:
    text = f.read()

# We will read the tools schema from the file we just created.
with open('tools_schema.py', 'r', encoding='utf-8') as f:
    schema_code = f.read()

tools_json = ""
import ast
for line in schema_code.split('\n'):
    if line.startswith('tools = '):
        break

# Let's just hardcode the tools into the Python file to make it self-contained
tools_str = """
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
"""

new_route = """    async def route(self, text: str, context: List[Dict], user_id: int,
                    reminder_system=None, tts_engine=None, context_manager=None) -> Tuple[str, str]:
        \"\"\"
        Route command to appropriate handler using LLM function calling
        Returns: (response_text, action_type)
        \"\"\"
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
        if not messages[-1]["content"] == text:
             messages.append({"role": "user", "content": text})

        try:
            response = await self.groq.chat.completions.create(
                model=GROQ_MODEL,
                messages=messages,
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
            logger.error(f"Routing/LLM error: {e}", exc_info=True)
            # Fallback to general conversation if tool calling fails
            return await self._handle_conversation(text, context, user_id, reminder_system, context_manager)
"""

start_route = text.find('    async def route(')
start_handle_conv = text.find('    async def _handle_conversation(')

# Replace the block from route to handle_conversation (which includes _parse_command)
new_text = text[:start_route] + tools_str + new_route + "\n" + text[start_handle_conv:]

with open('core/command_router.py', 'w', encoding='utf-8') as f:
    f.write(new_text)
