# 🚀 Apex Resume Studio

An enterprise-grade AI career platform and ATS intelligence studio. Features algorithmic ATS simulation for top-tier tech companies, automated job description extraction, AI-powered resume rewriting via NVIDIA NIM, interview coaching, and developer portfolio analysis. Built with FastAPI and React 19.

[![CI](https://github.com/nfsprogramming/Apex-Resume-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/nfsprogramming/Apex-Resume-Studio/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI: 0.100+](https://img.shields.io/badge/FastAPI-0.100+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React: 19](https://img.shields.io/badge/React-19-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![Vite: 8](https://img.shields.io/badge/Vite-8-646CFF.svg?logo=vite&logoColor=white)](https://vite.dev/)
[![TailwindCSS: 3.4](https://img.shields.io/badge/TailwindCSS-3.4-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)

---

## 🌟 Implemented Features

Apex Resume Studio integrates 12 specialized career intelligence modules into a responsive dashboard with a cyber-dark aesthetic:

### 🧠 Core Analysis & Optimization
- **Deep Resume Analysis**: PDF document extraction (`pypdf`), keyword identification, ATS compatibility scoring, and contextual proficiency metrics.
- **Enterprise ATS Simulator**: Algorithmic scoring mimicking screening filters of major tech companies (Google, Amazon, Meta, Apple, Microsoft) with keyword density breakdown and length validation.
- **AI Resume Optimizer**: Rewrites professional summaries and bullet points against specific job requirements using NVIDIA NIM (`meta/llama-3.1-70b-instruct`).
- **Job Description Auto-Fetcher**: Scrapes and parses job requirements directly from job posting URLs using BeautifulSoup4 and requests.

### 🎓 Learning & Interview Preparation
- **STAR Interview Coach**: Generates role-specific technical and behavioral questions categorized by difficulty, with structured AI model answers following the STAR format.
- **Personalized Learning Path**: Auto-generates structured skill roadmaps with curated courses and resources to bridge resume skill gaps.
- **Smart Project Recommendations**: Recommends hands-on portfolio projects designed to demonstrate missing technical proficiencies.

### 💼 Portfolio & Verification Tools
- **Resume Intelligence Suite**: Audits claim credibility, analyzes soft skill evidence (Leadership, Teamwork, Problem Solving, Adaptability), evaluates sentiment/subjectivity via TextBlob, and visualizes section weight.
- **GitHub Portfolio Analyzer**: Connects to the GitHub API via PyGithub to evaluate public repositories, top programming languages, and contribution patterns.
- **LinkedIn Profile Sync**: Compares resume text with exported LinkedIn profile data to surface gaps, date discrepancies, or missing achievements.
- **Student Career Coach**: Tailored mode for students, interns, and early-career candidates, weighting potential, coursework, and personal projects over commercial tenure.
- **Resume Version Vault**: Manage and switch between tailored versions of resumes across applications.

---

## 🛠️ Architecture & Tech Stack

```
Apex-Resume-Studio/
├── app_utils/            # LLM interface & NVIDIA NIM client wrapper
├── backend/              # FastAPI REST API application & security middleware
├── config.py             # Global application configuration & ATS keyword dictionaries
├── frontend/             # React 19 SPA (Vite, Tailwind CSS, React Router v7, Nginx)
├── modules/              # Core business logic & AI processing engines
├── tests/                # Automated backend unit & security test suite
├── Dockerfile.backend    # Multi-stage non-root production backend image
├── docker-compose.yml    # Full-stack production orchestration
├── .dockerignore         # Docker build context exclusions
├── Procfile              # Production Gunicorn process declaration
└── render.yaml           # Infrastructure-as-code deployment specification
```

### Backend
- **Framework**: FastAPI (Gunicorn + Uvicorn workers in production)
- **Language**: Python 3.10+ (tested on Python 3.12)
- **AI / LLM**: NVIDIA NIM API (`meta/llama-3.1-70b-instruct`) via OpenAI client
- **PDF Processing**: pypdf
- **NLP & Analysis**: TextBlob, Pandas
- **APIs & Scraping**: PyGithub, BeautifulSoup4, Requests
- **Security**: SSRF-hardened URL fetcher, PDF magic-byte/size/page validation, per-IP rate limiting, strict CORS allowlist, and security headers

### Frontend
- **Framework**: React 19 + Vite 8
- **Styling**: Tailwind CSS 3.4 (Midnight Slate dark theme, cyan accents, glassmorphism)
- **Routing**: React Router v7
- **Linter**: Oxlint
- **Icons**: Google Material Symbols Outlined

---

## 📋 Prerequisites

- **Python**: Version 3.10 or higher
- **Node.js**: Version 18.0 or higher (Node 20+ recommended)
- **NVIDIA NIM API Key**: Required for AI-powered rewriting, interview coaching, and project suggestions ([Get a free key from NVIDIA Build](https://build.nvidia.com/)).
- **GitHub Token** *(Optional)*: Recommended for higher rate limits on GitHub portfolio analysis.

---

## 🚀 Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/nfsprogramming/Apex-Resume-Studio.git
cd Apex-Resume-Studio
```

### 2. Backend Setup
1. Create and activate a virtual environment (recommended):
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` to supply your API credentials:
   ```ini
   NVIDIA_API_KEY=your_nvidia_nim_api_key_here
   GITHUB_TOKEN=your_optional_github_token_here
   ```
4. Start the FastAPI server (development):
   ```bash
   python -m uvicorn backend.main:app --reload --port 8000
   ```
   Set `ENABLE_API_DOCS=true` in `.env` if you want Swagger UI at `http://localhost:8000/docs`.

### 3. Frontend Setup
1. In a separate terminal, navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Configure environment variables (optional for default `http://localhost:8000`):
   ```bash
   cp .env.example .env
   ```
4. Start the Vite development server:
   ```bash
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

---

## 🧪 Testing & Validation

### Backend Unit Tests
Run the unit test suite covering ATS simulation, skill analysis, soft skill detection, and API health endpoints:
```bash
python -m unittest discover -s tests
```

### Frontend Linting & Build
Validate frontend code standards and compile production assets:
```bash
cd frontend
npm run lint
npm run build
```

---

## 🐳 Docker (Recommended)

Run the entire stack (Nginx + React frontend and Gunicorn + FastAPI backend) using Docker alone, with no local Python or Node.js installation required:

1. Create your environment file:
   ```bash
   cp .env.example .env
   ```
   Add your `NVIDIA_API_KEY` (and optional `GITHUB_TOKEN`) to `.env`.
2. Build and start the containers:
   ```bash
   docker compose up --build -d
   ```
3. Open **http://localhost:3000** in your browser.

Useful Docker commands:
- **View logs**: `docker compose logs -f`
- **Stop containers**: `docker compose down`
- **Reset persistent data**: `docker compose down -v`
- **Scan images for vulnerabilities**: `docker scout quickview` (or `trivy image apex-resume-studio-backend:latest`)

---

## 📦 Production Deployment

### Cloud Platforms

#### Backend (Render / Railway / Heroku)
The repository includes a ready-to-use `render.yaml` specification and `Procfile`:
```yaml
buildCommand: pip install -r requirements.txt
startCommand: cd backend && gunicorn -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120
```
Set `NVIDIA_API_KEY`, `GITHUB_TOKEN`, and `ALLOWED_ORIGINS` in your platform's environment variables.

#### Frontend (Vercel / Netlify / Cloudflare Pages)
`frontend/vercel.json` is pre-configured with client-side SPA routing rewrites:
```bash
# Build command:
npm run build
# Output directory:
dist
```
Set `VITE_API_BASE_URL` to your production backend URL (e.g. `https://your-api.onrender.com`).

---

## ⚠️ Known Limitations

- **PDF Parsing**: `pypdf` extracts text from standard digital PDFs; scanned/image-only PDFs require an external OCR pre-processor.
- **LLM Rate Limits**: NVIDIA NIM developer tier includes rate quotas. Ensure an active key is present in `.env`.
- **Live JD Scraping**: Some job platforms (e.g., LinkedIn gated postings) require login sessions; in such cases, paste the raw job description text directly.

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:
1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/amazing-feature`.
3. Commit your changes: `git commit -m "Add amazing feature"`.
4. Ensure tests and lint pass: `python -m unittest discover -s tests && cd frontend && npm run lint && npm run build`.
5. Push to your branch and submit a Pull Request.

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
