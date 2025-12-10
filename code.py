import logging
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

# Настройка логов
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
BOT_TOKEN = "8441748623:AAHuOLEqFIRVjwGioHX4gfJ_zGWbAG0N6HY"
ADMIN_IDS = [8496451328, 5074245592]
ADMIN_NAMES = {
    8496451328: "Администратор #1",
    5074245592: "Администратор #2"
}

# Состояния
(
    MAIN_MENU,
    AWAIT_CATEGORY,
    AWAIT_TICKET_TEXT,
    AWAIT_TICKET_PHOTO,
    ADMIN_TICKET_CHAT,
    USER_TICKET_CHAT,
    RATING
) = range(7)

# Базы данных
tickets = {}
ticket_counter = 1
active_admin_tickets = {}
user_active_tickets = {}
admin_ratings = {}
ticket_categories = [
    "📚 Учебный процесс",
    "🏫 Инфраструктура школы",
    "🍎 Питание",
    "🎨 Внеурочная деятельность",
    "📋 Организационные вопросы",
    "💡 Другое"
]

# Клавиатуры
def get_user_main_keyboard():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📝 Создать тикет")],
        [KeyboardButton("📂 Мои тикеты"), KeyboardButton("ℹ️ О проекте")]
    ], resize_keyboard=True)

def get_user_chat_keyboard():
    """Клавиатура для пользователя в чате тикета"""
    return ReplyKeyboardMarkup([
        [KeyboardButton("❌ Закрыть тикет")],
        [KeyboardButton("🔙 Выйти из чата")]
    ], resize_keyboard=True)

def get_admin_main_keyboard():
    return ReplyKeyboardMarkup([
        [KeyboardButton("📂 Активные тикеты")],
        [KeyboardButton("📊 Статистика"), KeyboardButton("⭐ Рейтинг")],
        [KeyboardButton("🔙 Выйти из режима админа")]
    ], resize_keyboard=True)

def get_admin_chat_keyboard():
    """Клавиатура для администратора в чате тикета"""
    return ReplyKeyboardMarkup([
        [KeyboardButton("🔒 Закрыть тикет")],
        [KeyboardButton("🔙 Выйти из чата")]
    ], resize_keyboard=True)

def get_categories_keyboard():
    keyboard = []
    for i in range(0, len(ticket_categories), 2):
        row = []
        row.append(KeyboardButton(ticket_categories[i]))
        if i + 1 < len(ticket_categories):
            row.append(KeyboardButton(ticket_categories[i + 1]))
        keyboard.append(row)
    keyboard.append([KeyboardButton("❌ Отмена")])
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_rating_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⭐ 1", callback_data="rate_1"),
         InlineKeyboardButton("⭐⭐ 2", callback_data="rate_2"),
         InlineKeyboardButton("⭐⭐⭐ 3", callback_data="rate_3")],
        [InlineKeyboardButton("⭐⭐⭐⭐ 4", callback_data="rate_4"),
         InlineKeyboardButton("⭐⭐⭐⭐⭐ 5", callback_data="rate_5")],
        [InlineKeyboardButton("❌ Пропустить", callback_data="rate_skip")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    welcome_text = """
🎓 *Добро пожаловать в "Предложку 7 школы"!*

*Система тикетов для предложений и вопросов:*
• 📝 Создавайте тикеты по разным категориям
• 💬 Общайтесь с администрацией
• 📎 Прикрепляйте фотографии
• ⭐ Оценивайте работу администраторов
"""
    
    if user.id in ADMIN_IDS:
        context.user_data['is_admin'] = True
        await update.message.reply_text(
            f"👨‍💼 *Панель администратора*\n\n{welcome_text}",
            reply_markup=get_admin_main_keyboard(),
            parse_mode='Markdown'
        )
        return MAIN_MENU
    else:
        context.user_data['is_admin'] = False
        await update.message.reply_text(
            welcome_text,
            reply_markup=get_user_main_keyboard(),
            parse_mode='Markdown'
        )
        return MAIN_MENU

async def handle_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    
    if user_id in ADMIN_IDS:
        if text == "🔙 Выйти из режима админа":
            context.user_data['is_admin'] = False
            await update.message.reply_text(
                "✅ Переключение в режим пользователя",
                reply_markup=get_user_main_keyboard()
            )
            return MAIN_MENU
        elif text == "🔙 Выйти из чата":
            # Выход из чата тикета для администратора
            if 'current_ticket' in context.user_data:
                ticket_id = context.user_data['current_ticket']
                if ticket_id in tickets and tickets[ticket_id].get('admin_id') == user_id:
                    tickets[ticket_id]['admin_id'] = None
                    if user_id in active_admin_tickets:
                        del active_admin_tickets[user_id]
                
                context.user_data.pop('current_ticket', None)
                context.user_data.pop('current_ticket_admin', None)
            
            await update.message.reply_text(
                "✅ Вы вышли из чата тикета",
                reply_markup=get_admin_main_keyboard()
            )
            return MAIN_MENU
        return await handle_admin_actions(update, context)
    else:
        if text == "🔙 Выйти из чата":
            # Выход из чата тикета для пользователя
            context.user_data.pop('current_ticket', None)
            context.user_data.pop('current_ticket_user', None)
            
            await update.message.reply_text(
                "✅ Вы вышли из чата тикета",
                reply_markup=get_user_main_keyboard()
            )
            return MAIN_MENU
        return await handle_user_actions(update, context)

async def handle_user_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    
    if text == "📝 Создать тикет":
        if user_id in user_active_tickets:
            ticket_id = user_active_tickets[user_id]
            await update.message.reply_text(
                f"⚠️ У вас уже есть активный тикет {ticket_id}.\nСначала закройте текущий тикет.",
                reply_markup=get_user_main_keyboard()
            )
            return MAIN_MENU
        
        await update.message.reply_text(
            "📝 *Создание нового тикета*\n\nВыберите категорию:",
            reply_markup=get_categories_keyboard(),
            parse_mode='Markdown'
        )
        return AWAIT_CATEGORY
    
    elif text == "📂 Мои тикеты":
        user_tickets = []
        for ticket_id, ticket in tickets.items():
            if ticket["user_id"] == user_id:
                user_tickets.append((ticket_id, ticket))
        
        if not user_tickets:
            await update.message.reply_text(
                "📭 У вас пока нет тикетов.\nСоздайте свой первый тикет!",
                reply_markup=get_user_main_keyboard()
            )
            return MAIN_MENU
        
        await update.message.reply_text(
            f"📋 *Ваши тикеты ({len(user_tickets)}):*",
            parse_mode='Markdown'
        )
        
        for ticket_id, ticket in user_tickets[-10:]:
            status_emoji = "🟢" if ticket["status"] == "open" else "🔴"
            response = f"{status_emoji} *{ticket_id}*\n"
            response += f"Категория: {ticket['category']}\n"
            response += f"Статус: {ticket['status']}\n"
            response += f"Сообщений: {len(ticket['messages'])}\n"
            
            if ticket["status"] == "open":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("💬 Перейти в чат", callback_data=f"user_open_{ticket_id}")],
                    [InlineKeyboardButton("❌ Закрыть тикет", callback_data=f"user_close_{ticket_id}")]
                ])
            else:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Посмотреть историю", callback_data=f"user_view_{ticket_id}")]
                ])
            
            await update.message.reply_text(
                response,
                reply_markup=keyboard,
                parse_mode='Markdown'
            )
        
        return MAIN_MENU
    
    elif text == "ℹ️ О проекте":
        about_text = """
*📚 О проекте "Предложка 7 школы"*

*Система тикетов:*
1. Создаете тикет с предложением
2. Выбираете категорию
3. Администрация получает уведомление
4. Общаетесь в чате тикета
5. После решения - закрываете тикет
6. Оцениваете работу администратора
"""
        await update.message.reply_text(
            about_text,
            reply_markup=get_user_main_keyboard(),
            parse_mode='Markdown'
        )
        return MAIN_MENU
    
    return MAIN_MENU

