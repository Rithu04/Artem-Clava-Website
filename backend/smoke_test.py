"""API smoke test. Run only against a disposable test database."""
import json, sys, urllib.error, urllib.request, uuid
from http.cookiejar import CookieJar
BASE=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8002').rstrip('/')
opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
def call(path, method='GET', payload=None, expected=200):
    data=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request(BASE+path,data=data,method=method,headers={'Content-Type':'application/json'})
    try:
        with opener.open(req,timeout=10) as r: body,status=json.loads(r.read()),r.status
    except urllib.error.HTTPError as e: body,status=json.loads(e.read()),e.code
    assert status==expected, f'{method} {path}: expected {expected}, got {status}: {body}'
    print(f'PASS {method} {path} -> {status}')
    return body
def main():
    assert call('/health')['status']=='healthy'
    call('/about')
    email=f'api-smoke-{uuid.uuid4().hex[:10]}@example.com'; password='SmokeTest!2026-Safe'
    assert call('/auth/register','POST',{'name':'API Smoke Test','email':email,'password':password},201)['success']
    call('/auth/register','POST',{'name':'API Smoke Test','email':email,'password':password},409)
    call('/auth/login','POST',{'email':email,'password':password})
    assert call('/auth/me')['user']['email']==email
    assert call('/enquiries','POST',{'name':'API Smoke Test','email':email,'service':'Wall Murals','message':'Checking the enquiry API flow.'},201)['success']
    assert call('/auth/my-enquiries')['total']>=1
    call('/admin/enquiries',expected=403)
    call('/auth/logout','POST'); call('/auth/me',expected=401)
    print('All Artem Clava API smoke tests passed.')
if __name__=='__main__': main()
