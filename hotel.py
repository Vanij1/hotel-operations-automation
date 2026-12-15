import os,time,logging,re,sqlite3,json,getpass
import requests
BASE='https://ai-interview.azzurrohotels.com/api/hotel/v1'
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.StreamHandler(),logging.FileHandler('hotel.log')])
log=logging.getLogger('hotel')
class API:
 def __init__(self):
  self.s=requests.Session(); self.s.headers['Authorization']='Bearer '+(os.getenv('HOTEL_API_KEY') or getpass.getpass('Hotel API key: ')); self.last=0; self.clock=''
 def call(self,path,body=None):
  time.sleep(max(0,.23-(time.monotonic()-self.last))); self.last=time.monotonic()
  try:
   r=self.s.request('GET' if body is None else 'POST',BASE+path,json=body,timeout=5); 
   if r.status_code==409 and path=='/reply':
    log.warning("Reply conflict: %s",r.text); return {"ok":True,"conflict":True}
   r.raise_for_status(); d=r.json(); self.clock=d.get('hotel_time',self.clock); return d
  except requests.RequestException as e: log.warning('%s failed: %s',path,e); return None
 def act(self,path,body):
  d=self.call(path,body); ok=d is not None and d.get('ok',d.get('success',True)) is not False and not d.get('error'); log.info('%s %s -> %s',path,body, d); return ok

def minute(s):
 m=re.search(r'(\d{1,2}):(\d{2})',str(s)); 
 if not m: return 0
 h=int(m[1]); suffix=str(s)[m.end():].strip().lower(); h=(h%12)+(12 if suffix.startswith('pm') else 0) if suffix.startswith(('am','pm')) else h
 return h*60+int(m[2])

def preferences(b):
 t=str(b.get('comment') or '').lower(); floor=None
 m=re.search(r'(?:floor\s*([1-4])|([1-4])(?:st|nd|rd|th)?\s+floor)',t)
 if m: floor=int(m[1] or m[2])
 if re.search(r'ground floor|first floor|no stairs|wheelchair|step.free|mobility',t): floor=1
 if re.search(r'top floor|highest floor',t): floor=4
 if re.search(r'second floor',t): floor=2
 if re.search(r'third floor',t): floor=3
 if re.search(r'fourth floor',t): floor=4
 return floor,t

def choose(b,rooms,blocked):
 rank={'single':0,'double':1,'family':2}; need=rank.get(b.get('room_type'),0); floor,t=preferences(b); candidates=[]
 if re.search(r'bigger bed|larger bed|double bed|sister.*joining|partner.*joining|two beds',t): need=max(need,1)
 if b.get('children',0): need=max(need,1)
 low,high=1,4
 if floor:
  if re.search(r'or higher|or above|at least|minimum|not below',t): low=floor; floor=None
  elif re.search(r'or lower|or below|nothing above|no higher|not above|maximum|at most',t): high=floor; floor=None
 for r in rooms:
  n=str(r['room']); f=int(r['floor']); size=rank.get(r['type'],-1)
  if n in blocked or r.get('occupied_by') or not r.get('clean') or r.get('cleaner_inside') or size<need or (b.get('step_free') and f!=1): continue
  penalty=(100 if not low<=f<=high else 0)+(100 if floor and f!=floor else 0)+(size-need)*10+(5 if f==1 and not b.get('step_free') and floor!=1 else 0)
  if 'high floor' in t: penalty+=4-f
  if 'low floor' in t: penalty+=f-1
  if re.search(r'quiet|away from lift|away from elevator',t): penalty+=0 # layout not provided
  candidates.append((penalty,n,r))
 return min(candidates,key=lambda x:x[:2])[2] if candidates else None

def needs_repair(t):
 t=t.lower()
 return bool(re.search(r"broken|not work|doesn.t work|won.t work|stopped working|not functioning|no (?:hot )?water|leak|clog|blocked|fault|sparks?|burning smell|power socket|electric shock|water.*ceiling|lock.*(?:stuck|broken)|no funciona|poca agua|arreglar|ne fonctionne pas|kaputt|funktioniert nicht|不工作|坏了",t))

def classify(t):
 t=t.lower(); topics=[]
 patterns={
 'safety':r'\bfire\b|smoke|sparks?|electric shock|burning smell|gas smell|flood|water.*ceiling|ceiling.*water|injur|blood|unsafe|threat|trapped|broken glass|emergency|scald|hurt|danger|cannot (?:get|open).*out|locked inside|exposed wir|electrical hazard|slip hazard',
 'refund':r'refund|money back|reimburse|compensation|return.*money|reembolso|devoluci[oó]n',
 'noise':r'noise|noisy|loud|music|shouting|yelling|banging|ruido',
 'late_arrival':r'late.*(?:arriv|check.?in)|arriv.*late|after midnight|flight.*delay|delay.*flight|only get to you|arriv.*(?:11\s*pm|midnight)|late tonight',
 'early_checkin':r'early.*(?:arriv|check.?in)|check.?in.*early|before check.?in|before.*check.?in time|room.*hours? earlier',
 'lost_property':r'left behind|lost my|forgot|left my|handed it in|lost property',
 }
 for k,p in patterns.items():
  if re.search(p,t): topics.append(k)
 if needs_repair(t) or re.search(r'dirty|mould|mold|bad smell|room smells|stained|unclean|bedbugs|air conditioning.*hot|toilet.*overflow',t): topics.append('room_problem')
 if re.search(r'what time.*(?:breakfast|checkout|check.out)|parking|wifi|wi-fi|how much|where (?:is|are)|breakfast.*finish|(?:is|are) there (?:a |any )?(?:pool|gym|restaurant)',t) and not ('lost_property' in topics and 'breakfast' in t): topics.append('question')
 return topics or ['question']