async def handle_admin_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    admin_id = update.effective_user.id
    
    if text == "📂 Активные тикеты":
        active_tickets = [(ticket_id, ticket) for ticket_id, ticket in tickets.items() if ticket["status"] == "open"]
        
        if not active_tickets:
            await update.message.reply_text(
                "✅ Нет активных тикетов.\nВсе обращения обработаны!",
                reply_markup=get_admin_main_keyboard()
            )
            return MAIN_MENU
        
        await update.message.reply_text(
            f"📂 *Активные тикеты ({len(active_tickets)}):*",
            parse_mode='Markdown'
        )
        
        for ticket_id, ticket in active_tickets[:10]:
            ticket_text = (
                f"🔹 *{ticket_id}*\n"
                f"👤 Пользователь ID: {ticket['user_id']}\n"
                f"📁 {ticket['category']}\n"
                f"📝 {ticket['text'][:50]}..."
            )
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Ответить", callback_data=f"admin_reply_{ticket_id}")],
                [InlineKeyboardButton("🔒 Закрыть тикет", callback_data=f"admin_close_{ticket_id}")]
            ])
            
            await update.message.reply_text(
                ticket_text,
                reply_markup=keyboard,
                parse_mode='Markdown'
            )
        
        return MAIN_MENU
    
    elif text == "📊 Статистика":
        total = len(tickets)
        open_tickets = len([t for t in tickets.values() if t["status"] == "open"])
        closed_tickets = total - open_tickets
        
        stats_text = f"📊 *Статистика тикетов*\n\n"
        stats_text += f"• Всего тикетов: {total}\n"
        stats_text += f"• Открытых: {open_tickets}\n"
        stats_text += f"• Закрытых: {closed_tickets}\n"
        
        await update.message.reply_text(
            stats_text,
            reply_markup=get_admin_main_keyboard(),
            parse_mode='Markdown'
        )
        return MAIN_MENU
    
    elif text == "⭐ Рейтинг":
        if not admin_ratings:
            await update.message.reply_text(
                "📊 Рейтинги ещё не сформированы.",
                reply_markup=get_admin_main_keyboard()
            )
            return MAIN_MENU
        
        ratings_text = "*⭐ Рейтинг администраторов:*\n\n"
        
        for admin_id, rating_data in admin_ratings.items():
            admin_name = ADMIN_NAMES.get(admin_id, f"Админ ID: {admin_id}")
            avg = rating_data["total"] / rating_data["count"]
            ratings_text += f"• *{admin_name}*: {avg:.1f}/5.0 ({rating_data['count']} оценок)\n"
        
        await update.message.reply_text(
            ratings_text,
            reply_markup=get_admin_main_keyboard(),
            parse_mode='Markdown'
        )
        return MAIN_MENU
    
    return MAIN_MENU

