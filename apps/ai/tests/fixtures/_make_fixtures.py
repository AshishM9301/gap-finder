"""Generate the small parser fixtures (run once, committed): < 1 MB total."""

from pathlib import Path

import docx
import pymupdf

FIXTURES = Path(__file__).resolve().parent


def text_pdf() -> None:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 100), "EXPERIENCE", fontsize=24)
    page.insert_text((72, 140), "Python backend engineer", fontsize=14)
    page.insert_text((72, 160), "Built APIs with PostgreSQL and Redis.", fontsize=14)
    page2 = document.new_page()
    page2.insert_text((72, 100), "SKILLS", fontsize=24)
    page2.insert_text((72, 140), "FastAPI SQLAlchemy Alembic Docker", fontsize=14)
    document.save(FIXTURES / "sample_text.pdf")
    document.close()


def scanned_pdf() -> None:
    source = pymupdf.open()
    page = source.new_page(width=480, height=220)
    page.insert_text((24, 60), "SCANNED SAMPLE", fontsize=24)
    page.insert_text((24, 110), "John Doe Python PostgreSQL", fontsize=16)
    pixmap = page.get_pixmap(dpi=150)
    image = pixmap.tobytes("jpg", jpg_quality=70)
    width, height = page.rect.width, page.rect.height
    source.close()

    document = pymupdf.open()
    target = document.new_page(width=width, height=height)
    target.insert_image(target.rect, stream=image)
    document.save(FIXTURES / "sample_scanned.pdf")
    document.close()


def sample_docx() -> None:
    document = docx.Document()
    document.add_paragraph("SUMMARY")
    document.add_paragraph("Data engineer with eight years of experience.")
    document.add_paragraph("SKILLS")
    document.add_paragraph("Python, SQL, Airflow, dbt.")
    document.save(FIXTURES / "sample.docx")


def sample_txt() -> None:
    (FIXTURES / "sample.txt").write_text("Plain text resume\nPython and Redis\n", encoding="utf-8")


if __name__ == "__main__":
    FIXTURES.mkdir(parents=True, exist_ok=True)
    text_pdf()
    scanned_pdf()
    sample_docx()
    sample_txt()
    for path in sorted(FIXTURES.iterdir()):
        print(path.name, path.stat().st_size)
