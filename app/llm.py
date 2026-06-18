import os
from openai import AsyncOpenAI

_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
_model = os.getenv("LLM_MODEL", "gpt-4o-mini")


async def get_completion(question: str) -> str:
    response = await _client.chat.completions.create(
        model=_model,
        messages=[{"role": "user", "content": question}],
    )
    return response.choices[0].message.content
