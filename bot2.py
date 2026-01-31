import os
import discord
from discord.ext import commands
from discord import FFmpegPCMAudio
import asyncio
import yt_dlp
from collections import deque

# ============================================
# إعدادات التوكن
# ============================================
TOKEN = None
if os.path.exists("token.txt"):
    with open("token.txt", "r") as f:
        TOKEN = f.read().strip()
elif os.environ.get('DISCORD_TOKEN'):
    TOKEN = os.environ.get('DISCORD_TOKEN')
else:
    print("❌ ضع التوكن في ملف token.txt")
    exit()

# ============================================
# إعدادات البوت
# ============================================
intents = discord.Intents.all()
intents.message_content = True
bot = commands.Bot(command_prefix="", intents=intents, help_command=None)

# ============================================
# متغيرات الموسيقى
# ============================================
queues = {}  # قوائم الانتظار لكل سيرفر
now_playing = {}  # الأغنية الحالية لكل سيرفر
volumes = {}  # الصوت لكل سيرفر
is_looping = {}  # التكرار لكل سيرفر
bass_boost = {}  # الباس لكل سيرفر

# ============================================
# إعدادات الصوت مع باس قوي
# ============================================
def get_ffmpeg_options(guild_id):
    """الحصول على إعدادات FFmpeg مع الباس"""
    vol = volumes.get(guild_id, 1.0)
    bass = bass_boost.get(guild_id, 10)  # الباس الافتراضي
    
    return {
        'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
        'options': f'-vn -filter:a "volume={vol}, bass=g={bass}, treble=g=5"'
    }

# ============================================
# إعدادات yt-dlp
# ============================================
YDL_OPTIONS = {
    'format': 'bestaudio/best',
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'noplaylist': True,
    'ignoreerrors': True,
}

# ============================================
# دوال المساعدة
# ============================================
def setup_guild(guild_id):
    """إعداد السيرفر إذا لم يكن موجود"""
    if guild_id not in queues:
        queues[guild_id] = deque()
    if guild_id not in volumes:
        volumes[guild_id] = 1.0
    if guild_id not in bass_boost:
        bass_boost[guild_id] = 10  # باس عالي افتراضي
    if guild_id not in is_looping:
        is_looping[guild_id] = False

def search_song(query):
    """البحث عن أغنية"""
    try:
        if not query.startswith(('http://', 'https://')):
            query = f"ytsearch:{query}"
        
        with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
            info = ydl.extract_info(query, download=False)
            
            if 'entries' in info and info['entries']:
                info = info['entries'][0]
            
            return {
                'url': info['url'],
                'title': info.get('title', 'أغنية'),
                'duration': info.get('duration', 0),
                'thumbnail': info.get('thumbnail', '')
            }
    except Exception as e:
        print(f"❌ خطأ في البحث: {e}")
        return None

async def play_next(ctx):
    """تشغيل الأغنية التالية"""
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    
    if is_looping.get(guild_id) and now_playing.get(guild_id):
        # إذا التكرار مفعل، أعد تشغيل نفس الأغنية
        await play_song(ctx, now_playing[guild_id])
    elif queues[guild_id]:
        # شغل الأغنية التالية
        next_song = queues[guild_id].popleft()
        await play_song(ctx, next_song)
    else:
        # لا توجد أغاني
        now_playing[guild_id] = None

async def play_song(ctx, song_info):
    """تشغيل أغنية"""
    try:
        guild_id = ctx.guild.id
        setup_guild(guild_id)
        
        # حفظ الأغنية الحالية
        now_playing[guild_id] = song_info
        
        # الحصول على إعدادات الصوت مع الباس
        ffmpeg_opts = get_ffmpeg_options(guild_id)
        
        # تشغيل الأغنية
        source = FFmpegPCMAudio(song_info['url'], **ffmpeg_opts)
        
        def after_playing(error):
            """بعد انتهاء التشغيل"""
            if error:
                print(f"⚠️ خطأ: {error}")
            
            # تشغيل التالية
            coro = play_next(ctx)
            asyncio.run_coroutine_threadsafe(coro, bot.loop)
        
        # تشغيل
        ctx.voice_client.play(source, after=after_playing)
        
        # إرسال رسالة
        await ctx.send(f"🎵 **الآن يشغل:** {song_info['title'][:80]}")
        
    except Exception as e:
        print(f"❌ خطأ في التشغيل: {e}")
        await ctx.send("❌ مشكلة في التشغيل")

