from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
import tempfile
import io
import uuid
import os
import shutil

from extractor import PDFTableExtractor, group_and_merge_tables, tables_to_csv_bytes

app = FastAPI(title="PDF Table Extractor API")

TEMP_DIR = "tmp"
os.makedirs(TEMP_DIR, exist_ok=True)


@app.post("/extract-tables/", summary="Extract tables from uploaded PDF")
async def extract_tables(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    file_id = str(uuid.uuid4())
    pdf_path = os.path.join(TEMP_DIR, f"{file_id}.pdf")
    csv_path = os.path.join(TEMP_DIR, f"{file_id}.csv")

    with open(pdf_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        extractor = PDFTableExtractor(pdf_path)
        dfs = extractor.extract_all_tables()
        if not dfs:
            raise HTTPException(status_code=404, detail="No tables found in PDF.")

        merged_groups = group_and_merge_tables(dfs)
        csv_bytes = tables_to_csv_bytes(merged_groups)

        with open(csv_path, "wb") as f:
            f.write(csv_bytes)

        return {
            "message": "Table extraction successful.",
            "file_id": file_id,
            "download_link": f"/download-csv/{file_id}"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(pdf_path):
            os.remove(pdf_path)


@app.get("/download-csv/{file_id}", summary="Download extracted CSV")
def download_csv(file_id: str):
    csv_path = os.path.join(TEMP_DIR, f"{file_id}.csv")
    if os.path.exists(csv_path):
        return FileResponse(csv_path, media_type="text/csv", filename=f"{file_id}.csv")
    else:
        raise HTTPException(status_code=404, detail="CSV file not found.")
