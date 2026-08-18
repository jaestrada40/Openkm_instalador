import requests
s = requests.Session()
s.auth = ('jloarca', 'Guate2026?')
s.headers.update({'Accept': 'application/json'})

parent_uuid = '75fd1b7c-4aa0-494d-82f6-e4b759dca4ad'
r = s.get('http://172.17.25.144:8080/OpenKM/services/rest/folder/getProperties',
    params={'fldId': parent_uuid}, timeout=10)
parent_path = r.json().get('folder', {}).get('path', '')
new_path = parent_path + '/prueba_test'
print('path:', repr(new_path))

xml_str = '<?xml version="1.0" encoding="UTF-8"?><folder><path>' + new_path + '</path></folder>'
xml_bytes = xml_str.encode('utf-8')
r2 = s.post('http://172.17.25.144:8080/OpenKM/services/rest/folder/create',
    data=xml_bytes,
    headers={'Content-Type': 'application/xml;charset=UTF-8', 'Accept': 'application/json'},
    timeout=10)
print('create UTF-8:', r2.status_code, r2.text[:200])
