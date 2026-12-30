import telebot
from telebot import types
import json
import os
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'), override=True)
except ImportError:
    pass
import random
import string
from telebot.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault
from functools import wraps


class BlueButton(types.InlineKeyboardButton):
    """Inline-кнопка с синим фоном (style='primary', Telegram Bot API 9.4+)."""
    def to_dict(self):
        data = super().to_dict()
        data['style'] = 'primary'
        return data

    def to_json(self):
        import json as _json
        return _json.dumps(self.to_dict())

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN. В PowerShell выполните: $env:BOT_TOKEN=\"НОВЫЙ_ТОКЕН_ОТ_BOTFATHER\"")
bot = telebot.TeleBot(BOT_TOKEN)
OWNERS = [8989223069]
FORMER_OWNER_IDS = {6129751292, 8620998059}
ADMINS = OWNERS.copy()
LOG_CHANNEL_ID = -1005944543805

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

ORDERS_FILE = 'orders.json'
data = load_data('data.json')
orders = load_data('orders.json')
referral_data = load_data('referrals.json')
try:
    with open('admins.json', 'r') as f:
        loaded_admins = json.load(f)
        ADMINS.extend([admin for admin in loaded_admins if admin not in OWNERS and admin not in FORMER_OWNER_IDS])
except FileNotFoundError:
    pass

def generate_deal_code():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))


def amount_currency_label(currency):
    """Human-readable label only; does not change payment processing."""
    return {'TON': 'TON', 'Stars': 'Stars', 'RUB': 'рублей (RUB)'}.get(currency, currency or '')

def blue_caption(content):
    """Единое сине-голубое оформление экранов бота без декоративных линий."""
    content = (content or "").strip()
    header = "🔷 <b>GIFT GARANT</b>  💠\n\n"
    footer = ("\n\n<i>💙 Gift Garant помогает организовать P2P-сделку "
              "и следить за её этапами в одном чате.</i>")
    if content.startswith("🔷 <b>GIFT GARANT</b>"):
        return content
    # Telegram photo captions are limited to 1024 characters.
    if len(header) + len(content) + len(footer) > 1024:
        return content
    return header + content + footer


# Централизованно оформляем все последующие изменения подписи к ava.jpg.
_original_edit_message_caption = bot.edit_message_caption

def _edit_message_caption_blue(*args, **kwargs):
    if kwargs.get('caption') is not None:
        kwargs['caption'] = blue_caption(kwargs['caption'])
    elif len(args) >= 3 and args[2] is not None:
        args = list(args)
        args[2] = blue_caption(args[2])
        args = tuple(args)
    return _original_edit_message_caption(*args, **kwargs)

bot.edit_message_caption = _edit_message_caption_blue


def render_photo_menu(chat_id, caption, markup):
    """Показывает меню на существующей фотографии или отправляет новую."""
    message_id = photo_message_ids.get(chat_id)
    if message_id:
        try:
            bot.edit_message_caption(
                chat_id=chat_id,
                message_id=message_id,
                caption=caption,
                reply_markup=markup,
                parse_mode='HTML'
            )
            return
        except telebot.apihelper.ApiTelegramException:
            pass

    with open('ava.jpg', 'rb') as photo:
        sent_message = bot.send_photo(
            chat_id,
            photo,
            caption=blue_caption(caption),
            reply_markup=markup,
            parse_mode='HTML'
        )
    photo_message_ids[chat_id] = sent_message.message_id


def send_main_menu(chat_id):
    """Главное меню со всеми прежними действиями; выбор роли — внутри создания сделки."""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        BlueButton("🔹 Войти по коду", callback_data='join_deal_by_code'),
        BlueButton("🔷 Создать сделку", callback_data='create_deal'),
        BlueButton("💳 Реквизиты", callback_data='manage_details'),
        BlueButton("🔹 Мои сделки", callback_data='my_deals'),
        BlueButton("💱 Обменник", callback_data='exchange'),
        BlueButton("🔗 Рефералы", callback_data='referral_link'),
        BlueButton("🛟 Поддержка", url="https://t.me/giftgarantotcdeals")
    )
    render_photo_menu(
        chat_id,
        "<b>🔷 Добро пожаловать в Gift Garant!</b>\n\n"
        "Gift Garant помогает организовать P2P-сделку: указать условия, "
        "выбрать способ оплаты и следить за основными этапами — от создания "
        "до подтверждения получения.\n\n"
        "<b>🔹 Выберите нужное действие:</b>",
        markup
    )


def show_buyer_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        BlueButton("🔹 Войти по коду", callback_data='join_deal_by_code'),
        BlueButton("💱 Обменник", callback_data='exchange'),
        BlueButton("🔗 Рефералы", callback_data='referral_link'),
        BlueButton("🛟 Поддержка", url="https://t.me/giftgarantotcdeals")
    )
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))
    render_photo_menu(chat_id, "<b>🔷 Меню покупателя</b>\n\nВыберите нужное действие:", markup)


