"""
Advanced Prediction Bot with Mandatory Join Verification
Features: Channel/Group join verification, referral system, VIP predictions, leaderboard
All UI text in Bengali
"""

from telethon import TelegramClient, events
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.functions.messages import ImportChatInviteRequest
from telethon.tl.types import ChannelParticipant
from telethon.tl.custom import Button
from dotenv import load_dotenv
import os
import asyncio
import logging
import json
from datetime import datetime, timedelta

# Load environment variables
load_dotenv('.env')

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Configuration
API_ID = int(os.getenv('API_ID'))
API_HASH = os.getenv('API_HASH')
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Admin and Required Channels/Groups Configuration
ADMIN_ID = int(os.getenv('ADMIN_ID', 0))
REQUIRED_CHANNEL = os.getenv('REQUIRED_CHANNEL')  # Channel username (e.g., 'mychannel')
REQUIRED_GROUP = os.getenv('REQUIRED_GROUP')  # Group username (e.g., 'mygroup')
WEBSITE_LINK = os.getenv('WEBSITE_LINK', 'https://game9m.com')
APP_LINK = os.getenv('APP_LINK', '')

# Database file for user data
DB_FILE = 'users_database.json'

# Initialize client
client = TelegramClient('prediction_bot', API_ID, API_HASH)

# ==================== DATABASE FUNCTIONS ====================

def load_database():
    """Load user database from JSON file"""
    if os.path.exists(DB_FILE):
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_database(db):
    """Save user database to JSON file"""
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(db, f, indent=2, ensure_ascii=False)

def get_user(user_id):
    """Get user data or create new user"""
    db = load_database()
    if str(user_id) not in db:
        db[str(user_id)] = {
            'user_id': user_id,
            'username': '',
            'joined_channel': False,
            'joined_group': False,
            'verified': False,
            'referrals': 0,
            'referred_by': None,
            'rank': 'Bronze',
            'vip_unlocked': False,
            'daily_bonus_claimed': False,
            'last_bonus_date': None,
            'join_date': datetime.now().isoformat()
        }
        save_database(db)
    return db[str(user_id)]

def update_user(user_id, data):
    """Update user data"""
    db = load_database()
    if str(user_id) in db:
        db[str(user_id)].update(data)
        save_database(db)

def add_referral(referrer_id, new_user_id):
    """Add referral to user"""
    db = load_database()
    if str(referrer_id) in db:
        db[str(referrer_id)]['referrals'] = db[str(referrer_id)].get('referrals', 0) + 1
        
        # Update rank based on referrals
        referrals = db[str(referrer_id)]['referrals']
        if referrals >= 50:
            db[str(referrer_id)]['rank'] = 'Diamond'
        elif referrals >= 30:
            db[str(referrer_id)]['rank'] = 'Gold'
        elif referrals >= 10:
            db[str(referrer_id)]['rank'] = 'Silver'
        
        save_database(db)

# ==================== VERIFICATION FUNCTIONS ====================

async def check_channel_join(user_id):
    """Check if user joined the required channel"""
    try:
        if not REQUIRED_CHANNEL:
            return False
        await client(GetParticipantRequest(REQUIRED_CHANNEL, user_id))
        return True
    except:
        return False

async def check_group_join(user_id):
    """Check if user joined the required group"""
    try:
        if not REQUIRED_GROUP:
            return False
        await client(GetParticipantRequest(REQUIRED_GROUP, user_id))
        return True
    except:
        return False

# ==================== WELCOME MESSAGE (BENGALI) ====================

def get_welcome_message():
    """Get welcome message in English"""
    return """
⚽ **Welcome to Sports game9m.com**

Get:
📊 Daily Predictions
🔥 AI Predictions Analytics
🏆 Referral Rewards
🎯 VIP Insights

To continue, join our official communities below.
"""

def get_access_denied_message():
    """Get access denied message in English"""
    return """
❌ **Access Denied**

Please join:
📢 Official Channel
👥 Community Group

Then tap:
✅ Verify Join
"""

def get_dashboard_message(user_data):
    """Get dashboard message in English"""
    username = user_data.get('username', 'N/A')
    referrals = user_data.get('referrals', 0)
    rank = user_data.get('rank', 'Bronze')
    vip_status = 'Unlocked ✅' if user_data.get('vip_unlocked') else 'Locked 🔒'
    
    return f"""
✅ **Verification Successful**

Welcome to the dashboard.

🏠 **Main Dashboard**

👤 User: {username}
👥 Referrals: {referrals}
🏆 Rank: {rank}
🎯 VIP Status: {vip_status}

Choose an option below:
"""

def get_vip_locked_message():
    """Get VIP locked message in English"""
    return """
🔒 **VIP Unlock Required**

To unlock VIP predictions:
1️⃣ Refer your friends
2️⃣ Complete at least 10 referrals
3️⃣ VIP will unlock automatically

📊 Your Referrals: {referrals}/10

Send this link to your friends:
`https://t.me/{bot_username}?start={referral_code}`
"""

