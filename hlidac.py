import os
import re
import smtplib
import time
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

# Vaše přesná URL sekce Sport seřazená od nejnovějšího zboží
URL = 'https://www.odkarla.cz/sport~c975#{%22filter%22:{},%22page%22:1,%22pagesCount%22:1,%22orderBy%22:%22NewestStartDate%20DESC%22}'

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
    'petzl',
    'deuter',
]

SOUBOR_ODESLANE = 'odeslane.txt'

POCET_DNI = 2

def nacist_odeslane():
    if not os.path.exists(SOUBOR_ODESLANE):
        return set()
    
    nyni = time.time()
    limit = POCET_DNI * 86400  # 5 dní v sekundách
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
                # Staré řádky bez časové značky dostanou aktuální čas, aby se za 5 dní smazaly
                platne_radky.append(f'{line}|{nyni}')
                platne_odkazy.add(line)

    # Přepíše soubor jen platnými záznamy (smaže prošlé)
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
    msg['Subject'] = (
        f'OdKarla.cz: Nalezeno {len(nove_polozky)} nových produktů!'
    )
    msg['From'] = email_uzivatel
    msg['To'] = email_uzivatel

    obsah = 'Na OdKarla.cz v sekci Sport se objevilo nové zboží:\n\n'
    for nazev, odkaz in nove_polozky:
        obsah += f'- {nazev}\n  Odkaz: {odkaz}\n\n'

    msg.set_content(obsah)

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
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
                    else f'https://www.odkarla.cz{href}'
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
