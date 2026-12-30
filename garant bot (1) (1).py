import telebot
from telebot import types
import json
import random
import string
from telebot.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault
from functools import wraps


class GreenButton(types.InlineKeyboardButton):
    """Inline-кнопка зелёного цвета (style='success', Bot API 9.4+)."""
    def to_dict(self):
        d = super().to_dict()
        d['style'] = 'success'
        return d

    def to_json(self):
        import json as _json
        return _json.dumps(self.to_dict())

BOT_TOKEN = "8660175621:AAGTiHXvGz3IOB-AQGjkPtr5y69ho_Ezhtk"
bot = telebot.TeleBot(BOT_TOKEN)
OWNERS = [6129751292]
ADMINS = OWNERS.copy()
LOG_CHANNEL_ID = 4431446022

log_message_ids = {}
user_states = {}
photo_message_ids = {}
user_data = {}
referral_data = {}
deal_creation_messages = {}
deal_message_id = {}

def load_data(filename):
    try:
        with open(filename, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_data(data, filename):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=4)
        print(f"Сохранено в {filename}: {data}")

data = load_data('data.json')
orders = load_data('orders.json')
referral_data = load_data('referrals.json')
try:
    with open('admins.json', 'r') as f:
        loaded_admins = json.load(f)
        ADMINS.extend([admin for admin in loaded_admins if admin not in OWNERS])
except FileNotFoundError:
    pass

def generate_deal_code():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))

def send_main_menu(chat_id):
    with open('ava.jpg', 'rb') as photo:
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("📩 Управление реквизитами", callback_data='manage_details')
        item2 = GreenButton("📝 Создать сделку", callback_data='create_deal')
        item3 = GreenButton("💱 Обменник", callback_data='exchange')
        item4 = GreenButton("🔗 Реферальная ссылка", callback_data='referral_link')
        item5 = GreenButton("📞 Поддержка", callback_data='support', url="https://t.me/glftgarantotcdealsbot")
        markup.add(item1, item2, item3, item4, item5)
        sent_message = bot.send_photo(chat_id, photo,
                                      caption="<b>Добро пожаловать в Gift Garant – надежный P2P-гарант</b>\n\n"
                                              "<b>💼 Покупайте и продавайте всё что угодно – безопасно!</b>\n"
                                              "От Telegram-подарков и NFT до токенов и фиата – проходят легко и без риска.\n\n"
                                              "🔹 Удобное управление кошельками\n"
                                              "🔹 Реферальная система\n\n"
                                              "Выберите нужный раздел ниже:",
                                      reply_markup=markup, parse_mode='HTML')
        photo_message_ids[chat_id] = sent_message.message_id

def log_to_channel(message):
    try:
        bot.send_message(LOG_CHANNEL_ID, message, parse_mode='HTML')
    except telebot.apihelper.ApiTelegramException as e:
        print(f"Ошибка отправки в лог-канал: {e}")
        # Можно добавить альтернативное логгирование, например в файл
        with open('error_log.txt', 'a', encoding='utf-8') as f:
            f.write(f"{datetime.now()}: {message}\n")

def admin_only(handler):
    @wraps(handler)
    def wrapped(message):
        if message.from_user.id not in ADMINS:
            return
        return handler(message)
    return wrapped

def main_admin_only(handler):
    @wraps(handler)
    def wrapped(message):
        if message.from_user.id not in OWNERS:
            bot.send_message(message.chat.id, "Эта команда доступна только владельцам бота.")
            return
        return handler(message)
    return wrapped

def get_admins_list():
    admins_list = []
    for admin_id in ADMINS:
        try:
            username = bot.get_chat(admin_id).username if bot.get_chat(admin_id).username else "Нет username"
            admins_list.append(f"@{username} (ID: {admin_id})")
        except telebot.apihelper.ApiTelegramException:
            admins_list.append(f"Недоступно (ID: {admin_id})")
    return "\n".join(admins_list) if admins_list else "Список админов пуст."

@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    deal_code = message.text.split(' ')[1] if len(message.text.split(' ')) > 1 else None
    ref_code = message.text.split(' ')[1] if len(message.text.split(' ')) > 1 and message.text.split(' ')[1].startswith('ref_') else None

    if deal_code:
        handle_deal_start(message, deal_code, user_id)
        return

    if ref_code:
        handle_referral(message, ref_code, user_id)
        return

    send_main_menu(chat_id)

    if str(user_id) not in data:
        data[str(user_id)] = {'successful_deals': 0}
        save_data(data, 'data.json')

def handle_referral(message, ref_code, user_id):
    referrer_id = ref_code.split('_')[1]
    if str(user_id) == referrer_id:
        bot.send_message(message.chat.id, "Вы не можете быть своим собственным рефералом!")
        return

    bot.send_message(message.chat.id, f"Вы были приглашены пользователем {referrer_id}!")

    if str(user_id) not in data:
        data[str(user_id)] = {'successful_deals': 0, 'referrer': referrer_id}
    else:
        data[str(user_id)]['referrer'] = referrer_id
    save_data(data, 'data.json')

@bot.callback_query_handler(func=lambda call: call.data == 'referral_link')
def referral_link(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    bot_username = bot.get_me().username

    ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"

    num_referrals = 0
    earned_from_referrals = 0.0
    if str(user_id) in referral_data:
        num_referrals = referral_data[str(user_id)]['referrals']
        earned_from_referrals = referral_data[str(user_id)]['earned']

    markup = types.InlineKeyboardMarkup(row_width=1)
    item_back_to_menu = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item_back_to_menu)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"🔗 Ваша реферальная ссылка:\n\n"
                                     f"<code>{ref_link}</code>\n\n"
                                     f"👥 <b>Количество рефералов:</b> {num_referrals}\n"
                                     f"💰 <b>Заработано с рефералов:</b> {earned_from_referrals:.1f} TON\n"
                                     f"40% от комиссии бота",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'manage_details')
def manage_details(call):
    chat_id = call.message.chat.id

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("🪙 Добавить/изменить TON-кошелек", callback_data='add_ton_wallet')
    item2 = GreenButton("💳 Добавить/изменить карту", callback_data='add_card')
    item3 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2, item3)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="<b>📥 Управление реквизитами</b>\n\n"
                                     "<i>Используйте кнопки ниже чтобы добавить/изменить реквизиты</i>👇",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'add_ton_wallet')
def add_ton_wallet(call):
    chat_id = call.message.chat.id

    user_states[chat_id] = 'waiting_for_ton_wallet'

    markup = types.InlineKeyboardMarkup(row_width=1)
    item_back_to_menu = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item_back_to_menu)

    if str(call.from_user.id) in data and 'ton' in data[str(call.from_user.id)]:
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption=f"<b>🔑 Ваш текущий TON-кошелек:</b> <code>{data[str(call.from_user.id)]['ton']}</code>\n\n"
                                         "Отправьте новый адрес кошелька для изменения или нажмите кнопку ниже для возврата в меню.",
                                 parse_mode='HTML', reply_markup=markup)
    else:
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="<b>🔑 Добавьте ваш TON-кошелек:</b>\n\nПожалуйста, отправьте адрес вашего кошелька",
                                 parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'add_card')
