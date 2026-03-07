"""CV RAG service: load PDF, embed chunks, answer questions with a local LLM."""

from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from transformers import pipeline


def _load_pdf_documents(pdf_path: str):
    """Load PDF into LangChain documents. Use PyMuPDF if PyPDF fails (e.g. IndirectObject bug)."""
    try:
        loader = PyPDFLoader(pdf_path)
        docs = loader.load()
        if docs:
            return docs
    except (TypeError, ValueError) as e:
        err_msg = str(e).lower()
        if "indirectobject" in err_msg or "unsupported operand" in err_msg:
            pass  # Fall back to PyMuPDF
        else:
            raise
    loader = PyMuPDFLoader(pdf_path)
    return loader.load()


class CVRAGService:
    """Load a CV PDF, build a vector store, and answer questions via RAG."""

    def __init__(
        self,
        pdf_path: str | Path,
        *,
        persist_directory: str | Path | None = None,
        chunk_size: int = 500,
        chunk_overlap: int = 80,
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        gen_model: str = "google/flan-t5-base",
        gen_max_length: int = 200,
    ):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.is_file():
            raise FileNotFoundError(f"PDF not found: {self.pdf_path}")

        self._persist_directory = str(persist_directory) if persist_directory else None
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._embedding_model = embedding_model
        self._gen_model = gen_model
        self._gen_max_length = gen_max_length

        self._vectorstore: Chroma | None = None
        self._gen = None
        self._gen_failed = False  # Skip loading model after OOM or error

    def load(self) -> None:
        """Load PDF, split into chunks, build vector store. Generator is loaded on first query (lazy)."""
        docs = _load_pdf_documents(str(self.pdf_path))
        if not docs:
            raise ValueError(
                "PDF could not be read or has no extractable text. "
                "Try a text-based PDF (not only images)."
            )
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._chunk_size,
            chunk_overlap=self._chunk_overlap,
        )
        chunks = splitter.split_documents(docs)
        if not chunks:
            raise ValueError("PDF produced no text chunks. Try a different PDF.")

        embeddings = HuggingFaceEmbeddings(model_name=self._embedding_model)
        self._vectorstore = Chroma.from_documents(
            chunks,
            embeddings,
            persist_directory=self._persist_directory,
        )
        # Generator (T5) is loaded on first query to avoid OOM during ingest

    def _ensure_generator(self) -> bool:
        """Load the T5 generator on first use. Returns False if loading failed (use retrieval-only)."""
        if self._gen is not None:
            return True
        if self._gen_failed:
            return False
        try:
            print("Loading generator model (first question)...")
            self._gen = pipeline(
                "text2text-generation",
                model=self._gen_model,
                max_length=self._gen_max_length,
                do_sample=False,
                temperature=0,
            )
            print("Model loaded.")
            return True
        except Exception:
            self._gen_failed = True
            return False

    def _answer_from_context_only(self, context: str) -> str:
        """Return an answer using only retrieved context (no LLM)."""
        if not context or not context.strip():
            return "No relevant information found in the CV."
        return ("Based on the CV:\n\n" + context.strip())[:800]

    def query(self, question: str, k: int = 3, max_answer_length: int = 150) -> str:
        """Answer a question using retrieved CV context, and the generator if it loaded."""
        if self._vectorstore is None:
            raise RuntimeError("Call load() before query().")

        docs = self._vectorstore.similarity_search(question, k=k)
        context = "\n".join(d.page_content[:300] for d in docs)

        if not self._ensure_generator():
            return self._answer_from_context_only(context)

        prompt = f"""Context: {context}

Question: {question}

Answer:"""

        result = self._gen(
            prompt,
            max_length=max_answer_length,
            do_sample=False,
        )
        answer = (result[0]["generated_text"] or "").strip()

        if "Answer:" in answer:
            answer = answer.split("Answer:")[-1].strip()
        if "Question:" in answer:
            answer = answer.split("Question:")[0].strip()

        if (
            not answer
            or len(answer) < 10
            or "instruction" in answer.lower()
        ):
            return self._answer_from_context_only(context)

        return answer
