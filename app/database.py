import os
from dotenv import load_dotenv
from sqlmodel import SQLModel, Session, create_engine
# Загружаем переменные окружения из .env файла
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL не найден в .env")
# Создаем движок базы данных
engine = create_engine(DATABASE_URL, echo=True)

# Функция для создания таблиц в базе данных
def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

# Функция для получения сессии базы данных
def get_session():
    with Session(engine) as session:
        yield session