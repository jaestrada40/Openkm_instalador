"""
OpenKM REST API wrapper para v6.3.x Community
Base path: /OpenKM/services/rest
Nota: esta versión usa fldId (UUID) en lugar de fldPath para navegar carpetas.
"""
import requests


def _friendly_error(e: Exception) -> str:
    """Convierte excepciones HTTP en mensajes amigables sin codigos tecnicos."""
    msg = str(e)
    if "401" in msg:
        return "Sin permiso de acceso."
    if "403" in msg:
        return "Acceso denegado."
    if "404" in msg:
        return "Recurso no encontrado."
    if "500" in msg:
        if "AccessDeniedException" in msg:
            return "No tienes permiso para realizar esta accion."
        if "ItemExistsException" in msg:
            return "Ya existe un elemento con ese nombre."
        if "PathNotFoundException" in msg:
            return "La ruta no existe."
        if "LockException" in msg:
            return "El documento esta bloqueado por otro usuario."
        return "Error en el servidor. Intenta de nuevo."
    if "ConnectionError" in type(e).__name__ or "connection" in msg.lower():
        return "No se pudo conectar al servidor."
    if "Timeout" in type(e).__name__:
        return "Tiempo de espera agotado."
    return "Error inesperado. Intenta de nuevo."


class OpenKMClient:
    def __init__(self, base_url: str, username: str, password: str):
        base = base_url.rstrip("/")
        if not base.endswith("/OpenKM"):
            base += "/OpenKM"
        self.base_url = base + "/services/rest"
        self.session = requests.Session()
        self.session.auth = (username, password)
        self.session.headers.update({"Accept": "application/json"})
        # UUID del root, se obtiene al conectar
        self._root_uuid = None
        self._root_path = "/okm:root"

    def test_connection(self):
        """Verifica credenciales y obtiene el UUID del nodo raíz."""
        r = self.session.get(f"{self.base_url}/repository/getRootFolder", timeout=10)
        r.raise_for_status()
        data = r.json()
        folder = data.get("folder", data)
        self._root_uuid = folder.get("uuid")
        self._root_path = folder.get("path", "/okm:root")
        return True

    # ── Carpetas ──────────────────────────────────────────────────────────────

    def get_root(self) -> dict:
        return {"uuid": self._root_uuid, "path": self._root_path}

    def get_children_folders(self, folder_uuid: str) -> list:
        r = self.session.get(f"{self.base_url}/folder/getChildren",
                             params={"fldId": folder_uuid}, timeout=10)
        r.raise_for_status()
        data = r.json()
        # Respuesta: {"folders": {"folder": [...] o {...} }}
        folders_wrap = data.get("folders", {})
        if not folders_wrap or folders_wrap == "":
            return []
        folder_data = folders_wrap.get("folder", [])
        # Si es un solo objeto (no lista), lo envuelvo
        if isinstance(folder_data, dict):
            return [folder_data]
        return folder_data if isinstance(folder_data, list) else []

    # ── Documentos ────────────────────────────────────────────────────────────

    def get_documents_in_folder(self, folder_uuid: str) -> list:
        r = self.session.get(f"{self.base_url}/document/getChildren",
                             params={"fldId": folder_uuid}, timeout=10)
        r.raise_for_status()
        data = r.json()
        # Respuesta: {"documents": {"document": [...] o {...} }} o {"documents": ""}
        docs_wrap = data.get("documents", {})
        if not docs_wrap or docs_wrap == "":
            return []
        doc_data = docs_wrap.get("document", [])
        if isinstance(doc_data, dict):
            return [doc_data]
        return doc_data if isinstance(doc_data, list) else []

    def document_exists(self, doc_path: str) -> bool:
        r = self.session.get(f"{self.base_url}/document/getProperties",
                             params={"docPath": doc_path}, timeout=10)
        return r.status_code == 200

    def get_document_permissions(self, doc_uuid: str) -> int:
        """Consulta los permisos actuales del documento directamente desde el servidor."""
        r = self.session.get(f"{self.base_url}/document/getProperties",
                             params={"docId": doc_uuid}, timeout=10)
        if r.status_code != 200:
            return 0
        data = r.json()
        doc = data.get("document", data)
        return int(doc.get("permissions", 0))

    def get_document_uuid(self, folder_uuid: str, filename: str) -> str | None:
        """Busca el UUID de un documento por nombre dentro de una carpeta."""
        docs = self.get_documents_in_folder(folder_uuid)
        for doc in docs:
            path = doc.get("path", "")
            if path.split("/")[-1] == filename:
                return doc.get("uuid")
        return None

    def upload_document(self, folder_path: str, filename: str, file_bytes: bytes) -> bool:
        """Crea un documento nuevo en la carpeta indicada."""
        doc_path = folder_path.rstrip("/") + "/" + filename
        r = self.session.post(
            f"{self.base_url}/document/createSimple",
            data={"docPath": doc_path},
            files={"content": (filename, file_bytes, "application/octet-stream")},
            timeout=60,
        )
        r.raise_for_status()
        return True

    def upload_new_version(self, doc_uuid: str, filename: str,
                           file_bytes: bytes, comment: str = "Nueva versión") -> bool:
        """Hace checkout + checkin por UUID para subir una nueva versión."""
        # Cancelar checkout previo si quedó bloqueado (PUT)
        self.session.put(f"{self.base_url}/document/cancelCheckout",
                         params={"docId": doc_uuid}, timeout=10)

        co = self.session.get(f"{self.base_url}/document/checkout",
                              params={"docId": doc_uuid}, timeout=10)
        co.raise_for_status()

        ci = self.session.post(
            f"{self.base_url}/document/checkin",
            data={"docId": doc_uuid, "comment": comment, "increment": "MINOR"},
            files={"content": (filename, file_bytes, "application/octet-stream")},
            timeout=60,
        )
        if ci.status_code != 200:
            self.session.put(f"{self.base_url}/document/cancelCheckout",
                             params={"docId": doc_uuid}, timeout=10)
            ci.raise_for_status()
        return True

    def download_document(self, doc_uuid: str) -> bytes:
        """Descarga la version actual del documento por UUID."""
        # Crear sesion temporal sin Accept header para binario
        r = self.session.get(f"{self.base_url}/document/getContent",
                             params={"docId": doc_uuid, "checkout": "false"},
                             headers={"Accept": "application/octet-stream, */*"},
                             timeout=60)
        r.raise_for_status()
        return r.content

    def get_document_versions(self, doc_uuid: str) -> list:
        """Obtiene el historial de versiones por UUID."""
        r = self.session.get(f"{self.base_url}/document/getVersionHistory",
                             params={"docId": doc_uuid}, timeout=10)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict):
            versions_wrap = data.get("versions", {})
            if not versions_wrap or versions_wrap == "":
                return []
            v = versions_wrap.get("version", [])
            if isinstance(v, dict):
                return [v]
            return v if isinstance(v, list) else []
        return []

    def get_version_content(self, doc_uuid: str, version_id: str) -> bytes:
        """Descarga el contenido de una versión específica."""
        ver = str(version_id)
        if "." not in ver:
            ver = ver + ".0"
        # Usar Accept: */* para recibir binario, no JSON
        r = self.session.get(f"{self.base_url}/document/getContentByVersion",
                             params={"docId": doc_uuid, "versionId": ver},
                             headers={"Accept": "*/*"},
                             timeout=60)
        r.raise_for_status()
        if len(r.content) == 0:
            raise ValueError(f"La versión {ver} devolvió contenido vacío.")
        return r.content

    def restore_version(self, doc_uuid: str, version_id: str) -> bool:
        """Restaura una versión anterior como la actual usando el endpoint nativo de OpenKM.
        No crea una versión nueva, simplemente mueve el puntero 'actual'."""
        ver = str(version_id)
        if "." not in ver:
            ver = ver + ".0"
        r = self.session.put(f"{self.base_url}/document/restoreVersion",
                             params={"docId": doc_uuid, "versionId": ver},
                             timeout=30)
        r.raise_for_status()
        return True

    def can_delete(self, doc_permissions: int) -> bool:
        """Verifica si el usuario tiene permiso de borrado (bit 4)."""
        return bool(doc_permissions & 4)

    def get_or_create_trash_folder(self) -> str:
        """Obtiene la papelera oficial de OpenKM del usuario logueado.
        Si no existe aún, la crea en /okm:trash/<usuario>."""
        r = self.session.get(f"{self.base_url}/repository/getTrashFolder", timeout=10)
        if r.status_code == 200:
            data = r.json()
            return data.get("folder", data).get("uuid")

        # No existe todavía, crearla
        username = self.session.auth[0]
        xml_str = '<?xml version="1.0" encoding="UTF-8"?><folder><path>/okm:trash/' + username + '</path></folder>'
        rc = self.session.post(
            f"{self.base_url}/folder/create",
            data=xml_str.encode("utf-8"),
            headers={"Content-Type": "application/xml;charset=UTF-8", "Accept": "application/json"},
            timeout=10,
        )
        rc.raise_for_status()
        return rc.json().get("folder", rc.json()).get("uuid")

    def move_to_trash(self, doc_uuid: str) -> bool:
        """Mueve un documento a la carpeta Papelera. Si ya existe uno con el mismo nombre, lo renombra primero."""
        trash_uuid = self.get_or_create_trash_folder()

        # Intentar mover directamente
        r = self.session.put(f"{self.base_url}/document/move",
                             params={"docId": doc_uuid, "dstId": trash_uuid},
                             timeout=10)

        # Si ya existe un archivo con ese nombre en la Papelera, renombrar antes de mover
        if r.status_code == 500 and "ItemExistsException" in r.text:
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            # Obtener nombre actual del documento
            props = self.session.get(f"{self.base_url}/document/getProperties",
                                     params={"docId": doc_uuid}, timeout=10).json()
            current_path = props.get("document", props).get("path", "")
            filename = current_path.split("/")[-1]
            name, ext = filename.rsplit(".", 1) if "." in filename else (filename, "")
            new_name = f"{name}_{ts}.{ext}" if ext else f"{name}_{ts}"

            # Renombrar
            self.session.put(f"{self.base_url}/document/rename",
                             params={"docId": doc_uuid, "newName": new_name},
                             timeout=10)

            # Intentar mover de nuevo
            r = self.session.put(f"{self.base_url}/document/move",
                                 params={"docId": doc_uuid, "dstId": trash_uuid},
                                 timeout=10)

        r.raise_for_status()
        return True

    def get_trash_documents(self) -> list:
        """Obtiene los documentos en la papelera del usuario."""
        try:
            trash_uuid = self.get_or_create_trash_folder()
            return self.get_documents_in_folder(trash_uuid)
        except Exception:
            return []

    def get_trash_uuid(self) -> str | None:
        """Retorna el UUID de la papelera del usuario o None si no existe."""
        r = self.session.get(f"{self.base_url}/repository/getTrashFolder", timeout=10)
        if r.status_code == 200:
            data = r.json()
            return data.get("folder", data).get("uuid")
        return None

    def move_document(self, doc_uuid: str, dst_folder_uuid: str) -> bool:
        """Mueve un documento a otra carpeta (usado para recuperar de papelera)."""
        r = self.session.put(f"{self.base_url}/document/move",
                             params={"docId": doc_uuid, "dstId": dst_folder_uuid},
                             timeout=10)
        r.raise_for_status()
        return True

    def purge_document(self, doc_uuid: str) -> bool:
        """Elimina un documento de forma permanente (sin posibilidad de recuperar)."""
        r = self.session.put(f"{self.base_url}/document/purge",
                             params={"docId": doc_uuid}, timeout=10)
        r.raise_for_status()
        return True

    def can_write(self, folder_permissions: int) -> bool:
        """Verifica si el usuario tiene permiso de escritura (bit 2)."""
        return bool(folder_permissions & 2)

    def can_create_folder(self, folder_permissions: int) -> bool:
        """Verifica si el usuario puede crear subcarpetas (bit 2 = escritura)."""
        return bool(folder_permissions & 2)

    def create_folder(self, parent_uuid: str, folder_name: str) -> dict:
        """Crea una subcarpeta. Obtiene el path real del servidor para manejar caracteres especiales."""
        # Obtener el path real desde el servidor (evita problemas con tildes/ñ)
        r = self.session.get(f"{self.base_url}/folder/getProperties",
                             params={"fldId": parent_uuid}, timeout=10)
        r.raise_for_status()
        parent_path = r.json().get("folder", r.json()).get("path", "")
        new_path = parent_path.rstrip("/") + "/" + folder_name
        xml_str = '<?xml version="1.0" encoding="UTF-8"?><folder><path>' + new_path + '</path></folder>'
        r2 = self.session.post(
            f"{self.base_url}/folder/create",
            data=xml_str.encode("utf-8"),
            headers={"Content-Type": "application/xml;charset=UTF-8", "Accept": "application/json"},
            timeout=10,
        )
        r2.raise_for_status()
        return r2.json().get("folder", r2.json())

    def get_folder_permissions(self, folder_uuid: str) -> int:
        """Consulta los permisos actuales de una carpeta."""
        r = self.session.get(f"{self.base_url}/folder/getProperties",
                             params={"fldId": folder_uuid}, timeout=10)
        if r.status_code != 200:
            return 0
        data = r.json()
        folder = data.get("folder", data)
        return int(folder.get("permissions", 0))

    def delete_folder(self, folder_uuid: str) -> bool:
        """Mueve una carpeta a la papelera (DELETE)."""
        r = self.session.delete(f"{self.base_url}/folder/delete",
                                params={"fldId": folder_uuid}, timeout=10)
        r.raise_for_status()
        return True

    def purge_folder(self, folder_uuid: str) -> bool:
        """Oculta una carpeta moviéndola a __deleted__ dentro de la papelera.
        El usuario no la ve más. No se puede purgar via API en esta versión."""
        trash_uuid = self.get_trash_uuid()
        if not trash_uuid:
            raise ValueError("No se encontro la papelera del usuario.")

        # Obtener o crear carpeta __deleted__ dentro de la papelera
        deleted_uuid = None
        subfolders = self.get_children_folders(trash_uuid)
        for f in subfolders:
            if f.get("path", "").endswith("/__deleted__"):
                deleted_uuid = f.get("uuid")
                break

        if not deleted_uuid:
            username = self.session.auth[0]
            xml_str = '<?xml version="1.0" encoding="UTF-8"?><folder><path>/okm:trash/' + username + '/__deleted__</path></folder>'
            rc = self.session.post(
                f"{self.base_url}/folder/create",
                data=xml_str.encode("utf-8"),
                headers={"Content-Type": "application/xml;charset=UTF-8", "Accept": "application/json"},
                timeout=10,
            )
            rc.raise_for_status()
            deleted_uuid = rc.json().get("folder", rc.json()).get("uuid")

        # Mover la carpeta a __deleted__ - queda oculta, el usuario no la ve
        self.session.put(f"{self.base_url}/folder/move",
                         params={"fldId": folder_uuid, "dstId": deleted_uuid},
                         timeout=10).raise_for_status()
        return True

    def get_trash_folders(self) -> list:
        """Obtiene las carpetas en la papelera del usuario, excluyendo __deleted__."""
        try:
            trash_uuid = self.get_trash_uuid()
            if not trash_uuid:
                return []
            folders = self.get_children_folders(trash_uuid)
            # Excluir la carpeta oculta __deleted__
            return [f for f in folders if not f.get("path", "").endswith("/__deleted__")]
        except Exception:
            return []

    def move_folder(self, folder_uuid: str, dst_folder_uuid: str) -> bool:
        """Mueve una carpeta a otra (usado para restaurar de papelera)."""
        r = self.session.put(f"{self.base_url}/folder/move",
                             params={"fldId": folder_uuid, "dstId": dst_folder_uuid},
                             timeout=10)
        r.raise_for_status()
        return True

    def rename_folder(self, folder_uuid: str, new_name: str) -> bool:
        """Renombra una carpeta."""
        r = self.session.put(f"{self.base_url}/folder/rename",
                             params={"fldId": folder_uuid, "newName": new_name},
                             timeout=10)
        r.raise_for_status()
        return True

    def rename_document(self, doc_uuid: str, new_name: str) -> bool:
        """Renombra un documento. Las versiones anteriores mantienen su contenido."""
        r = self.session.put(f"{self.base_url}/document/rename",
                             params={"docId": doc_uuid, "newName": new_name},
                             timeout=10)
        r.raise_for_status()
        return True
