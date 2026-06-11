from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from models import db, User, Material, SavedMaterial
from datetime import datetime
from sqlalchemy import func, distinct
from werkzeug.utils import secure_filename
import os
import time

app = Flask(__name__)

app.config['SECRET_KEY'] = 'supersecretkey2024'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edushare.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.config['UPLOAD_FOLDER'] = 'uploads'

app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt', 'jpg', 'jpeg', 'png'}

#функция для проверки файла
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

#привязка бд к приложению
db.init_app(app)
with app.app_context():
    db.create_all()
    print("база данных готова!")


#главная страница
@app.route('/')
def index():
    total_users = User.query.count()
    total_materials = Material.query.filter_by(is_approved=True).count()
    unique_courses = db.session.query(func.count(distinct(Material.course_number))).scalar() or 0
    unique_subjects = db.session.query(func.count(distinct(Material.subject))).scalar() or 0
    recent_materials = Material.query.filter_by(is_approved=True) \
        .order_by(Material.created_at.desc()) \
        .limit(6).all()


    return render_template('index.html',
                           total_users=total_users,
                           total_materials=total_materials,
                           unique_courses=unique_courses,
                           unique_subjects=unique_subjects,
                           recent_materials=recent_materials)

# регистрация
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # забираю данные из формы
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        full_name = request.form.get('full_name')
        university = request.form.get('university', 'МФТИ')
        course = request.form.get('course', 1, type=int)

        # проверка, есть ли уже такой пользователь
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким именем уже существует!', 'error')
            return render_template('register.html')

        # проверка, не занята ли почта
        if User.query.filter_by(email=email).first():
            flash('Пользователь с таким email уже существует!', 'error')
            return render_template('register.html')

        # проверка, одинаковые ли пароли
        if password != confirm_password:
            flash('Пароли не совпадают!', 'error')
            return render_template('register.html')

        # проверка, длина пароли
        if len(password) < 6:
            flash('Пароль должен содержать минимум 6 символов!', 'error')
            return render_template('register.html')

        # новый пользователь
        user = User(
            username=username,
            email=email,
            password=password,
            full_name=full_name,
            university=university,
            course=course
        )

        # сохранение в базу данных
        db.session.add(user)
        db.session.commit()

        flash('Регистрация успешна! Теперь вы можете войти.', 'success')
        return redirect(url_for('login'))

    # если просто открыли страницу, то показываем пустую форму
    return render_template('register.html')


# вход в аккаунт
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # получаем данные из формы
        username = request.form.get('username')
        password = request.form.get('password')

        # ищем пользователя в базе
        user = User.query.filter_by(username=username).first()

        # проверка пароля
        if user and user.password == password:
            # запоминаем пользователя
            session['user_id'] = user.id
            session['username'] = user.username
            flash(f'Добро пожаловать, {user.username}!', 'success')
            # если всё совпало, переходим в личный кабинет
            return redirect(url_for('dashboard'))
        else:
            flash('Неверное имя пользователя или пароль!', 'error')

    # показываем форму входа
    return render_template('login.html')


# кабинет
@app.route('/dashboard')
def dashboard():
    # проверяем, зашел ли пользователь в систему
    if 'user_id' not in session:
        flash('Пожалуйста, войдите в систему', 'info')
        return redirect(url_for('login'))

    # достаем данные текущего пользователя из базы
    user = User.query.get(session['user_id'])
    # сколько материалов загрузил этот пользователь
    my_materials_count = Material.query.filter_by(user_id=user.id).count()
    # сколько материалов он сохранил в избранное
    saved_count = SavedMaterial.query.filter_by(user_id=user.id).count()
    # считаем общее число скачиваний всех его материалов
    total_downloads = db.session.query(db.func.sum(Material.downloads_count)) \
                          .filter_by(user_id=user.id).scalar() or 0

    # собираем статистику в словарь, чтобы удобнее передать в шаблон
    stats = {
        'my_materials': my_materials_count,
        'saved': saved_count,
        'downloads': total_downloads
    }

    recent_materials = Material.query.filter_by(user_id=user.id) \
        .order_by(Material.created_at.desc()) \
        .limit(5).all()

    return render_template('dashboard.html',
                           username=user.username,
                           stats=stats,
                           recent_materials=recent_materials)

