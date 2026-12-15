import random
from catalogs import MIN_BET, MAX_BET
from utils import send
from handlers.economy import get_balance, add_balance
from handlers.tasks import track_event

SYMBOLS = ["🍒", "🍋", "⭐", "💎", "🔔", "7️⃣"]


def cmd_casino(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").lower().split()
    sub = parts[1] if len(parts) > 1 else ""
    if sub == "слот":    return _slots(vk, msg, peer_id, from_id)
    if sub == "монетка": return _coin(vk, msg, peer_id, from_id)
    if sub == "кубик":   return _dice(vk, msg, peer_id, from_id)
    return send(vk, peer_id,
        "🎰 **Казино**\n\n"
        f"Ставки: {MIN_BET}–{MAX_BET} 💰\n\n"
        "  /казино слот <ставка>\n"
        "  /казино монетка <ставка> <орел|решка>\n"
        "  /казино кубик <ставка> <1-6>\n\n"
        "Шансы: слот 95.8%, монетка 95%, кубик 91.7%"
    )


def _validate_bet(vk, peer_id, from_id, raw):
    try:
        bet = int(raw)
    except (ValueError, TypeError):
        send(vk, peer_id, "❌ Ставка должна быть числом")
        return None
    if bet < MIN_BET:
        send(vk, peer_id, f"❌ Минимальная ставка: {MIN_BET}")
        return None
    if bet > MAX_BET:
        send(vk, peer_id, f"❌ Максимальная ставка: {MAX_BET}")
        return None
    if get_balance(from_id) < bet:
        send(vk, peer_id, "❌ Недостаточно средств")
        return None
    return bet


def _slots(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 3:
        return send(vk, peer_id, "Использование: /казино слот <ставка>")
    bet = _validate_bet(vk, peer_id, from_id, parts[2])
    if not bet:
        return
    add_balance(from_id, -bet)
    reels = [random.choice(SYMBOLS) for _ in range(3)]

    if reels[0] == reels[1] == reels[2]:
        payout = bet * 12
    elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
        payout = int(bet * 1.5)
    else:
        payout = 0

    if payout:
        add_balance(from_id, payout)

    track_event(from_id, "casino", 1)
    if payout > 0:
        track_event(from_id, "casino_win", payout)

    line = " ".join(reels)
    if payout == 0:
        send(vk, peer_id, f"🎰 {line}\n❌ Проигрыш {bet}💰")
    elif payout == bet * 12:
        send(vk, peer_id, f"🎰 {line}\n🎉 ДЖЕКПОТ! +{payout}💰")
    else:
        send(vk, peer_id, f"🎰 {line}\n✅ Выигрыш {payout}💰")


def _coin(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 4:
        return send(vk, peer_id, "Использование: /казино монетка <ставка> <орел|решка>")
    bet = _validate_bet(vk, peer_id, from_id, parts[2])
    if not bet:
        return

    g = parts[3].lower().replace("ё", "е")
    if g in ("орел", "o", "heads"):
        guess = "орел"
    elif g in ("решка", "р", "tails"):
        guess = "решка"
    else:
        return send(vk, peer_id, "❌ Укажите: орел или решка")

    add_balance(from_id, -bet)
    result = random.choice(["орел", "решка"])

    track_event(from_id, "casino", 1)
    if result == guess:
        payout = int(bet * 1.9)
        add_balance(from_id, payout)
        track_event(from_id, "casino_win", payout)
        send(vk, peer_id, f"🪙 {result.upper()}\n✅ Победа! +{payout}💰")
    else:
        send(vk, peer_id, f"🪙 {result.upper()}\n❌ Проигрыш {bet}💰")


def _dice(vk, msg, peer_id, from_id):
    parts = msg.get("text", "").split()
    if len(parts) < 4:
        return send(vk, peer_id, "Использование: /казино кубик <ставка> <1-6>")
    bet = _validate_bet(vk, peer_id, from_id, parts[2])
    if not bet:
        return
    try:
        guess = int(parts[3])
    except ValueError:
        return send(vk, peer_id, "❌ Число от 1 до 6")
    if guess < 1 or guess > 6:
        return send(vk, peer_id, "❌ Число от 1 до 6")

    add_balance(from_id, -bet)
    roll = random.randint(1, 6)

    track_event(from_id, "casino", 1)
    if roll == guess:
        payout = int(bet * 5.5)
        add_balance(from_id, payout)
        track_event(from_id, "casino_win", payout)
        send(vk, peer_id, f"🎲 {roll}\n✅ Победа! +{payout}💰")
    else:
        send(vk, peer_id, f"🎲 {roll}\n❌ Проигрыш {bet}💰")
