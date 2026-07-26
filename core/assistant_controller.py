# ============================================
# Assistant Controller - Manages assistant state
# ============================================
#
# Управляет состоянием помощника: активен/деактивирован.
# Поддерживает:
# - Ручное выключение командой "Выключи помощника"
# - Автоматическое выключение по таймеру
# - Повторное включение по секретному коду/фразе
# - Фоновую работу без ручного вмешательства
# ============================================

import asyncio
import logging
import asyncio
import time
from enum import Enum
from typing import Optional, Callable, Dict, Any
from datetime import datetime, timedelta

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from config import VA_NAME, ASSISTANT_AUTO_SHUTDOWN_INTERVAL, ASSISTANT_SECRET_CODE, ASSISTANT_SECRET_PHRASE, ASSISTANT_SECRET_CODE_ENABLED

logger = logging.getLogger(__name__)


class AssistantState(Enum):
    """Состояния помощника"""
    ACTIVE = "active"           # Полностью активен
    DEACTIVATED = "deactivated" # Деактивирован (голосовое распознавание отключено)
    SLEEPING = "sleeping"       # Спящий режим (только секретный код работает)


class AssistantController:
    """
    Контроллер состояния помощника.
    
    Управляет:
    - Деактивацией/активацией функционала
    - Таймером автоматического выключения
    - Секретным кодом/фразой для включения
    - Уведомлениями о смене состояния
    """
    
    # Секретный код по умолчанию (можно изменить через config)
    DEFAULT_SECRET_CODE = "андромеда разбудись"
    DEFAULT_SECRET_PHRASE = "включись"
    
    def __init__(self):
        self.state = AssistantState.ACTIVE
        
        # Таймер автоматического выключения
        self._auto_shutdown_task: Optional[asyncio.Task] = None
        try:
            self._main_loop = asyncio.get_running_loop()
        except RuntimeError:
            self._main_loop = None
        self._shutdown_time: Optional[float] = None
        self._auto_shutdown_interval: int = ASSISTANT_AUTO_SHUTDOWN_INTERVAL
        self._auto_shutdown_enabled: bool = False
        
        # Секретный код/фраза
        self._secret_code: str = ASSISTANT_SECRET_CODE
        self._secret_phrase: str = ASSISTANT_SECRET_PHRASE
        self._secret_code_enabled: bool = ASSISTANT_SECRET_CODE_ENABLED
        
        # Callbacks для уведомления компонентов
        self._on_state_change_callbacks: list = []
        self._on_activation_callbacks: list = []
        
        # Флаг для предотвращения повторной активации
        self._activation_in_progress: bool = False
        
        logger.info(
            f"AssistantController initialized "
            f"(state={self.state.value}, "
            f"auto_shutdown={self._auto_shutdown_interval}s, "
            f"secret_code='{self._secret_code}')"
        )
    
    # ============== Основные методы управления состоянием ==============
    
    def deactivate(self, auto_shutdown_seconds: Optional[int] = None) -> Dict[str, Any]:
        """
        Деактивировать помощника.
        
        Args:
            auto_shutdown_seconds: Время до автоматического выключения в секундах.
                                   Если None - используется текущее значение.
                                   Если 0 - автоматическое выключение отключено.
        
        Returns:
            Dict с результатом операции
        """
        if self.state == AssistantState.DEACTIVATED:
            return {
                'success': False,
                'message': 'Помощник уже деактивирован',
                'state': self.state.value
            }
            
        # Устанавливаем интервал автоматического выключения
        if auto_shutdown_seconds is not None:
            self._auto_shutdown_interval = max(0, auto_shutdown_seconds)
            
        # Меняем состояние
        self.state = AssistantState.DEACTIVATED
            
        # Запускаем таймер автоматического выключения
        if self._auto_shutdown_interval > 0:
            self._start_auto_shutdown_timer()
            
        # Уведомляем подписчиков
        self._notify_state_change()
            
        logger.info(
            f"Assistant deactivated "
            f"(auto_shutdown in {self._auto_shutdown_interval}s)"
        )
            
        return {
            'success': True,
            'message': self._get_deactivation_message(),
            'state': self.state.value,
            'auto_shutdown_seconds': self._auto_shutdown_interval
        }
    
    def activate(self, secret_code: Optional[str] = None) -> Dict[str, Any]:
        """
        Активировать помощника.
        
        Args:
            secret_code: Секретный код/фраза для активации.
                        Если None - активация без проверки кода.
        
        Returns:
            Dict с результатом операции
        """
        if self.state == AssistantState.ACTIVE:
            return {
                'success': False,
                'message': 'Помощник уже активен',
                'state': self.state.value
            }

        # Проверяем секретный код если он требуется
        if self._secret_code_enabled and secret_code is not None:
            if not self._verify_secret_code(secret_code):
                logger.warning(f"Invalid secret code attempt: '{secret_code}'")
                return {
                    'success': False,
                    'message': 'Неверный секретный код',
                    'state': self.state.value,
                    'requires_secret': True
                }
            
        # Отменяем таймер автоматического выключения
        self._cancel_auto_shutdown_timer()
            
        # Меняем состояние
        self.state = AssistantState.ACTIVE
            
        # Уведомляем подписчиков
        self._notify_state_change()
        self._notify_activation()
            
        logger.info("Assistant activated")
            
        return {
            'success': True,
            'message': 'Помощник активирован! Чем могу помочь?',
            'state': self.state.value
        }
    
    def is_active(self) -> bool:
        """Проверить, активен ли помощник"""
        return self.state == AssistantState.ACTIVE
    
    def is_deactivated(self) -> bool:
        """Проверить, деактивирован ли помощник"""
        return self.state == AssistantState.DEACTIVATED
    
    def get_state(self) -> str:
        """Получить текущее состояние"""
        return self.state.value
    
    # ============== Таймер автоматического выключения ==============
    
    def _start_auto_shutdown_timer(self):
        """Запустить таймер автоматического выключения"""
        self._cancel_auto_shutdown_timer()
        
        if self._auto_shutdown_interval <= 0:
            return

        loop = self._main_loop or asyncio.get_event_loop()
        self._auto_shutdown_task = loop.create_task(self._auto_shutdown_coro())
        self._shutdown_time = loop.time() + self._auto_shutdown_interval
        
        logger.info(
            f"Auto-shutdown timer started "
            f"(will deactivate in {self._auto_shutdown_interval}s)"
        )

    async def _auto_shutdown_coro(self):
        """Корутина таймера автоматического выключения"""
        try:
            await asyncio.sleep(self._auto_shutdown_interval)
            self._on_auto_shutdown()
        except asyncio.CancelledError:
            pass
    
    def _cancel_auto_shutdown_timer(self):
        """Отменить таймер автоматического выключения"""
        if self._auto_shutdown_task:
            self._auto_shutdown_task.cancel()
            self._auto_shutdown_task = None
            self._shutdown_time = None
            logger.debug("Auto-shutdown timer cancelled")
    
    def _on_auto_shutdown(self):
        """Обработчик автоматического выключения по таймеру"""
        if self.state == AssistantState.DEACTIVATED:
            # Уже деактивирован - просто уведомляем
            logger.info("Auto-shutdown triggered (already deactivated)")
            self._notify_state_change()
    
    def set_auto_shutdown_interval(self, seconds: int):
        """Установить интервал автоматического выключения"""
        self._auto_shutdown_interval = max(0, seconds)
        if self.state == AssistantState.DEACTIVATED and self._auto_shutdown_interval > 0:
            self._start_auto_shutdown_timer()
        logger.info(f"Auto-shutdown interval set to {self._auto_shutdown_interval}s")
    
    def get_auto_shutdown_interval(self) -> int:
        """Получить текущий интервал автоматического выключения"""
        return self._auto_shutdown_interval
    
    def get_remaining_auto_shutdown_time(self) -> Optional[int]:
        """Получить оставшееся время до автоматического выключения (в секундах)"""
        if self._auto_shutdown_task and self.state == AssistantState.DEACTIVATED and self._shutdown_time:
            loop = self._main_loop or asyncio.get_event_loop()
            remaining = int(self._shutdown_time - loop.time())
            return max(0, remaining)
        return None
    
    # ============== Секретный код/фраза ==============
    
    def set_secret_code(self, code: str):
        """Установить секретный код/фразу для активации"""
        self._secret_code = code.lower().strip()
        logger.info(f"Secret code updated: '{self._secret_code}'")
    
    def set_secret_phrase(self, phrase: str):
        """Установить секретную фразу для активации"""
        self._secret_phrase = phrase.lower().strip()
        logger.info(f"Secret phrase updated: '{self._secret_phrase}'")
    
    def enable_secret_code(self, enabled: bool):
        """Включить/выключить проверку секретного кода"""
        self._secret_code_enabled = enabled
        logger.info(f"Secret code check {'enabled' if enabled else 'disabled'}")
    
    def _verify_secret_code(self, code: str) -> bool:
        """Проверить секретный код"""
        code_lower = code.lower().strip()
        return (
            code_lower == self._secret_code or
            code_lower == self._secret_phrase or
            self._secret_code in code_lower or
            self._secret_phrase in code_lower
        )
    
    def check_secret_activation(self, text: str) -> bool:
        """
        Проверить, содержит ли текст секретный код для активации.
        Вызывается из voice listener даже когда помощник деактивирован.
        """
        if not self._secret_code_enabled:
            return False
        
        text_lower = text.lower().strip()
        return (
            self._secret_code in text_lower or
            self._secret_phrase in text_lower
        )
    
    # ============== Callbacks ==============
    
    def on_state_change(self, callback: Callable[[str], None]):
        """Зарегистрировать callback для уведомления об изменении состояния"""
        self._on_state_change_callbacks.append(callback)
    
    def on_activation(self, callback: Callable[[], None]):
        """Зарегистрировать callback для уведомления об активации"""
        self._on_activation_callbacks.append(callback)
    
    def _notify_state_change(self):
        """Уведомить всех подписчиков об изменении состояния"""
        state = self.state.value
        for callback in self._on_state_change_callbacks:
            try:
                callback(state)
            except Exception as e:
                logger.error(f"State change callback error: {e}")
    
    def _notify_activation(self):
        """Уведомить всех подписчиков об активации"""
        for callback in self._on_activation_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Activation callback error: {e}")
    
    # ============== Вспомогательные методы ==============
    
    def _get_deactivation_message(self) -> str:
        """Сформировать сообщение о деактивации"""
        if self._auto_shutdown_interval > 0:
            minutes = self._auto_shutdown_interval // 60
            seconds = self._auto_shutdown_interval % 60
            if minutes > 0:
                time_str = f"через {minutes} минут"
                if seconds > 0:
                    time_str += f" и {seconds} секунд"
            else:
                time_str = f"через {seconds} секунд"
            
            return (
                f"😴 Помощник деактивирован. "
                f"Голосовое распознавание отключено. "
                f"Автоматическое выключение {time_str}. "
                f"Для включения скажите: \"{self._secret_code}\""
            )
        else:
            return (
                f"😴 Помощник деактивирован. "
                f"Голосовое распознавание отключено. "
                f"Для включения скажите: \"{self._secret_code}\""
            )
    
    def get_status(self) -> Dict[str, Any]:
        """Получить полный статус помощника"""
        return {
            'state': self.state.value,
            'is_active': self.is_active(),
            'is_deactivated': self.is_deactivated(),
            'auto_shutdown_interval': self._auto_shutdown_interval,
            'auto_shutdown_enabled': self._auto_shutdown_enabled,
            'secret_code_enabled': self._secret_code_enabled,
            'secret_code': self._secret_code if self._secret_code_enabled else None,
            'secret_phrase': self._secret_phrase if self._secret_code_enabled else None,
        }
    
    def cleanup(self):
        """Очистка ресурсов"""
        self._cancel_auto_shutdown_timer()
        self._on_state_change_callbacks.clear()
        self._on_activation_callbacks.clear()
        logger.info("AssistantController cleaned up")


# Глобальный экземпляр контроллера
_assistant_controller: Optional[AssistantController] = None


def get_assistant_controller() -> AssistantController:
    """Получить глобальный экземпляр контроллера помощника"""
    global _assistant_controller
    if _assistant_controller is None:
        _assistant_controller = AssistantController()
    return _assistant_controller