# профиль
@app.route('/profile')
def profile():
    # если пользователь не зарегался, то отправляем на страницу входа
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # данные текущего пользователя из базы по id из сессии
    user = User.query.get(session['user_id'])

    # все одобренные материалы этого пользователя сортируем по дате
    user_materials = Material.query.filter_by(user_id=user.id, is_approved=True) \
        .order_by(Material.created_at.desc()).all()

    # открываем страницу профиля и передаем туда данные пользователя и список его материалов
    return render_template('profile.html', user=user, materials=user_materials)


# выход
@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))



# материалы
@app.route('/materials')
def materials_list():
    # получаем параметры из адресной строки (то что после ? в url)
    subject = request.args.get('subject')
    course = request.args.get('course', type=int)  # type=int чтобы число а не строка было
    material_type = request.args.get('type')
    search = request.args.get('search')

    # начинаем запрос к бд, берем только одобренные материалы
    query = Material.query.filter_by(is_approved=True)

    # если пользователь выбрал предмет, то фильтруем по нему
    if subject:
        query = query.filter_by(subject=subject)
    # если выбрал курс, то фильтруем
    if course:
        query = query.filter_by(course_number=course)
    # если выбрал тип материала, то фильтруем
    if material_type:
        query = query.filter_by(material_type=material_type)
    # если что-то ищет, ищем в названии или в описании
    if search:
        query = query.filter(
            db.or_(
                Material.title.contains(search),
                Material.description.contains(search)
            )
        )

    # сортируем от новых к старым и выполняем запрос
    materials = query.order_by(Material.created_at.desc()).all()

    # получаем список всех предметов которые есть в материалах (без повторений) нужно для выпадающего списка в фильтре
    subjects = db.session.query(Material.subject).distinct().all()
    # превращаем список кортежей в список строк, убираем пустые значения
    subjects = [s[0] for s in subjects if s[0]]

    # открываем страницу и передаем туда материалы и список предметов
    return render_template('materials.html', materials=materials, subjects=subjects)


# Загрузка
@app.route('/upload', methods=['GET', 'POST'])
def upload_material():
    # проверяем, зашел ли пользователь в аккаунт
    if 'user_id' not in session:
        flash('Пожалуйста, войдите в систему', 'warning')
        return redirect(url_for('login'))

    # если пользователь отправил форму (нажал кнопку загрузить)
    if request.method == 'POST':
        # достаем данные из формы
        title = request.form.get('title')
        description = request.form.get('description')
        subject = request.form.get('subject')
        course_number = request.form.get('course_number', type=int)  # type=int чтобы число было
        material_type = request.form.get('material_type')

        # проверяем, прикрепил ли пользователь файл
        if 'file' not in request.files:
            flash('Пожалуйста, выберите файл', 'error')
            return render_template('upload_material.html')

        file = request.files['file']

        # проверяем, что файл не пустой (пользователь выбрал файл)
        if file.filename == '':
            flash('Пожалуйста, выберите файл', 'error')
            return render_template('upload_material.html')

        # проверяем разрешен ли такой тип файла (pdf, doc и тд)
        if not allowed_file(file.filename):
            flash('Недопустимый тип файла. Разрешены: PDF, DOC, DOCX, TXT, JPG, PNG', 'error')
            return render_template('upload_material.html')

        # очищаем имя файла от опасных символов
        filename = secure_filename(file.filename)
        # добавляем время к имени, чтобы файлы не перезаписывались
        unique_filename = f"{int(time.time())}_{filename}"
        # собираем полный путь куда сохранять
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        # сохраняем файл на сервер
        file.save(file_path)

        # узнаем размер файла в байтах
        file_size = os.path.getsize(file_path)

        # создаем запись о материале в базе данных
        material = Material(
            title=title,
            description=description,
            subject=subject,
            course_number=course_number,
            material_type=material_type,
            file_path=unique_filename,  # путь к файлу на сервере
            file_name=filename,         # оригинальное имя файла
            file_size=file_size,        # размер файла
            user_id=session['user_id'], # кто загрузил
            is_approved=True            # сразу одобряем (в учебном проекте)
        )

        # сохраняем в базу данных
        db.session.add(material)
        db.session.commit()

        # сообщаем пользователю что всё получилось
        flash(f'Материал "{title}" успешно загружен!', 'success')
        # отправляем в личный кабинет
        return redirect(url_for('dashboard'))

    # если пользователь просто открыл страницу (не отправлял форму) - показываем пустую форму
    return render_template('upload_material.html')



