# 코맥스 조달 제품 규격 · 가격표

- `index.html`: 공개 페이지 (GitHub Pages)
- `scripts/update_prices.py`: 나라장터 종합쇼핑몰 API에서 코맥스 품목 단가를 받아 `index.html`에 반영
- `.github/workflows/update-prices.yml`: 매일 오전 6시(한국 시간)에 위 스크립트를 실행하고 바뀐 내용을 저장

API 키는 저장소 Settings > Secrets and variables > Actions 의 `G2B_KEY` 에 넣습니다.
