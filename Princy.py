import os, telebot, openai, random, sqlite3, re
from telebot import types
from dotenv import load_dotenv

# -------- LOAD ENV --------
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ADMINS = list(map(int, os.getenv("ADMINS").split(",")))
BOT_USERNAME = os.getenv("BOT_USERNAME")

bot = telebot.TeleBot(BOT_TOKEN)
openai.api_key = OPENAI_API_KEY

# -------- DATABASE --------
conn = sqlite3.connect("bot_data.db", check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users(
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    points INTEGER DEFAULT 0,
    coins INTEGER DEFAULT 0
)''')

c.execute('''CREATE TABLE IF NOT EXISTS welcome(
    chat_id INTEGER PRIMARY KEY,
    text TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS trivia(
    user_id INTEGER PRIMARY KEY,
    score INTEGER DEFAULT 0
)''')
conn.commit()

# -------- UTILS --------
def add_user(uid, username=""):
    c.execute("INSERT OR IGNORE INTO users(user_id,username) VALUES(?,?)",(uid,username))
    conn.commit()

def update_points(uid, pts=1):
    add_user(uid)
    c.execute("UPDATE users SET points=points+? WHERE user_id=?",(pts,uid))
    conn.commit()

def get_points(uid):
    c.execute("SELECT points FROM users WHERE user_id=?",(uid,))
    r = c.fetchone()
    return r[0] if r else 0

def update_coins(uid, coins=1):
    add_user(uid)
    c.execute("UPDATE users SET coins=coins+? WHERE user_id=?",(coins,uid))
    conn.commit()

def get_coins(uid):
    c.execute("SELECT coins FROM users WHERE user_id=?",(uid,))
    r = c.fetchone()
    return r[0] if r else 0

def set_welcome(chat_id,text):
    c.execute("INSERT OR REPLACE INTO welcome(chat_id,text) VALUES(?,?)",(chat_id,text))
    conn.commit()

def get_welcome(chat_id):
    c.execute("SELECT text FROM welcome WHERE chat_id=?",(chat_id,))
    r = c.fetchone()
    return r[0] if r else None

# -------- AI RESPONSE --------
def ai_reply(msg):
    try:
        resp = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role":"user","content":msg}]
        )
        return resp.choices[0].message.content
    except:
        return "🤖 AI busy now."

# -------- FUN DATA --------
jokes = ["Why did the programmer quit? He didn't get arrays.","Why do Java devs wear glasses? They can't C#."]
quotes = ["Believe in yourself.","Consistency is the key to success."]
facts = ["Honey never spoils.","Octopuses have three hearts."]
memes = ["https://i.imgflip.com/4/30b1gx.jpg","https://i.imgflip.com/1bij.jpg"]

# -------- GAMES --------
word_list = ["python","telegram","bot","openai","ai","chat","game","code"]
active_words = {}  # chat_id: word

trivia_questions = [
    {"q":"Capital of India?","a":"New Delhi"},
    {"q":"5 + 7?","a":"12"},
    {"q":"Python creator?","a":"Guido"}
]
active_trivia = {}  # chat_id: question

# -------- COMMANDS --------
@bot.message_handler(commands=['start','help'])
def help_cmd(msg):
    text = f"""
Hi! I'm AI Bot 🤖
Mention me, reply, or type "i know" to chat with me.
Commands:
/setwelcome - Admin
/broadcast - Admin
/points - Your points
/coins - Your coins
/games - Word game
/trivia - Trivia
/joke - Random joke
/quote - Motivational quote
/fact - Random fact
/meme - Random meme
"""
    bot.reply_to(msg,text)

@bot.message_handler(commands=['setwelcome'])
def set_welcome_cmd(msg):
    if msg.from_user.id in ADMINS:
        bot.reply_to(msg,"Send welcome message now:")
        bot.register_next_step_handler(msg, save_welcome)
    else:
        bot.reply_to(msg,"❌ Only admins!")

def save_welcome(msg):
    set_welcome(msg.chat.id,msg.text)
    bot.reply_to(msg,"✅ Welcome message saved!")

@bot.message_handler(commands=['points'])
def points_cmd(msg):
    add_user(msg.from_user.id,msg.from_user.username)
    pts = get_points(msg.from_user.id)
    bot.reply_to(msg,f"💰 Points: {pts}")

@bot.message_handler(commands=['coins'])
def coins_cmd(msg):
    cns = get_coins(msg.from_user.id)
    bot.reply_to(msg,f"🪙 Coins: {cns}")

@bot.message_handler(commands=['joke'])
def joke_cmd(msg):
    bot.reply_to(msg,random.choice(jokes))

@bot.message_handler(commands=['quote'])
def quote_cmd(msg):
    bot.reply_to(msg,random.choice(quotes))

@bot.message_handler(commands=['fact'])
def fact_cmd(msg):
    bot.reply_to(msg,random.choice(facts))

@bot.message_handler(commands=['meme'])
def meme_cmd(msg):
    bot.send_photo(msg.chat.id,random.choice(memes))

@bot.message_handler(commands=['games'])
def word_game_cmd(msg):
    word = random.choice(word_list)
    active_words[msg.chat.id] = word
    bot.send_message(msg.chat.id,"🎮 Word game started! Guess: " + "_"*len(word))

@bot.message_handler(commands=['trivia'])
def trivia_cmd(msg):
    q = random.choice(trivia_questions)
    active_trivia[msg.chat.id] = q
    bot.send_message(msg.chat.id,"❓ Trivia: "+q["q"])

# -------- UPGRADED BROADCAST --------
@bot.message_handler(commands=['broadcast'])
def broadcast_cmd(msg):
    if msg.from_user.id in ADMINS:
        bot.reply_to(msg,"Send the broadcast message (text, photo, video, document, sticker, gif):")
        bot.register_next_step_handler(msg, send_broadcast)
    else:
        bot.reply_to(msg,"❌ Only admins!")

def send_broadcast(msg):
    users = [u[0] for u in c.execute("SELECT user_id FROM users").fetchall()]
    success = 0
    failed = 0
    for u in users:
        try:
            if msg.content_type == 'text':
                bot.send_message(u, msg.text)
            elif msg.content_type == 'photo':
                bot.send_photo(u, msg.photo[-1].file_id, caption=msg.caption)
            elif msg.content_type == 'video':
                bot.send_video(u, msg.video.file_id, caption=msg.caption)
            elif msg.content_type == 'document':
                bot.send_document(u, msg.document.file_id, caption=msg.caption)
            elif msg.content_type == 'sticker':
                bot.send_sticker(u, msg.sticker.file_id)
            elif msg.content_type == 'animation':
                bot.send_animation(u, msg.animation.file_id, caption=msg.caption)
            success += 1
        except:
            failed += 1
            continue
    bot.reply_to(msg,f"✅ Broadcast completed!\nSuccess: {success}\nFailed: {failed}")

# -------- MODERATION --------
@bot.message_handler(func=lambda m: True)
def moderation(msg):
    if msg.text and re.search(r"(https?://|t\.me/)", msg.text):
        if msg.from_user.id not in ADMINS:
            try: bot.delete_message(msg.chat.id,msg.message_id)
            except: pass

# -------- HANDLERS --------
@bot.message_handler(content_types=['new_chat_members'])
def welcome_new(msg):
    text = get_welcome(msg.chat.id)
    if text:
        for m in msg.new_chat_members:
            bot.send_message(msg.chat.id,f"👋 {m.first_name}, {text}")

# -------- ALL MESSAGES --------
@bot.message_handler(func=lambda m: True)
def all_messages(msg):
    user_text = msg.text.lower() if msg.text else ""
    # AI reply if mentioned or replied
    if f"@{BOT_USERNAME.lower()}" in user_text or \
       (msg.reply_to_message and msg.reply_to_message.from_user.username==BOT_USERNAME):
        add_user(msg.from_user.id,msg.from_user.username)
        update_points(msg.from_user.id,1)
        update_coins(msg.from_user.id,1)
        bot.reply_to(msg, ai_reply(msg.text))
    # AI reply if "i know" keyword detected
    elif re.search(r"\bi know\b", user_text):
        add_user(msg.from_user.id,msg.from_user.username)
        update_points(msg.from_user.id,1)
        update_coins(msg.from_user.id,1)
        bot.reply_to(msg, ai_reply(msg.text))
    # Word Game
    if msg.chat.id in active_words:
        word = active_words[msg.chat.id]
        if user_text == word.lower():
            bot.send_message(msg.chat.id,f"✅ Correct! Word: {word}")
            del active_words[msg.chat.id]
    # Trivia
    if msg.chat.id in active_trivia:
        q = active_trivia[msg.chat.id]
        if user_text == q["a"].lower():
            bot.send_message(msg.chat.id,"✅ Correct answer!")
            c.execute("INSERT OR IGNORE INTO trivia(user_id,score) VALUES(?,?)",(msg.from_user.id,0))
            c.execute("UPDATE trivia SET score=score+1 WHERE user_id=?",(msg.from_user.id,))
            conn.commit()
            del active_trivia[msg.chat.id]

# -------- RUN --------
print("Ultimate Pro AI Bot is running...")
bot.infinity_polling()