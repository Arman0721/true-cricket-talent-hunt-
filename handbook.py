"""Player information shared by the public pages and the admin page editor."""
from html import escape
TOKEN = 199

AGE = 'Players aged 12 and above can register. A parent or legal guardian must complete registration and handle payment for anyone under 18.'
REFUNDS = 'We review each refund request individually. Approval depends on the circumstances and the payment record.'

# Each entry contains a page title, a short directory description and reading sections.
GUIDES = {
 'who-can-register': ('Who can register?', 'Age groups, player roles and choosing a city.', [
  ('Minimum age', AGE),
  ('Choosing an age group', 'The event invitation sets the age cut-off date. Groups may include Under-14, Under-16, Under-19, Under-23 and senior players. Bring proof of your date of birth so staff can check your group.'),
  ('Playing experience', 'School, club and independent players can apply. Choose the role you want to demonstrate. All-rounders should prepare to bat and bowl. Wicketkeeper-batsmen should bring both sets of gloves.'),
  ('Choosing a venue', 'You can register for a trial outside your home state. Select cities you can travel to and wait for a confirmed reporting time before booking travel.')]),
 'mandatory-documents': ('Mandatory documents', 'What to take to check-in and what to keep private.', [
  ('Registration and payment', 'Keep your TCTH registration ID and the receipt for your trial fee. If you paid by UPI, keep the 12-digit transaction reference so staff can trace the payment.'),
  ('Identity and age', 'Bring a photo ID and proof of date of birth. A school ID or passport can establish identity. A birth certificate or a school board certificate showing your date of birth can establish age. The name should match your registration.'),
  ('Under 18', 'A parent or guardian should review the invitation and bring any consent form it asks for. A later camp may request a recent passport-size photo or an attested declaration. Use the instructions for that event.'),
  ('Protect your documents', 'The online registration form does not require ID scans. Show originals at the designated check-in desk. Never share identity documents in public groups or send bank passwords, OTPs or UPI PINs.')]),
 'registration-policies': ('Registration policy', 'Trial preferences, fees and confirmation.', [
  ('Before submitting', AGE+' Enter the player’s full name, a reachable mobile number, state, playing role and preferred trial cities. Email is optional. Check the spelling and number carefully.'),
  ('Full or partial payment', 'Full payment covers the entire role fee online, with nothing due at the trial. With partial payment, you pay a separate ₹199 token online and the full role fee at the ground. The token is not deducted. Choosing multiple cities on one application does not increase the amount. A fee for a later event would need a separate invitation and explanation.'),
  ('How confirmation works', 'Save the TCTH ID issued when you submit the form. For PhonePe PG checkout, wait for automatic confirmation from PhonePe. For a direct UPI or YouPI QR, submit the 12-digit reference so the organiser can verify the credit. If you choose IMPS or NEFT, submit your bank reference instead. Approval confirms registration and entitles you to one free T-shirt at the ground. Under review means the check is still in progress. Do not pay twice.'),
  ('Changes and reporting', 'If your details are wrong, ask the organiser to correct the existing entry. A confirmed registration does not reserve a particular session. Dates and grounds may change because of weather, safety or availability. Check your invitation before travelling.')]),
 'state-league': ('State-level matches', 'What a shortlist invitation can lead to.', [
  ('After a city trial', 'Selectors may invite shortlisted players to play in a state-level round. The invitation should identify the age group, match format, reporting time, location and any separate cost. Wait for those details before making arrangements.'),
  ('What match play shows', 'A net session shows technique. Match play shows how you use it. Batters build partnerships and adapt to the required run rate. Bowlers set up a dismissal and change their plan when a batter attacks. Keepers and fielders create chances and communicate under pressure.'),
  ('Progression to camp', 'Selectors may use performances across matches to identify players for a further assessment camp. Keep your scorecards and check the specific criteria in the event notice. A trial grade alone does not secure a camp place.')]),
 'national-league': ('Camp, draft and national play', 'How a further invitation or team draft works.', [
  ('Selection camp', 'A camp invitation may follow strong state-level performances. Check the document list, practice schedule and fitness requirements before you travel. A camp can include technical drills and match situations.'),
  ('Player draft', 'Where a draft is held, eligible players enter a pool for team selection. Teams consider the balance of batting, bowling and keeping roles. Entry into the pool is separate from a place in the squad.'),
  ('National competition', 'Only a confirmed squad notice establishes a place in a competition. Check fixtures, travel arrangements and costs with the organiser. Any prizes, sponsorships or tours require their own published terms.')])
}

