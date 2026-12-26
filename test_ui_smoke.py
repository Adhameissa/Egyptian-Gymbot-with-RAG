"""Run the Streamlit app and exercise its main views in Chromium.

Install requirements-dev.txt and run `python -m playwright install chromium`.
Set GYMBOT_CHROME_PATH to use an existing Chromium-compatible executable.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def main():
    root = Path(__file__).resolve().parent
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    env = dict(os.environ, GROQ_API_KEY='', GYMBOT_RETRIEVAL='auto')
    command = [sys.executable, '-m', 'streamlit', 'run', 'app.py',
               '--server.headless', 'true', '--server.address', '127.0.0.1',
               '--server.port', str(port), '--browser.gatherUsageStats', 'false']
    server = subprocess.Popen(command, cwd=root, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 120
        while True:
            if server.poll() is not None:
                raise RuntimeError('Streamlit exited before becoming ready')
            try:
                with urlopen(url + '/_stcore/health', timeout=2) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                pass
            if time.monotonic() >= deadline:
                raise TimeoutError('Streamlit did not become ready')
            time.sleep(.5)
        with sync_playwright() as playwright:
            options = {'headless': True}
            if os.getenv('GYMBOT_CHROME_PATH'):
                options['executable_path'] = os.environ['GYMBOT_CHROME_PATH']
            browser = playwright.chromium.launch(**options)
            try:
                page = browser.new_page(viewport={'width': 1400, 'height': 1000}, accept_downloads=True)
                page.goto(url, wait_until='domcontentloaded')
                expect(page.get_by_text('Calories', exact=True).first).to_be_visible(timeout=120000)
                page.get_by_role('button', name='Shuffle week').click()
                expect(page.get_by_role('button', name='Shuffle week')).to_be_visible(timeout=30000)
                with page.expect_download(timeout=30000) as download:
                    page.get_by_role('button', name='Download week (CSV)').click()
                assert download.value.suggested_filename == 'meal_plan.csv'
                page.get_by_text('🏋️ Training', exact=True).click()
                expect(page.get_by_text('Example schedule', exact=False).first).to_be_visible(timeout=30000)
                page.get_by_text('Weekly set distribution', exact=True).click()
                expect(page.get_by_text('Weekly set distribution', exact=True)).to_be_visible(timeout=30000)
                with page.expect_download(timeout=30000) as download:
                    page.get_by_role('button', name='Download training (CSV)').click()
                assert download.value.suggested_filename == 'training_plan.csv'
                page.get_by_text('💬 Ask', exact=True).click()
                messages = page.locator('[data-testid="stChatMessage"]')
                cases = [('what is red pasta', 'Red Pasta'), ('what is sogo', 'Sogo'),
                         ('i want a dessert', 'Dessert Options'),
                         ('dessert', 'Dessert Options'),
                         ('i hant a high protien', 'High-Protein Food Options'),
                         ('high protein food breackfast', 'High-Protein Breakfast Options'),
                         ('more', 'High-Protein Breakfast Options'),
                         ('vegetarian ones', 'High-Protein Breakfast Options'),
                         ('fish', 'Grilled Fish'), ('bannana', 'Banana'),
                         ('egg', 'Scrambled Eggs with Tomatoes'),
                         ('scrambled egg', 'Scrambled Eggs with Tomatoes'),
                         ('egg with tomato', 'Scrambled Eggs with Tomatoes'),
                         ('what is white rice', 'Plain Boiled Rice'), ('koshari', 'Koshari'),
                         ('what is intensity', 'Training intensity'),
                         ('high intensity', 'High Intensity'), ('leg extension', 'Leg Extensions'),
                         ('bench press', 'Dumbbell Bench Press'),
                         ('dumbbell bench press', 'Dumbbell Bench Press'),
                         ('what is koshari', 'Koshari'), ('calories in fish', 'Please specify'),
                         ('who is messi', "couldn't find"), ('what is bachamel', 'Béchamel'),
                         ('what is egg', 'Boiled Eggs'), ('What should I train on Day 2?', 'Day 2')]
                for question, expected in cases:
                    box = page.get_by_placeholder('Ask about your plan, a food, or an exercise')
                    box.fill(question)
                    box.press('Enter')
                    expect(messages.last).to_contain_text(expected, timeout=120000)
                page.get_by_text('Pregnant, breastfeeding, or have a medical condition / eating disorder history', exact=True).click()
                page.get_by_role('button', name='Build my plan').click()
                expect(page.get_by_text('Personalized calorie and exercise plans are unavailable', exact=False)).to_be_visible(timeout=30000)
                print(f'UI smoke test passed, including {len(cases)} chat questions and CSV downloads.')
            finally:
                browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == '__main__':
    main()
