# # /client_api/main.py

# from pyrogram import Client

# api_id = 30705000
# api_hash = '7e3346b327a0ac960a5300abd902f2e6'

# # Создаём программный клиент, передаём в него
# # имя сессии и данные для аутентификации в Client API
# app = Client('my_account', api_id, api_hash)

# app.start()
# # Отправляем сообщение
# # Первый параметр — это id чата (тип int) или имя получателя (тип str).
# # Зарезервированное слово 'me' означает собственный аккаунт отправителя.
# app.send_message('me', 'Привет, это я!')
# app.stop()

# kittybot/kittybot.py
# kittybot/kittybot.py
import logging
import os
import requests
import sys
from typing import Optional

from dotenv import load_dotenv
from telebot import TeleBot, types


class ConfigError(Exception):
    """Пользовательское исключение для ошибок конфигурации"""
    pass


def require(varname: str) -> str:
    """Возвращает значение переменной окружения или бросает ConfigError"""
    value = os.getenv(varname)
    if not value:
        raise ConfigError(f"Переменная окружения {varname} не найдена")
    return value


def safe_int(s) -> Optional[int]:
    """Безопасное приведение к int с отчётами о ходе выполнения"""
    try:
        result = int(s)
    except (ValueError, TypeError):
        return None
    else:
        logging.debug(f"Успешно преобразовано в int: {s} -> {result}")
        return result
    finally:
        logging.debug("Операция преобразования завершена")


def read_text(path: str) -> str:
    """Чтение файла с точечной обработкой исключений"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        logging.error(f"Файл {path} не найден")
        raise
    except PermissionError:
        logging.error(f"Нет прав на чтение файла {path}")
        raise
    else:
        logging.info(f"Файл {path} успешно прочитан")
        return content


load_dotenv()

try:
    secret_token = require('TOKEN')
    log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
    debug_mode = os.getenv('DEBUG', 'False').lower() == 'true'
except ConfigError as e:
    logging.critical(f"Ошибка конфигурации: {e}")
    sys.exit(1)

masked_token = f"***{secret_token[-4:]}" if secret_token else "***"
logging.info(f"Токен загружен: {masked_token}")

log_levels = {
    'DEBUG': logging.DEBUG,
    'INFO': logging.INFO,
    'WARNING': logging.WARNING,
    'ERROR': logging.ERROR,
    'CRITICAL': logging.CRITICAL
}
effective_level = log_levels.get(log_level, logging.INFO)

logger = logging.getLogger('KittyBot')
logger.setLevel(effective_level)

formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s')

stream_handler = logging.StreamHandler(sys.stdout)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

try:
    from logging.handlers import RotatingFileHandler

    file_handler = RotatingFileHandler(
        'kittybot.log',
        maxBytes=500_000,
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
except Exception as e:
    logger.warning(f"Не удалось настроить файловый логгер: {e}")


bot = TeleBot(token=secret_token)

URL = 'https://api.thecatapi.com/v1/images/search'


def get_new_image():
    try:
        response = requests.get(URL)
        response.raise_for_status()  # Проверка HTTP ошибок
    except Exception as error:
        logger.error(f'Ошибка при запросе к основному API: {error}', exc_info=True)
        try:
            new_url = 'https://api.thedogapi.com/v1/images/search'
            response = requests.get(new_url)
            response.raise_for_status()
            logger.info("Успешно использован резервный API (собаки)")
        except Exception as fallback_error:
            logger.critical(f'Ошибка при запросе к резервному API: {fallback_error}', exc_info=True)
            raise
    try:
        data = response.json()
        random_image = data[0].get('url')
        logger.debug(f"Получено изображение: {random_image}")
        return random_image
    except (IndexError, KeyError, ValueError) as e:
        logger.error(f"Ошибка парсинга ответа API: {e}", exc_info=True)
        raise


@bot.message_handler(commands=['newcat'])
def new_cat(message):
    chat_id = message.chat.id
    logger.info(f"Запрос нового котика от пользователя {message.from_user.id}")
    try:
        bot.send_photo(chat_id, get_new_image())
        logger.info("Котик успешно отправлен")
    except Exception as e:
        logger.error(f"Ошибка при отправке котика: {e}", exc_info=True)
        bot.send_message(chat_id, "Произошла ошибка, попробуйте позже")


@bot.message_handler(commands=['start'])
def wake_up(message):
    chat_id = message.chat.id
    name = message.from_user.first_name
    user_id = message.from_user.id

    logger.info(f"Команда /start от пользователя {user_id} ({name})")

    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    button = types.KeyboardButton('/newcat')
    keyboard.add(button)

    bot.send_message(
        chat_id=chat_id,
        text=f'Привет, {name}. Посмотри, какого котика я тебе нашел',
        reply_markup=keyboard,
    )

    try:
        bot.send_photo(chat_id, get_new_image())
    except Exception as e:
        logger.error(f"Ошибка при отправке приветственного котика: {e}", exc_info=True)


@bot.message_handler(content_types=['text'])
def say_hi(message):
    chat_id = message.chat.id
    logger.debug(f"Текстовое сообщение от {message.from_user.id}: {message.text}")
    bot.send_message(chat_id=chat_id, text='Привет, я KittyBot!')


def main():
    logger.info("Запуск бота KittyBot")
    try:
        bot.polling(none_stop=True)
    except Exception as e:
        logger.critical(f"Критическая ошибка в работе бота: {e}", exc_info=True)
    finally:
        logger.info("Бот остановлен")


if __name__ == '__main__':
    main()