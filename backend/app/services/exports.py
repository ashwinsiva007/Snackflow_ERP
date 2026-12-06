import csv
from io import BytesIO, StringIO
from typing import Any, Sequence

from fastapi.responses import StreamingResponse
from openpyxl import Workbook

from app.services.pdf import generate_table_report_pdf


def export_tabular_response(
    *,
    fmt: str,
    filename_base: str,
    title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    json_payload: Any,
) -> Any:
    """Return JSON payload directly or stream CSV / XLSX / PDF export."""
    fmt_norm = fmt.lower()
    if fmt_norm == "json":
        return json_payload

    if fmt_norm == "csv":
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([str(v) if v is not None else "" for v in row])
        return StreamingResponse(
            iter([buf.getvalue().encode("utf-8")]),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="{filename_base}.csv"'
            },
        )

    if fmt_norm == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = filename_base[:31]
        ws.append(list(headers))
        for row in rows:
            ws.append([str(v) if v is not None else "" for v in row])
        out = BytesIO()
        wb.save(out)
        out.seek(0)
        return StreamingResponse(
            out,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="{filename_base}.xlsx"'
            },
        )

    if fmt_norm == "pdf":
        str_rows = [[str(v) if v is not None else "" for v in row] for row in rows]
        pdf_bytes = generate_table_report_pdf(title=title, headers=headers, rows=str_rows)
        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{filename_base}.pdf"'
            },
        )

    raise ValueError(f"Unsupported export format '{fmt}'. Use json, csv, xlsx, or pdf.")
