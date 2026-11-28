import os, datetime as dt
from decimal import Decimal
from typing import Optional, List
import bcrypt, jwt
from fastapi import FastAPI, Depends, HTTPException, Header
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db import get_db
from app import models as m
app = FastAPI(title="SkillSync")
SECRET = os.environ["JWT_SECRET"]

def current(role=None):
    def dep(authorization: str = Header(None), db: Session = Depends(get_db)):
        try: uid = jwt.decode((authorization or "").removeprefix("Bearer "), SECRET, algorithms=["HS256"])["sub"]
        except Exception: raise HTTPException(401, "Invalid or missing token")
        u = db.get(m.User, int(uid))
        if not u or not u.is_active: raise HTTPException(401, "Inactive user")
        if role and u.role != role: raise HTTPException(403, f"{role} role required")
        return u
    return dep
class Reg(BaseModel):
    email: EmailStr; password: str = Field(min_length=8); full_name: str = Field(min_length=1); role: str = Field(pattern="^(freelancer|client)$")
class Login(BaseModel): email: EmailStr; password: str
@app.post("/api/auth/register", status_code=201)
def register(b: Reg, db: Session = Depends(get_db)):
    if db.query(m.User).filter_by(email=b.email.lower()).first(): raise HTTPException(409, "Email already registered")
    u = m.User(email=b.email.lower(), full_name=b.full_name, role=b.role, password_hash=bcrypt.hashpw(b.password.encode(), bcrypt.gensalt()).decode())
    db.add(u); db.flush()
    db.add(m.FreelancerProfile(user_id=u.id) if b.role == "freelancer" else m.ClientProfile(user_id=u.id)); db.commit()
    return {"id": u.id}
@app.post("/api/auth/login")
def login(b: Login, db: Session = Depends(get_db)):
    u = db.query(m.User).filter_by(email=b.email.lower()).first()
    if not u or not bcrypt.checkpw(b.password.encode(), u.password_hash.encode()): raise HTTPException(401, "Invalid credentials")
    tok = jwt.encode({"sub": str(u.id), "exp": dt.datetime.utcnow() + dt.timedelta(hours=12)}, SECRET)
    return {"token": tok, "role": u.role, "name": u.full_name}
def rows(db, sql, **p): return [dict(r._mapping) for r in db.execute(text(sql), p)]
def skill_ids(db, names):
    ids = []
    for n in {x.strip() for x in names if x.strip()}:
        s = db.query(m.Skill).filter_by(name=n).first() or m.Skill(name=n)
        if not s.id: db.add(s); db.flush()
        ids.append(s.id)
    return ids
@app.get("/api/skills")
def skills(db: Session = Depends(get_db)): return rows(db, "select * from skills order by name")
class FProfile(BaseModel): headline: str = ""; bio: str = ""; hourly_rate: Optional[Decimal] = Field(None, ge=0); skills: List[str] = []
@app.put("/api/freelancer/profile")
def put_profile(b: FProfile, u=Depends(current("freelancer")), db: Session = Depends(get_db)):
    p = db.get(m.FreelancerProfile, u.id); p.headline, p.bio, p.hourly_rate = b.headline, b.bio, b.hourly_rate
    db.query(m.FreelancerSkill).filter_by(freelancer_id=u.id).delete()
    for i in skill_ids(db, b.skills): db.add(m.FreelancerSkill(freelancer_id=u.id, skill_id=i))
    db.commit(); return {"ok": True}
@app.get("/api/freelancers/{fid}")
def freelancer(fid: int, u=Depends(current()), db: Session = Depends(get_db)):
    r = rows(db, """select u.id,u.full_name,p.headline,p.bio,p.hourly_rate,coalesce(r.avg_rating,0) avg_rating,coalesce(r.review_count,0) review_count,
      array(select s.name from freelancer_skills fs join skills s on s.id=fs.skill_id where fs.freelancer_id=u.id) skills
      from users u join freelancer_profiles p on p.user_id=u.id left join freelancer_ratings r on r.freelancer_id=u.id where u.id=:i""", i=fid)
    if not r: raise HTTPException(404, "Not found")
    return {**r[0], "reviews": rows(db, "select rating,comment,created_at from reviews where freelancer_id=:i order by created_at desc", i=fid)}
class PIn(BaseModel):
    title: str = Field(min_length=3); description: str = Field(min_length=10); category: str; budget: Decimal = Field(gt=0)
    deadline: Optional[dt.date] = None; skills: List[str] = []
@app.post("/api/projects", status_code=201)
def new_project(b: PIn, u=Depends(current("client")), db: Session = Depends(get_db)):
    p = m.Project(client_id=u.id, **b.model_dump(exclude={"skills"})); db.add(p); db.flush()
    for i in skill_ids(db, b.skills): db.add(m.ProjectSkill(project_id=p.id, skill_id=i))
    db.commit(); return {"id": p.id}
