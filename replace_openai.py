import re

with open('core/command_router.py', 'r', encoding='utf-8') as f:
    text = f.read()

# Remove Groq imports and replace with OpenAI
text = re.sub(
    r'from groq import AsyncGroq',
    'from openai import AsyncOpenAI',
    text
)

text = re.sub(
    r'from config import GROQ_API_KEY, GROQ_MODEL, GROQ_TEMPERATURE, GROQ_MAX_TOKENS, VA_NAME',
    'from config import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TEMPERATURE, OLLAMA_MAX_TOKENS, VA_NAME',
    text
)

# Update initialization in __init__
init_pattern = r'self\.groq = AsyncGroq\(api_key=GROQ_API_KEY\)'
new_init = 'self.llm_client = AsyncOpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")'
text = re.sub(init_pattern, new_init, text)

# Update completions call in route()
call_pattern = r'response = await self\.groq\.chat\.completions\.create\(\s*model=GROQ_MODEL,\s*messages=messages,\s*tools=self\._get_tools\(\),\s*tool_choice="auto",\s*temperature=0\.1,\s*max_tokens=GROQ_MAX_TOKENS\s*\)'
new_call = '''response = await self.llm_client.chat.completions.create(
                model=OLLAMA_MODEL,
                messages=messages,
                tools=self._get_tools(),
                tool_choice="auto",
                temperature=0.1
            )'''
text = re.sub(call_pattern, new_call, text)

# Update completions call in _handle_conversation()
conv_call_pattern = r'response = await self\.groq\.chat\.completions\.create\(\s*model=GROQ_MODEL,\s*messages=messages,\s*temperature=GROQ_TEMPERATURE,\s*max_tokens=GROQ_MAX_TOKENS\s*\)'
new_conv_call = '''response = await self.llm_client.chat.completions.create(
                model=OLLAMA_MODEL,
                messages=messages,
                temperature=OLLAMA_TEMPERATURE
            )'''
text = re.sub(conv_call_pattern, new_conv_call, text)

with open('core/command_router.py', 'w', encoding='utf-8') as f:
    f.write(text)
