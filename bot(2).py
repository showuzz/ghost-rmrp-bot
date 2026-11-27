import os, sqlite3, re, logging
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
from pathlib import Path
from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from dotenv import load_dotenv
load_dotenv()
TOKEN = "8399181395:AAFohJHPI_Ft9_C2n4nU5YmbHWS4-t_PQ5o"
if not TOKEN: raise RuntimeError('BOT_TOKEN is missing: set the bot token in Bothost settings')
ADMIN_ID = 6893832048  # Впишите сюда ваш цифровой Telegram ID без кавычек

CONTACT='https://t.me/GhostRMRP' 
NAMES=['Рублёвка','Арбат','Патрики','Тверской','Кутузовский','Лубянка','Таганский']
DB=os.getenv('DB_PATH') or str(Path(os.getenv('DATA_DIR','data')) / 'ghost.db')
Path(DB).parent.mkdir(parents=True,exist_ok=True)
M=Decimal(1000000)
logging.basicConfig(level=logging.INFO)
logging.getLogger('httpx').setLevel(logging.WARNING)

def init():
    with sqlite3.connect(DB) as c:
        c.execute('CREATE TABLE IF NOT EXISTS servers (id INTEGER PRIMARY KEY, stock INTEGER NOT NULL DEFAULT 0, rate TEXT NOT NULL DEFAULT "0")')
        c.executemany('INSERT OR IGNORE INTO servers(id) VALUES (?)',[(i,) for i in range(1,8)])

def get(i):
    with sqlite3.connect(DB) as c:
        stock,rate=c.execute('SELECT stock,rate FROM servers WHERE id=?',(i,)).fetchone()
    return stock,Decimal(rate)

def set_value(i,field,value):
    if field not in ('stock','rate'): raise ValueError()
    with sqlite3.connect(DB) as c: c.execute(f'UPDATE servers SET {field}=? WHERE id=?',(i,value))

def fmt(n): return f'{int(n):,}'.replace(',',' ')
def rub(n): return f'{n.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP):,.2f}'.replace(',',' ').replace('.',',')+' ₽'
def title(i): return f'RMRP.ru №{i} {NAMES[i-1]}'
def info(i):
    stock,rate=get(i)
    return f'{title(i)}\n\n📦 Наличие: '+(fmt(stock)+' игровой валюты' if stock else 'Нет в наличии')+'\n💰 Курс: '+(f'1кк = {rub(rate)}' if rate else 'Не установлен')
def kb(rows): return K(rows)
def back(): return [B('◀️ Главное меню',callback_data='home')]
def home(): return kb([[B('💸 Купить валюту',callback_data='servers:buy')],[B('📦 Проверить наличие',callback_data='servers:stock')],[B('🧮 Калькулятор',callback_data='servers:calc')],[B('💵 Продать валюту',url=CONTACT)],[B('👤 Связь с продавцом',url=CONTACT)]])
def server_list(mode): return kb([[B(title(i),callback_data=f'{mode}:{i}')] for i in range(1,8)]+[back()])
def admin(i=None):
    if i is None: return server_list('admin')
    return kb([[B('Изменить наличие',callback_data=f'setstock:{i}')],[B('Изменить курс за 1кк',callback_data=f'setrate:{i}')],[B('◀️ К серверам',callback_data='adminhome')],back()])
def is_admin(u): return bool(ADMIN_ID and u and u.id==ADMIN_ID)
async def start(u:Update,c:ContextTypes.DEFAULT_TYPE):
    c.user_data.pop('pending',None)
    await u.effective_message.reply_text('👻 GHOST STORE | RMRP\n\nМагазин игровой валюты GTA 5. Выберите действие.',reply_markup=home())
async def admin_cmd(u,c):
    if not is_admin(u.effective_user):
        await u.effective_message.reply_text('Нет доступа.'); return
    c.user_data.pop('pending',None)
    await u.effective_message.reply_text('⚙️ Админ-панель GHOST\nВыберите сервер:',reply_markup=admin())
