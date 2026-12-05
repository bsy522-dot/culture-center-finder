# -*- coding: utf-8 -*-
"""강좌 목록 무한스크롤 — 100개에서 멈추지 않는지 (2026-12-05 검수 결함 회귀 시험).

결함: 무한스크롤 감시 div 가 탭(목록↔통계 등)을 오가면 새로 만들어지는데, 감시를 filtered.length 가
바뀔 때만 다시 걸어서 옛 div 만 보고 있었다 → 100개에서 영영 멈춤.

실행: dist/ (또는 app 루트)를 정적 서버로 띄운 뒤
  python tests/e2e_infinite_scroll.py [URL]   (기본 http://127.0.0.1:8801/index.html)
"""
import re
import sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8801/index.html"
results = []


def check(name, cond, detail=""):
    results.append((name, cond))
    print(f"  [{'PASS' if cond else 'FAIL'}] {name} {detail}")


ROWS_JS = """()=>{
  const cards=document.querySelectorAll('.course-card').length;
  const trs=[...document.querySelectorAll('table tbody tr')].filter(t=>t.querySelectorAll('td').length>3).length;
  return Math.max(cards,trs);
}"""
TOTAL_JS = r"""()=>{const m=document.body.innerText.match(/더 불러오는 중\.\.\. \(([\d,]+)\/([\d,]+)\)/);
  return m?parseInt(m[2].replace(/,/g,'')):0}"""


def click_tab(pg, pat):
    pg.evaluate("(p)=>{const b=[...document.querySelectorAll('button.tb')].find(b=>new RegExp(p).test(b.innerText));if(b)b.click();}", pat)
    pg.wait_for_timeout(700)


def scroll_until(pg, target, steps=12):
    for _ in range(steps):
        if pg.evaluate(ROWS_JS) > target:
            break
        pg.mouse.wheel(0, 30000)
        pg.wait_for_timeout(600)
    return pg.evaluate(ROWS_JS)


with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        b = p.chromium.launch(headless=True)

    # 1) 데스크톱 목록 — 기본 상태
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    pg.goto(URL, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(4000)
    total = pg.evaluate(TOTAL_JS)
    check("전체 강좌 수가 100 초과(시험 전제)", total > 300, f"(전체 {total})")
    n0 = pg.evaluate(ROWS_JS)
    n = scroll_until(pg, 300)
    check("기본 목록: 스크롤로 100개 넘게 불러옴", n > 300, f"(처음 {n0} → {n})")

    # 2) 탭 전환 뒤(결함 재현 경로)
    pg.goto(URL, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(4000)
    click_tab(pg, "통계")
    click_tab(pg, "^목록$")
    n = scroll_until(pg, 300)
    check("통계→목록 탭 전환 뒤에도 100개 넘게 불러옴", n > 300, f"({n})")

    # 3) '더 보기' 단추
    pg.goto(URL, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(4000)
    before = pg.evaluate(ROWS_JS)
    pg.evaluate("()=>{const b=[...document.querySelectorAll('[data-ccf-sentinel] button')].find(b=>/더 보기/.test(b.innerText));b&&b.click();}")
    pg.wait_for_timeout(800)
    after = pg.evaluate(ROWS_JS)
    check("'더 보기' 단추로 더 불러옴", after > before, f"({before} → {after})")
    check("콘솔 오류 0", not errs, str(errs[:2]))
    pg.close()

    # 4) 모바일(카드) — 30개 시작, 스크롤로 100 초과
    mp = b.new_page(viewport={"width": 390, "height": 844})
    mp.goto(URL, wait_until="networkidle", timeout=60000)
    mp.wait_for_timeout(4000)
    m0 = mp.evaluate(ROWS_JS)
    m = scroll_until(mp, 130)
    check("모바일 카드: 100개 넘게 불러옴", m > 130, f"(처음 {m0} → {m})")
    mp.close()
    b.close()

fails = [n for n, c in results if not c]
print(f"\n결과: {len(results) - len(fails)}/{len(results)} 통과")
sys.exit(1 if fails else 0)