def show_seller_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        BlueButton("💳 Реквизиты", callback_data='manage_details'),
        BlueButton("🔷 Создать сделку", callback_data='create_deal'),
        BlueButton("🔹 Мои сделки", callback_data='my_deals'),
        BlueButton("💱 Обменник", callback_data='exchange'),
        BlueButton("🔗 Рефералы", callback_data='referral_link'),
        BlueButton("🛟 Поддержка", url="https://t.me/giftgarantotcdeals")
    )
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))
    render_photo_menu(chat_id, "<b>🔷 Меню продавца</b>\n\nВыберите нужное действие:", markup)


@bot.callback_query_handler(func=lambda call: call.data == 'role_buyer')
def role_buyer(call):
    bot.answer_callback_query(call.id)
    show_buyer_menu(call.message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data == 'role_seller')
def role_seller(call):
    bot.answer_callback_query(call.id)
    show_seller_menu(call.message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data == 'join_deal_by_code')
def join_deal_by_code(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    user_states[chat_id] = 'waiting_for_buyer_deal_code'
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("🔹 Отмена", callback_data='back_to_menu'))
    render_photo_menu(
        chat_id,
        "<b>🔑 Введите код сделки</b>\n\n"
        "Отправьте код, который вам дал продавец. Также можно открыть персональную ссылку сделки.",
        markup
    )


@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_buyer_deal_code')
def process_buyer_deal_code(message):
    chat_id = message.chat.id
    deal_code = (message.text or '').strip()
    if not deal_code:
        bot.send_message(chat_id, "Отправьте код сделки текстом.")
        return
    user_states.pop(chat_id, None)
    if deal_code not in orders:
        bot.send_message(chat_id, "❌ Сделка с таким кодом не найдена. Проверьте код и попробуйте снова.")
        return
    handle_deal_start(message, deal_code, message.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == 'my_deals')
def my_deals(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    seller_id = call.from_user.id
    seller_deals = [
        (code, deal) for code, deal in orders.items()
        if str(deal.get('seller_id')) == str(seller_id) or str(deal.get('buyer_id')) == str(seller_id)
    ]
    if not seller_deals:
        text = "📋 <b>У вас пока нет созданных сделок.</b>"
    else:
        status_names = {
            'open': 'Открыта',
            'paid': 'Ожидает подтверждения оплаты',
            'payment_check_requested': 'Ожидает проверки оплаты администратором',
            'confirmed_payment': 'Оплата подтверждена',
            'sent_payment': 'Товар отправлен'
        }
        lines = ["📋 <b>Ваши сделки:</b>"]
        for code, deal in seller_deals[-20:]:
            status = status_names.get(deal.get('status'), deal.get('status', 'Неизвестно'))
            lines.append(
                f"\n• <code>#{code}</code> — {deal.get('amount', '?')} "
                f"{amount_currency_label(deal.get('currency', ''))} — {status}"
            )
        text = "\n".join(lines)
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("🔹 В меню продавца", callback_data='role_seller'))
    render_photo_menu(chat_id, text, markup)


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
    start_parameter = message.text.split(' ', 1)[1].strip() if len(message.text.split(' ', 1)) > 1 else None
    ref_code = start_parameter if start_parameter and start_parameter.startswith('ref_') else None
    deal_code = start_parameter if start_parameter and not ref_code else None

    if ref_code:
        handle_referral(message, ref_code, user_id)
        send_main_menu(chat_id)
        return

    if deal_code:
        handle_deal_start(message, deal_code, user_id)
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
    item_back_to_menu = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item1 = BlueButton("💎 TON-кошелёк", callback_data='add_ton_wallet')
    item2 = BlueButton("💳 Банковская карта", callback_data='add_card')
    item3 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item_back_to_menu = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item_back_to_menu = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item1 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item1 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
    markup.add(item1)

    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"<b>💳 Ваши текущие реквизиты карты:</b> <code>{card_details}</code>\n\n"
                                     "Отправьте новые реквизиты для изменения или нажмите кнопку ниже для возврата в меню.",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'create_deal')
def create_deal(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id

    # Красивый выбор роли в две колонки; остальные кнопки главного меню сохранены.
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        BlueButton("🔹 Покупатель", callback_data='create_role_buyer'),
        BlueButton("🔷 Продавец", callback_data='create_role_seller')
    )
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))

    bot.edit_message_caption(
        chat_id=chat_id,
        message_id=photo_message_ids[chat_id],
        caption="<b>🔹 СОЗДАНИЕ СДЕЛКИ</b>\n\n"
                "Кем вы будете в этой сделке?\n"
                "Выберите свою роль:",
        parse_mode='HTML',
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == 'create_role_buyer')
def create_role_buyer(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    user_data[chat_id] = {'creator_role': 'buyer', 'role': 'buyer'}
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        BlueButton("💎 TON", callback_data='deal_ton'),
        BlueButton("💳 Банковская карта", callback_data='deal_card'),
        BlueButton("⭐ Telegram Stars", callback_data='deal_stars'),
        BlueButton("🔹 В главное меню", callback_data='back_to_menu')
    )
    bot.edit_message_caption(
        chat_id=chat_id, message_id=photo_message_ids[chat_id],
        caption="<b>🔷 СОЗДАНИЕ СДЕЛКИ КАК ПОКУПАТЕЛЬ</b>\n\n"
                "Выберите способ оплаты, который будет указан в условиях сделки:",
        parse_mode='HTML', reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'create_role_seller')
