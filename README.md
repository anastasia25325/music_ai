# Music MIDI Generator

Веб-приложение для генерации музыкальных треков в формате MIDI и аудио WAV на основе текстового описания. Проект объединяет FastAPI, OpenAI, MIDI-обработку и рендеринг звука через FluidSynth.

## Что умеет приложение

- регистрация и авторизация пользователей;
- генерация музыкальной структуры по текстовому промпту;
- создание MIDI-файлов и преобразование их в WAV;
- просмотр, обновление и удаление созданных треков;
- веб-интерфейс для работы с генерацией и скачиванием файлов.

## Технологии

- Python 3.10+
- FastAPI
- SQLModel / SQLAlchemy
- PostgreSQL
- OpenAI API
- Mido
- FluidSynth
- HTML, CSS, JavaScript

## Требования

Перед запуском убедитесь, что у вас установлены:

- Python
- PostgreSQL
- FluidSynth
- SoundFont-файл, например MuseScore_General.sf3

## Установка

1. Клонируйте репозиторий:

```bash
git clone <repo-url>
cd music_midi_app
```

2. Создайте и активируйте виртуальное окружение:

На Windows:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

3. Установите зависимости:

```bash
pip install -r requirements.txt
```

4. Создайте файл `.env` в корне проекта и укажите необходимые переменные:

```env
OPENAI_API_KEY=your_openai_api_key
DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/music_generator_db
FLUIDSYNTH_PATH=D:\path\to\fluidsynth.exe
SOUNDFONT_PATH=D:\path\to\soundfont.sf3
```

5. Убедитесь, что база данных PostgreSQL уже создана и доступна.

## Запуск приложения

Запустите сервер:

```bash
uvicorn app.main:app --reload
```

После запуска откройте в браузере:

```text
http://127.0.0.1:8000
```

## Структура проекта

```text
app/
  main.py              # FastAPI приложение
  audio_service.py     # рендер MIDI в WAV через FluidSynth
  midi_service.py      # генерация MIDI из музыкальной структуры
  openai_service.py    # работа с OpenAI
  arranger_service.py  # аранжировка структуры
  models.py            # модели данных
  schemas.py           # Pydantic-схемы
  crud.py              # CRUD-операции
  auth.py              # авторизация и токены
  static/              # фронтенд (HTML/CSS/JS)

generated_midis/       # сгенерированные MIDI-файлы
generated_audio/       # сгенерированные WAV-файлы
soundfonts/            # SoundFont-файлы
```

## Тестирование рендера

Для проверки работы аудио-рендера можно запустить:

```bash
python test_render.py
```

## Примечания

- Сгенерированные медиафайлы сохраняются в папках `generated_midis` и `generated_audio`.
- Для корректной работы аудио-рендера необходимо, чтобы пути в `.env` указывали на существующие файлы.
- Если у вас возникнут проблемы с подключением к базе данных или FluidSynth, проверьте значения переменных окружения.