# материал по айди
@app.route('/material/<int:material_id>')
def material_detail(material_id):
    # ищем материал в базе по номеру, если нет - сразу 404
    material = Material.query.get_or_404(material_id)

    # если материал еще не одобрен и текущий пользователь - не автор, то показываем ошибку (чужой не может смотреть неодобренные материалы)
    if not material.is_approved and material.user_id != session.get('user_id'):
        flash('Материал еще не прошел модерацию', 'warning')
        return redirect(url_for('materials_list'))

    # увеличиваем счетчик просмотров
    material.views_count += 1
    db.session.commit()

    # проверяем, сохранял ли пользователь этот материал в избранное
    is_saved = False
    if 'user_id' in session:  # если пользователь залогинен
        saved = SavedMaterial.query.filter_by(
            user_id=session['user_id'],
            material_id=material.id
        ).first()
        # если запись найдена, значит материал уже в сохраненных
        is_saved = saved is not None

    # открываем страницу и передаем туда материал и флаг is_saved
    return render_template('material_detail.html', material=material, is_saved=is_saved)


@app.route('/my-materials')
def my_materials():
    # проверяем, зашел ли пользователь в аккаунт
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # берем из базы все материалы, которые загрузил этот пользователь и сортируем по дате: новые сверху, старые снизу
    materials = Material.query.filter_by(user_id=session['user_id']) \
        .order_by(Material.created_at.desc()).all()

    # показываем страницу и передаем туда список материалов
    return render_template('my_materials.html', materials=materials)


# сохранение материала в избранное (или удаление из избранного)
@app.route('/save_material/<int:material_id>', methods=['POST'])
def save_material(material_id):
    # проверяем, залогинен ли пользователь
    if 'user_id' not in session:
        return {'error': 'Не авторизован'}, 401

    # ищем, есть ли уже запись о том, что этот пользователь сохранил этот материал
    saved = SavedMaterial.query.filter_by(
        user_id=session['user_id'],
        material_id=material_id
    ).first()

    # если запись уже существует - удаляем (отменяем сохранение)
    if saved:
        db.session.delete(saved)
        db.session.commit()
        return {'saved': False, 'message': 'Материал удален из сохраненных'}
    # если записи нет - создаём новую (сохраняем материал)
    else:
        new_saved = SavedMaterial(
            user_id=session['user_id'],
            material_id=material_id
        )
        db.session.add(new_saved)
        db.session.commit()
        return {'saved': True, 'message': 'Материал сохранен'}



# удаление материала
@app.route('/delete_material/<int:material_id>', methods=['POST'])
def delete_material(material_id):
    # проверяем, залогинен ли пользователь
    if 'user_id' not in session:
        return {'success': False, 'error': 'Не авторизован'}, 401

    # ищем материал в базе, если нет - 404
    material = Material.query.get_or_404(material_id)

    # проверяем права: автор или админ могут удалять, остальные нет
    if material.user_id != session['user_id'] and session.get('role') != 'admin':
        return {'success': False, 'error': 'Нет прав для удаления'}, 403

    # если у материала есть файл - удаляем его с диска
    if material.file_path:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], material.file_path)
        if os.path.exists(file_path):
            os.remove(file_path)

    # удаляем запись из базы данных
    db.session.delete(material)
    db.session.commit()

    # возвращаем успех (javascript обработает)
    return {'success': True}


# скачивание файла материала
@app.route('/download/<int:material_id>')
def download_file(material_id):
    # находим материал в базе по id, если нет - 404
    material = Material.query.get_or_404(material_id)

    # проверяем, есть ли у материала файл (вдруг запись есть, а файла нет)
    if not material.file_path:
        flash('Файл не найден', 'error')
        return redirect(url_for('material_detail', material_id=material_id))

    # увеличиваем счетчик скачиваний на 1
    material.downloads_count += 1
    db.session.commit()  # сохраняем изменения в базе

    # отправляем файл пользователю
    return send_from_directory(
        app.config['UPLOAD_FOLDER'],  # из какой папки брать файл (uploads/)
        material.file_path,           # имя файла на сервере
        as_attachment=True,           # скачать, а не открывать в браузере
        download_name=material.file_name  # под каким именем сохранить у пользователя
    )


# обрабатываем ошибку 404 (страница не найдена)
@app.errorhandler(404)
def not_found(error):
    # показываем свою красивую страницу вместо стандартной ошибки возвращаем её вместе с кодом 404 (чтобы браузер знал что страницы нет)
    return render_template('404.html'), 404


# запуск приложения (эта часть выполняется только если файл запущен напрямую, а не импортирован)
if __name__ == '__main__':
    app.run(debug=True)  # debug=True - при изменении кода сервер перезагружается сам