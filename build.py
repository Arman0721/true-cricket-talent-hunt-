import handbook
import database
from pathlib import Path
import cms
cities=[
('Patna','Bihar','Hajipur, Danapur and Bihta','If you are crossing the Ganga from Hajipur, allow extra time for bridge traffic.'),
('Indore','Madhya Pradesh','Dewas, Mhow and Ujjain','If you are coming from Ujjain or Dewas, check the earliest bus against your reporting time.'),
('Lucknow','Uttar Pradesh','Barabanki, Unnao and Sitapur','Check whether the ground is near a Metro station before planning the last part of your trip.'),
('Gwalior','Madhya Pradesh','Morena, Dabra and Bhind','Travelling from Dabra or Morena? Leave time to reach the ground from Gwalior Junction.'),
('Jaipur','Rajasthan','Dausa, Tonk and Ajmer','Pack water and a cap for outdoor sessions, especially if you are travelling in the afternoon.'),
('Roorkee','Uttarakhand','Haridwar, Laksar and Saharanpur','Check road conditions on the Haridwar route if travelling during pilgrimage season.'),
('Delhi','Delhi NCR','Noida, Gurugram and Ghaziabad','Plan Metro changes and check the nearest exit to the ground once the address is available.'),
('Mumbai','Maharashtra','Thane, Navi Mumbai and Kalyan','Check the suburban railway line and any weekend service changes before you travel.'),
('Kolkata','West Bengal','Howrah, Salt Lake and Barrackpore','If you are arriving at Howrah, factor in time to cross the river for venues on the east bank.')]
source=Path('template.html').read_text()
from html import escape
default_questions=[
 ('Is my trial slot confirmed when I register?','Registration is complete after payment verification. Wait for an invitation with the ground address, date and reporting time before travelling.'),
 ('Can a parent register a player?','Yes. A parent or guardian must submit the form for anyone under 18. Use the player’s name and an adult’s contact number. Age groups will be announced with each trial.'),
 ('How much does it cost?','Pay the role fee in full online or pay a separate ₹199 token now and the full role fee at the ground. Both options include a free T-shirt after approval. Select a role to compare totals.'),
 ('Who can register?',handbook.AGE),
 ('Can I request a refund?',handbook.REFUNDS+' Include the payment date, amount and reference when you contact the organiser.'),
 ('Can I play as an all-rounder?','Choose All-rounder on the form. Prepare for both batting and bowling, and tell the coach which skill you consider your stronger one.'),
 ('What if my city is missing?','Select one or more nearby trial cities that you can travel to. Choose as many locations as you need.'),
 ('What kit should I bring?','Bring suitable shoes, water, your personal cricket gear and protective equipment. Check the trial invitation for surface restrictions and required ID.')]
