# geoje-heatmap

미래에셋증권 거제WM 팀 홈 '한국 히트맵' 데이터 수집용 저장소입니다.

- 평일 장중 30분마다(09:07~15:37 KST)와 마감 후(15:52 KST) GitHub Actions가 야후 파이낸스(yfinance)에서 시세를 받아 `data.json`을 갱신합니다.
- 대상: KOSPI 시총 상위 200 · KOSDAQ 150 · 주요 ETF 54 (`universe.json`)
- 기간: 1D · 1W · 1M · 3M · 6M · 1Y · 3Y · 5Y · 10Y
- 시세는 지연 시세입니다. 매매 판단·고객 안내 전에는 HTS로 확인하세요.
- 고객 정보·개인정보는 이 저장소에 두지 않습니다.

종목·업종 초기 구성은 bluelagoon1222/Finviz-Korea 공개 데이터를 참고했습니다.

수동 실행: Actions → Update heatmap data → Run workflow
