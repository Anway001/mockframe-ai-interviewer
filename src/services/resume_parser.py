import io
from pypdf import PdfReader
from docx import Document


def extract_resume_text(uploaded_file) -> str:
    name = (uploaded_file.name or "resume").lower()
    data = uploaded_file.getvalue()

    if len(data) > 5 * 1024 * 1024:
        raise ValueError("Resume exceeds the 5 MB size limit.")

    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif name.endswith(".docx"):
        document = Document(io.BytesIO(data))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        raise ValueError("Unsupported file type. Upload a PDF or DOCX resume.")

    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(text) < 40:
        raise ValueError("Could not extract enough text from the resume.")
    return text[:30000]
