import io
import math
import os
import re
import tempfile
import unicodedata
import zipfile
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree


_OFFICE_NS = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_TABLE_NS = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
_TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_MAX_COLUMNS = 256
_MAX_REPEATED_ROWS = 10000
_GROUP_LABELS = {
    "parametres_generaux": "general",
    "parametres_principaux": "general",
    "general": "general",
    "parametres_avances": "advanced",
    "advanced": "advanced",
}

CATEGORIES = (
    {"slug": "wheels", "label": "Roues", "workbook": "wheelsData.ods"},
    {"slug": "trucks", "label": "Trucks", "workbook": "trucksData.ods"},
    {"slug": "board", "label": "Board", "workbook": "boardData.ods"},
    {"slug": "grip", "label": "Grip", "workbook": "gripData.ods"},
    {"slug": "bushings", "label": "Bushings", "workbook": "bushingsData.ods"},
    {"slug": "roulements", "label": "Roulements", "workbook": "roulementsData.ods"},
    {"slug": "semelles", "label": "Semelles", "workbook": "semellesData.ods"},
    {"slug": "footstops", "label": "Footstops", "workbook": "footstopsData.ods"},
    {"slug": "toestops", "label": "Toestops", "workbook": "toestopsData.ods"},
)


def _column_key(label):
    normalized = unicodedata.normalize("NFKD", label)
    ascii_label = "".join(character for character in normalized if not unicodedata.combining(character))
    key = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_label).strip("_").lower()
    if not key:
        raise ValueError(f"Nom de colonne invalide : {label!r}.")
    return key


def _paragraph_text(paragraph):
    parts = []
    for node in paragraph.iter():
        if node.tag == f"{{{_TEXT_NS}}}s":
            count = node.attrib.get(f"{{{_TEXT_NS}}}c", "1")
            parts.append(" " * int(count))
        elif node.tag == f"{{{_TEXT_NS}}}tab":
            parts.append("\t")
        elif node.tag == f"{{{_TEXT_NS}}}line-break":
            parts.append("\n")
        elif node.text:
            parts.append(node.text)
        if node.tail:
            parts.append(node.tail)
    return "".join(parts)


def _cell_value(cell):
    value_type = cell.attrib.get(f"{{{_OFFICE_NS}}}value-type")
    raw_value = cell.attrib.get(f"{{{_OFFICE_NS}}}value")
    if value_type in {"float", "currency", "percentage"}:
        if raw_value is None:
            return None
        value = float(raw_value)
        if not math.isfinite(value):
            raise ValueError("Une cellule contient une valeur numérique non finie.")
        return int(value) if value.is_integer() else value
    if value_type == "boolean":
        raw_boolean = cell.attrib.get(f"{{{_OFFICE_NS}}}boolean-value")
        if raw_boolean not in {"true", "false"}:
            raise ValueError("Une cellule contient une valeur booléenne invalide.")
        return raw_boolean == "true"
    if value_type in {"date", "time"}:
        return cell.attrib.get(f"{{{_OFFICE_NS}}}{value_type}-value")
    if value_type == "string":
        string_value = cell.attrib.get(f"{{{_OFFICE_NS}}}string-value")
        if string_value is not None:
            return string_value.strip()
    paragraphs = cell.findall(f"{{{_TEXT_NS}}}p")
    if paragraphs:
        text = "\n".join(_paragraph_text(paragraph) for paragraph in paragraphs).strip()
        return text or None
    return None


def _row_values(row):
    values = {}
    column = 0
    for cell in row:
        if cell.tag not in {
            f"{{{_TABLE_NS}}}table-cell",
            f"{{{_TABLE_NS}}}covered-table-cell",
        }:
            continue
        repeated = int(cell.attrib.get(f"{{{_TABLE_NS}}}number-columns-repeated", "1"))
        if repeated < 1:
            raise ValueError("Un classeur contient un nombre de colonnes répétées invalide.")
        value = _cell_value(cell)
        if value is not None:
            if repeated > _MAX_COLUMNS:
                raise ValueError("Une cellule non vide est répétée dans trop de colonnes.")
            for offset in range(repeated):
                values[column + offset] = value
        column += repeated
    return values


def _infer_field_type(values):
    present = [value for value in values if value is not None]
    if present and all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in present):
        return "number"
    if present and all(isinstance(value, bool) for value in present):
        return "boolean"
    return "text"


def _group_key(value):
    if not isinstance(value, str):
        return None
    return _GROUP_LABELS.get(_column_key(value))


