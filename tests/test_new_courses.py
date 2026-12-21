"""'새로 올라온' 거르기 화면 점검 (2026-12-21) — data/ 는 읽기만 하고 new.json 은 가로채서 지어낸 것을 준다.
실행: python tests/test_new_courses.py [찍은 화면을 둘 폴더]   (playwright 필요, 빌드한 dist/ 가 있으면 그것을 본다)"""
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "dist") if os.path.isdir(os.path.join(ROOT, "dist")) else ROOT
SHOT = sys.argv[1] if len(sys.argv) > 1 else None
ROWS = json.load(open(os.path.join(SITE, "data", "all.json"), encoding="utf-8"))
KEYS = [r[12] for r in ROWS if r[13] > "2027"][:7]


def give(body, route):
    route.fulfill(json=body) if body else route.fulfill(status=404, body="x")


def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def copyfile(self, src, dst):
            try:
                super().copyfile(src, dst)
            except ConnectionError:      # 창을 닫아 끊긴 것
                pass
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    fails = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        ok or fails.append(msg)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w in (390, 1280):
            for case, body in (("있음", {"since": "2026-12-15", "keys": KEYS}), ("0건", {"since": "2026-12-15", "keys": []}), ("파일 없음", None)):
                ctx = b.new_context(viewport={"width": w, "height": 844}, service_workers="block")
                ctx.add_init_script("try{localStorage.setItem('cc-onboarded','1')}catch(e){}")
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
                pg.route("**/data/new.json", functools.partial(give, body))
                pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/index.html", wait_until="load")
                pg.get_by_text("상세 필터").first.wait_for()
                pg.wait_for_function("window.__v4Data&&window.__v4Data.length>1000")
                pg.wait_for_timeout(1500)
                if not pg.get_by_role("button", name="신규/모집중", exact=True).count():
                    pg.get_by_text("상세 필터").first.click()
                btn = pg.get_by_role("button", name="새로 올라온", exact=True)
                if case == "있음":
                    check(btn.count() == 1, f"{w} 새 강좌가 있으면 단추가 보임")
                    if btn.count():
                        btn.click()
                        pg.wait_for_timeout(600)
                        names = {r[4] for r in ROWS if r[12] in KEYS}
                        txt = pg.inner_text("body")
                        check(any(n[:12] in txt for n in names) and pg.get_by_text("시기: 새로 올라온").count() > 0, f"{w} 누르면 그 강좌만")
                        check(" 7개" in txt or "7건" in txt or "7개" in txt, f"{w} 7건으로 줄어듦")
                        check(pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{w} 옆으로 안 넘침")
                        if SHOT:
                            pg.screenshot(path=os.path.join(SHOT, f"munsen_new_{w}.png"))
                else:
                    check(btn.count() == 0, f"{w} {case}이면 단추 숨김")
                check(not errs, f"{w} {case} 화면 오류 없음 {errs[:2]}")
                ctx.close()
        b.close()
    print("전부 통과" if not fails else f"{len(fails)}건 실패")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
