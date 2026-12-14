import os
import re
import json
import uvicorn

from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from fastembed import TextEmbedding
from langchain_core.embeddings import Embeddings
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_chroma import Chroma
from langchain_groq import ChatGroq


# CONFIGURATION
load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
PORT = int(os.getenv("PORT", "8000"))

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = str(BASE_DIR / "chroma_db")
POLICY_DIR = BASE_DIR / "documents" / "policies"

if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is missing from .env")


# EMBEDDINGS
class FastEmbedEmbeddings(Embeddings):

    def __init__(self):
        self.model = TextEmbedding(
            model_name="BAAI/bge-small-en-v1.5"
        )

    def embed_documents(self, texts):
        return [v.tolist() for v in self.model.embed(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]


embeddings = FastEmbedEmbeddings()

db = Chroma(
    collection_name="employee_policies",
    embedding_function=embeddings,
    persist_directory=DB_DIR
)


# INDEX DOCUMENTS IF DATABASE IS EMPTY
def build_database():

    if db._collection.count() > 0:
        print("Existing ChromaDB collection found:",
              db._collection.count(), "chunks.")
        return

    documents = []

    for file in POLICY_DIR.glob("*.md"):
        text = file.read_text(encoding="utf-8")

        sections = re.split(
            r"(?m)^##\s+(\d+)\.\s*(.+)$", text
        )

        for i in range(1, len(sections), 3):
            number = sections[i]
            title = sections[i + 1]
            content = sections[i + 2].strip()

            if content:
                documents.append(
                    Document(
                        page_content=content,
                        metadata={
                            "doc_id": file.stem,
                            "section": number,
                            "title": title
                        }
                    )
                )

    if documents:
        db.add_documents(documents)

    print("Database created:", len(documents), "chunks.")


build_database()


# HYBRID RETRIEVAL
def retrieve_chunks(question):

    semantic = db.similarity_search_with_score(
        question, k=15
    )

    stored = db.get(
        include=["documents", "metadatas"]
    )

    synonyms = {
        "laptop": ["device", "computer", "equipment"],
        "lost": ["stolen", "missing", "report"],
        "gift": ["gifts", "hospitality", "supplier"],
        "keep": ["accept", "declare", "return"],
        "hotel": ["accommodation"],
        "approve": ["approval", "finance", "manager"],
        "claim": ["claims", "reimbursement", "expense"],
        "limit": ["maximum", "max", "allowance", "cap", "cost"],
    }

    words = set(re.findall(r"\b\w+\b", question.lower()))

    stopwords = {
        "what", "how", "many", "does", "do", "the",
        "is", "are", "a", "an", "of", "for", "to",
        "and", "in", "get", "receive", "can", "i",
        "my", "me", "who", "must", "should", "it"
    }

    words -= stopwords

    expanded_words = set(words)

    for word in words:
        expanded_words.update(synonyms.get(word, []))

    candidates = {}

    for doc, distance in semantic:
        key = (
            doc.metadata["doc_id"],
            doc.metadata["section"]
        )

        candidates[key] = [
            doc, 1 / (1 + distance)
        ]

    for content, metadata in zip(
        stored["documents"], stored["metadatas"]
    ):

        searchable = (
            content + " " +
            metadata.get("doc_id", "").replace("_", " ") +
            " " + metadata.get("title", "")
        ).lower()

        matched = sum(
            1 for word in expanded_words
            if word in searchable
        )

        if matched:
            key = (
                metadata["doc_id"],
                metadata["section"]
            )

            doc = Document(
                page_content=content,
                metadata=metadata
            )

            score = matched / max(len(expanded_words), 1) * 2

            old_score = candidates.get(key, [None, 0])[1]

            candidates[key] = [
                doc, max(score, old_score)
            ]

    ranked = sorted(
        candidates.values(),
        key=lambda item: item[1],
        reverse=True
    )

    return [item[0] for item in ranked[:8]]

# GROQ LLM
llm = ChatGroq(
    model=MODEL,
    groq_api_key=API_KEY,
    temperature=0,
    model_kwargs={
        "response_format": {"type": "json_object"}
    }
)

prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        You are an employee policy assistant.

        Answer using only the supplied policy documents.

        Every factual claim must have a citation.
        Never invent information or quotations.
        Use the exact document ID and section number.

        Return valid JSON with these exact fields:

        answered: boolean
        answer: string
        citations: array of objects.

        Every citation object MUST contain:
        doc_id: exact document filename without extension.
        section: exact section number as a string.
        quote: an exact quotation copied from the supplied policy context.

        Do not use "document". Use "doc_id".
        Only answer when the retrieved context directly contains the information requested by the question. Related information is not sufficient.

        For example:
        - Question: What is the maternity bonus?
        - Context: Birth mothers receive 16 weeks of maternity leave at full pay.
        - Correct behaviour: Refuse to answer because the context does not mention a maternity bonus.

        Never use related information to guess or infer an answer. If the exact requested information is not supported by the context, return answered=false and an empty citations list.

       Understand synonyms, paraphrased questions, and questions that ask about the practical application of a policy.

When a question asks what an employee should do, use the relevant policy rules to explain the required action. For example, if an employee asks whether they can keep a gift worth NGN 25,000, explain that gifts above NGN 15,000 must be declared to Compliance within 5 working days, and Compliance decides whether the gift may be kept, returned or donated.

Do not refuse when the retrieved context clearly provides the policy rule needed to answer the question.

However, never guess or invent information. If the retrieved context does not support the requested answer, return answered=false and an empty citations list.
"""
    ),
    (
        "human",
        "Question: {question}\n\nPolicy context:\n{context}"
    )
])

# CITATION CHECKING
def verify_citations(citations, documents):

    def clean_text(text):
        text = re.sub(r"\*\*|__|[*_`#>-]", "", text)
        return re.sub(r"\s+", " ", text).strip().lower()

    for citation in citations:
        found = False

        for doc in documents:
            if (
                citation.get("doc_id") == doc.metadata["doc_id"]
                and str(citation.get("section"))
                == str(doc.metadata["section"])
            ):
                quote = clean_text(citation.get("quote", ""))
                source = clean_text(doc.page_content)

                if quote and quote in source:
                    found = True
                    break

        if not found:
            return False

    return bool(citations)
# FASTAPI
app = FastAPI(title="Employee Policy RAG API")


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def check_question(cls, value):
        if not value.strip():
            raise ValueError("Question cannot be empty.")
        return value


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={"error": "Please provide a question between 1 and 1000 characters."}
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(request: QuestionRequest):

    try:
        question = request.question
        documents = retrieve_chunks(question)
        print("\nRETRIEVED DOCUMENTS:")
        for doc in documents:
            print(doc.metadata["doc_id"], doc.metadata["section"])
            print(doc.page_content)

        if not documents:
            return {
                "question": question,
                "answered": False,
                "answer": "The policy documents do not contain information about this.",
                "citations": []
            }

        context = "\n\n".join(
            f"Document: {doc.metadata['doc_id']}\n"
            f"Section: {doc.metadata['section']}\n"
            f"Content: {doc.page_content}"
            for doc in documents
        )

        response = (prompt | llm).invoke({
            "question": question,
            "context": context
        })

        result = json.loads(response.content)

        for citation in result.get("citations", []):
            citation["doc_id"] = citation.pop(
                "document", citation.get("doc_id", "")
            )

            if not citation.get("quote"):
                for doc in documents:
                    if (
                        doc.metadata["doc_id"] == citation["doc_id"]
                        and str(doc.metadata["section"]) == str(citation["section"])
                    ):
                        citation["quote"] = doc.page_content
                        break

        print("GROQ RESPONSE:", response.content)
        print("ANSWERED VALUE:", result.get("answered"))
        print("CITATIONS:", result.get("citations"))

        citation_valid = verify_citations(
            result.get("citations", []), documents
        )

        print("CITATIONS VALID:", citation_valid)

        if (
            result.get("answered") is not True
            or not citation_valid
        ):
            return {
                "question": question,
                "answered": False,
                "answer": "The policy documents do not contain information about this.",
                "citations": []
            }

        return {
            "question": question,
            "answered": True,
            "answer": result["answer"],
            "citations": result["citations"]
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process your question."
        )

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=PORT
    )
    
    
    
    