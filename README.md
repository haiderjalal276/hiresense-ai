# HireSense

HireSense is a resume analysis web app with a FastAPI backend and a Vite/React frontend. It extracts resume text, predicts a resume category, identifies skills, and can recommend jobs when API keys are configured.

## Project Structure

```text
backend/   FastAPI API, resume parsing, skill extraction, model training
frontend/  React + Vite user interface
```

## Requirements

- Python 3.10+
- Node.js 18+
- npm

## Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

The backend runs at `http://127.0.0.1:8000`.

Optional API keys can be added to `backend/.env`:

```text
GEMINI_API_KEY=your_gemini_api_key_here
OPENWEBNINJA_API_KEY=your_openwebninja_api_key_here
```

## Frontend Setup

Open a second terminal:

```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```

The frontend runs at `http://127.0.0.1:5173`.

## Training The Model

The training script looks for a CSV file with `Resume_str` and `Category` columns:

```bash
cd backend
python train_model.py
```

Local datasets and trained model files are ignored by Git because they can be large or regenerated. Keep `Resume.csv` locally, or share it separately if another developer needs to train the model.

## GitHub Push

After connecting your empty GitHub repo as `origin`, push with:

```bash
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git branch -M main
git add .
git commit -m "Initial commit"
git push -u origin main
```

If `origin` already exists, update it instead:

```bash
git remote set-url origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
```
