import os, time, re, logging
import requests
from dotenv import load_dotenv
load_dotenv()
BASE='https://ai-interview.azzurrohotels.com/api/hotel/v1'
KEY=os.getenv('HOTEL_API_KEY')
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.StreamHandler(),logging.FileHandler('hotel.log',encoding='utf-8')])
s=requests.Session(); s.headers.update({'Authorization':f'Bearer {KEY}'})
last=0

def api(method,path,**kw):
    global last
    time.sleep(max(0,.24-(time.monotonic()-last))); last=time.monotonic()
    r=s.request(method,BASE+path,timeout=3,**kw)
    if r.status_code==429: time.sleep(1); raise RuntimeError('Rate limited; will retry next cycle')
    r.raise_for_status(); return r.json()

def get(path): return api('GET',path)
def post(path,**body):
    result=api('POST',path,json=body); logging.info('%s %s => %s',path,body,result); return result

def rows(obj,key):
    if isinstance(obj,list): return obj
    v=obj.get(key,obj.get('data',[]))
    return v.get(key,[]) if isinstance(v,dict) else v

def all_bookings():
    first=get('/bookings')
    result=list(rows(first,'bookings'))
    for number in range(2,int(first.get('pages',1))+1):
        page=get('/bookings?page='+str(number))
        if int(page.get('page',0)) != number:
            raise RuntimeError('Booking pagination did not return requested page')
        result.extend(rows(page,'bookings'))
    logging.info('Loaded %s bookings across %s pages',len(result),first.get('pages',1))
    return result

def bid(b): return b.get('booking_id',b.get('id'))
def rid(r): return r.get('room',r.get('id'))
def minute(t):
    m=re.search(r'(\d{1,2}):(\d{2})',str(t)); return int(m[1])*60+int(m[2]) if m else 0

def preferences(b):
    c=str(b.get('comment') or '').lower(); floor=None; avoid=set(); exact=None
    for pattern in [r'(?:floor|level)\s*([1-4])',r'([1-4])(?:st|nd|rd|th)\s+floor']:
        m=re.search(pattern,c)
        if m: floor=int(m[1]); break
    if re.search(r'ground floor|first floor|step.free|no stairs|wheelchair|low floor',c): floor=1
    if re.search(r'top floor|highest floor|fourth floor',c): floor=4
    if 'second floor' in c: floor=2
    if 'third floor' in c: floor=3
    if re.search(r'not (?:on )?(?:the )?(?:ground|first) floor|above (?:the )?ground floor',c): avoid.add(1); floor=None
    m=re.search(r'\broom\s+([1-4]0[1-5])\b',c)
    if m: exact=int(m[1])
    return floor,avoid,exact

sizes={'single':1,'double':2,'family':3}
def required_size(b):
    need=sizes.get(str(b.get('room_type','single')).lower(),1)
    c=str(b.get('comment') or '').lower()
    if re.search(r'bigger bed|larger bed|double bed|double room|two beds|(?:sister|brother|partner|friend|spouse) (?:is |will be )?joining|room for two',c):
        need=max(need,2)
    if re.search(r'family room|room for (?:three|four|3|4)|(?:two|2) (?:children|kids) (?:are )?joining',c):
        need=max(need,3)
    if re.search(r'(?:bigger|larger) room than|upgrade.*(?:room|booking)|bigger bed than i booked',c):
        need=max(need,min(3,sizes.get(str(b.get('room_type','single')).lower(),1)+1))
    return need

