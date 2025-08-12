import pandas as pd
import pdfplumber
import camelot
from rapidfuzz import fuzz
import io
import os

class PDFTableExtractor:
    def __init__(self, file_path: str):
        self.file_path = file_path

    def extract_tables_pdfplumber(self) -> list:
        dfs = []
        try:
            with pdfplumber.open(self.file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables()
                    for table in tables:
                        if table and len(table) > 1:
                            headers = table[0]
                            unique_headers = []
                            seen = {}
                            for col in headers:
                                seen[col] = seen.get(col, 0) + 1
                                unique_headers.append(col if seen[col] == 1 else f"{col}_{seen[col]}")
                            df = pd.DataFrame(table[1:], columns=unique_headers)
                            df["Page"] = page_num
                            dfs.append(df)
            return dfs
        except Exception:
            return []

    def extract_tables_unstructured(self) -> list:
        try:
            from unstructured.partition.pdf import partition_pdf
        except ImportError:
            return []
        try:
            elements = partition_pdf(filename=self.file_path)
            tables = [el for el in elements if el.category == "Table"]
            dfs = []
            for table in tables:
                html = getattr(table.metadata, "text_as_html", None)
                if html:
                    try:
                        df = pd.read_html(html)[0]
                        dfs.append(df)
                    except Exception:
                        pass
            return dfs
        except Exception:
            return []

    def extract_tables_camelot(self) -> list:
        dfs = []
        try:
            tables = camelot.read_pdf(self.file_path, pages='all', flavor='stream')
            for table in tables:
                df = table.df
                if df.shape[0] < 2:
                    continue
                header = df.iloc[0].tolist()
                rows = df.iloc[1:].values.tolist()
                df_clean = pd.DataFrame(rows, columns=header)
                dfs.append(df_clean)
            return dfs
        except Exception:
            return []

    def extract_all_tables(self) -> list:
        dfs = self.extract_tables_pdfplumber()
        if dfs:
            return dfs
        dfs = self.extract_tables_unstructured()
        if dfs:
            return dfs
        dfs = self.extract_tables_camelot()
        return dfs


def headers_similar(h1, h2, threshold=80):
    if len(h1) != len(h2):
        return False
    ratios = [fuzz.ratio(str(a).lower(), str(b).lower()) for a, b in zip(h1, h2)]
    avg_ratio = sum(ratios) / len(ratios)
    return avg_ratio >= threshold


def group_and_merge_tables(dfs):
    groups = []
    for df in dfs:
        header = list(df.columns)
        found = False
        for i, group in enumerate(groups):
            if headers_similar(header, list(group.columns)):
                
                merged = pd.concat([group, df], ignore_index=True)
                groups[i] = merged
                found = True
                break
        if not found:
            groups.append(df)
    return groups


def tables_to_csv_bytes(dfs):
    output = io.StringIO()
    for i, df in enumerate(dfs):
        output.write(f"[ Table {i + 1} ]\n")
        df.to_csv(output, index=False)
        if i < len(dfs) - 1:
            output.write(f"\n--- End of Table {i + 1} ---\n\n")
    return output.getvalue().encode('utf-8')