# ============================================
# أوامر البوت (كما طلبت تماماً)
# ============================================

@bot.event
async def on_ready():
    print(f'✅ {bot.user} شغال!')
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.listening,
        name="🎵 ش <أغنية>"
    ))

@bot.command(name="ش")
async def play_cmd(ctx, *, query=None):
    """🎵 **ش <أغنية>** - تشغيل أغنية (يدخل تلقائي)"""
    if not query:
        await ctx.send("📝 **الأوامر:**\nش <أغنية> - تشغيل\nس - تخطي\nاسكت - وقف\nقلل - تكرار\nصوت <رقم> - تغيير الصوت")
        return
    
    # إذا مش في روم صوتي
    if not ctx.author.voice:
        await ctx.send("🎧 انت مش في روم صوتي!")
        return
    
    # دخل الروم تلقائي إذا مش داخل
    if not ctx.voice_client:
        try:
            await ctx.author.voice.channel.connect()
        except:
            await ctx.send("❌ ما قدرتش أدخل")
            return
    
    # إذا في روم مختلف، انتقل له
    elif ctx.voice_client.channel != ctx.author.voice.channel:
        try:
            await ctx.voice_client.move_to(ctx.author.voice.channel)
        except:
            pass
    
    # بحث عن الأغنية
    msg = await ctx.send("🔍 بجيب الأغنية...")
    song = search_song(query)
    
    if not song:
        await msg.edit(content="❌ ما لقيتش الأغنية")
        return
    
    await msg.delete()
    
    # إعداد السيرفر
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    
    # إذا مش شغال حاجة، شغل مباشرة
    if not ctx.voice_client.is_playing() and not ctx.voice_client.is_paused():
        await play_song(ctx, song)
    else:
        # أضف للقائمة
        queues[guild_id].append(song)
        await ctx.send(f"➕ **أضفت للقائمة:** {song['title'][:60]}")

@bot.command(name="س")
async def skip_cmd(ctx):
    """⏭ **س** - تخطي الأغنية"""
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("✅ تخطيت الأغنية")
        await asyncio.sleep(0.5)
        await play_next(ctx)
    else:
        await ctx.send("❌ مفيش أغنية")

@bot.command(name="اسكت")
async def stop_cmd(ctx):
    """⏹ **اسكت** - وقف التشغيل"""
    if ctx.voice_client:
        ctx.voice_client.stop()
        guild_id = ctx.guild.id
        setup_guild(guild_id)
        queues[guild_id].clear()
        now_playing[guild_id] = None
        await ctx.send("🛑 وقفت كل حاجة")
    else:
        await ctx.send("❌ مش شغال")

@bot.command(name="قلل")
async def loop_cmd(ctx):
    """🔂 **قلل** - تكرار الأغنية"""
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    
    is_looping[guild_id] = not is_looping[guild_id]
    status = "✅ فعّل" if is_looping[guild_id] else "❌ طفّى"
    await ctx.send(f"🔂 التكرار: {status}")

@bot.command(name="صوت")
async def volume_cmd(ctx, vol: int = None):
    """🔊 **صوت <رقم>** - تغيير الصوت (مع بقاء الباس)"""
    if vol is None:
        guild_id = ctx.guild.id
        setup_guild(guild_id)
        current_vol = int(volumes[guild_id] * 100)
        current_bass = bass_boost[guild_id]
        await ctx.send(f"🔊 الصوت الحالي: {current_vol}%\n🎵 الباس: {current_bass}")
        return
    
    if vol < 0 or vol > 200:
        await ctx.send("❌ الصوت من 0 لـ 200 بس")
        return
    
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    
    # حفظ مستوى الصوت الجديد
    volumes[guild_id] = vol / 100.0
    
    # إذا كان البوت شغال، غير الصوت على طول
    if ctx.voice_client and (ctx.voice_client.is_playing() or ctx.voice_client.is_paused()):
        # إعادة تشغيل بنفس المكان
        if now_playing.get(guild_id):
            # أوقف مؤقت
            if ctx.voice_client.is_playing():
                ctx.voice_client.pause()
            
            # شغل من جديد بنفس الأغنية
            song = now_playing[guild_id]
            
            # الحصول على إعدادات الصوت الجديدة مع الباس
            ffmpeg_opts = get_ffmpeg_options(guild_id)
            source = FFmpegPCMAudio(song['url'], **ffmpeg_opts)
            
            def after_playing(error):
                coro = play_next(ctx)
                asyncio.run_coroutine_threadsafe(coro, bot.loop)
            
            ctx.voice_client.play(source, after=after_playing)
    
    await ctx.send(f"🔊 غيرت الصوت لـ {vol}% (الباس لسة شغال 🎵)")

