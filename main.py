
import asyncio
import os
import re
import logging
import requests
import uuid
import base64
import threading
import numpy as np
from datetime import datetime, timezone
from io import BytesIO
from dotenv import load_dotenv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from telegram import (
    Update,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from word2number import w2n

# OCR Libraries
from PIL import Image, ImageEnhance, ImageFilter
from paddleocr import PaddleOCR
import cv2

# Flask apps
from flask import Flask
from voucher import voucher_app, run_voucher_app, get_last_24h_status

# DB operations
from database import (
    init_db,
    insert_extracted_receipt,
    insert_or_update_brochure,
    register_user,
    get_user_by_email,
    assign_receipt_to_user,
    is_transaction_completed,
    get_all_tag_users,
    get_tag_user_by_id,
    get_tag_user_by_name,
    record_tag_assignment,
    get_assigned_user,
)

from apscheduler.schedulers.background import BackgroundScheduler
from connectivity import check_connectivity, format_status_line

# Load environment
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# State management
user_images = {}
user_state = {}
CHAT_IDS = [-5346504193]
SERVER_CONNECTIVITY_TARGETS = [
    {"name": "Telegram API", "type": "http", "url": lambda: f"https://api.telegram.org/bot{BOT_TOKEN}/getMe"},
    {"name": "Voucher server", "type": "http", "url": lambda: "https://accounts.bc-pl.com/voucher"},
]
DEVICE_CONNECTION_SLOW_SECONDS = 8
RESTORE_CHECK_INTERVAL_SECONDS = 5
CONNECTION_RESTORED_TEXT = "✅ Connection restored.\n\nClick Retry to continue."

# Initialize PaddleOCR with optimized settings
logger.info("Initializing PaddleOCR...")
try:
    ocr_engine = PaddleOCR(
        use_angle_cls=True,
        lang='en',
        show_log=False,
        use_gpu=False,
        det_db_thresh=0.2,
        det_db_box_thresh=0.3,
        rec_batch_num=8,
        drop_score=0.3
    )
    logger.info("✅ PaddleOCR initialized successfully")
except Exception as e:
    logger.error(f"❌ Failed to initialize PaddleOCR: {e}")
    raise


# ---------- Keyboards ----------
def main_category_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 UPI", callback_data="upi")],
        [InlineKeyboardButton("📄 Voucher", callback_data="voucher")],
        [InlineKeyboardButton("🧾 GST Bill", callback_data="gstbill")]
    ])


def upi_subtype_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("\U0001F7E3 PhonePe", callback_data="PhonePe"),
         InlineKeyboardButton("\U0001F537 Paytm", callback_data="Paytm"),
         InlineKeyboardButton("\U0001F535 GooglePay", callback_data="GooglePay"),
         InlineKeyboardButton("\U0001F7E2 Others", callback_data="Others")]
    ])


def retry_keyboard(callback_data):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Retry", callback_data=callback_data)]
    ])


def connectivity_issue_key(callback_data):
    return f"connectivity_issue_{callback_data}"


def connectivity_restored_key(callback_data):
    return f"connectivity_restored_{callback_data}"


def connectivity_watch_key(callback_data):
    return f"connectivity_watch_{callback_data}"


def check_device_connectivity(message):
    sent_at = message.date
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)

    elapsed = max(0, (datetime.now(timezone.utc) - sent_at).total_seconds())
    is_good = elapsed <= DEVICE_CONNECTION_SLOW_SECONDS
    if is_good:
        return True, f"✅ Device: Stable ({elapsed:.1f}s)"

    return False, (
        f"⚠️ Device: Slow internet ({elapsed:.1f}s)"
    )


def check_server_connectivity(device_result=None):
    """Check device latency and server dependencies before proceeding."""
    if not BOT_TOKEN:
        return False, "⚠️ Bot token missing. Server connection cannot be checked."

    targets = [
        {**target, "url": target["url"]()}
        for target in SERVER_CONNECTIVITY_TARGETS
    ]
    status = check_connectivity(targets)
    results = status["results"]
    device_ok = True
    device_message = "✅ Device: Connected"

    if device_result:
        device_ok, device_message = device_result

    if device_ok and status["ok"]:
        server_status = " • ".join(
            f"{result['name']} {result['elapsed']:.1f}s"
            for result in results
        )
        return True, (
            "🌐 Connection Check\n\n"
            f"{device_message}\n"
            f"✅ Server: Online ({server_status})\n\n"
            "Ready to continue."
        )

    issue_device_message = device_message
    if not status["ok"]:
        issue_device_message = "⚠️ Device internet: Slow or offline"

    detail_lines = [
        "🌐 Connection Check\n",
        issue_device_message,
        "⚠️ Slow internet connection or internet failure detected.",
    ]
    for result in results:
        detail_lines.append(format_status_line(result))

    logger.warning(f"Connectivity check failed: {results}")
    if not device_ok or not status["ok"]:
        detail_lines.append("Retry button will appear after internet is back.")
    return False, "\n".join(detail_lines)