async def myid(u,c): await u.effective_message.reply_text(f'Ваш Telegram ID: {u.effective_user.id}')
async def click(u,c):
    q=u.callback_query; d=q.data; await q.answer(); c.user_data.pop('pending',None)
    if d=='home': await q.edit_message_text('👻 GHOST STORE | RMRP\nВыберите действие:',reply_markup=home()); return
    if d=='adminhome':
        if is_admin(u.effective_user): await q.edit_message_text('⚙️ Выберите сервер:',reply_markup=admin())
        return
    if d.startswith('servers:'):
        mode=d.split(':')[1]
        if mode in ('buy','stock','calc'): await q.edit_message_text('Выберите сервер:',reply_markup=server_list(mode))
        return
    try: action,s=d.split(':'); i=int(s); assert 1<=i<=7
    except (ValueError,AssertionError): return
    if action in ('admin','setstock','setrate') and not is_admin(u.effective_user): return
    if action=='admin': await q.edit_message_text(info(i),reply_markup=admin(i)); return
    if action in ('setstock','setrate','money','virt'):
        c.user_data['pending']=(action,i)
        prompts={'setstock':'Введите новый остаток игровой валюты (например, 5кк или 5000000). Для отсутствия введите 0.','setrate':'Введите стоимость 1кк в рублях (например, 60). 0 — убрать курс.','money':'На сколько рублей хотите купить валюту?\n\nВведите сумму, например: 300, 300 ₽ или 300 руб.\nБот покажет количество игровой валюты и итоговую стоимость.','virt':'Введите желаемое количество валюты (например, 5кк или 5000000).'}
        await q.edit_message_text(f'{title(i)}\n\n{prompts[action]}',reply_markup=kb([[B('Отмена',callback_data=f'{"admin" if action.startswith("set") else "calc"}:{i}')],back()])); return
    if action in ('buy','stock','calc'):
        stock,rate=get(i); rows=[]
        if stock and rate: rows.append([B('💸 Купить валюту',url=CONTACT)])
        if rate: rows.extend([[B('Купить на сумму в рублях',callback_data=f'money:{i}')],[B('Узнать цену количества валюты',callback_data=f'virt:{i}')]])
        rows.extend([[B('◀️ К серверам',callback_data=f'servers:{action}')],back()])
        await q.edit_message_text(info(i),reply_markup=kb(rows))

def parse(text,virtual=False):
    s=text.lower().replace(' ','').replace('\u00a0','').replace(',','.')
    if not virtual: s=re.sub(r'(?:₽|руб(?:лей|ля|ль)?\.?|р\.?)$','',s)
    m=re.fullmatch(r'(\d{1,16}(?:\.\d{1,6})?)(кк|kk|к|k|млн|m)?',s)
    if not m or (m[2] and not virtual): raise ValueError()
    n=Decimal(m[1])*({'кк':M,'kk':M,'млн':M,'m':M,'к':1000,'k':1000,None:1}[m[2]])
    if n>Decimal('1000000000000000') or (virtual and n!=n.to_integral_value()) or (not virtual and n!=n.quantize(Decimal('.01'))): raise ValueError()
    return n
def calculate(action,n,rate):
    if action=='money':
        amount=int((n*M/rate).to_integral_value(rounding=ROUND_DOWN))
    else:
        amount=int(n)
    return amount,Decimal(amount)*rate/M

async def message(u,c):
    pending=c.user_data.get('pending')
    if not pending: await u.effective_message.reply_text('Выберите действие в меню:',reply_markup=home()); return
    action,i=pending
    if action.startswith('set') and not is_admin(u.effective_user): c.user_data.pop('pending',None); return
    try: n=parse(u.effective_message.text,action in ('setstock','virt'))
    except (ValueError,InvalidOperation): await u.effective_message.reply_text('Некорректное число. Попробуйте ещё раз.'); return
    if action=='setstock': set_value(i,'stock',int(n))
    elif action=='setrate': set_value(i,'rate',str(n))
    else:
        if n<=0: await u.effective_message.reply_text('Введите число больше нуля.'); return
        stock,rate=get(i)
        if not rate: c.user_data.pop('pending',None); await u.effective_message.reply_text('Курс не установлен.',reply_markup=home()); return
        amount,cost=calculate(action,n,rate)
        budget=f'💳 Ваш бюджет: {rub(n)}\n' if action=='money' else ''
        result=f'🧮 {title(i)}\n\n{budget}💸 Вы получите: {fmt(amount)} вирт\n💰 Итоговая стоимость: {rub(cost)}\n📊 Курс: 1кк = {rub(rate)}\n\n'
        available=0<amount<=stock
        result+= '✅ В наличии' if available else ('❌ Нет в наличии' if not stock else ('❌ Сумма слишком мала' if not amount else f'❌ Недостаточно валюты. Доступно: {fmt(stock)}'))
        rows=([[B('💸 Купить валюту',url=CONTACT)]] if available else [])+[[B('Рассчитать снова',callback_data=f'{action}:{i}')],[B('Другой способ расчёта',callback_data=f'calc:{i}')],back()]
        c.user_data.pop('pending',None); await u.effective_message.reply_text(result+'\nРасчёт ориентировочный; сделку подтверждает продавец.',reply_markup=kb(rows)); return
    c.user_data.pop('pending',None); await u.effective_message.reply_text('✅ Сохранено!\n\n'+info(i),reply_markup=admin(i))

async def ready(app):
    await app.bot.delete_webhook(drop_pending_updates=False)
    logging.info('GHOST STORE ready: @%s; database: %s; admin configured: %s', app.bot.username, DB, bool(ADMIN_ID))

def main():
    init(); app=Application.builder().token(TOKEN).post_init(ready).build()
    app.add_handler(CommandHandler('start',start)); app.add_handler(CommandHandler('salevirt',admin_cmd)); app.add_handler(CommandHandler('myid',myid)); app.add_handler(CallbackQueryHandler(click)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message)); app.run_polling(allowed_updates=['message','callback_query'])
if __name__=='__main__': main()