# ==================== EVENT HANDLERS ====================

@client.on(events.NewMessage(pattern='/start'))
async def start_handler(event):
    """Handle /start command - Welcome screen with join buttons"""
    user_data = get_user(event.sender_id)
    
    # Get username
    try:
        sender = await event.get_sender()
        if sender.username:
            user_data['username'] = f'@{sender.username}'
            update_user(event.sender_id, {'username': user_data['username']})
    except:
        pass
    
    # Check for referral
    args = event.message.text.split(' ')
    if len(args) > 1 and args[1].startswith('ref_'):
        referrer_id = args[1].replace('ref_', '')
        if referrer_id.isdigit():
            user_data['referred_by'] = int(referrer_id)
            update_user(event.sender_id, {'referred_by': user_data['referred_by']})
            add_referral(int(referrer_id), event.sender_id)
    
    # Check if already verified
    if user_data.get('verified'):
        await show_dashboard(event, user_data)
        return
    
    # Check join status
    joined_channel = await check_channel_join(event.sender_id)
    joined_group = await check_group_join(event.sender_id)
    
    update_user(event.sender_id, {
        'joined_channel': joined_channel,
        'joined_group': joined_group
    })
    
    # Show welcome message with join buttons
    channel_link = f'https://t.me/{REQUIRED_CHANNEL}' if REQUIRED_CHANNEL else '#'
    group_link = f'https://t.me/{REQUIRED_GROUP}' if REQUIRED_GROUP else '#'
    
    buttons = [
        [
            Button.url('📢 Join Channel', channel_link),
            Button.url('👥 Join Group', group_link)
        ],
        [Button.inline('✅ Verify Join', b'verify_join')]
    ]
    
    await event.respond(get_welcome_message(), buttons=buttons, link_preview=False)

