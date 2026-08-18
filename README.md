# OpenKM Desktop

Cliente de escritorio para OpenKM Community 6.3.x

## Requisitos para compilar (solo el desarrollador)
- Python 3.10+
- pip

## Compilar el .exe
```
build.bat
```
El ejecutable queda en `dist/OpenKM Desktop.exe`

## Para el usuario final
Solo entregar el archivo `OpenKM Desktop.exe`. No requiere instalación.

## Drag & Drop
Para activar drag & drop nativo instalar también:
```
pip install tkinterdnd2
```
Y compilar con:
```
pyinstaller --onefile --windowed --name "OpenKM Desktop" --hidden-import tkinterdnd2 main.py
```
Sin tkinterdnd2 la app funciona igual pero usando el botón "Seleccionar archivo".
