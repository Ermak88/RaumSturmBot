import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, KeyboardButton, ReplyKeyboardMarkup

TOKEN = "8409217254:AAFEhU3fJVO0UweeDZZEM_Lv6LIJOwSSeoQ"  # полный токен из BotFather
ADMIN_IDS = [1674562775, 474334912]  # список админов
CHANNEL_ID = -1002330429970  # числовой ID канала
CHANNEL_LINK = "https://t.me/RaumSturm"

bot = Bot(TOKEN)
dp = Dispatcher()

# ---------- FSM ----------
class CalcForm(StatesGroup):
    style = State()
    area = State()
    budget_design = State()
    budget_repair = State()

class ReplyClient(StatesGroup):
    waiting_text = State()

# ---------- КНОПКИ ----------
def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📁 Портфолио / Кейсы")],
            [KeyboardButton(text="🧮 Рассчитать проект")]
        ],
        resize_keyboard=True
    )

def style_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Минимализм"), KeyboardButton(text="Современный")],
            [KeyboardButton(text="Лофт"), KeyboardButton(text="Классика")],
            [KeyboardButton(text="Не определился")]
        ],
        resize_keyboard=True
    )

def subscribe_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться", url=CHANNEL_LINK)],
        [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")]
    ])

# ---------- СТАРТ ----------
@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "🏠 Добро пожаловать в RaumSturm!\n"
        "Ваш помощник в мире дизайна интерьера.\n\n"
        "Выберите действие ниже:",
        reply_markup=main_menu()
    )

# ---------- ПОРТФОЛИО ----------
@dp.message(F.text == "📁 Портфолио / Кейсы")
async def portfolio(message: types.Message):
    await message.answer(
        f"📂 Наши кейсы доступны в канале:\n{CHANNEL_LINK}",
        reply_markup=subscribe_kb()
    )

# ---------- ПРОВЕРКА ПОДПИСКИ ----------
async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status in ("member", "administrator", "creator")
    except:
        return False

# ---------- РАССЧЁТ ПРОЕКТА ----------
@dp.message(F.text == "🧮 Рассчитать проект")
async def calc_start(message: types.Message, state: FSMContext):
    if not await is_subscribed(message.from_user.id):
        await message.answer(
            "❗ Для расчёта необходимо подписаться на канал",
            reply_markup=subscribe_kb()
        )
        return

    await message.answer("🎨 Выберите стиль проекта:", reply_markup=style_keyboard())
    await state.set_state(CalcForm.style)

# ---------- CALLBACK Я ПОДПИСАЛСЯ ----------
@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: types.CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.answer(
            "✅ Подписка подтверждена!\nВыберите действие ниже:",
            reply_markup=main_menu()
        )
        await callback.message.delete()
    else:
        await callback.answer("❌ Подписка не найдена", show_alert=True)

# ---------- ШАГИ FSM ----------
@dp.message(CalcForm.style)
async def style_step(message: types.Message, state: FSMContext):
    await state.update_data(style=message.text)
    await message.answer("📐 Укажите площадь (м²):", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(CalcForm.area)

@dp.message(CalcForm.area)
async def area_step(message: types.Message, state: FSMContext):
    await state.update_data(area=message.text)
    await message.answer("💰 Бюджет дизайна:")
    await state.set_state(CalcForm.budget_design)

@dp.message(CalcForm.budget_design)
async def design_step(message: types.Message, state: FSMContext):
    await state.update_data(budget_design=message.text)
    await message.answer("🔨 Бюджет ремонта:")
    await state.set_state(CalcForm.budget_repair)

@dp.message(CalcForm.budget_repair)
async def finish_step(message: types.Message, state: FSMContext):
    data = await state.get_data()
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.full_name

    text = (
        "📩 Новая заявка RaumSturm\n\n"
        f"👤 {username}\n"
        f"🎨 Стиль: {data['style']}\n"
        f"📐 Площадь: {data['area']} м²\n"
        f"💰 Дизайн: {data['budget_design']}\n"
        f"🔨 Ремонт: {message.text}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉ Ответить клиенту", callback_data=f"reply_{user_id}")]
    ])

    # Отправка заявки каждому администратору отдельно
    for admin_id in ADMIN_IDS:
        await bot.send_message(admin_id, text, reply_markup=kb)

    await message.answer(
        "✅ Заявка отправлена дизайнеру.\n⏳ Расчёт будет через 1–2 дня."
    )
    await state.clear()

# ---------- ОТВЕТ КЛИЕНТУ ----------
@dp.callback_query(F.data.startswith("reply_"))
async def reply_client(callback: types.CallbackQuery, state: FSMContext):
    user_id = int(callback.data.split("_")[1])
    await state.update_data(user_id=user_id)
    await state.set_state(ReplyClient.waiting_text)
    await callback.message.answer("✍ Напишите сообщение клиенту:")

@dp.message(ReplyClient.waiting_text)
async def send_reply(message: types.Message, state: FSMContext):
    data = await state.get_data()
    if "user_id" not in data:
        await message.answer("❌ Нет активного клиента для ответа")
        await state.clear()
        return
    await bot.send_message(data["user_id"], f"💬 Сообщение от дизайнера RaumSturm:\n\n{message.text}")
    await message.answer("✅ Ответ отправлен клиенту")
    await state.clear()

# ---------- ЗАПУСК ----------
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())