def add_card(call):
    chat_id = call.message.chat.id

    user_states[chat_id] = 'waiting_for_card'

    markup = types.InlineKeyboardMarkup(row_width=1)
    item_back_to_menu = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item_back_to_menu)

    if str(call.from_user.id) in data and 'card' in data[str(call.from_user.id)]:
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption=f"<b>💳 Ваши текущие реквизиты карты:</b> <code>{data[str(call.from_user.id)]['card']}</code>\n\n"
                                         "Отправьте новые реквизиты для изменения или нажмите кнопку ниже для возврата в меню.",
                                 parse_mode='HTML', reply_markup=markup)
    else:
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="<b>💳 Добавьте ваши реквизиты:</b>\n\n"
                                         "Пожалуйста, отправьте реквизиты в таком формате:\n\n"
                                         "<code>1234567891012345</code>",
                                 parse_mode='HTML', reply_markup=markup)

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_ton_wallet')
def process_ton_wallet(message):
    chat_id = message.chat.id
    ton_wallet = message.text
    user_id = message.from_user.id

    if str(user_id) not in data:
        data[str(user_id)] = {}
    data[str(user_id)]['ton'] = ton_wallet
    save_data(data, 'data.json')

    user_states.pop(chat_id)

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"<b>🔑 Ваш текущий TON-кошелек:</b> <code>{ton_wallet}</code>\n\n"
                                     "Отправьте новый адрес кошелька для изменения или нажмите кнопку ниже для возврата в меню.",
                             parse_mode='HTML', reply_markup=markup)

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_card')
def process_card(message):
    chat_id = message.chat.id
    card_details = message.text
    user_id = message.from_user.id

    if str(user_id) not in data:
        data[str(user_id)] = {}
    data[str(user_id)]['card'] = card_details
    save_data(data, 'data.json')

    user_states.pop(chat_id)

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"<b>💳 Ваши текущие реквизиты карты:</b> <code>{card_details}</code>\n\n"
                                     "Отправьте новые реквизиты для изменения или нажмите кнопку ниже для возврата в меню.",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'create_deal')
def create_deal(call):
    chat_id = call.message.chat.id

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("💎 На TON-кошелек", callback_data='deal_ton')
    item2 = GreenButton("💳 На карту", callback_data='deal_card')
    item3 = GreenButton("⭐ Звезды", callback_data='deal_stars')
    item4 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2, item3, item4)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="💰<b>Выберите метод получения оплаты:</b>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'deal_ton')
def deal_ton(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    if str(user_id) not in data or 'ton' not in data[str(user_id)]:
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("📩 Управление реквизитами", callback_data='manage_details')
        markup.add(item1)
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="❌ <b>Сначала добавьте реквизиты перед созданием сделки.</b>",
                                 parse_mode='HTML', reply_markup=markup)
    else:
        user_states[chat_id] = 'waiting_for_deal_amount'
        user_data[chat_id] = {'currency': 'TON', 'payment_method': 'ton'}
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("💱 Изменить валюту", callback_data='change_currency')
        item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
        markup.add(item1, item2)

        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="💼 <b>Создание сделки</b>\n\n"
                                         "Введите сумму TON сделки в формате: <code>100.5</code>",
                                 parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'deal_card')
def deal_card(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    if str(user_id) not in data or 'card' not in data[str(user_id)]:
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("📩 Управление реквизитами", callback_data='manage_details')
        markup.add(item1)
        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="❌ <b>Сначала добавьте ваш номер карты перед созданием сделки.</b>",
                                 parse_mode='HTML', reply_markup=markup)
    else:
        user_states[chat_id] = 'waiting_for_deal_amount'
        user_data[chat_id] = {'currency': 'TON', 'payment_method': 'card'}
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("💱 Изменить валюту", callback_data='change_currency')
        item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
        markup.add(item1, item2)

        bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                 caption="💼 <b>Создание сделки</b>\n\n"
                                         "Введите сумму TON сделки в формате: <code>100.5</code>",
                                 parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'deal_stars')
def deal_stars(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id

    user_states[chat_id] = 'waiting_for_deal_amount'
    user_data[chat_id] = {'currency': 'Stars', 'payment_method': 'stars'}
    markup = types.InlineKeyboardMarkup(row_width=1)
    item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item2)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="💼 <b>Создание сделки</b>\n\nВведите сумму Stars сделки в формате: <code>100.5</code>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'change_currency')
def change_currency(call):
    chat_id = call.message.chat.id

    markup = types.InlineKeyboardMarkup(row_width=4)
    item1 = GreenButton("RUB 🇷🇺", callback_data='select_currency_RUB')
    item2 = GreenButton("UAH 🇺🇦", callback_data='select_currency_UAH')
    item3 = GreenButton("KZT 🇰🇿", callback_data='select_currency_KZT')
    item4 = GreenButton("BYN 🇧🇾", callback_data='select_currency_BYN')
    item5 = GreenButton("UZS 🇺🇿", callback_data='select_currency_UZS')
    item6 = GreenButton("KGS 🇰🇬", callback_data='select_currency_KGS')
    item7 = GreenButton("AZN 🇦🇿", callback_data='select_currency_AZN')
    item8 = GreenButton("TON 💎", callback_data='select_currency_TON')
    item9 = GreenButton("🔙 Назад", callback_data='back_to_deal_amount')
    markup.add(item1, item2, item3, item4)
    markup.add(item5, item6, item7, item8)
    markup.add(item9)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="💱 <b>Выберите валюту для сделки:</b>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('select_currency_'))
def select_currency(call):
    chat_id = call.message.chat.id
    currency = call.data.split('_')[2]

    user_data[chat_id]['currency'] = currency

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("💱 Изменить валюту", callback_data='change_currency')
    item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"💼 <b>Создание сделки</b>\n\n"
                                     f"Введите сумму {currency} сделки в формате: <code>100.5</code>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'back_to_deal_amount')
def back_to_deal_amount(call):
    chat_id = call.message.chat.id
    currency = user_data[chat_id]['currency']

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("💱 Изменить валюту", callback_data='change_currency')
    item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"💼 <b>Создание сделки</b>\n\n"
                                     f"Введите сумму {currency} сделки в формате: <code>100.5</code>",
                             parse_mode='HTML', reply_markup=markup)

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_deal_amount')
def process_deal_amount(message):
    chat_id = message.chat.id
    amount = message.text

    try:
        amount = float(amount)
    except ValueError:
        bot.send_message(chat_id, "❌ Некорректный формат суммы. Используйте формат 100.5")
        return

    user_data[chat_id]['deal_amount'] = amount
    user_states[chat_id] = 'waiting_for_deal_description'
    currency = user_data[chat_id]['currency']
    bot.send_message(chat_id, "<b>Опишите предмет сделки:</b>\n\n"
                             "<blockquote><i>Например: <a href=\"https://t.me/nft/PlushPepe-111\">https://t.me/nft/PlushPepe-111</a>\n"
                             "или просто текстовое описание товара</i></blockquote>",
                     parse_mode='HTML')

