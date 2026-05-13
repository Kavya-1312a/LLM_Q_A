import pdfplumber
import os

def load_pdf(file_path):
    text = ""

    with pdfplumber.open(file_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            text += f"\n\n[Page {page_number}]\n{page_text}"

    return [{
        "text": text,
        "source": os.path.basename(file_path)
    }]

def load_all_pdfs(folder_path):
    documents = []

    for file in os.listdir(folder_path):
        if file.endswith(".pdf"):
            file_path = os.path.join(folder_path, file)
            documents.extend(load_pdf(file_path))

    return documents