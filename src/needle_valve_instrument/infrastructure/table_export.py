import csv
import getpass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

EXCEL_SUFFIX = ".xlsx"
SHEET_TITLE = "Corridas"
MINIMUM_COLUMN_WIDTH = 8


def export_table(path, headers, rows, delimiter):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix.lower() == EXCEL_SUFFIX:
        _write_excel(target, headers, rows)
    else:
        _write_csv(target, headers, rows, delimiter)


def _write_csv(target, headers, rows, delimiter):
    with open(target, "w", newline="", encoding="utf-8-sig") as table_file:
        writer = csv.writer(table_file, delimiter=delimiter)
        writer.writerow(headers)
        writer.writerows([_csv_value(value, delimiter) for value in row] for row in rows)


def _csv_value(text, delimiter):
    if delimiter == "," and _number(text) is not None:
        return text.replace(",", ".")
    return text


def _write_excel(target, headers, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET_TITLE
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append([_excel_value(value) for value in row])
    for index, header in enumerate(headers, start=1):
        width = max([len(header), *(len(row[index - 1]) for row in rows), MINIMUM_COLUMN_WIDTH])
        sheet.column_dimensions[sheet.cell(1, index).column_letter].width = width + 2
    author = getpass.getuser()
    workbook.properties.creator = author
    workbook.properties.lastModifiedBy = author
    workbook.save(target)


def _excel_value(text):
    number = _number(text)
    return text if number is None else number


def _number(text):
    cleaned = text.strip().replace(",", ".")
    if cleaned.lstrip("-").isdigit():
        return int(cleaned)
    try:
        return float(cleaned)
    except ValueError:
        return None
