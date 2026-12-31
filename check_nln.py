import os
import smtplib
import time
import unicodedata
from email.message import EmailMessage
import requests
from bs4 import BeautifulSoup

URL = 'https://www.nln.cz/pripravujeme/'
HLEDANE_SLOVO = 'dejiny'
SOUBOR_ODESLANE = 'odeslane_nln.txt'
POCET_DNI = 90  # 3 měsíce


def odstranit_diakritiku(text):
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).lower()


def nacist_odeslane():
    if not os.path.exists(SOUBOR_ODESLANE):
        return set()

    nyni = time.time()
    limit = POCET_DNI * 86400  # 90 dní v sekundách
    platne_radky = []
    platne_odkazy = set()

    with open(SOUBOR_ODESLANE, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if '|' in line:
                odkaz, cas_str = line.split('|', 1)
                if nyni - float(cas_str) < limit:
                    platne_radky.append(line)
                    platne_odkazy.add(odkaz)
            else:
                platne_radky.append(f'{line}|{nyni}')
                platne_odkazy.add(line)

    with open(SOUBOR_ODESLANE, 'w', encoding='utf-8') as f:
        for radek in platne_radky:
            f.write(radek + '\n')

    return platne_odkazy


def ulozit_odeslane(odkazy):
    nyni = time.time()
    with open(SOUBOR_ODESLANE, 'a', encoding='utf-8') as f:
        for odkaz in odkazy:
            f.write(f'{odkaz}|{nyni}\n')


def poslat_email(nove_polozky):
    email_uzivatel = os.environ.get('GMAIL_USER')
    email_heslo = os.environ.get('GMAIL_PASS')

    msg = EmailMessage()
    msg['Subject'] = f'NLN.cz Připravujeme: Nalezeno {len(nove_polozky)} nových knih!'
    msg['From'] = email_uzivatel
    msg['To'] = email_uzivatel

    obsah = f'Na NLN.cz v sekci Připravujeme se objevily nové knihy se slovem "{HLEDANE_SLOVO}":\n\n'
    for nazev, odkaz in nove_polozky:
        obsah += f'- {nazev}\n  Odkaz: {odkaz}\n\n'

    msg.set_content(obsah)

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login(email_uzivatel, email_heslo)
        smtp.send_message(msg)


def zkontrolovat_web():
    print('Načítám stránku nln.cz...')
    odeslane = nacist_odeslane()
    nove_shody = []
    nove_odkazy = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    response = requests.get(URL, headers=headers, timeout=20)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, 'html.parser')
    hledane_bez_diakritiky = odstranit_diakritiku(HLEDANE_SLOVO)

    for a in soup.find_all('a', href=True):
        href = a['href']
        if not href.startswith('/knihy/'):
            continue

        plny_odkaz = f'https://nln.cz{href}'
        if plny_odkaz in odeslane or plny_odkaz in nove_odkazy:
            continue

        nazev = a.get('title') or a.get_text(' ', strip=True)
        nazev = ' '.join(nazev.split())

        if not nazev:
            continue

        if hledane_bez_diakritiky in odstranit_diakritiku(nazev):
            nove_shody.append((nazev, plny_odkaz))
            nove_odkazy.append(plny_odkaz)

    if nove_shody:
        print(f'Odesílám e-mail s {len(nove_shody)} knihami...')
        poslat_email(nove_shody)
        ulozit_odeslane(nove_odkazy)
        print('Hotovo, e-mail odeslán.')
    else:
        print('Žádné nové knihy nenalezeny.')


if __name__ == '__main__':
    zkontrolovat_web()