@bot.callback_query_handler(func=lambda call: call.data == 'confirm_send_gift')
def confirm_send_gift(call):
    chat_id = call.message.chat.id
    
    # Удаляем сообщение с кнопкой
    try:
        bot.delete_message(chat_id, call.message.message_id)
    except telebot.apihelper.ApiTelegramException:
        pass
    
    # Отправляем сообщение о подтверждении
    bot.send_message(chat_id, "✅ Вы подтвердили отправку подарка менеджеру. Теперь введите описание сделки:")
@bot.message_handler(commands=['buy'])
@admin_only
def buy_command(message):
    deal_code = message.text.split(' ')[1] if len(message.text.split(' ')) > 1 else None
    if not deal_code:
        bot.send_message(message.chat.id, "Пожалуйста, укажите код сделки после команды /buy")
        return
    process_buy(message.chat.id, deal_code, message.from_user.id)

def process_buy(admin_chat_id, deal_code, admin_id):
    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        seller_id = deal['seller_id']
        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
            admin_username = bot.get_chat(admin_id).username if bot.get_chat(admin_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"
            admin_username = "Недоступно"

        orders[deal_code]['status'] = 'paid'
        orders[deal_code]['buyer_id'] = admin_id
        save_data(orders, 'orders.json')

        print(f"После /buy: orders[{deal_code}] = {orders[deal_code]}")

        # Уведомление админу с кнопкой подтверждения оплаты
        admin_message = f"✅ Вы подтвердили отправку подарка для сделки #{deal_code}.\nОжидайте подтверждение от покупателя."
        markup = types.InlineKeyboardMarkup(row_width=1)
        item_confirm_payment = GreenButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_by_admin_{deal_code}")
        markup.add(item_confirm_payment)
        bot.send_message(admin_chat_id, admin_message, reply_markup=markup)

#         log_message = f"""
# 🛠 <b>Лог команды /buy</b>
#
# 🔷 <b>Админ:</b> @{admin_username}
# 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
# 🔷 <b>Описание:</b> <code>{deal['description']}</code>
# 🔷 <b>Статус:</b> <code>paid</code>
# 🔷 <b>Покупатель:</b> <code>@{admin_username}</code>
# """
#         log_to_channel(log_message)
    else:
        bot.send_message(admin_chat_id, "Сделка не найдена.")

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_payment_by_admin_'))
@admin_only
def confirm_payment_by_admin(call):
    chat_id = call.message.chat.id
    try:
        deal_code = call.data.replace('confirm_payment_by_admin_', '')
        print(f"Извлеченный deal_code: {deal_code}")
    except Exception as e:
        print(f"Ошибка при извлечении deal_code: {e}")
        bot.send_message(chat_id, "Произошла ошибка при обработке запроса.")
        return

    print(f"Перед подтверждением оплаты: orders = {orders}")
    print(f"Проверяем deal_code: {deal_code}")

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        if deal['status'] != 'paid':
            bot.send_message(chat_id, "Оплата уже подтверждена или сделка имеет другой статус.")
            return

        orders[deal_code]['status'] = 'confirmed_payment'
        save_data(orders, 'orders.json')

        seller_id = deal['seller_id']
        buyer_id = deal.get('buyer_id')
        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
            admin_username = bot.get_chat(call.from_user.id).username if bot.get_chat(call.from_user.id).username else "Нет username"
            buyer_username = bot.get_chat(buyer_id).username if buyer_id and bot.get_chat(buyer_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"
            admin_username = "Недоступно"
            buyer_username = "Недоступно"

        # Уведомление продавцу
        seller_message = f"✅ Оплата подтверждена для сделки {deal_code}.\n\n" \
                         f"<b>Сумма:</b> <code>{deal['amount']} {deal['currency']}</code>\n" \
                         f"<b>Описание:</b> <code>{deal['description']}</code>\n\n" \
                         f"❗️ <b>Пожалуйста, передайте NFT-подарок:</b>\n" \
                         f"Только менеджеру бота для обработки:\n" \
                         f"@glftgarantotcdealsbot\n\n" \
                         f"⚠️ <b>Обратите внимание:</b>\n" \
                         f"➤ Подарок необходимо передать именно менеджеру @glftgarantotcdealsbot, а не покупателю напрямую.\n" \
                         f"➤ Это стандартный процесс для автоматического завершения сделки через бота.\n" \
                         f"➤ После того как вы отправите подарок боту, бот сам передаст подарок покупателю.\n\n" \
                         f"<b>После отправки менеджеру:</b>\n" \
                         f"Подтвердите действие кнопкой ниже:"
        
        markup = types.InlineKeyboardMarkup(row_width=2)
        item_confirm_send = GreenButton("✅ Я отправил подарок", callback_data=f"confirm_send_{deal_code}")
        item_support_pls = GreenButton("🆘 Тех. Поддержка", callback_data="support", url="https://t.me/glftgarantotcdealsbot")
        markup.add(item_confirm_send)
        markup.add(item_support_pls)
        bot.send_message(seller_id, seller_message, reply_markup=markup, parse_mode='HTML')

        # Уведомление покупателю
        if buyer_id:
            buyer_message = f"💳 <b>Оплата по сделке #{deal_code} подтверждена.</b>\n" \
                            f"<b>Продавец:</b> @{seller_username}\n" \
                            f"<b>Сумма:</b> <code>{deal['amount']} {deal['currency']}</code>\n" \
                            f"<b>Описание:</b> <code>{deal['description']}</code>\n\n" \
                            f"Ожидайте, пока продавец отправит товар/услугу."
            bot.send_message(buyer_id, buyer_message, parse_mode='HTML')

        # Обновление сообщения админу
        bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id,
                              text=f"✅ Оплата подтверждена для сделки #{deal_code}.\nОжидайте подтверждение от покупателя.")

        # Редактируем существующее сообщение в логе
        if deal_code in log_message_ids:
            updated_log_message = f"""
🛠 <b>Пользователь присоединился к сделке</b>

🔷 <b>Покупатель:</b> @{buyer_username} ({buyer_id})
🔷 <b>Сделка:</b> #{deal_code}
🔷 <b>Продавец:</b> @{seller_username} ({seller_id})
🔷 <b>Оплату подтвердил:</b> @{admin_username} ({call.from_user.id})
"""
            try:
                bot.edit_message_text(chat_id=LOG_CHANNEL_ID, message_id=log_message_ids[deal_code],
                                      text=updated_log_message, parse_mode='HTML')
            except telebot.apihelper.ApiTelegramException as e:
                print(f"Не удалось отредактировать сообщение в логе: {e}")
                # Если не удалось отредактировать, можно отправить новое сообщение
                bot.send_message(LOG_CHANNEL_ID, updated_log_message, parse_mode='HTML')
    else:
        bot.send_message(chat_id, f"Сделка #{deal_code} не найдена. Возможно, она была удалена или не сохранена.")
@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_payment_by_seller_'))
def confirm_payment_by_seller(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[3]

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        if deal['status'] != 'paid':
            bot.send_message(chat_id, "Оплата уже подтверждена или сделка имеет другой статус.")
            return

        orders[deal_code]['status'] = 'confirmed_payment'

        seller_id = deal['seller_id']
        buyer_id = deal.get('buyer_id')
        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"

        bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id,
                              text=f"✅ Оплата по сделке #{deal_code} успешно подтверждена.\n\nТеперь отправьте покупателю товар/услугу.")

        if buyer_id:
            admin_message = f"💳 <b>Оплата по сделке #{deal_code} подтверждена продавцом (@{seller_username}).</b>\n\nПродавец должен отправить товар/услугу."
            markup = types.InlineKeyboardMarkup(row_width=1)
            item_confirm_send = GreenButton("✅ Подтвердить отправку", callback_data=f"confirm_send_{deal_code}")
            markup.add(item_confirm_send)
            bot.send_message(buyer_id, admin_message, reply_markup=markup, parse_mode='HTML')

        save_data(orders, 'orders.json')

        log_message = f"""
🛠 <b>Оплата подтверждена продавцом</b>

🔷 <b>Сделка:</b> <code>#{deal_code}</code>
🔷 <b>Продавец:</b> <code>@{seller_username}</code>
🔷 <b>Статус:</b> <code>confirmed_payment</code>
"""
        log_to_channel(log_message)
    else:
        bot.send_message(chat_id, "Сделка не найдена.")

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_send_'))
def confirm_send(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        buyer_id = deal.get('buyer_id')

        if not buyer_id:
            bot.send_message(chat_id, "Ошибка: покупатель не найден.")
            return

        # Уведомление продавцу (текущему пользователю, который нажал "Я отправил подарок") в HTML-формате
        seller_message = f"✅ Вы подтвердили отправку подарка для сделки <b>#{deal_code}</b>.\nОжидайте подтверждение от покупателя."
        markup_seller = types.InlineKeyboardMarkup(row_width=1)
        item_support = GreenButton("🆘 Тех. Поддержка", url="https://t.me/glftgarantotcdealsbot")
        markup_seller.add(item_support)
        bot.send_message(chat_id, seller_message, reply_markup=markup_seller, parse_mode='HTML')

        # Уведомление покупателю (админу) в HTML-формате
        admin_message = f"🎁 Продавец подтвердил отправку подарка для сделки <b>#{deal_code}</b>.\nПожалуйста, подтвердите получение."
        markup_buyer = types.InlineKeyboardMarkup(row_width=1)
        item_confirm_receive = GreenButton("✅ Подтвердить получение", callback_data=f"confirm_receive_{deal_code}")
        markup_buyer.add(item_confirm_receive)
        bot.send_message(buyer_id, admin_message, reply_markup=markup_buyer, parse_mode='HTML')

        try:
            bot.delete_message(chat_id, call.message.message_id)
        except telebot.apihelper.ApiTelegramException:
            pass
        save_data(orders, 'orders.json')

#         log_message = f"""
# 🛠 <b>Продавец подтвердил отправку</b>
#
# 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
# 🔷 <b>Статус:</b> <code>Ожидание подтверждения получения</code>
# """
#         log_to_channel(log_message)
    else:
        bot.send_message(chat_id, "Сделка не найдена.")

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_receive_'))
def confirm_receive(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]
    if deal_code and deal_code in orders:
        buyer_id = call.from_user.id
        seller_id = orders[deal_code]['seller_id']

        if str(seller_id) not in data:
            data[str(seller_id)] = {'successful_deals': 0}
        if str(buyer_id) not in data:
            data[str(buyer_id)] = {'successful_deals': 0}

        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
            buyer_username = bot.get_chat(buyer_id).username if bot.get_chat(buyer_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"
            buyer_username = "Недоступно"

        data[str(seller_id)]['successful_deals'] += 1
        data[str(buyer_id)]['successful_deals'] += 1
        save_data(data, 'data.json')
        del orders[deal_code]
        save_data(orders, 'orders.json')

        # Уведомление покупателю (админу)
        bot.send_message(chat_id, f"✅ Вы подтвердили получение подарка для сделки <b>#{deal_code}</b>. Сделка успешно завершена!", parse_mode='HTML')

        # Уведомление продавцу в HTML-формате
        seller_message = f"✅ Сделка <b>#{deal_code}</b> успешно завершена!\nПокупатель <b>@{buyer_username}</b> подтвердил получение подарка."
        bot.send_message(seller_id, seller_message, parse_mode='HTML')

        try:
            bot.delete_message(chat_id, call.message.message_id)
        except telebot.apihelper.ApiTelegramException:
            pass

#         log_message = f"""
# 🛠 <b>Сделка успешно завершена</b>
#
# 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
# 🔷 <b>Продавец:</b> <code>@{seller_username}</code>
# 🔷 <b>Покупатель:</b> <code>@{buyer_username}</code>
# """
#         log_to_channel(log_message)
    else:
        bot.send_message(chat_id, "Сделка не найдена.")

EXCHANGE_RATES = {
    'RUB': 306.94,
    'UAH': 151.79,
    'KZT': 1835.68,
    'BYN': 11.95,
    'UZS': 47210.63,
    'KGS': 312.59
}

EXCHANGE_LIMITS = {
    'min': 1,
    'max': 1999.9
}

@bot.callback_query_handler(func=lambda call: call.data == 'exchange')
def exchange_menu(call):
    chat_id = call.message.chat.id

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("💎 TON -> RUB 🇷🇺 (306.94)", callback_data='exchange_RUB')
    item2 = GreenButton("💎 TON -> UAH 🇺🇦 (151.79)", callback_data='exchange_UAH')
    item3 = GreenButton("💎 TON -> KZT 🇰🇿 (1835.68)", callback_data='exchange_KZT')
    item4 = GreenButton("💎 TON -> BYN 🇧🇾 (11.95)", callback_data='exchange_BYN')
    item5 = GreenButton("💎 TON -> UZS 🇺🇿 (47210.63)", callback_data='exchange_UZS')
    item6 = GreenButton("💎 TON -> KGS 🇰🇬 (312.59)", callback_data='exchange_KGS')
    item7 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2, item3, item4, item5, item6, item7)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="💱 <b>Выберите валюту для обмена</b> 👇",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('exchange_'))
def select_currency(call):
    chat_id = call.message.chat.id
    currency = call.data.split('_')[1]
    rate = EXCHANGE_RATES[currency]

    user_data[chat_id] = {'exchange_currency': currency, 'rate': rate}

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("Начать обмен 💱", callback_data=f'start_exchange_{currency}')
    item2 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1, item2)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"Цена за 💎 1 TON: {rate} {currency}\n\n"
                                     f"Лимиты: 💎 {EXCHANGE_LIMITS['min']} - {EXCHANGE_LIMITS['max']} TON\n"
                                     f"Способ оплаты: Карта {currency} {get_flag(currency)}\n\n"
                                     f"Для обмена используйте кнопки ниже 👇",
                             parse_mode='HTML', reply_markup=markup)