def create_role_seller(call):
    bot.answer_callback_query(call.id)
    chat_id = call.message.chat.id
    user_data[chat_id] = {'creator_role': 'seller', 'role': 'seller'}
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        BlueButton("💎 TON-кошелёк", callback_data='deal_ton'),
        BlueButton("💳 Банковская карта", callback_data='deal_card'),
        BlueButton("⭐ Telegram Stars", callback_data='deal_stars'),
        BlueButton("🔹 В главное меню", callback_data='back_to_menu')
    )
    bot.edit_message_caption(
        chat_id=chat_id, message_id=photo_message_ids[chat_id],
        caption="<b>💠 РОЛЬ: ПРОДАВЕЦ</b>\n\nВыберите удобный способ получения оплаты:",
        parse_mode='HTML', reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'deal_ton')
def deal_ton(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    role = user_data.get(chat_id, {}).get('role', 'seller')
    creator_role = user_data.get(chat_id, {}).get('creator_role', role)
    if role == 'seller' and not data.get(str(user_id), {}).get('ton'):
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(BlueButton("📩 Управление реквизитами", callback_data='manage_details'))
        markup.add(BlueButton("🔹 Назад", callback_data='create_deal'))
        bot.answer_callback_query(call.id)
        bot.edit_message_caption(
            chat_id=chat_id, message_id=photo_message_ids[chat_id],
            caption="❌ <b>Сначала добавьте TON-кошелёк в разделе «Реквизиты».</b>",
            parse_mode='HTML', reply_markup=markup
        )
        return
    user_states[chat_id] = 'waiting_for_deal_amount'
    user_data.setdefault(chat_id, {}).update({
        'role': role, 'creator_role': creator_role,
        'currency': 'TON', 'payment_method': 'ton'
    })
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("💱 Изменить валюту", callback_data='change_currency'))
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))
    bot.answer_callback_query(call.id)
    bot.edit_message_caption(
        chat_id=chat_id, message_id=photo_message_ids[chat_id],
        caption="💼 <b>Создание сделки</b>\n\nВведите сумму TON, например: <code>5.5</code>\n"
                "<i>После фактической оплаты покупатель сможет отметить её для ручной проверки администратором.</i>",
        parse_mode='HTML', reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'deal_card')
def deal_card(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    role = user_data.get(chat_id, {}).get('role', 'seller')
    creator_role = user_data.get(chat_id, {}).get('creator_role', role)
    if role == 'seller' and not data.get(str(user_id), {}).get('card'):
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(BlueButton("📩 Управление реквизитами", callback_data='manage_details'))
        markup.add(BlueButton("🔹 Назад", callback_data='create_deal'))
        bot.answer_callback_query(call.id)
        bot.edit_message_caption(
            chat_id=chat_id, message_id=photo_message_ids[chat_id],
            caption="❌ <b>Сначала добавьте банковские реквизиты в разделе «Реквизиты».</b>",
            parse_mode='HTML', reply_markup=markup
        )
        return
    user_states[chat_id] = 'waiting_for_deal_amount'
    user_data.setdefault(chat_id, {}).update({
        'role': role, 'creator_role': creator_role,
        'currency': 'RUB', 'payment_method': 'card'
    })
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("💱 Изменить валюту", callback_data='change_currency'))
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))
    bot.answer_callback_query(call.id)
    bot.edit_message_caption(
        chat_id=chat_id, message_id=photo_message_ids[chat_id],
        caption="💼 <b>Создание сделки</b>\n\nВведите сумму в RUB, например: <code>1000</code>",
        parse_mode='HTML', reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'deal_stars')
def deal_stars(call):
    chat_id = call.message.chat.id
    role = user_data.get(chat_id, {}).get('role', 'seller')
    creator_role = user_data.get(chat_id, {}).get('creator_role', role)
    user_states[chat_id] = 'waiting_for_deal_amount'
    user_data.setdefault(chat_id, {}).update({
        'role': role, 'creator_role': creator_role,
        'currency': 'Stars', 'payment_method': 'stars'
    })
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))
    bot.answer_callback_query(call.id)
    bot.edit_message_caption(
        chat_id=chat_id, message_id=photo_message_ids[chat_id],
        caption="💼 <b>Создание сделки</b>\n\nВведите количество Stars, например: <code>100</code>\n"
                "<i>После фактической оплаты покупатель сможет отметить её для ручной проверки администратором.</i>",
        parse_mode='HTML', reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'change_currency')
