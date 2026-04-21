# MindMateAI

MindMateAI is an AI-powered mental health companion designed to provide users with supportive, structured, and ethical responses to their mental health queries. The system leverages advanced LLMs, agentic workflows, and cognitive behavioral therapy (CBT) tools to deliver personalized guidance and emotional support.

---

## Table of Contents
- [Project Overview](#project-overview)
- [How It Works](#how-it-works)
- [Project Structure](#project-structure)
- [Agents & Tools](#agents--tools)
- [UI/Frontend](#uifrontend)
- [Backend/API](#backendapi)
- [Setup & Installation](#setup--installation)
- [Contributors](#contributors)

---

## Project Overview
MindMateAI is a full-stack application that allows users to interact with an AI chatbot for mental health support. The system rewrites user queries, analyzes emotions, provides CBT-based responses, suggests resources, and ensures ethical compliance before delivering a final answer. The project is built with modularity and extensibility in mind, using Python (FastAPI) for the backend and agents, and a modern React app (Vite + Tailwind CSS) for the frontend interface.

---

## Features & How It Works
1. **User Interaction**: Users authenticate securely via Clerk and interact with a beautiful, fully-responsive full-screen UI featuring elegant typography (Cormorant Garamond and DM Sans).
2. **Core AI Support**: The AI uses a LangGraph-based workflow processing queries through specialized agents (Emotion Analysis, CBT, Ethical Guardian, Writer) to deliver empathetic and accurate responses.
3. **Persistent Chat & Feedback**: Conversations are persisted and users can provide feedback (helpful/unhelpful) to continuously improve AI responses.
4. **Wellness Dashboard**: A dedicated dashboard featuring analytics and AI-generated progress summaries based on user mood tracking.
5. **Anonymous Peer-to-Peer Chat**: Users can connect with others anonymously for supportive real-time text conversations via WebSockets.
6. **In-App Voice Calling**: Secure, private WebRTC-based voice calling for deeper peer support directly within the browser.

---

## Project Structure
```text
MindMate-AI/
│
├── main.py                 # Main backend server (FastAPI)
├── app.py                  # (Legacy) Streamlit UI
├── requirements.txt        # Python backend dependencies
├── pyproject.toml          # Project metadata
├── setup.py                # Setup script
├── .env                    # Environment variables (API keys)
├── README.md               # Project documentation
│
├── config/
│   └── config.yaml         # Configuration settings
│
├── frontend/               # Modern React Frontend (Vite + Tailwind)
│   ├── package.json        # Frontend dependencies
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── vite.config.js
│   ├── index.html
│   ├── src/                # React components and assets
│   └── public/
│
├── logs/
│   └── mindmate.log        # Application logs
│
├── research/
│   └── research.ipynb      # Research and prototyping notebook
│
├── src/
│   └── MindMateAI/
│       ├── Agents/         # LangGraph Agent nodes
│       ├── Workflow/       # Core workflow definitions
│       ├── tools/          # LangChain tools for agents
│       ├── utils/          # Common utilities and LLM loaders
│       └── logger/         # Logging setup
│
└── templates/              # (Legacy) Vanilla HTML/JS UI
    └── index.html
```

---

## Agents & Tools
### Workflow (`src/MindMateAI/Workflow/`)
- **workflow.py**: Central workflow logic that orchestrates the sequence of agents using LangGraph.

### Agents (`src/MindMateAI/Agents/`)
- **emotion_analysis_agent.py**: Analyzes the emotional content of the query.
- **cbt_agent.py**: Provides CBT-based therapeutic responses.
- **ethical_guardian_agent.py**: Checks for ethical compliance and safety.
- **writer_agent.py**: Formats the final output for the user.
- **mental_health_state.py**: Defines the state schema passed between agents.

### Tools (`src/MindMateAI/tools/`)
- **web_search_tool.py**: Enables web search for additional information.

### Utilities (`src/MindMateAI/utils/`)
- **model_loader.py**: Loads and configures the LLM (e.g., Groq, OpenAI).
- **common.py**: Shared utility functions.

---

## UI/Frontend
- **`frontend/` (Primary UI)**: A modern, immersive full-screen React application built with Vite. It features an editorial-grade design (Cormorant Garamond, DM Sans), Clerk authentication, a Wellness Dashboard, and WebRTC integration for secure peer-to-peer communication.
- **`templates/index.html` (Legacy)**: Previous robust vanilla HTML/JS chat interface.
- **`app.py` (Legacy)**: Streamlit-based UI for quick prototyping workflows. 

---

## Backend/API
- **`main.py`**: Main backend server built with FastAPI. Handles REST requests (`/query`, `/feedback`), orchestrates the LangGraph agent workflow, and runs WebSocket endpoints for anonymous peer matching and WebRTC signaling.
- **`config/config.yaml`**: Stores application configuration settings natively.
- **`.env`**: (Ignored in git) Houses sensitive API keys to power the LLM and search functionalities.

---

## Setup & Installation

### 1. Backend Setup
1. **Clone the repository:**
   ```bash
   git clone https://github.com/Nithin218/MindMate-AI.git
   cd MindMate-AI
   ```
2. **Create a virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure environment:**
   - Ensure you have a `.env` file in the root directory providing necessary API credentials based on the LLM currently loaded (e.g., `GROQ_API_KEY`, `OPENAI_API_KEY`).
   - Edit `config/config.yaml` with any other specific settings as needed.
5. **Run the backend server:**
   ```bash
   uvicorn main:app --reload
   ```
   *The backend will be available at `http://localhost:8000` or `http://127.0.0.1:8000`.*

### 2. Frontend Setup
1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```
2. **Install Node dependencies:**
   ```bash
   npm install
   ```
3. **Run the development server:**
   ```bash
   npm run dev
   ```
4. **Access the Application:**
   - Open your browser and navigate to the local URL provided by Vite (typically `http://localhost:5173`).

---

## Contributors
- **Likith and team**: Full-stack development, agent design, workflow orchestration, frontend/UI design, and user experience.

This project was developed by Likith and team, focusing on the robust backend architecture, LLM agents, data workflow logic, and building the responsive frontend UI with modern React and LangChain toolsets.

---

## License
See [LICENSE](LICENSE) for details.

---

*Thank you for using MindMateAI!*