#!/usr/bin/env python3
"""Kana Foods Customer Order Bot (Render-ready)

- Shows products with inline Buy buttons
- Asks for quantity, confirms, and sends order to admin Telegram ID
- Reads BOT_TOKEN and ADMIN_ID from environment variables
"""

import os
import logging
from typing import Dict
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID_ENV = os.getenv('ADMIN_ID')
if not BOT_TOKEN or not ADMIN_ID_ENV:
    raise RuntimeError('Environment variables BOT_TOKEN and ADMIN_ID are required. Set them in Render Environment.')

try:
    ADMIN_ID = int(ADMIN_ID_ENV)
except Exception:
    raise RuntimeError('ADMIN_ID must be a numeric Telegram user id.')

PRODUCTS: Dict[str, int] = {
    "Mozzarella cheese": 800,
    "Provolone cheese": 930,
    "Table butter": 240,
    "Chicken": 650,
    "Breast chicken": 920,
}

ASK_QTY, CONFIRM = range(2)

def product_keyboard():
    keyboard = []
    for name in PRODUCTS.keys():
        keyboard.append([InlineKeyboardButton(f"Buy {name}", callback_data=f"BUY|{name}")])
    keyboard.append([InlineKeyboardButton("Refresh Menu", callback_data="MENU")])
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "🍽️ *Kana Foods Menu*\n\n"
    for n, p in PRODUCTS.items():
        text += f"• {n} — {p} birr\n"
    text += "\nSelect a product below:"
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=product_keyboard())

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data == "MENU":
        await query.edit_message_text("Select from our fresh menu below 👇", reply_markup=product_keyboard())
        return

    if data.startswith("BUY|"):
        product = data.split("|", 1)[1]
        if product not in PRODUCTS:
            await query.edit_message_text("Product not found.")
            return
        context.user_data["product"] = product
        await query.edit_message_text(f"You selected *{product}* ({PRODUCTS[product]} birr).\nHow many do you want?", parse_mode="Markdown")
        return ASK_QTY

async def quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("Please send a number (e.g., 2).")
        return ASK_QTY

    qty = 0
    for ch in text:
        qty = qty * 10 + (ord(ch) - ord('0'))
    if qty <= 0:
        await update.message.reply_text("Quantity must be at least 1.")
        return ASK_QTY

    product = context.user_data.get("product")
    if not product:
        await update.message.reply_text("Please choose a product again.")
        return ConversationHandler.END

    total = qty * PRODUCTS[product]
    context.user_data["qty"] = qty
    context.user_data["total"] = total

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Confirm", callback_data="CONFIRM"),
         InlineKeyboardButton("❌ Cancel", callback_data="CANCEL")]
    ])

    await update.message.reply_text(
        f"🧾 *Order Summary*\nProduct: {product}\nQuantity: {qty}\nTotal: {total} birr\n\nConfirm?",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )
    return CONFIRM

async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data == "CANCEL":
        context.user_data.clear()
        await query.edit_message_text("Order cancelled. Use /start to see menu again.")
        return ConversationHandler.END

    if data == "CONFIRM":
        order = context.user_data
        user = update.effective_user
        admin_msg = ("📦 *New Order*\n\n"
                     f"👤 Customer: {user.full_name or user.username or user.id} (id: {user.id})\n"
                     f"🛍 Product: {order.get('product')}\n"
                     f"📦 Quantity: {order.get('qty')}\n"
                     f"💰 Total: {order.get('total')} birr")
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_msg, parse_mode="Markdown")
        except Exception as e:
            logger.exception("Failed to send order to admin: %s", e)
            await query.edit_message_text("Order placed but failed to notify admin. Please contact support.")
            context.user_data.clear()
            return ConversationHandler.END

        await query.edit_message_text("✅ Your order has been placed! We will contact you shortly for delivery details. Thank you!")
        context.user_data.clear()
        return ConversationHandler.END

    await query.edit_message_text("Unknown action. Use /start to begin again.")
    return ConversationHandler.END

async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("I didn’t understand. Use /start to browse products.")

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    conv = ConversationHandler(            entry_points=[CallbackQueryHandler(button, pattern=r'^(BUY\|.*|MENU)$')],            states={ASK_QTY: [MessageHandler(filters.TEXT & ~filters.COMMAND, quantity)],                    CONFIRM: [CallbackQueryHandler(confirm, pattern=r'^(CONFIRM|CANCEL)$')]},            fallbacks=[MessageHandler(filters.COMMAND, unknown)],            allow_reentry=True,        )
    app.add_handler(CommandHandler('start', start))
    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(button, pattern='MENU'))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown))
    logger.info('Kana Foods customer bot started')
    app.run_polling()

if __name__ == '__main__':
    main()
