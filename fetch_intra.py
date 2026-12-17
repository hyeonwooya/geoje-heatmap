name: Update intraday flow

# 하루 흐름(5분봉) 저장. 국내 장중 30분마다(09:07~15:37 KST), 국내 마감 후 15:50·16:30, 미국 마감 후 06:15·06:50 KST(서머타임 05:15). 시간은 UTC
on:
  schedule:
    - cron: '7,37 0-6 * * 1-5'
    - cron: '50 6 * * 1-5'
    - cron: '30 7 * * 1-5'
    - cron: '15,50 21 * * 1-5'
    - cron: '15 20 * * 1-5'
  workflow_dispatch:

permissions:
  contents: write

concurrency:
  group: intra
  cancel-in-progress: false

jobs:
  update:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: python fetch_intra.py
      - name: Commit
        run: |
          git config user.name "heatmap-bot"
          git config user.email "heatmap-bot@users.noreply.github.com"
          git add data_intra.json
          git diff --cached --quiet && echo "no change" && exit 0
          git commit -m "intra $(TZ=Asia/Seoul date '+%Y-%m-%d %H:%M KST')"
          for i in 1 2 3; do git pull --rebase -X theirs && git push && break; sleep 10; done
