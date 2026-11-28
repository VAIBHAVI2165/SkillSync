from sqlalchemy import *
from app.db import Base
now = text("now()")
class User(Base):
    __tablename__="users"
    id=Column(Integer,primary_key=True); email=Column(String(255),nullable=False,unique=True)
    password_hash=Column(String(255),nullable=False); full_name=Column(String(120),nullable=False)
    role=Column(String(12),nullable=False); is_active=Column(Boolean,nullable=False,server_default="true")
    created_at=Column(DateTime,server_default=now)
    __table_args__=(CheckConstraint("role in ('freelancer','client','admin')"),)
class FreelancerProfile(Base):
    __tablename__="freelancer_profiles"
    user_id=Column(Integer,ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    headline=Column(String(160)); bio=Column(Text); hourly_rate=Column(Numeric(10,2))
    __table_args__=(CheckConstraint("hourly_rate is null or hourly_rate>=0"),)
class ClientProfile(Base):
    __tablename__="client_profiles"
    user_id=Column(Integer,ForeignKey("users.id",ondelete="CASCADE"),primary_key=True)
    company=Column(String(160)); about=Column(Text)
class Skill(Base):
    __tablename__="skills"
    id=Column(Integer,primary_key=True); name=Column(String(60),nullable=False,unique=True)
class FreelancerSkill(Base):
    __tablename__="freelancer_skills"
    freelancer_id=Column(Integer,ForeignKey("freelancer_profiles.user_id",ondelete="CASCADE"),primary_key=True)
    skill_id=Column(Integer,ForeignKey("skills.id"),primary_key=True)
class Project(Base):
    __tablename__="projects"
    id=Column(Integer,primary_key=True); client_id=Column(Integer,ForeignKey("users.id"),nullable=False,index=True)
    title=Column(String(200),nullable=False); description=Column(Text,nullable=False)
    category=Column(String(60),nullable=False,index=True); budget=Column(Numeric(12,2),nullable=False)
    deadline=Column(Date); status=Column(String(12),nullable=False,server_default="open",index=True)
    created_at=Column(DateTime,server_default=now)
    __table_args__=(CheckConstraint("budget>0"),CheckConstraint("status in ('open','in_progress','completed','cancelled')"))
class ProjectSkill(Base):
    __tablename__="project_skills"
    project_id=Column(Integer,ForeignKey("projects.id",ondelete="CASCADE"),primary_key=True)
    skill_id=Column(Integer,ForeignKey("skills.id"),primary_key=True)
class Proposal(Base):
    __tablename__="proposals"
    id=Column(Integer,primary_key=True); project_id=Column(Integer,ForeignKey("projects.id",ondelete="CASCADE"),nullable=False,index=True)
    freelancer_id=Column(Integer,ForeignKey("users.id"),nullable=False,index=True)
    cover_letter=Column(Text,nullable=False); bid_amount=Column(Numeric(12,2),nullable=False)
    status=Column(String(10),nullable=False,server_default="pending"); created_at=Column(DateTime,server_default=now)
    __table_args__=(UniqueConstraint("project_id","freelancer_id"),CheckConstraint("bid_amount>0"),
        CheckConstraint("status in ('pending','accepted','rejected','withdrawn')"))
class Contract(Base):
    __tablename__="contracts"
    id=Column(Integer,primary_key=True); proposal_id=Column(Integer,ForeignKey("proposals.id"),nullable=False,unique=True)
    project_id=Column(Integer,ForeignKey("projects.id"),nullable=False,index=True)
    client_id=Column(Integer,ForeignKey("users.id"),nullable=False); freelancer_id=Column(Integer,ForeignKey("users.id"),nullable=False)
    amount=Column(Numeric(12,2),nullable=False); status=Column(String(10),nullable=False,server_default="active")
    started_at=Column(DateTime,server_default=now); completed_at=Column(DateTime)
    __table_args__=(CheckConstraint("amount>0"),CheckConstraint("status in ('active','completed','cancelled')"))
class Milestone(Base):
    __tablename__="milestones"
    id=Column(Integer,primary_key=True); contract_id=Column(Integer,ForeignKey("contracts.id",ondelete="CASCADE"),nullable=False,index=True)
    title=Column(String(160),nullable=False); amount=Column(Numeric(12,2),nullable=False); due_date=Column(Date)
    status=Column(String(10),nullable=False,server_default="pending"); completed_at=Column(DateTime)
    __table_args__=(CheckConstraint("amount>0"),CheckConstraint("status in ('pending','completed')"))
class Payment(Base):
    __tablename__="payments"
    id=Column(Integer,primary_key=True); contract_id=Column(Integer,ForeignKey("contracts.id"),nullable=False,index=True)
    milestone_id=Column(Integer,ForeignKey("milestones.id")); amount=Column(Numeric(12,2),nullable=False)
    method=Column(String(30),nullable=False,server_default="bank_transfer"); paid_at=Column(DateTime,server_default=now)
    __table_args__=(CheckConstraint("amount>0"),)
class Review(Base):
    __tablename__="reviews"
    id=Column(Integer,primary_key=True); contract_id=Column(Integer,ForeignKey("contracts.id"),nullable=False,unique=True)
    freelancer_id=Column(Integer,ForeignKey("users.id"),nullable=False,index=True); client_id=Column(Integer,ForeignKey("users.id"),nullable=False)
    rating=Column(Integer,nullable=False); comment=Column(Text); created_at=Column(DateTime,server_default=now)
    __table_args__=(CheckConstraint("rating between 1 and 5"),)
class AuditLog(Base):
    __tablename__="audit_log"
    id=Column(Integer,primary_key=True); table_name=Column(String(40),nullable=False); row_id=Column(Integer)
    action=Column(String(10),nullable=False); old_data=Column(JSON); new_data=Column(JSON); at=Column(DateTime,server_default=now)