POLICIES = {
 'terms-and-conditions': ('Terms and conditions', 'Participation, selection decisions and event changes.', [
  ('Eligibility and accurate information', AGE+' Register using your own details or those of a player in your care. Impersonation or false age information can lead to disqualification.'),
  ('Fees and participation', 'Check the role fee and refund policy before paying. Attend the city and time stated in the invitation. Requests to change a session depend on capacity. The organiser may move or postpone a session for weather, ground conditions or safety.'),
  ('Assessment', 'Selectors assess cricket skills, fitness, decision-making and conduct. They make sporting decisions for each round. You can report a recording error or raise a concern about unfair conduct separately.'),
  ('Safe play', 'Use the required protective equipment and follow ground instructions. Tell the supervising coach about an injury or a condition that could affect safe participation. Stop play if you feel unwell.'),
  ('Changes and rights', 'Check the latest event instructions before attending. A later invitation may include additional conditions for that round. These terms do not remove rights protected by applicable law.')]),
 'refund-policy': ('Refund policy', 'How to request a review and what to include.', [
  ('Individual review', REFUNDS+' A missed trial, injury, withdrawal, changed venue or postponed event can be explained in your request. A request does not automatically cancel the registration.'),
  ('Request online', 'Open Payment Status, enter your registration ID and choose Receipt & refunds. Confirm your registered mobile number. Request all or part of the amount received and give a reason. Only one request may be open at a time. Approved means the organiser agreed to the refund. Returned means the organiser recorded the payout. Check your bank statement or cash receipt. A refund does not automatically cancel your registration.'),
  ('What to send', 'Contact the organiser through the player support details on this site or the contact on your trial invitation. State whether the request concerns the full payment, a token or a ground fee. Include the registration ID, trial city, amount, payment date, reference or receipt number, and a short explanation. For a minor, the parent or guardian should submit the request.'),
  ('Duplicate or missing payments', 'If your account was debited twice, keep both references. If a successful payment appears unpaid, ask for reconciliation before paying again. A Declined status means the submitted payment could not be verified. It does not mean a refund was sent.'),
  ('After requesting a review', 'The organiser can compare your receipt with the receiving account and request clarification. Ask for the decision in writing. Never enter a UPI PIN or approve a collect request to receive a refund. Your statutory rights remain unaffected.')]),
 'privacy': ('Privacy policy', 'Registration data, payment records and public lookups.', [
  ('What we collect', 'True Cricket Talent Hunt records the player’s name, mobile number, optional email, state, role, trial cities, registration ID and time. Records can include fee, payment method and reference, verification status, attendance, trial score and grade.'),
  ('What a lookup reveals', 'Anyone with a TCTH ID or its six digits can see the registered name, trial cities, payment status, registration status, ground fee and T-shirt collection status. Anyone with a registered mobile number can see the names, grades and scores of all published results on that number. These checks do not use an OTP. Keep both details private.'),
  ('How information is used', 'Organisers use records to coordinate trials, match payments, take attendance, assess players and publish results. Coaches and event staff may need relevant details for those tasks. Payment apps and banks process transfers under their own policies.'),
  ('Retention and corrections', 'Active records and archives support trial administration, payment enquiries and record keeping. Backups may retain earlier copies. Ask the organiser about access, correction or deletion. Some payment records may need to be retained.'),
  ('Families and shared devices', 'A parent or guardian must register a player under 18. Use a number you have permission to share. Sign out of the payment screen on shared devices. Do not include identity documents or account passwords in the registration form.')]),
 'disclaimer': ('Disclaimer', 'What registration, grades and invitations mean.', [
  ('Registration and selection', 'An approved payment confirms a registration unless it has been cancelled. The trial invitation confirms where and when to attend. A grade records an assessment. Only an explicit selection notice confirms progression to another round.'),
  ('Teams and opportunities', 'Participation carries no guarantee of a team contract, state or national representation, a draft selection, prize money, sponsorship or international travel. A city or state name describes a trial location or stage. It does not establish endorsement by a cricket board.'),
  ('Schedules and images', 'Check current dates and ground details before booking a journey. Photos and illustrations show cricket activities and may not depict your venue, coaches or scheduled event.'),
  ('Payment safety', 'Never pay an intermediary for a promised selection. Confirm the recipient and amount shown during registration. A bank debit alone does not confirm a verified registration. Report suspicious requests to the organiser.')])
}