async def handle_category_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "❌ Отмена":
        await update.message.reply_text(
            "❌ Создание тикета отменено.",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    if text in ticket_categories:
        context.user_data['new_ticket'] = {'category': text}
        await update.message.reply_text(
            f"✅ *Категория выбрана: {text}*\n\nТеперь опишите ваше предложение:",
            reply_markup=ReplyKeyboardMarkup([[KeyboardButton("❌ Отмена")]], resize_keyboard=True),
            parse_mode='Markdown'
        )
        return AWAIT_TICKET_TEXT
    
    await update.message.reply_text(
        "❌ Пожалуйста, выберите категорию из списка.",
        reply_markup=get_categories_keyboard()
    )
    return AWAIT_CATEGORY

async def handle_ticket_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    
    if text == "❌ Отмена":
        await update.message.reply_text(
            "❌ Создание тикета отменено.",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    context.user_data['new_ticket']['text'] = text
    
    await update.message.reply_text(
        "✅ *Текст сохранен!*\n\nХотите прикрепить фото к тикету?\nОтправьте фото или нажмите '✅ Без фото'",
        reply_markup=ReplyKeyboardMarkup([
            [KeyboardButton("✅ Без фото")],
            [KeyboardButton("❌ Отмена")]
        ], resize_keyboard=True),
        parse_mode='Markdown'
    )
    
    return AWAIT_TICKET_PHOTO

async def handle_ticket_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text:
        text = update.message.text
    else:
        text = ""
    
    if text == "❌ Отмена":
        await update.message.reply_text(
            "❌ Создание тикета отменено.",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    if 'photos' not in context.user_data['new_ticket']:
        context.user_data['new_ticket']['photos'] = []
    
    if update.message.photo:
        photo = update.message.photo[-1].file_id
        context.user_data['new_ticket']['photos'].append(photo)
        
        await update.message.reply_text(
            f"📎 Фото добавлено ({len(context.user_data['new_ticket']['photos'])} шт.)\nМожете добавить ещё или нажмите '✅ Готово'",
            reply_markup=ReplyKeyboardMarkup([
                [KeyboardButton("✅ Готово")],
                [KeyboardButton("❌ Отмена")]
            ], resize_keyboard=True)
        )
        return AWAIT_TICKET_PHOTO
    
    if text in ["✅ Без фото", "✅ Готово"]:
        global ticket_counter
        user_id = update.effective_user.id
        ticket_id = f"T-{ticket_counter:04d}"
        ticket_counter += 1
        
        ticket_data = context.user_data['new_ticket']
        
        tickets[ticket_id] = {
            "user_id": user_id,
            "category": ticket_data['category'],
            "text": ticket_data['text'],
            "photos": ticket_data.get('photos', []),
            "status": "open",
            "messages": [{"from": "user", "text": ticket_data['text'], "time": update.message.date}],
            "admin_id": None,
            "created_at": update.message.date.strftime("%d.%m.%Y %H:%M"),
            "rating": None
        }
        
        user_active_tickets[user_id] = ticket_id
        
        await notify_admins_about_new_ticket(context, ticket_id, user_id)
        
        await update.message.reply_text(
            f"🎉 *Тикет успешно создан!*\n\n"
            f"📋 ID тикета: {ticket_id}\n"
            f"📁 Категория: {ticket_data['category']}\n\n"
            "Администрация уведомлена. Ожидайте ответа!\n"
            "Вы можете перейти в чат тикета или закрыть его через кнопки ниже:",
            reply_markup=get_user_chat_keyboard(),
            parse_mode='Markdown'
        )
        
        # Сохраняем информацию о текущем тикете
        context.user_data['current_ticket'] = ticket_id
        context.user_data['current_ticket_user'] = user_id
        
        context.user_data.pop('new_ticket', None)
        return USER_TICKET_CHAT
    
    return AWAIT_TICKET_PHOTO

async def notify_admins_about_new_ticket(context, ticket_id, user_id):
    ticket = tickets[ticket_id]
    
    for admin_id in ADMIN_IDS:
        try:
            notification = (
                f"📩 *НОВЫЙ ТИКЕТ {ticket_id}*\n\n"
                f"👤 От: Пользователь ID: {user_id}\n"
                f"📁 Категория: {ticket['category']}\n"
                f"🕐 Время: {ticket['created_at']}\n\n"
                f"📝 Сообщение:\n{ticket['text']}"
            )
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Ответить", callback_data=f"admin_reply_{ticket_id}")],
                [InlineKeyboardButton("🔒 Закрыть тикет", callback_data=f"admin_close_{ticket_id}")]
            ])
            
            await context.bot.send_message(
                chat_id=admin_id,
                text=notification,
                reply_markup=keyboard,
                parse_mode='Markdown'
            )
                
        except Exception as e:
            logger.error(f"Ошибка уведомления админа {admin_id}: {e}")

async def admin_reply_to_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    ticket_id = query.data.split('_')[2]
    admin_id = update.effective_user.id
    
    if ticket_id not in tickets:
        await query.edit_message_text("❌ Тикет не найден!")
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["status"] == "closed":
        await query.edit_message_text("❌ Тикет уже закрыт!")
        return MAIN_MENU
    
    # Назначаем администратора тикету
    ticket["admin_id"] = admin_id
    active_admin_tickets[admin_id] = ticket_id
    context.user_data['current_ticket'] = ticket_id
    context.user_data['current_ticket_admin'] = admin_id
    
    # Получаем историю сообщений
    history = await get_ticket_history(ticket_id)
    
    await query.edit_message_text(f"✅ Вы перешли в чат тикета {ticket_id}")
    
    # Отправляем администратору сообщение для чата
    await context.bot.send_message(
        chat_id=admin_id,
        text=f"💬 *Чат тикета {ticket_id}*\n\n{history}\n\n"
             "✏️ *Теперь вы в чате. Отправляйте сообщения - они будут пересылаться пользователю.*",
        reply_markup=get_admin_chat_keyboard(),
        parse_mode='Markdown'
    )
    
    # Уведомляем пользователя
    user_id = ticket["user_id"]
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"👨‍💼 *{admin_name} подключился к вашему тикету {ticket_id}!*\n"
                 "Теперь вы можете общаться в чате. Отправляйте сообщения - они будут пересылаться администратору.",
            parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"Ошибка уведомления пользователя: {e}")
    
    return ADMIN_TICKET_CHAT