@app.get("/api/projects")
def list_projects(q: str = "", category: str = "", min_budget: float = 0, max_budget: float = 1e12, mine: bool = False,
                  u=Depends(current()), db: Session = Depends(get_db)):
    return rows(db, """select p.*, array(select s.name from project_skills ps join skills s on s.id=ps.skill_id where ps.project_id=p.id) skills,
      case when :role='freelancer' then match_score(:uid,p.id) end match_pct
      from projects p where (:q='' or p.title ilike '%'||:q||'%' or exists(select 1 from project_skills ps join skills s on s.id=ps.skill_id where ps.project_id=p.id and s.name ilike '%'||:q||'%'))
      and (:c='' or p.category=:c) and p.budget between :lo and :hi
      and ((:mine and p.client_id=:uid) or (not :mine and p.status='open')) order by p.created_at desc""",
      q=q, c=category, lo=min_budget, hi=max_budget, mine=mine, uid=u.id, role=u.role)
@app.get("/api/projects/{pid}/matches")
def matches(pid: int, u=Depends(current("client")), db: Session = Depends(get_db)):
    if not db.query(m.Project).filter_by(id=pid, client_id=u.id).first(): raise HTTPException(404, "Project not found")
    return rows(db, """select u.id,u.full_name,fp.headline,match_score(u.id,:p) match_pct,
      array(select s.name from project_skills ps join skills s on s.id=ps.skill_id join freelancer_skills fs on fs.skill_id=s.id and fs.freelancer_id=u.id where ps.project_id=:p) matched_skills
      from users u join freelancer_profiles fp on fp.user_id=u.id where u.is_active order by match_pct desc, u.id limit 10""", p=pid)
class PropIn(BaseModel): cover_letter: str = Field(min_length=10); bid_amount: Decimal = Field(gt=0)
@app.post("/api/projects/{pid}/proposals", status_code=201)
def propose(pid: int, b: PropIn, u=Depends(current("freelancer")), db: Session = Depends(get_db)):
    pr = db.get(m.Project, pid)
    if not pr or pr.status != "open": raise HTTPException(400, "Project is not open")
    if db.query(m.Proposal).filter_by(project_id=pid, freelancer_id=u.id).first(): raise HTTPException(409, "Already applied")
    p = m.Proposal(project_id=pid, freelancer_id=u.id, **b.model_dump()); db.add(p); db.commit(); return {"id": p.id}
@app.get("/api/proposals")
def proposals(project_id: Optional[int] = None, u=Depends(current()), db: Session = Depends(get_db)):
    return rows(db, """select pp.*, pr.title project_title, f.full_name freelancer_name, match_score(pp.freelancer_id,pp.project_id) match_pct
      from proposals pp join projects pr on pr.id=pp.project_id join users f on f.id=pp.freelancer_id
      where (:r='admin' or (:r='freelancer' and pp.freelancer_id=:u) or (:r='client' and pr.client_id=:u)) and (cast(:pid as int) is null or pp.project_id=cast(:pid as int)) order by pp.id desc""",
      r=u.role, u=u.id, pid=project_id)
@app.post("/api/proposals/{id}/{action}")
def decide(id: int, action: str, u=Depends(current("client")), db: Session = Depends(get_db)):
    if action not in ("accept", "reject"): raise HTTPException(404, "Unknown action")
    pp = db.get(m.Proposal, id); pr = pp and db.get(m.Project, pp.project_id)
    if not pp or pr.client_id != u.id: raise HTTPException(404, "Proposal not found")
    if pp.status != "pending": raise HTTPException(400, f"Proposal already {pp.status}")
    if action == "reject": pp.status = "rejected"; db.commit(); return {"status": "rejected"}
    if pr.status != "open": raise HTTPException(400, "Project not open")
    pp.status = "accepted"   # contract + project status change + other-proposal rejection are one transaction
    db.query(m.Proposal).filter(m.Proposal.project_id == pr.id, m.Proposal.id != pp.id, m.Proposal.status == "pending").update({"status": "rejected"})
    c = m.Contract(proposal_id=pp.id, project_id=pr.id, client_id=u.id, freelancer_id=pp.freelancer_id, amount=pp.bid_amount); db.add(c); db.commit()
    return {"status": "accepted", "contract_id": c.id}
@app.get("/api/contracts")
def contracts(u=Depends(current()), db: Session = Depends(get_db)):
    return rows(db, """select c.*, p.title project_title, coalesce((select sum(amount) from payments where contract_id=c.id),0) paid,
      (select json_agg(ms order by ms.id) from milestones ms where ms.contract_id=c.id) milestones
      from contracts c join projects p on p.id=c.project_id where :r='admin' or c.client_id=:u or c.freelancer_id=:u order by c.id desc""", r=u.role, u=u.id)
def own_contract(db, cid, u):
    c = db.get(m.Contract, cid)
    if not c or c.client_id != u.id: raise HTTPException(404, "Contract not found")
    return c
