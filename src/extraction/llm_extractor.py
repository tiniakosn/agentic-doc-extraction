import os
import time

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

from src.extraction.llm_client import get_llm, unwrap_structured
from src.extraction.prompts import EXTRACTION_RULES, TEXT_MODALITY_NOTE

from src.schemas.page_extraction import PageExtraction


MODEL = "qwen/qwen3.8-27b"


def extract_from_text(
    text: str,
    model: str = MODEL,
    feedback: str | None = None,
) -> PageExtraction:
    """Structured extraction from OCR or digital text.

    If feedback is given (reflection), it describes errors of the previous
    attempt and is added to the prompt before the document text.
    """

    if not text.strip():
        raise ValueError("Cannot extract from empty text")

    load_dotenv(dotenv_path=".env")

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("Missing GROQ_API_KEY")

    llm = get_llm(
        model_name=model,
        temperature=0,
        max_retries=4,
    ).with_structured_output(
        PageExtraction,
        method="json_mode",
        include_raw=True,
    )

    prompt = EXTRACTION_RULES + TEXT_MODALITY_NOTE + "\n\n"

    if feedback:
        prompt += f"ΔΙΟΡΘΩΣΗ ΠΡΟΗΓΟΥΜΕΝΗΣ ΠΡΟΣΠΑΘΕΙΑΣ:\n{feedback}\n\n"

    prompt += f"DOCUMENT TEXT:\n{text}"

    start = time.perf_counter()
    result = llm.invoke([HumanMessage(content=prompt)])
    latency = time.perf_counter() - start

    return unwrap_structured(
        result,
        PageExtraction,
        call_type="text_extraction",
        model=model,
        latency_s=latency,
        extra={"input_chars": len(text), "reflection": bool(feedback)},
    )