import base64
import os
import time

import pymupdf
from dotenv import load_dotenv

from src.extraction.llm_client import get_llm, unwrap_structured
from langchain_core.messages import HumanMessage

from src.schemas.page_extraction import PageExtraction
from src.extraction.llm_extractor import MODEL
from src.extraction.prompts import EXTRACTION_RULES, IMAGE_MODALITY_NOTE


def extract_from_image(
    pdf_path: str,
    page_number: int,
    model: str = MODEL,
    dpi: int = 150,
    feedback: str | None = None,
) -> PageExtraction:
    """Extract structured fields directly from a PDF page image."""

    load_dotenv(dotenv_path=".env")

    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("Missing GROQ_API_KEY")

    with pymupdf.open(pdf_path) as doc:
        if not 1 <= page_number <= len(doc):
            raise ValueError(f"Invalid page number: {page_number}")

        pix = doc[page_number - 1].get_pixmap(
            dpi=dpi,
            alpha=False,
        )

        image_bytes = pix.tobytes("png")

    image_b64 = base64.b64encode(
        image_bytes
    ).decode("ascii")

    llm = get_llm(
        model_name=model,
        temperature=0,
        max_retries=4,
    ).with_structured_output(
        PageExtraction,
        method="json_mode",
        include_raw=True,
    )

    prompt = (
        "Ανάλυσε τη συγκεκριμένη σελίδα ελληνικού δημόσιου εγγράφου. "
        + EXTRACTION_RULES
        + IMAGE_MODALITY_NOTE
    )

    if feedback:
        prompt += f"\n\nΔΙΟΡΘΩΣΗ ΠΡΟΗΓΟΥΜΕΝΗΣ ΠΡΟΣΠΑΘΕΙΑΣ:\n{feedback}"

    message = HumanMessage(
        content=[
            {
                "type": "text",
                "text": prompt,
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{image_b64}",
                },
            },
        ]
    )

    start = time.perf_counter()
    result = llm.invoke([message])
    latency = time.perf_counter() - start

    return unwrap_structured(
        result,
        PageExtraction,
        call_type="vlm_extraction",
        model=model,
        latency_s=latency,
        extra={"pdf": os.path.basename(pdf_path), "page": page_number, "dpi": dpi, "reflection": bool(feedback)},
    )