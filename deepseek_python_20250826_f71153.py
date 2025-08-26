import os
import logging
import asyncio
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import yt_dlp
import requests
from moviepy.editor import ImageClip, AudioFileClip
from PIL import Image
import aiohttp
import tempfile
import subprocess

# إعدادات البوت
TOKEN = "8422144836:AAF4E7WOtYWBfbXmyQVGzgFclSzv8ibsK-c"
BOT_USERNAME = "@zz7v0"
OWNER_ID = 8422144836  # معرّف المالك (يجب تغييره لمعرفك الحقيقي)

# إعداد التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# مجلد التخزين المؤقت
TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)

# دقة الفيديو المتاحة
RESOLUTIONS = {
    "144p": "256x144",
    "240p": "426x240",
    "360p": "640x360",
    "480p": "854x480",
    "720p": "1280x720",
    "1080p": "1920x1080",
    "1440p": "2560x1440",
    "2160p": "3840x2160"
}

# منصات التواصل الاجتماعي المدعومة
SUPPORTED_PLATFORMS = [
    "YouTube", "Twitter/X", "Instagram", "Facebook", 
    "TikTok", "Reddit", "LinkedIn", "Pinterest",
    "Snapchat", "Twitch", "Vimeo", "Dailymotion",
    "Likee", "Bigo", "Douyin", "Weibo"
]

