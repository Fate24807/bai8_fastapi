from sqlalchemy import Column, Integer, String, Text
from database import Base


class Task(Base):
    __tablename__ = "summary_tasks"

    id = Column(Integer, primary_key=True, index=True)
    status = Column(String(20), nullable=False, default="running")  # running / done / failed
    input_text = Column(Text, nullable=False)
    result_text = Column(Text, nullable=True)