import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from PIL import Image, ImageEnhance, ImageFilter
import io
import random
import requests
from datetime import datetime

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot token from environment variable
TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set")

# User sessions storage
user_sessions = {}

class ImageEditor:
    @staticmethod
    def flip_horizontal(image):
        return image.transpose(Image.FLIP_LEFT_RIGHT)
    
    @staticmethod
    def flip_vertical(image):
        return image.transpose(Image.FLIP_TOP_BOTTOM)
    
    @staticmethod
    def rotate_90(image):
        return image.rotate(-90, expand=True)
    
    @staticmethod
    def rotate_180(image):
        return image.rotate(180, expand=True)
    
    @staticmethod
    def rotate_270(image):
        return image.rotate(90, expand=True)
    
    @staticmethod
    def grayscale(image):
        return image.convert('L')
    
    @staticmethod
    def sepia(image):
        sepia_filter = [0.393, 0.769, 0.189, 0, 0.349, 0.686, 0.168, 0, 0.272, 0.534, 0.131, 0]
        img = image.convert('RGB')
        width, height = img.size
        pixels = img.load()
        
        for x in range(width):
            for y in range(height):
                r, g, b = pixels[x, y]
                new_r = min(255, int(r * 0.393 + g * 0.769 + b * 0.189))
                new_g = min(255, int(r * 0.349 + g * 0.686 + b * 0.168))
                new_b = min(255, int(r * 0.272 + g * 0.534 + b * 0.131))
                pixels[x, y] = (new_r, new_g, new_b)
        
        return img
    
    @staticmethod
    def brightness(image, factor=1.2):
        enhancer = ImageEnhance.Brightness(image)
        return enhancer.enhance(factor)
    
    @staticmethod
    def contrast(image, factor=1.2):
        enhancer = ImageEnhance.Contrast(image)
        return enhancer.enhance(factor)
    
    @staticmethod
    def blur(image):
        return image.filter(ImageFilter.BLUR)
    
    @staticmethod
    def sharpen(image):
        return image.filter(ImageFilter.SHARPEN)
    
    @staticmethod
    def resize(image, width, height):
        return image.resize((width, height))

# Command handlers
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when /start is issued."""
    user = update.effective_user
    welcome_message = (
        f"🎨 Welcome to PixFlipBot, {user.first_name}!\n\n"
        "I can help you edit your images with various effects and transformations.\n\n"
        "📸 **How to use:**\n"
        "1. Send me any image\n"
        "2. Choose from the available effects\n"
        "3. Get your edited image instantly!\n\n"
        "✨ **Available effects:**\n"
        "• Flip Horizontal\n"
        "• Flip Vertical\n"
        "• Rotate (90°, 180°, 270°)\n"
        "• Grayscale\n"
        "• Sepia\n"
        "• Brightness\n"
        "• Contrast\n"
        "• Blur\n"
        "• Sharpen\n"
        "• Reset to Original\n\n"
        "Send me an image to get started!"
    )
    await update.message.reply_text(welcome_message)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when /help is issued."""
    help_text = (
        "🤖 **PixFlipBot Help**\n\n"
        "**Commands:**\n"
        "/start - Start the bot\n"
        "/help - Show this help message\n"
        "/effects - List all available effects\n"
        "/cancel - Cancel current operation\n\n"
        "**How to edit:**\n"
        "1. Send an image\n"
        "2. Click on the effect buttons\n"
        "3. The edited image will be sent to you\n\n"
        "**Tips:**\n"
        "• You can apply multiple effects\n"
        "• Use 'Reset' to start over\n"
        "• Use /cancel to clear your session"
    )
    await update.message.reply_text(help_text)

async def effects_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show available effects."""
    effects_text = (
        "🎨 **Available Effects:**\n\n"
        "🔄 **Flip & Rotate**\n"
        "• Flip Horizontal\n"
        "• Flip Vertical\n"
        "• Rotate 90°\n"
        "• Rotate 180°\n"
        "• Rotate 270°\n\n"
        "🎯 **Filters**\n"
        "• Grayscale\n"
        "• Sepia\n\n"
        "🌟 **Adjustments**\n"
        "• Brightness\n"
        "• Contrast\n\n"
        "🖌️ **Blur & Sharpen**\n"
        "• Blur\n"
        "• Sharpen\n\n"
        "Send an image first, then choose an effect!"
    )
    await update.message.reply_text(effects_text)

async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel current operation."""
    user_id = update.effective_user.id
    if user_id in user_sessions:
        del user_sessions[user_id]
        await update.message.reply_text("✅ Operation cancelled. Your session has been cleared.")
    else:
        await update.message.reply_text("ℹ️ No active session to cancel.")

