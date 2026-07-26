# ============================================
# Andromeda Configuration
# ============================================

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv('dev.env')

# --- Base Paths ---
BASE_DIR = Path(__file__).parent
CACHE_DIR = BASE_DIR / 'cache'
DATA_DIR = BASE_DIR / 'data'
LOGS_DIR = BASE_DIR / 'logs'

# --- Screenshot Settings ---
SCREENSHOT_DIR = Path(os.getenv('SCREENSHOT_DIR', r'C:\Users\Andra\Pictures\Andra_Screenshots'))

# Create directories
for dir_path in [CACHE_DIR, DATA_DIR, LOGS_DIR, SCREENSHOT_DIR]:
    dir_path.mkdir(exist_ok=True)

# --- Assistant Info ---
VA_NAME = 'Андромеда'
VA_VER = "3.0"
VA_ALIAS = ('андра', 'андрамеда', 'андрамедка')

# --- Trigger Words ---
VA_TBR = (
    'скажи', 'покажи', 'ответь', 'произнеси', 
    'расскажи', 'сколько', 'слушай', 'сделай',
    'открой', 'закрой', 'включи', 'выключи',
    'переключи', 'перемести', 'сверни', 'разверни'
)

# --- Telegram Settings ---
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_WHITE_LIST = set()

# Parse white list
_white_list_raw = os.getenv('TELEGRAM_WHITE_LIST', '')
if _white_list_raw:
    TELEGRAM_WHITE_LIST = set(item.strip() for item in _white_list_raw.split(',') if item.strip())

# --- API Keys ---
PICOVOICE_TOKEN = os.getenv('PICOVOICE_TOKEN', '')
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434/v1')

# --- Vosk ---
VOSK_MODEL_PATH = os.getenv('VOSK_MODEL_PATH', 'model_small')

# --- TTS Settings ---
TTS_CACHE_ENABLED = os.getenv('TTS_CACHE_ENABLED', 'true').lower() == 'true'
TTS_CACHE_DIR = Path(os.getenv('TTS_CACHE_DIR', 'cache/tts'))
TTS_STREAMING_ENABLED = os.getenv('TTS_STREAMING_ENABLED', 'true').lower() == 'true'
TTS_STREAMING_CHUNK_SIZE = 1024

# --- TTS Engine Settings ---
TTS_PRIMARY_ENGINE = os.getenv('TTS_PRIMARY_ENGINE', 'edge')  # 'edge' or 'silero'
TTS_FALLBACK_ENGINE = os.getenv('TTS_FALLBACK_ENGINE', 'silero')
TTS_EDGE_VOICE = os.getenv('TTS_EDGE_VOICE', 'ru-RU-DmitryNeural')  # or 'ru-RU-SvetlanaNeural'
TTS_SILERO_SPEAKER = os.getenv('TTS_SILERO_SPEAKER', 'xenia')
TTS_AUTO_FALLBACK = os.getenv('TTS_AUTO_FALLBACK', 'true').lower() == 'true'

# --- Context Settings ---
CONTEXT_MAX_COMMANDS = int(os.getenv('CONTEXT_MAX_COMMANDS', '10'))
CONTEXT_TTL = int(os.getenv('CONTEXT_TTL', '30'))  # minutes

# --- Memory Management Settings ---
CACHE_TTL_MINUTES = int(os.getenv('CACHE_TTL_MINUTES', '10'))  # minutes for hot cache
PERMANENT_MEMORY_DB = DATA_DIR / 'permanent_memory.json'
CACHE_MEMORY_DB = DATA_DIR / 'cache_memory.json'
LEARNING_ENABLED = os.getenv('LEARNING_ENABLED', 'true').lower() == 'true'

# --- Browser Settings ---
BROWSER_TYPE = os.getenv('BROWSER_TYPE', 'yandex')
BROWSER_DEBUG_PORT = int(os.getenv('BROWSER_DEBUG_PORT', '9222'))
YANDEX_BROWSER_PATH = os.getenv('YANDEX_BROWSER_PATH', r'C:\Program Files\Yandex\YandexBrowser\Application\browser.exe')
YANDEX_BROWSER_LNK_PATH = os.getenv('YANDEX_BROWSER_LNK_PATH', r'C:\Andromeda\bin\Яндекс Браузер с Алисой AI.lnk')

# --- Local Voice Settings ---
LOCAL_VOICE_ENABLED = os.getenv('LOCAL_VOICE_ENABLED', 'true').lower() == 'true'
LOCAL_VOICE_DEVICE_INDEX = int(os.getenv('LOCAL_VOICE_DEVICE_INDEX', '-1'))  # -1 = default mic
WAKE_WORD_SENSITIVITY = float(os.getenv('WAKE_WORD_SENSITIVITY', '0.5'))
SILENCE_THRESHOLD = int(os.getenv('SILENCE_THRESHOLD', '500'))  # RMS threshold
SILENCE_DURATION = float(os.getenv('SILENCE_DURATION', '1.5'))  # seconds of silence = end of phrase
ACTIVATION_SOUND = os.getenv('ACTIVATION_SOUND', 'true').lower() == 'true'
MIC_SAMPLE_RATE = int(os.getenv('MIC_SAMPLE_RATE', '16000'))
MIC_CHUNK_SIZE = int(os.getenv('MIC_CHUNK_SIZE', '4000'))

# --- Window Management ---
WINDOW_SNAP_DELAY = 0.5

# --- Logging ---
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_FILE = LOGS_DIR / 'andromeda.log'

# --- Ollama Models ---
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama3')
OLLAMA_TEMPERATURE = 0.7
OLLAMA_MAX_TOKENS = 1024

# --- Timing Analysis ---
TIMING_LOG_FILE = DATA_DIR / 'timing_analysis.json'

# --- Assistant Control Settings ---
ASSISTANT_AUTO_SHUTDOWN_INTERVAL = int(os.getenv('ASSISTANT_AUTO_SHUTDOWN_INTERVAL', '600'))  # 10 minutes in seconds
ASSISTANT_SECRET_CODE = os.getenv('ASSISTANT_SECRET_CODE', 'андромеда разбудись')
ASSISTANT_SECRET_PHRASE = os.getenv('ASSISTANT_SECRET_PHRASE', 'включись')
ASSISTANT_SECRET_CODE_ENABLED = os.getenv('ASSISTANT_SECRET_CODE_ENABLED', 'true').lower() == 'true'