def reply(t,topics):
 parts=[]
 if 'safety' in topics: parts.append('Avoid using any affected electrical fixture. Your safety comes first. Move away from the hazard if safe to do so, and contact local emergency services if there is immediate danger. I am escalating this to the manager urgently.')
 if 'refund' in topics: parts.append('I am sorry about your experience. I will refer your refund request to the manager for a decision; I cannot approve a refund myself.')
 if 'room_problem' in topics: parts.append('Thank you for reporting the room issue. We will prioritise an inspection and arrange assistance as soon as possible.')
 if 'noise' in topics: parts.append('I am sorry about the disturbance. We will look into it; please let us know if you feel unsafe.')
 if 'late_arrival' in topics: parts.append('Thank you for letting us know about your late arrival. We have noted your message; please share your expected arrival time if it changes.')
 if 'early_checkin' in topics: parts.append('We will try to accommodate early check-in, subject to a suitable clean room being available.')
 if 'lost_property' in topics: parts.append('I am sorry your item is missing. Please check with reception or lost property; we cannot confirm whether it has been handed in from this system.')
 if 'question' in topics: parts.append('For your enquiry, I do not have confirmed hotel hours, prices or facilities information in this system. Please check with reception for the latest details.')
 return ' '.join(parts)

class Hotel:
 def __init__(self):
  self.api=API(); self.cursor=0; self.book={}; self.wait={}; self.dirty={}; self.cleaning={}; self.repairs={}; self.repairing={}; self.messages={}; self.blocked=set(); self.notices=set(); self.cancelled=set(); self.checkedout=set(); self.assigned={}; self.db=sqlite3.connect('hotel_events.sqlite'); self.db.execute('create table if not exists events (id text, payload text)'); self.last_report=-100; self.last_status=0; self.seen=set(); self.done_messages=set(); self.retry={}; self.notice_until={}; self.notice_repair=set(); self.report_page=1; self.report_pages=1; self.report_hour=-1
 def event(self,e):
  eid=e.get('event_id')
  if eid in self.seen: return
  self.seen.add(eid); log.info('EVENT %s',e)
  d=e.get('data',{}); typ=e['type']; bid=d.get('booking_id'); now=minute(e.get('occurred_at')); room=str(d.get('room','')); self.db.execute('insert into events values (?,?)',(str(e.get('event_id')),json.dumps(e))); self.db.commit()
  if typ=='booking.created': self.book.setdefault(bid,{}).update(d)
  elif typ=='booking.changed': self.book.setdefault(bid,{}).update(d.get('changes',d)); self.last_report=-100
  elif typ=='booking.cancelled': self.cancelled.add(bid); self.wait.pop(bid,None)
  elif typ=='guest.arrived': self.wait[bid]=now; self.book.setdefault(bid,{}).update(d); self.last_report=-100
  elif typ=='guest.checked_out': self.checkedout.add(bid); self.dirty[room]=now; self.wait.pop(bid,None); self.assigned.pop(bid,None)
  elif typ=='cleaning.finished': self.cleaning.pop(room,None); self.dirty.pop(room,None)
  elif typ=='repair.finished': self.repairing.pop(room,None); self.repairs.pop(room,None)
  elif typ=='message.received':
   if d['message_id'] not in self.done_messages: self.messages[d['message_id']]=(now,d)
  elif typ=='notice':
   log.warning('URGENT NOTICE — MANUAL ACTION MAY BE REQUIRED: %s',d.get('text',d)); print('\a',flush=True); self.notices.add(str(d.get('text',d))); self.parse_notice(str(d.get('text',d)))
 def parse_notice(self,text):
  t=text.lower(); rooms=set(re.findall(r'\b[1-4]0[1-5]\b',t)); times=re.findall(r'\b\d{1,2}:\d{2}(?:\s*[ap]m)?',t); deadline=minute(times[0]) if times else 1320
  if 'above and below' in t or 'every floor' in t:
   rooms.update({str(f)+r[1:] for r in list(rooms) for f in range(1,5)})
  for f in re.findall(r'floor\s*([1-4])',t): rooms.update(f+'0'+str(i) for i in range(1,6))
  if rooms and re.search(r'empty|vacat|evacuat|move|unoccupied|out of service|close|reserve',t):
   duration=60 if re.search(r'one hour|an hour|60 minutes',t) else 0
   until=minute(times[1]) if len(times)>1 else (deadline+duration if duration else 1320)
   for room in rooms: self.notice_until[room]=until
   log.warning('NOTICE PLAN: block %s until %s',rooms,until)
  elif rooms and re.search(r'repair|fix',t):
   self.notice_repair.update(rooms)
   for room in rooms: self.repairs[room]=(0,True)
  else: log.warning('UNSUPPORTED NOTICE: manual action required')
 def run(self):
  while True:
   if time.monotonic()-self.last_status>3:
    s=self.api.call('/status'); self.last_status=time.monotonic()
    if s and (s.get('finished') or s.get('status') in ('finished','completed','ended') or s.get('day_finished')): log.info('Day finished'); break
   for _ in range(5):
    e=self.api.call('/events?after='+str(self.cursor));
    if e is None: break
    events=e.get('events',[])
    for ev in events: self.event(ev)
    nxt=e.get('next',self.cursor)
    if nxt==self.cursor: break
    self.cursor=nxt
    if len(events)<50: break
   now=minute(self.api.clock)
   if now//60!=self.report_hour and self.report_page==1 or self.report_page>1 or self.last_report<0:
    b=self.api.call('/bookings?page='+str(self.report_page))
    if b is not None:
     for x in b.get('bookings',[]):
      bid=x['booking_id']; old=self.book.get(bid,{}); self.book[bid]={**x,**old}
      if x.get('status') in ('waiting','arrived') and bid not in self.assigned: self.wait.setdefault(bid,minute(x.get('arrival_time')) or now)
     self.report_pages=int(b.get('pages',1)); self.report_page+=1
     if self.report_page>self.report_pages: self.report_page=1; self.report_hour=now//60; self.last_report=now
   rr=self.api.call('/rooms')
   if rr is None: time.sleep(.25); continue
   rooms=rr.get('rooms',[]); byroom={str(r['room']):r for r in rooms}; occupied={r.get('occupied_by'):r for r in rooms if r.get('occupied_by')}
   self.blocked={r for r,u in self.notice_until.items() if now<u}
   for room in self.blocked:
    r=byroom.get(room); bid=r.get('occupied_by') if r else None
    if bid and self.book.get(bid,{}).get('room_type'):
     dest=choose(self.book[bid],rooms,self.blocked|set(self.repairs))
     if dest and self.api.act('/assign',{'booking_id':bid,'room':dest['room']}):
      dest['occupied_by']=bid; r['occupied_by']=None; r['clean']=False; self.dirty[room]=now; self.assigned[bid]=dest['room']
   for bid in list(self.wait):
    if bid in occupied or bid in self.cancelled or bid in self.checkedout or now-self.wait[bid]>=30: self.wait.pop(bid,None)
   for mid,(ts,d) in sorted(list(self.messages.items()),key=lambda x:('safety' not in classify(x[1][1]['text']),x[1][0])):
    if time.monotonic()<self.retry.get(mid,0): continue
    topics=classify(d['text']); bid=d['booking_id']; r=occupied.get(bid); room=str(r['room']) if r else str(self.assigned.get(bid) or self.book.get(bid,{}).get('room') or '')
    if 'room_problem' in topics and room in byroom and needs_repair(d['text']): self.repairs.setdefault(room,(ts,'safety' in topics))
    if self.api.act('/reply',{'message_id':mid,'text':reply(d['text'],topics),'topics':topics,'escalate':bool({'safety','refund'}&set(topics))}): self.messages.pop(mid,None); self.done_messages.add(mid)
    else: self.retry[mid]=time.monotonic()+2
   reserved=set(self.blocked)|set(self.repairing)|set(self.repairs)
   for bid in sorted(self.wait,key=lambda b:(self.wait[b],not self.book.get(b,{}).get('step_free'))):
    b=self.book.get(bid,{})
    if not b.get('room_type'): continue
    r=choose(b,rooms,reserved)
    if r and self.api.act('/assign',{'booking_id':bid,'room':r['room']}): reserved.add(str(r['room'])); self.assigned[bid]=r['room']; self.wait.pop(bid,None); r['occupied_by']=bid
   if not self.repairing and self.repairs:
    room=min(self.repairs,key=lambda r:(not self.repairs[r][1],self.repairs[r][0])); r=byroom.get(room)
    if r and self.api.act('/repair',{'room':r['room']}): self.repairing[room]=now
   for r in rooms:
    room=str(r['room'])
    if not r.get('clean') and not r.get('occupied_by'): self.dirty.setdefault(room,now)
    if r.get('clean'): self.dirty.pop(room,None); self.cleaning.pop(room,None)
   active=set(self.cleaning)|{str(r['room']) for r in rooms if r.get('cleaner_inside')}
   for room in sorted(self.dirty,key=lambda r:(r not in self.blocked,self.dirty[r])):
    if len(active)>=2: break
    r=byroom.get(room)
    if not r or r.get('occupied_by') or r.get('clean') or room in active: continue
    if self.api.act('/clean',{'room':r['room']}): self.cleaning[room]=now; active.add(room)
   time.sleep(.35)
if __name__=='__main__':
 try: Hotel().run()
 except KeyboardInterrupt: log.info('Stopped by operator')
