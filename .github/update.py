from datetime import date, timedelta, datetime, timezone
import os, json, urllib.request, itertools, collections, pathlib, html

def card(total, current, best, label):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="820" height="136" viewBox="0 0 820 136" font-family="Arial,sans-serif"><rect width="820" height="136" rx="12" fill="#121b26"/><path d="M273 20v65M547 20v65" stroke="#354456"/>'
    for x, n, text in zip((136,410,684),(total,current,best),('Total contributions','Current streak · days','Longest streak · days')):
        svg += f'<text x="{x}" y="52" font-size="34" fill="#a5cfff" text-anchor="middle" font-weight="bold">{n}</text><text x="{x}" y="80" fill="#e6edf3" font-size="16" text-anchor="middle">{text}</text>'
    svg += f'<text x="410" y="116" fill="#abb9ca" font-size="13" text-anchor="middle">{label}</text></svg>'
    pathlib.Path('assets/activity.svg').write_text(svg)

def streaks(days):
    runs=[len(list(g)) for k,g in itertools.groupby(days,key=bool) if k]
    current=0
    for n in reversed(days if days[-1] else days[:-1]):
        if not n: break
        current+=1
    return sum(days),current,max(runs,default=0)

def query(q,v):
    req=urllib.request.Request('https://api.github.com/graphql',json.dumps(dict(query=q,variables=v)).encode(),headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as response:
        obj=json.load(response)
    if obj.get('errors'): raise RuntimeError(str(obj['errors']))
    return obj['data']['user']

def collect_all_days(today):
    account = query('query { user(login:"sourabh14098-maker") { createdAt } }', {})
    start = date.fromisoformat(account['createdAt'][:10])
    counts = {}
    cursor = start
    while cursor <= today:
        end = min(today, cursor + timedelta(days=364))
        data = query(
            'query($from:DateTime!,$to:DateTime!){user(login:"sourabh14098-maker"){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}',
            {'from':str(cursor)+'T00:00:00Z','to':str(end)+'T23:59:59Z'}
        )
        for week in data['contributionsCollection']['contributionCalendar']['weeks']:
            for day in week['contributionDays']:
                d = date.fromisoformat(day['date'])
                if cursor <= d <= end:
                    counts[d] = day['contributionCount']
        cursor = end + timedelta(days=1)
    return [counts.get(start + timedelta(days=i), 0) for i in range((today-start).days+1)]

if __name__=='__main__':
    today=datetime.now(timezone.utc).date()
    days=collect_all_days(today)
    langs=collections.Counter()
    cursor=None
    while True:
        repos=query('''query($after:String){user(login:"sourabh14098-maker"){repositories(first:50,after:$after,privacy:PUBLIC,isFork:false,ownerAffiliations:[OWNER]){nodes{languages(first:100,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}} pageInfo{hasNextPage endCursor}}}}''',{'after':cursor})['repositories']
        for r in repos['nodes']:
            for item in r['languages']['edges']: langs[item['node']['name']]+=item['size']
        if not repos['pageInfo']['hasNextPage']: break
        cursor=repos['pageInfo']['endCursor']
    card(*streaks(days),f'All-time visible activity · Through {today} UTC')
    if sum(langs.values()):
        line=' · '.join(f'**{html.escape(k)}** {n/sum(langs.values()):.1%}' for k,n in langs.most_common(5))
        p=pathlib.Path('README.md')
        a,b=p.read_text().split('<!-- languages -->')
        p.write_text(a+'<!-- languages -->\n'+line+'\n\nBy code size in my public, non-fork repositories.\n<!-- end -->'+b.split('<!-- end -->')[1])
