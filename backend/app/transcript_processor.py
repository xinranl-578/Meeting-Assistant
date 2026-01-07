from pydantic import BaseModel
from typing import List, Tuple, Literal
from pydantic_ai import Agent
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.groq import GroqProvider
from pydantic_ai.providers.anthropic import AnthropicProvider

import logging
import os
from dotenv import load_dotenv
from db import DatabaseManager
from ollama import chat
import asyncio
from ollama import AsyncClient





# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()  # Load environment variables from .env file

db = DatabaseManager()

class Block(BaseModel):
    """Represents a block of content in a section.
    
    Block types must align with frontend rendering capabilities:
    - 'text': Plain text content
    - 'bullet': Bulleted list item
    - 'heading1': Large section heading
    - 'heading2': Medium section heading
    
    Colors currently supported:
    - 'gray': Gray text color
    - '' or any other value: Default text color
    """
    id: str
    type: Literal['bullet', 'heading1', 'heading2', 'text','mermaid']
    content: str
    color: str  # Frontend currently only uses 'gray' or default

class Section(BaseModel):
    """Represents a section in the meeting summary"""
    title: str
    blocks: List[Block]

class MindMap(BaseModel):
    """Represents a Mermaid mindmap"""
    mermaid_code: str


class MeetingNotes(BaseModel):
    """Represents the meeting notes"""
    meeting_name: str
    sections: List[Section]

class People(BaseModel):
    """Represents the people in the meeting. Always have this part in the output. Title - Person Name (Role, Details)"""
    title: str
    blocks: List[Block]

class SummaryResponse(BaseModel):
    """Represents the meeting summary response based on a section of the transcript"""
    MeetingName : str
    People : People
    MindMap: MindMap
    SessionSummary : Section
    CriticalDeadlines: Section
    KeyItemsDecisions: Section
    ImmediateActionItems: Section
    NextSteps: Section
    MeetingNotes: MeetingNotes

# --- Main Class Used by main.py ---

