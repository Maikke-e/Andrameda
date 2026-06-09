# ============================================
# Context Manager - Multi-modal Context System
# ============================================

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict
import threading

from config import CONTEXT_MAX_COMMANDS, CONTEXT_TTL, DATA_DIR, CACHE_TTL_MINUTES, LEARNING_ENABLED
from core.memory_manager import MemoryManager

logger = logging.getLogger(__name__)


@dataclass
class ContextEntry:
    """Single context entry with role support"""
    role: str  # 'user' or 'assistant'
    content: str  # The actual message content
    timestamp: datetime
    emotion: str = "neutral"
    location: str = "home"
    action_type: str = ""
    success: bool = True
    
    def to_dict(self) -> Dict:
        return {
            'role': self.role,
            'content': self.content,
            'timestamp': self.timestamp.isoformat(),
            'emotion': self.emotion,
            'location': self.location,
            'action_type': self.action_type,
            'success': self.success
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ContextEntry':
        return cls(
            role=data.get('role', 'user'),
            content=data.get('content', ''),
            timestamp=datetime.fromisoformat(data['timestamp']),
            emotion=data.get('emotion', 'neutral'),
            location=data.get('location', 'home'),
            action_type=data.get('action_type', ''),
            success=data.get('success', True)
        )


@dataclass
class MultimodalContext:
    """Multi-modal context including time, location, previous actions"""
    time_of_day: str  # morning, afternoon, evening, night
    day_of_week: str
    previous_actions: List[str]
    current_app: str
    user_mood: str
    command_frequency: Dict[str, int]  # How often user uses certain commands
    
    def to_dict(self) -> Dict:
        return {
            'time_of_day': self.time_of_day,
            'day_of_week': self.day_of_week,
            'previous_actions': self.previous_actions,
            'current_app': self.current_app,
            'user_mood': self.user_mood,
            'command_frequency': self.command_frequency
        }


class ContextManager:
    """
    Advanced Context Manager with multi-modal context support
    
    Features:
    - Extended command history (configurable, default 10)
    - Time-based context (morning/evening commands)
    - Location awareness
    - Command frequency analysis
    - Context-dependent command interpretation
    - Hot cache and permanent memory integration
    - Dialog continuation support
    - Learning from permanent memory
    """
    
    def __init__(self):
        self.contexts: Dict[int, List[ContextEntry]] = defaultdict(list)
        self.multimodal_contexts: Dict[int, MultimodalContext] = {}
        self.lock = threading.Lock()
        self.max_commands = CONTEXT_MAX_COMMANDS
        self.ttl = CONTEXT_TTL
        
        # Memory manager for hot cache and permanent memory
        self.memory_manager = MemoryManager()
        
        # Command patterns for context-dependent interpretation
        self.context_patterns = {
            'morning': ['будильник', 'утро', 'проснулся', 'завтрак'],
            'evening': ['вечер', 'спать', 'ночь', 'завтра'],
            'work': ['работа', 'документ', 'встреча', 'звонок'],
            'entertainment': ['музыка', 'видео', 'youtube', 'игра', 'фильм']
        }
        
        # Patterns for detecting short responses
        self.short_response_patterns = {
            'affirmative': ['да', 'конечно', 'хочу', 'хочу подробнее', 'хочу ещё', 'продолжай', 
                           'давай', 'ок', 'окей', 'согласен', 'ага', 'угу', 'слушаю'],
            'negative': ['нет', 'не хочу', 'не надо', 'отмена', 'стоп', 'хватит', 'не нужно'],
            'more': ['подробнее', 'ещё', 'ещё подробнее', 'расскажи', 'давай', 'хочу знать']
        }
        
        logger.info(f"ContextManager initialized (max_commands={self.max_commands})")
    
    def add_command(self, user_id: int, command: str,
                    response: str = "", emotion: str = "neutral",
                    action_type: str = "", success: bool = True):
        """Add user command to context and hot cache"""
        with self.lock:
            entry = ContextEntry(
                role='user',
                content=command,
                timestamp=datetime.now(),
                emotion=emotion,
                action_type=action_type,
                success=success
            )
            
            self.contexts[user_id].append(entry)
            
            # Keep only last N entries
            if len(self.contexts[user_id]) > self.max_commands:
                self.contexts[user_id] = self.contexts[user_id][-self.max_commands:]
            
            # Update multimodal context
            self._update_multimodal_context(user_id, command)
            
            # Add to hot cache
            topic = self._extract_topic(command)
            self.add_to_memory(user_id, command, topic=topic)
            
            logger.debug(f"Added user command to context for user {user_id}: {command}")

    def add_assistant_response(self, user_id: int, response: str,
                                emotion: str = "neutral",
                                action_type: str = ""):
        """Add assistant response to context and hot cache"""
        with self.lock:
            entry = ContextEntry(
                role='assistant',
                content=response,
                timestamp=datetime.now(),
                emotion=emotion,
                action_type=action_type
            )
            
            self.contexts[user_id].append(entry)
            
            # Keep only last N entries
            if len(self.contexts[user_id]) > self.max_commands:
                self.contexts[user_id] = self.contexts[user_id][-self.max_commands:]
            
            # Add to hot cache
            topic = self._extract_topic(response)
            self.add_to_memory(user_id, "", response, topic=topic)
            
            logger.debug(f"Added assistant response to context for user {user_id}")
    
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

    def get_conversation_history(self, user_id: int,
                                  max_entries: int = None) -> List[Dict]:
        """
        Get conversation history in LLM-friendly format
        Returns list of {'role': 'user'|'assistant', 'content': str}
        """
        with self.lock:
            if user_id not in self.contexts:
                return []
            
            entries = self.contexts[user_id]
            
            if max_entries:
                entries = entries[-max_entries:]
            
            return [
                {'role': entry.role, 'content': entry.content}
                for entry in entries
            ]
    
    def _update_multimodal_context(self, user_id: int, command: str):
        """Update multimodal context for user"""
        now = datetime.now()
        
        # Determine time of day
        hour = now.hour
        if 5 <= hour < 12:
            time_of_day = 'morning'
        elif 12 <= hour < 17:
            time_of_day = 'afternoon'
        elif 17 <= hour < 22:
            time_of_day = 'evening'
        else:
            time_of_day = 'night'
        
        # Get previous actions (only user commands)
        previous_actions = []
        if user_id in self.contexts:
            previous_actions = [
                e.content for e in self.contexts[user_id]
                if e.role == 'user'
            ][-3:]
        
        # Update command frequency
        command_freq = defaultdict(int)
        if user_id in self.multimodal_contexts:
            command_freq = defaultdict(int,
                self.multimodal_contexts[user_id].command_frequency)
        
        # Categorize command
        command_category = self._categorize_command(command)
        if command_category:
            command_freq[command_category] += 1
        
        self.multimodal_contexts[user_id] = MultimodalContext(
            time_of_day=time_of_day,
            day_of_week=now.strftime('%A'),
            previous_actions=previous_actions,
            current_app=self._get_current_app(),
            user_mood=self._infer_user_mood(user_id),
            command_frequency=dict(command_freq)
        )
    
    def _categorize_command(self, command: str) -> Optional[str]:
        """Categorize command by type"""
        command_lower = command.lower()
        
        for category, patterns in self.context_patterns.items():
            for pattern in patterns:
                if pattern in command_lower:
                    return category
        
        return None
    
    def _get_current_app(self) -> str:
        """Get currently active application"""
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            return active.title if active else "unknown"
        except:
            return "unknown"
    
    def _infer_user_mood(self, user_id: int) -> str:
        """Infer user mood from recent commands"""
        if user_id not in self.contexts or not self.contexts[user_id]:
            return "neutral"
        
        # Analyze recent emotions
        recent_emotions = [e.emotion for e in self.contexts[user_id][-5:]]
        
        # Simple mood inference
        emotion_counts = {}
        for e in recent_emotions:
            emotion_counts[e] = emotion_counts.get(e, 0) + 1
        
        return max(emotion_counts, key=emotion_counts.get) if emotion_counts else "neutral"
    
    def get_context(self, user_id: int, include_expired: bool = False) -> List[Dict]:
        """Get user's conversation context (backward compatible)"""
        with self.lock:
            if user_id not in self.contexts:
                return []
            
            now = datetime.now()
            ttl_delta = timedelta(minutes=self.ttl)
            
            valid_entries = []
            for entry in self.contexts[user_id]:
                # Check if entry is still valid
                if include_expired or (now - entry.timestamp) <= ttl_delta:
                    valid_entries.append({
                        'role': entry.role,
                        'command': entry.content if entry.role == 'user' else '',
                        'response': entry.content if entry.role == 'assistant' else '',
                        'timestamp': entry.timestamp.strftime('%H:%M:%S'),
                        'emotion': entry.emotion,
                        'action_type': entry.action_type
                    })
            
            return valid_entries
    
    def get_multimodal_context(self, user_id: int) -> Optional[Dict]:
        """Get multi-modal context for user"""
        if user_id not in self.multimodal_contexts:
            return None
        
        return self.multimodal_contexts[user_id].to_dict()
    
    def get_context_aware_interpretation(self, user_id: int, command: str) -> Dict:
        """
        Get context-aware interpretation of command
        
        Returns dict with:
        - original_command: original text
        - interpreted_command: context-adjusted interpretation
        - confidence: confidence score
        - context_factors: which context factors influenced interpretation
        """
        multimodal = self.get_multimodal_context(user_id)
        recent_commands = self.get_context(user_id)
        
        interpretation = {
            'original_command': command,
            'interpreted_command': command,
            'confidence': 1.0,
            'context_factors': []
        }
        
        if not multimodal:
            return interpretation
        
        # Time-based interpretation
        time_of_day = multimodal.get('time_of_day', 'unknown')
        
        # Example: "включи музыку" in morning might mean "включи бодрую музыку"
        if 'музыка' in command.lower():
            if time_of_day == 'morning':
                interpretation['interpreted_command'] = command + " (бодрая)"
                interpretation['context_factors'].append('morning_music')
            elif time_of_day == 'evening':
                interpretation['interpreted_command'] = command + " (спокойная)"
                interpretation['context_factors'].append('evening_music')
        
        # Previous action-based interpretation
        previous = multimodal.get('previous_actions', [])
        
        # Example: "продолжи" after "открой youtube" means "продолжи видео"
        if 'продолжи' in command.lower() and previous:
            last_action = previous[-1] if previous else ''
            if 'youtube' in last_action or 'видео' in last_action:
                interpretation['interpreted_command'] = "продолжи видео"
                interpretation['context_factors'].append('previous_video')
        
        # Command frequency-based interpretation
        freq = multimodal.get('command_frequency', {})
        
        # If user frequently uses work-related commands during work hours
        if time_of_day in ['morning', 'afternoon'] and freq.get('work', 0) > 5:
            if 'открой' in command.lower() and 'документ' in command.lower():
                interpretation['interpreted_command'] = command + " (рабочий)"
                interpretation['context_factors'].append('work_context')
        
        interpretation['confidence'] = 0.7 + (0.05 * len(interpretation['context_factors']))
        
        return interpretation
    
    def clear_context(self, user_id: int):
        """Clear user's context"""
        with self.lock:
            if user_id in self.contexts:
                del self.contexts[user_id]
            if user_id in self.multimodal_contexts:
                del self.multimodal_contexts[user_id]
            logger.info(f"Cleared context for user {user_id}")
    
    def get_command_statistics(self, user_id: int) -> Dict:
        """Get command statistics for user"""
        if user_id not in self.contexts:
            return {}
        
        entries = self.contexts[user_id]
        
        stats = {
            'total_commands': len(entries),
            'successful_commands': sum(1 for e in entries if e.success),
            'failed_commands': sum(1 for e in entries if not e.success),
            'most_common_emotion': self._get_most_common(entries, 'emotion'),
            'command_types': {}
        }
        
        for entry in entries:
            action_type = entry.action_type or 'unknown'
            stats['command_types'][action_type] = \
                stats['command_types'].get(action_type, 0) + 1
        
        return stats
    
    def _get_most_common(self, entries: List[ContextEntry], field: str) -> str:
        """Get most common value for a field"""
        values = [getattr(e, field) for e in entries]
        if not values:
            return 'unknown'
        
        from collections import Counter
        counter = Counter(values)
        return counter.most_common(1)[0][0]
    
    def save_to_file(self, filepath: str = None):
        """Save contexts to file"""
        if filepath is None:
            filepath = DATA_DIR / 'contexts.json'
        
        data = {
            str(user_id): {
                'entries': [e.to_dict() for e in entries],
                'multimodal': self.multimodal_contexts.get(user_id, {}).to_dict() 
                              if user_id in self.multimodal_contexts else {}
            }
            for user_id, entries in self.contexts.items()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Contexts saved to {filepath}")
    
    def load_from_file(self, filepath: str = None):
        """Load contexts from file"""
        if filepath is None:
            filepath = DATA_DIR / 'contexts.json'
        
        if not Path(filepath).exists():
            logger.warning(f"Context file not found: {filepath}")
            return
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            for user_id_str, user_data in data.items():
                user_id = int(user_id_str)
                
                # Load entries
                entries = [
                    ContextEntry.from_dict(e) 
                    for e in user_data.get('entries', [])
                ]
                self.contexts[user_id] = entries
                
                # Load multimodal context
                mm_data = user_data.get('multimodal', {})
                if mm_data:
                    self.multimodal_contexts[user_id] = MultimodalContext(**mm_data)
            
            logger.info(f"Contexts loaded from {filepath}")
            
        except Exception as e:
            logger.error(f"Failed to load contexts: {e}")
    
    # ============== Memory Management Methods ==============
    
    def add_to_memory(self, user_id: int, user_message: str,
                       assistant_response: str = "", topic: str = ""):
        """Add interaction to memory (hot cache + permanent)"""
        self.memory_manager.add_interaction(user_id, user_message, assistant_response, topic)
    
    def add_assistant_to_memory(self, user_id: int, response: str, topic: str = ""):
        """Add only assistant response to memory (used after LLM response)"""
        self.memory_manager.add_interaction(user_id, "", response, topic)
    
    def get_memory_context(self, user_id: int) -> List[Dict]:
        """Get context from memory manager (hot cache + recent permanent)"""
        return self.memory_manager.get_context_for_continuation(user_id)
    
    def is_short_affirmative(self, text: str) -> bool:
        """Check if text is a short affirmative response"""
        text_lower = text.lower().strip()
        for pattern in self.short_response_patterns['affirmative']:
            if pattern in text_lower:
                return True
        return False
    
    def is_short_negative(self, text: str) -> bool:
        """Check if text is a short negative response"""
        text_lower = text.lower().strip()
        for pattern in self.short_response_patterns['negative']:
            if pattern in text_lower:
                return True
        return False
    
    def is_short_more(self, text: str) -> bool:
        """Check if text is a short 'more' response"""
        text_lower = text.lower().strip()
        for pattern in self.short_response_patterns['more']:
            if pattern in text_lower:
                return True
        return False
    
    def get_continuation_context(self, user_id: int) -> Optional[Dict]:
        """
        Get context for dialog continuation.
        Returns info about what topic was last offered.
        """
        last_topic = self.memory_manager.get_last_offered_topic(user_id)
        if last_topic:
            return {
                'type': 'continuation',
                'topic': last_topic,
                'history': self.get_conversation_history(user_id)
            }
        return None
    
    def get_learning_context(self, user_id: int) -> List[Dict]:
        """Get context from permanent memory for learning purposes"""
        if LEARNING_ENABLED:
            return self.memory_manager.get_learning_context(user_id)
        return []
    
    def get_topic_summary(self, user_id: int) -> Dict[str, int]:
        """Get summary of topics from permanent memory"""
        return self.memory_manager.get_topic_summary(user_id)
    
    def migrate_cache_to_permanent(self, user_id: int):
        """Migrate expired cache entries to permanent memory"""
        self.memory_manager.migrate_to_permanent(user_id)
    
    def get_hot_cache(self, user_id: int) -> List[Dict]:
        """Get hot cache entries for user"""
        return self.memory_manager.get_hot_cache(user_id)
    
    def clear_hot_cache(self, user_id: int):
        """Clear hot cache for user"""
        self.memory_manager.clear_cache(user_id)
    
    def clear_permanent_memory(self, user_id: int):
        """Clear permanent memory for user"""
        self.memory_manager.clear_permanent(user_id)
    
    def get_enhanced_context(self, user_id: int) -> List[Dict]:
        """
        Get enhanced context combining:
        - Hot cache (most recent interactions)
        - Recent permanent memory
        - Learning context
        """
        context = []
        
        # Add hot cache (most recent interactions within TTL)
        hot_cache = self.get_hot_cache(user_id)
        for entry in hot_cache:
            context.append({
                'role': entry['role'],
                'content': entry['content']
            })
        
        # Add learning context (from permanent memory)
        if LEARNING_ENABLED:
            learning = self.get_learning_context(user_id)
            for entry in learning[:3]:  # Last 3 from permanent
                context.append({
                    'role': entry['role'],
                    'content': entry['content']
                })
        
        return context
    
    def detect_continuation_intent(self, user_id: int, text: str) -> Optional[str]:
        """
        Detect if user wants to continue previous topic.
        Returns the topic to continue or None.
        """
        text_lower = text.lower().strip()
        
        # Check for short affirmative responses
        if self.is_short_affirmative(text):
            return self.memory_manager.get_last_offered_topic(user_id)
        
        # Check for explicit continuation keywords
        continuation_keywords = ['продолжи', 'продолжить', 'давай', 'расскажи', 'хочу знать']
        for keyword in continuation_keywords:
            if keyword in text_lower:
                return self.memory_manager.get_last_offered_topic(user_id)
        
        return None
    
    def get_context_for_llm(self, user_id: int, current_text: str = "") -> List[Dict]:
        """
        Get context optimized for LLM processing.
        Includes memory context and detects continuation intent.
        """
        context = []
        
        # Check if this is a continuation response
        if current_text and self.detect_continuation_intent(user_id, current_text):
            # Add special context for continuation
            context.append({
                'role': 'system',
                'content': 'Пользователь просит продолжить предыдущую тему. Используй историю диалога для ответа.'
            })
        
        # Add enhanced context (from hot cache and permanent memory)
        # Note: current_text is already in hot_cache from add_command
        context.extend(self.get_enhanced_context(user_id))
        
        return context
