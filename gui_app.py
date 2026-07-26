import sys
import asyncio
import logging
import psutil
from PyQt6.QtWidgets import QApplication
from qasync import QEventLoop
from PyQt6.QtCore import QTimer

# Configure logging
import io
stream_handler = logging.StreamHandler(
    stream=io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if hasattr(sys.stdout, 'buffer') else sys.stdout
)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', handlers=[stream_handler])
logger = logging.getLogger(__name__)

from gui.main_window import AndromedaMainWindow
from core.command_router import CommandRouter
from core.context_manager import ContextManager
from core.assistant_controller import get_assistant_controller
from reminders.reminder_system import ReminderSystem
from tts.tts_engine import get_tts_engine

class AndromedaGUIApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.loop = QEventLoop(self.app)
        asyncio.set_event_loop(self.loop)

        self.window = AndromedaMainWindow()

        # Initialize backend components
        self.router = CommandRouter()
        self.context_manager = ContextManager()
        self.reminder_system = ReminderSystem()
        self.tts_engine = get_tts_engine()
        self.user_id = 1  # Local user

        # Connections
        self.window.command_entered.connect(self.handle_command)

        # Resource monitor timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_resources)
        self.timer.start(2000) # Every 2 seconds

        logger.info("GUI App initialized")

    def handle_command(self, text):
        """Called when user presses Enter or clicks Play in the UI"""
        # Run the async routing logic in the qasync event loop
        asyncio.create_task(self.process_command(text))

    async def process_command(self, text):
        try:
            self.context_manager.add_command(self.user_id, text)
            context = self.context_manager.get_context(self.user_id)

            response, action_type = await self.router.route(
                text=text,
                context=context,
                user_id=self.user_id,
                reminder_system=self.reminder_system,
                tts_engine=self.tts_engine,
                context_manager=self.context_manager
            )

            self.context_manager.add_assistant_response(
                user_id=self.user_id,
                response=response,
                action_type=action_type
            )

            self.window.set_response(response)

            # Optional: Speak response
            # await self.tts_engine.speak(response, user_id=self.user_id)

        except Exception as e:
            logger.error(f"Error processing command: {e}", exc_info=True)
            self.window.set_response(f"Ошибка: {e}")

    def update_resources(self):
        try:
            cpu = psutil.cpu_percent()
            mem = psutil.virtual_memory()
            ram_mb = int((mem.total - mem.available) / (1024 * 1024))
            self.window.update_resources(ram_mb, cpu)

            # Update assistant state
            ac = get_assistant_controller()
            if ac.is_active():
                self.window.update_mic_status("Готов (Активен)")
            else:
                self.window.update_mic_status("Спит (Секретный код)")
        except Exception as e:
            pass

    def run(self):
        self.window.show()
        with self.loop:
            self.loop.run_forever()

if __name__ == '__main__':
    gui = AndromedaGUIApp()
    gui.run()
