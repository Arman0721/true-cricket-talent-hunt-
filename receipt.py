"""Generate a private, current payment receipt from the authenticated registration."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from fpdf import FPDF
from PIL import Image

IST = timezone(timedelta(hours=5, minutes=30))
INK = (22, 23, 25)
GOLD = (255, 192, 10)


def stamp(value):
    if not value:
        return 'Not recorded'
    return value.replace(tzinfo=timezone.utc).astimezone(IST).strftime('%d %b %Y, %I:%M %p IST')


def money(value):
    return f'₹{value:,}'


class Receipt(FPDF):
    def header(self):
        self.set_fill_color(*INK)
        self.rect(0, 0, 210, 31, 'F')
        self.set_fill_color(*GOLD)
        self.rect(0, 31, 210, 1, 'F')
        self.image(self.logo, 12, 3, 37, 25, keep_aspect_ratio=True)
        self.set_font('Manrope', 'B', 11)
        self.set_text_color(*GOLD)
        self.set_xy(53, 5)
        self.cell(100, 7, 'TRUE CRICKET TALENT HUNT')
        self.set_text_color(255, 255, 255)
        self.set_font_size(19)
        self.set_xy(53, 12)
        self.cell(100, 12, 'Payment receipt')
        self.set_font_size(11)
        self.set_xy(137, 10)
        self.cell(59, 10, self.code, align='R')
        self.set_y(38)

    def footer(self):
        self.set_text_color(95, 99, 103)
        self.set_font('Manrope', '', 8)
        self.set_y(-15)
        self.cell(145, 6, 'Generated ' + self.issued + '   /   True Cricket Talent Hunt')
        self.cell(37, 6, f'Page {self.page_no()}', align='R')

    def section(self, label):
        if self.will_page_break(21):
            self.add_page()
        self.ln(3)
        self.set_fill_color(245, 245, 242)
        self.set_text_color(*INK)
        self.set_font('Manrope', 'B', 10)
        self.cell(0, 8, '  ' + label, fill=True, new_x='LMARGIN', new_y='NEXT')
        self.ln(1)

    def row(self, label, value):
        if self.will_page_break(7):
            self.add_page()
        self.set_text_color(92, 95, 101)
        self.set_font('Manrope', '', 9)
        self.cell(49, 6.5, label)
        self.set_text_color(*INK)
        self.set_font('Manrope', 'B', 10)
        self.multi_cell(0, 6.5, ' '.join(str(value or '—').split()), new_x='LMARGIN', new_y='NEXT')


def generate(r, fees, trials, order, logo):
    pdf = Receipt()
    pdf.code = r['player']
    pdf.issued = datetime.now(IST).strftime('%d %b %Y, %I:%M %p IST')
    pdf.set_title('True Cricket Talent Hunt | Receipt ' + pdf.code)
    pdf.logo = Image.open(BytesIO(logo)).convert('RGBA')
    pdf.set_margins(14, 38, 14)
    pdf.set_auto_page_break(True, 19)
    for style, weight in [('', 500), ('B', 780)]:
        pdf.add_font('Manrope', style, 'assets/manrope.ttf', variations={'wght': weight})
    pdf.add_font('Hindi', '', 'fonts/NotoSansDevanagari-Regular.ttf')
    pdf.set_fallback_fonts(['Hindi'], exact_match=False)
    pdf.set_text_shaping(True)
    pdf.add_page()
    due = fees['ground_fee'] if fees['ground'] == 'Due' else 0
    for i, (title, amount) in enumerate([('TOTAL COST', fees['total']), ('RECEIVED', fees['received']), ('DUE AT GROUND', due)]):
        x = 14 + 62*i
        pdf.set_fill_color(*(GOLD if i==1 else (247, 247, 244)))
        pdf.rect(x, 38, 58, 22, 'F')
        pdf.set_text_color(*INK)
        pdf.set_xy(x+3, 40)
        pdf.set_font('Manrope', 'B', 8)
        pdf.cell(52, 6, title)
        pdf.set_xy(x+3, 46)
        pdf.set_font_size(16)
        pdf.cell(52, 11, money(amount))
    pdf.set_y(62)
    pdf.section('Player & registration')
    pdf.row('Player', r['name'])
    pdf.row('Mobile', '+91 ' + r['phone'])
    if r['email']:
        pdf.row('Email', r['email'])
    pdf.row('State', r['state'])
    pdf.row('Playing role', r['role'])
    pdf.row('Registration ID', pdf.code)
    pdf.row('Registered', stamp(r['created']))
    pdf.row('Registration', 'Cancelled' if r['status']=='Cancelled' else 'Confirmed')
    token = fees['token_fee']
    pdf.section('Payment details')
    pdf.row('Receipt number', 'RC-' + pdf.code)
    pdf.row('Plan', 'Separate token + full role fee at ground' if token else 'Full payment' if fees['total'] else 'No charge')
    pdf.row('Role fee', money(r['fee']))
    pdf.row('Token paid' if token else 'Registration payment', money(fees['online']) + '  /  Approved')
    pdf.row('Payment method', r['payment_method'] or ('UPI' if r['utr'] else 'Not recorded'))
    if order:
        pdf.row('Payment ID', order['id'])
    pdf.row('UTR / reference', r['utr'] or r['receipt'] or 'Not recorded')
    pdf.row('Verified', stamp(r['verified']))
    if token:
        pdf.row('Ground payment', fees['ground'] + '  /  ' + money(r['fee']))
        if r['ground_paid_at']:
            pdf.row('Ground method / ref.', '  /  '.join(filter(None,[r['ground_method'],r['ground_ref']])))
            pdf.row('Ground paid', stamp(r['ground_paid_at']))
    if fees['shirt'] != 'N/A':
        pdf.row('Free T-shirt', fees['shirt'] + ('  /  ' + stamp(r['shirt_at']) if r['shirt_at'] else ''))
    pdf.section('Trial cities & schedule')
    for city in r['trials'].split(', '):
        trial = trials.get(city, {})
        pdf.row('Trial city', city + '  /  ' + (trial.get('date') or 'Date to be announced') +
                '  /  ' + (trial.get('venue') or 'Venue to be announced'))
    pdf.ln(4)
    pdf.set_font('Manrope', '', 9)
    pdf.multi_cell(0, 5, 'This receipt confirms payment only. Wait for your trial invitation before arranging travel. Keep this document private.')
    return bytes(pdf.output())
