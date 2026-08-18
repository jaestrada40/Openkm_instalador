"""
OpenKM Desktop - Cliente de escritorio para OpenKM Community 6.3.x
Ejecutar: python main.py
Compilar: pyinstaller --onefile --windowed --name "OpenKM Desktop" main.py
"""
import os
import sys
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import customtkinter as ctk
from PIL import Image

from api import OpenKMClient, _friendly_error
from config import load_config, save_config

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


def resource_path(relative):
    """Resuelve rutas tanto en desarrollo como en el .exe de PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative)
    return os.path.join(os.path.dirname(__file__), relative)


def center_window(win, width: int, height: int):
    """Centra una ventana en la pantalla."""
    win.update_idletasks()
    x = (win.winfo_screenwidth() // 2) - (width // 2)
    y = (win.winfo_screenheight() // 2) - (height // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")


def set_favicon(win):
    """Aplica el favicon a cualquier ventana."""
    favicon = resource_path(os.path.join("img", "favicon.ico"))
    if os.path.exists(favicon):
        def apply():
            try:
                win.after(0, lambda: win.wm_iconbitmap(favicon))
            except Exception:
                pass
        win.after(200, apply)


# ── Ventana de Login ──────────────────────────────────────────────────────────

class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("OpenKM Desktop - Conectar")
        self.geometry("420x420")
        self.resizable(False, False)
        self._client = None
        set_favicon(self)

        center_window(self, 420, 420)

        cfg = load_config()

        # Título siempre visible arriba
        ctk.CTkLabel(self, text="OpenKM Desktop",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(24, 2))
        ctk.CTkLabel(self, text="Sistema de Gestión Documental",
                     font=ctk.CTkFont(size=12), text_color="gray").pack(pady=(0, 6))

        # Logo entre el subtítulo y los campos (donde marca la flecha)
        logo_path = resource_path(os.path.join("img", "logo.png"))
        if os.path.exists(logo_path):
            try:
                img = Image.open(logo_path)
                img.thumbnail((220, 90), Image.LANCZOS)
                self._logo_img = ctk.CTkImage(light_image=img, size=img.size)
                ctk.CTkLabel(self, image=self._logo_img, text="").pack(pady=(4, 8))
            except Exception:
                pass

        # Separador
        ctk.CTkFrame(self, height=1, fg_color="#e0e0e0").pack(fill="x", padx=30, pady=(0, 10))

        ctk.CTkLabel(self, text="Ingrese sus credenciales",
                     font=ctk.CTkFont(size=13)).pack(pady=(0, 8))

        self._server_var = ctk.StringVar(value=cfg.get("server", "http://172.17.25.144:8080/OpenKM"))
        self._user_var = ctk.StringVar(value=cfg.get("username", ""))
        self._pass_var = ctk.StringVar(value=cfg.get("password", ""))
        self._remember_var = ctk.BooleanVar(value=cfg.get("password_saved", False))

        # URL oculta - no se muestra al usuario
        ctk.CTkEntry(self, textvariable=self._user_var,
                     placeholder_text="Usuario", width=320).pack(pady=4)
        ctk.CTkEntry(self, textvariable=self._pass_var,
                     placeholder_text="Contrase\u00f1a", show="*", width=320).pack(pady=4)

        ctk.CTkCheckBox(self, text="Recordar contrase\u00f1a", variable=self._remember_var,
                        font=ctk.CTkFont(size=12)).pack(pady=(0, 4))

        self._btn = ctk.CTkButton(self, text="Conectar", command=self._connect,
                                  width=320, height=38, font=ctk.CTkFont(size=14))
        self._btn.pack(pady=(8, 8))

        self._status = ctk.CTkLabel(self, text="", text_color="red",
                                    font=ctk.CTkFont(size=11), wraplength=360)
        self._status.pack()

        self.bind("<Return>", lambda e: self._connect())

    def _connect(self):
        server = self._server_var.get().strip()
        user = self._user_var.get().strip()
        password = self._pass_var.get()

        if not user or not password:
            self._status.configure(text="Ingresa usuario y contrase\u00f1a.")
            return

        self._btn.configure(state="disabled", text="Conectando...")
        self._status.configure(text="")

        def do_connect():
            try:
                client = OpenKMClient(server, user, password)
                client.test_connection()
                save_config(server, user, password, self._remember_var.get())
                self.after(0, lambda: self._open_main(client))
            except Exception as e:
                msg = str(e)
                if "401" in msg:
                    msg = "Usuario o contrase\u00f1a incorrectos."
                elif "ConnectionError" in type(e).__name__ or "connection" in msg.lower():
                    msg = "No se pudo conectar al servidor.\nVerifica que el servidor este encendido."
                elif "Timeout" in type(e).__name__ or "timed out" in msg.lower():
                    msg = "Tiempo de espera agotado.\nVerifica la red."
                else:
                    msg = "Error al conectar. Verifica tus credenciales."
                self.after(0, lambda m=msg: self._on_error(m))

        threading.Thread(target=do_connect, daemon=True).start()

    def _on_error(self, msg):
        self._status.configure(text=f"Error: {msg}")
        self._btn.configure(state="normal", text="Conectar")

    def _open_main(self, client):
        self.destroy()
        app = MainWindow(client)
        app.mainloop()


# ── Ventana Principal ─────────────────────────────────────────────────────────

class MainWindow(ctk.CTk):
    def __init__(self, client: OpenKMClient):
        super().__init__()
        self.client = client
        self.title("OpenKM Desktop")
        self.geometry("900x600")
        self.minsize(700, 450)
        set_favicon(self)

        center_window(self, 900, 600)

        root = client.get_root()
        self._current_folder_uuid = root["uuid"]
        self._current_folder_path = root["path"]
        self._documents = []

        self._build_ui()
        self._load_tree(root["uuid"], root["path"], "")
        self._load_documents(root["uuid"])

    def _build_ui(self):
        # Barra superior
        top = ctk.CTkFrame(self, height=45, corner_radius=0)
        top.pack(fill="x", side="top")
        ctk.CTkLabel(top, text="📁 OpenKM Desktop", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=12, pady=8)
        ctk.CTkButton(top, text="⟳ Actualizar", width=100, command=self._refresh).pack(side="right", padx=8, pady=6)
        ctk.CTkButton(top, text="📁+ Nueva carpeta", width=130, command=self._create_folder).pack(side="right", padx=(0, 4), pady=6)
        ctk.CTkButton(top, text="✏ Renombrar carpeta", width=150, command=self._rename_folder).pack(side="right", padx=(0, 4), pady=6)
        ctk.CTkButton(top, text="🗑 Eliminar carpeta", width=140,
                      fg_color="#c62828", hover_color="#b71c1c",
                      command=self._delete_folder).pack(side="right", padx=(0, 4), pady=6)

        # Panel principal dividido
        paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=5, bg="#e0e0e0")
        paned.pack(fill="both", expand=True, padx=0, pady=0)

        # ── Panel izquierdo: árbol de carpetas ──
        left = ctk.CTkFrame(paned, width=260, corner_radius=0)
        ctk.CTkLabel(left, text="Carpetas", font=ctk.CTkFont(weight="bold")).pack(pady=(8, 2), padx=8, anchor="w")

        tree_frame = ctk.CTkFrame(left, corner_radius=0, fg_color="white")
        tree_frame.pack(fill="both", expand=True, padx=4, pady=4)

        self._tree = ttk.Treeview(tree_frame, show="tree", selectmode="browse")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)
        self._tree.bind("<<TreeviewSelect>>", self._on_folder_select)
        self._tree.bind("<<TreeviewOpen>>", self._on_folder_expand)

        paned.add(left, minsize=180)

        # ── Panel derecho: documentos + drop zone ──
        right = ctk.CTkFrame(paned, corner_radius=0)

        self._folder_label = ctk.CTkLabel(right, text="/okm:root",
                                          font=ctk.CTkFont(size=12), anchor="w")
        self._folder_label.pack(fill="x", padx=10, pady=(8, 2))

        # Zona drag & drop
        self._drop_frame = ctk.CTkFrame(right, height=70, fg_color="#e8f4fd", corner_radius=8,
                                        border_width=2, border_color="#90caf9")
        self._drop_frame.pack(fill="x", padx=10, pady=4)
        self._drop_frame.pack_propagate(False)
        drop_lbl = ctk.CTkLabel(self._drop_frame,
                                text="⬆  Arrastra archivos aquí para subir  ⬆",
                                font=ctk.CTkFont(size=13), text_color="#1565c0")
        drop_lbl.pack(expand=True)

        self._setup_drop(self._drop_frame, drop_lbl)

        # Botón alternativo subir
        self._upload_btn = ctk.CTkButton(right, text="📂 Seleccionar archivo para subir",
                                         command=self._pick_and_upload, height=32)
        self._upload_btn.pack(padx=10, pady=(0, 6))

        # Lista de documentos
        ctk.CTkLabel(right, text="Documentos en esta carpeta:",
                     font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10)

        doc_frame = ctk.CTkFrame(right, corner_radius=0, fg_color="white")
        doc_frame.pack(fill="both", expand=True, padx=10, pady=(2, 10))

        cols = ("nombre", "version", "autor", "fecha")
        self._doc_list = ttk.Treeview(doc_frame, columns=cols, show="headings", selectmode="extended")
        self._doc_list.heading("nombre", text="Nombre")
        self._doc_list.heading("version", text="Versión")
        self._doc_list.heading("autor", text="Autor")
        self._doc_list.heading("fecha", text="Modificado")
        self._doc_list.column("nombre", width=280)
        self._doc_list.column("version", width=70, anchor="center")
        self._doc_list.column("autor", width=120)
        self._doc_list.column("fecha", width=150)

        vsb2 = ttk.Scrollbar(doc_frame, orient="vertical", command=self._doc_list.yview)
        self._doc_list.configure(yscrollcommand=vsb2.set)
        vsb2.pack(side="right", fill="y")
        self._doc_list.pack(fill="both", expand=True)
        self._doc_list.bind("<Double-1>", self._on_doc_double_click)

        # Botones de acción sobre documentos
        self._normal_btn_row = ctk.CTkFrame(right, fg_color="transparent")
        self._normal_btn_row.pack(fill="x", padx=10, pady=(0, 4))
        ctk.CTkButton(self._normal_btn_row, text="⬇ Descargar y abrir", width=140,
                      command=self._download_selected).pack(side="left", padx=(0, 4))
        ctk.CTkButton(self._normal_btn_row, text="🕐 Ver versiones", width=120,
                      command=self._show_versions).pack(side="left", padx=(0, 4))
        ctk.CTkButton(self._normal_btn_row, text="✏ Renombrar archivo", width=130,
                      command=self._rename_document).pack(side="left", padx=(0, 4))
        ctk.CTkButton(self._normal_btn_row, text="🗑 Eliminar archivo(s)", width=145,
                      fg_color="#c62828", hover_color="#b71c1c",
                      command=self._delete_selected).pack(side="left")

        # Botones de papelera (ocultos por defecto)
        self._trash_btn_row = ctk.CTkFrame(right, fg_color="transparent")
        ctk.CTkButton(self._trash_btn_row, text="↩ Recuperar", width=140,
                      fg_color="#2e7d32", hover_color="#1b5e20",
                      command=self._restore_from_trash).pack(side="left", padx=(0, 6))
        ctk.CTkButton(self._trash_btn_row, text="✕ Eliminar definitivamente", width=190,
                      fg_color="#b71c1c", hover_color="#7f0000",
                      command=self._purge_from_trash).pack(side="left")

        paned.add(right, minsize=400)

        # Barra de estado
        self._statusbar = ctk.CTkLabel(self, text="Listo", anchor="w",
                                       font=ctk.CTkFont(size=11), text_color="gray")
        self._statusbar.pack(fill="x", padx=10, pady=(0, 4))

    # ── Drag & Drop ───────────────────────────────────────────────────────────

    def _setup_drop(self, frame, label):
        """Intenta activar drag & drop con tkinterdnd2."""
        try:
            from tkinterdnd2 import DND_FILES
            frame.drop_target_register(DND_FILES)
            frame.dnd_bind("<<Drop>>", self._on_drop)
            label.configure(text="⬆  Arrastra archivos aquí para subir  ⬆")
        except Exception:
            label.configure(text="Usa el botón de abajo para subir archivos")

    def _on_drop(self, event):
        """Recibe archivos soltados en la zona de drop."""
        # tkinterdnd2 devuelve paths entre llaves si tienen espacios
        raw = event.data.strip()
        paths = self.tk.splitlist(raw)
        for path in paths:
            path = path.strip("{}")
            if os.path.isfile(path):
                self._upload_file(path)

    # ── Árbol de carpetas ─────────────────────────────────────────────────────

    def _load_tree(self, folder_uuid: str, folder_path: str, parent_id: str):
        def fetch():
            try:
                folders = self.client.get_children_folders(folder_uuid)
                self.after(0, lambda: self._populate_tree(folders, parent_id, folder_path))
                # Agregar papelera solo en la carga inicial (sin parent_id)
                if not parent_id:
                    self.after(100, self._add_trash_node)
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error cargando carpetas: {e}", error=True))

        threading.Thread(target=fetch, daemon=True).start()

    def _populate_tree(self, folders: list, parent_id: str, parent_path: str):
        if not parent_id:
            self._tree.delete(*self._tree.get_children())
            root = self.client.get_root()
            root_id = self._tree.insert("", "end", text="🗂 /okm:root",
                                        values=[root["uuid"], root["path"]], open=True)
            self._tree_root_id = root_id
            parent_id = root_id

        for f in folders:
            path = f.get("path", "")
            uuid = f.get("uuid", "")
            name = path.split("/")[-1] if path else uuid
            has_children = f.get("hasChildren", False)
            node_id = self._tree.insert(parent_id, "end", text=f"🗂 {name}",
                                        values=[uuid, path])
            if has_children:
                self._tree.insert(node_id, "end", text="cargando...", values=["__loading__", ""])

    def _add_trash_node(self):
        """Agrega o actualiza el nodo Mi Papelera al final del árbol (en hilo)."""
        def fetch():
            trash_uuid = self.client.get_trash_uuid()
            self.after(0, lambda: self._insert_trash_node(trash_uuid))

        threading.Thread(target=fetch, daemon=True).start()

    def _insert_trash_node(self, trash_uuid):
        # Quitar nodo anterior si existe
        for item in self._tree.get_children(""):
            vals = self._tree.item(item, "values")
            if vals and len(vals) > 1 and vals[1] == "__trash__":
                self._tree.delete(item)
                break
        if trash_uuid:
            self._tree.insert("", "end", text="🗑 Mi Papelera",
                              values=[trash_uuid, "__trash__"])
        else:
            self._tree.insert("", "end", text="🗑 Mi Papelera",
                              values=["__no_trash__", "__trash__"])

    def _on_folder_expand(self, event):
        node_id = self._tree.focus()
        children = self._tree.get_children(node_id)
        if len(children) == 1:
            child_vals = self._tree.item(children[0], "values")
            if child_vals and child_vals[0] == "__loading__":
                self._tree.delete(children[0])
                vals = self._tree.item(node_id, "values")
                folder_uuid = vals[0]
                folder_path = vals[1] if len(vals) > 1 else ""
                self._load_tree(folder_uuid, folder_path, node_id)

    def _on_folder_select(self, event):
        node_id = self._tree.focus()
        if not node_id:
            return
        vals = self._tree.item(node_id, "values")
        if not vals or vals[0] == "__loading__":
            return
        folder_uuid = vals[0]
        folder_path = vals[1] if len(vals) > 1 else folder_uuid
        self._current_folder_uuid = folder_uuid
        self._current_folder_path = folder_path
        is_trash = folder_path == "__trash__"
        label = "🗑 Mi Papelera" if is_trash else folder_path
        self._folder_label.configure(text=label)

        # Zona de subida: ocultar en papelera
        if is_trash:
            self._drop_frame.pack_forget()
            self._upload_btn.pack_forget()
            self._normal_btn_row.pack_forget()
            self._trash_btn_row.pack(fill="x", padx=10, pady=(0, 4))
        else:
            self._trash_btn_row.pack_forget()
            self._drop_frame.pack(fill="x", padx=10, pady=4)
            self._upload_btn.pack(padx=10, pady=(0, 6))
            self._normal_btn_row.pack(fill="x", padx=10, pady=(0, 4))
        if folder_uuid == "__no_trash__":
            self._doc_list.delete(*self._doc_list.get_children())
            self._set_status("La papelera esta vacia.")
        else:
            self._load_documents(folder_uuid)

    # ── Documentos ────────────────────────────────────────────────────────────

    def _load_documents(self, folder_uuid: str):
        self._set_status("Cargando documentos...")
        self._doc_list.delete(*self._doc_list.get_children())
        is_trash = self._current_folder_path == "__trash__"

        def fetch():
            try:
                docs = self.client.get_documents_in_folder(folder_uuid)
                if is_trash:
                    folders = self.client.get_trash_folders()
                else:
                    folders = self.client.get_children_folders(folder_uuid)
                self.after(0, lambda: self._populate_docs(docs, folders))
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error: {e}", error=True))

        threading.Thread(target=fetch, daemon=True).start()

    def _populate_docs(self, docs: list, folders: list = None):
        if folders is None:
            folders = []
        self._documents = docs
        self._doc_list.delete(*self._doc_list.get_children())

        # Mostrar carpetas primero (solo en papelera)
        for f in folders:
            path = f.get("path", "")
            uuid = f.get("uuid", "")
            permissions = f.get("permissions", 0)
            name = path.split("/")[-1] if path else "?"
            self._doc_list.insert("", "end", values=(f"🗂 {name}", "-", "-", "-"),
                                  tags=[f"{uuid}|{path}|{permissions}|folder"])

        for doc in docs:
            path = doc.get("path", "")
            uuid = doc.get("uuid", "")
            permissions = doc.get("permissions", 0)
            name = path.split("/")[-1] if path else "?"
            version = doc.get("actualVersion", {})
            raw_ver = version.get("name", "-") if isinstance(version, dict) else "-"
            ver_str = str(raw_ver)
            if "." not in ver_str and ver_str != "-":
                ver_str = ver_str + ".0"
            author = doc.get("author", "-")
            date = doc.get("lastModified", "-")
            if date and "T" in date:
                date = date.split("T")[0]
            # tag: uuid|path|permissions|doc
            self._doc_list.insert("", "end", values=(name, ver_str, author, date),
                                  tags=[f"{uuid}|{path}|{permissions}|doc"])
        self._set_status(f"{len(docs)} documento(s) en esta carpeta.")

    def _get_selected_doc_info(self):
        """Retorna (uuid, path, permissions, is_folder) del primer elemento seleccionado."""
        sel = self._doc_list.selection()
        if not sel:
            messagebox.showinfo("Seleccion", "Selecciona un elemento primero.")
            return None, None, 0, False
        tags = self._doc_list.item(sel[0], "tags")
        if not tags:
            return None, None, 0, False
        parts = tags[0].split("|", 3)
        uuid = parts[0]
        path = parts[1] if len(parts) > 1 else ""
        permissions = int(parts[2]) if len(parts) > 2 else 0
        is_folder = len(parts) > 3 and parts[3] == "folder"
        return uuid, path, permissions, is_folder

    def _get_all_selected(self) -> list:
        """Retorna lista de (uuid, path, is_folder) de todos los elementos seleccionados."""
        result = []
        for item in self._doc_list.selection():
            tags = self._doc_list.item(item, "tags")
            if not tags:
                continue
            parts = tags[0].split("|", 3)
            if len(parts) < 2:
                continue
            uuid = parts[0]
            path = parts[1]
            is_folder = len(parts) > 3 and parts[3] == "folder"
            result.append((uuid, path, is_folder))
        return result

    def _get_selected_doc_path(self):
        _, path, _, _ = self._get_selected_doc_info()
        return path

    def _on_doc_double_click(self, event):
        item = self._doc_list.identify_row(event.y)
        if not item:
            return
        tags = self._doc_list.item(item, "tags")
        if not tags:
            return
        parts = tags[0].split("|", 3)
        if len(parts) < 2:
            return
        doc_uuid = parts[0]
        doc_path = parts[1]
        is_folder = len(parts) > 3 and parts[3] == "folder"

        if is_folder:
            # Bloquear el evento del árbol temporalmente para evitar que
            # _on_folder_select recargue la lista cuando sincronizamos el árbol
            self._tree.unbind("<<TreeviewSelect>>")
            self._current_folder_uuid = doc_uuid
            self._current_folder_path = doc_path
            self._folder_label.configure(text=doc_path)
            self._load_documents(doc_uuid)
            self._sync_tree_to_folder(doc_uuid, doc_path)
            # Restaurar el binding después de un momento
            self.after(500, lambda: self._tree.bind("<<TreeviewSelect>>", self._on_folder_select))
        else:
            self._doc_list.selection_set(item)
            self._download_selected()

    def _sync_tree_to_folder(self, folder_uuid: str, folder_path: str):
        """Selecciona y hace visible el nodo en el árbol. Si no existe, expande el padre."""
        def find_node(parent):
            for item in self._tree.get_children(parent):
                vals = self._tree.item(item, "values")
                if vals and vals[0] == folder_uuid:
                    self._tree.selection_set(item)
                    self._tree.see(item)
                    return True
                if find_node(item):
                    return True
            return False

        if find_node(""):
            return

        # No encontrado: buscar el nodo padre y expandirlo
        parent_path = "/".join(folder_path.rstrip("/").split("/")[:-1])

        def find_parent(parent):
            for item in self._tree.get_children(parent):
                vals = self._tree.item(item, "values")
                if vals and len(vals) > 1 and vals[1] == parent_path:
                    return item
                found = find_parent(item)
                if found:
                    return found
            return None

        parent_node = find_parent("")
        if parent_node:
            # Expandir el padre para cargar sus hijos
            children = self._tree.get_children(parent_node)
            if len(children) == 1:
                child_vals = self._tree.item(children[0], "values")
                if child_vals and child_vals[0] == "__loading__":
                    self._tree.delete(children[0])
                    p_vals = self._tree.item(parent_node, "values")
                    p_uuid = p_vals[0]
                    p_path = p_vals[1] if len(p_vals) > 1 else ""
                    self._tree.item(parent_node, open=True)
                    # Cargar hijos y luego seleccionar
                    def after_load():
                        self.after(300, lambda: find_node(""))
                    self._load_tree(p_uuid, p_path, parent_node)
                    self.after(400, lambda: find_node(""))

    # ── Subir archivos ────────────────────────────────────────────────────────

    def _pick_and_upload(self):
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(title="Seleccionar archivos para subir")
        for path in paths:
            self._upload_file(path)

    def _upload_file(self, filepath: str):
        filename = os.path.basename(filepath)

        def do_upload():
            try:
                with open(filepath, "rb") as f:
                    file_bytes = f.read()

                # Buscar si ya existe por nombre en la carpeta actual
                existing_uuid = self.client.get_document_uuid(self._current_folder_uuid, filename)

                if existing_uuid:
                    answer = self._ask_version(filename)
                    if answer is None:
                        return
                    comment = answer if answer else "Nueva versión"
                    self.after(0, lambda: self._set_status(f"Subiendo nueva versión de {filename}..."))
                    self.client.upload_new_version(existing_uuid, filename, file_bytes, comment)
                    self.after(0, lambda: self._set_status(f"✓ Nueva versión de '{filename}' subida."))
                else:
                    self.after(0, lambda: self._set_status(f"Subiendo {filename}..."))
                    self.client.upload_document(self._current_folder_path, filename, file_bytes)
                    self.after(0, lambda: self._set_status(f"✓ '{filename}' subido correctamente."))

                self.after(0, lambda: self._load_documents(self._current_folder_uuid))
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error al subir: {e}", error=True))
                self.after(0, lambda: messagebox.showerror("Error al subir", _friendly_error(e)))

        threading.Thread(target=do_upload, daemon=True).start()

    def _ask_version(self, filename: str):
        """Pregunta al usuario si quiere subir nueva versión y pide comentario."""
        result = [None]
        done = threading.Event()

        def ask():
            ok = messagebox.askyesno(
                "Documento existente",
                f"'{filename}' ya existe en esta carpeta.\n\n¿Subir como nueva versión?"
            )
            if ok:
                comment = simpledialog.askstring(
                    "Comentario de versión",
                    "Comentario (opcional):",
                    initialvalue="Nueva versión"
                ) or "Nueva versión"
                result[0] = comment
            done.set()

        self.after(0, ask)
        done.wait(timeout=60)
        return result[0]

    # ── Descargar / Abrir ─────────────────────────────────────────────────────

    def _download_selected(self):
        doc_uuid, doc_path, _, is_folder = self._get_selected_doc_info()
        if not doc_path:
            return
        filename = doc_path.split("/")[-1]
        self._set_status(f"Descargando {filename}...")

        def do_download():
            try:
                content = self.client.download_document(doc_uuid)

                # Guardar en carpeta Descargas del usuario
                downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
                os.makedirs(downloads_dir, exist_ok=True)

                # Si ya existe, agregar número para no sobreescribir
                dest_path = os.path.join(downloads_dir, filename)
                if os.path.exists(dest_path):
                    name, ext = os.path.splitext(filename)
                    counter = 1
                    while os.path.exists(dest_path):
                        dest_path = os.path.join(downloads_dir, f"{name} ({counter}){ext}")
                        counter += 1

                with open(dest_path, "wb") as f:
                    f.write(content)

                final_name = os.path.basename(dest_path)
                self.after(0, lambda: self._set_status(f"✓ Guardado en Descargas: {final_name}"))

                # Abrir con la aplicación predeterminada del sistema
                if sys.platform == "win32":
                    os.startfile(dest_path)
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", dest_path])
                else:
                    subprocess.Popen(["xdg-open", dest_path])
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error al descargar: {e}", error=True))
                self.after(0, lambda: messagebox.showerror("Error al descargar", _friendly_error(e)))

        threading.Thread(target=do_download, daemon=True).start()

    # ── Versiones ─────────────────────────────────────────────────────────────

    def _show_versions(self):
        doc_uuid, doc_path, _, is_folder = self._get_selected_doc_info()
        if not doc_path:
            return
        filename = doc_path.split("/")[-1]

        def fetch():
            try:
                versions = self.client.get_document_versions(doc_uuid)
                self.after(0, lambda: VersionWindow(self, filename, versions, doc_uuid, self.client,
                                                    on_close=lambda: self._load_documents(self._current_folder_uuid)))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", _friendly_error(e)))

        threading.Thread(target=fetch, daemon=True).start()

    # ── Eliminar ──────────────────────────────────────────────────────────────

    def _delete_selected(self):
        selected = self._get_all_selected()
        if not selected:
            messagebox.showinfo("Seleccion", "Selecciona uno o mas elementos.")
            return

        names = [path.split("/")[-1] for _, path, _ in selected]
        msg = f"Mover {len(selected)} elemento(s) a la Papelera?" if len(selected) > 1 else f"Mover '{names[0]}' a la Papelera?"
        self._set_status("Verificando permisos...")

        def do_check_and_delete():
            try:
                # Verificar permisos de todos
                for uuid, path, is_folder in selected:
                    if not is_folder:
                        perms = self.client.get_document_permissions(uuid)
                        if not self.client.can_delete(perms):
                            name = path.split("/")[-1]
                            self.after(0, lambda n=name: messagebox.showwarning(
                                "Sin permiso", f"No tienes permiso para eliminar '{n}'."))
                            self.after(0, lambda: self._set_status("Sin permiso.", error=True))
                            return

                ok = [False]
                done = __import__("threading").Event()
                self.after(0, lambda: [ok.__setitem__(0, messagebox.askyesno(
                    "Confirmar eliminacion", msg + "\n\nPodras recuperarlos desde Mi Papelera.")),
                    done.set()])
                done.wait(timeout=60)
                if not ok[0]:
                    self.after(0, lambda: self._set_status("Cancelado."))
                    return

                errors = []
                for uuid, path, is_folder in selected:
                    name = path.split("/")[-1]
                    try:
                        self.after(0, lambda n=name: self._set_status(f"Moviendo '{n}'..."))
                        if is_folder:
                            self.client.delete_folder(uuid)
                        else:
                            self.client.move_to_trash(uuid)
                    except Exception as e:
                        errors.append(f"{name}: {e}")

                if errors:
                    self.after(0, lambda: messagebox.showwarning("Errores", "\n".join(errors)))
                self.after(0, lambda: self._set_status(f"{len(selected)} elemento(s) eliminado(s)."))
                self.after(0, lambda: self._load_documents(self._current_folder_uuid))
                self.after(0, self._reload_tree_keeping_state)
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error: {e}", error=True))

        threading.Thread(target=do_check_and_delete, daemon=True).start()

    def _restore_from_trash(self):
        """Recupera un documento o carpeta mostrando un selector de carpeta destino."""
        doc_uuid, doc_path, _, is_folder = self._get_selected_doc_info()
        if not doc_path:
            return
        item_name = doc_path.split("/")[-1]

        def fetch_and_show():
            try:
                root_folders = self.client.get_children_folders(self.client._root_uuid)
                writable = [f for f in root_folders if f.get("permissions", 0) & 2]
                if not writable:
                    self.after(0, lambda: messagebox.showerror(
                        "Sin destino", "No tienes carpetas con permiso de escritura."))
                    return
                self.after(0, lambda: self._show_restore_dialog(
                    doc_uuid, item_name, writable, is_folder))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", _friendly_error(e)))

        threading.Thread(target=fetch_and_show, daemon=True).start()

    def _show_restore_dialog(self, item_uuid: str, item_name: str, folders: list, is_folder: bool = False):
        """Muestra ventana para elegir carpeta destino al recuperar."""
        win = ctk.CTkToplevel(self)
        win.title("Recuperar elemento")
        win.resizable(False, False)
        win.grab_set()
        center_window(win, 420, 460)
        set_favicon(win)

        icon = "🗂" if is_folder else "📄"
        ctk.CTkLabel(win, text=f"Recuperar {icon} '{item_name}' a:",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(12, 4), padx=12, anchor="w")
        ctk.CTkLabel(win, text="Selecciona la carpeta destino:",
                     font=ctk.CTkFont(size=11), text_color="gray").pack(padx=12, anchor="w")

        frame = ctk.CTkFrame(win, fg_color="white", corner_radius=6)
        frame.pack(fill="both", expand=True, padx=12, pady=(6, 4))

        tree = ttk.Treeview(frame, show="tree", selectmode="browse")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)

        def insert_folder(parent_id, folder_list):
            for f in folder_list:
                path = f.get("path", "")
                uuid = f.get("uuid", "")
                name = path.split("/")[-1] if path else uuid
                node = tree.insert(parent_id, "end", text=f"🗂 {name}",
                                   values=[uuid, path])
                if f.get("hasChildren"):
                    tree.insert(node, "end", text="...", values=["__loading__", ""])

        insert_folder("", folders)

        def on_expand(event):
            node = tree.focus()
            children = tree.get_children(node)
            if len(children) == 1 and tree.item(children[0], "values")[0] == "__loading__":
                tree.delete(children[0])
                uuid = tree.item(node, "values")[0]
                try:
                    subs = self.client.get_children_folders(uuid)
                    insert_folder(node, subs)
                except Exception:
                    pass

        tree.bind("<<TreeviewOpen>>", on_expand)

        status = ctk.CTkLabel(win, text="", text_color="red", font=ctk.CTkFont(size=11))
        status.pack(pady=(2, 0))

        def do_restore():
            sel = tree.selection()
            if not sel:
                status.configure(text="Selecciona una carpeta destino.", text_color="red")
                return
            vals = tree.item(sel[0], "values")
            if not vals or vals[0] == "__loading__":
                status.configure(text="Selecciona una carpeta valida.", text_color="red")
                return
            dst_uuid = vals[0]
            dst_name = tree.item(sel[0], "text").replace("🗂 ", "")
            status.configure(text="Recuperando...", text_color="gray")

            def do():
                try:
                    if is_folder:
                        self.client.move_folder(item_uuid, dst_uuid)
                    else:
                        self.client.move_document(item_uuid, dst_uuid)
                    win.after(0, win.destroy)
                    self.after(0, lambda: self._set_status(f"'{item_name}' recuperado en {dst_name}."))
                    self.after(0, lambda: self._load_documents(self._current_folder_uuid))
                    self.after(0, lambda: self._refresh_tree_node(dst_uuid))
                except Exception as e:
                    err = _friendly_error(e)
                    # Si es error de servidor, puede ser nombre duplicado
                    if "servidor" in err.lower():
                        err = f"No se pudo recuperar '{item_name}'.\nPuede que ya exista un elemento con ese nombre en la carpeta destino."
                    win.after(0, lambda m=err: status.configure(text=m, text_color="red"))

            threading.Thread(target=do, daemon=True).start()

        ctk.CTkButton(win, text="↩ Recuperar aqui", command=do_restore,
                      width=300, height=36,
                      fg_color="#2e7d32", hover_color="#1b5e20").pack(pady=(4, 14))

    def _purge_from_trash(self):
        """Elimina definitivamente elementos de la papelera."""
        selected = self._get_all_selected()
        if not selected:
            messagebox.showinfo("Seleccion", "Selecciona uno o mas elementos.")
            return

        # Filtrar la carpeta __deleted__ que es interna
        selected = [(u, p, f) for u, p, f in selected if "__deleted__" not in p]
        if not selected:
            return

        docs = [(u, p) for u, p, f in selected if not f]
        folders = [(u, p) for u, p, f in selected if f]
        total = len(selected)

        msg = f"Eliminar {total} elemento(s) de forma PERMANENTE?" if total > 1 \
              else f"Eliminar '{selected[0][1].split('/')[-1]}' de forma PERMANENTE?"

        ok = messagebox.askyesno("Eliminar definitivamente",
                                 msg + "\n\nEsta accion no se puede deshacer.", icon="warning")
        if not ok:
            return

        self._set_status(f"Eliminando {total} elemento(s)...")

        def do():
            errors = []
            for uuid, path in docs:
                name = path.split("/")[-1]
                try:
                    self.client.purge_document(uuid)
                except Exception as e:
                    errors.append(f"{name}: {_friendly_error(e)}")
            for uuid, path in folders:
                name = path.split("/")[-1]
                try:
                    self.client.purge_folder(uuid)
                except Exception as e:
                    errors.append(f"{name}: {_friendly_error(e)}")
            if errors:
                self.after(0, lambda: messagebox.showwarning("Errores", "\n".join(errors)))
            self.after(0, lambda: self._set_status(f"{total} elemento(s) eliminado(s) definitivamente."))
            self.after(0, lambda: self._load_documents(self._current_folder_uuid))

        threading.Thread(target=do, daemon=True).start()

    # ── Eliminar carpeta ──────────────────────────────────────────────────────

    def _delete_folder(self):
        """Elimina la carpeta seleccionada si tiene permisos."""
        if self._current_folder_path in ("__trash__", "/okm:root", ""):
            messagebox.showinfo("No permitido", "No se puede eliminar esta carpeta.")
            return

        folder_name = self._current_folder_path.split("/")[-1]

        def check_and_delete():
            try:
                perms = self.client.get_folder_permissions(self._current_folder_uuid)
                if not self.client.can_delete(perms):
                    self.after(0, lambda: messagebox.showwarning(
                        "Sin permiso", f"No tienes permiso para eliminar '{folder_name}'."))
                    return

                ok = [False]
                done = __import__("threading").Event()

                def ask():
                    ok[0] = messagebox.askyesno(
                        "Eliminar carpeta",
                        f"Eliminar la carpeta '{folder_name}' y todo su contenido?\n\n"
                        f"Se movera a la papelera de OpenKM."
                    )
                    done.set()

                self.after(0, ask)
                done.wait(timeout=60)
                if not ok[0]:
                    return

                self.after(0, lambda: self._set_status(f"Eliminando carpeta '{folder_name}'..."))
                self.client.delete_folder(self._current_folder_uuid)

                # Calcular carpeta padre
                parts = self._current_folder_path.rstrip("/").rsplit("/", 1)
                parent_path = parts[0] if len(parts) > 1 else "/okm:root"

                # Buscar UUID del padre en el árbol y recargar sus hijos
                def find_node(parent, uuid):
                    for item in self._tree.get_children(parent):
                        vals = self._tree.item(item, "values")
                        if vals and vals[0] == uuid:
                            return item
                        found = find_node(item, uuid)
                        if found:
                            return found
                    return None

                def reload_parent():
                    # Buscar el nodo de la carpeta eliminada y eliminarlo del árbol
                    deleted_node = find_node("", self._current_folder_uuid)
                    if deleted_node:
                        parent_node = self._tree.parent(deleted_node)
                        self._tree.delete(deleted_node)
                        # Recargar hijos del padre
                        if parent_node:
                            parent_vals = self._tree.item(parent_node, "values")
                            p_uuid = parent_vals[0] if parent_vals else self.client._root_uuid
                            p_path = parent_vals[1] if len(parent_vals) > 1 else parent_path
                            for child in self._tree.get_children(parent_node):
                                self._tree.delete(child)
                            self._load_tree(p_uuid, p_path, parent_node)
                    else:
                        root = self.client.get_root()
                        self._load_tree(root["uuid"], root["path"], "")

                self.after(0, reload_parent)
                self.after(0, lambda: self._folder_label.configure(text=parent_path))
                self.after(0, lambda: self._set_status(f"Carpeta '{folder_name}' eliminada."))
                self.after(0, lambda: self._doc_list.delete(*self._doc_list.get_children()))
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error: {e}", error=True))
                self.after(0, lambda: messagebox.showerror("Error", _friendly_error(e)))

        threading.Thread(target=check_and_delete, daemon=True).start()

    # ── Renombrar carpeta ─────────────────────────────────────────────────────

    def _rename_folder(self):
        if self._current_folder_path in ("__trash__", "/okm:root", ""):
            messagebox.showinfo("No permitido", "No se puede renombrar esta carpeta.")
            return

        current_name = self._current_folder_path.split("/")[-1]

        def check_and_rename():
            try:
                perms = self.client.get_folder_permissions(self._current_folder_uuid)
                if not self.client.can_create_folder(perms):
                    self.after(0, lambda: messagebox.showwarning(
                        "Sin permiso", "No tienes permiso para renombrar esta carpeta."))
                    return
                self.after(0, lambda: self._show_rename_dialog(current_name))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", _friendly_error(e)))

        threading.Thread(target=check_and_rename, daemon=True).start()

    def _show_rename_dialog(self, current_name: str):
        win = ctk.CTkToplevel(self)
        win.title("Renombrar carpeta")
        win.resizable(False, False)
        win.grab_set()
        center_window(win, 380, 180)
        set_favicon(win)

        ctk.CTkLabel(win, text="Nuevo nombre para la carpeta:",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(16, 8), padx=16, anchor="w")

        name_var = ctk.StringVar(value=current_name)
        entry = ctk.CTkEntry(win, textvariable=name_var, width=340)
        entry.pack(padx=16)
        entry.select_range(0, "end")
        entry.focus()

        status = ctk.CTkLabel(win, text="", text_color="red", font=ctk.CTkFont(size=11))
        status.pack(pady=(4, 0))

        def do_rename():
            new_name = name_var.get().strip()
            if not new_name or new_name == current_name:
                status.configure(text="Escribe un nombre diferente.")
                return
            status.configure(text="Renombrando...", text_color="gray")

            def do():
                try:
                    self.client.rename_folder(self._current_folder_uuid, new_name)
                    new_path = "/".join(self._current_folder_path.split("/")[:-1]) + "/" + new_name
                    win.after(0, win.destroy)
                    self.after(0, lambda: self._set_status(f"Carpeta renombrada a '{new_name}'."))
                    self.after(0, lambda: self._folder_label.configure(text=new_path))
                    self._current_folder_path = new_path

                    # Actualizar el nodo en el árbol directamente
                    def update_tree_node():
                        def find_node(parent, uuid):
                            for item in self._tree.get_children(parent):
                                vals = self._tree.item(item, "values")
                                if vals and vals[0] == self._current_folder_uuid:
                                    return item
                                found = find_node(item, uuid)
                                if found:
                                    return found
                            return None
                        node = find_node("", self._current_folder_uuid)
                        if node:
                            self._tree.item(node, text=f"🗂 {new_name}",
                                            values=[self._current_folder_uuid, new_path])

                    self.after(0, update_tree_node)
                except Exception as e:
                    win.after(0, lambda: status.configure(text=f"Error: {e}", text_color="red"))

            threading.Thread(target=do, daemon=True).start()

        ctk.CTkButton(win, text="Renombrar", command=do_rename, width=340).pack(pady=(4, 16))
        win.bind("<Return>", lambda e: do_rename())

    # ── Crear carpeta ─────────────────────────────────────────────────────────

    def _create_folder(self):
        """Crea una subcarpeta en la carpeta actualmente seleccionada."""
        if self._current_folder_path == "__trash__":
            messagebox.showinfo("No permitido", "No se pueden crear carpetas en la Papelera.")
            return

        def check_and_create():
            try:
                perms = self.client.get_folder_permissions(self._current_folder_uuid)
                if not self.client.can_create_folder(perms):
                    self.after(0, lambda: messagebox.showwarning(
                        "Sin permiso", "No tienes permiso para crear carpetas aqui."))
                    return
                self.after(0, lambda: self._show_create_folder_dialog())
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", _friendly_error(e)))

        threading.Thread(target=check_and_create, daemon=True).start()

    def _show_create_folder_dialog(self):
        win = ctk.CTkToplevel(self)
        win.title("Nueva carpeta")
        win.resizable(False, False)
        win.grab_set()
        center_window(win, 380, 200)
        set_favicon(win)

        ctk.CTkLabel(win, text=f"Crear carpeta en:",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(16, 2), padx=16, anchor="w")
        ctk.CTkLabel(win, text=self._current_folder_path,
                     font=ctk.CTkFont(size=11), text_color="gray",
                     wraplength=340).pack(padx=16, anchor="w")

        name_var = ctk.StringVar()
        entry = ctk.CTkEntry(win, textvariable=name_var,
                             placeholder_text="Nombre de la carpeta", width=340)
        entry.pack(pady=(12, 4), padx=16)
        entry.focus()

        status = ctk.CTkLabel(win, text="", text_color="red", font=ctk.CTkFont(size=11))
        status.pack()

        def do_create():
            name = name_var.get().strip()
            if not name:
                status.configure(text="Escribe un nombre para la carpeta.")
                return
            status.configure(text="Creando...", text_color="gray")

            def do():
                try:
                    self.client.create_folder(self._current_folder_uuid, name)
                    win.after(0, win.destroy)
                    self.after(0, lambda: self._set_status(f"Carpeta '{name}' creada."))
                    # Recargar hijos del nodo actual en el árbol
                    self.after(0, self._refresh_current_node)
                except Exception as e:
                    win.after(0, lambda: status.configure(
                        text=f"Error: {_friendly_error(e)}", text_color="red"))

            threading.Thread(target=do, daemon=True).start()

        ctk.CTkButton(win, text="Crear carpeta", command=do_create,
                      width=340).pack(pady=(4, 16))
        win.bind("<Return>", lambda e: do_create())

    # ── Utilidades ────────────────────────────────────────────────────────────

    def _get_expanded_uuids(self) -> set:
        """Retorna los UUIDs de los nodos actualmente expandidos."""
        expanded = set()
        def walk(node):
            if self._tree.item(node, "open"):
                vals = self._tree.item(node, "values")
                if vals and vals[0] not in ("__loading__", "__trash__", "__no_trash__"):
                    expanded.add(vals[0])
            for child in self._tree.get_children(node):
                walk(child)
        for root_node in self._tree.get_children(""):
            walk(root_node)
        return expanded

    def _restore_expanded(self, uuids: set):
        """Expande los nodos que estaban abiertos antes de recargar."""
        def walk(node):
            vals = self._tree.item(node, "values")
            if vals and vals[0] in uuids:
                self._tree.item(node, open=True)
            for child in self._tree.get_children(node):
                walk(child)
        for root_node in self._tree.get_children(""):
            walk(root_node)

    def _refresh_current_node(self):
        """Recarga los hijos del nodo actual en el árbol y lo expande."""
        self._refresh_tree_node(self._current_folder_uuid, self._current_folder_path)

    def _refresh_tree_node(self, folder_uuid: str, folder_path: str = ""):
        """Recarga los hijos de cualquier nodo en el árbol por UUID."""
        def find_node(parent):
            for item in self._tree.get_children(parent):
                vals = self._tree.item(item, "values")
                if vals and vals[0] == folder_uuid:
                    return item
                found = find_node(item)
                if found:
                    return found
            return None

        node = find_node("")
        if node:
            path = folder_path or (self._tree.item(node, "values")[1] if len(self._tree.item(node, "values")) > 1 else "")
            for child in self._tree.get_children(node):
                self._tree.delete(child)
            self._tree.item(node, open=True)
            self._load_tree(folder_uuid, path, node)
        else:
            root = self.client.get_root()
            self._load_tree(root["uuid"], root["path"], "")

    def _reload_tree_keeping_state(self):
        """Recarga solo los hijos del nodo actualmente seleccionado en el árbol."""
        # Buscar el nodo del árbol que corresponde a la carpeta actual
        def find_node(parent, uuid):
            for item in self._tree.get_children(parent):
                vals = self._tree.item(item, "values")
                if vals and vals[0] == uuid:
                    return item
                found = find_node(item, uuid)
                if found:
                    return found
            return None

        # Encontrar el nodo padre de la carpeta actual
        node = find_node("", self._current_folder_uuid)
        if node:
            # Borrar hijos y recargar
            for child in self._tree.get_children(node):
                self._tree.delete(child)
            self._load_tree(self._current_folder_uuid, self._current_folder_path, node)
        else:
            # Fallback: recargar todo desde raíz
            root = self.client.get_root()
            self._load_tree(root["uuid"], root["path"], "")

    # ── Renombrar documento ───────────────────────────────────────────────────

    def _rename_document(self):
        doc_uuid, doc_path, _, is_folder = self._get_selected_doc_info()
        if not doc_path:
            return
        if is_folder:
            messagebox.showinfo("Renombrar", "Para renombrar carpetas usa el boton 'Renombrar' de la barra superior.")
            return
        current_name = doc_path.split("/")[-1]

        win = ctk.CTkToplevel(self)
        win.title("Renombrar archivo")
        win.resizable(False, False)
        win.grab_set()
        center_window(win, 400, 180)
        set_favicon(win)

        ctk.CTkLabel(win, text="Nuevo nombre del archivo:",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(16, 6), padx=16, anchor="w")

        name_var = ctk.StringVar(value=current_name)
        entry = ctk.CTkEntry(win, textvariable=name_var, width=360)
        entry.pack(padx=16)
        entry.select_range(0, "end")
        entry.focus()

        status = ctk.CTkLabel(win, text="", text_color="red", font=ctk.CTkFont(size=11))
        status.pack(pady=(4, 0))

        def do_rename():
            new_name = name_var.get().strip()
            if not new_name or new_name == current_name:
                status.configure(text="Escribe un nombre diferente.")
                return
            status.configure(text="Renombrando...", text_color="gray")

            def do():
                try:
                    self.client.rename_document(doc_uuid, new_name)
                    win.after(0, win.destroy)
                    self.after(0, lambda: self._set_status(f"Archivo renombrado a '{new_name}'."))
                    self.after(0, lambda: self._load_documents(self._current_folder_uuid))
                except Exception as e:
                    win.after(0, lambda: status.configure(
                        text=_friendly_error(e), text_color="red"))

            threading.Thread(target=do, daemon=True).start()

        ctk.CTkButton(win, text="Renombrar", command=do_rename, width=360).pack(pady=(4, 16))
        win.bind("<Return>", lambda e: do_rename())

    def _refresh(self):
        root = self.client.get_root()
        self._load_tree(root["uuid"], root["path"], "")
        self._load_documents(self._current_folder_uuid)

    def _set_status(self, msg: str, error: bool = False):
        color = "red" if error else "gray"
        self._statusbar.configure(text=msg, text_color=color)


# ── Ventana de Versiones ──────────────────────────────────────────────────────

class VersionWindow(ctk.CTkToplevel):
    def __init__(self, parent, filename: str, versions: list, doc_uuid: str, client, on_close=None):
        super().__init__(parent)
        self.title(f"Versiones - {filename}")
        center_window(self, 560, 340)
        self._filename = filename
        self._doc_uuid = doc_uuid
        self._client = client
        set_favicon(self)

        if on_close:
            self.protocol("WM_DELETE_WINDOW", lambda: [on_close(), self.destroy()])

        ctk.CTkLabel(self, text=f"Historial de versiones: {filename}",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(10, 4), padx=10, anchor="w")

        frame = ctk.CTkFrame(self, fg_color="white", corner_radius=6)
        frame.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        cols = ("version", "autor", "fecha", "comentario")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        self._tree.heading("version", text="Versión")
        self._tree.heading("autor", text="Autor")
        self._tree.heading("fecha", text="Fecha")
        self._tree.heading("comentario", text="Comentario")
        self._tree.column("version", width=70, anchor="center")
        self._tree.column("autor", width=110)
        self._tree.column("fecha", width=120)
        self._tree.column("comentario", width=220)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)

        for v in versions:
            raw_name = v.get("name", "-")
            # Normalizar: 1 (int) -> "1.0", 1.1 (float) -> "1.1"
            ver_str = str(raw_name)
            if "." not in ver_str and ver_str != "-":
                ver_str = ver_str + ".0"
            author = v.get("author", "-")
            date = v.get("created", "-")
            if date and "T" in date:
                date = date.split("T")[0]
            comment = v.get("comment", "")
            actual = v.get("actual", False)
            tag = "actual" if actual else ""
            self._tree.insert("", "end", values=(ver_str, author, date, comment),
                              tags=[ver_str, tag])

        # Resaltar versión actual
        self._tree.tag_configure("actual", background="#e3f2fd")

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(btn_row, text="Selecciona una versión y:",
                     font=ctk.CTkFont(size=11), text_color="gray").pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="⬇ Descargar esa versión", width=180,
                      command=self._download_version).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btn_row, text="↩ Restaurar como actual", width=180,
                      fg_color="#e65100", hover_color="#bf360c",
                      command=self._restore_version).pack(side="left")

        self._status = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=11))
        self._status.pack(pady=(0, 6))

        self.grab_set()

    def _get_selected_version(self):
        sel = self._tree.selection()
        if not sel:
            messagebox.showinfo("Selección", "Selecciona una versión primero.", parent=self)
            return None
        tags = self._tree.item(sel[0], "tags")
        # El primer tag es el nombre de versión (ej: "1.0")
        return tags[0] if tags else None

    def _download_version(self):
        ver_id = self._get_selected_version()
        if not ver_id:
            return
        self._status.configure(text=f"Descargando versión {ver_id}...", text_color="gray")

        def do():
            try:
                content = self._client.get_version_content(self._doc_uuid, ver_id)
                downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
                name, ext = os.path.splitext(self._filename)
                dest = os.path.join(downloads_dir, f"{name}_v{ver_id}{ext}")
                counter = 1
                while os.path.exists(dest):
                    dest = os.path.join(downloads_dir, f"{name}_v{ver_id} ({counter}){ext}")
                    counter += 1
                with open(dest, "wb") as f:
                    f.write(content)
                self.after(0, lambda: self._status.configure(
                    text=f"✓ Guardado: {os.path.basename(dest)}", text_color="green"))
                if sys.platform == "win32":
                    os.startfile(dest)
            except Exception as e:
                self.after(0, lambda: self._status.configure(text=f"Error: {e}", text_color="red"))

        threading.Thread(target=do, daemon=True).start()

    def _restore_version(self):
        ver_id = self._get_selected_version()
        if not ver_id:
            return
        ok = messagebox.askyesno(
            "Restaurar versión",
            f"¿Restaurar la versión {ver_id} como la versión actual?\n\n"
            f"Se creará una nueva versión con el contenido de la {ver_id}.\n"
            f"El historial anterior no se borra.",
            parent=self
        )
        if not ok:
            return
        self._status.configure(text=f"Restaurando versión {ver_id}...", text_color="gray")

        def do():
            try:
                self._client.restore_version(self._doc_uuid, ver_id)
                self.after(0, lambda: self._status.configure(
                    text=f"✓ Versión {ver_id} restaurada como actual.", text_color="green"))
            except Exception as e:
                self.after(0, lambda: self._status.configure(text=f"Error: {e}", text_color="red"))

        threading.Thread(target=do, daemon=True).start()


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = LoginWindow()
    app.mainloop()
