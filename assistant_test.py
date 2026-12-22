"""Exercise the assistant and admin actions using a disposable DB, no external calls."""
import os
from playwright.sync_api import sync_playwright
from smoke_test import run

def exercise(base,password):
    import server,database
    assert not database.dsn and database.folder.parent.name.startswith('.pgtest-')
    server.Site.log_message=lambda *args:None
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page=b.new_page(viewport={"width":360,"height":800})
        page.set_default_timeout(6000)
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("dialog",lambda d:d.accept())
        def shot(label):
            if os.getenv('CHECKOUT_SHOTS'):page.screenshot(path='/tmp/ask-'+label+'.png')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
            assert not errors,errors
        def chat(text):
            page.fill('#aiAsk input',text)
            page.press('#aiAsk input','Enter')
            return page.locator('#aiLog div').last.inner_text()
        def action(label):
            page.locator('#aiAction').get_by_role("button",name=label,exact=True).click()
        def api(path,d=None):
            r=page.request.get(base+path) if d is None else page.request.post(base+path,data=d)
            assert r.ok,(path,r.status)
            return r.json()
        def dashboard():return api('/api/dashboard')
        def players():return dashboard()['players']
        api('/api/login',dict(user='admin123',password=password))
        c=dashboard()['config']
        api('/api/config',dict(version=c['version'],info=dict(c['info'],whatsapp='9000000000'),
            questions=c['questions']+[['Can I bring a folding stool?','Only outside the playing area.']]))
        assert 'merchant' not in api('/assistant')
        page.goto(base+'/')
        page.click('#aiToggle')
        page.wait_for_selector('#aiAsk input')
        shot("home")
        action("WhatsApp")
        page.wait_for_selector("#waPanel")
        page.click("#waClose")
        page.click("#aiToggle")
        assert '12' in chat('What is TCTH?')
        chat('registration')
        action('Cancel')
        assert '12' in chat("Minimum age kitni honi chahiye?")
        assert "Only outside" in chat('Can I bring a folding stool?')
        assert '1,199' in chat("ऑलराउंडर की फीस कितनी है?")
        assert '999' in chat("and bowler?")
        assert 'Jaipur' in chat("जयपुर में ट्रायल कब है?")
        assert '199' in chat("kitne paise lagenge")
        shot("answers")
        chat('mera registration kar do')
        assert page.input_value('#aiAction [name=trial]')=='Jaipur'
        assert page.input_value('#aiAction [name=role]')=='Bowler'
        page.select_option('#aiAction [name=plan]','partial')
        shot('trial')
        action('Next')
        page.fill('#aiAction [name=name]','Cricket Example')
        page.fill('#aiAction [name=phone]','9111111111')
        page.select_option('#aiAction [name=state]','Rajasthan')
        action('Review')
        shot('review')
        assert not players()
        action('Confirm registration')
        page.wait_for_selector('#aiAction .main')
        page.get_by_text("Application saved.",exact=False).wait_for()
        assert len(players())==1
        player=players()[0]
        assert player['token_fee']==199 and player['trials']=='Jaipur'
        shot('saved')
        action("Open status")
        page.wait_for_selector(".checkout")
        assert player["player"] in page.inner_text(".checkout")
        page.click("#aiToggle")
        page.wait_for_selector("#aiAsk input")
        chat("check my payment status")
        page.fill('#aiAction input',player['player'])
        action('Check')
        page.get_by_text("Payment · Unpaid",exact=False).wait_for()
        chat("result")
        page.fill('#aiAction input',player['phone'])
        action('Check')
        page.get_by_text('No published results',exact=False).wait_for()
        page.click('#aiClose')
        page.click('#waToggle')
        page.wait_for_selector('#waPanel')
        page.goto(base+'/admin/#registrations')
        page.click('[data-id]')
        page.wait_for_selector('#deleteRegistration')
        a=page.locator('#edit [type=submit]').bounding_box()
        d=page.locator('#deleteRegistration').bounding_box()
        assert abs(a['y']-d['y'])<2 and a['x']<d['x']
        page.locator('#deleteRegistration').scroll_into_view_if_needed()
        shot('admin')
        page.click('#deleteRegistration')
        page.click('#record .close')
        assert len(players())==1
        assert page.locator('th').all_text_contents()[-2:]==['Submitted (UTC)','Delete']
        page.goto(base+'/admin/#settings')
        page.fill('#settings [name=whatsapp]','+91 9111111111')
        assert '+919111111111' in page.inner_text('#waPreview')
        with page.expect_response(base+'/api/config') as saved:page.click('.whatsappSetting button')
        assert saved.value.ok
        page.goto(base+'/trials/jaipur/')
        assert page.get_attribute('#waChat','href').startswith('https://wa.me/919111111111')
        page.set_viewport_size({'width':1366,'height':860})
        page.click('#aiToggle')
        page.wait_for_selector('#aiAsk input')
        shot('desktop')
        print('Assistant, EN/HI/Hinglish, live FAQ, confirmed signup, payment and result lookup, WhatsApp and deletion controls passed')
        b.close()

if __name__=='__main__':run(exercise)
