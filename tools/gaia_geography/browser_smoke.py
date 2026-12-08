"""Optional UI acceptance check. Requires Playwright and a Chromium installation."""
import argparse, shutil, threading, base64
from urllib.request import urlopen
from urllib.error import HTTPError
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from atlas import Atlas, server

def run(executable=None, harness=False):
    s=server(Atlas()); t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
            errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
            if harness:
                # No browser network navigation: exercise real local HTTP responses through
                # a narrowly scoped test transport on the blank document.
                def request(path):
                    if not path.startswith('/') or path.startswith('//'): raise ValueError('local test routes only')
                    try: response=urlopen(f'http://127.0.0.1:{s.server_port}'+path)
                    except HTTPError as e: response=e
                    with response as r:
                        return {'status':r.code,'type':r.headers.get('Content-Type'),'body':base64.b64encode(r.read()).decode()}
                page.expose_function('atlasTestRequest',request)
                page.evaluate("""() => {window.fetch=async (path)=>{let r=await window.atlasTestRequest(path);let bytes=Uint8Array.from(atob(r.body),c=>c.charCodeAt(0));return new Response(bytes,{status:r.status,headers:{'Content-Type':r.type}})}}""")
                page.set_content(Path(__file__).with_name('atlas.html').read_text(encoding='utf8'))
            else: page.goto(f'http://127.0.0.1:{s.server_port}/')
            page.wait_for_function("document.querySelectorAll('#layer option').length===23 && document.querySelector('#notice').textContent==='' ")
            assert page.locator('#map').evaluate('(c)=>c.getContext("2d").getImageData(500,250,1,1).data[3]')==255
            page.locator('#plus').click();expect(page.locator('#view')).to_contain_text('2.00×');page.locator('#reset').click();expect(page.locator('#view')).to_contain_text('1.00×')
            page.locator('#layer').select_option('gravity_g');expect(page.locator('#notice')).to_have_text('');expect(page.locator('#legend')).to_contain_text('1g')
            page.locator('#map').click(position={'x':300,'y':180});expect(page.locator('#point')).to_contain_text('Брамфатура');expect(page.locator('#point')).to_contain_text('Экологические профили');expect(page.locator('#point')).to_contain_text('Давление среды')
            for k,v in {'x':'100.5','y':'100.5','z':'0','year':'0'}.items():page.locator('#'+k).fill(v)
            page.locator('#inspect').click();expect(page.locator('#point')).to_contain_text('X 100,5')
            with page.expect_download() as dl:page.get_by_role('button',name='Скачать JSON точки').click()
            assert dl.value.suggested_filename=='gaia_point.json'
            page.locator('#vertical').click();expect(page.locator('#profile canvas')).to_be_visible();expect(page.locator('#profile tr')).to_have_count(34)
            with page.expect_download() as dl:page.get_by_role('button',name='Скачать JSON разреза').click()
            assert dl.value.suggested_filename=='gaia_vertical.json'
            page.locator('#layer').select_option('planar_count');expect(page.locator('#notice')).to_have_text('',timeout=30000);expect(page.locator('#legend')).to_contain_text('Количество связей')
            page.locator('#plus').click();page.wait_for_timeout(300);expect(page.locator('#notice')).to_have_text('',timeout=30000)
            page.locator('#locate').click();page.wait_for_timeout(300);expect(page.locator('#notice')).to_have_text('',timeout=30000)
            page.locator('#layer').select_option('detail_relief');expect(page.locator('#notice')).to_have_text('',timeout=30000)
            page.locator('#x').fill('-1');page.locator('#inspect').click();expect(page.locator('#point')).to_contain_text('Ошибка')
            assert not errors,errors
            browser.close()
    finally:s.shutdown();s.server_close();t.join()
    print('Browser smoke: PASS ('+('test transport; no browser HTTP navigation' if harness else 'direct browser HTTP')+'; layers, zoom, map click, coordinate query, exports, vertical profile, procedural layers, invalid query)')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium',default=shutil.which('chromium'));parser.add_argument('--harness',action='store_true');a=parser.parse_args();run(a.chromium,a.harness)