def load_category_data(slug, database_directory):
    category = next((entry for entry in CATEGORIES if entry["slug"] == slug), None)
    if category is None:
        raise KeyError(f"Catégorie inconnue : {slug}.")

    workbook_path = Path(database_directory) / category["workbook"]
    if not workbook_path.is_file():
        raise FileNotFoundError(f"Classeur introuvable : {workbook_path.name}.")

    try:
        with zipfile.ZipFile(workbook_path) as workbook:
            content = ElementTree.fromstring(workbook.read("content.xml"))
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, KeyError) as error:
        raise ValueError(f"Impossible de lire {workbook_path.name} : {error}") from error

    spreadsheet = content.find(f"{{{_OFFICE_NS}}}body/{{{_OFFICE_NS}}}spreadsheet")
    sheets = spreadsheet.findall(f"{{{_TABLE_NS}}}table") if spreadsheet is not None else []
    if not sheets:
        raise ValueError(f"{workbook_path.name} ne contient aucune feuille.")

    rows = sheets[0].findall(f"{{{_TABLE_NS}}}table-row")
    row_values = [_row_values(row) for row in rows]
    first_header_index = next((index for index, values in enumerate(row_values) if values), None)
    if first_header_index is None:
        raise ValueError(f"{workbook_path.name} doit avoir des en-têtes en première ligne.")

    first_header = row_values[first_header_index]
    grouped_headers = _group_key(first_header.get(0)) == "general"
    if grouped_headers:
        if first_header_index != 0 or len(row_values) < 2:
            raise ValueError(f"{workbook_path.name} doit avoir les deux lignes de paramètres en tête.")
        advanced_header = row_values[1]
        if _group_key(advanced_header.get(0)) != "advanced":
            raise ValueError(f"{workbook_path.name} doit indiquer « Paramètres avancés » sur la deuxième ligne.")
        header_rows = [(first_header, "general"), (advanced_header, "advanced")]
        groups = {
            "general": str(first_header[0]).strip(),
            "advanced": str(advanced_header[0]).strip(),
        }
        data_start_index = 2
        excluded_columns = {0}
    else:
        header_rows = [(first_header, "general")]
        groups = {
            "general": "Paramètres généraux",
            "advanced": "Paramètres avancés",
        }
        data_start_index = first_header_index + 1
        excluded_columns = set()

    header_columns = sorted({
        column
        for header, _ in header_rows
        for column in header
        if column not in excluded_columns
    })
    if not header_columns:
        raise ValueError(f"{workbook_path.name} ne contient aucun en-tête de paramètre.")

    fields = []
    keys = set()
    for index in header_columns:
        column_headers = [
            (header.get(index), group)
            for header, group in header_rows
            if header.get(index) is not None
        ]
        if len(column_headers) != 1:
            raise ValueError(f"{workbook_path.name} contient un en-tête ambigu à la colonne {index + 1}.")
        label, group = column_headers[0]
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"{workbook_path.name} contient un en-tête vide.")
        key = _column_key(label)
        if key in keys:
            raise ValueError(f"{workbook_path.name} contient des en-têtes en double : {label}.")
        keys.add(key)
        unit_match = re.search(r"\(([^()]*)\)\s*$", label)
        fields.append({
            "key": key,
            "label": label.strip(),
            "type": "text",
            "unit": unit_match.group(1).strip() if unit_match else "",
            "group": group,
            "index": index,
        })

    if "id" not in keys:
        raise ValueError(f"{workbook_path.name} doit contenir une colonne « ID ».")

    data_rows = []
    for index in range(data_start_index, len(rows)):
        values = row_values[index]
        if not values:
            continue
        repeated_rows = int(rows[index].attrib.get(f"{{{_TABLE_NS}}}number-rows-repeated", "1"))
        if repeated_rows > _MAX_REPEATED_ROWS:
            raise ValueError("Une ligne non vide est répétée trop de fois.")
        data_rows.extend((index + 1 + offset, values) for offset in range(repeated_rows))

    items = []
    seen_ids = set()
    for row_number, row_values in data_rows:
        values = {field["key"]: row_values.get(field["index"]) for field in fields}
        if all(value is None for value in values.values()):
            continue
        item_id = values.get("id")
        if item_id is None or not str(item_id).strip():
            raise ValueError(f"{workbook_path.name}, ligne {row_number} : la colonne ID est obligatoire.")
        item_id = str(item_id).strip()
        if item_id in seen_ids:
            raise ValueError(f"{workbook_path.name}, ligne {row_number} : ID en double {item_id!r}.")
        seen_ids.add(item_id)
        values["id"] = item_id
        items.append({"id": item_id, "values": values})

    for field in fields:
        field["type"] = _infer_field_type(
            item["values"].get(field["key"]) for item in items
        )
        field.pop("index")

    return {
        "slug": category["slug"],
        "label": category["label"],
        "groups": groups,
        "fields": fields,
        "items": items,
    }


def _register_xml_namespaces(xml_data):
    for _, namespace in ElementTree.iterparse(
        io.BytesIO(xml_data), events=("start-ns",)
    ):
        prefix, uri = namespace
        ElementTree.register_namespace(prefix, uri)