async def confirm_connectivity_before_retry(query, context, callback_data):
    await query.edit_message_text("🔎 Checking server connection...")
    is_connected, message = await asyncio.to_thread(check_server_connectivity)
    issue_key = connectivity_issue_key(callback_data)
    restored_key = connectivity_restored_key(callback_data)

    if is_connected:
        if context.user_data.get(issue_key) and not context.user_data.get(restored_key):
            context.user_data[restored_key] = True
            await query.edit_message_text(CONNECTION_RESTORED_TEXT, reply_markup=retry_keyboard(callback_data))
            return False

        context.user_data.pop(issue_key, None)
        context.user_data.pop(restored_key, None)
        await query.edit_message_text(message)
        return True

    context.user_data[issue_key] = True
    context.user_data.pop(restored_key, None)
    await query.edit_message_text(message)
    schedule_connection_restored_watch(
        context,
        query.message.chat_id,
        query.message.message_id,
        callback_data,
    )
    return False


async def watch_connection_restored(context, chat_id, message_id, callback_data):
    issue_key = connectivity_issue_key(callback_data)
    restored_key = connectivity_restored_key(callback_data)
    watch_key = connectivity_watch_key(callback_data)

    try:
        while context.user_data.get(issue_key) and not context.user_data.get(restored_key):
            await asyncio.sleep(RESTORE_CHECK_INTERVAL_SECONDS)
            is_connected, _ = await asyncio.to_thread(check_server_connectivity)

            if not is_connected:
                continue

            if not context.user_data.get(issue_key) or context.user_data.get(restored_key):
                return

            context.user_data[restored_key] = True
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=CONNECTION_RESTORED_TEXT,
                reply_markup=retry_keyboard(callback_data),
            )
            return
    except Exception as e:
        logger.error(f"Connection restore watcher failed: {e}")
    finally:
        if context.user_data.get(watch_key) is asyncio.current_task():
            context.user_data.pop(watch_key, None)


def schedule_connection_restored_watch(context, chat_id, message_id, callback_data):
    watch_key = connectivity_watch_key(callback_data)
    existing_task = context.user_data.get(watch_key)

    if existing_task and not existing_task.done():
        return

    context.user_data[watch_key] = context.application.create_task(
        watch_connection_restored(context, chat_id, message_id, callback_data)
    )


async def reply_image_upload_connectivity_status(update, context, device_result=None):
    callback_data = "retry_image_upload"
    is_connected, message = await asyncio.to_thread(check_server_connectivity, device_result)

    if is_connected:
        is_connected, message = await asyncio.to_thread(
            check_server_connectivity,
            (False, "⚠️ Device internet: Slow or offline"),
        )

    if not is_connected:
        context.user_data[connectivity_issue_key(callback_data)] = True
        context.user_data.pop(connectivity_restored_key(callback_data), None)
        retry_message = await update.message.reply_text(message)
        schedule_connection_restored_watch(
            context,
            retry_message.chat_id,
            retry_message.message_id,
            callback_data,
        )


async def edit_image_upload_connectivity_status(query, context):
    callback_data = "retry_image_upload"
    is_connected, message = await asyncio.to_thread(check_server_connectivity)

    if is_connected:
        is_connected, message = await asyncio.to_thread(
            check_server_connectivity,
            (False, "⚠️ Device internet: Slow or offline"),
        )

    if not is_connected:
        context.user_data[connectivity_issue_key(callback_data)] = True
        context.user_data.pop(connectivity_restored_key(callback_data), None)
        await query.edit_message_text(message)
        schedule_connection_restored_watch(
            context,
            query.message.chat_id,
            query.message.message_id,
            callback_data,
        )