gallery_defaults=[f'practice-{i}.webp' for i in range(4)]+['61.webp','58.webp','59.webp','55.webp']
photo_titles={
 'practice-0.webp':'Batting in the nets',
 'practice-1.webp':'The fast bowler’s run-up',
 'practice-2.webp':'Taking a low catch',
 'practice-3.webp':'The team huddle',
 '61.webp':'Driving through the line',
 '58.webp':'Between overs',
 '59.webp':'Playing a shot',
 '55.webp':'A moment to celebrate'
}
def render(config):
 pages={}
 extra=config.get('extra',{})
 other_links=''.join(f'<a href="/pages/{slug}/">{escape(info["title"])}</a>' for slug,info in extra.items())
 info=config.get('info',{})
 site_title=escape(info.get('title','True Cricket Talent Hunt'))
 tagline=escape(info.get('tagline','Cricket trials across India'))
 desc=escape(info.get('description','Cricket trials and selection.'))
 notice='<div class="notice">'+escape(info['notice'])+'</div>' if info.get('notice') else ''
 accepting=info.get('registration',True)
 contacts=''.join(f'<a href="{prefix}{escape(info[k])}">{escape(info[k])}</a>' for k,prefix in [('phone','tel:'),('email','mailto:')] if info.get(k))
 contacts+=''.join(f'<a href="{escape(info[k])}" rel="noopener noreferrer" target="_blank">{k.title()} →</a>' for k in ('instagram','youtube') if info.get(k))
 if info.get('address'):contacts+='<address>'+escape(info['address'])+'</address>'
 whatsapp=info.get('whatsapp','')
 ai_widget=Path('assistant.html').read_text()
 chat_widget=''
 if whatsapp.isascii() and whatsapp.isdigit() and 8<=len(whatsapp)<=15:
  chat_widget=Path('support.html').read_text().replace('NUMBER',whatsapp)
  contacts+=f'<a href="https://wa.me/{whatsapp}" target="_blank" rel="noopener noreferrer">WhatsApp support ↗</a>'
 gallery_items=config.get('gallery',gallery_defaults)
 photos=[]
 for i,pic in enumerate(gallery_items,1):
  caption=photo_titles.get(pic,f'Cricket photo {i}') if pic.split('.')[0] not in config.get('images',[]) else f'Cricket photo {i}'
  credit='<small>AI illustration</small>' if pic.startswith('practice-') and pic.split('.')[0] not in config.get('images',[]) else ''
  photos.append(f'<button type="button"><img src="/{pic}" loading="lazy" alt="{caption}"><span>{caption}{credit}</span></button>')
 gallery_html=''.join(photos)
 trials=config['trials']
 cities=[(k,*map(escape,[v['state'],v['near'],v['tip']])) for k,v in trials.items()]
 def details(c):
  t=trials[c]
  return escape(' · '.join(x for x in [t['date'],t['venue']] if x) or 'To be announced')
 def picture(c):
  name=c.lower().replace(" ","-")
  return name if Path('assets/'+name+'.webp').exists() or name in config['images'] else 'hero'
 dialogs=Path('form.html').read_text()+source[source.index('<dialog id="viewer"'):]
 brand='<a class="brand" href="/"><img src="/logo.svg" alt="True Cricket Talent Hunt"></a>'
 nav={'':'Home','about':'About Us','trials':'City Trials','selection':'Selection Process','gallery':'Gallery','policies':'Policies','status':'Player Status &amp; Profile'}
 def url(k):return '/'+k+('/' if k else '')
 reg='<button class="register">Register Now</button>' if accepting else '<span class="closed">Registration closed</span>'
 def page(key,title,content,city=''):
  links=''.join(f'<a class="{"current" if k==key or city and k=="trials" else ""}" href="{url(k)}">{v}</a>' for k,v in nav.items())
  content=cms.layout_html(content,config.get('layouts',{}).get(url(key),{}))
  pages[url(key)]=(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} | {site_title}</title><meta name="description" content="{title}. {desc}"><link rel="icon" href="/logo.svg"><link rel="stylesheet" href="/brand.css"><link rel="stylesheet" href="/style.css"></head>
 <body data-version="{config['version']}" data-city="{city}" data-open="{int(accepting)}" data-delay="{info.get('delay',6.5)}" data-auto="{int(info.get('autoplay',True))}">{notice}<header id="home">{brand}<nav id="mainNav" aria-label="Main menu">{links}</nav><a class="mobileProfile" href="/status/">Player Status<br>&amp; Profile</a>{reg}<button id="menu" aria-controls="mainNav" aria-label="Menu" aria-expanded="false">☰</button></header><main>{content}</main>
 {chat_widget}{ai_widget}<footer class="siteFooter"><div class="footBrand">{brand}<p>{tagline}</p>{reg}</div><div class="footLinks"><b>Explore</b>{links}</div><div class="footCities"><b>Trial cities</b>{''.join(f'<a href="/trials/{c.lower().replace(" ","-")}/">{c}</a>' for c,*_ in cities)}</div><div class="footHelp"><b>Player support</b><a href="/guide/">Trial day guide</a><a href="/who-can-register/">Who can register?</a><a href="/mandatory-documents/">Mandatory documents</a><a href="/registration-policies/">Registration policy</a><a href="/refund-policy/">Refund policy</a><a href="/faq/">Help & FAQs</a>{other_links}{contacts}</div><div class="footLegal"><a href="/privacy/">Privacy policy</a><a href="/terms-and-conditions/">Terms &amp; conditions</a><a href="/disclaimer/">Disclaimer</a><a href="/policies/">All policies</a></div><div class="footBottom"><span>© {site_title}</span><a href="#home">Back to top ↑</a></div></footer>
 {dialogs.replace('src="app.js"','src="/app.js"')}''')
 def cards(items):
  return ''.join(f'<a href="/trials/{c.lower().replace(" ","-")}/" style="background-image:linear-gradient(transparent 25%,#090909f2),url(/{picture(c)}.webp)"><span>{s}</span><b>{c}</b><i>→</i></a>' for c,s,*_ in items)
 def block(tag,title,body,style=''):
  return f'<section class="block {style}"><div class="tag">{tag}</div><h2>{title}</h2>{body}</section>'
 def banner(tag,title,intro,pic='hero'):
  return f'<section class="banner" style="--photo:url(/{pic}.webp)"><div class="tag">{tag}</div><h1>{title}</h1><p>{intro}</p>{reg}</section>'
 def steps(items):
  return '<div class="steps">'+''.join(f'<article><em>0{i}</em><h3>{a}</h3>{b}</article>' for i,(a,b) in enumerate(items,1))+'</div>'
 def faq(items):
  return ''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q,a in items)
 slides=[
 ('hero','All India Cricket Trials','True Cricket','Talent Hunt','Showcase your skills. Get noticed. Take your game further.','Find Your City','trials'),
 ('bowler','Pace & spin','Make every','Ball count','Bring your best spell to the nets. See how trials work.','Selection Process','selection'),
 ('keeper','Behind the stumps','Own the','Gloves','Get ready for keeping drills, catches and quick returns.','Trial Day Guide','guide')]
 if config.get('slides'):
  slides=[(item['pic'],*(escape(item[k]) for k in ('tag','top','bottom','description','button')),item['target']) for item in config['slides']]
 hero='<section class="hero" aria-label="Cricket trials" aria-roledescription="carousel"><div class="track">'
 for pic,tag,t1,t2,caption,label,key in slides:
  file=pic if pic.endswith('.webp') else pic+'.webp'
  hero+=f'''<div class="slide" style="--photo:url(/{file})"><div class="tag">{tag}</div><h1>{t1}<br><em>{t2}</em></h1><p>{caption}</p><div class="actions">{reg}<a class="btn outline" href="/{key}/">{label}</a></div></div>'''
 dots=''.join(f'<button aria-label="Slide {i}"></button>' for i in range(1,len(slides)+1))
 hero+=f'''</div><div class="dots"><b class="count"></b>{dots}<span>{len(slides):02d}</span><button id="pause"></button></div><div class="arrows"><button id="prev" aria-label="Previous slide">‹</button><button id="next" aria-label="Next slide">›</button></div></section>'''
 rail=block('City trials','Find your <em>city</em>',f'''<div class="controls"><a href="/trials/">View all cities →</a><button class="move" data-dir="-1" aria-label="Previous cities">‹</button><button class="move" data-dir="1" aria-label="Next cities">›</button></div><div class="cities rail">{cards(cities)}</div>''','directory')
 process=block('Selection process','Your path to <em>selection</em>',steps([
 ('Register online','Players aged 12 and up can choose a role and trial cities. Pay in full or choose the ₹199 token and follow the payment instructions. A parent or guardian must register players under 18.'),
 ('Attend your trial','Wait for a confirmed invitation. If you chose a token, pay the role fee at check-in. Full payment leaves nothing due. Collect your free T-shirt. Show your skills in the nets and fielding drills.'),
 ('Check your result','Use your registered mobile number to check your grade. Shortlisted players may receive a separate invitation to state matches or a camp.')])+'<div class="pathActions"><a class="btn" href="/selection/">Selection stages →</a><a href="/who-can-register/">Eligibility &amp; fees →</a><a href="/mandatory-documents/">Documents →</a></div>','dark')
 questions=[(escape(q),escape(a)) for q,a in config.get('questions',default_questions)]
 faqs=block('Player support','Common <em>questions</em>',faq(questions)+
  '<div class="pathActions"><a href="/registration-policies/">Registration &amp; fees →</a><a href="/refund-policy/">Refund requests →</a><a href="/policies/">All player policies →</a></div>')
 gallery=block('Photo gallery','Cricket in <em>action</em>',f'<div class="grid">{gallery_html}</div>','dark')
 about=source[source.index('<section id="about"'):source.index('<section class="block dark"')].replace('src="','src="/').replace('#trials','/trials/')
 preview=block('Photo gallery','Cricket in <em>action</em>','<div class="grid">'+''.join(photos[:4])+'</div><a class="btn outline" href="/gallery/">View full gallery →</a>','dark')
 page('','All India Cricket Trials',hero+rail+process+about+preview+faqs)
 page('trials','Cricket Trials by City',banner('Trial directory','Choose your <em>city</em>','Choose your preferred locations and check local trial details.','bowler')+block('India','City <em>directory</em>',f'<input id="search" type="search" placeholder="Search city or state" aria-label="Search city or state"><div class="cities">{cards(cities)}</div><p hidden id="empty">No matches. Try a nearby city or state.</p>'))
 for i,(c,s,near,tip) in enumerate(cities):
  page('trials/'+c.lower().replace(" ","-"),c+' Cricket Trials',banner(s,c+'<br><em>Cricket Trials</em>',f'Register your interest in {c}. Players travelling from {near} can also choose this city.',('hero','bowler','keeper')[i%3])+f'''<section class="block split"><img class="landmark" alt="{c} city illustration" src="/{picture(c)}.webp"><div><div class="tag">{s}</div><h2>{c} trial details</h2><h3>Date & venue</h3><p>{details(c)}. Wait for a confirmed invitation before booking travel. The city image is illustrative.</p><h3>Planning your journey</h3><p>{tip}</p>{reg}</div></section>'''+block('Player registration','Payment options',handbook.fee_table(config['fees'])+'<div class="rates">'+''.join(f'<button class="register" data-role="{role}">{role} · {fee if fee is None else "₹"+str(fee)}</button>' for role,fee in config['fees'].items()).replace('None','Pending')+'</div>')+process+block(c+' FAQs','Before you <em>apply</em>',faq([(f'Can I register from outside {c}?',f'Yes. Choose {c} as your preferred trial city if you can travel there. Your home address is not required.')]+questions[:3]))+rail,c)
 guide=block('Preparation','Trial day <em>checklist</em>',steps([('Before you leave','Check the invitation, reporting time, ground entrance and ID requirements. Pack water, a snack and a spare shirt.'),('In your kit bag','Bring your bat, gloves, pads, helmet and guard for batting. Keepers should pack inners and keeping gloves. Check whether spikes are allowed.'),('At the ground','Check in, warm up gradually and listen for your group. Stay behind the nets while others are batting and tell the coach about any injury.')]))
 skills=block('Role guide','What to <em>practise</em>',faq([('Batters','Face a mix of full and short deliveries. Practise leaving balls outside off stump, rotating strike and calling clearly.'),('Bowlers','Mark a target on a good length. Bowl a six-ball over, count how often you hit the target and check your front foot for no-balls.'),('Wicketkeepers','Work on low takes on both sides, moving your feet before reaching. Follow clean gathers with quick releases towards the stumps.'),('All-rounders','Prepare a short spell and a batting plan. Switch between disciplines in practice so that you can settle quickly after a change.')]))
 page('selection','Selection Process',banner('Player pathway','Selection <em>process</em>','From signing up to demonstrating your skills in the nets.','bowler')+handbook.pathway()+block('Eligibility','Who can <em>register?</em>',f'<p>{handbook.AGE}</p>'+handbook.fee_table(config['fees']))+skills+rail)
 page('guide','Trial Day Guide',banner('Player resources','Trial day <em>guide</em>','Plan your journey, pack your kit and prepare for your role.','keeper')+guide+skills+process)
 story=block('Our purpose','A chance to <em>play</em>', '''<p>Some players learn the game on a school ground. Others spend their evenings in club nets or on a neighbourhood pitch. True Cricket Talent Hunt gives aspiring cricketers a way to find city trials and show selectors what they can do.</p>
 <p>Choose a city you can travel to and the role you want to demonstrate. If you play more than one role, the all-rounder option lets you prepare for both batting and bowling.</p>''','purpose')
 focus=block('At the trial','What selectors <em>look for</em>',steps([
 ('Batting','Watch the line and length, choose the right shot and call clearly between wickets. A well-judged leave can tell a selector as much as a boundary.'),
 ('Bowling','Build an over around a plan. Show how often you can land the ball in the right area and how you adjust when a batter changes position.'),
 ('Keeping & fielding','Move early, stay balanced and finish with an accurate throw. Communication matters, especially when two fielders are chasing the same ball.')]),'dark')
 support=block('For players and families','Before you <em>travel</em>', '''<p>Save your registration ID. You can use it to check your payment and registration status at any time. For players under 18, a parent or guardian should complete the form and handle payment.</p><p>Payment approval confirms registration. Wait for an invitation with the venue and reporting time before booking travel. Selection depends on trial performance.</p><div class="actions"><a class="btn" href="/guide/">Trial day guide</a><a class="textLink" href="/status/">Check player status →</a></div>''')
 page('about','About Us',about+focus+story+process+support+rail)
 gallery_guide=block('Training notes','What to <em>practise</em>',steps([
 ('At the crease','Play six straight drives in the nets. Hold your finish for two seconds after each shot to check your balance.'),
 ('On the run-up','Mark your start and repeat your approach at an easy pace. Check where your front foot lands before you add speed.'),
 ('In the field','Work in pairs on low catches. Move your feet, get both hands behind the ball and bring it in gently.')])+'<a class="btn" href="/guide/">See trial day guide →</a>','notes')
 page('gallery','Cricket Gallery',gallery+gallery_guide+rail)
 page('status','Player Status',Path('profile.html').read_text())
 page('faq','Frequently Asked Questions',faqs+process)
 handbook.publish(page,config['fees'],contacts,faqs)
 for slug,item in extra.items():
  title=escape(item['title'])
  content=''.join(f'<p>{escape(para)}</p>' for para in item['body'].splitlines() if para.strip())
  page('pages/'+slug,title,block(site_title,title,content+(reg if item.get('register',True) else ''),'customPage'))
 return pages