def get_flag(currency):
    flags = {
        'RUB': '🇷🇺',
        'UAH': '🇺🇦',
        'KZT': '🇰🇿',
        'BYN': '🇧🇾',
        'UZS': '🇺🇿',
        'KGS': '🇰🇬'
    }
    return flags.get(currency, '')

@bot.callback_query_handler(func=lambda call: call.data.startswith('start_exchange_'))
def start_exchange(call):
    chat_id = call.message.chat.id
    currency = call.data.split('_')[2]

    user_states[chat_id] = 'waiting_for_exchange_amount'
    user_data[chat_id]['exchange_currency'] = currency

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],  # Исправлено CHAT_ID на chat_id
                             caption="💼 <b>Создание обмена</b>\n\n"
                                     "Введите сумму TON обмена в формате: <code>100.5</code>",
                             parse_mode='HTML', reply_markup=markup)

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_exchange_amount')
def process_exchange_amount(message):
    chat_id = message.chat.id
    amount = message.text

    try:
        amount = float(amount)
        if amount < EXCHANGE_LIMITS['min'] or amount > EXCHANGE_LIMITS['max']:
            bot.send_message(chat_id,
                             f"❌ Сумма должна быть в пределах от {EXCHANGE_LIMITS['min']} до {EXCHANGE_LIMITS['max']} TON")
            return
    except ValueError:
        bot.send_message(chat_id, "❌ Некорректный формат суммы. Используйте формат 100.5")
        return

    user_data[chat_id]['exchange_amount'] = amount
    user_states[chat_id] = 'waiting_for_exchange_details'

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("🔙 Вернуться в меню", callback_data='back_to_menu')
    markup.add(item1)

    bot.send_message(chat_id, "💳 <b>Отправьте реквизиты для получения оплаты:</b>\n\n"
                              "Пример: <code>1234567891012345</code>",
                     parse_mode='HTML', reply_markup=markup)

