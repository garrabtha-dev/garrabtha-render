import json,os,re,sys,urllib.parse,urllib.request
def tok():
    d=json.load(open('/downloads/.keys/tokw_yt.json'))
    b=urllib.parse.urlencode({'client_id':os.environ['WID'],'client_secret':os.environ['WSEC'],'refresh_token':d['refresh_token'],'grant_type':'refresh_token'}).encode()
    t=json.load(urllib.request.urlopen('https://oauth2.googleapis.com/token',b))['access_token']
    d['access_token']=t; json.dump(d,open('/downloads/.keys/tokw_yt.json','w'))
    return t
def api(t,url,method='GET',body=None):
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+t,'Content-Type':'application/json'},method=method,data=json.dumps(body).encode() if body else None)
    return json.load(urllib.request.urlopen(req))
def stamp(vid,day=None,month='ديسمبر',year='2026',dry=False):
    t=tok()
    v=api(t,'https://www.googleapis.com/youtube/v3/videos?part=snippet&id='+vid)['items'][0]['snippet']
    desc=v['description']
    if 'بتتغير' in desc and 'لحظة القراءة' in desc:
        return vid,'already stamped'
    line=('الأسعار لحظة القراءة يوم %s %s %s وبتتغير.'%(day,month,year)) if day else 'الأسعار دي وقت بناء الفيديو، وبتتغير.'
    new=desc.rstrip()+'\n\n'+line
    if dry:
        return vid,('DRY: '+line)
    body={'id':vid,'snippet':{'title':v['title'],'description':new,'tags':v.get('tags',[]),'categoryId':v.get('categoryId','28')}}
    api(t,'https://www.googleapis.com/youtube/v3/videos?part=snippet','PUT',body)
    return vid,('updated: '+line)
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--video',required=True); ap.add_argument('--day'); ap.add_argument('--dry',action='store_true')
    a=ap.parse_args()
    print(stamp(a.video,a.day,dry=a.dry))
