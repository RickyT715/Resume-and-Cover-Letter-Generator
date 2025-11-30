# Resume & Cover Letter Generator

An automated system that generates tailored resumes and cover letters using Google's Gemini 3 Pro API. Features a modern React frontend with real-time progress tracking via WebSocket.

## Features

- **AI-Powered Generation**: Uses Gemini 3 Pro to create tailored LaTeX resumes and professional cover letters
- **Multi-Task Support**: Run multiple generation tasks simultaneously
- **Real-Time Progress**: WebSocket-based live updates showing each step's progress
- **Smart Retry Logic**: LaTeX compilation retries with error feedback to fix issues automatically
- **Modern UI**: Clean React interface with task management sidebar

## Architecture

```
┌─────────────────────┐     WebSocket      ┌─────────────────────┐
│    React Frontend   │◄──────────────────►│   FastAPI Backend   │
│  (Task Management)  │     REST API       │  (Task Processing)  │
└─────────────────────┘                    └──────────┬──────────┘
                                                      │
                                           ┌──────────▼──────────┐
                                           │   Gemini 3 Pro API  │
                                           │   LaTeX Compiler    │
                                           │   PDF Generation    │
                                           └─────────────────────┘
```

## Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- **LaTeX** (texlive-latex-base, texlive-fonts-recommended, texlive-latex-extra)
- **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/)

## Installation

### 1. Install System Dependencies

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install texlive-latex-base texlive-fonts-recommended texlive-latex-extra
```

**macOS:**
```bash
brew install --cask mactex
```

**Windows:**
Download and install [MiKTeX](https://miktex.org/)

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

## Running the Application

### Development Mode

**Terminal 1 - Backend:**
```bash
cd backend
source venv/bin/activate
python main.py
# or: uvicorn main:app --reload --port 8000
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

Access the application at: **http://localhost:5173**

### Production Mode

```bash
# Build frontend
cd frontend
npm run build

# Run backend (serves static files)
cd ../backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Usage

1. **Create a Task**: Click "Add Task" in the sidebar
2. **Paste Job Description**: Copy and paste the job description into the text area
3. **Start Generation**: Click "Start Task" to begin
4. **Monitor Progress**: Watch real-time progress updates for each step
5. **Download Files**: Once complete, download the generated resume and cover letter PDFs

## Task Processing Steps

1. **Generate Resume**: Gemini 3 creates a tailored LaTeX resume
2. **Compile LaTeX**: Convert LaTeX to PDF (with smart retry on errors)
3. **Extract Text**: Read resume content for cover letter context
4. **Generate Cover Letter**: Create personalized cover letter
5. **Create PDF**: Format cover letter as PDF

## Retry Logic

The LaTeX compilation uses intelligent retry logic:
- **Attempt 1**: Try compiling the original LaTeX
- **Attempts 2-3**: If failed, regenerate LaTeX with error feedback to fix issues

## Output Files

Generated files are saved in the `backend/output/` directory:
- `resume_task_N.pdf` - Generated resume
- `cover_letter_task_N.pdf` - Generated cover letter

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/tasks` | Create new task |
| GET | `/api/tasks` | List all tasks |
| GET | `/api/tasks/{id}` | Get task details |
| PUT | `/api/tasks/{id}/job-description` | Update job description |
| POST | `/api/tasks/{id}/start` | Start processing |
| GET | `/api/tasks/{id}/resume` | Download resume |
| GET | `/api/tasks/{id}/cover-letter` | Download cover letter |
| WS | `/ws` | WebSocket for real-time updates |

## Configuration

Edit `backend/.env`:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3-pro-preview  # Optional
```

## Troubleshooting

### "pdflatex not found"
Install LaTeX distribution (texlive or MiKTeX)

### WebSocket connection failed
Ensure backend is running on port 8000

### API rate limits
Gemini 3 Pro has rate limits; wait and retry if exceeded

## License

MIT License
