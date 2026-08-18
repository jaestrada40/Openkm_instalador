import requests

s = requests.Session()

# Login
login = s.post('http://172.17.25.144:8080/OpenKM/j_spring_security_check',
    data={'j_username': 'jloarca', 'j_password': 'Guate2026?'},
    allow_redirects=True, timeout=10)
print('Login:', login.status_code)

# Ver el formulario de UserConfig para saber los campos exactos
r = s.get('http://172.17.25.144:8080/OpenKM/frontend/UserConfig', timeout=10)
# Buscar campos del formulario
import re
inputs = re.findall(r'<input[^>]+name=["\']([^"\']+)["\'][^>]*>', r.text)
print('Campos del formulario:', inputs)

# Buscar action del form
actions = re.findall(r'action=["\']([^"\']+)["\']', r.text)
print('Actions:', actions)