# ---------- Handlers ----------
def find_matching_tag_user(text: str, entities=None):
    """
    Finds a matching tag user from the database based on mentions in text or entities.
    Returns (matched_user_dict, queried_mention_name) or (None, None).
    """
    all_users = get_all_tag_users()
    if not all_users:
        return None, None

    mentioned_names = []
    
    # 1. Telegram entities (text_mention or mention)
    if entities:
        for ent in entities:
            if ent.type == "text_mention" and ent.user:
                full_name = f"{ent.user.first_name or ''} {ent.user.last_name or ''}".strip()
                if full_name:
                    mentioned_names.append(full_name)
                if ent.user.first_name:
                    mentioned_names.append(ent.user.first_name)
            elif ent.type == "mention":
                mention_str = text[ent.offset:ent.offset + ent.length].lstrip('@').strip()
                if mention_str:
                    mentioned_names.append(mention_str)
                    
    # 2. Text patterns with @ (e.g. @Navalkishore Sharma, @Sankar)
    regex_mentions = re.findall(r'@([A-Za-z0-9_.\s]+)', text)
    for rm in regex_mentions:
        cleaned = rm.split('\n')[0].strip()
        if cleaned:
            mentioned_names.append(cleaned)
            first_word = cleaned.split()[0]
            if first_word and first_word not in mentioned_names:
                mentioned_names.append(first_word)

    # 3. Match candidates against tag_users
    for candidate in mentioned_names:
        cand_lower = candidate.lower().strip()
        if not cand_lower:
            continue
            
        # Exact match on username
        for u in all_users:
            u_name_lower = u['username'].lower().strip()
            if cand_lower == u_name_lower:
                return u, candidate
                
        # First name / first word match (e.g. "@Navalkishore" -> "Navalkishore Sharma")
        for u in all_users:
            u_parts = u['username'].lower().split()
            if u_parts and cand_lower == u_parts[0]:
                return u, candidate
                
        # Substring match
        for u in all_users:
            u_name_lower = u['username'].lower().strip()
            if cand_lower in u_name_lower or u_name_lower in cand_lower:
                return u, candidate

    first_target = mentioned_names[0] if mentioned_names else None
    return None, first_target


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles text messages:
    - If replying to a voucher message with an @mention, assigns the voucher and sends notification email.
    - If standard text, shows the start keyboard.
    """
    message = update.message
    if not message:
        return
        
    text = (message.text or "").strip()
    reply_to = message.reply_to_message
    
    # Check if this message is replying to a voucher link message
    if reply_to and reply_to.text:
        original_text = reply_to.text
        has_voucher = ("fill voucher:" in original_text or "transaction_id=" in original_text)
        
        if has_voucher:
            link_match = re.search(r'(https?://[^\s]+(?:/voucher\?[^\s]+))', original_text) or re.search(r'(https?://[^\s]+)', original_text)
            txn_match = re.search(r'transaction_id=([a-zA-Z0-9_\-]+)', original_text)
            txn_id = txn_match.group(1) if txn_match else "unknown"
            link = link_match.group(1) if link_match else f"https://accounts.bc-pl.com/voucher?transaction_id={txn_id}&type=PhonePe"
            
            # Check if there is an @mention in the reply
            has_at = "@" in text
            has_mention_entity = message.entities and any(e.type in ["mention", "text_mention"] for e in message.entities)
            
            if has_at or has_mention_entity:
                matched_user, query_name = find_matching_tag_user(text, message.entities)
                
            if matched_user:
                assigned_name = matched_user['username']
                email_address = matched_user['email']
                tag_user_id = matched_user.get('id')
                # Check if voucher already assigned
                existing = await asyncio.to_thread(get_assigned_user, txn_id)
                if existing:
                    # Already assigned to someone
                    await message.reply_text(f"⚠️ This task already assigned user {existing['username']}")
                    return
                # Update the parent message to display the assigned user
                try:
                    new_parent_text = original_text
                    if "📌 **Assigned to:**" in new_parent_text or "📌 Assigned to:" in new_parent_text:
                        new_parent_text = re.sub(r'📌 \*\*Assigned to:\*\* .*', f'📌 **Assigned to:** {assigned_name}', new_parent_text)
                        new_parent_text = re.sub(r'📌 Assigned to: .*', f'📌 **Assigned to:** {assigned_name}', new_parent_text)
                    else:
                        new_parent_text = original_text + f"\n\n📌 **Assigned to:** {assigned_name}"
                    await reply_to.edit_text(new_parent_text)
                except Exception as e:
                    logger.warning(f"Could not edit parent message text: {e}")
                # Save assignment in database
                await asyncio.to_thread(record_tag_assignment, tag_user_id, txn_id)
                await asyncio.to_thread(assign_receipt_to_user, txn_id, assigned_name)
                # Dispatch reminder email in background
                asyncio.create_task(asyncio.to_thread(send_reminder_email, email_address, assigned_name, link))
                # Reply confirmation in chat
                await message.reply_text(f"✅ Voucher assigned to **{assigned_name}**!")
                return


    # Normal text command
    if text.lower() == "start":
        await start(update, context)
        return


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["start"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    await update.message.reply_text("📸 Send a receipt image (UPI, Voucher, or GST Bill):", reply_markup=reply_markup)


async def check_pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /pending command to show pending tasks instantly."""
    status_text = get_last_24h_status()
    await update.message.reply_text(status_text)


