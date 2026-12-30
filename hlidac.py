import os
import re
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

# Vaše přesná URL seřazená od nejnovějšího zboží
URL = 'https://odkarla.cz{%22filter%22:{},%22page%22:1,%22pagesCount%22:1,%22orderBy%22:%22NewestStartDate%20DESC%22}'

# Vaše sledované značky (vše malými písmeny)
ZNACKY = [
    'poc',
    'fox',
    'met',
    'salewa',
    'mammut',
    'naturehike',
    'sea to summit',
    'black diamond',
    'uvex',
]

SOUBOR_ODESLANE = 'odeslane.txt'


def nacist_odeslane():
    if not os.path.exists(SOUBOR_ODESLANE):
        return set()
    with open(SOUBOR_ODESLANE, 'r', encoding='utf-8') as f:
        return set(line.strip() for line in f if line.strip())


def ulozit_odeslane(odkazy):
    with open(SOUBOR_ODESLANE, 'a', encoding='utf-8') as f:
        for odkaz in odkazy:
            f.write(odkaz + '\n')


def poslat_email(nove_polozky):
    email_uzivatel = os.environ.get('GMAIL_USER')
    email_heslo = os.environ.get('GMAIL_PASS')

    msg = EmailMessage()
    msg['Subject'] = (
        f'OdKarla.cz: Nalezeno {len(nove_polozky)} nových produktů!'
    )
    msg['From'] = email_uzivatel
    msg['To'] = email_uzivatel

    obsah = 'Na OdKarla.cz v sekci Sport se objevilo nové zboží:\n\n'
    for nazev, odkaz in nove_polozky:
        obsah += f'- {nazev}\n  Odkaz: {odkaz}\n\n'

    msg.set_content(obsah)

    with smtplib.SMTP_SSL('gmail.com', 465) as smtp:
        smtp.login(email_uzivatel, email_heslo)
        smtp.send_message(msg)


def zkontrolovat_web():
    print('Spouštím prohlížeč...')
    odeslane = nacist_odeslane()
    nove_shody = []
    nove_odkazy = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        print('Načítám stránku odkarla.cz...')
        # Rychlé načtení bez čekání na nekonečné skripty na pozadí
        page.goto(URL, wait_until='domcontentloaded', timeout=30000)

        print('Čekám 5 sekund na seřazení produktů...')
        page.wait_for_timeout(5000)

        odkazy_na_strance = page.locator('a').all()
        print(f'Nalezeno celkem {len(odkazy_na_strance)} odkazů na stránce.')

        for a in odkazy_na_strance:
            href = a.get_attribute('href')
            text = a.inner_text().strip()

            if href and '~p' in href and len(text) > 5:
                plny_odkaz = (
                    href
                    if href.startswith('http')
                    else f'https://odkarla.cz{href}'
                )
                plny_odkaz = plny_odkaz.split('?')[0]

                if plny_odkaz in odeslane or plny_odkaz in nove_odkazy:
                    continue

                text_maly = text.lower()
                for znacka in ZNACKY:
                    if re.search(
                        r'\b' + re.escape(znacka) + r'\b', text_maly
                    ):
                        nove_shody.append((text, plny_odkaz))
                        nove_odkazy.append(plny_odkaz)
                        break

        browser.close()

    if nove_shody:
        print(f'Odesílám e-mail s {len(nove_shody)} položkami...')
        poslat_email(nove_shody)
        ulozit_odeslane(nove_odkazy)
        print('Hotovo, e-mail odeslán.')
    else:
        print('Žádné nové položky sledovaných značek.')


if __name__ == '__main__':
    zkontrolovat_web()
