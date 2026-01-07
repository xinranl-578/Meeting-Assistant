# 🤖 Meeting Assistant: From Audio to Structured Knowledge

## 📌 Project Overview
The **Intelligent Meeting Assistant** is an AI-powered desktop application that automatically converts meeting audio into **structured meeting summaries, key decisions, action items, and mind maps**, with support for **one-click export to standardized PDF meeting minutes**.

The system adopts a **frontend–backend separated architecture**:
- 🎨 Frontend built with **Next.js + TypeScript**
- ⚙️ Backend powered by **FastAPI (Python)** and **Rust (Tauri)** for business logic and AI inference

---

## ✨ Key Features
-  **Real-time Speech Recognition**: High-accuracy meeting transcription powered by the Whisper model  
-  **Intelligent Semantic Analysis**: Large language models automatically extract summaries, key decisions, and action items  
-  **Interactive Mind Maps**: Automatically generated visual graphs reflecting the logical hierarchy of meeting topics  
-  **Structured PDF Export**: One-click generation of professional meeting minutes including summaries, decisions, and action items  
-  **Multi-model Support**: Seamless switching between cloud models (OpenAI, Claude) and local Ollama models  

---

## 🛠️ Technology Stack
- **Frontend**: Next.js 14, TypeScript, Tailwind CSS, Mermaid.js  
- **Backend**: FastAPI (Python), Rust (Tauri)  
- **AI Engine**: Whisper (Speech Recognition), OpenAI / Claude API, Ollama  
- **Database**: SQLite  
- **Build Tools**: pnpm, cargo  

---

## 🚀 Quick Start

### ✅ Environment Requirements
- Node.js 18+  
- Python 3.9+  
- Rust 1.70+  
- pnpm 8+  

### ▶️ Launch Command
```bash
# Clean cache and start the development server
pnpm run dev
```
### 🔄 Full Development Workflow
```bash
# 1. Install dependencies
pnpm install
# 2. Start development server
pnpm run dev
# 3. Build production version
pnpm run build
# 4. Start production server
pnpm run start
```
---

## ⚙️ Configuration Guide

### 🤖 AI Model Configuration
Create a `.env` file in the project root directory and configure AI services:
```bash
# OpenAI Configuration
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4-turbo
# Claude Configuration
CLAUDE_API_KEY=your_claude_api_key
CLAUDE_MODEL=claude-3-sonnet-20240229
# Local Ollama Configuration
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3
```
### 🗄️ Database Configuration
The system uses an SQLite database with the default configuration:
```bash
DATABASE_URL=sqlite:///meetings.db
```
---

## 🎯 Core Functionality

### 1️⃣ Meeting Recording and Transcription
The system uses Tauri to invoke system-level APIs to capture microphone and system audio streams. After noise reduction and voice activity detection, the Whisper model performs real-time transcription, producing timestamped text streams.

### 2️⃣ Semantic Understanding and Summary Generation
Transcribed text is routed through an AI service gateway to the selected large language model. The system includes multiple built-in meeting templates (e.g., decision-oriented, brainstorming), leveraging prompt engineering to generate structured summaries.

### 3️⃣ Mind Map Generation
AI components extract the hierarchical structure of meeting content and automatically generate Mermaid.js scripts, which are dynamically parsed and rendered by the frontend as interactive mind maps.

### 4️⃣ PDF Export
The PDF generation module composes AI-generated summaries, key action items, and meeting metadata into a formatted document, which is exported to the local disk via Tauri file system APIs.

---

## 🧑‍💻 Developer Guide

### ➕ Adding a New AI Model
1. Implement a new model adapter in `backend/services/ai_service.py`
2. Register the new model route in `SummaryService`
3. Update frontend configuration to support the new model option

### 📝 Custom Meeting Templates
Create new prompt templates in the `backend/prompts/` directory. The system will automatically select the appropriate prompt based on the template type.