async def handle_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle direct PDF uploads in the Telegram group."""
    try:
        from gdrive import upload_pdf_to_gdrive
        
        document = update.message.document
        
        # Ensure it's a PDF
        if document.mime_type != 'application/pdf':
            await update.message.reply_text("⚠️ Please upload a PDF file.")
            return
            
        file_name = document.file_name or f"document_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
        
        processing_msg = await update.message.reply_text(f"⏳ Uploading {file_name} to Google Drive...")
        
        # Download file
        file = await context.bot.get_file(document.file_id)
        file_bytes = await file.download_as_bytearray()
        
        # Upload to Google Drive
        import asyncio
        loop = asyncio.get_running_loop()
        month_name = datetime.now().strftime("%m - %B")
        
        success = await loop.run_in_executor(
            None, 
            upload_pdf_to_gdrive, 
            file_bytes, 
            file_name, 
            month_name
        )
        
        if success:
            await processing_msg.edit_text("✅ Successfully uploaded")
        else:
            await processing_msg.edit_text(f"❌ Failed to upload {file_name} to Google Drive.")
            
    except Exception as e:
        logger.error(f"❌ Error handling PDF upload: {e}")
        await update.message.reply_text("❌ An error occurred while processing the document.")


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    device_result = None
    try:
        device_result = check_device_connectivity(update.message)
        user_id = update.message.from_user.id
        photo = update.message.photo[-1]
        file_id = photo.file_id
        context.user_data["last_file_id"] = file_id
        file = await context.bot.get_file(file_id)
        file_bytes = await file.download_as_bytearray()
        user_images[user_id] = file_bytes
        user_state[user_id] = {"stage": "main_category"}

        is_connected, message = await asyncio.to_thread(check_server_connectivity, device_result)
        if not is_connected:
            callback_data = "retry_image_upload"
            context.user_data[connectivity_issue_key(callback_data)] = True
            context.user_data.pop(connectivity_restored_key(callback_data), None)
            retry_message = await update.message.reply_text(message)
            schedule_connection_restored_watch(
                context,
                retry_message.chat_id,
                retry_message.message_id,
                callback_data,
            )
            return

        await update.message.reply_text(message)
        await update.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
    except Exception as e:
        logger.error(f"Image error: {e}")
        await reply_image_upload_connectivity_status(update, context, device_result)


# ---------- OCR & Parsing ----------
def preprocess_image_advanced(image):
    """Multi-stage preprocessing for better OCR."""
    try:
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        
        height, width = img_cv.shape[:2]
        if height < 1800 or width < 1800:
            scale = 1800 / max(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            img_cv = cv2.resize(img_cv, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
        
        img_cv = cv2.fastNlMeansDenoisingColored(img_cv, None, 10, 10, 7, 15)
        image = Image.fromarray(cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB))
        
        image = ImageEnhance.Contrast(image).enhance(1.8)
        image = ImageEnhance.Sharpness(image).enhance(2.0)
        image = ImageEnhance.Brightness(image).enhance(1.1)
        
        return image
    except Exception as e:
        logger.error(f"Preprocessing error: {e}")
        if image.mode != 'RGB':
            return image.convert('RGB')
        return image


def extract_text_from_image(image_stream):
    """Extract text using PaddleOCR."""
    try:
        image = Image.open(image_stream)
        image = preprocess_image_advanced(image)
        img_array = np.array(image)
        
        logger.info(f"Processing image shape: {img_array.shape}")
        
        result = ocr_engine.ocr(img_array, cls=True)
        
        if not result or not result[0]:
            logger.warning("PaddleOCR returned no results")
            return ""
        
        text_blocks = []
        for line in result[0]:
            if line and len(line) >= 2:
                box = line[0]
                text = line[1][0]
                confidence = line[1][1]
                
                if confidence > 0.3:
                    y_coord = box[0][1]
                    text_blocks.append((y_coord, text, confidence))
        
        text_blocks.sort(key=lambda x: x[0])
        full_text = "\n".join([block[1] for block in text_blocks])
        
        logger.info(f"✅ Extracted {len(text_blocks)} blocks, {len(full_text)} chars")
        
        return full_text
    
    except Exception as e:
        logger.error(f"❌ OCR Error: {e}", exc_info=True)
        return ""


def extract_limited_fields(text, category):
    """Extract key fields."""
    amount = extract_amount(text)
    datetime = extract_datetime(text)
    transaction_id = extract_transaction_id(text)
    person_name = extract_person_name(text)
    upi_id = extract_upi_id(text)

    logger.info(f"Amount: {amount} | DateTime: {datetime} | TxnID: {transaction_id}")

    return "\n".join([
        f"• Amount: {amount}",
        f"• Date & Time: {datetime}",
        f"• Transaction ID: {transaction_id}",
        f"• Person Name: {person_name}",
        f"• UPI ID: {upi_id}"
    ])


def is_valid_amount(amount_str):
    try:
        clean = amount_str.replace(',', '').replace(' ', '').strip()
        value = float(clean)
        return 10 <= value <= 100000000
    except:
        return False

def extract_amount(text):
    """Enhanced amount extraction."""
    text = text or ""
    
    # 1. ₹ symbol
    matches = re.findall(r'₹\s*([0-9,]+(?:\.[0-9]{1,2})?)', text)
    for match in matches:
        val = match.replace(',', '').replace(' ', '')
        if is_valid_amount(val):
            try:
                fv = float(val)
                return f"₹{int(fv)}" if fv.is_integer() else f"₹{fv:.2f}".rstrip('0').rstrip('.')
            except:
                continue
    
    # 2. Worded amount
    m = re.search(r'Rupees\s+([A-Za-z\s\-]+?)\s+Only', text, re.IGNORECASE)
    if m:
        try:
            num = w2n.word_to_num(m.group(1).strip().lower())
            return f"₹{int(num)}" if float(num).is_integer() else f"₹{float(num):.2f}"
        except:
            pass
    
    # 3. Comma-formatted
    matches = re.findall(r'\b(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?)\b', text)
    for match in matches:
        val = match.replace(',', '')
        if is_valid_amount(val):
            try:
                fv = float(val)
                return f"₹{int(fv)}" if fv.is_integer() else f"₹{fv:.2f}".rstrip('0').rstrip('.')
            except:
                continue
    
    # 4. After keywords
    m = re.search(r'(?:Amount|Total|INR|Rs\.?|Value|Paid|Payment)\s*[:\-]?\s*([0-9,]+(?:\.[0-9]{1,2})?)', text, re.IGNORECASE)
    if m:
        val = m.group(1).replace(',', '')
        if is_valid_amount(val):
            try:
                fv = float(val)
                return f"₹{int(fv)}" if fv.is_integer() else f"₹{fv:.2f}".rstrip('0').rstrip('.')
            except:
                pass
    
    # 5. Standalone numbers
    matches = re.findall(r'\b([0-9]{3,7}(?:\.[0-9]{1,2})?)\b', text)
    for val in matches:
        if not re.match(r'^(19|20)\d{2}$', val) and is_valid_amount(val):
            try:
                fv = float(val)
                return f"₹{int(fv)}" if fv.is_integer() else f"₹{fv:.2f}"
            except:
                continue
    
    return "Not Found"

def extract_transaction_id(text):
    """Enhanced transaction ID extraction."""
    text = text or ""
    
    # PhonePe T-ID
    m = re.search(r'\b(T\d{18,25})\b', text)
    if m:
        return m.group(1)
    
    # Paytm UPI Ref with space
    m = re.search(r'UPI\s*Ref\.?\s*No[:\s\-]*(\d{6,8}\s+\d{5,6})', text, re.IGNORECASE)
    if m:
        return m.group(1).replace(' ', '')
    
    # Paytm UPI Ref no space
    m = re.search(r'UPI\s*Ref\.?\s*No[:\s\-]*(\d{12,13})', text, re.IGNORECASE)
    if m:
        return m.group(1)
    
    # Generic Transaction ID
    m = re.search(r'Transaction\s*ID\s*[:\-\s]*([A-Z0-9\-]{6,60})', text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    
    # UTR
    m = re.search(r'UTR[:\s]+(\d{10,15})', text, re.IGNORECASE)
    if m:
        return m.group(1)
    
    # T-prefix fallback
    m = re.search(r'\b(T\d{15,30})\b', text)
    if m:
        return m.group(1)
    
    # Long number
    matches = re.findall(r'\b(\d{12,15})\b', text)
    for match in matches:
        if not match.startswith(('91', '90', '80', '70', '60')):
            return match
    
    return "Not Found"


def clean_name(name):
    if not name:
        return ""
    name = re.sub(r'\s+', ' ', name).strip()
    name = name.strip(':.')
    name = re.sub(r'[^A-Za-z0-9 &\.\-]', '', name)
    return name.strip()


def extract_person_name(text):
    text = text or ""
    
    m = re.search(r'Paid\s+to\s*[:\-\s]*([A-Z][A-Za-z\s\.\-&]{2,50})', text, re.IGNORECASE)
    if m:
        name = clean_name(m.group(1))
        if name and len(name) > 2:
            return name
    
    m = re.search(r'\bTo\s*[:\-\s]*([A-Z][A-Za-z\s\.\-&]{2,50})', text, re.IGNORECASE)
    if m:
        name = clean_name(m.group(1))
        if name and len(name) > 2 and name.lower() not in ['transaction', 'payment', 'successful']:
            return name
    
    m = re.search(r'(?:Verified|Banking)\s+Name\s*[:\-\s]*([A-Za-z][A-Za-z\s\.\-&]{2,50})', text, re.IGNORECASE)
    if m:
        name = clean_name(m.group(1))
        if name and len(name) > 2:
            return name
    
    return "Not Found"


def extract_upi_id(text):
    m = re.search(r'\b([A-Za-z0-9._\-]+@[A-Za-z0-9._\-]+)\b', text)
    if m:
        return m.group(1).lower()
    return "Not Found"


def extract_datetime(text):
    m = re.search(r'(\d{1,2}:\d{2})\s*(?:am|pm)?\s+on\s+(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})', text, re.IGNORECASE)
    if m:
        return f"{m.group(1)} on {m.group(2)}"
    
    m = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\s*,?\s+(\d{1,2}:\d{2}\s*[APap][Mm])', text)
    if m:
        return f"{m.group(2)} on {m.group(1)}"
    
    m = re.search(r'\d{1,2}/\d{1,2}/\d{4}[ \t]+\d{1,2}:\d{2}', text)
    if m:
        return m.group(0).strip()
    
    return "Not Found"


# ---------- Callback handler ----------
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    stage = user_state.get(user_id, {}).get("stage")
    main_category_actions = ("upi", "voucher", "gstbill")
    upi_type_actions = ("PhonePe", "Paytm", "GooglePay", "Others")

    if data == "retry_image_upload":
        if not await confirm_connectivity_before_retry(query, context, "retry_image_upload"):
            return

        file_id = context.user_data.get("last_file_id")
        if file_id:
            try:
                file = await context.bot.get_file(file_id)
                file_bytes = await file.download_as_bytearray()
                user_images[user_id] = file_bytes
                user_state[user_id] = {"stage": "main_category"}
                await query.message.reply_text("🔘 Choose the receipt type:", reply_markup=main_category_keyboard())
                return
            except Exception as e:
                logger.error(f"Retry failed: {e}")
        await edit_image_upload_connectivity_status(query, context)
        return

    if data == "retry_upi_menu":
        if not await confirm_connectivity_before_retry(query, context, "retry_upi_menu"):
            return

        if user_id in user_images:
            user_state[user_id] = {"stage": "upi_subtype"}
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
        else:
            await query.edit_message_text("Receipt image missing.", reply_markup=retry_keyboard("retry_image_upload"))
        return

    if data.startswith("retry_process_"):
        category = data.replace("retry_process_", "")
        if not await confirm_connectivity_before_retry(query, context, data):
            return

        await process_receipt(query, user_id, category)
        return

    if data in main_category_actions and stage != "main_category":
        return

    if data in upi_type_actions and stage != "upi_subtype":
        return

    if data in (*main_category_actions, *upi_type_actions):
        if user_id not in user_images:
            await query.edit_message_text("Please send a receipt image first.")
            return

    if stage == "main_category":
        if data == "upi":
            user_state[user_id]["stage"] = "upi_subtype"
            await query.edit_message_text("💡 Choose UPI type:", reply_markup=upi_subtype_keyboard())
            return
        elif data == "gstbill":
            user_state[user_id]["stage"] = "upi_subtype"
            user_state[user_id]["category"] = "gstbill"
            await query.edit_message_text("💡 Choose UPI type for GST Bill:", reply_markup=upi_subtype_keyboard())
            return
        elif data == "voucher":
            await query.edit_message_text("Open UPI menu.", reply_markup=retry_keyboard("retry_upi_menu"))
            return

    if stage == "upi_subtype":
        if data in ["PhonePe", "Paytm", "GooglePay", "Others"]:
            context.user_data["last_category"] = data
            user_state[user_id]["stage"] = "final"

            if user_state[user_id].get("category") == "gstbill":
                await process_receipt(query, user_id, category="gstbill_" + data)
            else:
                await process_receipt(query, user_id, category=data)
            return

    if data.startswith("tag_"):
        tag_user = None
        txn_id = None
        # Determine tag_user and txn_id based on data format
        if data.startswith("tag_id_"):
            # Format: tag_id_{user_id}_{txn_id}
            parts = data.split("_", 3)
            if len(parts) == 4:
                try:
                    user_id = int(parts[2])
                    txn_id = parts[3]
                    tag_user = get_tag_user_by_id(user_id)
                except (ValueError, TypeError):
                    tag_user = None
        else:
            # Format: tag_{username}_{txn_id}
            parts = data.split("_", 2)
            if len(parts) == 3:
                name = parts[1]
                txn_id = parts[2]
                tag_user = get_tag_user_by_name(name)
        # If we have both a tag user and a transaction id, proceed
        if tag_user and txn_id:
            # Check if this voucher is already assigned
            existing = await asyncio.to_thread(get_assigned_user, txn_id)
            if existing:
                await query.edit_message_text(f"⚠️ This task already assigned user {existing['username']}")
                return
            assigned_name = tag_user['username']
            email_address = tag_user['email']
            # Extract original link from the parent message (fallback to generated link)
            original_text = query.message.text
            link_match = re.search(r'(https?://[^\s]+)', original_text)
            link = link_match.group(1) if link_match else f"https://accounts.bc-pl.com/voucher?transaction_id={txn_id}&type=PhonePe"
            # Update the Telegram message to show assignment
            new_text = original_text + f"\n\n📌 **Assigned to:** {assigned_name}"
            await query.edit_message_text(new_text)
            # Persist assignment in the database
            await asyncio.to_thread(assign_receipt_to_user, txn_id, assigned_name)
            await asyncio.to_thread(record_tag_assignment, tag_user.get('id'), txn_id)
            # Send reminder email asynchronously
            asyncio.create_task(asyncio.to_thread(send_reminder_email, email_address, assigned_name, link))
        elif not tag_user:
            logger.warning(f"Tag user not found or deleted from database: {data}")
            await query.answer("⚠️ This user is no longer configured in TagUser list.", show_alert=True)
        # End of tag handling
        return

    return

def send_reminder_email(to_email, name, link):
    """Sends a reminder email to a tagged member"""
    try:
        SMTP_SERVER = 'smtp.gmail.com'
        SMTP_PORT = 587
        SMTP_USER = os.getenv('SMTP_USER', 'bariflolabs@gmail.com')
        SMTP_PASS = os.getenv('SMTP_PASS', 'bfmiybapisebaogu')
        
        msg = MIMEMultipart()
        msg['From'] = SMTP_USER
        msg['To'] = to_email
        msg['Subject'] = f"Action Required: Voucher Needs to be Filled ({name})"
        
        body = f"Hello {name},\n\nYou have been tagged in the Telegram group to fill out a voucher.\n\nPlease click the link below to fill it out:\n{link}\n\nThank you,\nBariflo Bot"
        msg.attach(MIMEText(body, 'plain'))
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)
            
        logger.info(f"✅ Reminder email sent to {to_email}")
        return True
    except Exception as e:
        logger.error(f"❌ Failed to send reminder email to {to_email}: {e}")
        return False

async def process_receipt(query, user_id, category):
    try:
        image_stream = BytesIO(user_images[user_id])
        text = extract_text_from_image(image_stream)
        
        if not text or len(text.strip()) < 10:
            logger.warning(f"Insufficient text: {len(text)} chars")
            await query.edit_message_text("⚠️ Could not extract text.", reply_markup=retry_keyboard(f"retry_process_{category}"))
            return

        formatted = extract_limited_fields(text, category)
        fields = {}
        for line in formatted.splitlines():
            if line.startswith("• "):
                try:
                    key, val = line[2:].split(":", 1)
                    fields[key.strip()] = val.strip()
                except ValueError:
                    continue

        transaction_id = fields.get('Transaction ID', 'unknown')
        
        receipt_image_bytes = user_images.get(user_id)
        
        telegram_message_id = str(query.message.message_id) if query.message else None
        telegram_chat_id = str(query.message.chat_id) if query.message else None
        
        record_id = insert_extracted_receipt(
            user_id, category, fields, receipt_image_bytes, 
            telegram_message_id=telegram_message_id, 
            telegram_chat_id=telegram_chat_id
        )
        if record_id:
            transaction_id = fields.get('Transaction ID', 'unknown')
            type_param = category if not category.startswith("gstbill") else "gstbill"
            link = f"https://accounts.bc-pl.com/voucher?transaction_id={transaction_id}&type={type_param}"
            
            success_msg = "✅ Data Saved!"
            # for key, value in fields.items():
                # success_msg += f"• {key}: {value}\n"
            success_msg += f"\n\n fill voucher:🌐 {link}"
            
            # Send clean message without tag buttons; users can reply to this message mentioning @name
            await query.edit_message_text(success_msg)
            
            if user_id in user_images:
                del user_images[user_id]
        else:
            await query.edit_message_text("❌ Database error.", reply_markup=retry_keyboard(f"retry_process_{category}"))
            
    except Exception as e:
        logger.error(f"❌ Processing error: {e}", exc_info=True)
        await query.edit_message_text("❌ Failed.", reply_markup=retry_keyboard(f"retry_process_{category}"))


# ---------- Telegram Daily Status ----------
def send_daily_status():
    try:
        status_text = get_last_24h_status()
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        for chat_id in CHAT_IDS:
            payload = {"chat_id": chat_id, "text": status_text}
            requests.post(url, json=payload)
            logger.info(f"✅ Status sent to {chat_id}")
    except Exception as e:
        logger.error(f"❌ Status send failed: {e}")


# ---------- Voucher Server ----------
def start_voucher_server():
    try:
        thread = threading.Thread(
            target=run_voucher_app,
            kwargs={'host': '0.0.0.0', 'port': 5000, 'use_reloader': False},
            daemon=True
        )
        thread.start()
        logger.info("✅ Voucher server started on port 5000")
    except Exception as e:
        logger.error(f"❌ Voucher server failed: {e}")


# ---------- Main ----------
if __name__ == "__main__":
    try:
        logger.info("=" * 70)
        logger.info("🚀 Starting OCR Receipt Bot")
        logger.info("=" * 70)
        
        # Check BOT_TOKEN
        if not BOT_TOKEN:
            logger.error("❌ TELEGRAM_BOT_TOKEN not found in environment!")
            exit(1)
        
        logger.info("Initializing database...")
        init_db()
        
        logger.info("Starting voucher server...")
        start_voucher_server()
        
        logger.info("Setting up scheduler...")
        scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
        scheduler.add_job(send_daily_status, "cron", hour=0, minute=0)
        scheduler.start()
        logger.info("✅ Scheduler started")
        
        logger.info("Building Telegram bot...")
        app_telegram = ApplicationBuilder().token(BOT_TOKEN).build()
        app_telegram.add_handler(CommandHandler("start", start))
        app_telegram.add_handler(CommandHandler("pending", check_pending))
        app_telegram.add_handler(MessageHandler(filters.PHOTO, handle_image))
        app_telegram.add_handler(MessageHandler(filters.Document.PDF, handle_pdf))
        app_telegram.add_handler(CallbackQueryHandler(handle_callback))
        app_telegram.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text_message))
        
        logger.info("✅ Bot ready! Starting polling...")
        logger.info("=" * 70)
        
        app_telegram.run_polling()
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}", exc_info=True)
        exit(1)