class MsIn(BaseModel): title: str = Field(min_length=2); amount: Decimal = Field(gt=0); due_date: Optional[dt.date] = None
@app.post("/api/contracts/{cid}/milestones", status_code=201)
def add_ms(cid: int, b: MsIn, u=Depends(current("client")), db: Session = Depends(get_db)):
    c = own_contract(db, cid, u)
    total = db.execute(text("select coalesce(sum(amount),0) from milestones where contract_id=:c"), {"c": cid}).scalar()
    if total + b.amount > c.amount: raise HTTPException(400, "Milestones exceed contract amount")
    ms = m.Milestone(contract_id=cid, **b.model_dump()); db.add(ms); db.commit(); return {"id": ms.id}
@app.post("/api/milestones/{id}/complete")
def complete_ms(id: int, u=Depends(current("client")), db: Session = Depends(get_db)):
    ms = db.get(m.Milestone, id); c = ms and own_contract(db, ms.contract_id, u)
    if not ms: raise HTTPException(404, "Not found")
    ms.status, ms.completed_at = "completed", dt.datetime.utcnow(); db.commit(); return {"ok": True}
class PayIn(BaseModel): amount: Decimal = Field(gt=0); milestone_id: Optional[int] = None; method: str = "bank_transfer"
@app.post("/api/contracts/{cid}/payments", status_code=201)
def pay(cid: int, b: PayIn, u=Depends(current("client")), db: Session = Depends(get_db)):
    c = own_contract(db, cid, u)
    paid = db.execute(text("select coalesce(sum(amount),0) from payments where contract_id=:c"), {"c": cid}).scalar()
    if paid + b.amount > c.amount: raise HTTPException(400, "Payments exceed contract amount")
    p = m.Payment(contract_id=cid, **b.model_dump()); db.add(p); db.commit(); return {"id": p.id}
@app.get("/api/payments")
def payments(u=Depends(current()), db: Session = Depends(get_db)):
    return rows(db, """select pay.*, p.title project_title from payments pay join contracts c on c.id=pay.contract_id join projects p on p.id=c.project_id
      where :r='admin' or c.client_id=:u or c.freelancer_id=:u order by pay.paid_at desc""", r=u.role, u=u.id)
@app.post("/api/contracts/{cid}/complete")
def finish(cid: int, u=Depends(current("client")), db: Session = Depends(get_db)):
    c = own_contract(db, cid, u); c.status, c.completed_at = "completed", dt.datetime.utcnow()
    db.get(m.Project, c.project_id).status = "completed"; db.commit(); return {"ok": True}
class RevIn(BaseModel): rating: int = Field(ge=1, le=5); comment: str = ""
@app.post("/api/contracts/{cid}/review", status_code=201)
def review(cid: int, b: RevIn, u=Depends(current("client")), db: Session = Depends(get_db)):
    c = own_contract(db, cid, u)
    if c.status != "completed": raise HTTPException(400, "Complete the contract before reviewing")
    if db.query(m.Review).filter_by(contract_id=cid).first(): raise HTTPException(409, "Already reviewed")
    db.add(m.Review(contract_id=cid, freelancer_id=c.freelancer_id, client_id=u.id, **b.model_dump())); db.commit(); return {"ok": True}
@app.get("/api/admin/stats")
def stats(u=Depends(current("admin")), db: Session = Depends(get_db)):
    return rows(db, """select (select count(*) from users) users,(select count(*) from projects) projects,(select count(*) from proposals) proposals,
      (select count(*) from contracts) contracts,(select coalesce(sum(amount),0) from payments) total_paid""")[0]
@app.get("/api/admin/users")
def users(u=Depends(current("admin")), db: Session = Depends(get_db)): return rows(db, "select id,email,full_name,role,is_active,created_at from users order by id")
@app.post("/api/admin/users/{id}/toggle")
def toggle(id: int, u=Depends(current("admin")), db: Session = Depends(get_db)):
    t = db.get(m.User, id)
    if not t or t.id == u.id: raise HTTPException(400, "Cannot modify this user")
    t.is_active = not t.is_active; db.commit(); return {"is_active": t.is_active}
@app.get("/api/admin/audit")
def audit(u=Depends(current("admin")), db: Session = Depends(get_db)): return rows(db, "select id,table_name,row_id,action,at from audit_log order by id desc limit 100")

@app.get("/api/public/projects")
def public_projects(db: Session = Depends(get_db)):
    return rows(db, """select p.id,p.title,p.category,p.budget,array(select s.name from project_skills ps join skills s on s.id=ps.skill_id where ps.project_id=p.id) skills
      from projects p where status='open' order by created_at desc limit 6""")
@app.get("/api/me")
def me(u=Depends(current())): return {"id": u.id, "name": u.full_name, "role": u.role, "email": u.email}
@app.get("/api/admin/projects")
def admin_projects(u=Depends(current("admin")), db: Session = Depends(get_db)):
    return rows(db, "select p.id,p.title,p.category,p.budget,p.status,u.full_name client from projects p join users u on u.id=p.client_id order by p.id desc")
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "frontend"), html=True), name="ui")
