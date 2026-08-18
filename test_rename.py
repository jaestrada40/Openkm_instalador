import requests
s = requests.Session()
s.auth = ('jloarca', 'Km#7421Ax')
s.headers.update({'Accept': 'application/json'})

# Buscar doc en 1. Constitucion Politica
r = s.get('http://172.17.25.144:8080/OpenKM/services/rest/document/getChildren',
    params={'fldId': 'aae6fc59-ceb0-4f73-bee4-22fcf91f7278'}, timeout=10)
docs = r.json().get('documents', {})
dl = docs.get('document', []) if docs and docs != '' else []
if isinstance(dl, dict): dl = [dl]
print('Docs:', len(dl))

if dl:
    doc = dl[0]
    uuid = doc.get('uuid')
    name = doc.get('path','').split('/')[-1]
    print('Doc:', name, '| uuid:', uuid)

    # Probar rename con PUT
    r2 = s.put('http://172.17.25.144:8080/OpenKM/services/rest/document/rename',
        params={'docId': uuid, 'newName': name}, timeout=10)
    print('rename PUT:', r2.status_code, r2.text[:200])

    # Probar con GET
    r3 = s.get('http://172.17.25.144:8080/OpenKM/services/rest/document/rename',
        params={'docId': uuid, 'newName': name}, timeout=10)
    print('rename GET:', r3.status_code, r3.text[:200])
