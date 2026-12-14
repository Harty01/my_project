# Employee Policy RAG Assistant

## Project Overview

This project is a Retrieval-Augmented Generation (RAG) assistant that answers employee questions using company policy documents.

The assistant retrieves relevant information from the policy documents and generates answers with citations. If the documents do not contain the requested information, it returns a refusal instead of guessing.

## Technologies Used

- Python
- FastAPI
- LangChain
- ChromaDB
- FastEmbed
- Groq LLM

## Project Structure

- `app.py` - Main RAG application and REST API.
- `documents/` - Company policy documents.
- `chroma_db/` - Vector database.
- `test_questions.csv` - 15 assessment test questions.
- `results.csv` - Actual assistant test results.
- `evaluate.py` - Evaluation script.
- `evaluation_report.md` - Summary of evaluation results.
- `API_CONTRACT.md` - API documentation.
- `requirements.txt` - Project dependencies.
- `.env.example` - Example environment variable configuration.

## Setup Instructions

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install the dependencies:

   `pip install -r requirements.txt`

4. Create a `.env` file using `.env.example` as a guide.
5. Add your Groq API key to the `.env` file.

## Running the Application

Start the FastAPI application:

`uvicorn app:app --reload --port 8000`

Open the API documentation at:

`http://localhost:8000/docs`

## API Endpoints

- `GET /health` - Checks whether the API is running.
- `POST /ask` - Accepts an employee question and returns an answer with citations or a refusal.

See `API_CONTRACT.md` for request and response examples.

## Evaluation

The assistant was tested using the 15 questions provided in the assessment.

- Correct answers: 11
- Correct refusals: 3
- Failures: 1

See `results.csv` for the test results and `evaluation_report.md` for the failure analysis.