def change_currency(call):
    chat_id = call.message.chat.id
    markup = types.InlineKeyboardMarkup(row_width=2)

    # Для сделки, создаваемой покупателем, выбирается только подпись единицы суммы.
    # Это не подключает новый способ оплаты и не выполняет конвертацию валют.
    if user_data.get(chat_id, {}).get('creator_role') == 'buyer':
        markup.add(
            BlueButton("TON 💎", callback_data='select_currency_TON'),
            BlueButton("Stars ⭐", callback_data='select_currency_Stars'),
            BlueButton("Рубли (RUB) 🇷🇺", callback_data='select_currency_RUB')
        )
    else:
        item1 = BlueButton("RUB 🇷🇺", callback_data='select_currency_RUB')
        item2 = BlueButton("UAH 🇺🇦", callback_data='select_currency_UAH')
        item3 = BlueButton("KZT 🇰🇿", callback_data='select_currency_KZT')
        item4 = BlueButton("BYN 🇧🇾", callback_data='select_currency_BYN')
        item5 = BlueButton("UZS 🇺🇿", callback_data='select_currency_UZS')
        item6 = BlueButton("KGS 🇰🇬", callback_data='select_currency_KGS')
        item7 = BlueButton("AZN 🇦🇿", callback_data='select_currency_AZN')
        item8 = BlueButton("TON 💎", callback_data='select_currency_TON')
        markup.add(item1, item2, item3, item4)
        markup.add(item5, item6, item7, item8)

    markup.add(BlueButton("🔹 Назад", callback_data='back_to_deal_amount'))
    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption="💱 <b>Выберите подпись валюты для суммы:</b>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('select_currency_'))
def select_currency(call):
    chat_id = call.message.chat.id
    currency = call.data.split('_', 2)[2]

    user_data[chat_id]['currency'] = currency

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = BlueButton("💱 Изменить валюту", callback_data='change_currency')
    item2 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
    markup.add(item1, item2)

    currency_label = {'TON': 'TON', 'Stars': 'Stars', 'RUB': 'рублей (RUB)'}.get(currency, currency)
    bot.edit_message_caption(chat_id=chat_id, message_id=photo_message_ids[chat_id],
                             caption=f"💼 <b>Создание сделки</b>\n\n"
                                     f"Введите сумму {currency_label} в формате: <code>100.5</code>\n\n"
                                     "<i>Выбор меняет только обозначение суммы, а не способ оплаты.</i>",
                             parse_mode='HTML', reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == 'back_to_deal_amount')
def back_to_deal_amount(call):
    chat_id = call.message.chat.id
    currency = user_data[chat_id]['currency']

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = BlueButton("💱 Изменить валюту", callback_data='change_currency')
    item2 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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


@bot.message_handler(func=lambda message: user_states.get(message.chat.id) == 'waiting_for_deal_description')
def process_deal_description(message):
    chat_id = message.chat.id
    description = (message.text or message.caption or '').strip()
    print(f"Получено описание сделки от {message.from_user.id}; тип={message.content_type}; длина={len(description)}")
    if not description:
        bot.send_message(chat_id, "Отправьте ссылку на NFT или текстовое описание.")
        return
    if len(description) > 1000:
        bot.send_message(chat_id, "Описание слишком длинное. Отправьте ссылку или текст до 1000 символов.")
        return

    state = user_data.get(chat_id)
    if not state or 'deal_amount' not in state:
        user_states.pop(chat_id, None)
        bot.send_message(chat_id, "Не удалось найти данные создания сделки. Начните создание заново.")
        return

    deal_code = generate_deal_code()
    creator_id = message.from_user.id
    creator_role = state.get('creator_role', 'seller')
    deal = {
        'seller_id': creator_id if creator_role != 'buyer' else None,
        'buyer_id': creator_id if creator_role == 'buyer' else None,
        'creator_id': creator_id,
        'creator_role': creator_role,
        'amount': state['deal_amount'],
        'currency': state.get('currency', 'TON'),
        'payment_method': state.get('payment_method'),
        'description': description,
        'status': 'open',
        'created_at': datetime.now().isoformat()
    }
    orders[deal_code] = deal
    save_data(orders, ORDERS_FILE)
    user_states.pop(chat_id, None)

    bot_username = bot.get_me().username
    deal_link = f"https://t.me/{bot_username}?start={deal_code}"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(BlueButton("🔗 Открыть сделку", url=deal_link))
    markup.add(BlueButton("🔹 В главное меню", callback_data='back_to_menu'))

    bot.send_message(
        chat_id,
        "<b>✅ Сделка создана!</b>\n\n"
        f"<b>Код:</b> <code>{deal_code}</code>\n"
        f"<b>Сумма:</b> <code>{deal['amount']} {amount_currency_label(deal['currency'])}</code>\n"
        f"<b>Описание:</b> {__import__('html').escape(description)}\n\n"
        "Отправьте второму участнику ссылку ниже, чтобы он подключился к сделке:\n"
        f"<code>{deal_link}</code>",
        parse_mode='HTML',
        reply_markup=markup,
        disable_web_page_preview=True
    )
    log_to_channel(
        "🆕 <b>Создана сделка</b>\n"
        f"Код: <code>#{deal_code}</code>\n"
        f"Создатель: <code>{creator_id}</code>\n"
        f"Роль: <code>{creator_role}</code>\n"
        f"Сумма: <code>{deal['amount']} {amount_currency_label(deal['currency'])}</code>\n"
        f"Описание: {__import__('html').escape(description)}"
    )


