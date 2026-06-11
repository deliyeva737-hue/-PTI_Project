# файл models.py описывает структуру базы данных

from flask_sqlalchemy import SQLAlchemy  # библиотека для работы с БД
from datetime import datetime  # для работы с датой и временем

# создаем объект БД, через него будем взаимодействовать с таблицами
db = SQLAlchemy()

# таблица "пользователи"
class User(db.Model):
    __tablename__ = 'users'  # имя таблицы в базе

    id = db.Column(db.Integer, primary_key=True)  # уникальный номер пользователя
    username = db.Column(db.String(80), unique=True, nullable=False)  # логин
    email = db.Column(db.String(120), unique=True, nullable=False)  # почта
    password = db.Column(db.String(200), nullable=False)  # пароль

    full_name = db.Column(db.String(100))  # полное имя (необязательно)
    university = db.Column(db.String(100), default='МФТИ')  # вуз (по умолчанию МФТИ)
    course = db.Column(db.Integer)  # курс (необязательно)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # дата регистрации

    # связь с материалами: у одного пользователя может быть много материалов
    materials = db.relationship('Material', backref='author', lazy=True)


# таблица "материалы"
class Material(db.Model):
    __tablename__ = 'materials'

    id = db.Column(db.Integer, primary_key=True)  # уникальный номер материала
    title = db.Column(db.String(200), nullable=False)  # название
    description = db.Column(db.Text)  # описание (длинный текст)
    subject = db.Column(db.String(100), nullable=False)  # предмет
    course_number = db.Column(db.Integer, nullable=False)  # для какого курса
    material_type = db.Column(db.String(50), nullable=False)  # тип (конспект/шпаргалка и тд)

    file_path = db.Column(db.String(500))  # путь к файлу на сервере
    file_name = db.Column(db.String(200))  # оригинальное имя файла
    file_size = db.Column(db.Integer)  # размер файла в байтах

    downloads_count = db.Column(db.Integer, default=0)  # сколько раз скачали
    views_count = db.Column(db.Integer, default=0)  # сколько раз посмотрели

    # кто загрузил (связь с таблицей users)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # дата загрузки
    is_approved = db.Column(db.Boolean, default=False)  # одобрен ли материал


# таблица "сохраненные материалы" (связь пользователей и материалов)
class SavedMaterial(db.Model):
    __tablename__ = 'saved_materials'

    id = db.Column(db.Integer, primary_key=True)  # уникальный номер записи
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # кто сохранил
    material_id = db.Column(db.Integer, db.ForeignKey('materials.id'), nullable=False)  # что сохранил
    saved_at = db.Column(db.DateTime, default=datetime.utcnow)  # когда сохранил

    # запрещаем сохранять один и тот же материал дважды
    __table_args__ = (
        db.UniqueConstraint('user_id', 'material_id', name='unique_user_material'),
    )