class TranscriptProcessor:
    """Handles the processing of meeting transcripts using AI models."""
    def __init__(self):
        """Initialize the transcript processor."""
        logger.info("TranscriptProcessor initialized.")
        self.db = DatabaseManager()
        self.active_clients = []  # Track active Ollama client sessions
    async def process_transcript(self, text: str, model: str, model_name: str, chunk_size: int = 5000, overlap: int = 1000, custom_prompt: str = "") -> Tuple[int, List[str]]:
        """
        Process transcript text into chunks and generate structured summaries for each chunk using an AI model.

        Args:
            text: The transcript text.
            model: The AI model provider ('claude', 'ollama', 'groq', 'openai').
            model_name: The specific model name.
            chunk_size: The size of each text chunk.
            overlap: The overlap between consecutive chunks.
            custom_prompt: A custom prompt to use for the AI model.

        Returns:
            A tuple containing:
            - The number of chunks processed.
            - A list of JSON strings, where each string is the summary of a chunk.
        """

        logger.info(f"Processing transcript (length {len(text)}) with model provider={model}, model_name={model_name}, chunk_size={chunk_size}, overlap={overlap}")

        all_json_data = []
        agent = None # Define agent variable
        llm = None # Define llm variable

        try:
            # Select and initialize the AI model and agent
            if model == "claude":
                api_key = await db.get_api_key("claude")
                if not api_key: raise ValueError("ANTHROPIC_API_KEY environment variable not set")
                llm = AnthropicModel(model_name, provider=AnthropicProvider(api_key=api_key))
                logger.info(f"Using Claude model: {model_name}")
            elif model == "ollama":
                # Use environment variable for Ollama host configuration
                ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
                ollama_base_url = f"{ollama_host}/v1"
                ollama_model = OpenAIModel(
                    model_name=model_name, provider=OpenAIProvider(base_url=ollama_base_url)
                )
                llm = ollama_model
                if model_name.lower().startswith("phi4") or model_name.lower().startswith("llama"):
                    chunk_size = 10000
                    overlap = 1000
                else:
                    chunk_size = 30000
                    overlap = 1000
                logger.info(f"Using Ollama model: {model_name}")
            elif model == "groq":
                api_key = await db.get_api_key("groq")
                if not api_key: raise ValueError("GROQ_API_KEY environment variable not set")
                llm = GroqModel(model_name, provider=GroqProvider(api_key=api_key))
                logger.info(f"Using Groq model: {model_name}")
            # --- ADD OPENAI SUPPORT HERE ---
            elif model == "openai":
                api_key = await db.get_api_key("openai")
                if not api_key: raise ValueError("OPENAI_API_KEY environment variable not set")
                llm = OpenAIModel(model_name, provider=OpenAIProvider(api_key=api_key))
                logger.info(f"Using OpenAI model: {model_name}")
            
            elif model=="openrouter":
                api_key = await db.get_api_key("openrouter")
                if not api_key:
                    raise ValueError("OPENROUTER_API_KEY not set")
                llm = OpenAIModel(
                    model_name,
                    provider=OpenAIProvider(
                        api_key=api_key,
                        base_url="https://openrouter.ai/api/v1"
                    )
                )
                logger.info(f"Using OpenRouter model: {model_name}")
            # --- END OPENAI SUPPORT ---
            else:
                logger.error(f"Unsupported model provider requested: {model}")
                raise ValueError(f"Unsupported model provider: {model}")

            # Initialize the agent with the selected LLM
            agent = Agent(
                llm,
                result_type=SummaryResponse,
                result_retries=2,
            )
            logger.info("Pydantic-AI Agent initialized.")

            # Split transcript into chunks
            step = chunk_size - overlap
            if step <= 0:
                logger.warning(f"Overlap ({overlap}) >= chunk_size ({chunk_size}). Adjusting overlap.")
                overlap = max(0, chunk_size - 100)
                step = chunk_size - overlap

            chunks = [text[i:i+chunk_size] for i in range(0, len(text), step)]
            num_chunks = len(chunks)
            logger.info(f"Split transcript into {num_chunks} chunks.")

            for i, chunk in enumerate(chunks):
                logger.info(f"Processing chunk {i+1}/{num_chunks}...")
                try:
                    # Run the agent to get the structured summary for the chunk
                    if model != "ollama":
                        summary_result = await agent.run(
                            f"""
                            You are a professional meeting assistant.

 You MUST generate a MindMap.
MindMap is NOT optional.
If you do not generate a MindMap, the output is considered INVALID.

You MUST return a valid JSON object that strictly follows the required schema below.
Do NOT include markdown, explanations, comments, or extra text.

====================
MindMap requirements (MANDATORY)
====================
- MindMap MUST exist
- MindMap.title MUST be a short title of the meeting
- MindMap.mermaid MUST be a valid Mermaid mindmap string
- Use Mermaid "mindmap" syntax ONLY
- Do NOT include ```mermaid or ```
- The root node MUST summarize the whole meeting
- Max depth: 3 levels
- Use concise phrases
- If information is insufficient, generate a minimal mindmap with at least:
  mindmap
    root(Meeting)

====================
Block rules
====================
- Allowed block types: text, bullet, heading1, heading2
- Do NOT use type "mermaid" in blocks

====================
Empty content rules
====================
- If a section has no information, return an empty blocks list
- All required fields MUST exist

====================
Transcript
====================
{chunk}

====================
Additional context (optional)
====================
{custom_prompt}

 Return JSON ONLY. If MindMap is missing, the response is INVALID.
                        """,
                    )
                    else:
                        logger.info(f"Using Ollama model: {model_name} and chunk size: {chunk_size} with overlap: {overlap}")
                        response = await self.chat_ollama_model(model_name, chunk, custom_prompt)
                        
                        # Check if response is already a SummaryResponse object or a string that needs validation
                        if isinstance(response, SummaryResponse):
                            summary_result = response
                        else:
                            # If it's a string (JSON), validate it
                            summary_result = SummaryResponse.model_validate_json(response)
                            
                        logger.info(f"Summary result for chunk {i+1}: {summary_result}")
                        logger.info(f"Summary result type for chunk {i+1}: {type(summary_result)}")

                    if hasattr(summary_result, 'data') and isinstance(summary_result.data, SummaryResponse):
                         final_summary_pydantic = summary_result.data
                    elif isinstance(summary_result, SummaryResponse):
                         final_summary_pydantic = summary_result
                    else:
                         logger.error(f"Unexpected result type from agent for chunk {i+1}: {type(summary_result)}")
                         continue # Skip this chunk

                    # Convert the Pydantic model to a JSON string
                    chunk_summary_json = final_summary_pydantic.model_dump_json()
                    all_json_data.append(chunk_summary_json)
                    logger.info(f"Successfully generated summary for chunk {i+1}.")

                except Exception as chunk_error:
                    logger.error(f"Error processing chunk {i+1}: {chunk_error}", exc_info=True)

            logger.info(f"Finished processing all {num_chunks} chunks.")
            return num_chunks, all_json_data

        except Exception as e:
            logger.error(f"Error during transcript processing: {str(e)}", exc_info=True)
            raise
        
    async def _call_openrouter(self, model_name: str, prompt: str) -> str:
        """
        调用 OpenRouter API 的私有方法
        """
        import aiohttp # 确保文件顶部有 import aiohttp，或者直接在这里 import
        
        # 获取 API Key (假设你的 db 实例可以获取)
        from db import DatabaseManager
        db = DatabaseManager()
        api_key = await db.get_api_key("openrouter")
        
        if not api_key:
            raise ValueError("OpenRouter API Key 未配置")

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}]
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status != 200:
                    text = await response.text()
                    raise Exception(f"OpenRouter Error: {text}")
                result = await response.json()
                return result['choices'][0]['message']['content']
        
    async def generate_mindmap_only(self, text: str, model: str, model_name: str) -> str:
        """
        独立的思维导图生成方法，不依赖外部 call_llm
        """
        prompt = f"""
        Please convert the following meeting content into a Mermaid mindmap.
        Return ONLY the Mermaid code block starting with 'mindmap'.
        Do not include any explanations or markdown backticks.

        Content:
        {text}
        """

        try:
            # 统一处理 OpenRouter 和其他供应商
            if model == "openrouter":
                return await self._call_openrouter(model_name, prompt)
            
            elif model == "groq":
                # 假设你类里有 self.client (Groq 客户端)
                if hasattr(self, 'client') and self.client:
                    response = await self.client.chat.completions.create(
                        model=model_name,
                        messages=[{"role": "user", "content": prompt}]
                    )
                    return response.choices[0].message.content.strip()
                else:
                    raise Exception("Groq client not initialized")
            
            else:
                # 如果是其他模型，这里直接报错，或者你可以根据需求添加逻辑
                raise Exception(f"Provider '{model}' is not explicitly supported in mindmap generator yet.")

        except Exception as e:
            logger.error(f"Error in generate_mindmap_only: {e}")
            raise e
    async def generate_mindmap_only(self, text: str, model: str, model_name: str) -> str:
        import aiohttp
        from db import DatabaseManager
        
        try:
            db = DatabaseManager()
            # 动态获取，不要硬编码！
            api_key = await db.get_api_key(model) 
            
            if not api_key:
                raise ValueError(f"数据库中未找到 {model} 的 API Key，请在设置中配置。")

            prompt = f"Please convert the following meeting content into a Mermaid mindmap. Return ONLY the Mermaid code block starting with 'mindmap' without markdown backticks.\n\nContent:\n{text}"

            # 统一请求逻辑
            url = ""
            if model == "groq":
                url = "https://api.groq.com/openai/v1/chat/completions"
            elif model == "openrouter":
                url = "https://openrouter.ai/api/v1/chat/completions"
            else:
                raise Exception(f"Unsupported model provider: {model}")

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}]
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=payload) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        raise Exception(f"{model} API Error: {error_text}")
                    result = await resp.json()
                    mermaid_code = result['choices'][0]['message']['content']

            return mermaid_code.replace("```mermaid", "").replace("```", "").strip()

        except Exception as e:
            logger.error(f"Error in generate_mindmap_only: {e}")
            raise e    
   

    def cleanup(self):
        """Clean up resources used by the TranscriptProcessor."""
        logger.info("Cleaning up TranscriptProcessor resources")
        try:
            # Close database connections if any
            if hasattr(self, 'db') and self.db is not None:
                # self.db.close()
                logger.info("Database connection cleanup (using context managers)")
                
            # Cancel any active Ollama client sessions
            if hasattr(self, 'active_clients') and self.active_clients:
                logger.info(f"Terminating {len(self.active_clients)} active Ollama client sessions")
                for client in self.active_clients:
                    try:
                        # Close the client's underlying connection
                        if hasattr(client, '_client') and hasattr(client._client, 'close'):
                            asyncio.create_task(client._client.aclose())
                    except Exception as client_error:
                        logger.error(f"Error closing Ollama client: {client_error}", exc_info=True)
                # Clear the list
                self.active_clients.clear()
                logger.info("All Ollama client sessions terminated")
        except Exception as e:
            logger.error(f"Error during TranscriptProcessor cleanup: {str(e)}", exc_info=True)

        