def send_deal_info(chat_id, deal_code, user_id, deal):
    buyer_id = deal.get('buyer_id')
    seller_id = deal.get('seller_id')
    is_buyer = buyer_id is not None and str(user_id) == str(buyer_id)
    other_id = seller_id if is_buyer else buyer_id
    other_role = 'продавец' if is_buyer else 'покупатель'
    try:
        other_username = (bot.get_chat(other_id).username or "Нет username") if other_id else "Ещё не присоединился"
    except Exception:
        other_username = "Недоступно"

    import html
    description_raw = str(deal.get('description', '—'))
    description = html.escape(description_raw)
    nft_url = next(
        (line.strip() for line in description_raw.splitlines()
         if line.strip().startswith(("https://t.me/nft/", "http://t.me/nft/"))),
        ""
    )
    if nft_url:
        description = f'<a href="{html.escape(nft_url, quote=True)}">Открыть NFT</a>\n{html.escape(nft_url)}'

    amount = html.escape(str(deal.get('amount', '—')))
    currency = html.escape(str(deal.get('currency', '')))
    method_value = deal.get('payment_method')
    method_labels = {'ton': 'TON', 'card': 'Банковская карта', 'stars': 'Telegram Stars'}
    method = html.escape(method_labels.get(method_value, str(method_value or 'Не указан')))
    message_text = (
        f"🔷 <b>Информация о сделке #{html.escape(str(deal_code))}</b>\n\n"
        f"👤 <b>Ваша роль:</b> {'покупатель' if is_buyer else 'продавец'}\n"
        f"👤 <b>{other_role.capitalize()}:</b> {html.escape(str(other_username))}\n"
        f"🖼️ <b>Предмет сделки:</b> {description}\n"
        f"💰 <b>Сумма:</b> <code>{amount} {currency}</code>\n"
        f"💳 <b>Способ оплаты:</b> {method}\n"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    if is_buyer:
        seller_data = data.get(str(seller_id), {}) if seller_id else {}
        if method_value == 'card':
            requisites = seller_data.get('card')
            label = 'Реквизиты карты продавца'
        elif method_value == 'ton':
            requisites = seller_data.get('ton')
            label = 'TON-кошелёк продавца'
        else:
            requisites = None
            label = 'Реквизиты для Stars'
        if method_value in ('card', 'ton'):
            if requisites:
                message_text += f"\n💠 <b>{label}:</b> <code>{html.escape(str(requisites))}</code>"
            else:
                message_text += f"\n⚠️ <b>{label} не указаны.</b> Не переводите средства, пока не получите и не проверите реквизиты."
        else:
            message_text += "\n⚠️ Согласуйте с продавцом точный способ передачи Stars."
        if deal.get('status') == 'open':
            message_text += (
                "\n\nПосле фактической оплаты нажмите кнопку ниже. "
                "Это только уведомит администратора: бот не принимает и не списывает средства. "
                "Администратор проверит поступление вручную."
            )
            markup.add(BlueButton("✅ Я оплатил", callback_data=f"confirm_payment_{deal_code}"))
        elif deal.get('status') == 'paid':
            message_text += "\n\n⏳ Заявка об оплате отправлена. Ожидается ручная проверка администратора."
        elif deal.get('status') == 'confirmed_payment':
            message_text += "\n\n✅ Оплата подтверждена администратором. Ожидайте дальнейших действий."
    else:
        if deal.get('status') == 'paid':
            message_text += "\n\n⏳ Покупатель заявил об оплате. Ожидается проверка администратора."
        elif deal.get('status') == 'confirmed_payment':
            message_text += "\n\n✅ Оплата подтверждена. Продавцу отправлена инструкция по передаче NFT."
        else:
            message_text += "\n\nПроверьте описание и условия сделки."
    markup.add(BlueButton("🔄 Обновить информацию", callback_data=f"refresh_deal_{deal_code}"))
    sent = bot.send_message(chat_id, message_text, parse_mode='HTML', reply_markup=markup, disable_web_page_preview=False)
    deal_message_id[chat_id] = sent.message_id


def handle_deal_start(message, deal_code, user_id):
    chat_id = message.chat.id
    deal = orders.get(deal_code)
    if not deal:
        bot.send_message(chat_id, "❌ Сделка не найдена или ссылка устарела.")
        return

    creator_id = deal.get('creator_id')
    if str(user_id) == str(creator_id):
        bot.send_message(chat_id, "Это ваша сделка. Отправьте ссылку второму участнику.")
        return
    if deal.get('status') != 'open':
        bot.send_message(chat_id, "Эта сделка уже закрыта или участник уже подключён.")
        return

    if deal.get('creator_role') == 'buyer':
        if deal.get('seller_id'):
            bot.send_message(chat_id, "К сделке уже подключён продавец.")
            return
        method = deal.get('payment_method')
        seller_data = data.get(str(user_id), {})
        if method == 'ton' and not seller_data.get('ton'):
            bot.send_message(chat_id, "Чтобы присоединиться продавцом, сначала добавьте TON-кошелёк в разделе «Реквизиты».")
            return
        if method == 'card' and not seller_data.get('card'):
            bot.send_message(chat_id, "Чтобы присоединиться продавцом, сначала добавьте банковские реквизиты в разделе «Реквизиты».")
            return
        deal['seller_id'] = user_id
        participant_role = "продавец"
    else:
        if deal.get('buyer_id'):
            bot.send_message(chat_id, "К сделке уже подключён покупатель.")
            return
        deal['buyer_id'] = user_id
        participant_role = "покупатель"

    deal['joined_at'] = datetime.now().isoformat()
    save_data(orders, ORDERS_FILE)
    send_deal_info(chat_id, deal_code, user_id, deal)
    if creator_id:
        send_deal_info(creator_id, deal_code, creator_id, deal)
    log_to_channel(
        f"🤝 <b>Участник присоединился к сделке</b>\n"
        f"<b>Сделка:</b> <code>#{deal_code}</code>\n"
        f"<b>Новая роль:</b> {participant_role}\n"
        f"<b>ID участника:</b> <code>{user_id}</code>"
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith('refresh_deal_'))
def refresh_deal_info(call):
    deal_code = call.data[len('refresh_deal_'):]
    deal = orders.get(deal_code)
    if not deal:
        bot.answer_callback_query(call.id, "Сделка не найдена.", show_alert=True)
        return
    if str(call.from_user.id) not in (str(deal.get('buyer_id')), str(deal.get('seller_id'))):
        bot.answer_callback_query(call.id, "Вы не участник этой сделки.", show_alert=True)
        return
    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except Exception:
        pass
    send_deal_info(call.message.chat.id, deal_code, call.from_user.id, deal)
    bot.answer_callback_query(call.id, "Информация обновлена")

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
        item_confirm_payment = BlueButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_by_admin_{deal_code}")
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
        if deal.get('status') not in ('paid', 'payment_check_requested'):
            bot.answer_callback_query(call.id, "Запрос уже обработан или сделка не ожидает проверки.", show_alert=True)
            return

        orders[deal_code]['status'] = 'confirmed_payment'
        orders[deal_code].pop('payment_previous_status', None)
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
        recipient_id = 8754670802
        seller_message = f"✅ Оплата подтверждена для сделки {deal_code}.\n\n" \
                         f"<b>Сумма:</b> <code>{deal['amount']} {amount_currency_label(deal['currency'])}</code>\n" \
                         f"<b>Описание:</b> {__import__('html').escape(str(deal.get('description', '—')))}\n\n" \
                         f"❗️ <b>Передайте NFT получателю Gift Garant:</b>\n" \
                         f"<a href=\"tg://user?id={recipient_id}\">Открыть аккаунт получателя</a>.\n\n" \
                         f"После фактической передачи подтвердите действие кнопкой ниже."
        
        markup = types.InlineKeyboardMarkup(row_width=2)
        item_recipient = BlueButton("🎁 Перейти к получателю NFT", url="tg://user?id=8754670802")
        item_confirm_send = BlueButton("✅ Я отправил подарок", callback_data=f"confirm_send_{deal_code}")
        markup.add(item_recipient)
        markup.add(item_confirm_send)
        bot.send_message(seller_id, seller_message, reply_markup=markup, parse_mode='HTML')

        # Уведомление покупателю
        if buyer_id:
            buyer_message = f"💳 <b>Оплата по сделке #{deal_code} подтверждена.</b>\n" \
                            f"<b>Продавец:</b> @{seller_username}\n" \
                            f"<b>Сумма:</b> <code>{deal['amount']} {amount_currency_label(deal['currency'])}</code>\n" \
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
            item_confirm_send = BlueButton("✅ Подтвердить отправку", callback_data=f"confirm_send_{deal_code}")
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
        item_support = BlueButton("🔹 Тех. Поддержка", url="https://t.me/giftgarantotcdeals")
        markup_seller.add(item_support)
        bot.send_message(chat_id, seller_message, reply_markup=markup_seller, parse_mode='HTML')

        # Уведомление покупателю (админу) в HTML-формате
        admin_message = f"🎁 Продавец подтвердил отправку подарка для сделки <b>#{deal_code}</b>.\nПожалуйста, подтвердите получение."
        markup_buyer = types.InlineKeyboardMarkup(row_width=1)
        item_confirm_receive = BlueButton("✅ Подтвердить получение", callback_data=f"confirm_receive_{deal_code}")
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


@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_payment_'))
def confirm_payment(call):
    deal_code = call.data[len('confirm_payment_'):]
    deal = orders.get(deal_code)
    if not deal:
        bot.answer_callback_query(call.id, "Сделка не найдена.", show_alert=True)
        return
    if str(call.from_user.id) != str(deal.get('buyer_id')):
        bot.answer_callback_query(call.id, "Отметить оплату может только покупатель.", show_alert=True)
        return
    if deal.get('status') != 'open':
        bot.answer_callback_query(call.id, "Сделка уже оплачена или закрыта.", show_alert=True)
        return
    if not deal.get('seller_id'):
        bot.answer_callback_query(call.id, "Сначала дождитесь подключения продавца.", show_alert=True)
        return

    deal['status'] = 'paid'
    deal['buyer_claimed_payment_at'] = datetime.now().isoformat()
    save_data(orders, ORDERS_FILE)
    amount = deal.get('amount', '—')
    currency = amount_currency_label(deal.get('currency', ''))
    description = __import__('html').escape(str(deal.get('description', '—')))
    admin_markup = types.InlineKeyboardMarkup(row_width=1)
    admin_markup.add(BlueButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_by_admin_{deal_code}"))
    admin_text = (
        f"💳 <b>Проверка оплаты — сделка #{deal_code}</b>\n\n"
        f"<b>Покупатель ID:</b> <code>{deal.get('buyer_id')}</code>\n"
        f"<b>Продавец ID:</b> <code>{deal.get('seller_id')}</code>\n"
        f"<b>Сумма:</b> <code>{amount} {currency}</code>\n"
        f"<b>Описание:</b> {description}\n\n"
        "Проверьте фактическое поступление средств вручную. Подтверждайте только после проверки."
    )
    delivered = False
    for admin_id in ADMINS:
        try:
            bot.send_message(admin_id, admin_text, parse_mode='HTML', reply_markup=admin_markup)
            delivered = True
        except Exception as exc:
            print(f"Не удалось уведомить администратора {admin_id}: {exc}")
    bot.answer_callback_query(call.id, "Заявка отправлена администратору.")
    try:
        bot.edit_message_text(
            "⏳ <b>Заявка об оплате отправлена.</b>\nАдминистратор должен вручную проверить фактическое поступление средств.",
            chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode='HTML'
        )
    except Exception:
        bot.send_message(call.message.chat.id, "⏳ Заявка об оплате отправлена на ручную проверку.")
    try:
        bot.send_message(deal.get('seller_id'), f"⏳ Покупатель заявил об оплате сделки #{deal_code}. Ожидается проверка администратора.")
    except Exception:
        pass
    log_to_channel(
        f"💳 <b>Покупатель заявил об оплате</b>\n"
        f"<b>Сделка:</b> <code>#{deal_code}</code>\n"
        f"<b>Покупатель:</b> <code>{deal.get('buyer_id')}</code>\n"
        f"<b>Продавец:</b> <code>{deal.get('seller_id')}</code>\n"
        f"<b>Уведомление админам доставлено:</b> {'да' if delivered else 'нет'}"
    )


@bot.message_handler(commands=['info_deal'])
@admin_only
def info_deal_command(message):
    parts = (message.text or '').split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /info_deal КОД_СДЕЛКИ")
        return
    deal_code = parts[1].lstrip('#')
    deal = orders.get(deal_code)
    if not deal:
        bot.send_message(message.chat.id, "Сделка не найдена.")
        return
    status_names = {
        'open': 'Открыта',
        'paid': 'Покупатель заявил об оплате — ожидает проверки',
        'confirmed_payment': 'Оплата подтверждена',
        'seller_claimed_transfer': 'Продавец заявил о передаче NFT',
        'completed': 'Завершена'
    }
    text_value = (
        f"🔷 <b>Информация о сделке #{deal_code}</b>\n\n"
        f"<b>Статус:</b> {status_names.get(deal.get('status'), deal.get('status', 'неизвестен'))}\n"
        f"<b>Создатель:</b> <code>{deal.get('creator_id', '—')}</code> ({deal.get('creator_role', '—')})\n"
        f"<b>Покупатель:</b> <code>{deal.get('buyer_id') or 'не подключился'}</code>\n"
        f"<b>Продавец:</b> <code>{deal.get('seller_id') or 'не подключился'}</code>\n"
        f"<b>Описание:</b> {__import__('html').escape(str(deal.get('description', '—')))}\n"
        f"<b>Сумма:</b> <code>{deal.get('amount', '—')} {amount_currency_label(deal.get('currency', ''))}</code>\n"
        f"<b>Способ оплаты:</b> <code>{deal.get('payment_method') or 'не указан'}</code>\n"
        f"<b>Создана:</b> <code>{deal.get('created_at', '—')}</code>"
    )
    markup = types.InlineKeyboardMarkup(row_width=1)
    if deal.get('status') == 'paid':
        markup.add(BlueButton("✅ Подтвердить оплату", callback_data=f"confirm_payment_by_admin_{deal_code}"))
    bot.send_message(message.chat.id, text_value, parse_mode='HTML', reply_markup=markup)


@bot.message_handler(commands=['add_admin'])
@main_admin_only
def add_admin_command(message):
    parts = (message.text or '').split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /add_admin TELEGRAM_ID")
        return
    try:
        new_admin_id = int(parts[1])
        if new_admin_id <= 0:
            raise ValueError()
    except ValueError:
        bot.send_message(message.chat.id, "Укажите корректный числовой Telegram ID.")
        return
    if new_admin_id in ADMINS or new_admin_id in OWNERS:
        bot.send_message(message.chat.id, "Этот пользователь уже является администратором или владельцем.")
        return
    ADMINS.append(new_admin_id)
    save_data(ADMINS, 'admins.json')
    bot.send_message(message.chat.id, f"✅ Администратор <code>{new_admin_id}</code> добавлен.\n\n{get_admins_list()}", parse_mode='HTML')


@bot.message_handler(commands=['del_admin'])
@main_admin_only
def del_admin_command(message):
    parts = (message.text or '').split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /del_admin TELEGRAM_ID")
        return
    try:
        target_id = int(parts[1])
    except ValueError:
        bot.send_message(message.chat.id, "Укажите корректный числовой Telegram ID.")
        return
    if target_id in OWNERS:
        bot.send_message(message.chat.id, "Нельзя удалить владельца.")
        return
    if target_id not in ADMINS:
        bot.send_message(message.chat.id, "Этот пользователь не найден в списке администраторов.")
        return
    ADMINS.remove(target_id)
    save_data(ADMINS, 'admins.json')
    bot.send_message(message.chat.id, f"✅ Администратор <code>{target_id}</code> удалён.\n\n{get_admins_list()}", parse_mode='HTML')


@bot.message_handler(commands=['set_my_deals'])
@admin_only
def set_my_deals_command(message):
    parts = (message.text or '').split()
    if len(parts) < 2:
        bot.send_message(message.chat.id, "Использование: /set_my_deals ЧИСЛО")
        return
    try:
        count = int(parts[1])
        if count < 0 or count > 1000000:
            raise ValueError()
    except ValueError:
        bot.send_message(message.chat.id, "Укажите целое число от 0 до 1000000.")
        return
    user_id = str(message.from_user.id)
    data.setdefault(user_id, {'successful_deals': 0})
    previous = int(data[user_id].get('successful_deals', 0) or 0)
    data[user_id]['successful_deals'] = count
    data[user_id]['successful_deals_adjustment'] = {
        'previous': previous, 'new': count, 'by': message.from_user.id,
        'at': datetime.now().isoformat(), 'note': 'admin_manual_adjustment'
    }
    save_data(data, 'data.json')
    bot.send_message(message.chat.id, f"✅ Ваш счётчик успешных сделок скорректирован: {previous} → {count}.")


@bot.callback_query_handler(func=lambda call: call.data == 'exchange')
def exchange_menu(call):
    chat_id = call.message.chat.id

    markup = types.InlineKeyboardMarkup(row_width=1)
    item1 = BlueButton("💎 TON -> RUB 🇷🇺 (306.94)", callback_data='exchange_RUB')
    item2 = BlueButton("💎 TON -> UAH 🇺🇦 (151.79)", callback_data='exchange_UAH')
    item3 = BlueButton("💎 TON -> KZT 🇰🇿 (1835.68)", callback_data='exchange_KZT')
    item4 = BlueButton("💎 TON -> BYN 🇧🇾 (11.95)", callback_data='exchange_BYN')
    item5 = BlueButton("💎 TON -> UZS 🇺🇿 (47210.63)", callback_data='exchange_UZS')
    item6 = BlueButton("💎 TON -> KGS 🇰🇬 (312.59)", callback_data='exchange_KGS')
    item7 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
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
    item1 = BlueButton("Начать обмен 💱", callback_data=f'start_exchange_{currency}')
    item2 = BlueButton("🔹 В главное меню", callback_data='back_to_menu')
    markup.add(item1, item2)
if __name__ == "__main__":
    print("Gift Delik запущен")
    bot.infinity_polling(skip_pending=True)
