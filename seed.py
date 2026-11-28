"""Idempotent demo data. Run: python seed.py"""
import bcrypt
from app.db import SessionLocal
from app import models as m
db = SessionLocal()
if db.query(m.User).count():
    print("Already seeded"); raise SystemExit
h = lambda p: bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
SK = {n: m.Skill(name=n) for n in ["Python","FastAPI","PostgreSQL","React","JavaScript","UI Design","Figma","SEO","Copywriting","Docker","Node.js","Data Analysis"]}
db.add_all(SK.values()); db.flush()
def user(email, name, role, pw="Password123!"):
    u = m.User(email=email, full_name=name, role=role, password_hash=h(pw)); db.add(u); db.flush(); return u
user("admin@skillsync.io", "Platform Admin", "admin", "Admin#12345")
clients = [user("client1@skillsync.io", "Acme Corp", "client"), user("client2@skillsync.io", "Nova Studio", "client")]
for c in clients: db.add(m.ClientProfile(user_id=c.id, company=c.full_name))
F = [("Asha Rao","Backend Engineer",65,["Python","FastAPI","PostgreSQL","Docker"]),("Liam Chen","Full-stack Developer",70,["JavaScript","React","Node.js","PostgreSQL"]),
     ("Sofia Alvarez","Product Designer",55,["UI Design","Figma"]),("Omar Haddad","Growth Marketer",45,["SEO","Copywriting","Data Analysis"])]
fl = []
for i, (n, hl, r, sk) in enumerate(F):
    u = user(f"freelancer{i+1}@skillsync.io", n, "freelancer"); fl.append(u)
    db.add(m.FreelancerProfile(user_id=u.id, headline=hl, bio=f"{n} - {hl} with 5+ years of experience.", hourly_rate=r)); db.flush()
    for s in sk: db.add(m.FreelancerSkill(freelancer_id=u.id, skill_id=SK[s].id))
P = [(0,"REST API for logistics platform","Design and build a FastAPI + PostgreSQL service for shipment tracking.","Web Development",3000,["Python","FastAPI","PostgreSQL"]),
     (0,"Admin dashboard in React","Build a responsive analytics dashboard consuming our API.","Web Development",2200,["React","JavaScript"]),
     (1,"Mobile app UI redesign","Redesign onboarding and checkout screens with a Figma prototype.","Design",1500,["UI Design","Figma"]),
     (1,"SEO content strategy","Keyword research and 10 optimized articles for our blog.","Marketing",900,["SEO","Copywriting"])]
for ci, t, d, cat, b, sk in P:
    p = m.Project(client_id=clients[ci].id, title=t, description=d, category=cat, budget=b); db.add(p); db.flush()
    for s in sk: db.add(m.ProjectSkill(project_id=p.id, skill_id=SK[s].id))
db.commit()
# one completed contract with payment and review so reviews/payments are populated
pr = db.query(m.Project).filter_by(title="SEO content strategy").one()
pp = m.Proposal(project_id=pr.id, freelancer_id=fl[3].id, cover_letter="I have run SEO programs for 8 SaaS companies.", bid_amount=850, status="accepted"); db.add(pp); db.flush()
c = m.Contract(proposal_id=pp.id, project_id=pr.id, client_id=clients[1].id, freelancer_id=fl[3].id, amount=850); db.add(c); db.flush()
ms = m.Milestone(contract_id=c.id, title="Keyword research", amount=850, status="completed"); db.add(ms); db.flush()
db.add(m.Payment(contract_id=c.id, milestone_id=ms.id, amount=850)); c.status = "completed"; pr.status = "completed"; db.flush()
db.add(m.Review(contract_id=c.id, freelancer_id=fl[3].id, client_id=clients[1].id, rating=5, comment="Excellent, on time and data-driven.")); db.commit()
print("Seeded. Admin: admin@skillsync.io / Admin#12345 | clients: client1@skillsync.io | freelancers: freelancer1@skillsync.io | password: Password123!")