def _set_cell_value(cell, value):
    office_value_type = f"{{{_OFFICE_NS}}}value-type"
    office_value = f"{{{_OFFICE_NS}}}value"
    office_string_value = f"{{{_OFFICE_NS}}}string-value"
    office_boolean_value = f"{{{_OFFICE_NS}}}boolean-value"
    for attribute in (office_value_type, office_value, office_string_value, office_boolean_value):
        cell.attrib.pop(attribute, None)
    for child in list(cell):
        if child.tag == f"{{{_TEXT_NS}}}p":
            cell.remove(child)
    if value is None:
        return

    paragraph = ElementTree.SubElement(cell, f"{{{_TEXT_NS}}}p")
    if isinstance(value, bool):
        cell.set(office_value_type, "boolean")
        cell.set(office_boolean_value, "true" if value else "false")
        paragraph.text = "TRUE" if value else "FALSE"
    elif isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ValueError("Une valeur numérique doit être finie.")
        cell.set(office_value_type, "float")
        cell.set(office_value, str(value))
        paragraph.text = str(value)
    else:
        text = str(value)
        cell.set(office_value_type, "string")
        cell.set(office_string_value, text)
        paragraph.text = text


def _expanded_row_cells(row):
    cells = []
    for cell in list(row):
        if cell.tag not in {
            f"{{{_TABLE_NS}}}table-cell",
            f"{{{_TABLE_NS}}}covered-table-cell",
        }:
            continue
        repeated = int(cell.attrib.pop(f"{{{_TABLE_NS}}}number-columns-repeated", "1"))
        if repeated < 1:
            raise ValueError("Un classeur contient un nombre de colonnes répétées invalide.")
        cells.append(cell)
        cells.extend(deepcopy(cell) for _ in range(repeated - 1))
    for child in list(row):
        if child.tag in {
            f"{{{_TABLE_NS}}}table-cell",
            f"{{{_TABLE_NS}}}covered-table-cell",
        }:
            row.remove(child)
    row.extend(cells)
    return cells


def _append_cell_at(row, column):
    cells = _expanded_row_cells(row)
    while len(cells) <= column:
        cell = ElementTree.Element(f"{{{_TABLE_NS}}}table-cell")
        row.append(cell)
        cells.append(cell)
    return cells[column]


def _workbook_content(workbook_path):
    with zipfile.ZipFile(workbook_path) as workbook:
        content = workbook.read("content.xml")
    _register_xml_namespaces(content)
    return ElementTree.fromstring(content)


def _write_workbook_content(workbook_path, content):
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{workbook_path.name}.", suffix=".tmp", dir=workbook_path.parent
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        with zipfile.ZipFile(workbook_path) as source, zipfile.ZipFile(
            temporary_path, "w"
        ) as destination:
            for entry in source.infolist():
                data = (
                    ElementTree.tostring(content, encoding="utf-8", xml_declaration=True)
                    if entry.filename == "content.xml"
                    else source.read(entry.filename)
                )
                destination.writestr(entry, data)
        try:
            os.replace(temporary_path, workbook_path)
        except PermissionError as error:
            raise PermissionError(
                f"Impossible d'enregistrer {workbook_path.name}. Fermez-le dans Calc puis réessayez."
            ) from error
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def ensure_category_fields(slug, field_specs, database_directory):
    category = next((entry for entry in CATEGORIES if entry["slug"] == slug), None)
    if category is None:
        raise KeyError(f"Catégorie inconnue : {slug}.")
    workbook_path = Path(database_directory) / category["workbook"]
    if not workbook_path.is_file():
        raise FileNotFoundError(f"Classeur introuvable : {workbook_path.name}.")

    content = _workbook_content(workbook_path)
    spreadsheet = content.find(f"{{{_OFFICE_NS}}}body/{{{_OFFICE_NS}}}spreadsheet")
    sheets = spreadsheet.findall(f"{{{_TABLE_NS}}}table") if spreadsheet is not None else []
    if not sheets:
        raise ValueError(f"{workbook_path.name} ne contient aucune feuille.")
    rows = sheets[0].findall(f"{{{_TABLE_NS}}}table-row")
    row_values = [_row_values(row) for row in rows]
    header_index = next((index for index, values in enumerate(row_values) if values), None)
    if header_index is None:
        raise ValueError(f"{workbook_path.name} doit avoir des en-têtes en première ligne.")
    header = row_values[header_index]
    grouped = _group_key(header.get(0)) == "general"
    advanced_index = header_index + 1 if grouped else None
    if grouped and (
        advanced_index >= len(rows)
        or _group_key(row_values[advanced_index].get(0)) != "advanced"
    ):
        raise ValueError(f"{workbook_path.name} doit indiquer « Paramètres avancés » sur la deuxième ligne.")
    existing_labels = {
        _column_key(str(value))
        for values in row_values[:advanced_index + 1 if grouped else header_index + 1]
        for column, value in values.items()
        if not (grouped and column == 0)
    }
    missing_specs = [
        (key, label)
        for key, label in field_specs
        if _column_key(label) not in existing_labels
    ]
    if not missing_specs:
        return
    if not grouped:
        raise ValueError("Les nouveaux champs de roues nécessitent des en-têtes général/avancé.")

    column_count = max(
        (
            sum(
                int(cell.attrib.get(f"{{{_TABLE_NS}}}number-columns-repeated", "1"))
                for cell in row
                if cell.tag in {
                    f"{{{_TABLE_NS}}}table-cell",
                    f"{{{_TABLE_NS}}}covered-table-cell",
                }
            )
            for row in rows
        ),
        default=0,
    )
    row = rows[advanced_index]
    for offset, (_, label) in enumerate(missing_specs):
        cell = _append_cell_at(row, column_count + offset)
        _set_cell_value(cell, label)
    _write_workbook_content(workbook_path, content)


