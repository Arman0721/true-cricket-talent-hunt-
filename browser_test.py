"""Optional end-to-end checks in Chromium against an isolated local server."""
import os
from playwright.sync_api import sync_playwright
from smoke_test import run


def check_pages(page, base):
    paths = {"/"}
    for width in (360, 1440):
        page.set_viewport_size({"width": width, "height": 800})
        visited = set()
        while paths - visited:
            path = min(paths - visited)
            visited.add(path)
            response = page.goto(base + path)
            assert response.status == 200, (path, response.status)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (path, width)
            paths.update(page.evaluate("""Array.from(document.links)
                .filter(a => a.origin === location.origin && a.pathname.endsWith('/'))
                .map(a => a.pathname)"""))
        assert {"/status/", "/trials/jaipur/", "/policies/", "/faq/"} <= visited
        print(f"{len(visited)} pages checked at {width}px")


def check_registration(page, base):
    for path in ("/status/", "/status/#result", "/status/#payment"):
        page.goto(base + path)
        page.click("header .register")
        page.fill("#signup [name=name]", "Test Player")
        page.fill("#signup [name=phone]", "9000000000")
        page.select_option("#signup [name=state]", "Bihar")
        page.select_option("#trialCity", "Patna")
        page.select_option("#signup [name=role]", "Bowler")
        page.click("#signup button[type=submit]")
        page.wait_for_selector("#player #copy")
        assert "Online payments are paused" in page.inner_text("#pay")
        page.click("#leave")
        page.wait_for_selector("#lookup")
        print(f"Registration from {path} and return passed")


def check_logout(page, base, password):
    page.goto(base + "/admin/")
    page.fill("#login [name=user]", "admin123")
    page.fill("#login [name=password]", password)
    page.click("#login button[type=submit]")
    page.wait_for_selector("#panel")
    # Hold a successful response in the browser until the admin has logged out.
    page.evaluate("""async () => {
        const original = window.fetch;
        let ready;
        const received = new Promise(resolve => { ready = resolve });
        const gate = new Promise(resolve => { window.release = resolve });
        window.fetch = async (...args) => {
            const response = await original(...args);
            if (args[0] === '/api/dashboard') {
                ready(response.ok);
                await gate;
            }
            return response;
        };
        window.pendingRefresh = load();
        if (!await received) throw Error('Dashboard failed');
    }""")
    page.click("#logout")
    page.wait_for_selector("#login form")
    page.evaluate("async () => { release(); await pendingRefresh }")
    assert page.locator("#panel").is_hidden()
    assert page.evaluate("data === null && work.childElementCount === 0")
    print("Delayed dashboard response ignored after logout")


def exercise(base, password):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page()
        page.set_default_timeout(20000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def check_response(response):
            if response.status == 401 and response.url == base + "/api/dashboard":
                return  # Before login
            if response.status >= 400:
                errors.append((response.status, response.url))

        page.on("response", check_response)
        check_pages(page, base)
        check_registration(page, base)
        check_logout(page, base, password)
        assert not errors, errors[:10]
        browser.close()


if __name__ == "__main__":
    run(exercise)
