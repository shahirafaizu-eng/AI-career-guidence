from io import BytesIO
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ResumeFileError(Exception):
    pass


def extract_resume_text(filename, content, max_size):
    if not content or len(content) > max_size:
        raise ResumeFileError("Resume file must be smaller than 5 MB.")

    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix == "pdf":
        if not content.startswith(b"%PDF-"):
            raise ResumeFileError("The uploaded file is not a valid PDF.")
        try:
            reader = PdfReader(BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise ResumeFileError("Password-protected PDF files are not supported.")
            if len(reader.pages) > 50:
                raise ResumeFileError("Resume PDFs may contain no more than 50 pages.")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except (PdfReadError, ValueError) as error:
            raise ResumeFileError("The PDF could not be read. Check the file and try again.") from error
    elif suffix == "docx":
        if not content.startswith(b"PK\x03\x04"):
            raise ResumeFileError("The uploaded file is not a valid DOCX document.")
        try:
            with ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                if len(entries) > 1000 or sum(entry.file_size for entry in entries) > 20 * 1024 * 1024:
                    raise ResumeFileError("The DOCX document expands beyond the supported size.")
            document = Document(BytesIO(content))
            text_parts = [paragraph.text for paragraph in document.paragraphs]
            text_parts.extend(
                cell.text
                for table in document.tables
                for row in table.rows
                for cell in row.cells
            )
            text = "\n".join(text_parts)
        except (BadZipFile, PackageNotFoundError, ValueError) as error:
            raise ResumeFileError("The DOCX document could not be read. Check the file and try again.") from error
    else:
        raise ResumeFileError("Upload a PDF or DOCX resume.")

    text = text.strip()
    if not text:
        raise ResumeFileError("No readable text was found in the resume.")
    return text[:30000]
