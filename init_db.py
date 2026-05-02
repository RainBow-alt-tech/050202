from sqlalchemy import create_engine, text
from app.config import settings
from app.database import Base, engine
from app.models import User, UserRole
from app.auth import get_password_hash
import time


def wait_for_database():
    max_retries = 30
    retry_delay = 2
    
    for i in range(max_retries):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                print("数据库连接成功！")
                return
        except Exception as e:
            print(f"等待数据库连接... ({i+1}/{max_retries})")
            time.sleep(retry_delay)
    
    raise Exception("无法连接到数据库")


def init_database():
    print("正在创建数据库表...")
    Base.metadata.create_all(bind=engine)
    print("数据库表创建完成！")


def create_admin_user():
    from sqlalchemy.orm import sessionmaker
    
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        existing_admin = db.query(User).filter(User.role == UserRole.ADMIN).first()
        
        if not existing_admin:
            admin_user = User(
                username="admin",
                email="admin@example.com",
                hashed_password=get_password_hash("admin123"),
                role=UserRole.ADMIN,
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            print("管理员账户创建成功！")
            print("用户名: admin")
            print("密码: admin123")
            print("请在登录后立即修改密码！")
        else:
            print("管理员账户已存在")
    except Exception as e:
        print(f"创建管理员账户失败: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    wait_for_database()
    init_database()
    create_admin_user()
    print("初始化完成！")