def choose(b,rooms,reserved,blocked):
    floor,avoid,exact=preferences(b); need=required_size(b)
    if b.get('step_free'): floor=1
    candidates=[]
    for r in rooms:
        n=rid(r); f=int(r.get('floor',int(n)//100)); size=sizes.get(str(r.get('type','')).lower(),0)
        if str(n) in blocked or str(n) in reserved or r.get('occupied_by') or not r.get('clean') or r.get('cleaner_inside') or size<need: continue
        if b.get('step_free') and f!=1: continue
        if f in avoid: continue
        comment=str(b.get('comment') or '').lower()
        if re.search(r'nothing above|no higher than|not above|at most|maximum',comment) and floor:
            if f>floor: continue
        elif floor and f!=floor: continue
        if exact and int(n)!=exact: continue
        score=(100 if exact and int(n)!=exact else 0)+(50 if floor and f!=floor else 0)+(size-need)*5+(3 if f==1 and not b.get('step_free') and floor!=1 else 0)
        candidates.append((score,int(n),n))
    return min(candidates)[2] if candidates else None

def classify(text):
    t=text.lower(); topics=[]
    patterns={'safety':r'fire|smoke|sparks?|electric shock|flood|ceiling.*(?:water|leak)|water.*ceiling|injur|danger|trapped|gas smell|broken glass|blood|medical|threat|burning|scald', 'refund':r'refund|money back|reimburse|compensation|return my money', 'room_problem':r'no funciona|poca agua|stopped working|broken|not work|doesn.t work|won.t work|leak|dirty|smell|mould|mold|blocked|clog|no hot water|no water|no heating|no air|fault|damaged|ducha|toilet|shower|air condition|light|heater|lock|door', 'noise':r'noise|noisy|loud|music|shouting|yelling|banging|can.t sleep.*(?:next door|neighbou?r)' , 'late_arrival':r'flight.*delay|flight.*cancel|late arrival|arriv.*late|late check.in|arriv.*(?:midnight|tonight)', 'early_checkin':r'early check.in|check in early|arriv.*early', 'lost_property':r'left behind|lost (?:my|a|an|the)|forgot|left my', 'question':r'\?|what time|where|how can|can i|could you|is there'}
    for k,p in patterns.items():
        if re.search(p,t): topics.append(k)
    if not topics: topics=['question']
    repair=bool('room_problem' in topics and re.search(r'no funciona|poca agua|stopped working|broken|not work|doesn.t work|won.t work|leak|blocked|clog|no hot water|no water|no heating|no air|fault|damaged|lock|sparks',t))
    parts=[]
    if 'safety' in topics: parts.append('Your safety comes first. Please move away from the hazard to a safe area and contact emergency services if there is immediate danger. I am escalating this urgently to management.')
    if 'refund' in topics: parts.append('I am sorry about your experience. I will refer your refund request to the manager for review; only the manager can approve it.')
    if 'room_problem' in topics: parts.append('I am sorry about the room issue. I have recorded it for the hotel team to investigate.')
    if 'noise' in topics: parts.append('I am sorry about the disturbance. I have recorded your noise complaint for follow-up.')
    if 'late_arrival' in topics: parts.append('Thank you for letting us know about your arrival time. We have noted your message.')
    if 'early_checkin' in topics: parts.append('Early check-in depends on a suitable clean room being available; we cannot guarantee it yet.')
    if 'lost_property' in topics: parts.append('I am sorry your item is missing. We can check lost property and the area you mentioned. Please provide any identifying details not already supplied.')
    if 'question' in topics: parts.append('Thank you for your message. I have noted your question for the hotel team; please share any further details.')
    return topics,' '.join(parts),bool(set(topics)&{'safety','refund'}),repair

def main():
    if not KEY: raise SystemExit('Set HOTEL_API_KEY in .env first')
    cursor=0; bookings={}; arrivals={}; messages={}; replied=set(); repairs={}; cleaning={}; dirty={}; blocked=set(); assigned={}; notices=set(); cancelled=set(); checkedout=set(); next_report=-999; event_fields={}; notice_rooms=set(); notice_until=0; notice_deadline=0; seen=set(); field_times={}
    while True:
        try:
            status=get('/status'); now=minute(status.get('hotel_time')); logging.info('Hotel time %s',status.get('hotel_time'))
            if status.get('finished') or status.get('day_finished') or status.get('status') in ('finished','completed','ended'): break
            if now-next_report>=60:
                for b in all_bookings():
                    k=str(bid(b)); bookings[k]={**bookings.get(k,{}),**b,**event_fields.get(k,{})}
                next_report=now
            while True:
                page=get('/events?after='+str(cursor)); events=rows(page,'events')
                for e in events:
                    eid=e.get('event_id');
                    if eid and eid in seen: continue
                    d=e.get('data',{}); typ=e.get('type','').replace(' ','.').replace('_','.'); k=str(d.get('booking_id') or bid(d.get('booking') or {}) or d.get('id','')); t=minute(e.get('occurred_at',status.get('hotel_time')))
                    if typ=='booking.created':
                        fields=d.get('booking',d); fields={f:v for f,v in fields.items() if t>=field_times.get((k,f),-1)}; field_times.update({(k,f):t for f in fields}); event_fields.setdefault(k,{}).update(fields); bookings.setdefault(k,{}).update(fields)
                    elif typ=='booking.changed':
                        fields=d.get('changes',d.get('changed',d)); fields={f:v for f,v in fields.items() if t>=field_times.get((k,f),-1)}; field_times.update({(k,f):t for f in fields}); event_fields.setdefault(k,{}).update(fields); bookings.setdefault(k,{}).update(fields)
                    elif typ=='booking.cancelled': cancelled.add(k); arrivals.pop(k,None); assigned.pop(k,None)
                    elif typ=='guest.arrived':
                        arrivals[k]=min(t,arrivals.get(k,t)); bookings.setdefault(k,{}).update(d.get('booking',{})); logging.info('ARRIVAL %s: %s',k,bookings[k])
                    elif typ=='guest.checked.out': checkedout.add(k); arrivals.pop(k,None); assigned.pop(k,None); dirty[str(d.get('room'))]=t
                    elif typ=='message.received': messages[str(d.get('message_id',d.get('id')))]=(d,t)
                    elif typ=='cleaning.finished': cleaning.pop(str(d.get('room')),None); dirty.pop(str(d.get('room')),None)
                    elif typ=='repair.finished': repairs.pop(str(d.get('room')),None)
                    elif typ=='notice':
                        logging.warning('URGENT NOTICE: %s',d); print('\a',flush=True)
                        text=str(d.get('text','')).lower()
                        if re.search(r'empty|vacant|unoccupied',text) and 'clean' in text:
                            nums=set(re.findall(r'\b[1-4]0[1-5]\b',text)); times=re.findall(r'\b\d{1,2}:\d{2}\b',text)
                            if nums and times:
                                notice_rooms=nums; notice_deadline=minute(times[0]); notice_until=minute(times[1]) if len(times)>1 else notice_deadline+(60 if re.search(r'one hour|an hour|1 hour|60 minutes',text) else 960)
                                logging.warning('Automatic vacancy plan: %s until %s',notice_rooms,notice_until)
                        if not notice_rooms: logging.warning('Unsupported notice: operator action required')
                    if eid: seen.add(eid)
                now=minute(page.get('hotel_time')) or now
                new=page.get('next',cursor)
                if new is None or new==cursor or not events: break
                cursor=new
                if len(events)<50: break
            rooms=rows(get('/rooms'),'rooms'); roommap={str(rid(r)):r for r in rooms}
            # Optional operator block list, reloaded every cycle.
            blocked=set()
            if os.path.exists('blocked_rooms.txt'):
                blocked=set(open('blocked_rooms.txt').read().split())
            if now<notice_until: blocked.update(notice_rooms)
            assigned={str(r['occupied_by']):rid(r) for r in rooms if r.get('occupied_by')}
            for r in rooms:
                k=str(r.get('occupied_by'))
                if str(rid(r)) not in blocked or not r.get('occupied_by') or now>=notice_until: continue
                b=bookings.get(k)
                if not b or not b.get('room_type'): continue
                n=choose(b,rooms,set(),blocked)
                if n is not None:
                    post('/assign',booking_id=k,room=n); roommap[str(n)]['occupied_by']=k; r['occupied_by']=None; r['clean']=False; assigned[k]=n; dirty[str(rid(r))]=now
            for k,t in sorted(arrivals.items(),key=lambda x:(not bookings.get(x[0],{}).get('step_free'),x[1])):
                if k in cancelled or k in checkedout or k in assigned or now-t>=30: continue
                b=bookings.get(k)
                if not b or not b.get('room_type'):
                    logging.warning('Missing booking details for %s',k); continue
                existing=next((rid(r) for r in rooms if str(r.get('occupied_by'))==k),None)
                if existing: assigned[k]=existing; continue
                n=choose(b,rooms,{str(v) for v in assigned.values()},blocked)
                if n is not None:
                    post('/assign',booking_id=k,room=n); assigned[k]=n; roommap[str(n)]['occupied_by']=k
            for mid,(d,t) in sorted(messages.items(),key=lambda x:(not classify(x[1][0].get('text',''))[2],x[1][1])):
                if mid in replied: continue
                topics,reply,escalate,repair=classify(d.get('text','')); k=str(d.get('booking_id')); b=bookings.get(k,{})
                post('/reply',message_id=d.get('message_id',d.get('id')),text=reply,topics=topics,escalate=escalate); replied.add(mid)
                if repair:
                    n=assigned.get(k) or b.get('room') or next((rid(r) for r in rooms if str(r.get('occupied_by'))==k),None)
                    if n: repairs.setdefault(str(n),{'room':n,'time':t,'started':False,'urgent':'safety' in topics})
            if not any(v['started'] for v in repairs.values()):
                pending=sorted(repairs.values(),key=lambda v:(not v['urgent'],v['time']))
                if pending: post('/repair',room=pending[0]['room']); pending[0]['started']=True
            active=max(len(cleaning),sum(bool(r.get('cleaner_inside')) for r in rooms))
            candidates=[r for r in rooms if not r.get('clean') and not r.get('occupied_by') and not r.get('cleaner_inside') and str(rid(r)) not in cleaning ]
            for r in sorted(candidates,key=lambda r:(str(rid(r)) not in blocked,dirty.get(str(rid(r)),now)))[:max(0,2-active)]:
                n=rid(r); post('/clean',room=n); cleaning[str(n)]=now
            time.sleep(.35)
        except (requests.RequestException,RuntimeError,ValueError,TypeError,KeyError) as e:
            if isinstance(e,requests.HTTPError) and e.response is not None and e.response.status_code==410: break
            logging.error('Cycle error: %s',e); time.sleep(.3)
    logging.info('Day finished')

if __name__=='__main__': main()
