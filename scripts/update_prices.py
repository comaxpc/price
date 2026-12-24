"""나라장터 종합쇼핑몰에서 주식회사 코맥스 품목의 현재 단가를 받아 index.html에 반영합니다.
API 키는 저장소 Secrets의 G2B_KEY 에서 읽습니다. 표준 라이브러리만 씁니다."""
import http.client, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

URL = 'https://apis.data.go.kr/1230000/at/ShoppingMallPrdctInfoService/getMASCntrctPrdctInfoList'
CORP = '주식회사 코맥스'
FIRST_YEAR = 2026
PAGE = os.path.join(os.path.dirname(__file__), '..', 'index.html')
KST = timezone(timedelta(hours=9))

RETRY_WAITS = (30, 60, 120, 240)   # 접속 실패 시 다시 시도하기 전 대기 시간(초)

def fetch_text(url):
    """나라장터 서버가 잠시 응답하지 않으면 간격을 늘려 가며 다시 시도합니다."""
    for wait in (*RETRY_WAITS, None):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read().decode('utf-8')
        except (OSError, http.client.HTTPException) as e:
            # 인증키 오류 같은 4xx는 다시 시도해도 같으므로 바로 멈춥니다(429 호출 제한은 제외).
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429:
                sys.exit(f'나라장터 서버가 요청을 거절했습니다: {e}')
            if wait is None:
                sys.exit(f'나라장터 서버에 {len(RETRY_WAITS) + 1}번 접속했지만 실패했습니다: {e}')
            print(f'나라장터 접속 실패({e}), {wait}초 뒤 다시 시도합니다.', flush=True)
            time.sleep(wait)

def fetch_year(key, y):
    out = []
    for page in range(1, 11):
        q = urllib.parse.urlencode({'serviceKey': key, 'type': 'json', 'numOfRows': 100, 'pageNo': page,
                                    'cntrctCorpNm': CORP, 'rgstDtBgnDt': f'{y}01010000', 'rgstDtEndDt': f'{y}12312359'})
        text = fetch_text(f'{URL}?{q}')
        try:
            body = json.loads(text)['response']['body']
        except Exception:
            sys.exit('나라장터 응답을 읽을 수 없습니다: ' + text[:300])
        items = body.get('items') or []
        if isinstance(items, dict):
            items = items.get('item') or []
        if isinstance(items, dict):
            items = [items]
        out += items
        if len(items) < 100 or len(out) >= int(body.get('totalCount') or 0):
            break
    return out

def main():
    key = os.environ.get('G2B_KEY')
    if not key:
        sys.exit('G2B_KEY 가 없습니다. 저장소 Settings > Secrets and variables > Actions 에 넣어 주세요.')
    now = datetime.now(KST)
    items = [it for y in range(FIRST_YEAR, now.year + 1) for it in fetch_year(key, y)]
    live = {}
    for it in items:
        try:
            live[str(it['prdctIdntNo'])] = int(str(it['cntrctPrceAmt']).replace(',', ''))
        except (KeyError, ValueError):
            pass
    print(f'나라장터 품목 {len(items)}개, 단가 읽음 {len(live)}개')

    s = open(PAGE, encoding='utf-8').read()
    m = re.search(r'const D=(\{.*?\});\nconst PH', s, re.S)
    D = json.loads(m.group(1))
    rows = D['pcs'] + D['mons']
    known = {p['id'] for p in rows}
    matched = [p for p in rows if p['id'] in live]
    if len(matched) < len(rows) // 2:
        sys.exit(f'페이지 모델 {len(rows)}개 중 {len(matched)}개만 나라장터에서 찾았습니다. 안전을 위해 바꾸지 않습니다.')

    changes = []
    for p in matched:
        if p['p'] != live[p['id']]:
            changes.append(f"{p['id']} {p['m']}: {p['p']:,} → {live[p['id']]:,}")
            p['p'] = live[p['id']]
    gone = [p for p in rows if p['id'] not in live]
    D['pcs'] = [p for p in D['pcs'] if p['id'] in live]
    D['mons'] = [p for p in D['mons'] if p['id'] in live]
    new = sorted(set(live) - known)

    s = s[:m.start(1)] + json.dumps(D, ensure_ascii=False) + s[m.end(1):]
    s = re.sub(r'\d{4}년 \d{1,2}월 \d{1,2}일에 조회한', f'{now.year}년 {now.month}월 {now.day}일에 조회한', s)
    open(PAGE, 'w', encoding='utf-8').write(s)

    report = [f'## {now:%Y-%m-%d %H:%M} 나라장터 단가 갱신', f'- 단가 변경 {len(changes)}건', *[f'  - {c}' for c in changes],
              f'- 나라장터에서 내려가 목록에서 뺀 모델 {len(gone)}개', *[f"  - {p['id']} {p['m']}" for p in gone],
              f'- 페이지에 없는 신규 품목 {len(new)}개 (규격·사진 정리가 필요해 자동 추가하지 않음)', *[f'  - {i}' for i in new]]
    print('\n'.join(report))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write('\n'.join(report) + '\n')

if __name__ == '__main__':
    main()