SAFETY = {
 'code-of-conduct': ('Code of conduct', 'Ground rules for players, families and coaches.', [
  ('Players', 'Report on time, warm up in the designated area and wait for your turn. Respect officials and other players. Avoid abuse, persistent appeals, deliberate distraction, dangerous throws and damage to equipment.'),
  ('Coaches and spectators', 'Keep the playing area clear. Give feedback respectfully, let the officials manage decisions and avoid putting pressure on selectors. Respect changing-room privacy and ask before photographing another player.'),
  ('If play becomes unsafe', 'Stop and alert the nearest official. Move away from conflict and explain what happened privately. Threats, violence, harassment and deliberate cheating can lead to removal from the session.')]),
 'anti-doping-code': ('Anti-doping code', 'Clean sport and responsible use of supplements.', [
  ('Player responsibility', 'Players must avoid prohibited performance-enhancing substances and methods. Coaches, support staff and family members must never supply them or pressure a player to use them.'),
  ('Medicines and supplements', 'Tell a qualified clinician that you play competitive cricket. Ask about the rules for your event before using a supplement or changing treatment. Never stop prescribed medicine without medical advice.'),
  ('Raise a concern', 'Report suspected pressure, unsafe products or concealed use privately to the organiser. Keep packaging or messages if safe. Any assessment of a concern should follow the applicable competition rules.')]),
 'anti-racism-code': ('Anti-racism code', 'Equal treatment on the field, in the stands and online.', [
  ('Equal participation', 'Players, families, officials and spectators must treat others with respect regardless of race, colour, caste, ethnicity, nationality, language or regional background.'),
  ('What to report', 'Slurs, mockery of accents, discriminatory gestures, targeted exclusion and abusive messages are unacceptable. This applies during play, in training, while travelling with a team and in event groups.'),
  ('Supporting a player', 'Check that the person affected is safe. Tell an official what happened and offer to give a witness account. Avoid circulating abusive material and never retaliate against a person who speaks up.')]),
 'prevention-of-malpractices-code': ('Prevention of malpractice', 'Honest records, genuine documents and fair assessment.', [
  ('Accurate records', 'Do not alter age certificates or receipts, reuse another player’s payment reference, impersonate a player or submit false scores. Ask the organiser to correct mistakes on the original entry.'),
  ('Fair assessment', 'Players and staff must not change a scorecard, interfere with another player’s opportunity or manipulate a trial outcome. Flag a personal or financial connection that could affect an assessment.'),
  ('Reporting an incident', 'Record the date, city, session and what you observed. Preserve original messages and receipts. Share them privately with an organiser who is independent of the incident.')]),
 'anti-corruption': ('Anti-corruption', 'Report improper payments and attempts to fix outcomes.', [
  ('Offers and approaches', 'Refuse any money, gift or favour offered to influence a selection, a delivery, a dismissal or a match result. Do not bet on events in which you are involved or pass private team information to someone placing bets.'),
  ('Promised places', 'No agent can sell a guaranteed trial grade, shortlist position or draft place. Do not transfer money to a personal account supplied in a private message claiming to guarantee selection.'),
  ('Preserve evidence', 'Keep the original communication and note when and how the approach happened. Report it promptly to the organiser. If the approach involves a minor, involve a trusted parent or guardian immediately.')]),
 'disciplinary-process': ('Disciplinary process', 'How to raise a complaint or correct a record.', [
  ('Immediate safety', 'Tell the ground official about danger, harassment or serious misconduct straight away. Officials may pause play or separate participants to protect those involved.'),
  ('Reporting and review', 'Provide the trial city, date, registration ID and a factual account. Identify witnesses and keep supporting messages. The people involved should have an opportunity to explain their accounts. A guardian should assist a minor.'),
  ('Possible outcomes', 'Depending on the circumstances, a review may lead to a correction, warning, removal from a session or disqualification. A disagreement about a sporting judgement should be raised separately from a safeguarding concern.')]),
 'missing-children-policy': ('Missing child policy', 'Immediate steps for families and ground staff.', [
  ('Before play', 'Agree on a meeting point with your child and show them the check-in desk. Keep a guardian’s number available. Tell the supervising official who will collect the child.'),
  ('If a child is missing', 'Alert the ground official, security and the guardian immediately. Contact local police promptly and call 112 in India for emergency help. Do not wait for a venue search to finish. Give responders the child’s description, clothing and last known location.'),
  ('At the venue', 'Staff should coordinate the search, monitor exits and check nearby areas while keeping the other children supervised. Keep one person at the meeting point. Share the child’s details only with the people helping to locate them.'),
  ('When the child is found', 'Check their wellbeing, verify the collecting adult and update the guardian, officials and police. Record the incident privately and review any safety concern.')])
}