def save_category_item(slug, item_id, values, database_directory):
    category = next((entry for entry in CATEGORIES if entry["slug"] == slug), None)
    if category is None:
        raise KeyError(f"Catégorie inconnue : {slug}.")
    if not isinstance(item_id, str) or not item_id.strip():
        raise ValueError("L'identifiant du modèle est obligatoire.")
    item_id = item_id.strip()
    if not isinstance(values, dict):
        raise ValueError("Les valeurs du modèle doivent être un objet.")
    if values.get("id", item_id) != item_id:
        raise ValueError("L'identifiant du modèle ne correspond pas aux valeurs envoyées.")

    current = load_category_data(slug, database_directory)
    fields = {field["key"]: field for field in current["fields"]}
    unknown_fields = set(values) - set(fields)
    if unknown_fields:
        raise ValueError(f"Champ(s) inconnu(s) : {', '.join(sorted(unknown_fields))}.")
    normalized_values = {"id": item_id}
    for key, value in values.items():
        field = fields.get(key)
        if field is None:
            continue
        field_type = "number" if field["unit"] else field["type"]
        if value is None or value == "":
            normalized_values[key] = None
        elif field_type == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Le champ « {field['label']} » doit être numérique.")
            normalized_values[key] = value
        elif field_type == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"Le champ « {field['label']} » doit être booléen.")
            normalized_values[key] = value
        elif not isinstance(value, str):
            raise ValueError(f"Le champ « {field['label']} » doit être du texte.")
        else:
            normalized_values[key] = value.strip()

    workbook_path = Path(database_directory) / category["workbook"]
    content = _workbook_content(workbook_path)
    spreadsheet = content.find(f"{{{_OFFICE_NS}}}body/{{{_OFFICE_NS}}}spreadsheet")
    sheet = spreadsheet.find(f"{{{_TABLE_NS}}}table") if spreadsheet is not None else None
    if sheet is None:
        raise ValueError(f"{workbook_path.name} ne contient aucune feuille.")
    rows = sheet.findall(f"{{{_TABLE_NS}}}table-row")
    row_values = [_row_values(row) for row in rows]
    header_index = next((index for index, row in enumerate(row_values) if row), None)
    header = row_values[header_index]
    grouped = _group_key(header.get(0)) == "general"
    header_rows = [header]
    data_start_index = header_index + 1
    if grouped:
        advanced_index = header_index + 1
        header_rows.append(row_values[advanced_index])
        data_start_index = advanced_index + 1
    columns = {}
    for header_row in header_rows:
        for column, label in header_row.items():
            if column == 0 and grouped:
                continue
            if isinstance(label, str):
                columns[_column_key(label)] = column
    id_column = columns.get("id")
    if id_column is None:
        raise ValueError(f"{workbook_path.name} doit contenir une colonne « ID ».")

    target_row = None
    for index in range(data_start_index, len(rows)):
        repeated_rows = int(rows[index].attrib.get(f"{{{_TABLE_NS}}}number-rows-repeated", "1"))
        if row_values[index].get(id_column) == item_id:
            if repeated_rows != 1:
                raise ValueError("Impossible de modifier une ligne ODS répétée.")
            target_row = rows[index]
            break
    if target_row is None:
        target_row = ElementTree.SubElement(sheet, f"{{{_TABLE_NS}}}table-row")
    for key, value in normalized_values.items():
        column = columns.get(key)
        if column is None:
            raise ValueError(f"Le champ « {key} » est absent de {workbook_path.name}.")
        _set_cell_value(_append_cell_at(target_row, column), value)
    _write_workbook_content(workbook_path, content)