async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle image uploads."""
    user_id = update.effective_user.id
    
    # Get the photo
    photo = update.message.photo[-1]
    file = await context.bot.get_file(photo.file_id)
    
    # Download image
    image_bytes = await file.download_as_bytearray()
    image = Image.open(io.BytesIO(image_bytes))
    
    # Store in session
    user_sessions[user_id] = {
        'original': image.copy(),
        'current': image.copy(),
        'file_id': photo.file_id
    }
    
    # Show effect buttons
    keyboard = [
        [InlineKeyboardButton("↔️ Flip Horizontal", callback_data='flip_h')],
        [InlineKeyboardButton("↕️ Flip Vertical", callback_data='flip_v')],
        [InlineKeyboardButton("🔄 Rotate 90°", callback_data='rotate_90')],
        [InlineKeyboardButton("🔄 Rotate 180°", callback_data='rotate_180')],
        [InlineKeyboardButton("🔄 Rotate 270°", callback_data='rotate_270')],
        [InlineKeyboardButton("⚪ Grayscale", callback_data='grayscale')],
        [InlineKeyboardButton("🟫 Sepia", callback_data='sepia')],
        [InlineKeyboardButton("☀️ Brightness", callback_data='brightness')],
        [InlineKeyboardButton("🌓 Contrast", callback_data='contrast')],
        [InlineKeyboardButton("💫 Blur", callback_data='blur')],
        [InlineKeyboardButton("✨ Sharpen", callback_data='sharpen')],
        [InlineKeyboardButton("🔄 Reset", callback_data='reset')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "✅ Image received! Choose an effect:",
        reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle button presses."""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    
    if user_id not in user_sessions:
        await query.edit_message_text(
            "❌ No image found! Please send an image first."
        )
        return
    
    session = user_sessions[user_id]
    original_image = session['original']
    current_image = session['current'].copy()
    
    effect = query.data
    effect_name = ""
    
    try:
        # Apply effect
        if effect == 'flip_h':
            current_image = ImageEditor.flip_horizontal(current_image)
            effect_name = "↔️ Flip Horizontal"
        elif effect == 'flip_v':
            current_image = ImageEditor.flip_vertical(current_image)
            effect_name = "↕️ Flip Vertical"
        elif effect == 'rotate_90':
            current_image = ImageEditor.rotate_90(current_image)
            effect_name = "🔄 Rotate 90°"
        elif effect == 'rotate_180':
            current_image = ImageEditor.rotate_180(current_image)
            effect_name = "🔄 Rotate 180°"
        elif effect == 'rotate_270':
            current_image = ImageEditor.rotate_270(current_image)
            effect_name = "🔄 Rotate 270°"
        elif effect == 'grayscale':
            current_image = ImageEditor.grayscale(current_image)
            effect_name = "⚪ Grayscale"
        elif effect == 'sepia':
            current_image = ImageEditor.sepia(current_image)
            effect_name = "🟫 Sepia"
        elif effect == 'brightness':
            current_image = ImageEditor.brightness(current_image)
            effect_name = "☀️ Brightness"
        elif effect == 'contrast':
            current_image = ImageEditor.contrast(current_image)
            effect_name = "🌓 Contrast"
        elif effect == 'blur':
            current_image = ImageEditor.blur(current_image)
            effect_name = "💫 Blur"
        elif effect == 'sharpen':
            current_image = ImageEditor.sharpen(current_image)
            effect_name = "✨ Sharpen"
        elif effect == 'reset':
            current_image = original_image.copy()
            effect_name = "🔄 Reset"
        else:
            await query.edit_message_text("❌ Unknown effect!")
            return
        
        # Save session
        session['current'] = current_image
        
        # Convert to bytes
        img_byte_arr = io.BytesIO()
        current_image.save(img_byte_arr, format='PNG')
        img_byte_arr.seek(0)
        
        # Send edited image
        await query.edit_message_text(f"✅ Applied: {effect_name}")
        
        # Show buttons again
        keyboard = [
            [InlineKeyboardButton("↔️ Flip Horizontal", callback_data='flip_h')],
            [InlineKeyboardButton("↕️ Flip Vertical", callback_data='flip_v')],
            [InlineKeyboardButton("🔄 Rotate 90°", callback_data='rotate_90')],
            [InlineKeyboardButton("🔄 Rotate 180°", callback_data='rotate_180')],
            [InlineKeyboardButton("🔄 Rotate 270°", callback_data='rotate_270')],
            [InlineKeyboardButton("⚪ Grayscale", callback_data='grayscale')],
            [InlineKeyboardButton("🟫 Sepia", callback_data='sepia')],
            [InlineKeyboardButton("☀️ Brightness", callback_data='brightness')],
            [InlineKeyboardButton("🌓 Contrast", callback_data='contrast')],
            [InlineKeyboardButton("💫 Blur", callback_data='blur')],
            [InlineKeyboardButton("✨ Sharpen", callback_data='sharpen')],
            [InlineKeyboardButton("🔄 Reset", callback_data='reset')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo=img_byte_arr,
            caption="Your edited image! Choose another effect or send a new image.",
            reply_markup=reply_markup
        )
        
    except Exception as e:
        logger.error(f"Error applying effect: {e}")
        await query.edit_message_text(
            "❌ Sorry, there was an error processing your image. Please try again."
        )

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors."""
    logger.error(f"Update {update} caused error {context.error}")

def main():
    """Start the bot."""
    # Create application
    application = Application.builder().token(TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("effects", effects_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    
    # Add message handler for images
    application.add_handler(MessageHandler(filters.PHOTO, handle_image))
    
    # Add callback query handler for buttons
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    logger.info("Bot started...")
    application.run_polling()

if __name__ == '__main__':
    main()
