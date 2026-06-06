"""Prediction scoreboard utilities."""
import hashlib,re
from datetime import datetime,timedelta,timezone
from config.database import Prediction,SessionLocal
PREDICTION_RE=re.compile(r"Prediction:\s*(.+?)(?:\n|$)",re.IGNORECASE)
def _prediction_id(text,deadline): return hashlib.sha256(f"{text}|{deadline.date()}".encode()).hexdigest()[:16]
def extract_predictions(content): return [m.strip(' -*') for m in PREDICTION_RE.findall(content) if len(m.strip())>20]
def save_predictions_from_content(content,default_category='market'):
    texts=extract_predictions(content); deadline=datetime.now(timezone.utc)+timedelta(days=30); added=[]; db=SessionLocal()
    try:
        for text in texts:
            pid=_prediction_id(text,deadline)
            if db.get(Prediction,pid): continue
            db.add(Prediction(id=pid,prediction_text=text,category=default_category,deadline=deadline,confidence=0.6,outcome='pending'))
            added.append(pid)
        db.commit(); return added
    finally: db.close()
def scoreboard_summary():
    db=SessionLocal()
    try:
        ps=db.query(Prediction).all(); res=[p for p in ps if p.outcome!='pending']; cor=[p for p in res if p.outcome=='correct']
        return {'total':len(ps),'pending':len([p for p in ps if p.outcome=='pending']),'resolved':len(res),'accuracy':round(len(cor)/len(res),3) if res else None}
    finally: db.close()
