# ============================================
# Memory Manager - Hot Cache + Permanent Memory System
# ============================================

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from collections import defaultdict
import threading
import hashlib

from config import CACHE_TTL_MINUTES, PERMANENT_MEMORY_DB, CACHE_MEMORY_DB, LEARNING_ENABLED, DATA_DIR

logger = logging.getLogger(__name__)


@dataclass
class MemoryEntry:
    """Single memory entry with metadata"""
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime
    topic: str = ""
    importance: float = 0.5  # 0.0 - 1.0
    interaction_id: str = ""  # ID for grouping related messages
    
    def to_dict(self) -> Dict:
        return {
            'role': self.role,
            'content': self.content,
            'timestamp': self.timestamp.isoformat(),
            'topic': self.topic,
            'importance': self.importance,
            'interaction_id': self.interaction_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'MemoryEntry':
        return cls(
            role=data.get('role', 'user'),
            content=data.get('content', ''),
            timestamp=datetime.fromisoformat(data['timestamp']),
            topic=data.get('topic', ''),
            importance=data.get('importance', 0.5),
            interaction_id=data.get('interaction_id', '')
        )


class MemoryManager:
    """
    Memory Manager with hot cache and permanent memory.
    
    Features:
    - Hot cache: stores recent interactions (within ±10 minutes)
    - Permanent memory: stores long-term interactions for learning
    - Automatic migration from cache to permanent memory
    - Learning from permanent memory to improve responses
    - Dialog continuation support
    """
    
    def __init__(self):
        self.hot_cache: Dict[int, List[MemoryEntry]] = defaultdict(list)
        self.permanent_memory: Dict[int, List[MemoryEntry]] = defaultdict(list)
        self.lock = threading.Lock()
        self.cache_ttl = CACHE_TTL_MINUTES
        
        # Patterns for detecting short affirmative responses
        self.affirmative_patterns = {
            'yes': ['да', 'конечно', 'хочу', 'хочу подробнее', 'хочу ещё', 'продолжай', 
                    'расскажи', 'давай', 'ок', 'окей', 'давай', 'согласен', 'ага', 'угу'],
            'no': ['нет', 'не хочу', 'не надо', 'отмена', 'стоп', 'хватит'],
            'more': ['подробнее', 'ещё', 'ещё подробнее', 'расширь', 'дополни']
        }
        
        # Patterns for detecting topic continuation offers
        self.continuation_patterns = [
            'хотите, я расскажу', 'хотите подробнее', 'хотите продолжить',
            'могу рассказать', 'могу продолжить', 'хотите узнать',
            'интересно?', 'хочешь?', 'будешь?', 'хочешь, чтобы'
        ]
        
        # Load existing memories
        self._load_memories()
        
        logger.info(f"MemoryManager initialized (cache_ttl={self.cache_ttl}min)")
    
    def add_interaction(self, user_id: int, user_message: str, 
                       assistant_response: str = "", topic: str = ""):
        """Add a user-assistant interaction to memory"""
        with self.lock:
            now = datetime.now()
            
            # Create interaction ID to group related messages
            interaction_id = self._generate_interaction_id(user_id, user_message)
            
            # Add user message to hot cache
            user_entry = MemoryEntry(
                role='user',
                content=user_message,
                timestamp=now,
                topic=topic,
                importance=self._calculate_importance(user_message),
                interaction_id=interaction_id
            )
            self.hot_cache[user_id].append(user_entry)
            
            # Add assistant response if provided
            if assistant_response:
                assistant_entry = MemoryEntry(
                    role='assistant',
                    content=assistant_response,
                    timestamp=now,
                    topic=topic,
                    importance=self._calculate_importance(assistant_response),
                    interaction_id=interaction_id
                )
                self.hot_cache[user_id].append(assistant_entry)
            
            # Clean old entries from cache
            self._clean_cache(user_id)
            
            logger.debug(f"Added interaction to hot cache for user {user_id}")
    
    def _generate_interaction_id(self, user_id: int, message: str) -> str:
        """Generate unique ID for interaction grouping"""
        data = f"{user_id}_{message}_{datetime.now().strftime('%Y%m%d%H%M')}"
        return hashlib.md5(data.encode()).hexdigest()[:12]
    
    def _calculate_importance(self, content: str) -> float:
        """Calculate importance score for a message"""
        # Questions and requests are more important
        if any(q in content.lower() for q in ['?', 'расскажи', 'рассказ', 'объясни', 'как', 'что', 'почему']):
            return 0.8
        # Short responses are less important
        if len(content.split()) <= 3:
            return 0.3
        return 0.5
    
    def _clean_cache(self, user_id: int):
        """Remove expired entries from hot cache"""
        now = datetime.now()
        ttl_delta = timedelta(minutes=self.cache_ttl)
        
        # Filter out expired entries
        self.hot_cache[user_id] = [
            entry for entry in self.hot_cache[user_id]
            if (now - entry.timestamp) <= ttl_delta
        ]
    
    def migrate_to_permanent(self, user_id: int):
        """Migrate expired cache entries to permanent memory"""
        with self.lock:
            now = datetime.now()
            ttl_delta = timedelta(minutes=self.cache_ttl)
            
            # Find expired entries
            expired_entries = [
                entry for entry in self.hot_cache[user_id]
                if (now - entry.timestamp) > ttl_delta
            ]
            
            if expired_entries:
                # Add to permanent memory
                self.permanent_memory[user_id].extend(expired_entries)
                
                # Remove from cache
                self.hot_cache[user_id] = [
                    entry for entry in self.hot_cache[user_id]
                    if (now - entry.timestamp) <= ttl_delta
                ]
                
                # Save to file
                self._save_permanent_memory()
                
                logger.info(f"Migrated {len(expired_entries)} entries to permanent memory for user {user_id}")
    
    def is_affirmative_response(self, text: str) -> Optional[str]:
        """Check if text is an affirmative response (да, хочу подробнее, etc.)"""
        text_lower = text.lower().strip()
        
        # First check for negative responses - they should not be considered affirmative
        for pattern in self.affirmative_patterns.get('no', []):
            if pattern in text_lower:
                return None
        
        # Then check for positive responses
        for response_type in ['yes', 'more']:
            for pattern in self.affirmative_patterns.get(response_type, []):
                if pattern in text_lower:
                    return response_type
        
        return None
    
    def get_last_offered_topic(self, user_id: int) -> Optional[str]:
        """Get the topic that was last offered to the user"""
        with self.lock:
            if user_id not in self.hot_cache:
                return None
            
            # Look for assistant messages with continuation offers
            for entry in reversed(self.hot_cache[user_id]):
                if entry.role == 'assistant':
                    # Check for continuation patterns
                    for pattern in self.continuation_patterns:
                        if pattern in entry.content.lower():
                            return entry.topic
                    # If no continuation pattern, return the topic of the last assistant message
                    if entry.topic:
                        return entry.topic
            
            return None
    
    def get_context_for_continuation(self, user_id: int) -> List[Dict]:
        """Get context for continuing a topic"""
        with self.lock:
            context = []
            
            # Get from hot cache
            if user_id in self.hot_cache:
                for entry in self.hot_cache[user_id]:
                    context.append({
                        'role': entry.role,
                        'content': entry.content,
                        'topic': entry.topic
                    })
            
            # Get recent from permanent memory
            if user_id in self.permanent_memory:
                recent_permanent = sorted(
                    self.permanent_memory[user_id],
                    key=lambda e: e.timestamp,
                    reverse=True
                )[:5]
                
                for entry in recent_permanent:
                    context.append({
                        'role': entry.role,
                        'content': entry.content,
                        'topic': entry.topic
                    })
            
            return context
    
    def get_learning_context(self, user_id: int) -> List[Dict]:
        """Get context from permanent memory for learning purposes"""
        with self.lock:
            if user_id not in self.permanent_memory:
                return []
            
            # Get all entries sorted by time
            entries = sorted(
                self.permanent_memory[user_id],
                key=lambda e: e.timestamp,
                reverse=True
            )
            
            return [
                {
                    'role': e.role,
                    'content': e.content,
                    'topic': e.topic,
                    'timestamp': e.timestamp.isoformat()
                }
                for e in entries
            ]
    
    def get_topic_summary(self, user_id: int) -> Dict[str, int]:
        """Get summary of topics from permanent memory"""
        with self.lock:
            if user_id not in self.permanent_memory:
                return {}
            
            topic_counts = defaultdict(int)
            for entry in self.permanent_memory[user_id]:
                if entry.topic:
                    topic_counts[entry.topic] += 1
            
            return dict(topic_counts)
    
    def _load_memories(self):
        """Load memories from files"""
        # Load permanent memory
        if PERMANENT_MEMORY_DB.exists():
            try:
                with open(PERMANENT_MEMORY_DB, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for user_id_str, entries in data.items():
                    user_id = int(user_id_str)
                    self.permanent_memory[user_id] = [
                        MemoryEntry.from_dict(e) for e in entries
                    ]
                
                logger.info(f"Loaded permanent memory for {len(self.permanent_memory)} users")
            except Exception as e:
                logger.error(f"Failed to load permanent memory: {e}")
        
        # Load cache memory
        if CACHE_MEMORY_DB.exists():
            try:
                with open(CACHE_MEMORY_DB, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for user_id_str, entries in data.items():
                    user_id = int(user_id_str)
                    self.hot_cache[user_id] = [
                        MemoryEntry.from_dict(e) for e in entries
                    ]
                
                logger.info(f"Loaded cache memory for {len(self.hot_cache)} users")
            except Exception as e:
                logger.error(f"Failed to load cache memory: {e}")
    
    def _save_permanent_memory(self):
        """Save permanent memory to file"""
        data = {
            str(user_id): [e.to_dict() for e in entries]
            for user_id, entries in self.permanent_memory.items()
        }
        
        with open(PERMANENT_MEMORY_DB, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def save_cache_memory(self):
        """Save cache memory to file"""
        data = {
            str(user_id): [e.to_dict() for e in entries]
            for user_id, entries in self.hot_cache.items()
        }
        
        with open(CACHE_MEMORY_DB, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def get_hot_cache(self, user_id: int) -> List[Dict]:
        """Get hot cache entries for user in chronological order (oldest first)"""
        with self.lock:
            if user_id not in self.hot_cache:
                return []
            
            # Return in chronological order (oldest first, newest last)
            return [
                {
                    'role': e.role,
                    'content': e.content,
                    'topic': e.topic,
                    'timestamp': e.timestamp.isoformat()
                }
                for e in self.hot_cache[user_id]
            ]
    
    def clear_cache(self, user_id: int):
        """Clear hot cache for user"""
        with self.lock:
            if user_id in self.hot_cache:
                del self.hot_cache[user_id]
    
    def clear_permanent(self, user_id: int):
        """Clear permanent memory for user"""
        with self.lock:
            if user_id in self.permanent_memory:
                del self.permanent_memory[user_id]
            self._save_permanent_memory()