@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_exchange_details')
def process_exchange_details(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    details = message.text

    amount = user_data[chat_id]['exchange_amount']
    currency = user_data[chat_id]['exchange_currency']
    rate = EXCHANGE_RATES[currency]

    amount_to_receive = amount * rate

    exchange_code = generate_deal_code()

    exchange_data = {
        'user_id': user_id,
        'amount': amount,
        'currency': currency,
        'amount_to_receive': amount_to_receive,
        'details': details,
        'status': 'open'
    }
    orders[exchange_code] = exchange_data
    save_data(orders, 'orders.json')

    payment_address = "UQCu-PPts_eqX31ww9pm9D3eXt8ARNX4YElKiWAHEUSls0G-"
    memo = exchange_code

    exchange_message = f"""
💳 Информация о обмене #{exchange_code}

🏦 Адрес для оплаты:
<code>{payment_address}</code>

💰 Сумма к оплате: <code>{amount}</code> TON
📝 Комментарий к платежу(мемо): <code>{memo}</code>

💸 Сумма к получению: {amount_to_receive:.2f} {currency}
💳 Реквизиты для получения средств: {details}

⚠️ <b>Пожалуйста, убедитесь в правильности данных перед оплатой. Комментарий(мемо) обязателен!</b>

"""

    markup = types.InlineKeyboardMarkup(row_width=2)
    item1 = GreenButton("Открыть в Tonkeeper", url=f"ton://transfer/1?amount={amount}&text={memo}")
    item2 = GreenButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_{exchange_code}")
    item3 = GreenButton("❌ Отменить обмен", callback_data=f"cancel_exchange_{exchange_code}")
    markup.add(item1)
    markup.add(item2, item3)

    sent_message = bot.send_message(chat_id, exchange_message, parse_mode='HTML', reply_markup=markup)
    deal_message_id[chat_id] = sent_message.message_id

    try:
        username = bot.get_chat(user_id).username if bot.get_chat(user_id).username else "Нет username"
    except telebot.apihelper.ApiTelegramException:
        username = "Недоступно"

    log_message = f"""
🛠 Создана новая операция обмена:

🔷 Пользователь: @{username}
🔷 Сумма: {amount} TON
🔷 К получению: {amount_to_receive:.2f} {currency}
🔷 Реквизиты: {details}
🔷 Тег обмена: #{exchange_code}
"""
    log_to_channel(log_message)

    user_states.pop(chat_id, None)
    user_data.pop(chat_id, None)

@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_exchange_'))
def cancel_exchange(call):
    chat_id = call.message.chat.id
    exchange_code = call.data.split('_')[2]

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("✅ Да, отменить", callback_data=f"confirm_cancel_exchange_{exchange_code}")
    item2 = GreenButton("🔙 Нет", callback_data="cancel_cancel_exchange")
    markup.add(item1, item2)

    bot.send_message(chat_id,
                     f"❌ <b>Вы уверены, что хотите отменить обмен #{exchange_code}?</b>\n\nЭто действие нельзя будет отменить.",
                     parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_cancel_exchange_'))
def confirm_cancel_exchange(call):
    chat_id = call.message.chat.id
    exchange_code = call.data.split('_')[3]

    if exchange_code in orders:
        del orders[exchange_code]
        save_data(orders, 'orders.json')

    if chat_id in deal_message_id:
        try:
            bot.delete_message(chat_id, deal_message_id[chat_id])
            del deal_message_id[chat_id]
        except telebot.apihelper.ApiTelegramException:
            pass

    try:
        bot.delete_message(chat_id, call.message.message_id)
    except telebot.apihelper.ApiTelegramException:
        pass

    log_message = f"""
🛠 <b>Отмена обмена</b>

🔷 <b>Обмен:</b> <code>#{exchange_code}</code>
"""
    log_to_channel(log_message)

@bot.callback_query_handler(func=lambda call: call.data == 'cancel_cancel_exchange')
def cancel_cancel_exchange(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)

@bot.message_handler(commands=['info_deal'])
@admin_only
def info_deal_command(message):
    deal_code = message.text.split(' ')[1] if len(message.text.split(' ')) > 1 else None
    if not deal_code:
        bot.send_message(message.chat.id, "Пожалуйста, укажите код сделки после команды /info_deal")
        return

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        status = deal['status']
        buyer_id = "Админ"
        seller_id = deal['seller_id']
        description = deal['description']
        amount = deal['amount']
        currency = deal['currency']

        status_text = {
            'open': 'Открыта',
            'paid': 'Оплачена (ожидает подтверждения)',
            'confirmed_payment': 'Оплата подтверждена',
            'sent_payment': 'Товар отправлен (ожидает подтверждения получения)'
        }.get(status, 'Неизвестный статус')

        info_message = f"""
💳 Информация о сделке #{deal_code}
🔍 Статус: {status_text}
👤 Покупатель: {buyer_id}
👤 Продавец: {seller_id}
💬 Описание: {description}
💰 Сумма: {amount} {currency}
"""
        markup = types.InlineKeyboardMarkup(row_width=1)
        if status == 'paid':
            item_confirm_payment = GreenButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_admin_{deal_code}")
            markup.add(item_confirm_payment)

        bot.send_message(message.chat.id, info_message, reply_markup=markup)

#         log_message = f"""
# 🛠 <b>Лог команды /info_deal</b>
#
# 🔷 <b>Админ:</b> @{bot.get_chat(message.from_user.id).username if bot.get_chat(message.from_user.id).username else 'Нет username'}
# 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
# 🔷 <b>Статус:</b> <code>{status}</code>
# """
#         log_to_channel(log_message)
    else:
        bot.send_message(message.chat.id, "Сделка не найдена.")

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_payment_admin_'))
def confirm_payment_admin(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[3]

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        if deal['status'] != 'paid':
            bot.send_message(chat_id, "Оплата уже подтверждена или сделка имеет другой статус.")
            return

        orders[deal_code]['status'] = 'confirmed_payment'

        seller_id = deal['seller_id']
        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"

        seller_message = f"✅ Админ подтвердил оплату по сделке #{deal_code}.\n\nТеперь отправьте покупателю товар/услугу."
        markup = types.InlineKeyboardMarkup(row_width=1)
        item_confirm_send = GreenButton("✅ Подтвердить отправку", callback_data=f"confirm_send_{deal_code}")
        markup.add(item_confirm_send)
        bot.send_message(seller_id, seller_message, reply_markup=markup)

        bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id,
                              text=f"✅ Оплата по сделке #{deal_code} подтверждена.\n\nПродавец должен отправить товар/услугу.")

        save_data(orders, 'orders.json')

        log_message = f"""
🛠 <b>Оплата подтверждена админом</b>

🔷 <b>Сделка:</b> <code>#{deal_code}</code>
🔷 <b>Продавец:</b> <code>@{seller_username}</code>
🔷 <b>Статус:</b> <code>confirmed_payment</code>
"""
        log_to_channel(log_message)
    else:
        bot.send_message(chat_id, "Сделка не найдена.")

@bot.message_handler(commands=['set_my_deals'])
@admin_only
def set_my_deals_command(message):
    try:
        num_deals = int(message.text.split(' ')[1])
    except (IndexError, ValueError):
        bot.send_message(message.chat.id, "Пожалуйста, укажите число после команды /set_my_deals")
        return

    user_id = message.from_user.id
    if str(user_id) not in data:
        data[str(user_id)] = {'successful_deals': 0}

    data[str(user_id)]['successful_deals'] = num_deals
    save_data(data, 'data.json')
    bot.send_message(message.chat.id, f"Успешные сделки установлены на {num_deals}.")

    log_message = f"""
🛠 <b>Лог команды /set_my_deals</b>

🔷 <b>Админ:</b> @{bot.get_chat(message.from_user.id).username if bot.get_chat(message.from_user.id).username else 'Нет username'}
🔷 <b>Количество сделок:</b> <code>{num_deals}</code>
"""
    log_to_channel(log_message)

@bot.message_handler(commands=['add_admin'])
@main_admin_only
def add_admin_command(message):
    try:
        new_admin_id = int(message.text.split(' ')[1])
    except (IndexError, ValueError):
        bot.send_message(message.chat.id, "Пожалуйста, укажите user ID нового админа после команды /add_admin")
        return

    if new_admin_id in ADMINS:
        bot.send_message(message.chat.id, "Этот user ID уже в списке админов.")
        return

    if new_admin_id in OWNERS:
        bot.send_message(message.chat.id, "Этот user ID уже является владельцем.")
        return

    ADMINS.append(new_admin_id)
    save_data(ADMINS, 'admins.json')
    admins_list = get_admins_list()
    bot.send_message(message.chat.id, f"User ID {new_admin_id} добавлен в список админов.\n\n<b>Текущий список админов:</b>\n{admins_list}", parse_mode='HTML')

    set_bot_commands()

    log_message = f"""
    🛠 <b>Лог команды /add_admin</b>

    🔷 <b>Админ:</b> @{bot.get_chat(message.from_user.id).username if bot.get_chat(message.from_user.id).username else 'Нет username'}
    🔷 <b>Добавлен админ:</b> <code>{new_admin_id}</code>
    """
    log_to_channel(log_message)


@bot.message_handler(commands=['del_admin'])
@main_admin_only
def del_admin_command(message):
    try:
        admin_to_delete = int(message.text.split(' ')[1])
    except (IndexError, ValueError):
        bot.send_message(message.chat.id, "Пожалуйста, укажите user ID админа для удаления после команды /del_admin")
        return

    if admin_to_delete not in ADMINS:
        bot.send_message(message.chat.id, "Этого user ID нет в списке админов.")
        return

    if admin_to_delete in OWNERS:
        bot.send_message(message.chat.id, "Нельзя удалить владельца.")
        return

    ADMINS.remove(admin_to_delete)
    save_data(ADMINS, 'admins.json')
    admins_list = get_admins_list()
    bot.send_message(message.chat.id,
                     f"User ID {admin_to_delete} удален из списка админов.\n\n<b>Текущий список админов:</b>\n{admins_list}",
                     parse_mode='HTML')

    set_bot_commands()

    log_message = f"""
    🛠 <b>Лог команды /del_admin</b>

    🔷 <b>Админ:</b> @{bot.get_chat(message.from_user.id).username if bot.get_chat(message.from_user.id).username else 'Нет username'}
    🔷 <b>Удален админ:</b> <code>{admin_to_delete}</code>
    """
    log_to_channel(log_message)


@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_deal_description')
def process_deal_description(message):
    chat_id = message.chat.id
    user_id = message.from_user.id

    description = message.text

    deal_code = generate_deal_code()
    deal = {
        'seller_id': user_id,
        'amount': user_data[chat_id]['deal_amount'],
        'description': description,
        'currency': user_data[chat_id]['currency'],
        'payment_method': user_data[chat_id]['payment_method'],
        'status': 'open'
    }

    orders[deal_code] = deal
    save_data(orders, 'orders.json')

    bot_username = bot.get_me().username
    deal_link = f"https://t.me/{bot_username}?start={deal_code}"

    successful_deal_message = f"✅ Сделка успешно создана!\n\n💰 Сумма: {user_data[chat_id]['deal_amount']} {user_data[chat_id]['currency']}\n📜 Описание: {description}\n🔗 Ссылка для покупателя: {deal_link}"
    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("❌ Отменить сделку", callback_data=f"cancel_deal_{deal_code}")
    markup.add(item1)
    message = bot.send_message(chat_id, successful_deal_message, parse_mode='HTML', reply_markup=markup)
    deal_creation_messages[deal_code] = message.message_id

    deal_amount = user_data[chat_id]['deal_amount']
    currency = user_data[chat_id]['currency']
    payment_method = user_data[chat_id]['payment_method']

    user_states.pop(chat_id, None)
    user_data.pop(chat_id, None)

    seller_data = data.get(str(user_id), {})
    if payment_method == 'card':
        seller_requisites = seller_data.get('card', 'Не указаны')
    elif payment_method == 'ton':
        seller_requisites = seller_data.get('ton', 'Не указаны')
    else:
        seller_requisites = 'Не указаны'

    try:
        seller_username = bot.get_chat(user_id).username if bot.get_chat(user_id).username else "Нет username"
    except telebot.apihelper.ApiTelegramException:
        seller_username = "Недоступно"

    log_message = f"""
    🛠 Создана новая сделка:

    🔷 Продавец: @{seller_username}
    🔷 Сумма: {deal_amount} {currency}
    🔷 Описание: {description}
    🔷 Реквизиты: {seller_requisites}
    🔷 Тег сделки: #{deal_code}
    """
    log_to_channel(log_message)


def handle_deal_start(message, deal_code, user_id):
    chat_id = message.chat.id

    if deal_code and deal_code in orders:
        deal = orders[deal_code]
        seller_id = deal['seller_id']

        if int(user_id) == int(seller_id):
            bot.send_message(chat_id, "❌ Вы не можете участвовать в своей же сделке.")
            return

        # Проверяем, был ли покупатель уже добавлен в сделку
        if 'buyer_id' in deal and deal['buyer_id'] == user_id:
            # Если покупатель уже участвует, просто обновляем интерфейс без повторного логирования
            send_deal_info(chat_id, deal_code, user_id, deal)
            return

        # Добавляем покупателя в сделку, если его там еще нет
        deal['buyer_id'] = user_id
        save_data(orders, 'orders.json')

        # Получаем информацию о продавце
        seller_info = data.get(str(seller_id), {})
        try:
            seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            seller_username = "Недоступно"
        seller_successful_deals = seller_info.get('successful_deals', 0)

        # Получаем информацию о покупателе
        buyer_info = data.get(str(user_id), {})
        try:
            buyer_username = bot.get_chat(user_id).username if bot.get_chat(user_id).username else "Нет username"
        except telebot.apihelper.ApiTelegramException:
            buyer_username = "Недоступно"
        buyer_successful_deals = buyer_info.get('successful_deals', 0)

        # Формируем и отправляем уведомление продавцу
        notification_message = f"""
<b>Пользователь @{buyer_username}</b>
<b>Присоединился к сделке #{deal_code}</b>

<b>· Успешные сделки:</b> {buyer_successful_deals}
⚠️ <b>Проверьте соответствие пользователя</b>
"""
        bot.send_message(seller_id, notification_message, parse_mode='HTML')

        # Логируем событие и сохраняем ID сообщения
        log_message = f"""
🛠 <b>Пользователь присоединился к сделке</b>

🔷 <b>Покупатель:</b> @{buyer_username} ({user_id})
🔷 <b>Сделка:</b> #{deal_code}
🔷 <b>Продавец:</b> @{seller_username} ({seller_id})
"""
        sent_log_message = bot.send_message(LOG_CHANNEL_ID, log_message, parse_mode='HTML')
        log_message_ids[deal_code] = sent_log_message.message_id  # Сохраняем ID сообщения

        # Отправляем информацию о сделке покупателю
        send_deal_info(chat_id, deal_code, user_id, deal)
    else:
        bot.send_message(chat_id, "Сделка не найдена.")

def send_deal_info(chat_id, deal_code, user_id, deal):
    # Получаем данные о продавце для отображения покупателю
    seller_id = deal['seller_id']
    try:
        seller_username = bot.get_chat(seller_id).username if bot.get_chat(seller_id).username else "Нет username"
    except telebot.apihelper.ApiTelegramException:
        seller_username = "Недоступно"
    seller_successful_deals = data.get(str(seller_id), {}).get('successful_deals', 0)

    amount = deal['amount']
    currency = deal['currency']
    description = deal['description']

    payment_address = "UQCu-PPts_eqX31ww9pm9D3eXt8ARNX4YElKiWAHEUSls0G-"
    memo = deal_code

    deal_info_message = f"""
💳 <b>Информация о сделке #{deal_code}</b>

👤 <b>Вы покупатель в сделке.</b>
📌 Продавец: @{seller_username} <b>({seller_id})</b>
• Успешные сделки: {seller_successful_deals}

• Вы покупаете: {description}

🏦 Адрес для оплаты:
<code>{payment_address}</code>

💰 Сумма к оплате: <code>{amount}</code> {currency}
📝 Комментарий к платежу(мемо): <code>{memo}</code>

⚠️ <b>Пожалуйста, убедитесь в правильности данных перед оплатой. Комментарий(мемо) обязателен!</b>
"""

    markup = types.InlineKeyboardMarkup(row_width=2)
    item1 = GreenButton("Открыть в Tonkeeper", url=f"ton://transfer/1?amount={amount}&text={memo}")
    item2 = GreenButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_{deal_code}")
    item3 = GreenButton("❌ Выйти из сделки", callback_data=f"exit_deal_{deal_code}")
    markup.add(item1)
    markup.add(item2, item3)

    sent_message = bot.send_message(chat_id, deal_info_message, parse_mode='HTML', reply_markup=markup)
    deal_message_id[chat_id] = sent_message.message_id


@bot.callback_query_handler(func=lambda call: call.data.startswith('exit_deal_'))
def exit_deal(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("✅ Да, покинуть", callback_data=f"confirm_exit_{deal_code}")
    item2 = GreenButton("🔙 Нет", callback_data="cancel_exit")
    markup.add(item1, item2)

    bot.send_message(chat_id,
                     f"❓ <b>Вы уверены, что хотите покинуть сделку #{deal_code}?</b>\n\nЭто действие уведомит продавца, и сделка будет возвращена в исходное состояние.",
                     parse_mode='HTML', reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_exit_'))
def confirm_exit(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]

    if chat_id in deal_message_id:
        try:
            bot.delete_message(chat_id, deal_message_id[chat_id])
            del deal_message_id[chat_id]
        except telebot.apihelper.ApiTelegramException:
            pass

    try:
        bot.delete_message(chat_id, call.message.message_id)
    except telebot.apihelper.ApiTelegramException:
        pass

    # log_message = f"""
    # 🛠 <b>Выход из сделки</b>
    #
    # 🔷 <b>Пользователь:</b> <code>{chat_id}</code>
    # 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
    # """
    # log_to_channel(log_message)


@bot.callback_query_handler(func=lambda call: call.data == 'cancel_exit')
def cancel_exit(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_payment_'))
def confirm_payment(call):
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id, "Оплата не найдена, подождите 10 секунд")


@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_deal_'))
def cancel_deal(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = GreenButton("✅ Да, отменить", callback_data=f"confirm_cancel_{deal_code}")
    item2 = GreenButton("🔙 Нет", callback_data="cancel_cancel")
    markup.add(item1, item2)

    bot.send_message(chat_id,
                     f"❌ <b>Вы уверены, что хотите отменить сделку #{deal_code}?</b>\n\nЭто действие нельзя будет отменить.",
                     parse_mode='HTML', reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_cancel_'))
def confirm_cancel(call):
    chat_id = call.message.chat.id
    deal_code = call.data.split('_')[2]

    if deal_code in orders:
        del orders[deal_code]
        save_data(orders, 'orders.json')

    if deal_code in deal_creation_messages:
        try:
            bot.delete_message(chat_id, deal_creation_messages[deal_code])
        except telebot.apihelper.ApiTelegramException:
            pass
        del deal_creation_messages[deal_code]

        try:
            bot.delete_message(chat_id, call.message.message_id)
        except telebot.apihelper.ApiTelegramException:
            pass

    # log_message = f"""
    # 🛠 <b>Отмена сделки</b>
    #
    # 🔷 <b>Сделка:</b> <code>#{deal_code}</code>
    # """
    # log_to_channel(log_message)


@bot.callback_query_handler(func=lambda call: call.data == 'cancel_cancel')
def cancel_cancel(call):
    chat_id = call.message.chat.id
    bot.delete_message(chat_id, call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == 'back_to_menu')
def back_to_menu(call):
    chat_id = call.message.chat.id

    with open('ava.jpg', 'rb') as photo:
        markup = types.InlineKeyboardMarkup(row_width=1)
        item1 = GreenButton("📩 Управление реквизитами", callback_data='manage_details')
        item2 = GreenButton("📝 Создать сделку", callback_data='create_deal')
        item3 = GreenButton("💱 Обменник", callback_data='exchange')
        item4 = GreenButton("🔗 Реферальная ссылка", callback_data='referral_link')
        item5 = GreenButton("📞 Поддержка", callback_data='support', url="https://t.me/glftgarantotcdealsbot")
        markup.add(item1, item2, item3, item4, item5)

        if chat_id in photo_message_ids:
            try:
                bot.edit_message_media(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                       media=types.InputMediaPhoto(photo))
                bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                                         caption="<b>Добро пожаловать в Gift Garant – надежный P2P-гарант</b>\n\n"
                                                 "<b>💼 Покупайте и продавайте всё, что угодно – безопасно!</b>\n"
                                                 "От Telegram-подарков и NFT до токенов и фиата – сделки проходят легко и без риска.\n\n"
                                                 "🔹 Удобное управление кошельками\n"
                                                 "🔹 Реферальная система\n\n"
                                                 "Выберите нужный раздел ниже:",
                                         reply_markup=markup, parse_mode='HTML')
            except Exception:
                sent_message = bot.send_photo(chat_id, photo,
                                              caption="<b>Добро пожаловать в Gift Garant – надежный P2P-гарант</b>\n\n"
                                                      "<b>💼 Покупайте и продавайте всё, что угодно – безопасно!</b>\n"
                                                      "От Telegram-подарков и NFT до токенов и фиата – сделки проходят легко и без риска.\n\n"
                                                      "🔹 Удобное управление кошельками\n"
                                                      "🔹 Реферальная система\n\n"
                                                      "Выберите нужный раздел ниже:",
                                              reply_markup=markup, parse_mode='HTML')
                photo_message_ids[chat_id] = sent_message.message_id
        else:
            sent_message = bot.send_photo(chat_id, photo,
                                          caption="<b>Добро пожаловать в Gift Garant – надежный P2P-гарант</b>\n\n"
                                                  "<b>💼 Покупайте и продавайте всё, что угодно – безопасно!</b>\n"
                                                  "От Telegram-подарков и NFT до токенов и фиата – сделки проходят легко и без риска.\n\n"
                                                  "🔹 Удобное управление кошельками\n"
                                                  "🔹 Реферальная система\n\n"
                                                  "Выберите нужный раздел ниже:",
                                          reply_markup=markup, parse_mode='HTML')
            photo_message_ids[chat_id] = sent_message.message_id


def set_bot_commands():
    default_commands = [
        BotCommand("start", "Запустить бота")
    ]

    admin_commands = [
        BotCommand("start", "Запустить бота"),
        BotCommand("buy", "Инициировать оплату сделки (для админов)"),
        BotCommand("info_deal", "Получить информацию о сделке (для админов)"),
        BotCommand("set_my_deals", "Установить количество успешных сделок (для админов)")
    ]

    owner_commands = [
        BotCommand("start", "Запустить бота"),
        BotCommand("buy", "Инициировать оплату сделки (для админов)"),
        BotCommand("info_deal", "Получить информацию о сделке (для админов)"),
        BotCommand("set_my_deals", "Установить количество успешных сделок (для админов)"),
        BotCommand("add_admin", "Добавить нового админа (для владельцев)"),
        BotCommand("del_admin", "Удалить админа (для владельцев)")
    ]

    # Устанавливаем команды по умолчанию для всех пользователей
    bot.set_my_commands(commands=default_commands, scope=BotCommandScopeDefault())

    # Устанавливаем команды для админов и владельцев только если чат существует
    for admin_id in ADMINS:
        try:
            # Проверяем, существует ли чат с этим admin_id
            bot.get_chat(admin_id)  # Если чат не найден, будет исключение
            if admin_id in OWNERS:
                bot.set_my_commands(commands=owner_commands, scope=BotCommandScopeChat(chat_id=admin_id))
            else:
                bot.set_my_commands(commands=admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))
            print(f"Команды успешно установлены для admin_id {admin_id}")
        except telebot.apihelper.ApiTelegramException as e:
            print(f"Не удалось установить команды для admin_id {admin_id}: {str(e)}")


if __name__ == '__main__':
    orders = load_data('orders.json')  # Убедитесь, что orders загружается
    set_bot_commands()
    bot.infinity_polling()