def fee_table(fees):
 rows=''.join(f'<tr><th scope="row">{escape(role)}</th><td>₹{amount:,}</td><td>{"₹"+str(TOKEN)+" + ₹"+format(amount,",") if amount else "—"}</td><td>{"₹"+format(amount+TOKEN,",") if amount else "—"}</td></tr>' for role,amount in fees.items())
 return f'''<div class="feeSheet"><table><caption>Fees for new registrations</caption><thead><tr><th>Playing role</th><th>Full online</th><th>Token + ground</th><th>Partial total</th></tr></thead><tbody>{rows}</tbody></table>
 <p>Choose full payment for zero ground fees. With partial payment, ₹{TOKEN} is extra and the entire role fee is due at the ground. Both options include one free T-shirt at the trial after payment approval.</p></div>'''

def pathway():
 stages=[
 ('Registration and city trials','Choose your cities and role, choose full payment or the ₹199 token and follow the payment instructions. Wait for an invitation. At check-in, pay any ground fee due and collect your free T-shirt. Coaches assess technique, game awareness, fitness and composure.','guide','Trial day guide'),
 ('State-level matches','Shortlisted players may receive a match invitation. Selectors can then assess partnerships, shot selection, bowling plans and decisions in the field.','state-league','State round'),
 ('Selection camp','A further invitation may bring players together for training and assessment. Check the document list, age group and schedule before travelling.','mandatory-documents','Document checklist'),
 ('Player draft','If a draft takes place, eligible players form a pool. Teams select according to performance and the roles they need to fill.','national-league','How a draft works'),
 ('National competition','A squad invitation will identify the event and playing conditions. Registration alone guarantees no team position, prize, tour or sponsorship.','disclaimer','Read the disclaimer')]
 cards=''.join(f'<li><h3>{title}</h3><p>{body}</p><a href="/{url}/">{link} →</a></li>' for title,body,url,link in stages)
 return f'''<section class="block pathGuide"><div class="tag">Five stages</div><h2>From trials to <em>team selection</em></h2>
 <p>Start with your city trial. Later stages depend on the event, performance and an invitation. Check your grade with your registered mobile number.</p>
 <ol>{cards}</ol><a class="btn" href="/status/#result">Check trial result →</a></section>'''

def publish(page,fees,contacts,faqs):
 groups=[('Registration and selection',GUIDES),('Policies and disclaimers',POLICIES),('Player safety and fair play',SAFETY)]
 def heading(tag,title,subtitle):
  return f'<section class="readerHead dark" style="--photo:url(/bowler.webp)"><div class="tag">{escape(tag)}</div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></section>'
 def cards(group):
  return ''.join(f'<a href="/{slug}/"><strong>{escape(title)}</strong><span>{escape(desc)}</span></a>' for slug,(title,desc,_) in group.items())
 directory=''.join(f'<section class="bookGroup"><h2>{escape(label)}</h2><div class="bookLinks">{cards(group)}</div></section>' for label,group in groups)
 page('policies','Policies and player guides',heading('True Cricket Talent Hunt','Player guides & policies','Check eligibility, understand your fees and find the rules for a safe trial.')+'<div class="bookIndex">'+directory+'</div>')
 support=contacts or '<p>Use the organiser’s contact on your trial invitation. At the venue, ask the check-in desk for the event coordinator.</p>'
 for label,group in groups:
  for slug,(title,intro,sections) in group.items():
   content=''.join(f'<section><h3>{escape(name)}</h3><p>{escape(body)}</p></section>' for name,body in sections)
   if slug in ('who-can-register','registration-policies','refund-policy'):content+=fee_table(fees)
   related=''.join(f'<a href="/{s}/">{escape(data[0])} →</a>' for s,data in group.items() if s!=slug)
   body=f'''<div class="bookBody"><article><a class="bookBack" href="/policies/">← All guides and policies</a>{content}
   <div class="bookSupport"><h3>Player support</h3>{support}</div></article>
   <aside><h3>Related pages</h3>{related}<a href="/selection/">Selection process →</a><a href="/status/">Payment status &amp; results →</a></aside></div>'''
   page(slug,escape(title),heading(label,title,intro)+body+(faqs if slug=='privacy' else ''))
