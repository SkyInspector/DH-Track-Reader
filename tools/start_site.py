import base64
import binascii
import json
import os
import re
import tempfile
import threading
import unicodedata
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from category_database import (
    CATEGORIES,
    ensure_category_fields,
    load_category_data,
    save_category_item,
)

project_root = Path(__file__).resolve().parent.parent
wheel_directory = project_root / "Wheels"
database_directory = project_root / "database"

if not wheel_directory.is_dir():
    raise SystemExit(f"Dossier Wheels introuvable : {wheel_directory}")
if not database_directory.is_dir():
    raise SystemExit(f"Dossier database introuvable : {database_directory}")

write_lock = threading.Lock()


class SetupRequestHandler(SimpleHTTPRequestHandler):
    def _send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise ValueError("La taille de la requête est invalide.") from None
        if length < 1 or length > 6 * 1024 * 1024:
            raise ValueError("La requête est vide ou dépasse la taille maximale.")
        try:
            return json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Le corps de la requête JSON est invalide : {error}") from error

    def _save_uploaded_image(self, item_id, values, image_data_url):
        if image_data_url is None:
            return None
        if not isinstance(image_data_url, str) or len(image_data_url) > 5_600_000:
            raise ValueError("L'image dépasse la taille maximale de 4 Mo.")
        match = re.fullmatch(
            r"data:image/(jpeg|png|webp|gif);base64,([A-Za-z0-9+/]*={0,2})",
            image_data_url,
            flags=re.IGNORECASE,
        )
        if not match:
            raise ValueError("L'image doit être un fichier PNG, JPEG, WebP ou GIF.")
        try:
            image_bytes = base64.b64decode(match.group(2), validate=True)
        except binascii.Error as error:
            raise ValueError(f"Les données de l'image sont invalides : {error}") from error
        if not image_bytes or len(image_bytes) > 4 * 1024 * 1024:
            raise ValueError("L'image est vide ou dépasse la taille maximale de 4 Mo.")
        image_type = match.group(1).lower()
        signatures = {
            "jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
            "png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
            "webp": lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP",
            "gif": lambda data: data.startswith((b"GIF87a", b"GIF89a")),
        }
        if not signatures[image_type](image_bytes):
            raise ValueError("Le contenu de l'image ne correspond pas à son format déclaré.")
        extension = {"jpeg": ".jpg", "png": ".png", "webp": ".webp", "gif": ".gif"}[image_type]
        slug = unicodedata.normalize("NFKD", f"{values['marque']}-{values['modele']}")
        slug = "".join(character for character in slug if not unicodedata.combining(character))
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", slug).strip("-").lower() or "roue"
        stem = f"{slug}-{item_id[:8]}"
        file_path = wheel_directory / f"{stem}{extension}"
        suffix = 2
        while file_path.exists() and file_path.read_bytes() != image_bytes:
            file_path = wheel_directory / f"{stem}-{suffix}{extension}"
            suffix += 1
        if file_path.exists():
            return file_path.name, False

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".wheel-image-", suffix=extension, dir=wheel_directory
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as image_file:
                image_file.write(image_bytes)
            os.replace(temporary_path, file_path)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return file_path.name, True

    def _save_wheel(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("values"), dict):
            raise ValueError("La requête doit contenir l'identifiant et les valeurs de la roue.")
        item_id = payload.get("id")
        values = dict(payload["values"])
        if values.get("id", item_id) != item_id:
            raise ValueError("L'identifiant de la roue ne correspond pas à ses valeurs.")
        if not isinstance(item_id, str) or not re.fullmatch(r"[a-z0-9-]{1,128}", item_id, re.I):
            raise ValueError("L'identifiant de la roue contient des caractères non autorisés.")
        values["id"] = item_id

        required_text = ("marque", "modele")
        for key in required_text:
            if not isinstance(values.get(key), str) or not values[key].strip():
                raise ValueError(f"Le champ « {key} » est obligatoire.")
        for key, lower, upper in (
            ("diametre_mm", 0, 200),
            ("largeur_mm", 0, 200),
            ("duro_a", 0, 110),
            ("roll_speed", 0, 10),
            ("grip", 0, 10),
            ("freinage", 0, 10),
            ("durabilite", 0, 10),
            ("downhill", 0, 10),
            ("freeride", 1, 10),
            ("vitesse_de_pointe", 1, 10),
        ):
            value = values.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not lower <= value <= upper:
                raise ValueError(f"Le champ « {key} » doit être compris entre {lower} et {upper}.")
        for key in ("diametre_mm", "largeur_mm", "duro_a"):
            if values[key] <= 0:
                raise ValueError(f"Le champ « {key} » doit être supérieur à zéro.")
        if "description" in values and not isinstance(values["description"], str):
            raise ValueError("La description doit être du texte.")

        image_data_url = payload.get("imageDataUrl")
        saved_image = self._save_uploaded_image(item_id, values, image_data_url)
        if saved_image:
            values["image_file"] = saved_image[0]
        else:
            image_file = values.get("image_file")
            if image_file:
                if (
                    not isinstance(image_file, str)
                    or Path(image_file).name != image_file
                    or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*\.(?:jpg|jpeg|png|webp|gif)", image_file, re.I)
                    or not (wheel_directory / image_file).is_file()
                ):
                    raise ValueError("Le nom de fichier image ne correspond pas à une image présente dans Wheels/.")
            else:
                values["image_file"] = ""

        try:
            with write_lock:
                ensure_category_fields(
                    "wheels",
                    [("description", "Description"), ("image_file", "Image file")],
                    database_directory,
                )
                save_category_item("wheels", item_id, values, database_directory)
        except (ValueError, OSError, KeyError):
            if saved_image and saved_image[1]:
                try:
                    (wheel_directory / saved_image[0]).unlink()
                except FileNotFoundError:
                    pass
            raise
        result = load_category_data("wheels", database_directory)
        return next(item for item in result["items"] if item["id"] == item_id)

    def do_GET(self):
        request_path = urlsplit(self.path).path
        if request_path == "/api/categories":
            self._send_json(200, {"categories": list(CATEGORIES)})
            return

        prefix = "/api/categories/"
        if request_path.startswith(prefix):
            slug = request_path[len(prefix):]
            if not slug or "/" in slug:
                self._send_json(404, {"error": "Catégorie introuvable."})
                return
            try:
                data = load_category_data(slug, database_directory)
            except KeyError as error:
                self._send_json(404, {"error": str(error)})
                return
            except (OSError, ValueError) as error:
                self._send_json(500, {"error": str(error)})
                return
            self._send_json(200, data)
            return

        super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path != "/api/categories/wheels":
            self._send_json(404, {"error": "Route introuvable."})
            return
        origin = self.headers.get("Origin")
        if origin:
            parsed_origin = urlsplit(origin)
            if parsed_origin.scheme != "http" or parsed_origin.netloc != self.headers.get("Host"):
                self._send_json(403, {"error": "Origine de requête non autorisée."})
                return
        try:
            payload = self._read_json_body()
            item = self._save_wheel(payload)
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return
        except (OSError, KeyError) as error:
            self._send_json(500, {"error": str(error)})
            return
        self._send_json(200, {"item": item})

def main():
    handler = partial(SetupRequestHandler, directory=str(project_root))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8000), handler)
    except OSError as error:
        raise SystemExit(f"Impossible de démarrer le serveur sur le port 8000 : {error}") from error

    setup_url = "http://127.0.0.1:8000/Setup.html"
    print(f"{len(CATEGORIES)} catégorie(s) disponibles depuis database/.")
    print(f"Serveur prêt : ouvrez {setup_url}. Fermez cette fenêtre pour l'arrêter.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt du serveur.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