async def user_open_ticket_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    ticket_id = query.data.split('_')[2]
    user_id = update.effective_user.id
    
    if ticket_id not in tickets:
        await query.edit_message_text("❌ Тикет не найден!")
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["user_id"] != user_id:
        await query.edit_message_text("❌ Это не ваш тикет!")
        return MAIN_MENU
    
    if ticket["status"] == "closed":
        await query.edit_message_text("❌ Тикет уже закрыт!")
        return MAIN_MENU
    
    context.user_data['current_ticket'] = ticket_id
    context.user_data['current_ticket_user'] = user_id
    
    # Получаем историю сообщений
    history = await get_ticket_history_for_user(ticket_id)
    
    await query.edit_message_text(f"✅ Переход в чат тикета...")
    
    await context.bot.send_message(
        chat_id=user_id,
        text=f"💬 *Чат тикета {ticket_id}*\n\n{history}\n\n"
             "✏️ *Теперь вы в чате. Отправляйте сообщения - они будут пересылаться администратору.*",
        reply_markup=get_user_chat_keyboard(),
        parse_mode='Markdown'
    )
    
    return USER_TICKET_CHAT

async def user_view_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    ticket_id = query.data.split('_')[2]
    user_id = update.effective_user.id
    
    if ticket_id not in tickets:
        await query.edit_message_text("❌ Тикет не найден!")
        return
    
    ticket = tickets[ticket_id]
    
    if ticket["user_id"] != user_id:
        await query.edit_message_text("❌ Это не ваш тикет!")
        return
    
    history = await get_ticket_history_for_user(ticket_id)
    await query.edit_message_text(f"📋 *История тикета {ticket_id}*\n\n{history}", parse_mode='Markdown')

async def get_ticket_history(ticket_id):
    if ticket_id not in tickets:
        return "История не найдена"
    
    ticket = tickets[ticket_id]
    history = ""
    
    for msg in ticket["messages"]:
        if msg['from'] == 'user':
            history += f"👤 *Пользователь:* {msg['text']}\n\n"
        else:
            admin_name = ADMIN_NAMES.get(ticket.get('admin_id'), "Администратор")
            history += f"👨‍💼 *{admin_name}:* {msg['text']}\n\n"
    
    if not history:
        history = "Пока нет сообщений"
    
    return history

async def get_ticket_history_for_user(ticket_id):
    if ticket_id not in tickets:
        return "История не найдена"
    
    ticket = tickets[ticket_id]
    history = ""
    
    for msg in ticket["messages"]:
        if msg['from'] == 'user':
            history += f"👤 *Вы:* {msg['text']}\n\n"
        else:
            admin_name = ADMIN_NAMES.get(ticket.get('admin_id'), "Администратор")
            history += f"👨‍💼 *{admin_name}:* {msg['text']}\n\n"
    
    if not history:
        history = "Пока нет сообщений"
    
    return history