# حالة المستخدمين
user_data = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("📥 تنزيل فيديو", callback_data='download_video')],
        [InlineKeyboardButton("🎬 إنشاء فيديو من صورة وصوت", callback_data='create_video')],
        [InlineKeyboardButton("ℹ️ المساعدة", callback_data='help')],
        [InlineKeyboardButton("📊 إحصائيات البوت", callback_data='bot_stats')]
    ]
    
    if user_id == OWNER_ID:
        keyboard.append([InlineKeyboardButton("👑 لوحة التحكم", callback_data='admin_panel')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = f"""
مرحباً {update.effective_user.first_name}! 👋

أنا بوت متخصص في تحميل وإنشاء الفيديوهات. 🎥

✨ <b>الميزات المتاحة:</b>
• تنزيل الفيديوهات من مختلف منصات التواصل الاجتماعي
• إنشاء فيديو من صورة وصوت
• دعم أكثر من 16 منصة مختلفة
• خيارات متعددة للدقة وجودة الصوت
• واجهة مستبدلة حديثة وسهلة الاستخدام

اختر أحد الخيارات أدناه للبدء:"""
    
    await update.message.reply_text(welcome_text, parse_mode='HTML', reply_markup=reply_markup)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
🆘 <b>دليل استخدام البوت</b>

📥 <b>تنزيل الفيديوهات:</b>
• أرسل رابط الفيديو من أي منصة وسأقوم بتنزيله لك
• يمكنك اختيار الدقة المطلوبة قبل التنزيل
• يدعم الصوت فقط بجودة عالية

🎬 <b>إنشاء فيديو من صورة وصوت:</b>
• اختر الخيار من القائمة الرئيسية
• أرسل الصورة أولاً ثم أرسل الملف الصوتي
• اختر الدقة المناسبة وسأنشئ الفيديو لك

📊 <b>المعلومات المعروضة:</b>
• حجم الفيديو النهائي
• دقة الفيديو
• جودة الصوت
• مدة الفيديو

📋 <b>المنصات المدعومة:</b>
"""
    
    platforms_text = "\n".join([f"• {platform}" for platform in SUPPORTED_PLATFORMS])
    platforms_text += "\n\n📞 <b>للتواصل والدعم:</b> @zz7v0"
    
    await update.message.reply_text(help_text + platforms_text, parse_mode='HTML')

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if query.data == 'download_video':
        user_data[user_id] = {'mode': 'download'}
        await query.edit_message_text(
            "📥 <b>وضع التنزيل</b>\n\n"
            "أرسل لي رابط الفيديو الذي تريد تنزيله.\n\n"
            "✅ <b>المنصات المدعومة:</b>\n"
            "يوتيوب، إنستغرام، تويتر، فيسبوك، تيك توك، وغيرها الكثير...\n\n"
            "📝 <b>ملاحظة:</b> بعد إرسال الرابط، يمكنك اختيار الدقة المطلوبة.",
            parse_mode='HTML'
        )
    
    elif query.data == 'create_video':
        user_data[user_id] = {'mode': 'create', 'step': 'waiting_image'}
        await query.edit_message_text(
            "🎬 <b>إنشاء فيديو من صورة وصوت</b>\n\n"
            "الخطوة 1/2: أرسل الصورة التي تريد استخدامها كخلفية للفيديو.\n\n"
            "📸 <b>نصائح للصورة:</b>\n"
            "• اختر صورة عالية الجودة\n"
            "• تجنب الصور المشوشة\n"
            "• الصورة سيتم تعديل حجمها حسب الدقة المختارة",
            parse_mode='HTML'
        )
    
    elif query.data == 'help':
        await help_command_from_button(update, context)
    
    elif query.data == 'admin_panel' and user_id == OWNER_ID:
        await show_admin_panel(update, context)
    
    elif query.data == 'bot_stats':
        await show_bot_stats(update, context)
    
    elif query.data.startswith('resolution_'):
        resolution = query.data.split('_')[1]
        await handle_resolution_selection(update, context, resolution)
    
    elif query.data == 'back_to_main':
        await start_from_button(update, context)

async def help_command_from_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await help_command(update, context)

async def start_from_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await start(update, context)

async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_count = len(user_data)
    
    # الحصول على إحصائيات استخدام البوت
    total_users = user_count
    active_today = sum(1 for user_id, data in user_data.items() if 'last_active' in data)
    
    admin_text = f"""
👑 <b>لوحة تحكم المسؤول</b>

📊 <b>الإحصائيات:</b>
• عدد المستخدمين النشطين: {total_users}
• المستخدمين النشطين اليوم: {active_today}
• المساحة المتاحة: {get_disk_usage()}

⚙️ <b>خيارات المسؤول:</b>
"""
    
    keyboard = [
        [InlineKeyboardButton("🔄 تحديث الإحصائيات", callback_data='admin_panel')],
        [InlineKeyboardButton("📊 إحصائيات مفصلة", callback_data='detailed_stats')],
        [InlineKeyboardButton("◀️ العودة للرئيسية", callback_data='back_to_main')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(admin_text, parse_mode='HTML', reply_markup=reply_markup)

async def show_bot_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_count = len(user_data)
    active_today = sum(1 for user_id, data in user_data.items() if 'last_active' in data)
    
    stats_text = f"""
📊 <b>إحصائيات البوت</b>

• عدد المستخدمين النشطين: {user_count}
• المستخدمين النشطين اليوم: {active_today}
• المساحة المتاحة: {get_disk_usage()}

🛠 <b>الميزات المدعومة:</b>
• تنزيل من {len(SUPPORTED_PLATFORMS)} منصة مختلفة
• دعم 8 مستويات دقة مختلفة
• إنشاء فيديو من صورة وصوت
• واجهة مستخدم تفاعلية

📞 <b>الدعم الفني:</b> @zz7v0
"""
    
    keyboard = [[InlineKeyboardButton("◀️ العودة للرئيسية", callback_data='back_to_main')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(stats_text, parse_mode='HTML', reply_markup=reply_markup)

def get_disk_usage():
    """الحصول على معلومات استخدام المساحة"""
    try:
        total, used, free = os.statvfs('/')
        total_gb = (total * free) / (2**30)
        used_gb = (used * free) / (2**30)
        free_gb = (free * free) / (2**30)
        return f"{used_gb:.2f}GB / {total_gb:.2f}GB (متاح: {free_gb:.2f}GB)"
    except:
        return "غير متاح"

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    message = update.message
    
    # تحديث وقت النشاط الأخير
    if user_id not in user_data:
        user_data[user_id] = {}
    user_data[user_id]['last_active'] = datetime.now()
    
    if user_id not in user_data:
        await message.reply_text("يرجى استخدام /start للبدء")
        return
    
    user_mode = user_data[user_id].get('mode')
    
    if user_mode == 'download':
        if message.text and (message.text.startswith('http') or 'http' in message.text):
            await handle_download_request(update, context, message.text)
        else:
            await message.reply_text("❌ يرجى إرسال رابط صحيح لفيديو أو استخدام /start للعودة")
    
    elif user_mode == 'create':
        if user_data[user_id].get('step') == 'waiting_image':
            if message.photo:
                # حفظ الصورة
                file_id = message.photo[-1].file_id
                file = await context.bot.get_file(file_id)
                image_path = f"{TEMP_DIR}/{user_id}_image.jpg"
                await file.download_to_drive(image_path)
                user_data[user_id]['image_path'] = image_path
                user_data[user_id]['step'] = 'waiting_audio'
                await message.reply_text(
                    "✅ تم حفظ الصورة بنجاح!\n\n"
                    "الخطوة 2/2: أرسل الملف الصوتي الآن.\n\n"
                    "🎵 <b>نصائح للصوت:</b>\n"
                    "• يمكنك إرسال ملف صوتي أو تسجيل صوتي\n"
                    "• كلما كانت جودة الصوت أفضل، كانت النتيجة أفضل",
                    parse_mode='HTML'
                )
            else:
                await message.reply_text("❌ يرجى إرسال صورة صحيحة")
        
        elif user_data[user_id].get('step') == 'waiting_audio':
            if message.audio or message.voice or (message.document and message.document.mime_type.startswith('audio/')):
                # حفظ الملف الصوتي
                if message.audio:
                    file_id = message.audio.file_id
                    file_name = message.audio.file_name or "audio_file"
                elif message.voice:
                    file_id = message.voice.file_id
                    file_name = "voice_message.ogg"
                else:
                    file_id = message.document.file_id
                    file_name = message.document.file_name or "audio_file"
                
                file = await context.bot.get_file(file_id)
                audio_ext = os.path.splitext(file_name)[1] or '.mp3'
                audio_path = f"{TEMP_DIR}/{user_id}_audio{audio_ext}"
                await file.download_to_drive(audio_path)
                user_data[user_id]['audio_path'] = audio_path
                user_data[user_id]['step'] = 'select_resolution'
                
                # عرض خيارات الدقة
                keyboard = [
                    [InlineKeyboardButton("SD - 480p", callback_data='resolution_480p'),
                     InlineKeyboardButton("HD - 720p", callback_data='resolution_720p')],
                    [InlineKeyboardButton("FHD - 1080p", callback_data='resolution_1080p'),
                     InlineKeyboardButton("4K - 2160p", callback_data='resolution_2160p')],
                    [InlineKeyboardButton("◀️ إلغاء", callback_data='back_to_main')]
                ]
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                await message.reply_text(
                    "🎬 اختر دقة الفيديو المطلوبة:",
                    reply_markup=reply_markup
                )
            else:
                await message.reply_text("❌ يرجى إرسال ملف صوتي صحيح")

async def handle_download_request(update: Update, context: ContextTypes.DEFAULT_TYPE, url: str):
    user_id = update.effective_user.id
    message = update.message
    
    try:
        # عرض رسالة الانتظار
        wait_msg = await message.reply_text("⏳ جاري التحقق من الرابط واستخلاص المعلومات...")
        
        # التحقق من صحة الرابط
        ydl_opts = {'quiet': True, 'no_warnings': True, 'extract_flat': False}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        
        # حفظ معلومات الفيديو
        user_data[user_id]['video_info'] = info
        user_data[user_id]['video_url'] = url
        
        # عرض خيارات الدقة
        keyboard = [
            [InlineKeyboardButton("منخفضة - 360p", callback_data='resolution_360p'),
             InlineKeyboardButton("متوسطة - 480p", callback_data='resolution_480p')],
            [InlineKeyboardButton("عالية - 720p", callback_data='resolution_720p'),
             InlineKeyboardButton("فائقة - 1080p", callback_data='resolution_1080p')],
            [InlineKeyboardButton("🔊 صوت فقط (أعلى جودة)", callback_data='resolution_audio_only')],
            [InlineKeyboardButton("◀️ إلغاء", callback_data='back_to_main')]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        title = info.get('title', 'فيديو')
        duration = info.get('duration', 0)
        duration_str = f"{duration // 60}:{duration % 60:02d}" if duration else "غير معروف"
        
        # حذف رسالة الانتظار
        await context.bot.delete_message(chat_id=message.chat_id, message_id=wait_msg.message_id)
        
        await message.reply_text(
            f"📹 <b>معلومات الفيديو</b>\n\n"
            f"• العنوان: {title[:50]}...\n"
            f"• المدة: {duration_str}\n"
            f"• المنصة: {info.get('extractor', 'غير معروفة')}\n\n"
            f"📊 اختر الدقة/الجودة المطلوبة:",
            parse_mode='HTML',
            reply_markup=reply_markup
        )
    
    except Exception as e:
        logger.error(f"Error extracting video info: {e}")
        await message.reply_text(
            "❌ تعذر تحميل معلومات الفيديو. يرجى التأكد من:\n"
            "• أن الرابط صحيح ومباشر\n"
            "• أن الفيديو غير محمي بكلمة مرور\n"
            "• أن المنصة مدعومة\n\n"
            "🔄 يمكنك المحاولة مرة أخرى أو تجربة رابط من منصة أخرى."
        )

async def handle_resolution_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, resolution: str):
    query = update.callback_query
    user_id = query.from_user.id
    
    await query.answer()
    processing_msg = await query.edit_message_text(f"⏳ جاري المعالجة لـ {resolution}...")
    
    try:
        if user_data[user_id].get('mode') == 'download':
            url = user_data[user_id].get('video_url')
            await download_video(update, context, url, resolution, processing_msg)
        
        elif user_data[user_id].get('mode') == 'create':
            image_path = user_data[user_id].get('image_path')
            audio_path = user_data[user_id].get('audio_path')
            await create_video_from_image_audio(update, context, image_path, audio_path, resolution, processing_msg)
    
    except Exception as e:
        logger.error(f"Error processing {resolution}: {e}")
        await query.edit_message_text("❌ حدث خطأ أثناء المعالجة. يرجى المحاولة مرة أخرى.")

async def download_video(update: Update, context: ContextTypes.DEFAULT_TYPE, url: str, resolution: str, processing_msg):
    query = update.callback_query
    user_id = query.from_user.id
    
    try:
        if resolution == 'audio_only':
            # تنزيل الصوت فقط
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': f'{TEMP_DIR}/%(id)s.%(ext)s',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '320',
                }],
                'progress_hooks': [lambda d: dl_progress_hook(d, context, processing_msg)],
            }
            format_name = 'أعلى جودة صوت'
        else:
            # تنزيل الفيديو بالدقة المطلوبة
            res_value = int(resolution[:-1])
            ydl_opts = {
                'format': f'bestvideo[height<={res_value}]+bestaudio/best[height<={res_value}]',
                'outtmpl': f'{TEMP_DIR}/%(id)s.%(ext)s',
                'merge_output_format': 'mp4',
                'progress_hooks': [lambda d: dl_progress_hook(d, context, processing_msg)],
            }
            format_name = f'دقة {resolution}'
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info)
            if resolution == 'audio_only':
                file_path = file_path.replace('.webm', '.mp3').replace('.m4a', '.mp3')
        
        # إرسال الملف للمستخدم
        file_size = os.path.getsize(file_path) / (1024 * 1024)  # حجم الملف بالميجابايت
        
        if resolution == 'audio_only':
            await context.bot.send_audio(
                chat_id=query.message.chat_id,
                audio=open(file_path, 'rb'),
                caption=f"🎵 <b>تم تحميل الصوت بنجاح</b>\n\n"
                       f"• الجودة: 320kbps\n"
                       f"• الحجم: {file_size:.2f} MB\n"
                       f"• المدة: {info.get('duration', 0)} ثانية",
                parse_mode='HTML'
            )
        else:
            # الحصول على معلومات الدقة الفعلية
            cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', 
                  '-show_entries', 'stream=width,height', '-of', 'csv=p=0', file_path]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            dimensions = result.stdout.decode().strip().split(',')
            actual_res = f"{dimensions[0]}x{dimensions[1]}" if len(dimensions) == 2 else resolution
            
            await context.bot.send_video(
                chat_id=query.message.chat_id,
                video=open(file_path, 'rb'),
                caption=f"✅ <b>تم التحميل بنجاح</b>\n\n"
                       f"• الدقة: {actual_res}\n"
                       f"• الحجم: {file_size:.2f} MB\n"
                       f"• المدة: {info.get('duration', 0)} ثانية\n"
                       f"• الجودة: {format_name}",
                parse_mode='HTML',
                supports_streaming=True
            )
        
        # تنظيف الملف المؤقت
        os.remove(file_path)
        
    except Exception as e:
        logger.error(f"Error downloading video: {e}")
        await processing_msg.edit_text("❌ فشل في تحميل الفيديو. يرجى المحاولة مرة أخرى.")

def dl_progress_hook(d, context, processing_msg):
    if d['status'] == 'downloading':
        percent = d.get('_percent_str', '0%')
        speed = d.get('_speed_str', 'N/A')
        eta = d.get('_eta_str', 'N/A')
        
        # تحديث رسالة التقدم (كل 5% لتجنب التكرار الكثير)
        if '_percent_str' in d and int(float(d['_percent_str'].replace('%', ''))) % 5 == 0:
            asyncio.run_coroutine_threadsafe(
                processing_msg.edit_text(f"⏳ جاري التحميل... {percent}\nالسرعة: {speed} | الوقت المتبقي: {eta}"),
                context.application.create_task
            )

async def create_video_from_image_audio(update: Update, context: ContextTypes.DEFAULT_TYPE, image_path: str, audio_path: str, resolution: str, processing_msg):
    query = update.callback_query
    user_id = query.from_user.id
    
    try:
        await processing_msg.edit_text("⏳ جاري معالجة الصوت...")
        
        # تحميل الصوت
        audio = AudioFileClip(audio_path)
        duration = audio.duration
        
        await processing_msg.edit_text("⏳ جاري معالجة الصورة...")
        
        # تحضير الصورة
        image = Image.open(image_path)
        width, height = map(int, RESOLUTIONS[resolution].split('x'))
        image = image.resize((width, height), Image.LANCZOS)
        prepared_image_path = f"{TEMP_DIR}/{user_id}_prepared_image.jpg"
        image.save(prepared_image_path)
        
        await processing_msg.edit_text("⏳ جاري إنشاء الفيديو...")
        
        # إنشاء الفيديو
        video = ImageClip(prepared_image_path, duration=duration)
        video = video.set_audio(audio)
        
        # حفظ الفيديو
        output_path = f"{TEMP_DIR}/{user_id}_output.mp4"
        video.write_videofile(
            output_path, 
            fps=24, 
            codec='libx264', 
            audio_codec='aac',
            ffmpeg_params=['-crf', '23'],
            verbose=False,
            logger=None
        )
        
        # إرسال الفيديو
        file_size = os.path.getsize(output_path) / (1024 * 1024)  # حجم الملف بالميجابايت
        
        await context.bot.send_video(
            chat_id=query.message.chat_id,
            video=open(output_path, 'rb'),
            caption=f"🎬 <b>تم إنشاء الفيديو بنجاح!</b>\n\n"
                   f"• الدقة: {resolution}\n"
                   f"• الحجم: {file_size:.2f} MB\n"
                   f"• المدة: {duration:.2f} ثانية\n"
                   f"• جودة الصوت: 320kbps",
            parse_mode='HTML',
            supports_streaming=True
        )
        
        # تنظيف الملفات المؤقتة
        for path in [image_path, audio_path, prepared_image_path, output_path]:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except:
                    pass
        
        # مسح بيانات المستخدم
        if user_id in user_data:
            del user_data[user_id]
    
    except Exception as e:
        logger.error(f"Error creating video: {e}")
        await processing_msg.edit_text("❌ فشل في إنشاء الفيديو. يرجى المحاولة مرة أخرى.")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(msg="Exception occurred:", exc_info=context.error)
    
    if update and update.effective_message:
        await update.effective_message.reply_text(
            "❌ حدث خطأ غير متوقع. يرجى المحاولة مرة أخرى لاحقًا.\n\n"
            "📞 للدعم الفني: @zz7v0"
        )

def main():
    # إنشاء تطبيق البوت
    application = Application.builder().token(TOKEN).build()
    
    # إضافة المعالجات
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT | filters.PHOTO | filters.AUDIO | filters.VOICE | filters.Document.ALL, handle_message))
    
    # معالج الأخطاء
    application.add_error_handler(error_handler)
    
    # بدء البوت
    print("البوت يعمل...")
    print(f"اسم البوت: {BOT_USERNAME}")
    print(f"معرف المالك: {OWNER_ID}")
    application.run_polling()

if __name__ == '__main__':
    main()