# 🚀 WhatsApp Web Automation - Setup Guide
## Apne Number Se Bulk Message + Image + AI Reply

---

## ✅ Kya milega is system mein:
- Apne WhatsApp number se message jaayega (koi third-party API nahi)
- Image attach kar sakte ho har message ke saath
- AI (Claude) automatically replies karega
- Leads automatically save hongi database mein
- Progress save hoti hai (beech mein band karo, wahan se resume karo)

---

## 📋 Step-by-Step Setup

### Step 1: Python install karo
```
Python 3.11+ chahiye
https://python.org se download karo
```

### Step 2: Dependencies install karo
```bash
pip install -r requirements.txt
playwright install chromium
```

### Step 3: .env file banao
```
ANTHROPIC_API_KEY=sk-ant-xxxxxxxx   ← Claude AI key (console.anthropic.com)
```

### Step 4: config.py customize karo
- `AI_SYSTEM_PROMPT` mein apni company ki details bharo
- `INITIAL_MESSAGE_TEMPLATE` mein apna message likho
- `PHONE_COLUMN` aur `NAME_COLUMN` apni Excel ke column names se match karo

### Step 5: Excel file taiyaar karo
```
contacts.xlsx mein columns:
| Name     | Phone        |
|----------|--------------|
| Rahul    | 9876543210   |
| Priya    | 9123456789   |
```

### Step 6: Bot chalao
```bash
python whatsapp_bot.py
```

---

## 📱 Pehli baar QR Code Scan karo

Jab bot chalega:
1. Chrome browser khulega
2. WhatsApp Web ka QR code dikhega
3. Apne phone se scan karo (WhatsApp → Linked Devices → Link a Device)
4. ✅ Ek baar scan karne ke baad session save ho jaata hai, dobara scan nahi karna

---

## ⚡ Usage

### Option 1: Bulk Campaign
```
1. Bot chalao
2. Option 1 chunein
3. Excel file path dein
4. Message type karein
5. Image path dein (optional)
6. Delay set karo (recommended: 8-15 seconds)
```

### Option 2: AI Auto-Reply
```
1. Bot chalao  
2. Option 2 chunein
3. Webhook server chalu hoga
4. Jab koi reply karega, AI automatically jawab dega
```

### Option 3: Single Test
```
1. Bot chalao
2. Option 3 chunein
3. Ek number test karo
```

---

## ⚠️ Important Tips

### Delay kyun zaroori hai?
WhatsApp agar bahut fast messages detect kare to number ban ho sakta hai.
- Safe delay: **8-15 seconds** per message
- 1 lakh messages = ~10-14 din (safe speed pe)
- Roz 500-1000 messages bhejo for safest operation

### Avoid Ban karne ke liye:
- ✅ Real contacts ko message karo (random numbers mat)  
- ✅ Opt-out (STOP) ka option rakho har message mein
- ✅ Delay 8+ seconds rakho
- ✅ Raat ko band kar do, din mein chalao
- ✅ Ek din mein max 500-1000 messages

### Image format:
- JPG, PNG, WEBP supported hain
- Size: 5MB se kam rakho
- Path example: `C:/Users/Aap/Desktop/offer.jpg`

---

## 🔄 Resume Feature
Agar beech mein band ho gaya:
```bash
python whatsapp_bot.py
# Option 1 chunein
# "Resume karna hai?" pucha jayega
# Y dabao - wahan se shuru ho jaayega jahan choda tha
```

---

## 📊 Leads kahan dikhenge?
- `leads.db` file mein SQLite database hai
- Browser se dekhne ke liye: https://sqliteviewer.app pe upload karo
- Ya `python -c "from lead_manager import show_leads; show_leads()"` chalao