async def handle_admin_ticket_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    admin_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        await update.message.reply_text(
            "❌ Чат тикета не найден! Вернитесь в главное меню.",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if text == "🔒 Закрыть тикет":
        return await close_ticket_by_admin_direct(update, context)
    
    if text == "🔙 Выйти из чата":
        # Выход из чата
        if ticket.get("admin_id") == admin_id:
            ticket["admin_id"] = None
            if admin_id in active_admin_tickets:
                del active_admin_tickets[admin_id]
        
        context.user_data.pop('current_ticket', None)
        context.user_data.pop('current_ticket_admin', None)
        
        await update.message.reply_text(
            "✅ Вы вышли из чата тикета",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU
    
    # Проверяем, что администратор все еще работает с этим тикетом
    if ticket.get("admin_id") != admin_id:
        await update.message.reply_text(
            "❌ Вы больше не работаете с этим тикетом!",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU
    
    # Добавляем сообщение в историю
    ticket["messages"].append({
        "from": "admin",
        "text": text,
        "time": update.message.date
    })
    
    # Отправляем сообщение пользователю
    user_id = ticket["user_id"]
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"👨‍💼 *{admin_name} (Тикет {ticket_id}):*\n{text}",
            parse_mode='Markdown'
        )
        await update.message.reply_text("✅ Сообщение отправлено пользователю!", reply_markup=get_admin_chat_keyboard())
    except Exception as e:
        await update.message.reply_text("❌ Не удалось отправить сообщение пользователю!", reply_markup=get_admin_chat_keyboard())
        logger.error(f"Ошибка отправки пользователю {user_id}: {e}")
    
    # Остаемся в том же состоянии для продолжения чата
    return ADMIN_TICKET_CHAT

async def handle_admin_ticket_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        return ADMIN_TICKET_CHAT
    
    ticket = tickets[ticket_id]
    
    if ticket.get("admin_id") != admin_id:
        return ADMIN_TICKET_CHAT
    
    # Отправляем фото пользователю
    photo = update.message.photo[-1].file_id
    user_id = ticket["user_id"]
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    try:
        await context.bot.send_photo(
            chat_id=user_id,
            photo=photo,
            caption=f"📎 Фото от {admin_name} (Тикет {ticket_id})"
        )
        await update.message.reply_text("✅ Фото отправлено пользователю!", reply_markup=get_admin_chat_keyboard())
    except Exception as e:
        await update.message.reply_text("❌ Не удалось отправить фото!", reply_markup=get_admin_chat_keyboard())
        logger.error(f"Ошибка отправки фото пользователю {user_id}: {e}")
    
    return ADMIN_TICKET_CHAT

async def handle_user_ticket_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        await update.message.reply_text(
            "❌ Чат тикета не найден! Вернитесь в главное меню.",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if text == "❌ Закрыть тикет":
        return await close_ticket_by_user_direct(update, context)
    
    if text == "🔙 Выйти из чата":
        # Выход из чата
        context.user_data.pop('current_ticket', None)
        context.user_data.pop('current_ticket_user', None)
        
        await update.message.reply_text(
            "✅ Вы вышли из чата тикета",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    # Проверяем, что это тикет пользователя
    if ticket["user_id"] != user_id:
        await update.message.reply_text(
            "❌ Это не ваш тикет!",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    # Добавляем сообщение в историю
    ticket["messages"].append({
        "from": "user",
        "text": text,
        "time": update.message.date
    })
    
    # Отправляем сообщение администратору, если он есть
    admin_id = ticket.get("admin_id")
    if admin_id:
        try:
            user_info = f"@{update.effective_user.username}" if update.effective_user.username else f"Пользователь ID: {user_id}"
            await context.bot.send_message(
                chat_id=admin_id,
                text=f"👤 *{user_info} (Тикет {ticket_id}):*\n{text}",
                parse_mode='Markdown'
            )
            await update.message.reply_text("✅ Сообщение отправлено администратору!", reply_markup=get_user_chat_keyboard())
        except Exception as e:
            await update.message.reply_text("❌ Не удалось отправить сообщение администратору!", reply_markup=get_user_chat_keyboard())
            logger.error(f"Ошибка отправки администратору {admin_id}: {e}")
    else:
        await update.message.reply_text("⏳ Администратор ещё не подключился к тикету...", reply_markup=get_user_chat_keyboard())
    
    # Остаемся в том же состоянии для продолжения чата
    return USER_TICKET_CHAT

async def handle_user_ticket_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        return USER_TICKET_CHAT
    
    ticket = tickets[ticket_id]
    
    if ticket["user_id"] != user_id:
        return USER_TICKET_CHAT
    
    # Отправляем фото администратору если есть
    admin_id = ticket.get("admin_id")
    if admin_id:
        photo = update.message.photo[-1].file_id
        user_info = f"@{update.effective_user.username}" if update.effective_user.username else f"Пользователь ID: {user_id}"
        
        try:
            await context.bot.send_photo(
                chat_id=admin_id,
                photo=photo,
                caption=f"📎 Фото от {user_info} (Тикет {ticket_id})"
            )
            await update.message.reply_text("✅ Фото отправлено администратору!", reply_markup=get_user_chat_keyboard())
        except Exception as e:
            await update.message.reply_text("❌ Не удалось отправить фото!", reply_markup=get_user_chat_keyboard())
            logger.error(f"Ошибка отправки фото администратору {admin_id}: {e}")
    
    return USER_TICKET_CHAT

async def close_ticket_by_user_direct(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        await update.message.reply_text(
            "❌ Тикет не найден!",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["user_id"] != user_id:
        await update.message.reply_text(
            "❌ Это не ваш тикет!",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    if ticket["status"] == "closed":
        await update.message.reply_text(
            "❌ Тикет уже закрыт!",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU
    
    # Закрываем тикет
    ticket["status"] = "closed"
    
    # Удаляем из активных
    admin_id = ticket.get("admin_id")
    if admin_id and admin_id in active_admin_tickets:
        del active_admin_tickets[admin_id]
    
    if user_id in user_active_tickets:
        del user_active_tickets[user_id]
    
    # Очищаем контекст
    context.user_data.pop('current_ticket', None)
    context.user_data.pop('current_ticket_user', None)
    
    # Если был администратор, отправляем оценку
    if admin_id:
        # Уведомляем администратора
        try:
            user_info = f"@{update.effective_user.username}" if update.effective_user.username else f"Пользователь ID: {user_id}"
            await context.bot.send_message(
                chat_id=admin_id,
                text=f"ℹ️ Пользователь {user_info} закрыл тикет {ticket_id}."
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления администратора: {e}")
        
        # Отправляем запрос на оценку
        admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
        
        # Отправляем новое сообщение с клавиатурой
        await update.message.reply_text(
            f"✅ *Тикет {ticket_id} закрыт!*\n\n"
            f"Администратор: {admin_name}\n\n"
            "Пожалуйста, оцените работу администратора:",
            reply_markup=get_rating_keyboard(),
            parse_mode='Markdown'
        )
        # Сохраняем данные для оценки
        context.user_data['rating_ticket'] = ticket_id
        context.user_data['rating_admin'] = admin_id
        
        return RATING
    else:
        await update.message.reply_text(
            f"✅ Тикет {ticket_id} закрыт!\nСпасибо за обращение!",
            reply_markup=get_user_main_keyboard()
        )
        return MAIN_MENU

async def close_ticket_by_admin_direct(update: Update, context: ContextTypes.DEFAULT_TYPE):
    admin_id = update.effective_user.id
    ticket_id = context.user_data.get('current_ticket')
    
    if not ticket_id or ticket_id not in tickets:
        await update.message.reply_text(
            "❌ Тикет не найден!",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["status"] == "closed":
        await update.message.reply_text(
            "❌ Тикет уже закрыт!",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU
    
    # Закрываем тикет
    ticket["status"] = "closed"
    
    # Удаляем из активных
    if admin_id in active_admin_tickets:
        del active_admin_tickets[admin_id]
    
    user_id = ticket["user_id"]
    if user_id in user_active_tickets:
        del user_active_tickets[user_id]
    
    # Очищаем контекст
    context.user_data.pop('current_ticket', None)
    context.user_data.pop('current_ticket_admin', None)
    
    # Отправляем пользователю запрос на оценку
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ *Тикет {ticket_id} закрыт администратором!*\n\n"
                 f"Администратор: {admin_name}\n\n"
                 "Пожалуйста, оцените работу администратора:",
            reply_markup=get_rating_keyboard(),
            parse_mode='Markdown'
        )
        # Сохраняем данные для оценки
        context.user_data['rating_ticket'] = ticket_id
        context.user_data['rating_admin'] = admin_id
        
        await update.message.reply_text(
            f"✅ Тикет {ticket_id} закрыт!\nПользователю отправлен запрос на оценку.",
            reply_markup=get_admin_main_keyboard()
        )
        
        return RATING
    except Exception as e:
        logger.error(f"Ошибка уведомления пользователя: {e}")
        await update.message.reply_text(
            f"✅ Тикет {ticket_id} закрыт!\nНе удалось отправить запрос на оценку пользователю.",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU

async def admin_close_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    ticket_id = query.data.split('_')[2]
    admin_id = update.effective_user.id
    
    if ticket_id not in tickets:
        await query.edit_message_text("❌ Тикет не найден!")
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["status"] == "closed":
        await query.edit_message_text("❌ Тикет уже закрыт!")
        return MAIN_MENU
    
    # Закрываем тикет
    ticket["status"] = "closed"
    
    # Удаляем из активных
    if admin_id in active_admin_tickets:
        del active_admin_tickets[admin_id]
    
    user_id = ticket["user_id"]
    if user_id in user_active_tickets:
        del user_active_tickets[user_id]
    
    # Очищаем контекст если нужно
    if context.user_data.get('current_ticket') == ticket_id:
        context.user_data.pop('current_ticket', None)
        context.user_data.pop('current_ticket_admin', None)
    
    # Отправляем пользователю запрос на оценку
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ *Тикет {ticket_id} закрыт администратором!*\n\n"
                 f"Администратор: {admin_name}\n\n"
                 "Пожалуйста, оцените работу администратора:",
            reply_markup=get_rating_keyboard(),
            parse_mode='Markdown'
        )
        # Сохраняем данные для оценки
        context.user_data['rating_ticket'] = ticket_id
        context.user_data['rating_admin'] = admin_id
        
        await query.edit_message_text(f"✅ Тикет {ticket_id} закрыт!\nПользователю отправлен запрос на оценку.")
        
        # Отправляем администратору подтверждение с правильной клавиатурой
        await context.bot.send_message(
            chat_id=admin_id,
            text="Возвращаемся в главное меню...",
            reply_markup=get_admin_main_keyboard()
        )
        
        return RATING
    except Exception as e:
        logger.error(f"Ошибка уведомления пользователя: {e}")
        await query.edit_message_text(f"✅ Тикет {ticket_id} закрыт!")
        await context.bot.send_message(
            chat_id=admin_id,
            text="Возвращаемся в главное меню...",
            reply_markup=get_admin_main_keyboard()
        )
        return MAIN_MENU

async def user_close_ticket(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    ticket_id = query.data.split('_')[2]
    user_id = update.effective_user.id
    
    if ticket_id not in tickets:
        await query.edit_message_text("❌ Тикет не найден!")
        return MAIN_MENU
    
    ticket = tickets[ticket_id]
    
    if ticket["user_id"] != user_id:
        await query.edit_message_text("❌ Это не ваш тикет!")
        return MAIN_MENU
    
    if ticket["status"] == "closed":
        await query.edit_message_text("❌ Тикет уже закрыт!")
        return MAIN_MENU
    
    # Закрываем тикет
    ticket["status"] = "closed"
    
    # Удаляем из активных
    admin_id = ticket.get("admin_id")
    if admin_id and admin_id in active_admin_tickets:
        del active_admin_tickets[admin_id]
    
    if user_id in user_active_tickets:
        del user_active_tickets[user_id]
    
    # Очищаем контекст если нужно
    if context.user_data.get('current_ticket') == ticket_id:
        context.user_data.pop('current_ticket', None)
        context.user_data.pop('current_ticket_user', None)
    
    # Если был администратор, отправляем оценку
    if admin_id:
        # Уведомляем администратора
        try:
            user_info = f"@{update.effective_user.username}" if update.effective_user.username else f"Пользователь ID: {user_id}"
            await context.bot.send_message(
                chat_id=admin_id,
                text=f"ℹ️ Пользователь {user_info} закрыл тикет {ticket_id}."
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления администратора: {e}")
        
        # Отправляем запрос на оценку пользователю
        admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
        
        # Исправление: Отправляем новое сообщение с клавиатурой вместо редактирования
        await query.edit_message_text(f"✅ Тикет {ticket_id} закрыт!\nСпасибо за обращение!")
        
        await context.bot.send_message(
            chat_id=user_id,
            text=f"✅ *Тикет {ticket_id} закрыт!*\n\n"
                 f"Администратор: {admin_name}\n\n"
                 "Пожалуйста, оцените работу администратора:",
            reply_markup=get_rating_keyboard(),
            parse_mode='Markdown'
        )
        # Сохраняем данные для оценки
        context.user_data['rating_ticket'] = ticket_id
        context.user_data['rating_admin'] = admin_id
        
        return RATING
    else:
        await query.edit_message_text(f"✅ Тикет {ticket_id} закрыт!\nСпасибо за обращение!")
        return MAIN_MENU

async def handle_rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user_id = update.effective_user.id
    
    if data == "rate_skip":
        # Исправление: Убираем клавиатуру при редактировании
        await query.edit_message_text(
            "📝 Оценка пропущена.\nСпасибо за обращение!",
            reply_markup=None  # Убираем клавиатуру
        )
        
        # Отправляем пользователю клавиатуру главного меню
        await context.bot.send_message(
            chat_id=user_id,
            text="Возвращаемся в главное меню...",
            reply_markup=get_user_main_keyboard()
        )
        
        # Очищаем временные данные
        context.user_data.pop('rating_ticket', None)
        context.user_data.pop('rating_admin', None)
        
        return MAIN_MENU
    
    rating_value = int(data.split('_')[1])
    ticket_id = context.user_data.get('rating_ticket')
    admin_id = context.user_data.get('rating_admin')
    
    if not ticket_id or not admin_id:
        await query.edit_message_text(
            "❌ Ошибка оценки!",
            reply_markup=None
        )
        return MAIN_MENU
    
    # Сохраняем оценку в тикет
    if ticket_id in tickets:
        tickets[ticket_id]["rating"] = rating_value
    
    # Сохраняем оценку администратора
    if admin_id not in admin_ratings:
        admin_ratings[admin_id] = {"total": 0, "count": 0}
    
    admin_ratings[admin_id]["total"] += rating_value
    admin_ratings[admin_id]["count"] += 1
    
    # Уведомляем администратора
    try:
        admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
        avg_rating = admin_ratings[admin_id]["total"] / admin_ratings[admin_id]["count"]
        
        await context.bot.send_message(
            chat_id=admin_id,
            text=f"⭐ *Новая оценка!*\n\n"
                 f"Оценка: {'⭐' * rating_value} ({rating_value}/5)\n"
                 f"Средний рейтинг: {avg_rating:.1f}/5.0"
        )
    except Exception as e:
        logger.error(f"Ошибка уведомления администратора: {e}")
    
    # Исправление: Убираем клавиатуру при редактировании
    await query.edit_message_text(
        f"⭐ Спасибо за оценку {rating_value}/5!\nВаше мнение важно для нас!",
        reply_markup=None  # Убираем клавиатуру
    )
    
    # Очищаем временные данные
    context.user_data.pop('rating_ticket', None)
    context.user_data.pop('rating_admin', None)
    
    # Отправляем пользователю клавиатуру главного меню
    await context.bot.send_message(
        chat_id=user_id,
        text="Возвращаемся в главное меню...",
        reply_markup=get_user_main_keyboard()
    )
    
    return MAIN_MENU

async def forward_message_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Прямая пересылка сообщения от администратора пользователю"""
    admin_id = update.effective_user.id
    text = update.message.text
    
    # Проверяем, не является ли это командой чата
    if text in ["🔒 Закрыть тикет", "🔙 Выйти из чата"]:
        return
    
    admin_name = ADMIN_NAMES.get(admin_id, "Администратор")
    
    # Проверяем, есть ли у администратора активный тикет
    if admin_id not in active_admin_tickets:
        return
    
    ticket_id = active_admin_tickets[admin_id]
    if ticket_id not in tickets:
        return
    
    ticket = tickets[ticket_id]
    if ticket["status"] == "closed":
        return
    
    user_id = ticket["user_id"]
    
    # Добавляем сообщение в историю
    ticket["messages"].append({
        "from": "admin",
        "text": text,
        "time": update.message.date
    })
    
    # Отправляем сообщение пользователю
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"👨‍💼 *{admin_name} (Тикет {ticket_id}):*\n{text}",
            parse_mode='Markdown'
        )
        await update.message.reply_text("✅ Сообщение отправлено пользователю!", reply_markup=get_admin_chat_keyboard())
    except Exception as e:
        await update.message.reply_text("❌ Не удалось отправить сообщение пользователю!", reply_markup=get_admin_chat_keyboard())
        logger.error(f"Ошибка отправки пользователю {user_id}: {e}")

async def forward_message_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Прямая пересылка сообщения от пользователя администратору"""
    user_id = update.effective_user.id
    text = update.message.text
    
    # Проверяем, не является ли это командой чата
    if text in ["❌ Закрыть тикет", "🔙 Выйти из чата"]:
        return
    
    # Проверяем, есть ли у пользователя активный тикет
    if user_id not in user_active_tickets:
        return
    
    ticket_id = user_active_tickets[user_id]
    if ticket_id not in tickets:
        return
    
    ticket = tickets[ticket_id]
    if ticket["status"] == "closed":
        return
    
    text = update.message.text
    admin_id = ticket.get("admin_id")
    
    if not admin_id:
        return
    
    # Добавляем сообщение в историю
    ticket["messages"].append({
        "from": "user",
        "text": text,
        "time": update.message.date
    })
    
    # Отправляем сообщение администратору
    user_info = f"@{update.effective_user.username}" if update.effective_user.username else f"Пользователь ID: {user_id}"
    
    try:
        await context.bot.send_message(
            chat_id=admin_id,
            text=f"👤 *{user_info} (Тикет {ticket_id}):*\n{text}",
            parse_mode='Markdown'
        )
        await update.message.reply_text("✅ Сообщение отправлено администратору!", reply_markup=get_user_chat_keyboard())
    except Exception as e:
        await update.message.reply_text("❌ Не удалось отправить сообщение администратору!", reply_markup=get_user_chat_keyboard())
        logger.error(f"Ошибка отправки администратору {admin_id}: {e}")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Очищаем текущий тикет если есть
    ticket_id = context.user_data.get('current_ticket')
    if ticket_id and ticket_id in tickets:
        ticket = tickets[ticket_id]
        if context.user_data.get('is_admin'):
            if ticket.get('admin_id') == user_id:
                ticket['admin_id'] = None
                if user_id in active_admin_tickets:
                    del active_admin_tickets[user_id]
        else:
            # Для пользователя просто выходим из чата
            pass
    
    if context.user_data.get('is_admin'):
        await update.message.reply_text(
            "Действие отменено.",
            reply_markup=get_admin_main_keyboard()
        )
    else:
        await update.message.reply_text(
            "Действие отменено.",
            reply_markup=get_user_main_keyboard()
        )
    
    # Очищаем контекст
    context.user_data.pop('current_ticket', None)
    context.user_data.pop('current_ticket_admin', None)
    context.user_data.pop('current_ticket_user', None)
    context.user_data.pop('new_ticket', None)
    context.user_data.pop('rating_ticket', None)
    context.user_data.pop('rating_admin', None)
    
    return MAIN_MENU

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Ошибка: {context.error}", exc_info=True)
    
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Произошла ошибка. Пожалуйста, попробуйте снова."
            )
        except:
            pass

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            MAIN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_main_menu),
            ],
            AWAIT_CATEGORY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_category_selection),
            ],
            AWAIT_TICKET_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_ticket_text),
            ],
            AWAIT_TICKET_PHOTO: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_ticket_photo),
                MessageHandler(filters.PHOTO, handle_ticket_photo),
            ],
            ADMIN_TICKET_CHAT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_admin_ticket_chat),
                MessageHandler(filters.PHOTO, handle_admin_ticket_photo),
            ],
            USER_TICKET_CHAT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_user_ticket_chat),
                MessageHandler(filters.PHOTO, handle_user_ticket_photo),
            ],
            RATING: [
                CallbackQueryHandler(handle_rating, pattern='^rate_'),
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    
    app.add_handler(conv_handler)
    app.add_handler(CallbackQueryHandler(admin_reply_to_ticket, pattern='^admin_reply_'))
    app.add_handler(CallbackQueryHandler(admin_close_ticket, pattern='^admin_close_'))
    app.add_handler(CallbackQueryHandler(user_open_ticket_chat, pattern='^user_open_'))
    app.add_handler(CallbackQueryHandler(user_close_ticket, pattern='^user_close_'))
    app.add_handler(CallbackQueryHandler(user_view_ticket, pattern='^user_view_'))
    
    # Добавляем хэндлеры для прямой пересылки сообщений (низкий приоритет)
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.User(user_id=ADMIN_IDS),
        forward_message_to_user
    ), group=1)
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & ~filters.User(user_id=ADMIN_IDS),
        forward_message_to_admin
    ), group=1)
    
    app.add_error_handler(error_handler)
    
    logger.info("Бот 'Предложка 7 школы' запущен...")
    app.run_polling()

if __name__ == "__main__":
    main()