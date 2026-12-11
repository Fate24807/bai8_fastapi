import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Nạp biến cấu hình từ file .env
load_dotenv()

# Bắt buộc đọc chuỗi kết nối PostgreSQL từ .env
DATABASE_URL = os.environ["DATABASE_URL"]

# Khởi tạo engine và SessionLocal quản lý kết nối PostgreSQL
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Lớp cơ sở để các ORM Model kế thừa
Base = declarative_base()


# Dependency cấp phát phiên kết nối DB cho mỗi request
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()