@client.on(events.CallbackQuery)
async def callback_handler(event):
    """Handle all inline button clicks"""
    user_data = get_user(event.sender_id)
    
    # Verify join button
    if event.data == b'verify_join':
        joined_channel = await check_channel_join(event.sender_id)
        joined_group = await check_group_join(event.sender_id)
        
        update_user(event.sender_id, {
            'joined_channel': joined_channel,
            'joined_group': joined_group
        })
        
        if joined_channel and joined_group:
            # Verification successful
            update_user(event.sender_id, {'verified': True})
            
            # Send success message
            await event.respond('✅ **Verification Successful**\n\nLoading dashboard...', link_preview=False)
            await asyncio.sleep(1)
            
            await show_dashboard(event, user_data)
        else:
            # Access denied
            channel_link = f'https://t.me/{REQUIRED_CHANNEL}' if REQUIRED_CHANNEL else '#'
            group_link = f'https://t.me/{REQUIRED_GROUP}' if REQUIRED_GROUP else '#'
            
            buttons = [
                [
                    Button.url('📢 Official Channel', channel_link),
                    Button.url('👥 Community Group', group_link)
                ],
                [Button.inline('✅ Verify Join', b'verify_join')]
            ]
            
            await event.respond(get_access_denied_message(), buttons=buttons, link_preview=False)
    
    # Free predictions
    elif event.data == b'free_predictions':
        await event.edit(
            '⚽ **Free Predictions**\n\n'
            '🔥 Today\'s Matches:\n'
            '• Barcelona vs Real Madrid - Over 2.5\n'
            '• Man City vs Liverpool - BTTS\n\n'
            '📊 AI Confidence: 78%\n\n'
            'Unlock VIP for more predictions!',
            buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
        )
    
    # VIP predictions
    elif event.data == b'vip_predictions':
        if user_data.get('vip_unlocked'):
            await event.edit(
                '🔥 **VIP Predictions**\n\n'
                '⭐ High Confidence Predictions:\n'
                '• Match 1: Home Win (92%)\n'
                '• Match 2: Over 3.5 (88%)\n'
                '• Match 3: BTTS (85%)\n\n'
                '🎯 AI Advanced Analytics\n'
                '📈 Historical Data Analysis\n\n'
                'Good luck! 🍀',
                buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
            )
        else:
            bot_username = (await client.get_me()).username
            referral_link = f'https://t.me/{bot_username}?start=ref_{event.sender_id}'
            
            await event.edit(
                get_vip_locked_message().format(
                    referrals=user_data.get('referrals', 0),
                    bot_username=bot_username,
                    referral_code=f'ref_{event.sender_id}'
                ),
                buttons=[
                    [Button.inline('📋 Copy Referral Link', b'copy_link')],
                    [Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
                ]
            )
    
    # Referral system
    elif event.data == b'referral_system':
        bot_username = (await client.get_me()).username
        referral_link = f'https://t.me/{bot_username}?start=ref_{event.sender_id}'
        referrals = user_data.get('referrals', 0)
        rank = user_data.get('rank', 'Bronze')
        
        await event.edit(
            f'👥 **Referral System**\n\n'
            f'Your Referrals: {referrals}\n'
            f'Your Rank: {rank}\n\n'
            f'📊 Rank System:\n'
            f'• Bronze: 0-9 Referrals\n'
            f'• Silver: 10-29 Referrals\n'
            f'• Gold: 30-49 Referrals\n'
            f'• Diamond: 50+ Referrals\n\n'
            f'🎁 Unlock VIP with 10 referrals!\n\n'
            f'Your Referral Link:\n'
            f'`{referral_link}`',
            buttons=[
                [Button.inline('📋 Copy Link', b'copy_link')],
                [Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
            ]
        )
    
    # Leaderboard
    elif event.data == b'leaderboard':
        db = load_database()
        top_users = sorted(db.items(), key=lambda x: x[1].get('referrals', 0), reverse=True)[:10]
        
        leaderboard_text = '🏆 **Leaderboard** (Top 10)\n\n'
        for i, (uid, data) in enumerate(top_users, 1):
            username = data.get('username', f'User{uid}')
            refs = data.get('referrals', 0)
            rank = data.get('rank', 'Bronze')
            medal = '🥇' if i == 1 else '🥈' if i == 2 else '🥉' if i == 3 else f'{i}.'
            leaderboard_text += f'{medal} {username} - {refs} Referrals ({rank})\n'
        
        await event.edit(
            leaderboard_text,
            buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
        )
    
    # Daily bonus
    elif event.data == b'daily_bonus':
        today = datetime.now().date().isoformat()
        last_bonus = user_data.get('last_bonus_date')
        
        if last_bonus == today:
            await event.edit(
                '⏰ **Daily Bonus Already Claimed!**\n\n'
                'Come back tomorrow. 🎁\n'
                'Next Bonus: Tomorrow 00:00',
                buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
            )
        else:
            bonus_points = 10
            update_user(event.sender_id, {
                'daily_bonus_claimed': True,
                'last_bonus_date': today
            })
            
            await event.edit(
                f'🎁 **Daily Bonus!**\n\n'
                f'✅ You earned {bonus_points} points!\n\n'
                f'Total Bonus Points: {user_data.get("bonus_points", 0) + bonus_points}\n\n'
                f'Come back tomorrow! 🎉',
                buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
            )
    
    # Support
    elif event.data == b'support':
        await event.edit(
            '📞 **Support**\n\n'
            'Contact us for any issues:\n\n'
            '📧 WhatsApp: +8801788378436\n'
            '🌐 Website: game9m.com\n\n'
            'Support Hours: 9 AM - 11 PM',
            buttons=[
                [Button.url('💬 Message on WhatsApp', 'https://wa.me/8801788378436')],
                [Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
            ]
        )
    
    # Download app
    elif event.data == b'download_app':
        await event.edit(
            '📲 **Download App**\n\n'
            'Download our mobile app:\n\n'
            '✅ Fast Notifications\n'
            '✅ Offline Access\n'
            '✅ Advanced Features\n\n'
            f'🔗 Download Link:\n{APP_LINK if APP_LINK else "Coming Soon..."}',
            buttons=[Button.inline('🏠 Back to Dashboard', b'back_to_dashboard')]
        )
    
    # Open website
    elif event.data == b'open_website':
        await event.respond(
            '🌐 Opening website...',
            buttons=[Button.url('🌐 Open game9m.com', WEBSITE_LINK)]
        )
    
    # Copy link
    elif event.data == b'copy_link':
        await event.answer('📋 Link copied! (Ctrl+C)', alert=True)
    
    # Back to dashboard
    elif event.data == b'back_to_dashboard':
        await show_dashboard(event, user_data)

async def show_dashboard(event, user_data):
    """Show main dashboard"""
    buttons = [
        [
            Button.inline('⚽ Free Predictions', b'free_predictions'),
            Button.inline('🔥 VIP Predictions', b'vip_predictions')
        ],
        [
            Button.inline('👥 Referral System', b'referral_system'),
            Button.inline('🏆 Leaderboard', b'leaderboard')
        ],
        [
            Button.inline('📲 Download App', b'download_app'),
            Button.inline('🌐 Open Website', b'open_website')
        ],
        [
            Button.inline('🎁 Daily Bonus', b'daily_bonus'),
            Button.inline('📞 Support', b'support')
        ]
    ]
    
    await event.respond(get_dashboard_message(user_data), buttons=buttons, link_preview=False)

# ==================== MAIN FUNCTION ====================

async def main():
    """Start the bot"""
    logger.info('Starting Prediction Bot...')
    await client.start(bot_token=BOT_TOKEN)
    
    me = await client.get_me()
    logger.info(f'Bot started successfully as @{me.username}')
    logger.info('Bot is running! Send /start to begin.')
    
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info('Bot stopped by user.')
    except Exception as e:
        logger.error(f'Bot failed to start: {e}')