@bot.command(name="باس")
async def bass_cmd(ctx, bass: int = None):
    """🎵 **باس <رقم>** - تغيير قوة الباس"""
    if bass is None:
        guild_id = ctx.guild.id
        setup_guild(guild_id)
        current_bass = bass_boost[guild_id]
        await ctx.send(f"🎵 الباس الحالي: {current_bass}\n(من 0 لـ 20، الافتراضي 10)")
        return
    
    if bass < 0 or bass > 20:
        await ctx.send("❌ الباس من 0 لـ 20 بس")
        return
    
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    bass_boost[guild_id] = bass
    
    # إذا كان البوت شغال، طبق التغيير فوراً
    if ctx.voice_client and (ctx.voice_client.is_playing() or ctx.voice_client.is_paused()):
        if now_playing.get(guild_id):
            # أوقف مؤقت
            was_playing = ctx.voice_client.is_playing()
            if was_playing:
                ctx.voice_client.pause()
            
            # شغل من جديد
            song = now_playing[guild_id]
            ffmpeg_opts = get_ffmpeg_options(guild_id)
            source = FFmpegPCMAudio(song['url'], **ffmpeg_opts)
            
            def after_playing(error):
                coro = play_next(ctx)
                asyncio.run_coroutine_threadsafe(coro, bot.loop)
            
            ctx.voice_client.play(source, after=after_playing)
    
    await ctx.send(f"🎵 غيرت الباس لـ {bass}")

@bot.command(name="دخل")
async def join_cmd(ctx):
    """🎧 **دخل** - دخول الروم الصوتي"""
    if not ctx.author.voice:
        await ctx.send("❌ انت مش في روم صوتي")
        return
    
    try:
        await ctx.author.voice.channel.connect()
        await ctx.send(f"✅ دخلت {ctx.author.voice.channel.name}")
    except:
        await ctx.send("❌ ما قدرتش أدخل")

@bot.command(name="اطلع")
async def leave_cmd(ctx):
    """🚪 **اطلع** - الخروج من الروم"""
    if ctx.voice_client:
        guild_id = ctx.guild.id
        setup_guild(guild_id)
        queues[guild_id].clear()
        now_playing[guild_id] = None
        
        await ctx.voice_client.disconnect()
        await ctx.send("👋 طلعت")
    else:
        await ctx.send("❌ مش داخل")

@bot.command(name="قائمة")
async def queue_cmd(ctx):
    """📋 **قائمة** - عرض قائمة الانتظار"""
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    
    if not now_playing.get(guild_id) and not queues[guild_id]:
        await ctx.send("📭 القائمة فاضية")
        return
    
    text = ""
    if now_playing.get(guild_id):
        text += f"🎶 **الحالية:** {now_playing[guild_id]['title'][:50]}\n"
    
    if queues[guild_id]:
        text += f"📋 **القائمة ({len(queues[guild_id])}):**\n"
        for i, song in enumerate(list(queues[guild_id])[:5], 1):
            text += f"{i}. {song['title'][:40]}\n"
        
        if len(queues[guild_id]) > 5:
            text += f"... +{len(queues[guild_id]) - 5} أغاني"
    
    await ctx.send(text)

@bot.command(name="مسح")
async def clear_cmd(ctx):
    """🧹 **مسح** - مسح القائمة"""
    guild_id = ctx.guild.id
    setup_guild(guild_id)
    queues[guild_id].clear()
    await ctx.send("✅ مسحت القائمة")

# ============================================
# تشغيل البوت
# ============================================
if __name__ == "__main__":
    print("🎵 بوت الموسيقى السريع 🎵")
    print("🎵 مع باس قوي! 🎵")
    bot.run(TOKEN)