#!/usr/bin/env python3
"""從 index.html 的週表資料（const SCH / const MEMS）產生 schedule.ics，讓觀眾訂閱。

用法：在 repo 根目錄執行 `python3 tools/make_ics.py`。
- 週表代表「台北時間的這一週」（週一到週日）。
- 這週以前的舊行程會從原本的 schedule.ics 保留下來（最多 8 週），
  所以訂閱的人回頭看還找得到。
- 內容沒變時輸出也完全相同，不會產生多餘的 commit。
"""
import json, re, sys, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / 'index.html'
OUT = ROOT / 'schedule.ics'
TZ = dt.timezone(dt.timedelta(hours=8))
SITE = 'https://luoluo1030.github.io/fifth_wheel/'
TWITCH = {'l': 'luoluo1030', 'n': 'noreen_cani', 'w': 'luoluo1030'}
KEEP_WEEKS = 8


def grab(name, s):
    m = re.search(r'const ' + name + r'=(\[.*?\]);\s*\n', s, re.S)
    if not m:
        sys.exit(f'找不到 const {name}')
    return json.loads(m.group(1))


def esc(t):
    return str(t).replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\r', '').replace('\n', '\\n')


def fold(line):
    out, cur = [], ''
    for ch in line:
        if len((cur + ch).encode('utf-8')) > 73:
            out.append(cur)
            cur = ' ' + ch
        else:
            cur += ch
    out.append(cur)
    return '\r\n'.join(out)


def main():
    s = HTML.read_text(encoding='utf-8')
    sch, mems = grab('SCH', s), grab('MEMS', s)
    short = {m['k']: (m.get('name') or '').split('・')[0] or m['k'] for m in mems}
    short['w'] = '伍輪全員'
    now = dt.datetime.now(TZ)
    monday = (now - dt.timedelta(days=now.weekday())).date()
    events, seen = [], {}
    for r in sch:
        who, t = r.get('who') or '', r.get('t') or ''
        if not who or not re.fullmatch(r'\d{1,2}:\d{2}', t):
            continue
        day = monday + dt.timedelta(days=(int(r['d']) - 1) % 7)
        hh, mm = map(int, t.split(':'))
        start = dt.datetime(day.year, day.month, day.day, hh, mm, tzinfo=TZ).astimezone(dt.timezone.utc)
        key = day.isoformat()
        seen[key] = seen.get(key, 0) + 1
        name = short.get(who, '伍輪')
        title = r.get('g') or '開台'
        desc = []
        if r.get('s'):
            desc.append(r['s'])
        if r.get('p'):
            desc.append('參與：' + '、'.join(r['p']))
        ch = TWITCH.get(who, 'luoluo1030')
        desc.append(f'https://www.twitch.tv/{ch}')
        desc.append('週表：' + SITE + '#schedule')
        events.append({
            'date': key,
            'lines': [
                'BEGIN:VEVENT',
                f'UID:fw-{day:%Y%m%d}-{seen[key]}@luoluo1030.github.io',
                f'DTSTAMP:{day:%Y%m%d}T000000Z',
                f'DTSTART:{start:%Y%m%dT%H%M%SZ}',
                'DURATION:PT3H',
                'SUMMARY:' + esc(f'【{name}】{title}'),
                'DESCRIPTION:' + esc('\n'.join(desc)),
                f'URL:https://www.twitch.tv/{ch}',
                'LOCATION:' + esc(f'Twitch @{ch}'),
                'END:VEVENT',
            ],
        })
    # 保留這週以前、8 週內的舊行程
    oldest = monday - dt.timedelta(weeks=KEEP_WEEKS)
    if OUT.exists():
        old = OUT.read_text(encoding='utf-8').replace('\r\n ', '').replace('\r\n', '\n')
        for blk in re.findall(r'BEGIN:VEVENT\n.*?END:VEVENT', old, re.S):
            m = re.search(r'UID:fw-(\d{8})-', blk)
            if not m:
                continue
            d = dt.datetime.strptime(m.group(1), '%Y%m%d').date()
            if oldest <= d < monday:
                events.append({'date': d.isoformat(), 'lines': blk.split('\n')})
    events.sort(key=lambda e: (e['date'], e['lines'][1]))
    out = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//FIFTH WHEEL//schedule//ZH-TW', 'CALSCALE:GREGORIAN',
           'METHOD:PUBLISH', 'X-WR-CALNAME:伍輪 FIFTH WHEEL 開台週表', 'X-WR-TIMEZONE:Asia/Taipei',
           'X-WR-CALDESC:' + esc('珞珞與諾琳的 Twitch 開台時間，每天自動更新。'),
           'REFRESH-INTERVAL;VALUE=DURATION:PT6H', 'X-PUBLISHED-TTL:PT6H']
    for e in events:
        out += e['lines']
    out.append('END:VCALENDAR')
    OUT.write_text('\r\n'.join(fold(l) for l in out) + '\r\n', encoding='utf-8', newline='')
    print(f'schedule.ics：本週 {sum(1 for e in events if e["date"] >= monday.isoformat())} 場，保留舊行程 {sum(1 for e in events if e["date"] < monday.isoformat())} 場')


if __name__ == '__main__':
    main()
