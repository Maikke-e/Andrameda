# ============================================
# Edge TTS Engine - Microsoft Edge TTS
# ============================================

import asyncio
import logging
import os
import tempfile
import wave
from typing import Optional

import edge_tts

from config import TTS_EDGE_VOICE

logger = logging.getLogger(__name__)


class EdgeTTSEngine:
    """
    Microsoft Edge TTS engine for high-quality speech synthesis.
    
    Features:
    - Online TTS via Microsoft Edge
    - Russian neural voices
    - No local model required
    - Automatic fallback to Silero when offline
    """
    
    def __init__(self):
        self.voice = TTS_EDGE_VOICE
        self._available = True
        
        logger.info(f"Edge TTS Engine initialized (voice={self.voice})")
    
    async def speak(self, text: str, user_id: int = 0, 
                   emotion: str = 'neutral') -> Optional[str]:
        """
        Generate speech from text using Edge TTS.
        
        Returns path to audio file
        """
        if not self._available:
            return None
            
        try:
            # Create communicate instance
            communicate = edge_tts.Communicate(
                text, 
                self.voice,
                rate=self._get_rate(emotion),
                volume=self._get_volume(emotion)
            )
            
            # Save to temp file
            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as f:
                output_path = f.name
            
            # Generate and save audio
            await communicate.save(output_path)
            
            # Ensure WAV format for PyAudio compatibility
            wav_path = self._ensure_wav_format(output_path)
            if wav_path is None:
                return None
            
            logger.debug(f"Edge TTS generated: {text[:30]}...")
            return wav_path
            
        except Exception as e:
            logger.error(f"Edge TTS error: {e}")
            self._available = False
            return None
    
    def _ensure_wav_format(self, filepath: str) -> Optional[str]:
        """Ensure file is in WAV format for PyAudio compatibility"""
        try:
            with wave.open(filepath, 'rb') as wf:
                wf.close()
                return filepath
        except wave.Error:
            pass
        
        # Try to convert using torchaudio
        try:
            import torchaudio
            waveform, sample_rate = torchaudio.load(filepath)
            wav_path = filepath + '.wav'
            if os.path.exists(wav_path):
                os.unlink(wav_path)
            torchaudio.save(wav_path, waveform, sample_rate, encoding='PCM_S', bits_per_sample=16)
            try:
                os.unlink(filepath)
            except Exception:
                pass
            return wav_path
        except Exception as e:
            logger.warning(f"Failed to convert Edge TTS output to WAV: {e}")
            return None
    
    def _get_rate(self, emotion: str) -> str:
        """Get speech rate based on emotion"""
        rates = {
            'happy': '+10%',
            'sad': '-10%',
            'excited': '+20%',
            'calm': '-5%',
            'neutral': '+0%'
        }
        return rates.get(emotion, '+0%')
    
    def _get_volume(self, emotion: str) -> str:
        """Get volume based on emotion"""
        volumes = {
            'happy': '+10%',
            'sad': '-10%',
            'excited': '+20%',
            'calm': '-5%',
            'neutral': '+0%'
        }
        return volumes.get(emotion, '+0%')
    
    def is_available(self) -> bool:
        """Check if Edge TTS is available (has internet connection)"""
        return self._available
    
    def set_voice(self, voice: str):
        """Set voice for TTS"""
        self.voice = voice
        logger.info(f"Edge TTS voice set to: {voice}")
    
    def get_available_voices(self) -> list:
        """Get list of available Russian voices"""
        return [
            'ru-RU-DmitryNeural',  # Male voice
            'ru-RU-SvetlanaNeural',  # Female voice
            'ru-RU-AnnaNeural',  # Female voice
            'ru-RU-BorisNeural',  # Male voice
        ]