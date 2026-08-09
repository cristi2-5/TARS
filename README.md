# TARS - Autonomous Multimodal AI Assistant

TARS is a fast, highly optimized, and multimodal AI assistant built in Python. Designed to run locally while leveraging cloud-accelerated inference, TARS combines natural conversation with autonomous tool usage, long-term memory, and a dedicated web interface.

## Key Features

*  **Voice & Text Interaction:** Fluid communication using text-to-speech (TTS) integration.
*  **Long-Term Memory via RAG:** Retains user facts and past context across sessions using Retrieval-Augmented Generation, fetching only what's necessary.
*  **Autonomous Tool Usage:** Equipped with function calling capabilities to perform tasks such as:
  * Playing music/videos on YouTube.
  * Writing and managing local notes (Notepad integration).
*  **Lightning-Fast Inference:** Powered by the **Groq API**, ensuring near-instantaneous response times suitable for voice interactions.
*  **Web GUI:** Includes a lightweight, user-friendly interface to step away from the terminal.

##  Token & Latency Optimization (Engineering Highlights)

A major focus of this project is strict token economy and rate-limit management. To achieve maximum efficiency on the Groq API, the following strategies were implemented:

1. **Aggressive Context Trimming:** The short-term memory array is dynamically reduced, ensuring the LLM only receives the most recent and relevant conversational turns.
2. **Precision Prompting:** System prompts were heavily refactored to be short, strict, and declarative, minimizing base token usage.
3. **RAG-Driven Context:** Instead of dumping large amounts of background information into the prompt, TARS uses a vector database/local storage to retrieve and inject *only* the specific facts needed for the current query.
4. **Groq Prompt Caching:** Implemented caching strategies to reuse system prompts and static context, significantly dropping input token counts and reducing API latency.

##  Tech Stack

* **Language:** Python
* **LLM Engine:** Llama models via **Groq API**
* **Memory/RAG:** Vector DB / Local SQLite
* **Interface:** Streamlit (Local Web App) / Terminal
* **TTS:** Local Text-to-Speech Engine
